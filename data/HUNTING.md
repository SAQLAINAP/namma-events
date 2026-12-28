# Hunting events that aren't on Luma or Meetup

Some events never appear on Luma, Meetup or the Bengaluru listing sites. They live only on a company's own website, such as ClickHouse's "The Agentic Data Stack" (26 Nov 2026) or Rubrik's "Practitioner Huddle" (18 Dec 2026).

This note covers how to find them on purpose. Every event leaves traces; you look for the trace, not for the event.

`data/hunt.py` does most of this automatically.

## The working assumptions

1. **An office means events.** A software company with an engineering or sales office in Bengaluru runs events here, typically 2–6 a year. Any company with a Bengaluru R&D centre is worth checking.
2. **Events come in series.** Companies run named programmes in several cities: a roadshow, a world tour, a user group, a huddle. If the Mumbai, Singapore or Sydney stop exists, assume a Bengaluru stop exists or is coming.
3. **The season is predictable.** Quarter-end (Nov–Dec, Feb–Mar) and the weeks around big product launches are dense. The typical company meetup is a Thursday from 6 to 9 pm, at a hotel or the company's own office near ORR, Whitefield or Manyata.
4. **The page is built to sell seats.** A real event page has a date, a time in IST, a venue and a call to action, all close together near the top. Recordings, blogs and press releases mention cities and dates but lack the call to action and the future date.

## The traces, strongest first

### 1. The URL

Companies put the city, the region and the month straight into the address:

```
clickhouse.com/company/events/202611-APJ-Bengaluru-The-Agentic-Data-Stack
                       └ /events/  └ yyyymm └ region └ city
rubrik.com/community/h4r-events/risk-readiness-resilience-ai-age
                     └ programme hub ("Huddle for Resilience")
miro.com/events/miro-innovation-and-ai-workspace-roadshow-bangalore/
freshworks.com/partner-day-2026-bangalore/
```

Patterns (in `hunt.py`):

| Signal | Regex |
|---|---|
| City | `(bengaluru\|bangalore\|blr\|bengalore\|bglr)` |
| Region code | `(apj\|apac\|asean\|india\|south-?asia)` |
| Event-like path | `/(events?\|community\|user-?groups?\|meetups?\|roadshows?\|summits?\|world-?tour\|huddles?\|workshops?\|roundtables?\|immersion-?days?\|road-?to)[/-]` |
| Month in slug | `20\d\d[-_/]?(0[1-9]\|1[0-2])` (e.g. 202611) or `nov[-_]?26` |
| **Not** an event | `/(videos?\|blog\|resources\|recordings?\|on-demand\|press\|news\|case-stud\|careers)/` |

A URL with the city plus an event-like path is a near-certain hit.

### 2. The sitemap

Most company sites list every page in `sitemap.xml`; its location is in `robots.txt`. Scanning it with the URL patterns finds every city event at once, including ones not yet linked from the events page.

Result on clickhouse.com: 2,628 URLs became 11 candidates, which became the 2 real upcoming Bengaluru events. Those are the one you named and a 10 Dec one we'd never seen.

```bash
python3 -I data/hunt.py sitemap clickhouse.com
```

### 3. The page fingerprint

When the URL doesn't name the city (Rubrik's doesn't), the page text has to. The score adds up these signals:

| Signal | Points | What it matches |
|---|---|---|
| City in the title, URL, `<h1>` or opening text | 3 | not a "more events" sidebar |
| Bengaluru venue in the opening text | 2 | Aloft, Cessna Business Park, Manyata, Bagmane, Embassy Golf Links, Sheraton Grand, ITC Gardenia, Conrad, WeWork, Koramangala, ORR, Bellandur… |
| Date | 1 | `26 Nov 2026`, `Nov 26, 2026`, `2026-11-26` |
| Time | 1 | `6:00pm` |
| IST marker | 1 | `IST`, `GMT+5:30`, `+05:30`, `Asia/Kolkata` (often only in the page source) |
| Call to action | 1 | `Register now`, `Save your seat`, `RSVP`, `Request an invite` |
| In-person words | 1 | `agenda`, `venue`, `networking`, `dinner`, `hands-on` |
| Structured data `"@type":"Event"` | 1 | |
| Structured data `"addressLocality":"Bengaluru"` | 2 | |
| Online-only, with no venue | −2 | |
| Recording or blog path | −4 | |
| Date already passed | −4 | |

