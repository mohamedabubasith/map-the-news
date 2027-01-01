"""Map The News: pick the story the world is searching for and the big outlets are covering, and package it for search.

  pick(made_rows, rules)   today's best story not posted before, ranked by
                           - search interest: Google Trends daily trending searches in the US, UK, India, Canada and
                             Australia (the free RSS feed, with its approximate search counts), and
                           - coverage: how many of BBC, Reuters, AP and Al Jazeera report it (their own feeds, and
                             Google News limited to each outlet's site for the last day).
                           Claude groups the trends and headlines into candidate stories (and, with web search, reads
                           the articles for the facts); the score itself is plain arithmetic below, so it can be checked.
  seo(film, story)         title, description, tags and hashtags written around what people really type
                           (the matched Google Trends searches and YouTube's own autocomplete).

python3 worldnews.py        prints today's trends, outlet headlines and the ranking without making a video.
"""
from __future__ import annotations

import concurrent.futures
import datetime
import email.utils
import html
import json
import math
import re
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

import posted
from shorts import pipeline as p

COUNTRIES = {"US": "United States", "GB": "United Kingdom", "IN": "India", "CA": "Canada", "AU": "Australia"}
TRENDS = "https://trends.google.com/trending/rss?geo={geo}"
MAJORS = {  # the outlets whose coverage counts, and the web addresses that belong to each
    "BBC": ("bbc.co.uk", "bbc.com"),
    "Reuters": ("reuters.com",),
    "AP": ("apnews.com",),
    "Al Jazeera": ("aljazeera.com", "aljazeera.net"),
}
GNEWS = "https://news.google.com/rss/search?q={q}&hl=en-US&gl=US&ceid=US:en"
OUTLET_FEEDS = [  # (outlet, url): each outlet's own feed where it has one, and its site on Google News for the last day
    ("BBC", "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ("BBC", "https://feeds.bbci.co.uk/news/rss.xml"),
    ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
    ("Reuters", GNEWS.format(q=urllib.parse.quote("site:reuters.com when:1d"))),
    ("Reuters", GNEWS.format(q=urllib.parse.quote("site:reuters.com world when:1d"))),
    ("AP", GNEWS.format(q=urllib.parse.quote("site:apnews.com when:1d"))),
    ("AP", GNEWS.format(q=urllib.parse.quote("site:apnews.com world when:1d"))),
    ("BBC", GNEWS.format(q=urllib.parse.quote("site:bbc.com/news when:1d"))),
    ("Al Jazeera", GNEWS.format(q=urllib.parse.quote("site:aljazeera.com when:1d"))),
]
W_SEARCH, W_COVER = 0.55, 0.45  # search interest and coverage, each scored 0..1
SEARCH_FULL = 20.0  # log10 searches summed over the 5 countries that counts as full marks (10,000+ in all five)
UA = {"User-Agent": "Mozilla/5.0 (Map The News story picker)"}


class NoData(RuntimeError):
    pass


# ---------------------------------------------------------------- reading the feeds

def _get(url: str, timeout: int = 20) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


def _local(tag: str) -> str:
    return tag.split("}")[-1]


def traffic(text: str) -> int:
    """'200,000+' -> 200000, '2K+' -> 2000, '1M+' -> 1000000; 0 when unreadable."""
    m = re.match(r"\s*([\d.,]+)\s*([KkMm]?)", text or "")
    if not m:
        return 0
    try:
        n = float(m.group(1).replace(",", ""))
    except ValueError:
        return 0
    return int(n * {"k": 1e3, "m": 1e6}.get(m.group(2).lower(), 1))


def parse_trends(xml: bytes, geo: str) -> list[dict]:
    """Google Trends' daily trending RSS: each search with its approximate count and the news it points to."""
    out = []
    for it in ET.fromstring(xml).iter("item"):
        row = {"geo": geo, "query": "", "traffic": 0, "news": []}
        for c in it:
            name = _local(c.tag)
            if name == "title":
                row["query"] = html.unescape((c.text or "").strip())
            elif name == "approx_traffic":
                row["traffic"] = traffic(c.text or "")
            elif name == "news_item":
                f = {_local(x.tag): html.unescape((x.text or "").strip()) for x in c}
                if f.get("news_item_title"):
                    row["news"].append({"title": f["news_item_title"], "source": f.get("news_item_source", ""),
                                        "url": f.get("news_item_url", "")})
        if row["query"]:
            out.append(row)
    return out


def trends() -> list[dict]:
    def one(geo: str) -> list[dict]:
        try:
            return parse_trends(_get(TRENDS.format(geo=geo)), geo)
        except Exception as e:  # noqa: BLE001 - one country down must not stop the others
            print(f"trends {geo} failed: {e}", flush=True)
            return []
    with concurrent.futures.ThreadPoolExecutor(len(COUNTRIES)) as ex:
        return [t for got in ex.map(one, COUNTRIES) for t in got]


def outlet_of(link: str, fallback: str = "") -> str:
    """Which major outlet a web address belongs to ("" for any other)."""
    host = urllib.parse.urlparse(link or "").netloc.lower()
    for name, domains in MAJORS.items():
        if any(host == d or host.endswith("." + d) for d in domains):
            return name
    return fallback if fallback in MAJORS else ""


def parse_feed(xml: bytes, outlet: str, hours: float = 30) -> list[dict]:
    """One RSS feed: recent headlines as {outlet, title, text, link}. A Google News item keeps the outlet only when
    its <source> is that outlet (a site: search can still return other publishers)."""
    now = datetime.datetime.now(datetime.timezone.utc).timestamp()
    out = []
    for it in [e for e in ET.fromstring(xml).iter() if _local(e.tag) == "item"][:60]:
        f, src = {}, ""
        for c in it:
            f[_local(c.tag)] = (c.text or "").strip()
            if _local(c.tag) == "source":
                src = (c.get("url") or "") + " " + (c.text or "")
        title = html.unescape(f.get("title", ""))
        if not title:
            continue
        when = f.get("pubDate") or f.get("date") or ""
        try:
            age = now - email.utils.parsedate_to_datetime(when).timestamp()
        except (TypeError, ValueError, IndexError):
            age = 0
        if age > hours * 3600:
            continue
        if src:  # Google News: "Headline - Reuters", <source url="https://www.reuters.com">Reuters</source>
            if not (outlet_of(src.split()[0]) == outlet or outlet.lower() in src.lower()):
                continue
            title = re.sub(r"\s+[-–|]\s+[^-–|]{2,40}$", "", title)
        text = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", f.get("description", "")))).strip()
        out.append({"outlet": outlet, "title": title, "text": "" if src else text[:240], "link": f.get("link", "")})
    return out


def headlines() -> list[dict]:
    def one(feed: tuple[str, str]) -> list[dict]:
        try:
            return parse_feed(_get(feed[1]), feed[0])
        except Exception as e:  # noqa: BLE001
            print(f"feed {feed[0]} failed: {e}", flush=True)
            return []
    with concurrent.futures.ThreadPoolExecutor(len(OUTLET_FEEDS)) as ex:
        items = [x for got in ex.map(one, OUTLET_FEEDS) for x in got]
    seen, uniq = set(), []
    for x in items:
        k = (x["outlet"], re.sub(r"[^a-z0-9]", "", x["title"].lower())[:70])
        if k not in seen:
            seen.add(k)
            uniq.append(x)
    return uniq


# ---------------------------------------------------------------- grouping and scoring

CANDIDATES_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["stories"],
    "properties": {"stories": {"type": "array", "minItems": 1, "maxItems": 8, "items": {
        "type": "object", "additionalProperties": False,
        "required": ["headline", "summary", "why", "items", "trends", "sources", "keywords", "people"],
        "properties": {
            "headline": {"type": "string"}, "summary": {"type": "string"}, "why": {"type": "string"},
            "items": {"type": "array", "maxItems": 12, "items": {"type": "integer"}},
            "trends": {"type": "array", "maxItems": 15, "items": {"type": "integer"}},
            "sources": {"type": "array", "maxItems": 5, "items": {
                "type": "object", "additionalProperties": False, "required": ["name", "title", "link"],
                "properties": {"name": {"type": "string"}, "title": {"type": "string"}, "link": {"type": "string"}}}},
            "keywords": {"type": "array", "maxItems": 4, "items": {"type": "string"}},
            "people": {"type": "array", "maxItems": 4, "items": {
                "type": "object", "additionalProperties": False, "required": ["name", "role"],
                "properties": {"name": {"type": "string"}, "role": {"type": "string"}}}}}}}},
}
CANDIDATES_RULE = """

THIS RUN: you get two numbered lists instead of a free choice.
- TRENDS: what people are searching on Google right now in the US, UK, India, Canada and Australia (T1, T2, ...), with
  the approximate number of searches and the news each search points to.
- HEADLINES: the last day's headlines from BBC, Reuters, AP and Al Jazeera (H1, H2, ...).
Group them into up to 8 candidate news stories that fit the rules above (skip sport results, celebrity and
entertainment gossip, and anything already made unless there is a big new development). For each candidate:
- items: the numbers of EVERY headline (H) about this same story, from any of the four outlets;
- trends: the numbers of EVERY trending search (T) that is clearly people looking for this same story (the search
  names its people, place or event, or its news links are about it); none if no search matches. Never stretch a
  match: a search about a different event with a similar name is not a match;
- summary: 5 to 8 sentences as described above, background and cause included, using only facts stated in the cited
  headlines and in the articles you read (open the articles with web search when you can, at most 8 searches or
  articles in all, so you finish within a few minutes); do not name the outlets in it; include what is still
  open (another trial, an appeal, a vote to come) when an article says so;
- claims and quotes: keep who or what a claim is about exactly as the article has it (a statement that a threat
  "emanates from a country's territory" is not a claim that its refugees are the threat); put words in quotation marks
  only when an article quotes them, about the same thing. A headline's blurb can shorten a quote wrongly: confirm it
  in an article you opened, or leave the quote out;
- no predictions: never write that someone is "likely" or "expected" to react, sue or challenge unless an article you
  read says so; give the reactions and next steps the articles report instead;
- no false gaps: a short blurb leaves facts out. Never write that damage, casualties, a name or a side's response is
  "not reported", "not given" or "unknown" unless an article you opened says it is unknown; search for it (what was
  hit, who was hurt, what the accused side says), and if you still do not find it, leave that point out;
- sources: 1 to 5 articles (outlet name, title, URL) you used, the four big outlets first;
- keywords: 2 to 4 short phrases a person would type to find this story (names, place, event), e.g. "eisenkot",
  "israel election";
- people: the 0 to 4 named people central to the story, with their role exactly as the sources describe it.
Do not rank them; the channel scores them by searches and coverage."""


