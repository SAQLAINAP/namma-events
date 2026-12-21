"""Event images: the share picture each organiser publishes for its own event page.

  python3 -I data/images.py            check upcoming events that have no answer yet (or a stale "none")
  python3 -I data/images.py --stats    just print coverage

Rules (why this is fine to show):
  * Only the picture the page itself offers for link previews (og:image / twitter:image), the same one chat apps
    and social sites show when the link is shared. Nothing else on the page is used.
  * Only from the event's own page (the url we already link to), and only when that site's robots.txt lets our
    crawler read the page. Pages marked noimageindex are skipped.
  * We store the address, never a copy: the picture loads from the organiser's own server, links back to the
    event, and the card falls back to a generated cover if the organiser removes it or refuses to serve it.
  * The image host's robots.txt must allow our crawler too (Meetup's, for one, only allows Twitter and Meta preview bots,
    so Meetup events get generated covers). A 4xx robots.txt means "no rules", per RFC 9309.
  * Never instagram.com or reddit.com pages. A site's own hotlink blocks are respected (no referrer tricks).
  * A picture used by 4 or more different events is a site-wide default, not the event's own: dropped.
  * Remove one on request: put the event url in data/images-blocked.json (a list) and rebuild.
  * When the event's own page can't give one (e.g. the ticket site blocks crawlers), data/images-alt.json may list
    other official pages for the SAME event (organiser or another ticket seller, never listings or news): the first
    that passes every rule above supplies the picture. Artist home pages and festival-wide pages don't count.

Answers live in data/images.json: {event_url: {"img": url-or-null, "checked": "YYYY-MM-DD", "why": "..."}}.
build_site.py copies "img" onto each event in the pages and feeds.
"""
import concurrent.futures as cf, html, json, os, re, sys, threading, time, urllib.request, urllib.robotparser
from datetime import date, timedelta
from urllib.parse import urljoin, urlsplit

D = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(D)
CACHE = os.path.join(D, "images.json"); BLOCKED = os.path.join(D, "images-blocked.json"); ALT = os.path.join(D, "images-alt.json")
UA = "namma-tech-events-hunter/1.1"
NEVER = ("instagram.com", "reddit.com")
RETRY_NONE_DAYS = 14       # a page with no picture is asked again after this long
RETRY_BLOCKED_DAYS = 3     # ...sooner when the site refused us (403/429), which is often temporary
TODAY = date.today().isoformat()

def feeds():
    """Every upcoming event url, from the pages the site is built from."""
    out = []
    ix = open(os.path.join(ROOT, "index.html"), encoding="utf-8").read()
    lv = open(os.path.join(ROOT, "live.html"), encoding="utf-8").read()
    for src, a, b in ((ix, "EVENTS", "END"), (ix, "FEVENTS", "FEND"), (lv, "LEVENTS", "LEND")):
        m = re.search(r"/\*%s\*/(.*?)/\*%s\*/" % (a, b), src, re.S)
        if m: out += json.loads(m.group(1).replace("<\\/", "</"))
    return [e for e in out if e.get("url") and (e.get("endDate") or e.get("date") or "9999") >= TODAY]

_robots, _rlock, _host_last, _hlock = {}, threading.Lock(), {}, threading.Lock()
def allowed(url):
    s = urlsplit(url); root = f"{s.scheme}://{s.netloc}"
    with _rlock:
        rp = _robots.get(root)
        if rp is None:
            rp = urllib.robotparser.RobotFileParser()
            try:
                req = urllib.request.Request(root + "/robots.txt", headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=15) as r:
                    rp.parse(r.read(200_000).decode("utf-8", "replace").splitlines())
            except urllib.error.HTTPError as e:   # RFC 9309: a 4xx robots.txt means no rules; 5xx means assume "no"
                rp.parse([] if 400 <= e.code < 500 and e.code != 429 else ["User-agent: *", "Disallow: /"])
            except Exception:
                rp.parse(["User-agent: *", "Disallow: /"])
            _robots[root] = rp
    return rp.can_fetch(UA, url)

def polite(host):   # at most one request per second to the same site
    with _hlock:
        wait = _host_last.get(host, 0) + 1.0 - time.time(); _host_last[host] = max(time.time(), _host_last.get(host, 0) + 1.0)
    if wait > 0: time.sleep(wait)

