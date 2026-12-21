"""Build the Live (beta) dataset: large-scale concerts, DJ/EDM shows, music festivals and big NYE shows in Bengaluru.

Reads every crawl file in data/live/crawl/ (JSON arrays, schema in data/live/README.md), drops past and out-of-window
events, dedupes by ticket URL and by title + date, applies data/live/corrections.json (keyed by URL), works out the
price tier, availability and hype score, and injects the result into live.html between /*LEVENTS*/…/*LEND*/, with
data/live/sources.json between /*LSOURCES*/…/*LENDSOURCES*/. The tech and fitness datasets are not touched.

    python3 -I data/merge_live.py
"""
import glob, json, os, re, statistics
from collections import Counter
from datetime import date, timedelta
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode

HERE = os.path.dirname(os.path.abspath(__file__))
LIVE = os.path.join(HERE, "live")
HTML = os.path.join(os.path.dirname(HERE), "live.html")
FROM = date.today().isoformat()
UNTIL = (date.today() + timedelta(days=170)).isoformat()   # about five and a half months ahead
ARCHIVE_FROM = (date.today() - timedelta(days=365)).isoformat()   # past shows kept for the archive

TYPES = ["Concert", "DJ & EDM", "Music festival", "New Year's Eve", "Campus & public fest"]
HOSTS = [("district.in", "District"), ("bookmyshow", "BookMyShow"), ("allevents", "AllEvents"), ("skillboxes", "Skillbox"),
         ("insider.in", "District"), ("ticketmaster", "Ticketmaster"), ("sunburn", "Sunburn"), ("livenation", "Live Nation"),
         ("highape", "HighApe"), ("ticketnew", "TicketNew"), ("zomato", "District")]
KEYS = ["title", "artists", "date", "endDate", "time", "venue", "area", "type", "genres", "languages", "promoter", "url",
        "platform", "tiers", "priceFrom", "priceTo", "priceNote", "signals", "resale", "elsewhere", "description",
        "confidence", "checked", "sourceUrls", "free"]


def clean_url(u):
    if not u or not re.match(r"^https?://", str(u)): return None
    s = urlsplit(str(u).strip())
    q = [(k, v) for k, v in parse_qsl(s.query) if not k.lower().startswith(("utm_", "fbclid", "gclid", "ref"))]
    return urlunsplit((s.scheme, s.netloc, s.path, urlencode(q), ""))


def plat(u):
    h = urlsplit(u).netloc.lower()
    return next((v for k, v in HOSTS if k in h), "Official site")


def norm_title(t):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"20[0-9][0-9]", "", t.lower()))[:16]


def num(x):
    try:
        v = float(str(x).replace(",", "").replace("₹", "").strip())
        return int(v) if v > 0 else None
    except (TypeError, ValueError):
        return None


def load(p, default):
    try: return json.load(open(p, encoding="utf-8"))
    except FileNotFoundError: return default