A score of 6 or more is an event; 4–5 means look by hand.

- **Venue names do a lot of the work.** Company pages often name only the hotel or office, and the hotel gives away the city.
- **The IST marker is the quiet giveaway.** ClickHouse's page says `6:00 PM GMT+5:30` and carries `Asia/Kolkata` in its source.

```bash
python3 -I data/hunt.py page <url>
python3 -I data/hunt.py hub <events-index-url>   # score every child link of an events page
```

### 4. Siblings

Take a known event in another city and swap in Bengaluru. ClickHouse's December observability workshop runs in Melbourne on 8 Dec, Sydney on 9 Dec and Bengaluru on 10 Dec, all under the same slug with only the city changed.

```bash
python3 -I data/hunt.py siblings https://clickhouse.com/company/events/202612-APJ-Sydney-Logs-Metrics-Traces-at-Scale
```

### 5. Programme names: the vocabulary

General searches like "Bangalore event December" drown in listing sites. What found Rubrik was its own programme name, "Practitioner Huddle" ("Huddle for Resilience", H4R).

Each company names its event series, and the name is the key to search on:

| Kind | Names to search with Bengaluru or Bangalore |
|---|---|
| Roadshows and tours | "World Tour", "Roadshow", "On Tour", "Road to …", "City Tour", "Summit India", "Forum India" |
| Community | "User Group", "Huddle", "Community Day", "Meetup", "Chapter", "Circle", "Champions" |
| Hands-on | "Immersion Day", "Workshop", "Bootcamp", "Hands-on Lab", "Build Day", "Jam" |
| Executive | "Executive Roundtable", "CXO Dinner", "CISO Forum", "Leadership Breakfast", "Data for Breakfast" |
| Partners | "Partner Day", "Partner Summit" |
| Briefings and festivals | "Unpacked", "… Fest", "… Live", "Executive Assembly", "Hiring Hackathon", "Build Sprint" |
| Known names | ClickHouse "Open House" · Rubrik "Huddle for Resilience" · Snowflake "Data for Breakfast", "World Tour" · Databricks "Data + AI World Tour" · AWS "Community Day", "Immersion Day" · Google "Cloud Summit", "DevFest" · Salesforce "World Tour", "Agentforce World Tour" · Freshworks "Partner Day" · Pega "PegaFest" · Splunk ".conf Unpacked" · StrategINK "Agenticon", "AI Next" · Miro "AI Workspace Roadshow" · MongoDB ".local" · Elastic "ElasticON" · Confluent "Data in Motion Tour" · Microsoft "AI Tour" |

The search pattern is:

```
"<Company>" + ("<programme name>") + (Bengaluru OR Bangalore) + "<Month> <Year>"
```

### 6. Search queries ("dorks")

These are the patterns above written as search queries. `hunt.py dorks [Company…]` prints them for the current month. The most useful:

```
inurl:events (inurl:bengaluru OR inurl:bangalore) 2026
"GMT+5:30" "Register" "2026" (Bengaluru OR Bangalore) -site:luma.com
("Aloft" OR "Sheraton Grand" OR "ITC Gardenia" OR "Conrad") Bengaluru 2026 (workshop OR meetup) register
site:splashthat.com (Bengaluru OR Bangalore)
site:goldcast.io (Bengaluru OR Bangalore) 2026
site:bevy.com (Bengaluru OR Bangalore)
"<Company>" (Bengaluru OR Bangalore) ("huddle" OR "user group" OR "roadshow") 2026 register
```

The `-site:` exclusions remove Luma, Meetup and AllEvents, which we already crawl, so only the hidden events are left.

### 7. Hosted event platforms

When a company's own site doesn't hold the page, its sign-up usually sits on a hosted event platform:

- Splash (`*.splashthat.com`)
- Goldcast
- Bevy (`*.bevy.com`, `gdg.community.dev`, `usergroups.<co>.com`)
- Cvent, Zuddl, Bizzabo, Hubilo, RainFocus

These pages carry the same fingerprint, so search each with `site:` plus the city.

## What the first sweep showed (Nov 2026, ~100 companies)

The 6 data and AI events this sweep found came from these routes, in order of yield:

