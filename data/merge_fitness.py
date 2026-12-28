"""Build the fitness dataset (running, races, HYROX, obstacle, tri, cycling, run clubs, swims, strength comps, tournaments) for the app's Fitness mode.

Reads every crawl file in data/fitness/crawl/ (JSON arrays in the event schema), drops past and out-of-window
events, dedupes by registration URL and by title + date, applies data/fitness/corrections.json, and injects the
result into index.html between /*FEVENTS*/…/*FEND*/, with data/fitness/sources.json between /*FSOURCES*/…/*FENDSOURCES*/.
The tech dataset (data/merge.py, /*EVENTS*/…/*END*/) is not touched.

    python3 -I data/merge_fitness.py
"""
import glob, json, os, re
from collections import Counter
from datetime import date
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode, unquote

HERE = os.path.dirname(os.path.abspath(__file__))
FIT = os.path.join(HERE, "fitness")
HTML = os.path.join(os.path.dirname(HERE), "index.html")
UNTIL = date.fromordinal(date.today().toordinal() + 240).isoformat()   # last start date kept: about eight months, since races announce early
FROM = date.today().isoformat()
ARCHIVE_FROM = date.fromordinal(date.today().toordinal() - 365).isoformat()   # past events kept for the archive

DOMS = ["Marathon & Half", "5K/10K & Fun runs", "Trail & Ultra", "Run clubs & Group runs", "HYROX & Functional",
        "Obstacle races", "Tri & Duathlon", "Cycling", "Walks & Walkathons", "Swim & Open water", "Strength & CrossFit",
        "Racquet & Team tournaments"]
HOSTS = [("playmatches", "Playmatches"), ("playo", "Playo"), ("hudle", "Hudle"), ("khelomore", "KheloMore"), ("competitioncorner", "Competition Corner"), ("bookmyshow", "BookMyShow"), ("district.in", "District"), ("novarace", "NovaRace"), ("indiarunning", "IndiaRunning"), ("raceiq", "RaceIQ"), ("allevents", "Allevents"), ("konfhub", "Konfhub"), ("lu.ma", "Luma"), ("luma.com", "Luma"),
         ("meetup.com", "Meetup"), ("myraceindia", "MyRaceIndia"), ("ifinish", "iFinish"), ("fitpage", "Fitpage"),
         ("hyrox.com", "HYROX"), ("strava.com", "Strava"), ("eventbrite", "Eventbrite")]
KEYS = ["title", "date", "endDate", "time", "venue", "area", "organizer", "platform", "url", "domain", "tags", "price",
        "perks", "audience", "description", "confidence", "seenOn"]


def clean_url(u):
    if not u or not re.match(r"^https?://", str(u)): return None
    s = urlsplit(u.strip())
    if s.netloc in ("lu.ma", "www.lu.ma"): s = s._replace(netloc="luma.com")
    q = [(k, v) for k, v in parse_qsl(s.query) if not k.lower().startswith(("utm_", "fbclid", "gclid"))]
    return urlunsplit((s.scheme, s.netloc, s.path, urlencode(q), ""))


def plat_from_url(u):
    h = urlsplit(u).netloc.lower()
    return next((v for k, v in HOSTS if k in h), "Official site")


def norm_title(t):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"20[0-9][0-9]", "", t.lower()))[:18]


def load(p, default):
    try: return json.load(open(p, encoding="utf-8"))
    except FileNotFoundError: return default


CORR = {clean_url(k) or k: v for k, v in load(os.path.join(FIT, "corrections.json"), {}).items() if isinstance(v, dict)}
files = sorted(f for f in glob.glob(os.path.join(FIT, "crawl", "**", "*.json"), recursive=True)
               if not f.endswith(("_sources.json", "_corrections.json")))
# Links must go straight to the event or its registration page (see data/merge.py): listing sites are for discovery only.
LISTING_HOSTS = ("b2bangalore.com", "techsnap.in", "10times.com", "eventnews.in", "gracker.ai", "meetgrow.in", "bengaluru2go.in", "heapheaphurray.com", "happeningnext.com")
def is_listing(u):
    s = urlsplit(u); h = s.netloc.lower().removeprefix("www.")
    if any(h == x or h.endswith("." + x) for x in LISTING_HOSTS): return True
    return h.endswith("allevents.in") and not re.search(r"-tickets/\d+/?$", s.path)
