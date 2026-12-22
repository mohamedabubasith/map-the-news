"""Videos for Abu's other channels (channels/<name>/), made by the same renderer as Know This Daily but with no studio.

  python3 channel.py film CHANNEL JOB_DIR    pick today's story, plan it and write the shot list (JOB_DIR/film.json)
  python3 channel.py done CHANNEL JOB_DIR    the upload details and the quality check, in JOB_DIR/result.json

render.yml runs these when its `channel` input is not "ktd". Map The News (folder worldpulse, its first name): the latest world news, never a story it
already posted (channels/worldpulse/posted.jsonl). Nothing here posts: the upload is a separate n8n step that reads
result.json, and only when the channel's config says "upload": true and the quality check passed.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

import posted
from shorts import pipeline as p

ROOT = Path(__file__).resolve().parent / "channels"


NEWS_QA = """

This is a news channel, so also check: the narration tells the story clearly to someone who has never heard of it
(who, what, why, what next), in full sentences that follow on from each other; reciting news outlets ("BBC says",
"Reuters reports") or repeating the same fact is a problem. Also: every real, named person is shown as a labelled ID plate (name and role),
never as an unlabelled or generic cartoon figure that could pass for them (a generic figure standing in for a named
person is a problem; a caricature is major); no smiling figures or cheerful scenes in a story about deaths or
violence; no word cut off at any edge or hidden under the subtitles or a drawn object; the story is told neutrally.
The fix never changes what a line claims or who says it: the facts come from the sources, which you do not see. If a
line is unclear, say what is unclear and ask for clearer words with the same meaning."""


NARRATION = """
Narration (the owner's rule, 19 Dec 2026; it wins over the line rules above): explain the news like a good presenter
telling one friend who has never heard of it. Full, natural sentences of 10 to 20 words, each following on from the
one before with joining words (because, so, after that, but, now). Say who people are and what places or groups are
the first time they come up, and explain any hard word simply. Tell what happened, why, and what it means or what
comes next. Say each fact once. Never say the name of a news outlet or "the sources" in a line.
Every line carries news or background: no filler ("let's see what this is about", "we take no side"). Never add a
conclusion the facts do not state (that a case is closed, a war is over, nobody disputes it), nor a prediction of how
someone will react. Keep every claim about exactly who or what the facts say it is about: never widen it to a whole
people or group. Keep each claim's exact strength: "Iran is on the agenda" or "the main topic" never becomes "Iran will lead the talks"; a goal to stop something stays a goal ("stop Iran getting nuclear weapons", never "stop its nuclear weapons", which says it already has them); "no majority of its own" stays that. At most 140 spoken words in the whole video; count them before you answer.
  wrong: The BBC says 32 people were rescued. The BBC says several others are still missing.
  right: Rescuers pulled 32 people out of the water alive, but several others are still missing.
  choppy (wrong): The Oris Sofi and GMA Sultan caught fire. The third was the Queen B II.
  clear (right): Two of the ships caught fire, and rescue teams rushed out to bring the crews to safety.
Order: what happened and where; who is involved, explained in a few words; what led to it; the key moment or the two
sides' positions; what it means for people; what happens next. Lead with meaning, not lists: give only the names,
numbers and dates a viewer needs to follow the story (at most two people's names and four numbers in all).
Read it back as someone who has heard nothing about this: if any line would make them ask "who?" or "why?", fix it.
Attribute a disputed or unproven claim to whoever makes it (police, a government, a company), not to the outlet."""
RESEARCH_SCHEMA = {
    "type": "object", "additionalProperties": False, "required": ["summary", "sources"],
    "properties": {"summary": {"type": "string"}, "sources": {"type": "array", "maxItems": 5, "items": {
        "type": "object", "additionalProperties": False, "required": ["name", "title", "link"],
        "properties": {"name": {"type": "string"}, "title": {"type": "string"}, "link": {"type": "string"}}}}}}
RESEARCH = """You are the researcher of a neutral world news channel. You get one news story that was picked from headlines.
Search the web and read at least two articles about it from different reliable outlets, then return the JSON.
- summary: 8 to 12 plain sentences, in time order, so that someone who has never heard of this understands it: who each
  person, group and place is, the background and cause, what happened, each side's position, why it matters, and what
  comes next or is still open.
- Use ONLY facts stated in the articles you found; where they disagree, use what most say or leave it out. Never guess,
  predict, or say something is "not reported". Keep every claim about exactly who or what the article says it is about,
  and quote only words an article quotes. Attribute disputed claims to whoever makes them, and do not name the outlets.
- sources: the articles you used, each with its full article link, never a home page."""


def research(story: dict) -> dict:
    """The picked story with the background read from real articles: the picker sees mostly headlines, too thin to
    explain the news from. If the search fails, the picker's own summary stays."""
    try:
        d, _ = p.claude_json(RESEARCH, f"Story: {story['headline']}\n\nWhat the headlines say:\n{story['summary']}\n\nFound at:\n"
                             + "\n".join(f"- {x['name']}: {x['title']} ({x['link']})" for x in story["sources"]),
                             RESEARCH_SCHEMA, "research", tools="WebSearch")
    except Exception as e:  # noqa: BLE001 - never lose the video over the extra reading
        print(f"research failed ({str(e)[:160]}); using the picker's summary", flush=True)
        return story
    links = [{k: x[k][:400] for k in ("name", "title", "link")} for x in d.get("sources", [])
             if re.match(r"https?://[^/]+/.{8,}", x.get("link", ""))]
    if len(d.get("summary", "")) < 300 or not links:
        print("research came back thin; using the picker's summary", flush=True)
        return story
    print("research:", d["summary"], *(x["link"] for x in links), sep="\n  ", flush=True)
    return {**story, "summary": d["summary"].strip()[:3000], "sources": links}
OUTLETS = re.compile(r"\b(BBC|Reuters|AP|Associated Press|Al Jazeera|CNN|CNBC|CBS|NBC|ABC News|NPR|AFP|Sky News|"
                     r"The Guardian|New York Times|Washington Post|the sources|news outlets)\b", re.I)


def outlet_lines(f: dict) -> list[str]:
    """The narration lines that recite a news outlet instead of telling the story ("The BBC says ...")."""
    return [s["en"] for s in f.get("shots", []) if OUTLETS.search((s.get("en") or "").replace("*", ""))]


def config(name: str) -> dict:
    return json.loads((ROOT / name / "config.json").read_text())


def log_of(name: str) -> Path:
    return ROOT / name / "posted.jsonl"


def pick_story(name: str) -> dict:
    """Today's best story the channel has not posted: ranked by worldwide search interest (Google Trends in 5
    countries) and coverage by BBC, Reuters, AP and Al Jazeera (worldnews.py). If those feeds give nothing, the plain
    web-search editor (its own rules in news.md) picks instead."""
    import worldnews
    rows = posted.load(log_of(name))
    rules = (ROOT / name / "news.md").read_text()
    request = None
    req = ROOT / name / "request.json"  # the owner's story for the next video: {"story", "words", "until": "YYYY-MM-DD" (IST)}
    if req.exists():
        import datetime
        request = json.loads(req.read_text())
        today = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=5, minutes=30)).strftime("%Y-%m-%d")
        if request.get("until", "") < today:
            request = None
    try:
        return worldnews.pick(rows, rules, request)
    except worldnews.NoData as e:
        print(f"trend picker had no data ({e}); using the web-search editor", flush=True)
    made = [r.get("topic") or r.get("title", "") for r in rows]
    stories, _ = p.latest_news(made, rules)
    for s in stories:
        hits = posted.repeats(s["headline"], rows) or posted.same_event(s, rows)
        if not hits:
            return s
        print(f"skip (already posted): {s['headline']} ~ {hits[0]}", flush=True)
    raise p.StepError("every story the editor picked was already posted; try again later")


