// Shared helpers, inlined into every scene where it says /*LIB*/ (see AUTHOR.md).
const NS = "http://www.w3.org/2000/svg";
const $ = (s) => document.querySelector(s);
const INK = "#1F1235", DOT = "#FFD23F", CREAM = "#FFF4DC";
function mk(p, tag, a) { const e = document.createElementNS(NS, tag); for (const k in a) e.setAttribute(k, a[k]); p.appendChild(e); return e; }
function rng(s) { return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }
// finite yoyo loop standing in for an endless one (no repeat:-1 allowed)
function amb(tl, t, vars, half, at, total) { tl.to(t, Object.assign({ duration: half, ease: "sine.inOut", repeat: Math.max(1, Math.round(total / half) - 1), yoyo: true }, vars), at); }
// camera: world point (px,py) lands on screen point (sx,sy) at scale s
const _camInit = new Set();
function cam(tl, sel, s, px, py, sx, sy, dur, at, ease) {
  // svgOrigin is read through the element's current matrix, so set it once at identity and never again
  [].concat(sel).forEach((q) => { if (!_camInit.has(q)) { gsap.set(q, { svgOrigin: "0 0" }); _camInit.add(q); } });
  const v = { scale: s, x: sx - px * s, y: sy - py * s };
  if (!dur) (at ? tl.set(sel, v, at) : gsap.set(sel, v)); else tl.to(sel, Object.assign(v, { duration: dur, ease: ease || "power2.inOut" }), at);
}
// two-bone arm drawn along +x from shoulder S; p = [x, y, elbowSide, toolAngleDeg]
function ik(S, L1, L2, tx, ty, side, tool) { const dx = tx - S.x, dy = ty - S.y; let d = Math.hypot(dx, dy); d = Math.min(L1 + L2 - 1, Math.max(Math.abs(L1 - L2) + 1, d)); const base = Math.atan2(dy, dx), A = Math.acos((L1 * L1 + d * d - L2 * L2) / (2 * L1 * d)); const sa = base + side * A; const ex = S.x + L1 * Math.cos(sa), ey = S.y + L1 * Math.sin(sa); const fa = Math.atan2(S.y + d * Math.sin(base) - ey, S.x + d * Math.cos(base) - ex); const D = 180 / Math.PI; return { sa: sa * D, rel: (fa - sa) * D, wr: tool - fa * D }; }
function reach(tl, a, p, dur, at, ease) { const k = ik(a.S, a.L1, a.L2, p[0], p[1], p[2], p[3]); const o = [a.S.x + " " + a.S.y, (a.S.x + a.L1) + " " + a.S.y, (a.S.x + a.L1 + a.L2) + " " + a.S.y]; const r = [k.sa, k.rel, k.wr], t = [a.u, a.f, a.h]; for (let i = 0; i < 3; i++) { if (!t[i]) continue; if (!dur) (at ? tl.set(t[i], { rotation: r[i], svgOrigin: o[i] }, at) : gsap.set(t[i], { rotation: r[i], svgOrigin: o[i] })); else tl.to(t[i], { rotation: r[i] + "_short", svgOrigin: o[i], duration: dur, ease: ease || "power2.inOut" }, at); } }
function gearD(cx, cy, r, n, t) { let d = ""; const ri = r - t, w = Math.PI / n; const p = (rad, a) => (cx + rad * Math.cos(a)).toFixed(1) + " " + (cy + rad * Math.sin(a)).toFixed(1); for (let i = 0; i < n; i++) { const a0 = (i / n) * 2 * Math.PI; d += (i ? "L" : "M") + p(ri, a0 - w * 0.55) + "L" + p(r, a0 - w * 0.32) + "L" + p(r, a0 + w * 0.32) + "L" + p(ri, a0 + w * 0.55); } return d + "Z"; }
function gears(root) { document.querySelectorAll(root + " path[data-gear]").forEach((e) => { const v = e.getAttribute("data-gear").split(",").map(Number); e.setAttribute("d", gearD(v[0], v[1], v[2], v[3], v[4])); }); }
function hexPack(cx, cy, R, sp) { const out = []; const h = sp * 0.866; for (let j = -20; j <= 20; j++) for (let i = -20; i <= 20; i++) { const x = i * sp + (j & 1 ? sp / 2 : 0), y = j * h; if (x * x + y * y <= R * R) out.push({ x: cx + x, y: cy + y }); } out.sort((a, b) => b.y - a.y || a.x - b.x); return out; }
// ID plate for a real, named person (Map The News): a plain silhouette with no face, the name, the role and a flag
// badge, so viewers always know who is who and nobody is caricatured. Returns the plate's <g> (animate it as a whole).
// o = { id, x, y (portrait centre), r (portrait radius, default 96), name, role, flag: ["#hex", ...] stripes top to
//       bottom (optional), vflag: true for vertical stripes, w: max text width (default 440), ring: portrait ring colour }
function plate(p, o) {
  const r = o.r || 96, w = o.w || 440, g = mk(p, "g", { id: o.id });
  mk(g, "circle", { cx: o.x, cy: o.y, r: r, fill: CREAM, stroke: o.ring || INK, "stroke-width": 8 });
  const cp = o.id + "-clip", d = mk(g, "defs", {}), c = mk(d, "clipPath", { id: cp });
  mk(c, "circle", { cx: o.x, cy: o.y, r: r - 4 });
  const s = mk(g, "g", { "clip-path": `url(#${cp})`, fill: "#5B5570" });
  mk(s, "circle", { cx: o.x, cy: o.y - r * 0.18, r: r * 0.36 });
  mk(s, "path", { d: `M ${o.x - r * 0.82} ${o.y + r} Q ${o.x - r * 0.78} ${o.y + r * 0.28} ${o.x} ${o.y + r * 0.26} Q ${o.x + r * 0.78} ${o.y + r * 0.28} ${o.x + r * 0.82} ${o.y + r} Z` });
  if (o.flag && o.flag.length) {
    const fx = o.x + r * 0.72, fy = o.y + r * 0.66, fr = r * 0.34, fc = o.id + "-flag", f2 = mk(d, "clipPath", { id: fc });
    mk(f2, "circle", { cx: fx, cy: fy, r: fr });
    const fg = mk(g, "g", { "clip-path": `url(#${fc})` }), n = o.flag.length;
    o.flag.forEach((col, i) => mk(fg, "rect", o.vflag ? { x: fx - fr + (2 * fr * i) / n, y: fy - fr, width: (2 * fr) / n + 1, height: 2 * fr, fill: col }
      : { x: fx - fr, y: fy - fr + (2 * fr * i) / n, width: 2 * fr, height: (2 * fr) / n + 1, fill: col }));
    mk(g, "circle", { cx: fx, cy: fy, r: fr, fill: "none", stroke: INK, "stroke-width": 5 });
  }
  const ty = o.y + r + 24, card = mk(g, "rect", { x: o.x - w / 2, y: ty, width: w, height: o.role ? 118 : 72, rx: 18, fill: CREAM, stroke: INK, "stroke-width": 5 });
  const fit = (t, size) => { const L = t.getComputedTextLength ? t.getComputedTextLength() : 0; if (L > w - 36) { t.setAttribute("textLength", w - 36); t.setAttribute("lengthAdjust", "spacingAndGlyphs"); } return L; };
  const nm = mk(g, "text", { x: o.x, y: ty + 54, "text-anchor": "middle", "font-family": "Nunito, sans-serif", "font-weight": 900, "font-size": 44, fill: INK });
  nm.textContent = o.name; let L = fit(nm);
  if (o.role) {
    const rl = mk(g, "text", { x: o.x, y: ty + 98, "text-anchor": "middle", "font-family": "Nunito, sans-serif", "font-weight": 700, "font-size": 32, fill: "#4A4560" });
    rl.textContent = o.role; L = Math.max(L, fit(rl));
  }
  const cw = Math.min(w, Math.max(220, L + 44));
  card.setAttribute("x", o.x - cw / 2); card.setAttribute("width", cw);
  return g;
}
// Real map (Map The News): every country's true shape from Natural Earth 1:50m, drawn in a lon/lat window, with thin
// borders. Never draw a country, coast or island by hand. Returns { g, xy } where xy(lon, lat) gives the [x, y] of any
// place inside the map: put every pin, label anchor, route and plate leader at xy(...).
// o = { id, box: [lonW, latS, lonE, latN] (lonE may pass 180 for a Pacific view, e.g. [70, 0, 300, 60]),
//       x, y, w, h (the map's rectangle in the parent's units), land (fill, default "#2E4A6B"), sea (default "#0F1F38"),
//       stroke (coast colour, default "#8FB3D9"), sw (coast width, default 2.5), border (border colour, default "#5C7FA6"),
//       hi: { "Romania": "#F2B33D", ... } the story's countries in their own colour (names as Natural Earth has them:
//       "United States of America", "United Kingdom", "Dem. Rep. Congo"; an unknown name throws an error with close names),
//       borders: false = coastlines only, for a story about disputed land }.
// Each highlighted country's path has the id o.id + "-" + its letters in lower case ("m-romania"): fade it in on its word.
// A map that shows Kashmir draws coastlines only, with no borders and no highlight, so no side's line is shown.
function worldmap(p, o) {
  const [w0, s0, e0, n0] = o.box, mid = ((s0 + n0) / 2) * Math.PI / 180, kx = Math.cos(mid);
  const k = Math.min(o.w / ((e0 - w0) * kx), o.h / (n0 - s0)), ox = o.x + (o.w - (e0 - w0) * kx * k) / 2, oy = o.y + (o.h - (n0 - s0) * k) / 2;
  const xy = (lon, lat) => { while (lon < w0 - 90) lon += 360; while (lon > e0 + 90) lon -= 360; return [ox + (lon - w0) * kx * k, oy + (n0 - lat) * k]; };
  const g = mk(p, "g", { id: o.id }), land = o.land || "#2E4A6B", hi = o.hi || {}, all = window.KTD_COUNTRIES || {};
  const x1 = w0 - (ox - o.x) / (kx * k), x2 = e0 + (ox - o.x) / (kx * k), y1 = s0 - (oy - o.y) / k, y2 = n0 + (oy - o.y) / k;  // the whole rectangle is filled
  const plain = o.borders === false || (x1 < 79 && x2 > 73 && y1 < 36.5 && y2 > 33);
  for (const n in hi) if (!all[n]) throw new Error("worldmap: no country named " + n + "; close names: " + Object.keys(all).filter((c) => c[0] === n[0]).join(", "));
  mk(g, "rect", { x: o.x, y: o.y, width: o.w, height: o.h, fill: o.sea || "#0F1F38" });
  const cp = o.id + "-clip", c = mk(mk(g, "defs", {}), "clipPath", { id: cp });
  mk(c, "rect", { x: o.x, y: o.y, width: o.w, height: o.h });
  const m = mk(g, "g", { "clip-path": `url(#${cp})`, "stroke-linejoin": "round", "fill-rule": "evenodd" }), shapes = {};
  for (const name in all) {
    let d = "";
    for (const ring of all[name]) {
      let a = 1e9, b = -1e9, lo = 1e9, up = -1e9;
      for (let i = 0; i < ring.length; i += 2) { a = Math.min(a, ring[i]); b = Math.max(b, ring[i]); lo = Math.min(lo, ring[i + 1]); up = Math.max(up, ring[i + 1]); }
      if (up < y1 || lo > y2) continue;
      for (const sh of [-360, 0, 360]) {
        if (b + sh < x1 || a + sh > x2) continue;
        for (let i = 0; i < ring.length; i += 2) d += (i ? "L" : "M") + (ox + (ring[i] + sh - w0) * kx * k).toFixed(1) + " " + (oy + (n0 - ring[i + 1]) * k).toFixed(1);
        d += "Z";
      }
    }
    if (d) shapes[name] = d;
  }
  const sw = o.sw || 2.5, coast = Object.values(shapes).join("");
  mk(m, "path", { d: coast, fill: land, stroke: o.stroke || "#8FB3D9", "stroke-width": sw * 2 });  // the coast shows outside the land drawn next
  for (const name in shapes) mk(m, "path", { d: shapes[name], fill: land, stroke: plain ? land : o.border || "#5C7FA6", "stroke-width": plain ? 2 : 1.6 });
  if (!plain) for (const name in hi) if (shapes[name]) mk(m, "path", { id: o.id + "-" + name.toLowerCase().replace(/[^a-z]/g, ""), d: shapes[name], fill: hi[name], stroke: "#FFFFFF", "stroke-width": sw });
  return { g, xy };
}
