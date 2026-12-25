"""Build the static GitHub Pages site in ../docs from the app source (../index.html).

The app source is written for the claude.ai artifact viewer, which supplies the
document shell. This wraps it in a full HTML document and copies the icons.
"""
import hashlib, json, os, re, shutil
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs")
ASSETS = os.path.join(ROOT, "site-assets")
BASE = "https://saqlainap.github.io/namma-events/"

# clean paths (…/tech, …/live/show/…): on GitHub Pages relative links resolve from the site root whatever the address shows
BASE_TAG = """<script>(function(){if(/(\\.github\\.io|\\.localhost)$/.test(location.hostname)){var m=location.pathname.match(/^\\/[^/]+\\//);if(m){var b=document.createElement("base");b.href=m[0];document.head.appendChild(b);}}})();</script>"""
# …/tech, …/fitness/calendar, …/live/show/x: GitHub Pages has no rewrites, so 404.html and the tech|fitness|live folders
# send these to the right page as ?p=<path>, which then puts the clean address back
REDIRECT = """<script>(function(){var m=location.pathname.match(/^(\\/[^/]+\\/)(.*)$/);if(!m)return;var r=m[2].replace(/\\/+$/,""),s=r.split("/")[0];
if(/^(tech|fitness|live)$/.test(s)){document.documentElement.style.visibility="hidden";location.replace(m[1]+(s==="live"?"live.html":"")+"?p="+encodeURIComponent(r)+location.hash);}})();</script>"""
# event pictures (data/images.py): the organiser's own share image, by event url; data/images-blocked.json removes any on request
_IMG = json.load(open(os.path.join(ROOT, "data", "images.json"))) if os.path.exists(os.path.join(ROOT, "data", "images.json")) else {}
_IMG_BLOCK = set(json.load(open(os.path.join(ROOT, "data", "images-blocked.json")))) if os.path.exists(os.path.join(ROOT, "data", "images-blocked.json")) else set()
_IMG_USES = {}
for _u, _v in _IMG.items():
    if _v.get("img"): _IMG_USES.setdefault(_v["img"], set()).add(_u)