def _index_block(tr: list[dict], hl: list[dict]) -> str:
    t = "\n".join(f"T{i}. [{x['geo']}, {x['traffic']:,}+ searches] {x['query']}"
                  + (" — news: " + " | ".join(n["title"][:90] for n in x["news"][:2]) if x["news"] else "")
                  for i, x in enumerate(tr, 1))
    h = "\n".join(f"H{i}. [{x['outlet']}] {x['title']}" + (f" — {x['text'][:160]}" if x["text"] else "")
                  for i, x in enumerate(hl, 1))
    return f"TRENDS:\n{t or '(none today)'}\n\nHEADLINES:\n{h}"


# searches for an outlet or "the news" in general ("news" is cut to "new" by posted.words) ("cnn news", "fox news live") are not about any one story
GENERIC = set("news new cnn bbc fox reuters ap al jazeera msnbc nbc abc cbs sky live today latest breaking headline update "
              "updates now channel tv".split())
# other papers and channels searched by name ("new york times", "washington post"): the whole search is the outlet
OTHER_OUTLETS = [posted.words(x) for x in ("new york times", "nytimes", "nyt", "washington post", "wall street journal", "wsj",
                                          "guardian", "bloomberg", "cnbc", "npr", "daily mail", "times of india",
                                          "hindustan times", "ndtv", "cbc")]
