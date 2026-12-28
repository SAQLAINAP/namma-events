"""Hunt for Bengaluru tech events that live only on company websites.

The idea is to look for the traces an event leaves behind:
  1. its URL         -> city / region / yyyymm tokens inside an /events/-like path
  2. its sitemap     -> companies list every event page in sitemap.xml, often with lastmod
  3. its page text   -> date + IST time + Bengaluru venue + "Register" button all on one page
  4. its siblings    -> a roadshow page for Mumbai/Singapore implies a Bengaluru twin
  5. search dorks    -> the same patterns, written as web-search queries

Usage:
  python3 -I data/hunt.py sitemap clickhouse.com rubrik.com   # scan sitemaps, then score candidate pages
  python3 -I data/hunt.py hub https://www.rubrik.com/community/h4r-events   # sites without a sitemap
  python3 -I data/hunt.py page <url> [<url>...]               # score pages
  python3 -I data/hunt.py siblings <url>                      # swap the city in an event URL, probe each twin
  python3 -I data/hunt.py series                              # run `siblings` on every seed in data/series.json
  python3 -I data/hunt.py annual                              # yearly flagships at a fixed address (data/series.json): any new date?
  python3 -I data/hunt.py organisers [tech|fitness]            # organisers who keep hosting events but have no source of their own
  python3 -I data/hunt.py health                              # sources that block us or are gone, which otherwise look like "nothing new"
  python3 -I data/hunt.py listing <url> [<url>...]            # calendars that list title/date/city as text (agencies, communities)
  python3 -I data/hunt.py dorks [Company ...]                 # print web-search queries
  python3 -I data/hunt.py social [tech|fitness|all]           # web-search queries for public X / Reddit / Instagram posts
  python3 -I data/hunt.py social-score <results.txt> [...]    # regex-score saved search results; print leads + registration links
  python3 -I data/hunt.py keywords [fitness] [--json]          # keyword-combination web searches for small fitness events (open web
                                                              # + search snippets from Instagram / X / Reddit), score with social-score
See data/HUNTING.md for the reasoning behind each pattern.
"""
import json, re, sys, gzip, html
from datetime import date
from urllib.request import Request, urlopen
from urllib.parse import urlsplit

# An honest, self-identifying agent: never pose as a browser or another tool to get past a block.
# events.sap.com answers 403 to scripts: read SAP's India event finder in the browser instead. Its data feed under
# /bin/sapdx/ is off limits in sap.com's robots.txt.
UA = {"User-Agent": "namma-tech-events-hunter/1.1 (+https://saqlainap.github.io/namma-events/)"}
TODAY = date.today()

# --- 1. URL fingerprints ---------------------------------------------------
CITY = r"(bengaluru|bangalore|blr|bengalore|bglr)"
# regional event series often carry a region code instead of (or next to) the city
REGION = r"(apj|apac|asean|india|in-?en|south-?asia)"
# path segments companies use for event pages
EVENT_PATH = (r"/(events?|event-detail|webinars?|community|user-?groups?|meetups?|roadshows?|summits?|"
              r"world-?tour|tour|huddles?|h4r-events|workshops?|bootcamps?|forums?|connect|live|days?|"
              r"roundtables?|dinners?|hackathons?|labs?|immersion-?days?|on-?tour|road-?to|unpacked|[a-z]*fest)[/_-]")
# 202611, 2026-11, 2026/11, nov-2026, dec26, 26nov ...
MONTHS = "jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec"
SLUG_DATE = rf"(20\d\d[-_/]?(0[1-9]|1[0-2])|({MONTHS})[-_]?(20)?\d\d|\d\d?[-_]?({MONTHS}))"

RX_CITY = re.compile(CITY, re.I)
RX_REGION = re.compile(rf"(^|[/_-]){REGION}([/_-]|$)", re.I)
RX_EVENT = re.compile(EVENT_PATH, re.I)
RX_SLUGDATE = re.compile(SLUG_DATE, re.I)


def url_score(u):
    """How likely a URL is a Bengaluru event page (0-6), from the URL alone."""
    p = urlsplit(u).path.lower()
    s = 0
    if RX_CITY.search(p): s += 3
    if RX_EVENT.search(p + "/"): s += 1
    if RX_REGION.search(p): s += 1
    if RX_SLUGDATE.search(p): s += 1
    return s


# --- 3. Page-text fingerprints ---------------------------------------------
# Real Bengaluru venues: an event page often names the venue but not the city.
VENUES = (r"aloft|cessna business park|embassy (golf links|tech village|manyata)|manyata|bagmane|rmz ecospace|"
          r"ecoworld|prestige tech park|sheraton grand|brigade gateway|itc gardenia|itc windsor|taj (mg road|west end|yeshwantpur)|"
          r"jw marriott|conrad|hilton|radisson blu|shangri-la|the leela|lalit ashok|vivanta|novotel|courtyard|hyatt|"
          r"biec|ktpo|nimhans convention|bangalore international centre|iisc|wework|91springboard|cowrks|bhive|"
          r"koramangala|indiranagar|hsr layout|whitefield|outer ring road|\bORR\b|bellandur|marathahalli|domlur|"
          r"electronic city|hebbal|mg road|ulsoor|halasuru|yeshwanthpur|kadubeesanahalli|sarjapur")