1. **Community chapter pages on Bevy.** The address pattern is `usergroups.<company>.com/<city>/` or `community.<company>.com/...` (Snowflake, Databricks, Tableau, UiPath, Adobe). Each chapter page has an "Upcoming events" block. Visit the Bengaluru or Bangalore chapter directly instead of searching.
2. **Searching an events page's HTML for the city.** Many events pages embed every event as JSON or `data-location=` attributes, even when the cards are drawn by JavaScript. One `curl … | grep -i bengaluru` found Cockroach Connect, and a Yugabyte listing that turned out to be part of another organiser's show.
3. **City search on the company's event finder, in a browser.** Microsoft Reactor (`developer.microsoft.com/reactor/?search=bengaluru`) and BrowserStack StackConnect only show events after JavaScript runs. Reactor holds hands-on Bengaluru workshops that appear nowhere else.
4. **Searching the series name with the city.** "ObservabilityCON on the Road Bengaluru" and "Intuit India AI Summit" were found this way; general searches were not.
5. **Sitemaps are better for learning URL patterns than for finding new events.** A new event page often isn't in the sitemap for days. ClickHouse is the exception: its sitemap updates promptly.

Searching the hosted platforms by name (`site:splashthat.com`, `site:goldcast.io`) found nothing this round.

The security and enterprise sweep (about 150 company sitemaps) found 4 more events: Infoblox, Sonar, Atlassian Team on Tour and CISO6. It reached different conclusions:

6. **Bulk sitemap scans pay off when you run many at once.** Filtering every company's sitemap for `bangalore|bengaluru|blr` found Sonar's workshop, Infoblox, Cockroach, Wiz and Redis within minutes. Many of their events pages are drawn by JavaScript and look empty to a plain fetch, but the sitemap still lists the event pages. The two sweeps disagree because sitemaps are slow to add new pages but cheap to scan in bulk, so use them across many companies.
7. **Bevy community sites: use the monthly sitemap, not the API.** Since December 2026 robots.txt disallows `/api/`. Read `https://<host>/sitemap-events-YYYY-MM.xml` instead: it lists every event by month, with the city in the chapter part of the address. The older API notes below are kept for reference only; don't call it. `/api/search/chapter/?q=bangalore` returns the Bengaluru chapter, and `/api/event/?chapter=<id>&status=Live` lists its upcoming events. Don't use `/api/search/?result_types=chapter&q=…`: it ignores the query and returns chapters near New York. Each event page's structured data then gives the date and venue. This covered UiPath, Snowflake, Splunk, Tableau, Salesforce, MuleSoft, Adobe and Atlassian ACE.
8. **The web search tool ignores `OR`, `site:` and `inurl:`.** The search queries above work in Google, but through the tool, plain descriptive phrasing did better, for example "company/events Bengaluru December 2026 in-person APJ".
9. **Some pages only show real content in a browser.** Infoblox sent a placeholder page to curl; the date, venue and agenda appeared only in the browser.
10. **Big security companies hold their India stops between January and April.** Palo Alto, Zscaler, Commvault, Veeam and Nutanix had nothing open in Nov–Dec. Re-check their event pages in January.

Many companies (Databricks, Confluent, Elastic, Redis, GitLab, Cloudflare and others) had no Bengaluru event in the window; their last ones were earlier in 2026. That fits assumption 3: they hold one or two big city stops a year, so check them every fortnight rather than expecting a steady flow.

### Fixes after the 30 Nov run

The vendor crawl found seven weaknesses in `hunt.py`, all now fixed:

- **TLS failures looked like site blocks.** On an office network a proxy such as Zscaler re-signs HTTPS, so Python rejects every site. The script now says so and stops. Run it with `SSL_CERT_FILE=<bundle with the proxy's root certificate>`.
- **Sitemap indexes with odd formatting were partly skipped.** Tags split across lines, as on wiz.io, hid child sitemaps. The parser now reads every link in every block.
- **Event dates came from menus.** Dates and office addresses in menus, headers and footers no longer count. The structured-data `startDate` wins when present.
- **Publishers' addresses counted as Bengaluru venues.** AIM's office address made its Dallas and Tokyo pages score as Bengaluru events. The structured-data check now counts Bengaluru only when it is the event's location.
- **Past events still scored as events.** Past-dated pages, and undated pages whose title names a past year, are now capped below the event threshold.
- **Sibling probes:**
  - The city list now covers more of APAC, Europe and the Americas.
  - It matches the original URL's capitalisation, so it no longer makes duplicate requests that differ only in case.
  - It also tries every month name, because tours often give each city its own month (Mumbai in December, Bengaluru in February).