def price_info(e):
    tiers = []
    for t in e.get("tiers") or []:
        if not isinstance(t, dict) or not t.get("name"): continue
        st = str(t.get("status") or "unknown").lower()
        st = st if st in ("available", "few left", "sold out", "not on sale") else "unknown"
        tiers.append({"name": str(t["name"])[:40], "price": num(t.get("price")), "status": st})
    e["tiers"] = tiers
    # group packages (tables, "for 4", couple passes) are not a per-seat price; keep them in the table but out of the range
    PKG = re.compile(r"\btable\b|\bpackage\b|\bgroup\b|\bfor \d|\bcouple\b|\bbooth\b|\bpod\b|\bpax\b|\bsquad\b|\bgrp\b|\bcombo\b", re.I)
    for t in tiers: t["pkg"] = bool(PKG.search(t["name"]) or (t["price"] or 0) > 100000)
    ps = sorted(t["price"] for t in tiers if t["price"] and not t["pkg"])
    e["priceFrom"] = num(e.get("priceFrom")) or (ps[0] if ps else None)
    e["priceTo"] = (ps[-1] if ps else None) or num(e.get("priceTo"))
    if e["priceFrom"] and e["priceTo"] and e["priceTo"] < e["priceFrom"]: e["priceTo"] = e["priceFrom"]
    e["free"] = bool(e.get("free")) and not e["priceFrom"]
    lo = e["priceFrom"]
    # bands on the cheapest seat: ₹ ≤500 · ₹₹ ≤1.5K · ₹₹₹ ≤3K · ₹₹₹₹ ≤5K · gold ₹₹₹₹ ≤10K · gold ₹₹₹₹ + diamond above
    e["tier"] = 0 if e["free"] else None if not lo else next(i for i, cap in enumerate((500, 1500, 3000, 5000, 10000, 10**9), 1) if lo <= cap)
    # the seat most people end up in: the median listed tier, or the cheapest one still on sale
    live = [t["price"] for t in tiers if t["price"] and not t["pkg"] and t["status"] in ("available", "few left")]
    e["typical"] = int(statistics.median(ps)) if len(ps) >= 3 else (live[0] if live else lo)
    sold = sum(t["status"] == "sold out" for t in tiers)
    on = sum(t["status"] in ("available", "few left") for t in tiers)
    sig = e.get("signals") or {}
    if e["free"]: e["availability"] = "Free entry"
    elif tiers and sold == len(tiers): e["availability"] = "Sold out"
    elif tiers and all(t["status"] == "not on sale" for t in tiers): e["availability"] = "Not on sale yet"
    elif sold or sig.get("fastFilling") or any(t["status"] == "few left" for t in tiers): e["availability"] = "Selling fast"
    elif on: e["availability"] = "On sale"
    else: e["availability"] = "Check site"


def hype(e):
    s = e.get("signals") or {}
    why, score = [], 0
    h = {"international": 30, "national": 25, "regional": 12}.get(str(s.get("headliner") or "").lower(), 8)
    score += h; why.append([f"{(s.get('headliner') or 'local').capitalize()} headliner", h])
    cap, est = num(s.get("capacity")), ""
    if not cap:
        v = str(e.get("venue") or "").lower()
        cap = next((c for k, c in VENUE_CAP if k in v), None); est = " (typical for the venue)" if cap else ""
    if cap:
        p = 15 if cap >= 15000 else 10 if cap >= 5000 else 5 if cap >= 1500 else 0
        if p: score += p; why.append([f"Crowd of about {cap:,}{est}", p])
    so = int(s.get("soldOutTiers") or 0) or sum(t["status"] == "sold out" for t in e["tiers"])
    if so: p = min(so * 7, 20); score += p; why.append([f"{so} ticket tier{'s' if so > 1 else ''} sold out", p])
    if s.get("fastFilling"): score += 8; why.append(["Marked fast filling", 8])
    rt = int(s.get("redditThreads") or 0)
    if rt: p = min(rt * 4, 12); score += p; why.append([f"{rt} Reddit thread{'s' if rt > 1 else ''}", p])
    lvl = (e.get("resale") or {}).get("level")
    if lvl in ("some", "high"): p = 8 if lvl == "some" else 15; score += p; why.append([f"Resale activity: {lvl}", p])
    n = len(e.get("elsewhere") or [])
    if n: p = min(n, 5) * 2; score += p; why.append([f"Touring {n} other cit{'ies' if n > 1 else 'y'}", p])
    score = min(score, 100)
    e["hype"] = {"score": score, "label": "Frenzy" if score >= 75 else "Hot" if score >= 55 else "Buzzing" if score >= 35 else "Warm",
                 "why": why}


# rough crowd sizes for well-known venues, used only when the crawl found no stated capacity (first match wins)
VENUE_CAP = [("princess shrine", 3000), ("prestige centre", 1000), ("chowdiah", 1000), ("koramangala indoor", 4000),
             ("nice ground", 20000), ("palace ground", 20000), ("ktpo", 10000), ("terraform", 17000), ("district arena", 17000),
             ("chinnaswamy", 35000), ("kanteerava", 20000), ("manpho", 5000), ("jayamahal", 5000), ("bhartiya", 10000)]

