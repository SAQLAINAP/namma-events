# Live (beta): crawl brief and data schema

Hidden page `live.html` (site: /live.html, or `?mode=live` / `#live` on the main site). Sources and their cadence
(weekly or fortnightly) are in `data/live/sources.json`; `python3 -I data/refresh_plan.py --sources data/live/sources.json`
lists what is due. Crawl into `data/live/crawl/YYYY-MM-DD-*.json`, then
`python3 -I data/merge_live.py && python3 -I data/build_site.py`. Fixes go in `data/live/corrections.json`, keyed by the
event URL (`{"cancelled": true}` drops one; any other keys overwrite the event's fields).

Window: today to about 170 days ahead (the merge drops anything outside it).

You are filling the data for a hidden "Live" section of a Bengaluru events website. It lists only LARGE-SCALE
official music events: concerts, DJ/EDM shows, music festivals and big New Year's Eve shows. Its value to users:
seat-tier prices at a glance, a hype meter, resale activity, and "if you miss it here, it also plays in Mumbai/Delhi…".

## Keep only large-scale, official events
Keep an event if at least one holds:
- Venue is big: grounds, stadium, arena, convention centre, palace grounds or open-air venue (e.g. NICE Grounds,
  Palace Grounds, KTPO, District Arena @ Terraform, Chinnaswamy, Kanteerava, Manpho Convention Centre, Jayamahal Palace,
  Embassy International Riding School, Bhartiya City, Phoenix Marketcity arena, South Avenue Grounds, Nandi Link Grounds),
  or a large auditorium (Prestige Centre for Performing Arts, Chowdiah) WITH a well-known headliner.
- An established promoter runs it (Sunburn, Live Nation, BookMyShow Live, District / Zomato Live, Percept, Gaana, Wizcraft, Fever/Candlelight is NOT large).
- A touring international or nationally famous artist headlines.
Drop: pub/brewery/bar/rooftop/club nights, brunches, open mics, jamming nights, small cafes, free mall stage shows,
theatre/plays, comedy, exhibitions, religious events, and NYE parties at a single pub/club.

Mall concerts COUNT (user, 19 Dec 2026): a ticketed show by a known artist at a mall venue (Phoenix Marketcity,
Phoenix Mall of Asia, Orion Mall, Forum, Mantri Square…) is kept, with the official ticket page as its url.

## Rules
- Fetch with curl using the honest user agent `namma-tech-events-hunter/1.1` and
  `export SSL_CERT_FILE=/Users/saqlainahmedp/.config/namma-tech-events/ca.pem`. Never fake a browser user agent, never log in,
  never use paid or keyed APIs, never fetch instagram.com. Respect a 403 and move on.
- Reddit: do NOT fetch reddit.com pages. Use the WebSearch tool (e.g. `reddit <artist> bangalore tickets`) and count
  relevant threads from the result list; you may record up to 3 thread URLs.
- Resale: use WebSearch only (e.g. `<artist> bangalore tickets viagogo`, `... resale`, `... ticombo`, `... stubhub`,
  `... "selling" tickets reddit`). Never open a purchase flow. Record the site and any price shown in the search result.
- BookMyShow returns 403 to scripts; use WebSearch snippets for its prices. District event pages
  (district.in/events/...) usually work and often embed ticket tiers in the page's JSON (look for price/tier/ticket
  names in `__NEXT_DATA__` or ld+json `offers`). AllEvents pages link to the official ticket page.
- Verify date, venue and prices on the official ticket page or the promoter/artist page whenever possible.
- Python: always `python3 -I`. Keep downloaded pages in your own scratch dir.