- **The `hub` command only followed links under the index's own path.** It now follows any same-site link that looks like an event page, and says when finding none probably means the page is drawn by JavaScript.

Guessing URLs works too. Atlassian's events page listed "Team for Builders: Bengaluru" without a link, and `events.atlassian.com/teamforbuilders-bengaluru` turned out to exist.

### Misses found by hand (9 Dec 2026)

Four Bengaluru events were missed. None of their pages was in `data/sources.json`, so no refresh ever looked at them:

| Event | Where it lived | Why it was missed | Trace that finds it |
|---|---|---|---|
| PegaFest Bangalore (8 Dec) | `pega.com/events/pegafest/bangalore` | Pega wasn't a source. Found a day late. | Programme name "PegaFest" plus a city path; the `/events` index lists every stop. |
| Splunk .conf26 Unpacked Bengaluru (16 Dec) | `discover.splunk.com/Bangalore_conf_unpacked.html` | Not linked from any index. The series page lists only EMEA cities. Only the Splunk user-group page was a source. | Siblings: London and Paris pages are `{City}_conf_unpacked.html`, so `Bangalore_` and `Mumbai_` exist too. "Bengaluru" in the name is a soft 404. Probe both spellings. |
| Lenskart Vision Hack (19 Dec) | `growthx.club/events/…` | GrowthX wasn't a source. The event was mostly posted on LinkedIn. | GrowthX's events index lists date and city as plain text. |
| StrategINK "From Data to Intelligence" roundtable (10 Dec) | `strategink.com/events/2026/roundtable/data-to-action` | StrategINK wasn't a source. The title doesn't mention its sponsors, MongoDB and Google Cloud. | StrategINK's `upcoming-events.php` lists title, date and city in one block. The slug has `/roundtable/`. |

Lessons (now built into `hunt.py`):

- **Event agencies run vendor events.** StrategINK, and companies like it, run roundtables and summits for IBM, AWS, MongoDB, Google Cloud and others. The vendor's own site often never lists them. Track the agency's calendar, not just the vendor.
- **Communities run company hackathons.** GrowthX hosts hiring hackathons for other companies. The company's own site has no page.
- **Probe city spellings.** Splunk uses `Bangalore` in the URL and `Bengaluru` in the title. Always probe both.
- **A soft 404 is a miss.** `discover.splunk.com` redirects unknown pages to "page no longer found" with status 200. Check the page title, not just the status code.
- **A "coming soon" page is an early signal.** `strategink.com/agenticon/2nd-edition/bengaluru/` exists as a coming-soon image while the Delhi stop is live. Check it again on the next run.

What changed in `hunt.py`:

- `siblings` reports `soft404` (judged by where the redirect landed and the page title) and `SOON` (placeholder pages), and always tries both Bengaluru and Bangalore.
- `series` runs `siblings` on every seed in `data/series.json`: other-city pages of series that tour India. Add a seed whenever a new city series appears.
- `listing <url>` reads calendars that list title, date and city as plain text, which is how agencies and communities publish. It prints each upcoming Bengaluru block with its link.
- URL patterns now include `unpacked` and `…fest`, and `_` as a separator (`Bangalore_conf_unpacked`).
- `dorks` adds agency and community queries: "in association with" roundtables, "powered by" hackathons, hiring hackathons, LinkedIn posts.

### Recall check against a November list (9 Dec 2026)

A hand-made list of 16 Bengaluru events from November was checked against every crawl file. We had 6: Elevate Bengaluru, Agent Builders Community Day, Build with IBM Bob, the Valkey meetup, Atlassian Team on Tour, and a GCC summit. The 10 misses:

| Event | Where it lived | Why missed | Now covered by |
|---|---|---|---|
| ET GCC Annual Conclave (25 Nov, Sheraton Whitefield) | `gcc.economictimes.indiatimes.com` | Only the ETCIO and ETCISO portals were sources | ETGCCWorld and ET EnterpriseAI calendars. ET's vertical portals share one template with an embedded JSON listing. |
| SAP Integration Day (24 Nov, SAP Labs Devanahalli) | `events.sap.com/in-…-bangalore/…` | events.sap.com refuses scripts. B2Bangalore had it, but our crawl of B2Bangalore didn't pick it up. | SAP India finder (browser only; SAP's robots.txt forbids its `/bin/sapdx/` feed) |
| Altera Innovators Day (17 Nov) | `go.altera.com/innovators-day-bangalore-registration` | Altera wasn't a source (only Intel was) | Series page plus a series seed |
| embedded world India (17–19 Nov, BIEC) | `embedded-world-india.com` | A trade show; the organiser's calendar wasn't a source | NürnbergMesse India calendar |
| ManageEngine GSI Enablement Day (11 Nov) | Partner-only, LinkedIn | Not public | ManageEngine's JSON feed catches the public days (Full-Stack Observability Day, Bengaluru, 12 Nov) |
| AlloyDB AI & Agentic Orchestrations Day (2 Nov, Google Ananta) | Google DevRel LinkedIn posts; B2Bangalore members-only | No public page | Google Cloud events (already a source, needs JavaScript) |
| HPE Networking Day (20 Nov) | `rsvp.hpe.com/hpenetworkingday{city}` (Splash) | hpe.com and rsvp.hpe.com refuse scripts | HPE Networking Days page (browser only) |
| Zenith Live Encore (27 Nov) | Earlier Bengaluru editions at `info.zscaler.com/zenith-live-encore-bengaluru…` | Zscaler wasn't a source | Zenith Live Encore city hub plus a series seed. India stops have been in January. |
| "The AI-Powered Enterprise" (25 Nov, Marriott Whitefield) | Not found | Likely an invite-only vendor roundtable | — |
| "Bridging Web-to-App Friction…" (25 Nov, Leela Palace) | Not found; closest is the e4m × Apptrove roundtable series | Marketing-tech roundtable, invite-only | — |

Lessons:

- **Media groups run one calendar per vertical.** If ETCIO lists events, ETGCC, ETCISO and ET EnterpriseAI do too. Add the whole family.
- **"Needs JavaScript" usually means "has a JSON feed".** ManageEngine's events page loads `…catalystserverless.in/…/getupcomingevents`. Open the browser's network tab once and save the feed URL as the source, but check robots.txt first: SAP's finder has a feed too, and it is off limits.
- **Trade shows belong to their organisers.** NürnbergMesse, Messe Frankfurt, Informa and similar companies keep calendars of every show they run in India.
- **Some sites refuse scripts outright** (events.sap.com, hpe.com, rsvp.hpe.com). Keep the honest user agent and read them in the browser. Never pose as a browser or as curl.
- **Partner-only and invite-only events can't be found from public pages.** About a quarter of the list was like this. Accept the gap.
- **A soft 404 can hide in a later `<title>`.** cloud.google.com puts "404. Page Not Found" there. `hunt.py` now checks every title and the first heading.

## What doesn't work, and how to handle it

- **Pages that need a real browser.** Some sites, like rubrik.com, block scripted requests. Read them in a browser, then score the event links with `hunt.py page`. Don't disguise the script as a browser.
- **Pages built in the browser.** JavaScript-rendered event hubs show nothing to a plain fetch. Use the browser, or look for the site's JSON or iCal feed.
- **Registration-only details.** Many pages hide the venue until you register ("exact address shown to approved guests"). Keep the event, but mark it "To confirm".
- **Invite-only dinners.** These have no public sign-up. Skip them unless they have a "Request an invite" form.

## Routine

1. **Fortnightly:** run `hunt.py sitemap` across the company list (`data/sources.json`, the vendor slice), plus `hunt.py hub` for companies without a sitemap. Run `hunt.py series` for the city series.
2. **Weekly:** run `hunt.py listing` on the agency and community calendars (StrategINK, GrowthX and the others in `data/sources.json`).
3. **Monthly:** run `hunt.py dorks` with the current month through web search, and add any new company or programme name to the tables above.
4. **Fortnightly:** run `hunt.py health` and fix whatever it prints. A blocked or moved source looks exactly like a quiet one.
5. **When a new event series appears anywhere in APAC:** run `hunt.py siblings` on it and add it to `data/series.json`.
6. **Every hit:** add the company's events page to `data/sources.json` so the regular refresh covers it.