dropped = []
out, seen = [], {}
arch, aseen = [], {}
for f in files:
    try: data = json.load(open(f, encoding="utf-8"))
    except Exception as e: print("bad json", f, e); continue
    print(os.path.relpath(f, FIT), len(data))
    for e in data:
        if not isinstance(e, dict) or not e.get("title") or not re.match(r"^\d{4}-\d{2}-\d{2}$", str(e.get("date") or "")): continue
        u = clean_url(e.get("url"))
        if not u or "townscript" in u: continue
        e["url"] = u
        if u in CORR:
            if CORR[u].get("cancelled"): continue
            e.update({k: v for k, v in CORR[u].items() if k != "cancelled"})
            e["url"] = clean_url(e["url"]) or u
        if is_listing(e["url"]):
            if (e.get("endDate") or e["date"]) >= FROM: dropped.append((e["date"], e["title"], e["url"]))
            continue
        past = (e.get("endDate") or e["date"]) < FROM
        if (past and e["date"] < ARCHIVE_FROM) or e["date"] > UNTIL: continue
        if e.get("domain") not in DOMS: print("  unknown category, skipped:", e.get("domain"), "·", e["title"]); continue
        e["platform"] = plat_from_url(e["url"])
        e = {k: e.get(k) for k in KEYS}
        e["tags"] = [str(t) for t in (e["tags"] or [])][:8]
        e["perks"] = [str(t) for t in (e["perks"] or [])][:6]
        e["seenOn"] = [str(t) for t in (e["seenOn"] or [])]
        if e["confidence"] not in ("high", "medium"): e["confidence"] = "medium"
        # recurring club runs share one page, so the URL alone isn't a key for them
        k1 = urlsplit(e["url"]).netloc.lower().removeprefix("www.") + unquote(urlsplit(e["url"]).path).rstrip("/").lower() + "|" + e["date"]
        k2 = norm_title(e["title"]) + e["date"]
        L, SEEN = (arch, aseen) if past else (out, seen)
        prev = SEEN.get(k1, SEEN.get(k2))
        if prev is not None:
            o = L[prev]
            for k, v in e.items():
                if not o.get(k) and v: o[k] = v
            o["seenOn"] = sorted(set(o["seenOn"] or []) | set(e["seenOn"]))
            if e["confidence"] == "high": o["confidence"] = "high"
            continue
        SEEN[k1] = SEEN[k2] = len(L); L.append(e)
out.sort(key=lambda e: (e["date"], e["title"]))

# archive: events that ended in the last 365 days, newest first (the site's "Past events" view loads it on demand)
os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "archive"), exist_ok=True)
arch.sort(key=lambda e: (e.get("endDate") or e["date"], e["title"]), reverse=True)
json.dump(arch, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "archive", "fitness.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("archive", len(arch))
for d in sorted(set(dropped)): print("dropped listing link (needs a direct page):", *d)
print("total", len(out))
print(Counter(e["domain"] for e in out)); print(Counter(e["platform"] for e in out)); print(Counter(e["confidence"] for e in out))

src = load(os.path.join(FIT, "sources.json"), {"sources": []})["sources"]
html = open(HTML, encoding="utf-8").read()
blob = json.dumps(out, ensure_ascii=False).replace("</", "<\\/")
sblob = json.dumps(src, ensure_ascii=False).replace("</", "<\\/")
for a, b, v in [("FEVENTS", "FEND", blob), ("FSOURCES", "FENDSOURCES", sblob)]:
    html, n = re.subn(rf"/\*{a}\*/.*?/\*{b}\*/", lambda m: f"/*{a}*/{v}/*{b}*/", html, flags=re.S)
    assert n == 1, f"marker /*{a}*/ not found once in index.html"
open(HTML, "w", encoding="utf-8").write(html)
