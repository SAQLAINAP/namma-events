import json, re, sys, os
from urllib.parse import urlsplit, urlunsplit, parse_qsl, urlencode, unquote
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "crawl")
HTML = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "index.html")
files = ["v2_conferences.json", "v2_ticketing.json", "v2_luma_meetup.json", "v2_communities.json", "v2_aggregators.json", "events_luma_meetup.json", "events_ticketing.json", "events_conferences.json", "events_aggregators.json", "events_communities.json", "events_vendors.json", "v3_luma_meetup.json", "v3_ticketing.json", "v3_aggregators.json", "v4_vendor_manual.json", "v4_vendors_data.json", "v4_vendors_security.json", "v5/luma_meetup.json", "v5/ticketing.json", "v5/aggregators.json", "v5/communities.json", "v5/conferences.json", "v5/vendors.json"]
# daily scheduled refreshes write data/crawl/daily/<YYYY-MM-DD>-<slice>.json; they come last so existing entries win
import glob as _g
files += sorted(os.path.relpath(f, D) for f in _g.glob(os.path.join(D, "daily", "*.json")) if not f.endswith(("_corrections.json", "_sources.json")))
from datetime import date as _d, timedelta as _td
TODAY = _d.today().isoformat(); UNTIL = (_d.today() + _td(days=150)).isoformat()
ARCHIVE_FROM = (_d.today() - _td(days=365)).isoformat()   # past events kept for the archive
PLATS = {"Bengaluru2Go","Techsnap","Jamao","Kure-Cal","Luma","Meetup","Eventbrite","Konfhub","Townscript","Allevents","Devfolio","Unstop","HasGeek","Commudle","GDG Community","Official site","Other"}
DOMS = {"AI & ML","Cloud & DevOps","Data","Dev & Web","Security","Web3","Product & Design","Startups","Hardware & IoT","Enterprise"}

def clean_url(u):
    if not u or not re.match(r"^https?://", u): return None
    s = urlsplit(u.strip())
    if s.netloc in ("lu.ma", "www.lu.ma"): s = s._replace(netloc="luma.com")
    q = [(k, v) for k, v in parse_qsl(s.query) if not k.lower().startswith("utm_")]
    return urlunsplit((s.scheme, s.netloc, s.path, urlencode(q), ""))

def plat_from_url(u, p):
    h = urlsplit(u).netloc.lower()
    for k, v in [("lu.ma","Luma"),("luma.com","Luma"),("meetup.com","Meetup"),("eventbrite","Eventbrite"),("konfhub","Konfhub"),("townscript","Townscript"),("allevents","Allevents"),("devfolio","Devfolio"),("unstop","Unstop"),("hasgeek","HasGeek"),("commudle","Commudle"),("gdg.community.dev","GDG Community"),("techsnap","Techsnap"),("jamao","Jamao"),("kure-cal","Kure-Cal"),("bengaluru2go","Bengaluru2Go")]:
        if k in h: return v
    return p if p in PLATS else "Other"

def norm_title(t):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"20[0-9][0-9]", "", t.lower()))[:18]

CORR = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "corrections.json")))
import glob  # per-crawl corrections (date/venue moves, cancellations, real registration links)
# older v* fixes first, then daily ones in date order, so the newest correction wins
for cf in sorted(glob.glob(os.path.join(D, "v*", "*_corrections.json")))+sorted(glob.glob(os.path.join(D, "daily", "*_corrections.json"))):
    try:
        for k, v in json.load(open(cf)).items():
            if k.startswith("http") and isinstance(v, dict): CORR.setdefault(clean_url(k) or k, {}).update(v)
    except Exception as e: print("bad corrections", cf, e)
# Links must go straight to the event or its registration page, never to another event directory.
# Listing sites are for discovery only: a correction (data/corrections.json or a daily *_corrections.json)
# can swap in the direct page; anything still pointing at a listing is dropped.
LISTING_HOSTS = ("b2bangalore.com", "techsnap.in", "10times.com", "eventnews.in", "gracker.ai", "meetgrow.in", "bengaluru2go.in", "heapheaphurray.com", "happeningnext.com")
def is_listing(u):
    s = urlsplit(u); h = s.netloc.lower().removeprefix("www.")
    if any(h == x or h.endswith("." + x) for x in LISTING_HOSTS): return True
    # Allevents sells some events itself (".../<slug>-tickets/<id>"): that page is the registration page. Other Allevents pages are copies.
    return h.endswith("allevents.in") and not re.search(r"-tickets/\d+/?$", s.path)