### Links go straight to the event (14 Dec 2026)

Every event's `url` must be the organiser's event page or its registration page. Never use another event directory. Visitors who land on a listing just hit the same search again.

- **Listing sites are for discovery only.** That means B2Bangalore, Techsnap, 10times, Bengaluru2Go, eventnews and similar sites. Allevents counts too, except for events it sells itself (`…-tickets/<id>` with its own checkout). `merge.py` and `merge_fitness.py` drop any entry still pointing at one and print `dropped listing link`.
- **Finding the real page.** Allevents' Tickets button goes through `allevents.in/go.php?…`, which its robots.txt disallows, so don't open it (checked 28 Dec 2026). Search for the organiser's or ticket site's own page instead. Bengaluru2Go copies Allevents. Swap the link in with a `*_corrections.json` entry keyed by the old URL.
- **No direct page means no listing.** B2Bangalore's members-only "flagship" cards hide the name, venue and link (`"locked": true` in its page JSON). Its listing JSON gives `registration_url` for public events, so use that instead of the B2Bangalore page.
- **Read listing times loosely.** B2Bangalore's times can be off by up to half an hour (Splunk 8:30 shown as 8:00, NI 9:00 as 8:30). Take the time from the organiser's page.

### Yearly flagships at a fixed address (16 Dec 2026)

AWS AI Conclave 2027 (21 Jan, Sheraton Grand Whitefield) was missed. Our only AWS source was `aws.amazon.com/events/`, and that index doesn't mention the conclave at all. The event lives at `aws.amazon.com/events/ai_conclave/`, the same address every year, so there is no new URL, sitemap entry or sibling page to spot. The only trace is a new date on a page that already existed.

