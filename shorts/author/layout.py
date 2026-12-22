"""The layout check: every word the scenes put on screen is whole, uncovered and inside the safe area.

Run in the project folder after `python3 build.py`:  python3 layout.py

It opens each built scene (compositions/<id>.html) in Chrome, plays its timeline to a moment every 0.4 s, and for
every visible piece of text (SVG <text> and HTML text) checks:
  - cut by the frame: any part outside the 1080x1920 frame;
  - too low: any part below y 1130, where the subtitles and the app's buttons sit (the bottom of the frame);
  - too high or too far right: above y 168 or right of x 1030;
  - under the brand mark (x 48-470, y 182-246);
  - covered: something drawn on top of it (a desk, a plane, another card) hides most or part of it (2+ of 5 points);
  - overlapping: two texts on top of each other.
A problem counts only when it lasts at least 0.8 s (two moments in a row), so a quick fade does not trip it.
Prints one "LAYOUT: ..." line per problem and exits 1, or "layout ok" and exits 0. If Chrome or Playwright is not
available here it says so and exits 0: the video's own quality check still looks at the frames.
"""
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).parent
STEP = 0.4
SAFE = {"left": 0, "right": 1030, "top": 168, "bottom": 1130}
BRAND = (48, 182, 470, 246)

PAGE = """<!doctype html><html><head><meta charset="utf-8">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Nunito:wght@400;700;900&display=block">
<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script>
<style>*{margin:0;padding:0;box-sizing:border-box}html,body{width:1080px;height:1920px;overflow:hidden;background:#000}
#host{position:absolute;left:0;top:0;width:1080px;height:1920px;overflow:hidden}</style></head>
<body><div id="host"></div><script>window.__timelines = {};</script></body></html>"""

LOAD = """([src, id]) => {
  const host = document.getElementById('host'); host.innerHTML = ''; window.__timelines = {};
  const outer = document.createElement('template'); outer.innerHTML = src;
  const inner = outer.content.querySelector('template');
  const frag = (inner ? inner.content : outer.content);
  const scripts = [];
  [...frag.childNodes].forEach((n) => {
    if (n.nodeName === 'SCRIPT') scripts.push(n.textContent); else host.appendChild(document.importNode(n, true));
  });
  scripts.forEach((t) => (new Function(t))());
  const tl = window.__timelines[id];
  return tl ? tl.duration() : -1;
}"""

MEASURE = """([id, t, safe, brand]) => {
  const tl = window.__timelines[id]; tl.seek(t, false);
  const host = document.getElementById('host');
  const visible = (el) => {
    let op = 1;
    for (let e = el; e && e !== host; e = e.parentElement || e.parentNode) {
      if (!(e instanceof Element)) break;
      const cs = getComputedStyle(e);
      if (cs.display === 'none' || cs.visibility === 'hidden') return 0;
      op *= parseFloat(cs.opacity || '1');
      if (e.tagName === 'text' || e.tagName === 'tspan') op *= parseFloat(cs.fillOpacity || '1');
    }
    return op;
  };
  const items = [];
  host.querySelectorAll('text').forEach((el) => {
    const txt = (el.textContent || '').replace(/\\s+/g, ' ').trim();
    if (txt.length < 2) return;
    items.push({el, txt, r: el.getBoundingClientRect()});
  });
  const walker = document.createTreeWalker(host, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const txt = n.nodeValue.replace(/\\s+/g, ' ').trim();
    const el = n.parentElement;
    if (txt.length < 2 || !el || el.closest('svg,style,script')) continue;
    const range = document.createRange(); range.selectNodeContents(n);
    items.push({el, txt, r: range.getBoundingClientRect()});
  }
  const out = [], seen = [];
  for (const it of items) {
    const r = it.r;
    if (r.width < 4 || r.height < 14) continue;
    if (visible(it.el) < 0.35) continue;
    const key = it.txt.slice(0, 48);
    const probs = [];
    if (r.left < 0 || r.right > 1080 || r.top < 0 || r.bottom > 1920) probs.push(['cut', `cut by the frame edge (x ${Math.round(r.left)}-${Math.round(r.right)}, y ${Math.round(r.top)}-${Math.round(r.bottom)})`]);
    else {
      if (r.bottom > safe.bottom) probs.push(['low', `bottom at y ${Math.round(r.bottom)}, below ${safe.bottom}: the subtitles and the app's buttons cover it (the bottom of the frame)`]);
      if (r.top < safe.top) probs.push(['high', `top at y ${Math.round(r.top)}, above the safe area (${safe.top})`]);
      if (r.right > safe.right) probs.push(['right', `right edge at x ${Math.round(r.right)}, past ${safe.right}`]);
    }
    if (r.right > brand[0] && r.left < brand[2] && r.bottom > brand[1] && r.top < brand[3]) probs.push(['brand', 'under the brand mark (x 48-470, y 182-246)']);
    // covered: sample 5 points inside the text box; another opaque thing on top at 3+ of them
    let hidden = 0, by = '';
    const pts = [[0.5, 0.5], [0.25, 0.4], [0.75, 0.4], [0.25, 0.65], [0.75, 0.65]];
    for (const [fx, fy] of pts) {
      const x = r.left + r.width * fx, y = r.top + r.height * fy;
      if (x < 0 || y < 0 || x >= 1080 || y >= 1920) continue;
      const hit = document.elementFromPoint(x, y);
      if (!hit || hit === it.el || it.el.contains(hit) || hit.contains(it.el) || hit === host) continue;
      if (hit.closest && hit.closest('text') === it.el) continue;
      const hb = hit.getBoundingClientRect();
      if (hb.width * hb.height > 0.6 * 1080 * 1920) continue;  // a full-frame tint or background, not a cover
      if (visible(hit) < 0.5) continue;
      hidden++;
      by = hit.tagName.toLowerCase() + (hit.id ? '#' + hit.id : '') + ((hit.textContent || '').trim() && hit.tagName === 'text' ? ` ("${hit.textContent.trim().slice(0, 30)}")` : '');
    }
    if (hidden >= 3) probs.push(['covered', `covered by ${by}`]);
    else if (hidden == 2) probs.push(['covered', `partly covered by ${by} (a sliced or half-hidden line)`]);
    for (const o of seen) {
      const ix = Math.max(0, Math.min(r.right, o.r.right) - Math.max(r.left, o.r.left));
      const iy = Math.max(0, Math.min(r.bottom, o.r.bottom) - Math.max(r.top, o.r.top));
      const small = Math.min(r.width * r.height, o.r.width * o.r.height);
      if (small > 0 && ix * iy > 0.25 * small && !it.el.contains(o.el) && !o.el.contains(it.el)) probs.push(['overlap', `overlaps the text "${o.txt.slice(0, 40)}"`]);
    }
    seen.push(it);
    for (const [kind, msg] of probs) out.push({key, kind, msg});
  }
  return out;
}"""


