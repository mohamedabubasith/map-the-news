"""The news narration tells the story; lines that recite outlets are caught (channel.outlet_lines)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import channel  # noqa: E402


def film(*lines):
    return {"shots": [{"en": x} for x in lines]}


assert channel.outlet_lines(film("The BBC says *32* people were rescued.", "*Al Jazeera* says it set off from Libya."))
assert channel.outlet_lines(film("Watch the *sources*."))
assert not channel.outlet_lines(film("Rescuers pulled *32* people out alive.", "Police say the apartment was empty.",
                                     "Follow Map The News for the *world* in a minute."))
story = {"headline": "h", "summary": "old"}
assert channel.corrected(story, "Move the label. FACTS: new facts") == ({"headline": "h", "summary": "new facts"}, "Move the label.")
assert channel.corrected(story, "Move the label.") == (story, "Move the label.")
assert channel.corrected(story, "") == (story, "")
print("ok")

# research: real article links and a full summary replace the picker's; anything thin or failing keeps the story
story = {"headline": "h", "summary": "short", "sources": [{"name": "AP", "title": "t", "link": "https://apnews.com"}], "people": []}
real = channel.p.claude_json
full = {"summary": "x" * 400, "sources": [{"name": "AP", "title": "t", "link": "https://apnews.com/article/abc-123"},
                                          {"name": "BBC", "title": "t", "link": "https://bbc.com/"}]}
try:
    channel.p.claude_json = lambda *a, **k: (full, {})
    got = channel.research(story)
    assert got["summary"] == "x" * 400 and [x["name"] for x in got["sources"]] == ["AP"]
    channel.p.claude_json = lambda *a, **k: ({**full, "summary": "thin"}, {})
    assert channel.research(story) == story

    def down(*a, **k):
        raise channel.p.StepError("no search")
    channel.p.claude_json = down
    assert channel.research(story) == story
finally:
    channel.p.claude_json = real
print("research ok")