def corrected(story: dict, fix: str) -> tuple[dict, str]:
    """A fix may end with "FACTS: <summary>": facts checked against the articles, which replace the story's summary
    (the plan, the narration and the description are all written from it)."""
    fix, mark, facts = fix.partition("FACTS:")
    return ({**story, "summary": facts.strip()} if facts.strip() else story), fix.strip()


def film(name: str, job: Path) -> None:
    cfg = config(name)
    job.mkdir(parents=True, exist_ok=True)
    fix = os.environ.get("FIX", "").strip()  # a remake: what the last version's quality check found
    prev = Path("prev/story.json")  # render.yml downloads the last run's story when it remakes
    story = json.loads(prev.read_text()) if fix and prev.exists() else research(pick_story(name))
    story, fix = corrected(story, fix)
    src = "\n".join(f"- {x['name']}: {x['title']} ({x['link']})" for x in story["sources"])
    people = "; ".join(f"{x['name']} ({x['role']})" for x in story.get("people", []))
    searches = ", ".join(story.get("search_terms", []) or story.get("keywords", []))
    plan, _ = p.claude_json((ROOT / name / "plan.md").read_text(),
                            f"Story: {story['headline']}\n\nSummary:\n{story['summary']}\n\nSources:\n{src}"
                            + (f"\n\nPeople in the story (name and role, from the sources): {people}" if people else "")
                            + (f"\n\nWhat people search for it: {searches}" if searches else ""),
                            p.PLAN_SCHEMA, "plan", p.PLAN_MODEL, think=False)
    plan.update(format=cfg["format"], subtitles=cfg["lang"], lang=cfg["lang"], for_kids=False, series="", part=1,
                category="education")
    plan["notes"] = (plan.get("notes", "") + f"\nThis is {cfg['name']}, a neutral English news channel, not Know This "
                     f"Daily. Use only these facts: {story['summary']} Sources: "
                     + "; ".join(x["name"] for x in story["sources"]) + ".").strip() + NARRATION
    if fix:
        plan["notes"] += ("\nThis is a remake: the first version of this video failed the quality check. Fix every one of "
                          f"these problems and do not repeat them: {fix}")
    if story.get("people"):
        plan["notes"] += ("\nPeople: show each of these real people only as a labelled ID plate (lib.js plate(): a "
                          "plain silhouette with the name and role, plus the country flag only if the sources give the country and its flag "
                          "is plain stripes), never as a cartoon figure: "
                          + people + ".")
    f, _ = p.write_film(plan)
    if bad := outlet_lines(f):
        print(f"narration names news outlets in {len(bad)} lines; writing it once more", flush=True)
        plan["notes"] += "\nYour last version recited news outlets in these lines. Tell the fact itself: " + " | ".join(bad)
        f, _ = p.write_film(plan)
    f["lang"] = cfg["lang"]
    if cfg.get("narrator") in p.NARRATORS:  # a channel with a fixed narrator (Map The News: Anirban) never varies it
        f["narrator"] = cfg["narrator"]
        f["voice"] = p.NARRATOR_VOICES[cfg["narrator"]].split(",")[0]  # "male" or "female", as the narrator
    if cfg.get("seo") != "off":
        import worldnews
        f = worldnews.seo(f, story)
    (job / "story.json").write_text(json.dumps(story, ensure_ascii=False, indent=1))
    (job / "plan.json").write_text(json.dumps(plan, ensure_ascii=False, indent=1))
    (job / "film.json").write_text(json.dumps(f, ensure_ascii=False, indent=1))
    print(f"{name}: {story['headline']} | {f.get('title')} | {f.get('format')} | {len(f['shots'])} shots", flush=True)