def times(clock: dict) -> list[float]:
    d = clock["D"]
    ts = {round(i * STEP + 0.2, 2) for i in range(int(d / STEP)) if i * STEP + 0.2 < d - 0.05}
    return sorted(ts)


def main() -> int:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("layout check skipped: playwright is not installed here")
        return 0
    scenes = json.loads((HERE / "scenes.json").read_text())
    timing = json.loads((HERE / "timing.json").read_text())
    shots, dur = timing["shots"], timing["duration"]
    problems, checks = [], 0
    try:
        pw = sync_playwright().start()
        b = pw.chromium.launch(channel="chrome", headless=True, args=["--disable-gpu"])
    except Exception as e:  # noqa: BLE001 - no Chrome here
        print(f"layout check skipped: no browser ({str(e)[:120]})")
        return 0
    try:
        page = b.new_page(viewport={"width": 1080, "height": 1920})
        local = next(iter(sorted(HERE.glob("node_modules/**/gsap/dist/gsap.min.js"))), None) or next(
            iter(sorted(pathlib.Path.home().glob(".npm/_npx/*/node_modules/gsap/dist/gsap.min.js"))), None)
        if local:  # the same GSAP the renderer ships, so the check also works without the CDN
            page.route("**/gsap.min.js", lambda route: route.fulfill(path=str(local), content_type="text/javascript"))
        page.set_content(PAGE, wait_until="load", timeout=60000)
        try:
            page.evaluate("document.fonts.ready.then(() => true)")
        except Exception:  # noqa: BLE001
            pass
        for n, s in enumerate(scenes):
            f = HERE / "compositions" / f"{s['id']}.html"
            if not f.exists():
                problems.append(f"LAYOUT: scene {s['id']}: compositions/{s['id']}.html is missing; run python3 build.py first")
                continue
            start = 0.0 if n == 0 else shots[s["shots"][0]]["start"]
            end = dur if n == len(scenes) - 1 else shots[s["shots"][-1] + 1]["start"]
            try:
                d = page.evaluate(LOAD, [f.read_text(), s["id"]])
            except Exception as e:  # noqa: BLE001 - a scene that throws is a build problem, reported by hf check
                problems.append(f"LAYOUT: scene {s['id']}: its script failed in the browser: {str(e)[:200]}")
                continue
            if d < 0:
                continue
            runs: dict = {}  # (text, kind) -> [first time, last time, moments in a row, message]
            hits: dict = {}
            prev: set = set()
            for t in times({"D": end - start}):
                found = page.evaluate(MEASURE, [s["id"], t, SAFE, BRAND])
                checks += 1
                now = {(x["key"], x["kind"]): x["msg"] for x in found}
                for k, msg in now.items():
                    run = runs[k] if k in prev else [t, t, 0, msg]
                    run[1], run[2] = t, run[2] + 1
                    runs[k] = run
                    if run[2] >= 2 and (k not in hits or hits[k][0] == run[0]):
                        hits[k] = list(run)
                prev = set(now)
            for (txt, kind), (a, z, c, msg) in hits.items():
                problems.append(f'LAYOUT: scene {s["id"]} at {a:.1f}-{z:.1f} s (scene time): "{txt}" {msg}')
    finally:
        b.close()
        pw.stop()
    if problems:
        print("\n".join(problems[:40]))
        print(f"{len(problems)} layout problem(s): move, shrink or re-time these words so each one stays whole, uncovered "
              f"and inside x 60-1020, y 260-1120 for its whole time on screen; then python3 build.py && python3 layout.py")
        return 1
    print(f"layout ok: {len(scenes)} scenes, {checks} moments checked")
    return 0


if __name__ == "__main__":
    sys.exit(main())