dropped = []
out, seen = [], {}
arch, aseen = [], {}
for f in files:
    p = os.path.join(D, f)
    if not os.path.exists(p):
        print("missing", f); continue
    try: data = json.load(open(p))
    except Exception as e: print("bad json", f, e); continue
    print(f, len(data))
    for e in data:
        if not isinstance(e, dict) or not e.get("title") or not re.match(r"^\d{4}-\d{2}-\d{2}$", str(e.get("date") or "")): continue
        u = clean_url(e.get("url"))
        if not u or "townscript" in u: continue
        if f.startswith("events_") and e.get("confidence") != "high": continue  # older crawl: keep only verified leftovers
        e["url"] = u
        done, off = set(), False
        while u in CORR and u not in done:   # a correction can move the link, and the new link can have its own correction
            done.add(u)
            if CORR[u].get("cancelled"): off = True; break
            e.update({k: v for k, v in CORR[u].items() if k != "cancelled"})
            u = e["url"] = clean_url(e["url"]) or u
        if off: continue
        if is_listing(u):
            if (e.get("endDate") or e["date"]) >= TODAY: dropped.append((e["date"], e["title"], u))
            continue
        e["platform"] = plat_from_url(u, e.get("platform"))
        if e.get("domain") not in DOMS: e["domain"] = "Dev & Web"
        past = (e.get("endDate") or e["date"]) < TODAY
        if (past and e["date"] < ARCHIVE_FROM) or e["date"] > UNTIL: continue
        e = {k: e.get(k) for k in ["title","date","endDate","time","venue","area","organizer","platform","url","domain","tags","price","perks","audience","description","confidence","seenOn"]}
        e["tags"] = [str(t) for t in (e["tags"] or [])][:8]
        e["perks"] = [str(t) for t in (e["perks"] or [])][:6]
        k1 = urlsplit(u).netloc.lower().removeprefix("www.") + unquote(urlsplit(u).path).rstrip("/").lower()
        k2 = norm_title(e["title"]) + e["date"]
        L, SEEN = (arch, aseen) if past else (out, seen)
        prev = SEEN.get(k1) or SEEN.get(k2)
        if prev is not None:
            o = L[prev]
            for k, v in e.items():
                if not o.get(k) and v: o[k] = v
            if e.get("confidence") == "high": o["confidence"] = "high"
            continue
        SEEN[k1] = SEEN[k2] = len(L); L.append(e)
out.sort(key=lambda e: e["date"])

# archive: events that ended in the last 365 days, newest first (the site's "Past events" view loads it on demand)
os.makedirs(os.path.join(os.path.dirname(os.path.abspath(__file__)), "archive"), exist_ok=True)
arch.sort(key=lambda e: (e.get("endDate") or e["date"], e["title"]), reverse=True)
json.dump(arch, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "archive", "tech.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=0)
print("archive", len(arch))
for d in sorted(set(dropped)): print("dropped listing link (needs a direct page):", *d)
print("total", len(out))
from collections import Counter
print(Counter(e["domain"] for e in out)); print(Counter(e["platform"] for e in out))
html = open(HTML).read()
blob = json.dumps(out, ensure_ascii=False).replace("</", "<\\/")
src = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sources.json")))["sources"]
sblob = json.dumps(src, ensure_ascii=False).replace("</", "<\\/")
html = re.sub(r"/\*SOURCES\*/.*?/\*ENDSOURCES\*/", lambda m: "/*SOURCES*/" + sblob + "/*ENDSOURCES*/", html, flags=re.S)
html = re.sub(r"/\*EVENTS\*/.*?/\*END\*/", lambda m: "/*EVENTS*/" + blob + "/*END*/", html, flags=re.S)
open(HTML, "w").write(html)
