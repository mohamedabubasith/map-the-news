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
import sys
from pathlib import Path

import posted
from shorts import pipeline as p

ROOT = Path(__file__).resolve().parent / "channels"


NEWS_QA = """

This is a news channel, so also check: every real, named person is shown as a labelled ID plate (name and role),
never as an unlabelled or generic cartoon figure that could pass for them (a generic figure standing in for a named
person is a problem; a caricature is major); no smiling figures or cheerful scenes in a story about deaths or
violence; no word cut off at any edge or hidden under the subtitles or a drawn object; the story is told neutrally."""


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


def film(name: str, job: Path) -> None:
    cfg = config(name)
    job.mkdir(parents=True, exist_ok=True)
    fix = os.environ.get("FIX", "").strip()  # a remake: what the last version's quality check found
    prev = Path("prev/story.json")  # render.yml downloads the last run's story when it remakes
    story = json.loads(prev.read_text()) if fix and prev.exists() else pick_story(name)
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
                     + "; ".join(x["name"] for x in story["sources"]) + ".").strip()
    if fix:
        plan["notes"] += ("\nThis is a remake: the first version of this video failed the quality check. Fix every one of "
                          f"these problems and do not repeat them: {fix}")
    if story.get("people"):
        plan["notes"] += ("\nPeople: show each of these real people only as a labelled ID plate (lib.js plate(): a "
                          "plain silhouette with the name and role, plus the country flag only if the sources give the country and its flag "
                          "is plain stripes), never as a cartoon figure: "
                          + people + ".")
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
