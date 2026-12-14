// Paste into the built-in browser's javascript tool on an official ticket page (BookMyShow event page,
// thumpN /tickets page, SkillBox event page). Returns one JSON reading for data/live/prices.py.
// BookMyShow: per-tier names and prices come from the page's ld+json; the "₹X onwards | Filling Fast" line is the
// cheapest seat on sale right now (ld+json availability is unreliable, so prices.py works phase status out from it).
// Other sites: no ld+json offers, so "text" carries the visible ticket list for you to turn into tiers by hand.
(async () => {
  await new Promise(r => setTimeout(r, 1500));
  const ld = [];
  for (const s of document.querySelectorAll('script[type="application/ld+json"]')) {
    let j; try { j = JSON.parse(s.textContent) } catch (e) { continue }
    for (const o of [].concat(j)) {
      const of = o && o.offers; if (!of) continue;
      const L = [].concat(of.offers || of);
      ld.push({ name: o.name, start: o.startDate, venue: o.location && o.location.name,
                tiers: L.map(x => [x.name, +x.price]) });
    }
  }
  const t = document.body.innerText;
  const m = t.match(/₹\s?([\d,]+) onwards\s*\n?\s*(Filling Fast|Available|Sold Out)?/i);
  return JSON.stringify({
    url: location.href.split("?")[0],
    onwards: m ? +m[1].replace(/,/g, "") : null,
    flag: m && m[2] ? m[2] : null,
    allsold: !m && /\bSold Out\b/.test(t.slice(0, 4000)),
    ld,
    text: ld.length ? undefined : t.slice(0, 1500)
  });
})()