RX_VENUE = re.compile(VENUES, re.I)
RX_DATE = re.compile(rf"\b(\d{{1,2}}(st|nd|rd|th)?\s+({MONTHS})[a-z]*,?\s+20\d\d|({MONTHS})[a-z]*\.?\s+\d{{1,2}}(st|nd|rd|th)?,?\s+20\d\d|20\d\d-\d\d-\d\d)", re.I)
RX_TIME = re.compile(r"\b\d{1,2}(:\d\d)?\s?(am|pm)\b|\b\d{1,2}:\d\d\b", re.I)
RX_IST = re.compile(r"\bIST\b|GMT\s?\+\s?5:30|UTC\s?\+\s?5:30|\+05:30|Asia/Kolkata", re.I)
RX_CTA = re.compile(r"register( now| here)?|save (your|my) (seat|spot)|rsvp|request (an )?invite|book (your|a) (seat|spot)|reserve (your|a) (seat|spot)|sign up|get tickets", re.I)
RX_INPERSON = re.compile(r"in[- ]person|venue|agenda|networking|dinner|lunch|snacks|drinks|hands[- ]on", re.I)
RX_ONLINE = re.compile(r"\b(webinar|virtual|online event|zoom|livestream only|on-demand)\b", re.I)
RX_JSONLD = re.compile(r'"@type"\s*:\s*"(\w*Event)"', re.I)
RX_LOCALITY = re.compile(r'"location"\s*:\s*[\[{][^\]]{0,600}?"addressLocality"\s*:\s*"(bengaluru|bangalore)', re.I | re.S)


# recordings, blogs and press pages mention cities and dates but are not upcoming events
RX_NOT_EVENT_PATH = re.compile(r"/(videos?|blog|resources|recordings?|on-?demand|press|news|case-stud|customers?|stories|podcasts?|careers?|jobs?)/", re.I)


RX_STARTDATE = re.compile(r'"startDate"\s*:\s*"(20\d\d-\d\d-\d\d)')


def page_date(text, raw=""):
    """The event's date: JSON-LD startDate if present, else the first date in the visible text."""
    from datetime import datetime
    m = RX_STARTDATE.search(raw)
    if m: return datetime.strptime(m.group(1), "%Y-%m-%d").date()
    m = RX_DATE.search(text)
    if not m: return None
    t = re.sub(r"(st|nd|rd|th)\b", "", m.group(0)).replace(",", " ").replace(".", " ")
    t = re.sub(r"\s+", " ", t).strip()
    for f in ("%d %b %Y", "%d %B %Y", "%b %d %Y", "%B %d %Y", "%Y-%m-%d"):
        try: return datetime.strptime(t.title() if f != "%Y-%m-%d" else t, f).date()
        except ValueError: pass
    try: return datetime.strptime(t[:3].title() + " " + " ".join(t.split()[1:]), "%b %d %Y").date()
    except ValueError: return None