# autocomplete asking for a video in another language ("houthis attack saudi arabia tamil"); the channel is English
LANGUAGES = set("tamil hindi telugu malayalam kannada bengali bangla marathi gujarati punjabi urdu odia".split())


def _related(trend: dict, story_words: set[str]) -> bool:
    """A sanity check on Claude's match: the search or its news shares a real topic word with the story."""
    q = posted.words(trend["query"])
    if not q - GENERIC or any(q - GENERIC == o - GENERIC for o in OTHER_OUTLETS):
        return False
    if q & story_words:
        return True
    return any(len(posted.words(n["title"]) & story_words) >= 2 for n in trend["news"])


def score(story: dict) -> dict:
    """search: per country, the biggest matching search (log10 of its count), summed; coverage: major outlets."""
    best: dict[str, int] = {}
    for t in story["trend_rows"]:
        best[t["geo"]] = max(best.get(t["geo"], 0), t["traffic"])
    search = sum(math.log10(max(n, 10)) for n in best.values())
    cover = sorted(story["outlets"])
    s = W_SEARCH * min(search / SEARCH_FULL, 1.0) + W_COVER * len(cover) / len(MAJORS)
    return {"score": round(s, 3), "search": round(search, 2), "countries": {g: best[g] for g in sorted(best)},
            "coverage": cover}


