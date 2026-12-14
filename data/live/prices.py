#!/usr/bin/env python3
"""Namma Live seat prices: read them from each show's official ticket page and store them as corrections.

  python3 -I data/live/prices.py targets               # which shows to check, and how (browser or fetch)
  python3 -I data/live/prices.py fetch OUT.json        # District pages: price data is in the page, no browser needed
  python3 -I data/live/prices.py apply READINGS.json   # write the readings into data/live/corrections.json

BookMyShow answers plain fetches with 403 and thumpN draws its prices in the browser, so read those in the built-in
browser with data/live/prices.js and save each result as one reading. A reading is
  {"url": official page, "onwards": cheapest seat on sale now, "flag": "Filling Fast"|"Available"|null,
   "allsold": bool, "ld": [...] (from prices.js) or "tiers": [[name, price] or [name, price, status], ...],
   "extra": optional one-line note, "merge": true to update the existing tiers instead of replacing them}
Tiers without a status get one worked out from "onwards": earlier phases below it are sold out, the phase at it is
on sale, later phases of the same seat type are not on sale yet. Group and couple packages stay "unknown".
Price fields in corrections override the crawl, so run apply after every price check to keep them current.
"""
import json, os, re, ssl, sys, urllib.request
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
CORR_P = os.path.join(HERE, "corrections.json")
FEED_P = os.path.join(ROOT, "docs", "events-live.json")
UA = "namma-tech-events-hunter/1.1"
PKG = re.compile(r"\btable\b|\bpackage\b|\bgroup\b|\bfor \d|\bcouple\b|\bbooth\b|\bpod\b|\bpax\b|\bsquad\b|\bgrp\b|\bcombo\b", re.I)
PHASE = re.compile(r"\(.*?\)|\bphase\s*\d*\b|\bp\d\b|\beb\b|\bearly bird\b|\bfinal\b|\bpre sale\b|[-–|]", re.I)
SITES = {"bookmyshow": "BookMyShow", "district.in": "District", "thumpn": "thumpN", "skillboxes": "SkillBox"}
BROWSER = ("bookmyshow.com", "thumpn.com", "skillboxes.com")


def site(u): return next((v for k, v in SITES.items() if k in u), "official")
def inr(n): return f"₹{n:,}"
def clean(u): return (u or "").split("?")[0].split("#")[0].rstrip("/")
def feed(): return {clean(e["url"]): e for e in json.load(open(FEED_P, encoding="utf-8"))["events"]}


def infer(tiers, onwards, allsold=False):
    out, groups = [], {}
    for t in tiers:
        n, p, st = t[0], int(t[1] or 0), (t[2] if len(t) > 2 else None)
        if st or PKG.search(n) or p > 100000 or not onwards:
            out.append({"name": n, "price": p or None, "status": "sold out" if allsold else (st or "unknown")}); continue
        groups.setdefault(re.sub(r"\s+", " ", PHASE.sub(" ", n.lower())).strip(), []).append((p, n))
    for L in groups.values():
        L.sort(); cur = next((p for p, _ in L if p >= onwards), None)
        for p, n in L:
            st = "sold out" if allsold or p < onwards else "available" if p == cur or len(L) == 1 else "not on sale"
            out.append({"name": n, "price": p, "status": st})
    return sorted(out, key=lambda t: t["price"] or 0)


def nk(n): return re.sub(r"[^a-z0-9]", "", n.lower().replace("ticket", ""))


def merge_tiers(old, new):
    """District's page data lists at most 10 tiers and leaves out sold-out ones: update what matches, keep the rest."""
    by = {nk(t[0]): t for t in new}; out = []
    names = {nk(t["name"]) for t in old}
    for t in old:
        m = by.pop(nk(t["name"]), None)
        if not m:  # same seat under a different spelling: the only unmatched new tier at the same price
            same = [k for k, v in by.items() if v[1] == t["price"] and k not in names]
            olds = [o for o in old if o["price"] == t["price"] and nk(o["name"]) not in by]
            if len(same) == 1 and len(olds) == 1: m = by.pop(same[0])
        if m: out.append([t["name"], m[1], m[2]])
        else: out.append([t["name"], t["price"], "sold out" if len(new) < 10 and t["status"] != "unknown" else t["status"]])
    return out + list(by.values())