def page_score(raw, url=""):
    """Score an HTML page. >=6 is almost always a real in-person Bengaluru event."""
    # drop menus, headers and footers: their "Latest: …" dates and office addresses aren't the event's
    body = re.sub(r"(?is)<(script|style|nav|header|footer)[^>]*>.*?</\1>", " ", raw)
    text = html.unescape(re.sub(r"<[^>]+>", " ", body))
    head = (_title(raw) or "") + " " + url + " " + " ".join(re.findall(r"(?is)<h1[^>]*>(.*?)</h1>", raw))
    # the event's own block: the first ~1500 chars of visible text, where date + venue normally sit
    lead = text[:1500] if len(text) < 4000 else text[: len(text) // 2]
    hits = {
        "city": bool(RX_CITY.search(head)) or bool(RX_CITY.search(lead)),
        "venue": bool(RX_VENUE.search(lead)),
        "date": bool(RX_DATE.search(text)),
        "time": bool(RX_TIME.search(text)),
        "ist": bool(RX_IST.search(raw)),
        "cta": bool(RX_CTA.search(text)),
        "in_person": bool(RX_INPERSON.search(text)),
        "jsonld_event": bool(RX_JSONLD.search(raw)),
        "jsonld_blr": bool(RX_LOCALITY.search(raw)),
    }
    s = (3 * hits["city"] + 2 * hits["venue"] + hits["date"] + hits["time"] + hits["ist"] + hits["cta"]
         + hits["in_person"] + hits["jsonld_event"] + 2 * hits["jsonld_blr"])
    if RX_ONLINE.search(text) and not hits["venue"]: s -= 2
    if url and RX_NOT_EVENT_PATH.search(urlsplit(url).path): s -= 4
    d = page_date(text, raw)
    if d and d < TODAY: s = min(s - 4, 2)   # already happened: never an EVENT
    if not d and any(int(y) < TODAY.year for y in re.findall(r"20\d\d", head)):
        s = min(s, 3)                       # no date, but the title/URL names a past year (e.g. "Open House 2025")
    return s, hits, d, _title(raw)


def _title(raw):
    m = re.search(r"(?is)<title[^>]*>(.*?)</title>", raw)
    return html.unescape(m.group(1)).strip()[:120] if m else None


def fetch(u, limit=3_000_000):
    return fetch_full(u, limit)[0]


def fetch_full(u, limit=3_000_000):
    """(text, final URL after redirects)."""
    try:
        with urlopen(Request(u, headers=UA), timeout=20) as r:
            b = r.read(limit)
            final = r.geturl()
    except Exception as e:
        # a corporate proxy (e.g. Zscaler) re-signs HTTPS; Python then fails every fetch, which looks like a block
        if "CERTIFICATE_VERIFY_FAILED" in str(e):
            sys.exit("TLS verification failed for every site? A corporate proxy may be re-signing HTTPS.\n"
                     "Export its root certificate from Keychain and run with SSL_CERT_FILE=<bundle.pem>.")
        raise
    if u.endswith(".gz") or b[:2] == b"\x1f\x8b":
        b = gzip.decompress(b)
    return b.decode("utf-8", "replace"), final


# A missing page often answers 200: it redirects to a "page no longer found" page or the site's home page
# (discover.splunk.com does this). Judge by where we landed and what the title says, never by the status alone.
RX_NOTFOUND = re.compile(r"not found|no longer (found|available)|page (doesn.t|does not) exist|\b404\b|page unavailable|oops", re.I)


def soft_404(raw, asked, final):
    a, f = urlsplit(asked), urlsplit(final)
    if f.path.rstrip("/").lower() != a.path.rstrip("/").lower() and (f.path in ("", "/") or RX_NOTFOUND.search(f.path)):
        return True
    # cloud.google.com answers 200 and puts "404. Page Not Found" in a later <title>: check every title and the h1
    heads = re.findall(r"(?is)<title[^>]*>(.*?)</title>", raw) + re.findall(r"(?is)<h1[^>]*>(.*?)</h1>", raw)[:1]
    return any(RX_NOTFOUND.search(html.unescape(re.sub(r"<[^>]+>", " ", h))) for h in heads)


# --- 2. Sitemaps -------------------------------------------------------------
def sitemap_urls(domain, cap=60):
    """All <loc> URLs (with lastmod) reachable from a domain's sitemap(s)."""
    roots = []
    for base in (f"https://{domain}", f"https://www.{domain}"):
        try:
            roots += re.findall(r"(?im)^sitemap:\s*(\S+)", fetch(base + "/robots.txt"))
        except Exception:
            pass
        if roots: break
    roots = roots or [f"https://{domain}/sitemap.xml", f"https://www.{domain}/sitemap.xml"]
    seen, out, queue = set(), [], list(roots)
    while queue and len(seen) < cap:
        sm = queue.pop(0)
        if sm in seen: continue
        seen.add(sm)
        try:
            x = fetch(sm)
        except Exception:
            continue
        is_index = bool(re.search(r"<sitemapindex", x[:3000], re.I))
        if is_index:
            # company sign-up hosts (rsvp.servicenow.com, events.databricks.com) give every event its own small site:
            # the index is a list of <host>/<event>/sitemap.xml, so the event's address is right there. Don't crawl them all.
            sites = re.findall(r"<loc>\s*(https?://[^/\s]+/[^/\s]+/)sitemap\.xml\s*</loc", x)
            if len(sites) >= 20:
                out += [(html.unescape(u), None) for u in sites]
                continue
        for block in re.split(r"(?i)<(?:url|sitemap)\s*>", x)[1:]:
            mod = re.search(r"<lastmod>\s*(.*?)\s*</lastmod\s*>", block, re.S)
            for loc in re.findall(r"<loc>\s*(.*?)\s*</loc\s*>", block, re.S):
                loc = html.unescape(loc)
                if is_index:
                    # nested sitemap index: only follow children that may hold events
                    if re.search(r"event|webinar|communit|page|post|extend|sitemap[-_]?\d*\.xml", loc, re.I) or len(queue) < 5:
                        queue.append(loc)
                else:
                    out.append((loc, mod.group(1)[:10] if mod else None))
    return out


def past_year(u):
    """A slug that names only earlier years (AISummitBengaluru2025) is an old edition."""
    ys = [int(y) for y in re.findall(r"(?<!\d)20[2-3]\d(?!\d)", urlsplit(u).path)]
    return bool(ys) and max(ys) < TODAY.year


def cmd_sitemap(domains):
    for d in domains:
        urls = sitemap_urls(d)
        cands = sorted({u for u, _ in urls if not RX_NOT_EVENT_PATH.search(urlsplit(u).path)
                        and not past_year(u) and (url_score(u) >= 3 or (RX_EVENT.search(urlsplit(u).path + "/") and RX_REGION.search(u)))})
        print(f"\n## {d}: {len(urls)} sitemap URLs, {len(cands)} look like Bengaluru/India event pages")
        for u in cands[:40]:
            try:
                s, h, dt, t = page_score(fetch(u), u)
            except Exception as e:
                print(f"  ?  {u}  ({e.__class__.__name__})"); continue
            flag = "EVENT" if s >= 6 else "maybe" if s >= 4 else "no"
            print(f"  {flag:5} score={s:2} date={dt!s:10} {t!s:60.60} {u}")


def cmd_page(urls):
    for u in urls:
        s, h, dt, t = page_score(fetch(u), u)
        print(f"score={s} date={dt} title={t}\n  {', '.join(k for k, v in h.items() if v)}\n  {u}")


def cmd_hub(urls):
    """Crawl an events/community index page and score every event-looking link on it."""
    for hub in urls:
        try:
            raw = fetch(hub)
        except Exception as e:
            # some sites (e.g. rubrik.com) refuse scripted requests: open them in a real browser instead
            print(f"\n## {hub}: blocked ({getattr(e, 'code', e.__class__.__name__)}) - read it in the browser and run `page` on the links")
            continue
        host = urlsplit(hub).netloc
        links = {html.unescape(h) for h in re.findall(r'href="([^"#]+)"', raw)}
        links = {("https://" + host + l) if l.startswith("/") else l for l in links}
        base = urlsplit(hub).path.rstrip("/")
        links = sorted(l for l in links if urlsplit(l).netloc.removeprefix("www.") == host.removeprefix("www.")
                       and l.rstrip("/") != hub.rstrip("/") and not RX_NOT_EVENT_PATH.search(urlsplit(l).path)
                       and (urlsplit(l).path.startswith(base + "/") or RX_EVENT.search(urlsplit(l).path)))
        print(f"\n## {hub}: {len(links)} event-looking links"
              + ("  (0 often means the cards are drawn by JavaScript: use the browser)" if not links else ""))
        for u in links[:60]:
            try:
                s, h, dt, t = page_score(fetch(u), u)
            except Exception as e:
                print(f"  ?  {u}  ({e.__class__.__name__})"); continue
            flag = "EVENT" if s >= 6 else "maybe" if s >= 4 else "no"
            print(f"  {flag:5} score={s:2} date={dt!s:10} {t!s:60.60} {u}")


# --- 4. Sibling probing ------------------------------------------------------
OTHER_CITIES = (r"(mumbai|new-?delhi|delhi|gurgaon|gurugram|noida|hyderabad|chennai|pune|kolkata|ahmedabad|"
                r"singapore|sydney|melbourne|auckland|tokyo|seoul|jakarta|kuala-?lumpur|manila|bangkok|ho-?chi-?minh|hong-?kong|dubai|riyadh|"
                r"london|paris|berlin|munich|amsterdam|madrid|milan|stockholm|zurich|new-?york|san-?francisco|toronto|sao-?paulo|"
                r"bengaluru|bangalore)")
MONTH_NAMES = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"]


def cmd_siblings(urls):
    """Replace the city in an event URL with Bengaluru spellings and see which pages exist."""
    for u in urls:
        if not re.search(OTHER_CITIES, u, re.I):
            print(f"no city token in {u}"); continue
        orig = re.search(OTHER_CITIES, u, re.I).group(0)
        cities = ["bengaluru", "bangalore", "blr"]
        # match the original's capitalisation (London_ -> Bangalore_). Bengaluru and Bangalore are both always
        # tried: Splunk's page is Bangalore_conf_unpacked.html while its title says Bengaluru.
        cities = [c.title() if orig[:1].isupper() else c.upper() if orig.isupper() else c for c in cities]
        variants = [re.sub(OTHER_CITIES, c, u, count=1, flags=re.I) for c in cities]
        # tours often give each city its own month (mumbai-december, bengaluru-february): try every month too
        mon = re.search("|".join(MONTH_NAMES), u, re.I)
        if mon:
            variants += [re.sub(mon.group(0), m if mon.group(0).islower() else m.title(), v, count=1)
                         for v in variants[:2] for m in MONTH_NAMES if m != mon.group(0).lower()]
        for v in dict.fromkeys(variants):
            if v == u: continue
            try:
                raw, final = fetch_full(v)
                if soft_404(raw, v, final):
                    print(f"  --  soft404 ({_title(raw)!s:.40})  {v}"); continue
                if len(re.sub(r"<[^>]+>", "", raw).strip()) < 300 and re.search(r"coming[ -_]?soon", raw, re.I):
                    print(f"  SOON  placeholder page: a Bengaluru stop is planned but not announced  {v}"); continue
                s, h, dt, t = page_score(raw, v)
                print(f"  HIT score={s} date={dt} {t!s:.60}  {v}")
            except Exception as e:
                print(f"  --  {getattr(e, 'code', e.__class__.__name__)}  {v}")


def cmd_series():
    """Probe the Bengaluru twin of every known city-series page (data/series.json)."""
    import os
    seeds = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "series.json")))
    for sd in seeds["seeds"]:
        print(f"\n## {sd['name']}  ({sd['url']})")
        cmd_siblings([sd["url"]])