def candidates(tr: list[dict], hl: list[dict], made: list[str], rules: str) -> list[dict]:
    today = datetime.datetime.now(datetime.timezone.utc).strftime("%d %B %Y")
    prompt = (f"Today is {today} (UTC). Topics the channel already made (do not repeat them, and never a follow-up, update or new angle of the same event): {'; '.join(made[-40:]) or 'none'}"
              f"\n\n{_index_block(tr, hl)}\n\nGroup these into candidate stories.")
    try:
        d, _ = p.claude_json(rules + CANDIDATES_RULE, prompt, CANDIDATES_SCHEMA, "news", tools="WebSearch")
    except Exception as e:  # noqa: BLE001 - web search down: group from the headlines alone
        print(f"grouping with web search failed ({e}); grouping from the headlines only", flush=True)
        d, _ = p.claude_json(rules + CANDIDATES_RULE + "\nYou have no web search this time: use only the headlines.",
                             prompt, CANDIDATES_SCHEMA, "news")
    out = []
    for s in d.get("stories", [])[:8]:
        rows = [hl[i - 1] for i in s.get("items", []) if 1 <= i <= len(hl)]
        words = posted.words(" ".join([s["headline"], s["summary"], *s.get("keywords", [])]))
        trs = [tr[i - 1] for i in s.get("trends", []) if 1 <= i <= len(tr)]
        trs = [t for t in trs if _related(t, words)]
        web = [{"name": x["name"][:80], "title": x["title"][:200], "link": x["link"][:400]}
               for x in s.get("sources", []) if x.get("link", "").startswith("http")]
        outlets = {x["outlet"] for x in rows} | {o for o in (outlet_of(x["link"]) for x in web) if o}
        sources = web[:]
        for x in rows:  # the outlets' own headlines back the story up when the web articles are fewer than 3
            if len(sources) >= 4:
                break
            if x["link"] and not any(y["link"] == x["link"] for y in sources) and "news.google.com" not in x["link"]:
                sources.append({"name": x["outlet"], "title": x["title"][:200], "link": x["link"][:400]})
        if not sources and rows:
            sources = [{"name": x["outlet"], "title": x["title"][:200], "link": x["link"][:400]} for x in rows[:3]]
        if not sources:
            continue
        story = {"headline": s["headline"].strip()[:80], "summary": s["summary"].strip()[:2000], "why": s["why"].strip()[:300],
                 "sources": sources, "keywords": [k.strip().lower()[:40] for k in s.get("keywords", []) if k.strip()][:4],
                 "people": [{"name": x["name"].strip()[:60], "role": x["role"].strip()[:80]} for x in s.get("people", [])
                            if x.get("name", "").strip()][:4],
                 "trend_rows": trs, "outlets": outlets}
        story.update(score(story))
        story["search_terms"] = list(dict.fromkeys(t["query"].lower() for t in sorted(trs, key=lambda t: -t["traffic"])))[:8]
        out.append(story)
    return sorted(out, key=lambda s: -s["score"])


def wanted(s: dict, request: dict | None) -> bool:
    """True when a candidate is the owner's requested story: it shares at least 2 of the request's words (all of
    them if it lists fewer) in its headline, keywords or summary."""
    want = posted.words(" ".join((request or {}).get("words", [])))
    if not want:
        return False
    have = posted.words(" ".join([s.get("headline", ""), s.get("summary", ""), *s.get("keywords", [])]))
    return len(want & have) >= min(2, len(want))