NOT_EVENT = re.compile(r"logo[^/]*$|/logos?/|/ai-banners?/", re.I)   # a site logo or a listing site's auto banner isn't the event's picture
META = re.compile(r"<meta\b[^>]*>", re.I)
ATTR = re.compile(r'([a-zA-Z:_-]+)\s*=\s*("([^"]*)"|\'([^\']*)\')')
def share_image(page, base):
    tags = {}
    for t in META.findall(page[:400_000]):
        a = {k.lower(): (dq if full.startswith('"') else sq) for k, full, dq, sq in ATTR.findall(t)}
        key = (a.get("property") or a.get("name") or "").lower(); val = a.get("content")
        if key and val and key not in tags: tags[key] = html.unescape(val.strip())
    if "noimageindex" in tags.get("robots", "").lower(): return None, "page says noimageindex"
    for k in ("og:image:secure_url", "og:image", "og:image:url", "twitter:image", "twitter:image:src"):
        if tags.get(k):
            u = urljoin(base, tags[k])
            if u.startswith("http://"): u = "https://" + u[7:]     # pages are https; most image hosts serve both
            if not u.startswith("https://") or re.search(r"\.(svg|ico)(\?|$)", u, re.I): continue
            if NOT_EVENT.search(urlsplit(u).path): return None, "share image is only a logo"
            return u, k
    return None, "no share image"

def check(url):
    host = urlsplit(url).netloc.lower()
    if any(host == h or host.endswith("." + h) for h in NEVER): return {"img": None, "why": "site not used"}
    try:
        if not allowed(url): return {"img": None, "why": "robots.txt says no"}
        polite(host)
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
        with urllib.request.urlopen(req, timeout=20) as r:
            if "html" not in (r.headers.get("Content-Type") or ""): return {"img": None, "why": "not a web page"}
            page = r.read(600_000).decode(r.headers.get_content_charset() or "utf-8", "replace"); base = r.geturl()
    except urllib.error.HTTPError as e: return {"img": None, "why": f"page {e.code}"}
    except Exception as e: return {"img": None, "why": f"page unreachable ({type(e).__name__})"}
    img, why = share_image(page, base)
    if not img: return {"img": None, "why": why}
    ih = urlsplit(img).netloc.lower()
    if any(ih == h or ih.endswith("." + h) for h in NEVER): return {"img": None, "why": "image on a site not used"}
    try:   # make sure it's really a picture and the host serves it to others (no referrer: what a fresh visitor gets)
        if not allowed(img): return {"img": None, "why": "image host's robots.txt says no"}
        polite(ih)
        req = urllib.request.Request(img, method="HEAD", headers={"User-Agent": UA})
        with urllib.request.urlopen(req, timeout=15) as r:
            ct = r.headers.get("Content-Type") or ""
            if ct and not ct.startswith(("image/", "binary/octet-stream", "application/octet-stream")): return {"img": None, "why": f"share image is {ct.split(';')[0]}"}
    except urllib.error.HTTPError as e:
        if e.code not in (403, 405): return {"img": None, "why": f"image {e.code}"}   # some CDNs refuse HEAD but serve GET
    except Exception: return {"img": None, "why": "image unreachable"}
    return {"img": img, "why": why}

def check_with_alt(url, alt):
    res = check(url)
    if res.get("img"): return res
    for page in alt.get(url, []):
        r = check(page)
        if r.get("img"): return {"img": r["img"], "why": f"{r['why']} of {urlsplit(page).netloc} (same event; own page: {res['why']})", "via": page}
    return res

def main():
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    alt = json.load(open(ALT)) if os.path.exists(ALT) else {}
    evs = feeds(); urls = sorted({e["url"] for e in evs})
    if "--stats" not in sys.argv:
        stale = (date.today() - timedelta(days=RETRY_NONE_DAYS)).isoformat()
        stale_b = (date.today() - timedelta(days=RETRY_BLOCKED_DAYS)).isoformat()
        def due(u):
            c = cache.get(u)
            if c is None: return True
            if c.get("img"): return False
            if u in alt and c.get("checked", "") < TODAY and not c.get("altTried"): return True
            return c.get("checked", "") < (stale_b if re.match(r"page (403|429)", c.get("why", "")) else stale)
        todo = [u for u in urls if due(u)]
        print(f"{len(urls)} upcoming event pages, {len(todo)} to check")
        with cf.ThreadPoolExecutor(8) as ex:
            for i, (u, res) in enumerate(zip(todo, ex.map(lambda u: check_with_alt(u, alt), todo)), 1):
                cache[u] = dict(res, checked=TODAY, **({"altTried": True} if u in alt else {}))
                if i % 25 == 0: print(f"  {i}/{len(todo)}"); json.dump(cache, open(CACHE, "w"), indent=0, sort_keys=True)
        json.dump(cache, open(CACHE, "w"), indent=0, sort_keys=True)
    have = [u for u in urls if (cache.get(u) or {}).get("img")]
    why = {}
    for u in urls:
        w = (cache.get(u) or {}).get("why", "unchecked") if not (cache.get(u) or {}).get("img") else "ok"
        why[w] = why.get(w, 0) + 1
    print(f"pictures for {len(have)} of {len(urls)} upcoming events")
    for w, n in sorted(why.items(), key=lambda x: -x[1]): print(f"  {n:4d}  {w}")

if __name__ == "__main__":
    main()