# --- 4a. Yearly flagships ----------------------------------------------------
# Some big events reuse one address every year (aws.amazon.com/events/ai_conclave/). The company's events index may
# never link to it, and nothing in the URL changes, so the only trace is a new date on a page we already know.
def cmd_annual():
    """Re-read every fixed-address yearly event and report upcoming dates that aren't in the library yet."""
    import os
    here = os.path.dirname(os.path.abspath(__file__))
    seeds = json.load(open(os.path.join(here, "series.json")))["annual"]
    listed = json.load(open(os.path.join(os.path.dirname(here), "docs", "events.json")))["events"]
    for sd in seeds:
        u = sd["url"]
        try: raw, final = fetch_full(u)
        except Exception as e: print(f"  BLOCKED {getattr(e, 'code', e.__class__.__name__)}  {sd['name']}  {u}"); continue
        if soft_404(raw, u, final): print(f"  GONE     {sd['name']}  {u}"); continue
        body = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", raw)
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", body)))
        found = {}
        for m in RX_DATE.finditer(text):
            d = page_date(m.group(0))
            around = text[max(0, m.start() - 160):m.end() + 160]
            # a touring event's page lists other cities too: keep only dates that sit next to Bengaluru
            if d and d >= TODAY and (not sd.get("tour") or RX_CITY.search(around)): found.setdefault(d, around)
        for m in RX_STARTDATE.finditer(raw):
            d = date.fromisoformat(m.group(1))
            if d >= TODAY and not sd.get("tour"): found.setdefault(d, "startDate in the page data")
        if not found: print(f"  waiting  {sd['name']}: no upcoming date yet  {u}"); continue
        d = min(found); key = re.compile(sd["match"], re.I)
        hit = [e for e in listed if key.search(e["title"]) and e["date"] >= TODAY.isoformat()]
        if any(e["date"] <= d.isoformat() <= (e.get("endDate") or e["date"]) for e in hit): print(f"  listed   {sd['name']}: {d}  {u}")
        elif re.search(r"will not go ahead|cancell?ed|postponed|decided to pause", found[d], re.I): print(f"  OFF      {sd['name']}: {d} looks called off  {u}\n             {found[d].strip()[:300]}")
        elif (d - TODAY).days > 150: print(f"  later    {sd['name']}: {d}, beyond the 150 days we list  {u}")
        # read the quoted text before adding: the date can be a ticket deadline rather than the event
        else: print(f"  {'CHECK   ' if hit else 'NEW     '} {sd['name']}: {d}" + (f" (library has {hit[0]['date']})" if hit else "") + f"  {u}\n             {found[d].strip()[:300]}")