def pick(rows: list[dict], rules: str, request: dict | None = None) -> dict:
    """The best-scoring story not already posted. Falls back to the plain web-search editor when no data comes in.
    request (channels/<name>/request.json): the owner's story; when a candidate matches it, that one goes first."""
    made = [r.get("topic") or r.get("title", "") for r in rows]
    if request and request.get("story"):
        rules += ("\n\nThe channel owner asked for this story; if any headline or search covers it, make it one of the "
                  f"candidates (with the latest facts): {request['story']}")
    tr, hl = trends(), headlines()
    print(f"trends: {len(tr)} searches from {len({t['geo'] for t in tr})} countries; headlines: {len(hl)} "
          "(" + ", ".join(o + " " + str(sum(x["outlet"] == o for x in hl)) for o in MAJORS) + ")", flush=True)
    if len(hl) < 8:
        raise NoData("the outlets' feeds did not answer")
    ranked = candidates(tr[:150], hl[:220], made, rules)
    if request and any(wanted(s, request) for s in ranked):
        print(f"owner's request matched: {[s['headline'] for s in ranked if wanted(s, request)]}", flush=True)
        ranked = [s for s in ranked if wanted(s, request)] + [s for s in ranked if not wanted(s, request)]
    elif request:
        print("owner's request matched no candidate today; picking by score", flush=True)
    print("ranking (score | search | outlets | countries | headline):", flush=True)
    for s in ranked:
        print(f"  {s['score']:.3f} | {s['search']:5.2f} | {len(s['coverage'])} {','.join(s['coverage'])} | "
              f"{' '.join(f'{g}:{n:,}' for g, n in s['countries'].items()) or '-'} | {s['headline']}", flush=True)
    for s in ranked:
        if not s["coverage"]:
            print(f"skip (no major outlet reports it): {s['headline']}", flush=True)
            continue
        hits = posted.repeats(s["headline"], rows) or posted.same_event(s, rows)
        if hits:
            print(f"skip (already posted): {s['headline']} ~ {hits[0]}", flush=True)
            continue
        s["ranking"] = [{k: x[k] for k in ("headline", "score", "search", "coverage", "countries")} for x in ranked]
        s.pop("trend_rows", None)
        s["outlets"] = sorted(s["outlets"])
        return s
    raise p.StepError("every ranked story was already posted or has no major-outlet coverage; try again later")


# ---------------------------------------------------------------- search packaging

SEO_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["title", "description", "tags", "hashtags"],
    "properties": {"title": {"type": "string"}, "description": {"type": "string"},
                   "tags": {"type": "array", "items": {"type": "string"}},
                   "hashtags": {"type": "array", "items": {"type": "string"}}},
}
SEO_RULE = """You package one neutral world-news YouTube Short of the channel "Map The News" for search. You get the
story's facts and the phrases people really search for it (Google Trends with search counts, and YouTube's own
autocomplete). Return only the JSON.

- title: at most 70 characters (the first 40 show in the Shorts feed, so the most-searched name or phrase comes
  first, spelled the way people search it). Plain, factual and neutral: what happened, with the key name and place.
  No clickbait, no ALL CAPS, no emoji, no "you won't believe", no question that the video does not answer, no claim
  that is not in the facts. Attribute claims in the title when the facts attribute them ("Israel says ...").
- description: 2 or 3 short lines. Line 1 says the news in one sentence using the top search phrases naturally.
  Line 2 adds one fact or what happens next. Last line: "Follow Map The News for the world in a minute." Facts only.
- tags: 12 to 20 search phrases, most searched first: the given search phrases that fit the story exactly, then the
  names, places and event in the forms people type, then broad ones (world news, news today). No tag about
  something not in the story.
- hashtags: 3 or 4 specific ones from the top searches, most searched first (#eisenkot, #israel); YouTube shows the
  first three above the title. The channel adds #shorts, #worldnews and #mapthenews itself."""


