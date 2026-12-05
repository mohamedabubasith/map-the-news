"""Captions end where a phrase ends: python3 tests/test_captions.py"""
import pathlib

src = (pathlib.Path(__file__).parent.parent / "shorts" / "pipeline.py").read_text()
ns: dict = {}
exec(src[src.index("_WEAK = set("):src.index("def timeline(")], ns)
split_words, WEAK = ns["split_words"], ns["_WEAK"]

for line in ["Nvidia's boss Jensen Huang just faced grilling over AI chips.",
             "On Friday, 4 December, a US F-16 went down near the Strait of Hormuz.",
             "CENTCOM says the pilot ejected and was rescued in good condition, and an investigation has started."]:
    chunks = split_words(line)
    assert " ".join(chunks) == " ".join(line.split()), chunks
    assert all(c.split()[-1].lower().strip(",.") not in WEAK for c in chunks), chunks
    assert all(len(c.split()) <= 8 for c in chunks), chunks
print("ok")