# --- 4c. Recurring organisers -------------------------------------------------
# New sources come from organisers who host again and again (a Luma calendar, a Meetup group, their own events page),
# never from one-off event sites. Every crawl we ever saved shows who those are: rank organisers by how many distinct
# dates they ran, and drop the ones a source already covers. Then find each one's calendar/group page and add it.
PLATFORM_HOSTS = {"luma.com", "lu.ma", "meetup.com", "konfhub.com", "unstop.com", "eventbrite.com", "eventbrite.co.uk",
                  "district.in", "in.bookmyshow.com", "allevents.in", "townscript.com", "devfolio.co", "commudle.com",
                  "hasgeek.com", "playo.co", "playmatches.com", "offlyn.life", "aroundu.in", "instagram.com", "forms.gle",
                  "docs.google.com", "linkedin.com", "x.com", "twitter.com", "youtube.com"}

def cmd_organisers(args):
    import glob, os
    from collections import defaultdict
    here = os.path.dirname(os.path.abspath(__file__))
    mode = (args or ["tech"])[0]
    crawl = os.path.join(here, "fitness", "crawl") if mode == "fitness" else os.path.join(here, "crawl")
    reg = json.load(open(os.path.join(here, "fitness", "sources.json") if mode == "fitness" else os.path.join(here, "sources.json")))["sources"]
    host = lambda u: (urlsplit(u or "").hostname or "").lower().removeprefix("www.")
    covered_hosts = {host(x["url"]) for x in reg} - PLATFORM_HOSTS
    covered_text = " ".join((x["name"] + " " + x.get("note", "") + " " + x["url"]).lower() for x in reg)
    norm = lambda o: re.sub(r"\s+", " ", re.sub(r"\(.*?\)|[^a-z0-9 &.+-]", " ", (o or "").lower())).strip()
    seen = defaultdict(lambda: {"dates": set(), "hosts": defaultdict(int), "name": ""})
    for f in glob.glob(os.path.join(crawl, "**", "*.json"), recursive=True):
        if f.endswith("_corrections.json"): continue
        try: rows = json.load(open(f, encoding="utf-8"))
        except Exception: continue
        if not isinstance(rows, list): continue
        for e in rows:
            if not isinstance(e, dict): continue
            k = norm(e.get("organizer"))
            if len(k) < 3 or re.match(r"^(not stated|not listed|tbc|unknown|various|multiple)", k): continue
            r = seen[k]; r["name"] = r["name"] or e.get("organizer"); r["dates"].add(e.get("date")); r["hosts"][host(e.get("url"))] += 1
    rows = []
    for k, r in seen.items():
        own = [h for h in r["hosts"] if h and h not in PLATFORM_HOSTS]
        short = k.split(" - ")[0].strip()   # "BangPypers - Bangalore Python Users Group" -> "bangpypers"
        if any(h in covered_hosts for h in own) or (len(short) > 4 and short in covered_text): continue
        if len(r["dates"]) >= 3: rows.append((len(r["dates"]), r["name"], dict(sorted(r["hosts"].items(), key=lambda x: -x[1])[:3])))
    print(f"{len(rows)} recurring {mode} organisers without a source (3+ distinct dates in past crawls). Find each one's")
    print("Luma calendar / Meetup group / own events page, check it has upcoming Bengaluru events, then add it:")
    for n, name, hosts in sorted(rows, reverse=True)[:40]: print(f"  {n:3d} dates  {name[:60]:60s}  {hosts}")


# --- 4b. Text listings -------------------------------------------------------
# Event agencies (StrategINK runs MongoDB/Google Cloud/IBM roundtables) and communities (GrowthX hosts
# Lenskart's hiring hackathon) list events as plain text blocks: title, date, city. The vendor's own site
# often has no page. Find every block that names Bengaluru next to a date, and print it with its link.
def cmd_health():
    """One request per source (tech, fitness, live): print those that don't answer. Skips ones noted as browser only."""
    import os
    from concurrent.futures import ThreadPoolExecutor
    D = os.path.dirname(os.path.abspath(__file__)); todo = []
    for mode, f in (("tech", "sources.json"), ("fitness", "fitness/sources.json"), ("live", "live/sources.json")):
        for s in json.load(open(os.path.join(D, f)))["sources"]:
            if "browser only" not in (s["name"] + " " + (s.get("note") or "")).lower(): todo.append((mode, s))

    def probe(x):
        try:
            with urlopen(Request(x[1]["url"], headers=UA), timeout=12) as r: return x, r.status
        except Exception as e:
            return x, getattr(e, "code", None) or e.__class__.__name__
    bad = [r for r in ThreadPoolExecutor(16).map(probe, todo) if r[1] != 200]
    for (mode, s), why in bad: print(f"  {why!s:12} {mode:8} {s['name'][:50]:50} {s['url']}")
    print(f"{len(todo)} sources asked, {len(bad)} didn't answer. 403 = blocks us (read it in the browser and add 'Browser only' to its note), "
          "404 = moved (find the new page), 429/timeout = try again later.")