def with_images(text, a, b):
    """Put "img" on every event in the /*a*/[...]/*b*/ block of a page (and return the list)."""
    m = re.search(r"/\*%s\*/(.*?)/\*%s\*/" % (a, b), text, re.S)
    if not m: return text, None
    evs = json.loads(m.group(1).replace("<\\/", "</"))
    for e in evs:
        e.pop("img", None); i = (_IMG.get(e.get("url") or "") or {}).get("img")
        if i and e["url"] not in _IMG_BLOCK and len(_IMG_USES.get(i, ())) < 4: e["img"] = i   # 4+ events sharing one = a site default
    blob = json.dumps(evs, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    return text[:m.start(1)] + blob + text[m.end(1):], evs

src = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
src, events = with_images(src, "EVENTS", "END")
src, _fev = with_images(src, "FEVENTS", "FEND")
n = len(events)

# head-only pieces of the source move into <head>; everything after the stylesheet is the body
src = re.sub(r'<meta charset="utf-8">\s*', "", src)
src = re.sub(r"<title>.*?</title>\s*", "", src)
src = re.sub(r'<meta name="claude:viewport-fit-sides"[^>]*>\s*', "", src)
head_extra, body = src.split("</style>", 1)
head_extra += "</style>"

desc = f"{n} upcoming tech events in Bengaluru: browse by domain, registration platform, date and perks, with registration links for every event."
head = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
{BASE_TAG}
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Namma Tech Events</title>
<meta name="description" content="{desc}">
<link rel="canonical" href="{BASE}">
<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#17181b" media="(prefers-color-scheme: dark)">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="icon" href="favicon-48.png" type="image/png" sizes="48x48">
<link rel="icon" href="icon-192.png" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
<link rel="manifest" href="manifest.webmanifest">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Namma Tech Events">
<meta property="og:title" content="Namma Tech Events">
<meta property="og:description" content="{desc}">
<meta property="og:url" content="{BASE}">
<meta property="og:image" content="{BASE}og.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="Namma Tech Events">
<meta name="twitter:description" content="{desc}">
<meta name="twitter:image" content="{BASE}og.png">
<style>
:root{{color-scheme:light;padding-top:env(safe-area-inset-top,0px);padding-bottom:env(safe-area-inset-bottom,0px)}}
body{{margin:0;font:14px/1.4 system-ui,-apple-system,sans-serif}}
img{{max-width:100%}}
[hidden]{{display:none!important}}
</style>
"""

os.makedirs(OUT, exist_ok=True)
with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as f:
    f.write(head + head_extra + "\n</head>\n<body>\n" + body.strip() + "\n</body>\n</html>\n")

# QR encoder for the app's share-as-image card (bundled so it works offline); only present after `npm install`
_qr = os.path.join(ROOT, "node_modules", "qrcode-generator", "qrcode.js")
if os.path.exists(_qr):
    os.makedirs(os.path.join(OUT, "vendor"), exist_ok=True)
    shutil.copy(_qr, os.path.join(OUT, "vendor", "qrcode.js"))

for name in ["favicon.svg", "favicon-48.png", "apple-touch-icon.png", "icon-192.png", "icon-512.png", "icon-maskable-512.png", "og.png"]:
    shutil.copy(os.path.join(ASSETS, name), os.path.join(OUT, name))
# background runner for the app's new-event check (APK 1.3+); capacitor.config.json points at runners/namma-check.js
os.makedirs(os.path.join(OUT, "runners"), exist_ok=True)
shutil.copy(os.path.join(ASSETS, "runners", "namma-check.js"), os.path.join(OUT, "runners", "namma-check.js"))

json.dump({
    "name": "Namma Tech Events", "short_name": "Tech Events BLR",
    "description": desc, "start_url": "./", "scope": "./", "display": "standalone",
    "background_color": "#ffffff", "theme_color": "#ffffff",
    "icons": [
        {"src": "icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "icon-512.png", "sizes": "512x512", "type": "image/png"},
        {"src": "icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        {"src": "favicon.svg", "sizes": "any", "type": "image/svg+xml"},
    ],
}, open(os.path.join(OUT, "manifest.webmanifest"), "w"), indent=2)

# live data feed: the mobile app loads this at launch so it stays current without a new build
sources = json.loads(re.search(r"/\*SOURCES\*/(.*?)/\*ENDSOURCES\*/", src, re.S).group(1).replace("<\\/", "</"))
json.dump({"updated": date.today().isoformat(), "events": events, "sources": sources},
          open(os.path.join(OUT, "events.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))

# fitness mode's live feed (the app's Tech / Fitness switch); built by data/merge_fitness.py into /*FEVENTS*/ and /*FSOURCES*/
fit = re.search(r"/\*FEVENTS\*/(.*?)/\*FEND\*/", src, re.S)
if fit:
    fsources = json.loads(re.search(r"/\*FSOURCES\*/(.*?)/\*FENDSOURCES\*/", src, re.S).group(1).replace("<\\/", "</"))
    fevents = json.loads(fit.group(1).replace("<\\/", "</"))
    json.dump({"updated": date.today().isoformat(), "events": fevents, "sources": fsources},
              open(os.path.join(OUT, "events-fitness.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"fitness feed: {len(fevents)} events")

# Live (beta): a separate, unlisted page for big concerts and DJ nights, built by data/merge_live.py into live.html
_live = os.path.join(ROOT, "live.html")
if os.path.exists(_live):
    lsrc = open(_live, encoding="utf-8").read()
    lsrc, _lev = with_images(lsrc, "LEVENTS", "LEND")
    lev = json.loads(re.search(r"/\*LEVENTS\*/(.*?)/\*LEND\*/", lsrc, re.S).group(1).replace("<\\/", "</"))
    lsr = json.loads(re.search(r"/\*LSOURCES\*/(.*?)/\*LENDSOURCES\*/", lsrc, re.S).group(1).replace("<\\/", "</"))
    lsrc = re.sub(r'<meta charset="utf-8">\s*', "", lsrc)
    lsrc = re.sub(r"<title>.*?</title>\s*", "", lsrc)
    lhead, lbody = lsrc.split("</style>", 1)
    open(os.path.join(OUT, "live.html"), "w", encoding="utf-8").write(f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
{BASE_TAG}
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>Namma Live · beta</title>
<meta name="robots" content="noindex">
<meta name="description" content="Big concerts, DJ nights and music festivals in Bengaluru, with seat prices, a hype meter, resale watch and other cities.">
<meta name="theme-color" content="#e8ff3a">
<link rel="icon" href="favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="apple-touch-icon.png">
{lhead}</style>
</head>
<body>
{lbody.strip()}
</body>
</html>
""")
    json.dump({"updated": date.today().isoformat(), "events": lev, "sources": lsr},
              open(os.path.join(OUT, "events-live.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(f"live feed: {len(lev)} events")

# subscribable calendar of every upcoming event (Asia/Kolkata times, all-day when no time is listed)
from datetime import datetime, timedelta, timezone
IST = timezone(timedelta(hours=5, minutes=30))
def _start(e):
    t = str(e.get("time") or "")
    m = re.search(r"(\d{1,2})(?:[:.](\d{2}))?\s*([ap])\.?m", t, re.I)
    if m: h, mi = int(m.group(1)) % 12 + (12 if m.group(3).lower() == "p" else 0), int(m.group(2) or 0)
    else:
        m = re.search(r"\b([01]?\d|2[0-3])[:.]([0-5]\d)\b", t)
        if not m: return None
        h, mi = int(m.group(1)), int(m.group(2))
    return datetime.fromisoformat(e["date"]).replace(hour=h, minute=mi, tzinfo=IST)
def _esc(x): return str(x or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
def _fold(line):  # RFC 5545: 75-octet lines
    out, b = [], line.encode("utf-8")
    while len(b) > 75:
        cut = 75
        while (b[cut] & 0xC0) == 0x80: cut -= 1
        out.append(b[:cut].decode("utf-8")); b = b" " + b[cut:]
    out.append(b.decode("utf-8")); return "\r\n".join(out)
stamp = date.today().strftime("%Y%m%dT000000Z")  # one stamp per day, so rebuilds do not churn the files
def write_ics(events, fname, calname):
  cal = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Namma Tech Events//EN", "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
       f"X-WR-CALNAME:{calname}", "X-WR-TIMEZONE:Asia/Kolkata", "REFRESH-INTERVAL;VALUE=DURATION:PT12H", "X-PUBLISHED-TTL:PT12H"]
  for e in events:
      if (e.get("endDate") or e["date"]) < date.today().isoformat(): continue
      st = _start(e)
      cal += ["BEGIN:VEVENT", f"UID:{hashlib.md5(((e.get('url') or '') + e['title']).encode()).hexdigest()[:16]}-{e['date']}@nammatechevents", f"DTSTAMP:{stamp}"]
      if st: cal += [f"DTSTART:{st.astimezone(timezone.utc):%Y%m%dT%H%M%SZ}", f"DTEND:{(st + timedelta(hours=2)).astimezone(timezone.utc):%Y%m%dT%H%M%SZ}"]
      else:
          end = datetime.fromisoformat(e.get("endDate") or e["date"]) + timedelta(days=1)
          cal += [f"DTSTART;VALUE=DATE:{e['date'].replace('-', '')}", f"DTEND;VALUE=DATE:{end:%Y%m%d}"]
      cal += [f"SUMMARY:{_esc(e['title'])}", f"LOCATION:{_esc(', '.join(x for x in [e.get('venue'), e.get('area'), 'Bengaluru'] if x))}",
              f"DESCRIPTION:{_esc(chr(10).join(x for x in [e.get('description'), e.get('url') and 'Register: ' + e['url']] if x))}"]
      if e.get("url"): cal.append(f"URL:{e['url']}")
      cal.append("END:VEVENT")
  cal.append("END:VCALENDAR")
  open(os.path.join(OUT, fname), "w", encoding="utf-8", newline="").write("\r\n".join(_fold(l) for l in cal) + "\r\n")
write_ics(events, "events.ics", "Bengaluru tech events")
if fit: write_ics(fevents, "events-fitness.ics", "Bengaluru runs and races")

# archives of past events (data/archive/*.json, written by the merge scripts), loaded by the "Past events" views
for _m in ("tech", "fitness", "live"):
    _p = os.path.join(ROOT, "data", "archive", f"{_m}.json")
    if os.path.exists(_p):
        json.dump({"updated": date.today().isoformat(), "events": json.load(open(_p, encoding="utf-8"))},
                  open(os.path.join(OUT, f"archive-{_m}.json"), "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
open(os.path.join(OUT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\nSitemap: {BASE}sitemap.xml\n")
open(os.path.join(OUT, "sitemap.xml"), "w").write(
    f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    f"  <url><loc>{BASE}</loc><lastmod>{date.today().isoformat()}</lastmod><changefreq>daily</changefreq></url>\n</urlset>\n")
open(os.path.join(OUT, ".nojekyll"), "w").write("")
open(os.path.join(OUT, "404.html"), "w", encoding="utf-8").write(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">{REDIRECT}<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Page not found, Namma Tech Events</title><link rel="icon" href="{BASE}favicon.svg" type="image/svg+xml">
<style>:root{{--bg:#fff;--ink:#000;--ink-2:#50545c;--accent:#000;--on:#fff}}
@media (prefers-color-scheme:dark){{:root{{--bg:#17181b;--ink:#fff;--ink-2:#bcc0c8;--accent:#fff;--on:#17181b;color-scheme:dark}}}}
body{{margin:0;min-height:100vh;display:grid;place-items:center;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,sans-serif;padding:24px}}
main{{max-width:420px;text-align:center}} h1{{font-size:28px;margin:16px 0 6px}} p{{color:var(--ink-2);margin:0 0 20px}}
a{{display:inline-block;background:var(--accent);color:var(--on);text-decoration:none;font-weight:600;padding:10px 18px;border-radius:10px}}</style></head>
<body><main><img src="{BASE}favicon.svg" width="56" height="56" alt=""><h1>Page not found</h1><p>That link doesn't lead anywhere. The full event library is on the home page.</p><a href="{BASE}">Browse events</a></main></body></html>
""")
# small real pages for the three main paths: a 200 with a proper share preview, then on into the app
for seg, title, sub in (("tech", "Namma Tech Events", desc),
                        ("fitness", "Namma Miles, fitness events", "Runs, rides, treks and races in Bengaluru, with registration links."),
                        ("live", "Namma Live · beta", "Big concerts, DJ nights and music festivals in Bengaluru, with seat prices and a hype meter.")):
    os.makedirs(os.path.join(OUT, seg), exist_ok=True)
    open(os.path.join(OUT, seg, "index.html"), "w", encoding="utf-8").write(f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">{REDIRECT}
<meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title>
<meta name="description" content="{sub}"><link rel="canonical" href="{BASE}{seg}">
<meta property="og:type" content="website"><meta property="og:title" content="{title}"><meta property="og:description" content="{sub}">
<meta property="og:url" content="{BASE}{seg}"><meta property="og:image" content="{BASE}og.png"><meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="{BASE}favicon.svg" type="image/svg+xml"></head>
<body><noscript><a href="{BASE}{'live.html' if seg == 'live' else '?mode=' + seg}">Open {title}</a></noscript></body></html>
""")
# app updates: the mobile app downloads these pages from here and runs them (see "updates from the website" in index.html).
# The version is a hash of the files, so a rebuild that changes nothing keeps it; minBuild and the newest APK come from data/app.json.
APP = json.load(open(os.path.join(ROOT, "data", "app.json")))
WEB_FILES = ["index.html", "live.html", "vendor/qrcode.js", "favicon.svg", "manifest.webmanifest"]
WEB_FILES = [p for p in WEB_FILES if os.path.exists(os.path.join(OUT, p))]
_rd = lambda p: open(os.path.join(OUT, p), encoding="utf-8").read()
ver = hashlib.sha256("\n".join(p + "\0" + _rd(p) for p in WEB_FILES).encode()).hexdigest()[:12]
_ix = _rd("index.html")
assert _ix.count('/*WEBVER*/"dev"/*ENDWEBVER*/') == 1, "WEB_VER marker missing from index.html"
open(os.path.join(OUT, "index.html"), "w", encoding="utf-8").write(_ix.replace('/*WEBVER*/"dev"/*ENDWEBVER*/', f'/*WEBVER*/"{ver}"/*ENDWEBVER*/'))
json.dump({"web": {"version": ver, "minBuild": APP["web"]["minBuild"],
                   "files": [{"path": p, "sha256": hashlib.sha256(_rd(p).encode()).hexdigest()} for p in WEB_FILES]},
           "apk": APP["apk"]}, open(os.path.join(OUT, "app-update.json"), "w"), indent=1)
print(f"app pages {ver} ({len(WEB_FILES)} files)")
print(f"built docs/ with {n} events")