def done(name: str, job: Path) -> dict:
    import brain  # its upload details (meta_of) are the same for every channel
    import qa
    cfg = config(name)
    f = json.loads((job / "film.json").read_text())
    story = json.loads((job / "story.json").read_text())
    meta = brain.meta_of(f)
    sources = "\n".join(f"- {x['name']}: {x['link']}" for x in story["sources"])
    meta["description"] = (meta.get("en_description") or meta["description"]).strip() + (
        f"\n\nSources:\n{sources}\n\nThis video uses AI narration and animated graphics.")
    tags = [h for h in (meta.get("en_hashtags") or meta.get("hashtags") or []) if h.startswith("#")][:8]
    if tags:  # the upload sends only the description, so the hashtags go in it (YouTube shows the first 3 above the title)
        meta["description"] += "\n\n" + " ".join(tags)
    meta["en_description"] = meta["description"]
    meta["title"] = meta["en_title"]
    meta["category_id"] = cfg["category_id"]
    meta["synthetic"] = True  # YouTube: altered or synthetic content
    try:
        qa.SYSTEM = qa.SYSTEM.replace('"Know This Daily"\n(Tamil narration, facts videos)',
                                      f'"{cfg["name"]}"\n(English narration, neutral world news)') + NEWS_QA
        verdict = qa.review(job)
    except Exception as e:  # noqa: BLE001 - no verdict: never upload on its own
        verdict = {"verdict": "error", "problems": [f"the quality check could not run: {e}"], "fix": "", "summary": ""}
    pick = {k: story[k] for k in ("score", "search", "countries", "coverage", "search_terms") if k in story}
    result = {"channel": name, "job": job.name, "topic": story["headline"], "meta": meta, "qa": verdict, "pick": pick,
              "upload": bool(cfg.get("upload")) and verdict.get("verdict") in ("ok", "minor")}
    (job / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1))
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return result


if __name__ == "__main__":
    cmd, name, job = sys.argv[1], sys.argv[2], Path(sys.argv[3]).resolve()
    if cmd == "film":
        film(name, job)
    elif cmd == "done":
        done(name, job)
    else:
        sys.exit(f"unknown command {cmd}")