def cmd_listing(urls):
    for u in urls:
        try:
            raw = fetch(u)
        except Exception as e:
            print(f"\n## {u}: blocked ({getattr(e, 'code', e.__class__.__name__)})"); continue
        body = re.sub(r"(?is)<(script|style|nav|header|footer)[^>]*>.*?</\1>", " ", raw)
        # keep each block's first link so the hit can be opened
        parts = re.split(r'(?i)(<a\s[^>]*href="[^"]+"[^>]*>)', body)
        lines, link = [], None
        for p in parts:
            m = re.match(r'(?i)<a\s[^>]*href="([^"]+)"', p)
            if m: link = html.unescape(m.group(1)); continue
            for ln in html.unescape(re.sub(r"<[^>]+>", "\n", p)).splitlines():
                if ln.strip(): lines.append((ln.strip(), link))
        host = urlsplit(u).scheme + "://" + urlsplit(u).netloc
        seen, n = set(), 0
        print(f"\n## {u}")
        for i, (ln, lk) in enumerate(lines):
            # the city can be a line of its own ("Bengaluru"), or sit inside the title or venue line
            # ("14th India DevOps Show 2027 - Bengaluru", "Radisson Blu, Bangalore") as on Quantic and ETCIO
            if len(ln) > 200 or not RX_CITY.search(ln): continue
            alone = bool(re.fullmatch(rf"(?i)[\w .&-]{{0,30}}?,? ?{CITY}(,? (karnataka|india))*", ln.strip(" ,.|·>")))
            # walk out from the city line: the nearest date (same line, above, then just below) belongs to this block
            near = [lines[i]] + lines[max(0, i - 4): i][::-1] + lines[i + 1: i + 4]
            d = next((page_date(w) for w, _ in near if RX_DATE.search(w) and page_date(w)), None)
            if not d or d < TODAY: continue
            above = lines[max(0, i - 4): i][::-1]
            cands = ([] if alone else [(ln, lk)]) + above
            title, lk = next(((w, l) for w, l in cands if not RX_DATE.search(w) and len(w.strip("> ")) > 12), ("?", lk))
            title = title.strip("> ")
            if lk and lk.startswith("/"): lk = host + lk
            if (title, d) in seen: continue
            seen.add((title, d)); n += 1
            print(f"  {d}  {title[:70]:70}  {lk or ''}")
        if not n: print("  no upcoming Bengaluru blocks (if the page is drawn by JavaScript, use the browser)")


# --- 5. Search dorks ---------------------------------------------------------
def dorks(companies):
    y, nxt = TODAY.year, TODAY.year + 1
    mon = TODAY.strftime("%B")
    general = [
        f'inurl:events (inurl:bengaluru OR inurl:bangalore) {y}',
        f'(inurl:bengaluru OR inurl:bangalore) (inurl:user-group OR inurl:roadshow OR inurl:huddle OR inurl:world-tour OR inurl:summit) {y}',
        f'"Bengaluru" "Register now" "{mon} {y}" -site:luma.com -site:meetup.com -site:allevents.in',
        f'"Bangalore" ("user group" OR "huddle" OR "roadshow" OR "immersion day") "{y}" "register"',
        f'"GMT+5:30" "Register" "{y}" (Bengaluru OR Bangalore) -site:luma.com',
        f'("Aloft" OR "Sheraton Grand" OR "ITC Gardenia" OR "JW Marriott" OR "Conrad") Bengaluru "{y}" (workshop OR meetup OR summit) register',
        f'("Embassy Golf Links" OR "Manyata" OR "Bagmane" OR "RMZ Ecospace") "{y}" (meetup OR workshop) register',
        f'site:splashthat.com (Bengaluru OR Bangalore)',
        f'site:goldcast.io (Bengaluru OR Bangalore) {y}',
        f'site:bevy.com (Bengaluru OR Bangalore)',
        f'site:cvent.com (Bengaluru OR Bangalore) {y}',
        f'site:zuddl.com (Bengaluru OR Bangalore) {y}',
        f'site:linkedin.com/events (Bengaluru OR Bangalore) {y}',
        f'"APJ" OR "APAC" roadshow {y} (Bengaluru OR Bangalore OR Mumbai OR Singapore) register',
        f'"India" "{y}" "world tour" OR "roadshow" OR "on tour" Bengaluru',
        f'"Bengaluru" "{nxt}" (summit OR "user conference") register',
        # agencies run vendors' roundtables; communities run companies' hackathons (see HUNTING.md, Dec 2026 misses)
        f'"in association with" (roundtable OR "executive dinner" OR summit) (Bengaluru OR Bangalore) "{mon} {y}"',
        f'"brought to you by" OR "powered by" (roundtable OR summit) Bengaluru "{y}" register -site:luma.com',
        f'("hiring hackathon" OR "hiring challenge" OR "build sprint") (Bengaluru OR Bangalore) "{y}" -site:unstop.com',
        f'"presented by" "powered by" hackathon (Bengaluru OR Bangalore) {y}',
        f'(".conf" OR "Unpacked" OR "Fest" OR "Live") (Bengaluru OR Bangalore) "{mon} {y}" register',
        f'site:linkedin.com/posts (Bengaluru OR Bangalore) ("roundtable" OR "hackathon") "{mon}" {y}',
    ]
    per = []
    for c in companies:
        dom = c.lower().replace(" ", "") + ".com"
        per += [
            f'site:{dom} (Bengaluru OR Bangalore) (event OR meetup OR workshop OR "user group")',
            f'"{c}" (Bengaluru OR Bangalore) ("{mon} {y}" OR "{y}") (meetup OR workshop OR roadshow OR huddle OR "user group") register',
        ]
    return general + per


