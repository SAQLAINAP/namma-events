/* Namma Events background check (Capacitor Background Runner, app 1.3+).
   Android/iOS wake this every few hours while the app is closed. It reads the website's live feeds and posts one
   notification per mode when events appear that the person hasn't seen and that match the categories they follow.
   State lives in CapacitorKV ("namma.bg"): per mode { alerts, domains, seen[] }. The app keeps it in step through
   the "namma.sync" event, so an event is announced once, by whichever side sees it first.
   Runner rules: no DOM, no localStorage, a fresh context per event, and every handler must resolve() or reject(). */
const FEEDS = {
  tech: "https://saqlainap.github.io/namma-events/events.json",
  fitness: "https://saqlainap.github.io/namma-events/events-fitness.json",
};
const IDS = { tech: 2100000020, fitness: 2100000021 };
const KEY = "namma.bg";

function load() {
  try { const v = CapacitorKV.get(KEY); const s = typeof v === "string" ? v : v && v.value; return s ? JSON.parse(s) : {}; }
  catch (e) { return {}; }
}
function save(state) { CapacitorKV.set(KEY, JSON.stringify(state)); }
const mk = (e) => e.url || `${e.title}|${e.date}`;
function todayISO() {
  const d = new Date(), p = (n) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}
const upcoming = (events) => { const t = todayISO(); return events.filter((e) => e && e.date && (e.endDate || e.date) >= t); };

/* From the app: this mode's alert setting, followed categories and the keys it has already seen (or announced).
   Answers with the keys the runner has seen, so the app doesn't announce them a second time. */
addEventListener("namma.sync", (resolve, reject, args) => {
  try {
    const state = load(), mode = args && args.mode;
    if (!FEEDS[mode]) { resolve({ seen: [] }); return; }
    const cur = state[mode] || {};
    const seen = Array.from(new Set([...(cur.seen || []), ...((args && args.seen) || [])]));
    state[mode] = {
      alerts: args.alerts !== undefined ? !!args.alerts : cur.alerts !== false,
      domains: Array.isArray(args.domains) ? args.domains : cur.domains || [],
      seen: seen.slice(-3000),
      at: new Date().toISOString(),
    };
    save(state);
    resolve({ seen: state[mode].seen });
  } catch (err) { reject(err); }
});

/* The periodic job (the "event" in capacitor.config.json). */
addEventListener("namma.check", async (resolve, reject) => {
  try {
    const state = load();
    for (const mode of Object.keys(FEEDS)) {
      const cfg = state[mode];
      if (!cfg || cfg.alerts === false || !Array.isArray(cfg.seen)) continue;   // mode never opened, or alerts off
      let data;
      try { const r = await fetch(FEEDS[mode] + "?t=" + Date.now()); if (!r.ok) continue; data = await r.json(); }
      catch (e) { continue; }                                                // offline: try again next time
      const list = upcoming((data && data.events) || []);
      if (!cfg.seen.length) { cfg.seen = list.map(mk); continue; }            // first look: nothing counts as new yet
      const seen = new Set(cfg.seen);
      const follows = (e) => !cfg.domains || !cfg.domains.length || cfg.domains.includes(e.domain);
      const fresh = list.filter((e) => !seen.has(mk(e)) && follows(e)).sort((a, b) => (a.date || "").localeCompare(b.date || ""));
      cfg.seen = Array.from(new Set([...cfg.seen, ...list.map(mk)])).slice(-3000);
      cfg.checked = new Date().toISOString();
      if (fresh.length) {
        const noun = mode === "fitness" ? "run" : "event";
        const lines = fresh.slice(0, 4).map((e) => `${e.date.slice(8, 10)}/${e.date.slice(5, 7)} · ${e.title}`);
        CapacitorNotifications.schedule([{
          id: IDS[mode],
          title: `${fresh.length} new ${noun}${fresh.length > 1 ? "s" : ""} in Bengaluru${mode === "fitness" ? " 🏃" : ""}`,
          body: lines[0] + (fresh.length > 1 ? ` +${fresh.length - 1} more` : ""),
          largeBody: lines.join("\n") + (fresh.length > 4 ? `\n+${fresh.length - 4} more` : ""),
          channelId: "updates",
          smallIcon: "ic_stat_event",
          autoCancel: true,
          scheduleAt: new Date(Date.now() + 2000),
          extra: { mode: mode, when: "month" },
        }]);
      }
    }
    save(state);
    resolve();
  } catch (err) { reject(err); }
});
