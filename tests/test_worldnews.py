import email.utils
import time

import worldnews as w

NOW = email.utils.formatdate(time.time())

TRENDS_XML = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss xmlns:atom="http://www.w3.org/2005/Atom" xmlns:ht="https://trends.google.com/trending/rss" version="2.0"><channel>
<item><title>eisenkot</title><ht:approx_traffic>200,000+</ht:approx_traffic><pubDate>{NOW}</pubDate>
<ht:news_item><ht:news_item_title>Eisenkot says he formed a government</ht:news_item_title><ht:news_item_snippet/>
<ht:news_item_url>https://www.reuters.com/x</ht:news_item_url><ht:news_item_source>Reuters</ht:news_item_source></ht:news_item></item>
<item><title>lakers</title><ht:approx_traffic>2K+</ht:approx_traffic></item>
</channel></rss>""".encode()

GNEWS_XML = f"""<rss><channel>
<item><title>Eisenkot forms coalition - Reuters</title><link>https://news.google.com/rss/articles/abc</link>
<pubDate>{NOW}</pubDate><source url="https://www.reuters.com">Reuters</source></item>
<item><title>Something else - Some Blog</title><link>https://news.google.com/rss/articles/def</link>
<pubDate>{NOW}</pubDate><source url="https://blog.example">Some Blog</source></item>
</channel></rss>""".encode()


def test_traffic():
    assert w.traffic("200,000+") == 200000
    assert w.traffic("2K+") == 2000
    assert w.traffic("1M+") == 1000000
    assert w.traffic("") == 0


def test_parse_trends():
    rows = w.parse_trends(TRENDS_XML, "US")
    assert rows[0]["query"] == "eisenkot" and rows[0]["traffic"] == 200000 and rows[0]["geo"] == "US"
    assert rows[0]["news"][0]["source"] == "Reuters"
    assert rows[1]["traffic"] == 2000 and rows[1]["news"] == []


def test_parse_feed_keeps_only_the_outlet():
    rows = w.parse_feed(GNEWS_XML, "Reuters")
    assert [r["title"] for r in rows] == ["Eisenkot forms coalition"]


def test_outlet_of():
    assert w.outlet_of("https://www.bbc.co.uk/news/world-1") == "BBC"
    assert w.outlet_of("https://apnews.com/article/x") == "AP"
    assert w.outlet_of("https://www.aljazeera.com/news/x") == "Al Jazeera"
    assert w.outlet_of("https://notreuters.com/x") == ""


def test_score_prefers_searched_and_covered():
    wide = w.score({"trend_rows": [{"geo": g, "traffic": 100000} for g in w.COUNTRIES], "outlets": set(w.MAJORS)})
    thin = w.score({"trend_rows": [], "outlets": {"BBC"}})
    assert wide["score"] == 1.0
    assert 0 < thin["score"] < wide["score"]
    two = w.score({"trend_rows": [{"geo": "US", "traffic": 500}, {"geo": "US", "traffic": 50000}], "outlets": set()})
    assert two["countries"] == {"US": 50000}


def _fake_claude(stories):
    def f(system, prompt, schema, step, *a, **k):
        return {"stories": stories}, {}
    return f


def test_pick_ranks_and_skips_posted(monkeypatch):
    tr = w.parse_trends(TRENDS_XML, "US") + [{"geo": "IN", "query": "eisenkot", "traffic": 50000, "news": []}]
    hl = [{"outlet": o, "title": f"Eisenkot forms government {o}", "text": "", "link": f"https://{d[0]}/a"}
          for o, d in w.MAJORS.items()] + [{"outlet": "BBC", "title": "Floods in Spain", "text": "", "link": "https://bbc.com/b"}] * 8
    monkeypatch.setattr(w, "trends", lambda: tr)
    monkeypatch.setattr(w, "headlines", lambda: hl)
    stories = [
        {"headline": "Floods hit Spain", "summary": "Floods hit Spain, the BBC reports.", "why": "x", "items": [5],
         "trends": [2], "sources": [], "keywords": ["spain floods"], "people": []},  # T2 (lakers) is a wrong match
        {"headline": "Eisenkot says he formed a government", "summary": "Eisenkot says he formed a government.",
         "why": "x", "items": [1, 2, 3, 4], "trends": [1, 3], "sources": [], "keywords": ["eisenkot"],
         "people": [{"name": "Gadi Eisenkot", "role": "former army chief"}]},
    ]
    monkeypatch.setattr(w.p, "claude_json", _fake_claude(stories))
    s = w.pick([], "rules")
    assert s["headline"].startswith("Eisenkot") and s["coverage"] == sorted(w.MAJORS)
    assert s["countries"] == {"IN": 50000, "US": 200000} and s["search_terms"] == ["eisenkot"]
    assert s["people"][0]["name"] == "Gadi Eisenkot" and s["sources"]
    posted_rows = [{"topic": "Israel's Eisenkot says he has formed government to oust Netanyahu"}]
    s2 = w.pick(posted_rows, "rules")
    assert s2["headline"] == "Floods hit Spain" and s2["countries"] == {}  # the lakers match was dropped


def test_seo_uses_searches_and_keeps_title_rules(monkeypatch):
    film = {"title": "Old", "en_title": "Old", "tags": ["israel"], "hashtags": [], "en_description": "d"}
    story = {"headline": "Eisenkot says he formed a government", "summary": "Eisenkot says he formed a government.",
             "keywords": ["eisenkot"], "search_terms": ["eisenkot"], "countries": {"US": 200000}}
    monkeypatch.setattr(w.p, "suggest", lambda q: ["eisenkot government", "eisenkot netanyahu", "cat videos"])
    seen = {}

    def fake(system, prompt, schema, step, *a, **k):
        seen["prompt"] = prompt
        return {"title": "Eisenkot Says He Formed a Government to Replace Netanyahu", "description": "Line one.",
                "tags": ["eisenkot", "israel government"], "hashtags": ["#eisenkot", "#israel"]}, {}
    monkeypatch.setattr(w.p, "claude_json", fake)
    f = w.seo(dict(film), story)
    assert "200,000+" in seen["prompt"] and "eisenkot government" in seen["prompt"] and "cat videos" not in seen["prompt"]
    assert f["en_title"].startswith("Eisenkot") and f["tags"][0] == "eisenkot"
    assert f["hashtags"][:2] == ["#eisenkot", "#israel"] and f["hashtags"][-1] == "#mapthenews"

    def shouty(*a, **k):
        return {"title": "SHOCKING news you won't believe!", "description": "", "tags": [], "hashtags": []}, {}
    monkeypatch.setattr(w.p, "claude_json", shouty)
    assert w.seo(dict(film), story)["en_title"] == "Old"


def test_suggestions_drop_other_people_sharing_a_first_name(monkeypatch):
    # run 47977375837: "jessica mcevoy" and friends became tags on the Jessica Lancini story
    monkeypatch.setattr(w.p, "suggest", lambda q: ["jessica mcevoy", "jessica lancini escape", "brussels prison escape",
                                                    "belgium", "jessica"])
    words = w.posted.words("Jessica Lancini escapes Belgian prison near Brussels Belgium")
    got = w.suggestions(["jessica lancini"], words)
    assert got == ["jessica lancini escape", "brussels prison escape", "belgium", "jessica"]


def test_generic_news_search_and_other_names_are_not_the_story(monkeypatch):
    # run 51233762631: "cnn news" counted as the Trump-Eisenkot search and "trump meets newsom" became a tag
    words = w.posted.words("Trump meets Israel's new PM Eisenkot, says no immediate Iran plan eisenkot trump")
    cnn = {"query": "cnn news", "news": [{"title": "Trump meets Israel PM Eisenkot on Iran"}]}
    assert not w._related(cnn, words)
    assert w._related({"query": "eisenkot", "news": []}, words)
    monkeypatch.setattr(w.p, "suggest", lambda q: ["trump meets newsom", "eisenkot trump meeting",
                                                    "trump iran latest news", "eisenkot"])
    assert w.suggestions(["eisenkot trump"], words) == ["eisenkot trump meeting", "trump iran latest news", "eisenkot"]


def test_suggestions_clean_punctuation_and_doubled_words(monkeypatch):
    # run 51953046430: "boko. haram" and "chad chad" became tags on the Boko Haram-Chad story
    monkeypatch.setattr(w.p, "suggest", lambda q: ["boko. haram", "chad chad", "boko haram chad", "lake chad"])
    words = w.posted.words("Boko Haram attack kills 56 Chad soldiers near Lake Chad")
    assert w.suggestions(["boko haram"], words) == ["boko haram", "boko haram chad", "lake chad"]


def test_suggestions_drop_other_language_searches(monkeypatch):
    # run 52669801993: "houthis attack saudi arabia tamil" became a tag ("tamil" is a posted.STOP word)
    monkeypatch.setattr(w.p, "suggest", lambda q: ["houthis attack saudi arabia tamil", "houthis attack saudi arabia"])
    words = w.posted.words("Houthis claim Saudi energy attacks as Yemen fighting grows; attack on Saudi Arabia")
    assert w.suggestions(["houthis saudi"], words) == ["houthis attack saudi arabia"]


def test_wanted_matches_owner_request():
    req = {"story": "tiger escaped in Chennai", "words": ["tiger", "chennai"]}
    assert w.wanted({"headline": "Tiger on the loose near Chennai: search enters day 7", "summary": ""}, req)
    assert not w.wanted({"headline": "Tiger Woods returns", "summary": "golf"}, req)
    assert not w.wanted({"headline": "Tiger on the loose near Chennai"}, None)


def test_search_for_another_newspaper_is_not_the_story():
    # run 53081391394: "new york times" (US 1,000 searches) counted as the Trump-Canada car tariffs search
    words = w.posted.words("Trump raises tariffs on Canadian cars to 35% trump tariffs canada cars")
    nyt = {"query": "new york times", "news": [{"title": "Trump raises tariffs on Canadian cars"}]}
    assert not w._related(nyt, words)
    assert not w._related({"query": "washington post", "news": [{"title": "Trump tariffs on Canada cars"}]}, words)
    assert w._related({"query": "canada tariffs", "news": []}, words)
    assert w._related({"query": "washington", "news": [{"title": "Washington raises tariffs on Canadian cars"}]}, words)