# --- 6. social posts (X, Reddit, Instagram) --------------------------------
# Many small events are announced only in a post. We never scrape these sites (login walls, robots.txt):
# we run site-restricted web searches, save the results (title / url / snippet) to a text file, and score
# the text with regex. A lead only becomes an event once its own registration page (Luma, Meetup, Konfhub,
# District, Endorfin, a Google Form, the organiser's site) confirms date and venue.
SOCIAL_SITES = {"x": "(site:x.com OR site:twitter.com)", "reddit": "site:reddit.com", "instagram": "site:instagram.com"}
SOCIAL_TOPICS = {
    "tech": ['(meetup OR hackathon OR "build night" OR workshop OR "demo day")', '(AI OR LLM OR "GenAI" OR devs OR founders) (meetup OR mixer OR hackathon)',
             '("tech talk" OR "community meetup" OR "user group")', '(luma OR "lu.ma" OR meetup.com OR konfhub) (RSVP OR register)'],
    "fitness": ['("run club" OR "group run" OR "social run")', '(5K OR 10K OR "half marathon" OR marathon OR "trail run")',
                '(HYROX OR "fitness race" OR "obstacle race" OR cyclothon OR ride)', '(pickleball OR badminton OR "box cricket" OR football) tournament'],
}
REG_LINK = re.compile(r"https?://(?:www\.)?(?:lu\.ma|luma\.com|meetup\.com|konfhub\.com|district\.in|eventbrite\.[a-z.]+|endorfin\.run|"
                      r"forms\.gle|docs\.google\.com/forms|tally\.so|typeform\.com|commudle\.com|devfolio\.co|unstop\.com|hasgeek\.com|"
                      r"playo\.co|playmatches\.com|hudle\.in|strideclub\.in|novarace\.in|indiarunning\.com|"
                      r"offlyn\.life|letsrun\.co\.in|bibevents\.com|ifinish\.in|myraceindia\.com|insider\.in|in\.bookmyshow\.com/sports|"
                      r"rzp\.io|pages\.razorpay\.com|imjo\.in|instamojo\.com|zfrmz\.in|forms\.zohopublic\.in|backstage\.zoho\.in|"
                      r"sportvot\.com|youthsportz|racemart|stravas?\.com/clubs|strava\.app\.link)[^\s\"'<>)\]]*", re.I)
RX_WHEN = re.compile(rf"\b(\d{{1,2}}(st|nd|rd|th)?\s*({MONTHS})[a-z]*|({MONTHS})[a-z]*\s*\d{{1,2}}(st|nd|rd|th)?|\d{{1,2}}[/.-]\d{{1,2}}([/.-]\d{{2,4}})?|"
                     r"this (sat|sun|saturday|sunday|weekend|friday)|tomorrow|tonight|next (week|saturday|sunday))\b", re.I)
RX_INTENT = re.compile(r"\b(register|registration|rsvp|sign ?up|tickets?|join us|link in bio|limited (seats|spots)|spots? left|"
                       r"see you (there|at)|happening|we're hosting|hosting|meetup|hackathon|run club|group run|5k|10k|marathon|tournament)\b", re.I)
RX_PAST = re.compile(r"\b(recap|was (great|amazing|awesome)|thank(s| you) (for|to) (everyone|all) who|highlights from|last (week|month)'s|yesterday's)\b", re.I)
RX_NOISE = re.compile(r"\b(hiring|job opening|we are hiring|for sale|rent|flat|pg\b|roommate)\b", re.I)


# --- 7. keyword hunt (fitness) ---------------------------------------------
# Small runs (a brand x a run club x a café, a store's Sunday 5K) are often announced only on Instagram with a
# payment or form link. We combine what the event is, who hosts it, where, and when into plain web searches,
# plus domain-restricted searches whose SNIPPETS show Instagram / X / Reddit posts (never fetch those sites).
# Every lead must still be confirmed on its own registration or organiser page before it is listed.
KW_WHAT = ["5K run", "10K run", "fun run", "community run", "social run", "run club", "night run", "trail run", "half marathon",
           "santa run", "christmas run", "new year run", "resolution run", "republic day run", "run and rave", "run and brunch",
           "coffee run", "cyclothon", "group ride", "HYROX simulation", "fitness challenge", "obstacle run", "walkathon",
           "pickleball tournament", "padel tournament", "badminton tournament", "box cricket tournament", "aquathlon"]
KW_HOST = ["Decathlon", "Nike Run Club", "adidas Runners", "PUMA", "ASICS", "Skechers", "Cult.fit", "Strava", "brewery", "cafe",
           "Third Wave Coffee", "Blue Tokai", "Phoenix Marketcity", "Mall of Asia", "Nexus Mall", "Orion Mall"]
KW_WHERE = ["Cubbon Park", "Lalbagh", "Sankey Tank", "Hebbal", "Ulsoor", "Whitefield", "HSR Layout", "Koramangala", "Indiranagar",
            "JP Nagar", "Sarjapur", "Hennur", "Yelahanka", "Kanakapura Road", "Nandi Hills", "Electronic City"]
KW_REG = ['"register"', '"registration link"', '"link in bio"', "rzp.io OR pages.razorpay.com", "forms.gle", "lu.ma OR luma.com",
          "offlyn OR letsrun OR bibevents", "district.in OR bookmyshow"]
KW_SOCIAL = {"instagram.com": "Instagram", "x.com": "X"}   # the search tool cannot reach reddit.com (its robots block it)