## Output
Write a JSON array to the path you are given. One object per event:
```json
{
 "title": "Sunburn Arena ft. DJ Snake",
 "artists": ["DJ Snake"],
 "date": "2026-12-18", "endDate": null, "time": "4:00 PM" ,
 "venue": "NICE Grounds", "area": "Off Mysore Road",
 "type": "DJ & EDM",                 // one of: Concert, DJ & EDM, Music festival, New Year's Eve, Campus & public fest
 "genres": ["EDM", "Trap"],          // from: Bollywood, Film music, Pop, Rock, Metal, Hip-hop & Rap, EDM, House & Techno, Trap, Indie, Sufi & Ghazal, Classical, Folk & Fusion, Devotional, Jazz & Blues, K-pop, Punjabi pop
 "languages": ["English"],           // sung language(s): English, Hindi, Kannada, Tamil, Telugu, Malayalam, Punjabi, Sinhala, Instrumental, Multilingual
 "promoter": "Sunburn",
 "url": "https://www.district.in/events/...",   // official ticket or event page; NEVER a resale link
 "tiers": [{"name": "GA Phase 2", "price": 3499, "status": "available"},   // status: available | few left | sold out | not on sale
           {"name": "VIP", "price": 7999, "status": "sold out"}],
 "priceFrom": 3499, "priceTo": 14999,
 "priceNote": "Prices exclude GST and booking fee",   // or null
 "signals": {
   "headliner": "international",     // international | national | regional
   "capacity": 20000,                // rough, only if stated or well known; else null
   "soldOutTiers": 1,                // count of tiers sold out
   "fastFilling": true,              // page or promoter says fast filling / limited / few left
   "redditThreads": 3,               // relevant threads found via WebSearch
   "redditUrls": ["https://www.reddit.com/r/bangalore/comments/..."]
 },
 "resale": {"level": "some",         // none | some | high
            "where": [{"site": "Viagogo", "priceSeen": "₹9,500+", "note": "GA listings"}]},
 "elsewhere": [{"city": "Mumbai", "date": "2026-12-19", "venue": "Mahalaxmi Racecourse", "url": "https://..."}],  // same tour/show in other Indian cities (also abroad if it's the only alternative)
 "description": "One sentence on what the show is.",
 "confidence": "high",              // high if verified on the official page, else medium
 "checked": "2026-12-14",
 "sourceUrls": ["https://allevents.in/...", "https://www.district.in/..."]
}
```
Use null / [] when you can't find something; never guess prices. Then reply with a short summary:
kept events, dropped ones with a reason, and sites that blocked you.

## Coverage, fests and free entry (overrides the above where they differ)



The goal is COVERAGE. Find every qualifying show in the window, not just
the famous few. Shows already known are in /Users/saqlainahmedp/Downloads/Misc/blr-tech-events/docs/events-live.json
(read the titles first). You may re-include a known show only if you add something new (prices, tiers, venue, URL);
spend your effort on shows NOT in that file.

## New type: "Campus & public fest"
Allowed types are now: Concert, DJ & EDM, Music festival, New Year's Eve, Campus & public fest.
Use "Campus & public fest" for college/university cultural fests and for festivals run by government bodies,
civic groups or institutions (e.g. Bengaluru Habba, Ramanavami music festival, Karaga, state culture department
festivals). Keep one ONLY if it has a big music night open to the public (a pro-nite / headline concert or a
well-known artist) — not competitions-only fests, not students-only events. Put the headline night's date in "date"
and the fest span in "endDate" if longer; name the headliner(s) in "artists" (empty list if not announced yet,
and say so in the description).

## Free entry
Add "free": true when entry is free (with or without registration). Leave tiers [] and prices null then.

## Extra leads you may use (respect robots.txt and 403s, honest user agent, no logins)
District event pages, AllEvents (/bangalore/concerts, /music, /edm, /festivals, /parties, /college-fests if it exists),
BookMyShow via WebSearch snippets, HighApe (highape.com/bangalore), Songkick / Bandsintown Bengaluru pages,
Knowafest / Unstop fest listings, college fest websites, promoter sites (Live Nation, Sunburn, Percept, Gaana,
BookMyShow Live, Wizcraft, Echoes of Earth), artist tour pages, venue pages, and news (The Hindu, Deccan Herald,
Times of India, Hindustan Times, Rolling Stone India, Hollywood Reporter India, Time Out, Curly Tales, LBB).
Never fetch instagram.com or reddit.com pages.

## Reply
Besides the summary, list the source URLs that actually worked for you and how often you think they need checking
(weekly or fortnightly), one line each.