def suggestions(seeds: list[str], story_words: set[str]) -> list[str]:
    """YouTube autocomplete for the story's search seeds, kept only when the phrase is about this story."""
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        found = [" ".join(re.sub(r"[^\w\s'&-]", " ", s.lower()).split())  # "boko. haram" -> "boko haram"
                 for hits in ex.map(p.suggest, seeds[:6]) for s in hits[:6]]
    def known(x: str) -> bool:  # a story word, a generic modifier ("latest"), or a form of a story word (meeting/meet)
        return x in story_words or x in GENERIC or any(len(y) >= 4 and (x.startswith(y) or y.startswith(x))
                                                       for y in story_words)
    def about(s: str) -> bool:  # one shared first name ("jessica mcevoy") is not enough: 2 story words, or all of them
        w = posted.words(s)  # and no other name in it: "trump meets newsom" is not the Trump-Eisenkot story
        return bool(w) and len(w & story_words) >= min(2, len(w)) and all(known(x) for x in w)
    def doubled(s: str) -> bool:  # "chad chad": a word typed twice is not a search phrase
        x = s.split()
        return len(set(x)) < len(x)
    def other_language(s: str) -> bool:  # "... tamil": a search for a dubbed video, and posted.STOP hides the word
        return bool(set(s.split()) & LANGUAGES)
    return list(dict.fromkeys(s for s in found if about(s) and not doubled(s) and not other_language(s)
                              and len(s) <= 60))


def seo(film: dict, story: dict) -> dict:
    """Rewrite the film's title, description, tags and hashtags around real searches. Keeps the old ones if it fails."""
    words = posted.words(" ".join([story["headline"], story["summary"], *story.get("keywords", [])]))
    terms = story.get("search_terms", [])
    seeds = list(dict.fromkeys([*terms[:3], *story.get("keywords", [])]))
    auto = suggestions(seeds, words) if seeds else []
    counts = story.get("countries", {})
    lines = [f"Story: {story['headline']}", f"Facts: {story['summary']}",
             "Google Trends searches matching this story: " + (", ".join(terms) or "none")
             + (f" (top country counts: {', '.join(f'{g} {n:,}+' for g, n in counts.items())})" if counts else ""),
             "YouTube autocomplete for it: " + (", ".join(auto[:20]) or "none"),
             f"Current title: {film.get('en_title') or film.get('title', '')}"]
    try:
        d, _ = p.claude_json(SEO_RULE, "\n".join(lines), SEO_SCHEMA, "seo", think=False)
    except Exception as e:  # noqa: BLE001 - packaging is a bonus: the writer's own title stays
        print(f"seo failed, keeping the writer's title: {e}", flush=True)
        return film
    title = re.sub(r"\s+", " ", d["title"]).strip()
    if len(title) > 1 and title[0] == title[-1] == '"' and title.count('"') == 2:  # only quotes wrapping the title;
        title = title[1:-1].strip()  # a title ending in a quote (says "Taiwan is Taiwan") keeps its closing mark
    caps = [w for w in re.findall(r"[A-Za-z]{5,}", title) if w.isupper()]
    if not title or len(title) > 70 or caps or re.search(r"[\U0001F300-\U0001FAFF!]{1}", title):
        print(f"seo title rejected ({title!r}); keeping the writer's", flush=True)
        title = film.get("en_title") or film.get("title", "")
    tags, size = [], 0
    for t in [*d["tags"], *terms, *auto[:6], *film.get("tags", [])]:
        t = re.sub(r"[<>,]", "", t).strip().lower()
        if t and t not in tags and size + len(t) + 3 <= 480:
            tags.append(t)
            size += len(t) + 3
    tags = tags[:30]
    hashes = []
    fixed = ["#shorts", "#worldnews", "#mapthenews"]
    for h in d["hashtags"]:
        h = "#" + re.sub(r"[^a-z0-9]", "", h.lower())
        if len(h) > 2 and h not in hashes and h not in fixed:
            hashes.append(h)
    hashes = hashes[:4] + fixed
    desc = d["description"].strip() or film.get("en_description", "")
    film.update(title=title, en_title=title, description=desc, en_description=desc, tags=tags, hashtags=hashes,
                en_hashtags=hashes, tag_source="google trends + youtube search" if (terms or auto) else "claude",
                search_terms=terms, autocomplete=auto[:20])
    return film


if __name__ == "__main__":
    from pathlib import Path
    root = Path(__file__).resolve().parent / "channels" / "worldpulse"
    if len(sys.argv) > 1 and sys.argv[1] == "feeds":  # no Claude: just show what came in
        tr, hl = trends(), headlines()
        print(_index_block(tr[:60], hl[:80]))
    else:
        print(json.dumps(pick(posted.load(root / "posted.jsonl"), (root / "news.md").read_text()), indent=1,
                         ensure_ascii=False))