- **`hunt.py annual`** re-reads every such page in `data/series.json` (`annual`) and prints `NEW`, `CHECK` (our date differs), `listed`, `waiting`, `later` (over 150 days away), `OFF` (called off), `GONE` or `BLOCKED`. It runs weekly, because it is a handful of fetches and these are the biggest events of the year.
- **Read the quoted text before adding.** The date can be a ticket deadline (Cypher's "First Access ends 12 Feb 2027") rather than the event.
- **Add a seed** whenever a yearly Bengaluru event turns up at an address without a year in it.
- **Subpages can lag.** The conclave's FAQ still described the 2026 edition while its overview and agenda showed 2027. Trust the overview page and the agenda.
- GIDS 2027 (27–30 April) is called off: Saltmarch has paused the event.

### Finding new sources (18 Dec 2026)

Good sources are organisers who keep hosting: a Luma calendar, a Meetup group, or an events page on their own site. A site built for one event is not a source. Our crawl history already shows who the recurring organisers are.

- **`hunt.py organisers [tech|fitness]`** ranks organisers by how many distinct dates they ran in every saved crawl, and leaves out the ones a source already covers. For each lead, find its recurring page and add it if it has upcoming Bengaluru events.
- The first pass (18 Dec) added 27 tech sources (eChai, 10 Luma calendars such as AI House and AIBoomi, 16 Meetup groups such as BangPypers and CEDAT) and 2 fitness sources (JP Nagar Run Club, Banashankari Cycling Club).
- **Rejected, and why:**
  - Pure listings: Startup Grants India.
  - Unreadable without JavaScript, or blocking our honest user agent: Townscript's city index, Devnovate, Khelomore, MyRaceIndia, Hudle, BookMyShow sports.
  - Too sparse: Reskilll, Startup Grind Bangalore, Founders Cluster.
  - Out of scope: District's workshops, Collabnix.
- The fortnightly refresh runs this every time.

### Company sign-up sites (23 Dec 2026)

Three Bengaluru events were sent in by hand:

| Event | Where it lived | Why it was missed | Now covered by |
|---|---|---|---|
| ServiceNow Summit (23 Feb) | `rsvp.servicenow.com/servicenowsummitbengaluru2027/` | Our source, `servicenow.com/events.html`, refuses the crawler, so it never showed anything | The sign-up site's own index, weekly |
| Admin Unleashed: Jira (6 Feb) | `ace.atlassian.com`, Bangalore chapter | A source already, but the event went up on 22 Dec, after the last fortnightly check on 18 Dec | The chapter page, now weekly |
| CIONow Retreat 3.0 (7-8 May) | `cionow.in/retreat/bengaluru/` | ObserveNow wasn't a source, and the site refuses scripts | CIONow home page, in the browser |

- **A company's sign-up host often lists every event it runs.** `rsvp.servicenow.com/sitemap.xml` names all 1,142 of ServiceNow's event sites, with the city and year in the address. Try `rsvp.<company>.com` and `events.<company>.com` for any vendor whose main events page is blocked or drawn by JavaScript.
- `hunt.py sitemap` now reads these indexes directly, and skips addresses that name only a past year.
- Of 52 companies probed on 23 Dec, only ServiceNow and Databricks named Bengaluru events this way. HubSpot, Veeam, Palo Alto and Rubrik have an index with no Bengaluru entries yet.
- **A source that returns 403 is a gap, not a quiet source.** Replace it or read it in the browser; don't just mark it checked.

- **What fixing them took.** Of 11 dead sources, five had a working page nearby (the parent page, the home page or the sitemap), two only needed the browser, one moved to a different site, and three were dropped. Try the parent path, `/sitemap.xml` and the country page before giving up.
- **Second pass, six more.** Solana moved to Superteam's Luma calendar and MongoDB to its .local page plus the Bengaluru user group. Target Multiplai (July) went to the yearly check: its site answers 503 with "see you in 2027" until the next edition, so BLOCKED 503 there is expected. Dropped: bi0s (domain gone), Ola Sankalp (address gone, and Ola held no physical event in 2026), and Live Nation India (its domain is a blank page, and Live Nation Asia lists no India shows).
- If `hunt.py health` says URLError, look the domain up (`dig NS <domain>`) and try once more before dropping it: trailrunning.in failed once and answered a minute later.
- ET Edge's home page holds the roundtable "The AI-Powered Enterprise", marked "not found" in the November recall check.

## Fitness: checking a shared race list (28 Dec 2026)

A runner's 2027 calendar named 14 Bengaluru-area races; we already had 10 of them.
- **Check each date on the organiser's own site before adding it.** Kalki Sports' upcoming page and dnmr.co.in had dates that search results said weren't announced. Bengaluru 10K Challenge and Jarakabande had none, so they became sources, not events.
- **Races announce far ahead,** so the Fitness window is now a rolling 240 days (`UNTIL` in `merge_fitness.py`).
- **Don't crawl racesindia.com:** its robots.txt turns AI crawlers away by name. Link to the organiser or registration page instead.
- **zenmountain.in** takes registrations for trail races and swims. Scripts get an empty page, but the home page's "Races in Karnataka" block reads fine in the built-in browser, so it is now a source.

## Event pictures (19 Dec 2026)

`python3 -I data/images.py` (run before `build_site.py` in every refresh) looks up the share picture
(og:image / twitter:image) each upcoming event's own page publishes, and stores only its address in
`data/images.json`. The build puts it on each event as `img`; cards show it, and fall back to a generated
cover (a pattern picked from the title, in the category colour) when there's none or it fails to load.
Rules: the page's and the image host's robots.txt must both allow our crawler (Meetup's image host doesn't,
so Meetup events get covers); `noimageindex` pages, logos, listing-site auto banners and pictures shared
by 4+ events are skipped; Instagram/Reddit never. Pages with no picture are asked again after 14 days.
To take one down on request, add the event url to `data/images-blocked.json` (a JSON list) and rebuild.

**Last year's address with this year in it.** Swap the year in last year's vendor links (`engage.broadcom.com/2026-…` to `2027-…`). On 28 December 2026 this found an event no search returned.

## Fitness and Live deep run (28 Dec 2026)

- **District publishes an index of every event** at `cdn.district.in/sitemap/event-detail-pages.xml`. Most addresses carry the date and many carry the city, so compare it with known events and open only the new ones.
- **Don't read open.spotify.com concert pages.** Its robots.txt turns Claude's crawlers away by name, like racesindia.com.
- **happeningnext.com is a listing site:** use it for leads, never as the link.
- **Townscript has shut down.** Drop any lead that only lives there.