def pick_ld(ld):
    ld = [x for x in ld or [] if x.get("tiers")]
    return next((x for x in ld if re.search(r"bengaluru|bangalore", x.get("venue") or "", re.I)), ld[0] if ld else None)


def cmd_targets():
    for u, e in sorted(feed().items(), key=lambda kv: kv[1]["date"]):
        how = "browser" if any(d in u for d in BROWSER) else "fetch" if "district.in" in u else "official site (read it if it lists prices)"
        if e.get("free"): how = "free entry, skip"
        print(f'{e["date"]}  {how:<10}  from {e.get("priceFrom") or "?":<6} {len(e["tiers"]):>2} tiers  {e["title"][:50]}\n            {u}')


def cmd_fetch(out_p):
    ctx = ssl.create_default_context(cafile=os.environ.get("SSL_CERT_FILE"))
    res = []
    for u in feed():
        if "district.in" not in u: continue
        try:
            h = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), context=ctx, timeout=30).read().decode("utf-8", "ignore")
        except Exception as ex: print("  failed", u, ex); continue
        for m in re.findall(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', h, re.S):
            try: j = json.loads(m)
            except Exception: continue
            for o in (j if isinstance(j, list) else [j]):
                of = isinstance(o, dict) and o.get("offers")
                if not of: continue
                L = of if isinstance(of, list) else of.get("offers", [of])
                st = lambda a: "sold out" if "SoldOut" in str(a) else "available" if "InStock" in str(a) else "unknown"
                tiers = [[x.get("name") or "Ticket", int(float(x.get("price") or 0)), st(x.get("availability"))] for x in L]
                live = [p for n, p, s in tiers if s == "available" and p and not PKG.search(n)]
                res.append({"url": u, "onwards": min(live) if live else None, "flag": None, "merge": True,
                            "allsold": bool(tiers) and all(s == "sold out" for _, _, s in tiers), "tiers": tiers})
                break
            else: continue
            break
        print(" ", u[:80], "->", len(res[-1]["tiers"]) if res and res[-1]["url"] == u else "no offers")
    json.dump(res, open(out_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1); print(len(res), "readings ->", out_p)


def cmd_apply(path):
    today = date.today().isoformat()
    corr, F = json.load(open(CORR_P, encoding="utf-8")), feed()
    readings = json.load(open(path, encoding="utf-8"))
    for r in readings:
        u = clean(r["url"])
        key = next((k for k, v in corr.items() if clean(k) == u or clean(v.get("url")) == u), u)
        c = corr.setdefault(key, {})
        if c.get("cancelled"): print("  cancelled, skipped:", u); continue
        tiers = r.get("tiers")
        if tiers is None:
            ld = pick_ld(r.get("ld")); tiers = ld["tiers"] if ld else []
        if r.get("merge") and (F.get(u) or {}).get("tiers"): tiers = merge_tiers(F[u]["tiers"], tiers)
        on, allsold, s = r.get("onwards"), bool(r.get("allsold")), site(u)
        if not tiers and not on and not allsold: print("  nothing read, skipped:", u); continue
        t = infer(tiers, on, allsold)
        if allsold: note = f"Sold out on {s} as of {today}."
        elif on: note = (f"From the official {s} page on {today}: {inr(on)} for the cheapest seat on sale now"
                         + (" (marked Filling Fast)" if r.get("flag") == "Filling Fast" else "") + "."
                         + (" Phase status (sold out / on sale / next phase) is worked out from that price." if any(len(x) < 3 for x in tiers) else ""))
        else: note = f"From the official {s} page on {today}."
        if r.get("extra"): note += " " + r["extra"].strip()
        sig = dict((F.get(u) or {}).get("signals") or c.get("signals") or {})
        sig["fastFilling"] = r.get("flag") == "Filling Fast"
        if t: c["tiers"] = t
        c.update(priceFrom=None if allsold else (on or c.get("priceFrom")), priceNote=note, signals=sig, pricesChecked=today)
        print(f"  {s:<10} {inr(on) if on else ('sold out' if allsold else '—'):>9}  {len(t):>2} tiers  {u[:70]}")
    json.dump(corr, open(CORR_P, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("corrections updated; now run merge_live.py and build_site.py")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["targets"]: cmd_targets()
    elif a[:1] == ["fetch"] and len(a) == 2: cmd_fetch(a[1])
    elif a[:1] == ["apply"] and len(a) == 2: cmd_apply(a[1])
    else: print(__doc__)