CORR = {clean_url(k) or k: v for k, v in load(os.path.join(LIVE, "corrections.json"), {}).items() if isinstance(v, dict)}
files = sorted(f for f in glob.glob(os.path.join(LIVE, "crawl", "**", "*.json"), recursive=True))
out, seen = [], {}
arch, aseen = [], {}
for f in files:
    try: data = json.load(open(f, encoding="utf-8"))
    except Exception as ex: print("bad json", f, ex); continue
    print(os.path.relpath(f, LIVE), len(data))
    for e in data:
        if not isinstance(e, dict) or not e.get("title") or not re.match(r"^\d{4}-\d{2}-\d{2}$", str(e.get("date") or "")): continue
        u = clean_url(e.get("url"))
        if not u: print("  no url, skipped:", e["title"]); continue
        e["url"] = u
        if u in CORR:
            if CORR[u].get("cancelled"): continue
            e.update({k: v for k, v in CORR[u].items() if k not in ("cancelled", "why")})
            e["url"] = clean_url(e["url"]) or u
        past = (e.get("endDate") or e["date"]) < FROM
        if (past and e["date"] < ARCHIVE_FROM) or e["date"] > UNTIL: continue
        if e.get("type") not in TYPES: print("  unknown type, skipped:", e.get("type"), "·", e["title"]); continue
        e = {k: e.get(k) for k in KEYS}
        e["platform"] = plat(e["url"])
        for k in ("artists", "genres", "languages", "sourceUrls"): e[k] = [str(x) for x in (e[k] or []) if x][:8]
        e["elsewhere"] = [x for x in (e["elsewhere"] or []) if isinstance(x, dict) and x.get("city")][:8]
        r = e["resale"] if isinstance(e["resale"], dict) else {}
        e["resale"] = {"level": r.get("level") if r.get("level") in ("none", "some", "high") else "none",
                       "where": [w for w in (r.get("where") or []) if isinstance(w, dict) and w.get("site")][:5]}
        if e["confidence"] not in ("high", "medium"): e["confidence"] = "medium"
        k1, k2 = e["url"].lower().rstrip("/") + "|" + e["date"], norm_title(e["title"]) + e["date"]
        L, SEEN = (arch, aseen) if past else (out, seen)
        if k1 in SEEN or k2 in SEEN:
            o = L[SEEN.get(k1, SEEN.get(k2))]
            for k, v in e.items():
                if not o.get(k) and v: o[k] = v
            R = {"none": 0, "some": 1, "high": 2}
            if R[e["resale"]["level"]] > R[o["resale"]["level"]]: o["resale"] = e["resale"]
            if isinstance(e.get("signals"), dict):
                o["signals"] = {**{k: v for k, v in e["signals"].items() if v}, **{k: v for k, v in (o.get("signals") or {}).items() if v}}
            cities = {x["city"] for x in o["elsewhere"]}
            o["elsewhere"] += [x for x in e["elsewhere"] if x["city"] not in cities][:8 - len(o["elsewhere"])]
            o["artists"] += [a for a in e["artists"] if a not in o["artists"]][:8 - len(o["artists"])]
            continue
        SEEN[k1] = SEEN[k2] = len(L); L.append(e)
for e in out + arch: price_info(e); hype(e)
# archive: shows that ended in the last 365 days, newest first (live.html's "Past shows" loads it on demand)
os.makedirs(os.path.join(HERE, "archive"), exist_ok=True)
arch.sort(key=lambda e: (e.get("endDate") or e["date"], e["title"]), reverse=True)
json.dump(arch, open(os.path.join(HERE, "archive", "live.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("archive", len(arch))
out.sort(key=lambda e: (e["date"], e["title"]))
print("total", len(out))
print(Counter(e["type"] for e in out)); print(Counter(e["hype"]["label"] for e in out)); print(Counter(e["availability"] for e in out))

src = load(os.path.join(LIVE, "sources.json"), {"sources": []})["sources"]
html = open(HTML, encoding="utf-8").read()
for a, b, v in [("LEVENTS", "LEND", out), ("LSOURCES", "LENDSOURCES", src)]:
    blob = json.dumps(v, ensure_ascii=False).replace("</", "<\\/")
    html, n = re.subn(rf"/\*{a}\*/.*?/\*{b}\*/", lambda m: f"/*{a}*/{blob}/*{b}*/", html, flags=re.S)
    assert n == 1, f"marker /*{a}*/ not found once in live.html"
open(HTML, "w", encoding="utf-8").write(html)