RX_AREA = re.compile(r"\b(" + "|".join(re.escape(a) for a in KW_WHERE + ["MG Road", "Bellandur", "Marathahalli", "BTM", "Jayanagar",
    "Malleshwaram", "Banashankari", "Rajajinagar", "Hesaraghatta", "Devanahalli", "Bannerghatta"]) + r")\b", re.I)

def keyword_queries():
    """(query, allowed_domains or None) pairs. Seasonal words follow the calendar."""
    m0 = TODAY.strftime("%B"); m1 = date(TODAY.year + (TODAY.month == 12), TODAY.month % 12 + 1, 1).strftime("%B %Y")
    when = f'("{m0}" OR "{m1}" OR "this Sunday" OR "this Saturday")'
    seasonal = {12: ["Christmas", "New Year", "Santa"], 1: ["Republic Day", "Sankranti", "New Year"], 2: ["Valentine"],
                3: ["Holi", "Women's Day"], 4: ["Ugadi", "summer"], 5: ["summer", "May Day"]}.get(TODAY.month, [])
    out = []
    for h in KW_HOST: out.append((f'{h} (5K OR run OR "run club" OR ride OR tournament) Bengaluru {when}', None))
    for w in KW_WHAT: out.append((f'"{w}" (Bengaluru OR Bangalore) {when} register', None))
    for a in KW_WHERE: out.append((f'(5K OR 10K OR "fun run" OR "run club" OR cyclothon) "{a}" Bengaluru {when}', None))
    for r in KW_REG: out.append((f'(5K OR 10K OR run OR marathon OR tournament) Bengaluru {r} {m1.split()[1]}', None))
    for sea in seasonal:
        out.append((f'"{sea}" (run OR 5K OR ride OR walkathon OR tournament) Bengaluru {TODAY.year}', None))
        for dom in KW_SOCIAL: out.append((f'{sea} run Bengaluru 5K register', [dom]))
    for dom in KW_SOCIAL:
        for t in ["5K run Bengaluru register", "run club Bengaluru Sunday run", "fun run Bangalore registration open",
                  "cyclothon Bengaluru register", "HYROX Bengaluru simulation", "pickleball tournament Bengaluru register",
                  "Decathlon run Bengaluru", "trail run Bengaluru register"]:
            out.append((f"{t} {m1}", [dom]))
    return out

def social_queries(mode="all"):
    y, mon = TODAY.year, TODAY.strftime("%B")
    nxt = date(y + (TODAY.month == 12), TODAY.month % 12 + 1, 1).strftime("%B")
    out = []
    for m in (["tech", "fitness"] if mode == "all" else [mode]):
        for site in SOCIAL_SITES.values():
            for t in SOCIAL_TOPICS[m]:
                out.append(f'{site} (Bengaluru OR Bangalore) {t} ("{mon}" OR "{nxt}" OR "this Saturday" OR "this Sunday")')
        out.append(f'site:reddit.com/r/bangalore OR site:reddit.com/r/bengaluru ({"meetup OR hackathon OR event" if m == "tech" else "run OR running OR marathon OR tournament"}) {y}')
    return out


def social_score(text):
    """Split saved search results into blocks (blank-line separated) and score each one."""
    leads = []
    for block in re.split(r"\n\s*\n", text):
        b = block.strip()
        if not b: continue
        n, why = 0, []
        if RX_CITY.search(b) or RX_AREA.search(b): n += 2; why.append("city")
        if RX_WHEN.search(b): n += 2; why.append("date:" + RX_WHEN.search(b).group(0))
        if RX_INTENT.search(b): n += 1; why.append("intent")
        links = sorted(set(m.group(0).rstrip(".,") for m in REG_LINK.finditer(b)))
        if links: n += 3; why.append("reg-link")
        if RX_PAST.search(b): n -= 3; why.append("past")
        if RX_NOISE.search(b): n -= 2; why.append("noise")
        src = next((u for u in re.findall(r"https?://\S+", b) if re.search(r"(x|twitter|reddit|instagram)\.com", u)), "")
        leads.append((n, why, src, links, b.splitlines()[0][:140]))
    return sorted(leads, key=lambda x: -x[0])


def cmd_social_score(paths):
    for p in paths:
        for n, why, src, links, head in social_score(open(p, encoding="utf-8").read()):
            if n < 3: continue
            print(f"{n:>2}  {head}\n    {src}\n    {' '.join(why)}" + (f"\n    links: {' '.join(links)}" if links else ""))


if __name__ == "__main__":
    if len(sys.argv) < 2: sys.exit(__doc__)
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == "sitemap": cmd_sitemap(args)
    elif cmd == "page": cmd_page(args)
    elif cmd == "hub": cmd_hub(args)
    elif cmd == "siblings": cmd_siblings(args)
    elif cmd == "series": cmd_series()
    elif cmd == "annual": cmd_annual()
    elif cmd == "organisers": cmd_organisers(args)
    elif cmd == "listing": cmd_listing(args)
    elif cmd == "health": cmd_health()
    elif cmd == "dorks": print("\n".join(dorks(args)))
    elif cmd == "social": print("\n".join(social_queries(args[0] if args else "all")))
    elif cmd == "social-score": cmd_social_score(args)
    elif cmd == "keywords":
        qs = keyword_queries()
        print(json.dumps([{"q": q, "domains": d} for q, d in qs], indent=0) if "--json" in args else
              "\n".join(q + (f"   [domains: {','.join(d)}]" if d else "") for q, d in qs))
    else: sys.exit(__doc__)
