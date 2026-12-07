"""The HTML shell shared by the repository map and the diff report.

One static page: inline CSS, inline script, and a JSON data block filled in
by :mod:`.reports`. The script builds every element with ``createElement`` /
``createElementNS`` and sets text with ``textContent``, so names from the
repository are never parsed as HTML.
"""

PAGE_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:">
<title>{{TITLE}}</title>
<style>
  :root { --bg:#0d0f12; --panel:#14171c; --line:#262b33; --text:#e7e9ec; --muted:#8b929c; --amber:#f59e0b; --violet:#a78bfa; }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--bg); color:var(--text); font:14px/1.5 ui-sans-serif, -apple-system, "Segoe UI", Roboto, sans-serif; }
  main { max-width:1640px; margin:0 auto; padding:28px 32px 48px; }
  header h1 { font-size:22px; margin:0 0 4px; font-weight:650; letter-spacing:-.01em; }
  header .sub { color:var(--muted); font-size:13px; }
  .tabs { display:flex; gap:6px; margin:18px 0 16px; }
  .tabs a { color:var(--muted); text-decoration:none; padding:8px 14px; border:1px solid var(--line); border-radius:8px; font-size:13px; }
  .tabs a.on { color:var(--text); background:var(--panel); border-color:#3a414c; }
  .layout { display:grid; grid-template-columns:minmax(0,1fr) 360px; gap:20px; align-items:start; }
  .card { background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:16px 18px; }
  .stage { position:relative; background:radial-gradient(circle at 50% 45%, #15181e 0%, #0d0f12 75%); border:1px solid var(--line); border-radius:14px; overflow:hidden; touch-action:pan-x pan-y; }
  .stage.zoomed { touch-action:none; cursor:grab; }
  .stage.dragging { cursor:grabbing; }
  .stage svg { display:block; width:100%; height:auto; user-select:none; -webkit-user-select:none; }
  .stagebar { display:flex; align-items:flex-start; justify-content:space-between; gap:12px; margin-top:8px; }
  .readout { flex:1; min-width:0; min-height:36px; color:var(--muted); font:12px/1.5 ui-monospace, SFMono-Regular, Menlo, monospace; overflow-wrap:anywhere; }
  .readout b { color:var(--text); font-weight:600; }
  .zoombar { display:flex; gap:6px; flex:none; }
  .zoombar button { min-width:36px; height:36px; padding:0 10px; border-radius:8px; border:1px solid #3a414c; background:var(--panel); color:var(--text); font:600 15px/1 ui-sans-serif, -apple-system, "Segoe UI", Roboto, sans-serif; cursor:pointer; touch-action:manipulation; }
  .zoombar button:hover { border-color:#56606e; }
  .zoombar button:focus-visible, .tabs a:focus-visible { outline:2px solid var(--amber); outline-offset:2px; }
  .zoombar button:disabled { opacity:.4; cursor:default; }
  .nolabel, svg .labels { pointer-events:none; }
  .eyebrow { font:600 11px/1.4 ui-monospace, SFMono-Regular, Menlo, monospace; letter-spacing:.08em; text-transform:uppercase; color:var(--muted); margin:0 0 8px; }
  .panel h2 { font-size:16px; margin:0 0 2px; word-break:break-all; }
  .panel .big { font-size:30px; font-weight:650; }
  .panel section { border-top:1px solid var(--line); padding-top:12px; margin-top:12px; }
  .row { display:flex; justify-content:space-between; gap:10px; font-size:13px; padding:3px 0; }
  .row .k { color:var(--text); overflow:hidden; text-overflow:ellipsis; white-space:nowrap; font-family:ui-monospace, SFMono-Regular, Menlo, monospace; font-size:12px; }
  .row .v { color:var(--muted); white-space:nowrap; font-variant-numeric:tabular-nums; }
  .legend { display:flex; flex-wrap:wrap; gap:14px; margin-top:10px; color:var(--muted); font-size:12px; }
  .legend i { display:inline-block; width:10px; height:10px; border-radius:50%; margin-right:6px; vertical-align:-1px; }
  .legend i.sq { border-radius:2px; }
  .muted { color:var(--muted); }
  .tiles { display:grid; grid-template-columns:repeat(5, minmax(0,1fr)); gap:0; border-top:1px solid var(--line); margin-top:18px; }
  .tile { padding:14px 16px 4px 0; border-right:1px solid var(--line); margin-right:16px; }
  .tile:last-child { border-right:none; }
  .tile .eyebrow { overflow-wrap:anywhere; }
  .tile .n { font-size:30px; font-weight:650; font-variant-numeric:tabular-nums; }
  .tile .note { color:var(--muted); font-size:12px; }
  .headline { font-size:18px; margin:18px 0 0; max-width:1100px; }
  h3 { font-size:17px; margin:34px 0 4px; }
  p.lead { color:var(--muted); margin:0 0 14px; max-width:900px; }
  table { width:100%; border-collapse:collapse; font-size:13px; table-layout:fixed; }
  td { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  th { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; text-align:left; color:var(--muted); font-weight:600; font-size:11px; letter-spacing:.06em; text-transform:uppercase; padding:6px 10px; border-bottom:1px solid var(--line); }
  td { padding:7px 10px; border-bottom:1px solid #1c2026; vertical-align:top; }
  td code, .mono { font-family:ui-monospace, SFMono-Regular, Menlo, monospace; font-size:12px; }
  .pill { display:inline-block; padding:1px 8px; border-radius:999px; font-size:11px; border:1px solid var(--line); color:var(--muted); }
  .pill.breaking { color:#fecaca; border-color:#7f1d1d; background:#2a1215; }
  .pill.signature, .pill.removed, .pill.renamed { color:#fde68a; border-color:#78350f; }
  .pill.added { color:#bbf7d0; border-color:#14532d; }
  th.c-num { width:6%; } th.c-sym { width:36%; } th.c-where { width:34%; } th.c-change { width:13%; } th.c-callers { width:11%; }
  .sub-where { display:none; color:var(--muted); font-size:11px; overflow:hidden; text-overflow:ellipsis; direction:rtl; text-align:left; }
  .impact-list { display:none; }
  .impact-target { display:flex; flex-wrap:wrap; align-items:baseline; gap:4px 8px; }
  .impact-target code { font-weight:650; overflow-wrap:anywhere; }
  .caller { margin:6px 0 0 4px; padding:2px 0 2px 10px; border-left:2px solid #5b4a8a; min-width:0; }
  .caller.test { border-left-color:#374151; }
  .caller code, .impact-path { display:block; overflow-wrap:anywhere; }
  .caller .p, .impact-path { display:block; overflow-wrap:anywhere; color:var(--muted); font-size:11px; }
  .impact-item + .impact-item { border-top:1px solid var(--line); margin-top:12px; padding-top:12px; }
  .grid2 { display:grid; grid-template-columns:minmax(0,1.4fr) minmax(0,1fr); gap:28px; }
  .grid2 > div { min-width:0; }
  .stage svg.square { max-height:860px; width:auto; max-width:100%; margin:0 auto; }
  svg text { font-family:ui-sans-serif, -apple-system, "Segoe UI", Roboto, sans-serif; }
  .file { cursor:pointer; transition:opacity .15s; }
  svg.selecting .file { opacity:.12; }
  svg.selecting .file.hit { opacity:1; }
  svg.selecting .file.sel { opacity:1; stroke:#fff; stroke-width:1.6; }
  svg.selecting .band { opacity:.08; }
  @media (max-width: 1100px) {
    .layout, .grid2 { grid-template-columns:minmax(0,1fr); }
    .tiles { grid-template-columns:repeat(2, minmax(0,1fr)); }
    .tile:nth-child(2n) { border-right:none; }
  }
  @media (max-width: 720px) {
    main { padding:18px 14px 36px; }
    header h1 { font-size:19px; overflow-wrap:anywhere; }
    .headline { font-size:16px; }
    .tile { padding-right:10px; margin-right:10px; }
    .tile .n { font-size:26px; }
    .card { padding:12px 12px; }
    th, td { padding:6px 6px; }
    th.c-where, td.c-where { display:none; }
    th.c-num { width:10%; } th.c-sym { width:50%; } th.c-change { width:24%; } th.c-callers { width:16%; }
    .sub-where { display:block; }
    .impact-svg { display:none; }
    .impact-list { display:block; }
  }
</style>
</head>
<body>
<main id="app"><header><h1>{{TITLE}}</h1></header></main>
<script type="application/json" id="cgc-data">{{DATA}}</script>
<script>
(function () {
  "use strict";
  var DATA = JSON.parse(document.getElementById("cgc-data").textContent);
  var SVGNS = "http://www.w3.org/2000/svg";

  function h(tag, attrs, kids) {
    var el = document.createElement(tag);
    for (var k in (attrs || {})) { if (k === "cls") el.className = attrs[k]; else el.setAttribute(k, attrs[k]); }
    add(el, kids);
    return el;
  }
  function s(tag, attrs, kids) {
    var el = document.createElementNS(SVGNS, tag);
    for (var k in (attrs || {})) { el.setAttribute(k, attrs[k]); }
    add(el, kids);
    return el;
  }
  function add(el, kids) {
    if (kids === undefined || kids === null) return;
    if (!Array.isArray(kids)) kids = [kids];
    kids.forEach(function (kid) {
      if (kid === null || kid === undefined) return;
      if (typeof kid === "string" || typeof kid === "number") el.appendChild(document.createTextNode(String(kid)));
      else el.appendChild(kid);
    });
  }
  function tip(el, text) { el.appendChild(s("title", {}, text)); el._info = text; return el; }
  function plural(n, word) { return n + " " + word + (n === 1 ? "" : "s"); }
  var NARROW = window.matchMedia ? window.matchMedia("(max-width: 720px)") : {matches: false, addEventListener: function () {}};
  function onNarrowChange(fn) {
    if (NARROW.addEventListener) NARROW.addEventListener("change", fn); else if (NARROW.addListener) NARROW.addListener(fn);
  }

  // A map stage with zoom and pan. Buttons sit below the drawing, never on it;
  // ctrl/cmd + wheel and trackpad or touch pinch zoom; drag pans once zoomed.
  // Tapping or hovering a shape names it in the readout, since tooltips need a mouse.
  function mapStage(svg, box, idleText) {
    var stage = h("div", {cls: "stage"}, svg);
    var readout = h("div", {cls: "readout", "aria-live": "polite"}, idleText);
    var zin = h("button", {type: "button", "aria-label": "Zoom in", title: "Zoom in"}, "+");
    var zout = h("button", {type: "button", "aria-label": "Zoom out", title: "Zoom out"}, "\u2212");
    var reset = h("button", {type: "button", "aria-label": "Reset zoom", title: "Reset zoom"}, "Reset");
    var wrap = h("div", {}, [stage, h("div", {cls: "stagebar"}, [readout, h("div", {cls: "zoombar"}, [zout, zin, reset])])]);
    var vb = box.slice(), k = 1, listeners = [], moved = 0, pointers = {}, pinch = null, last = null;
    function clamp() {
      vb[2] = box[2] / k; vb[3] = box[3] / k;
      vb[0] = Math.min(Math.max(vb[0], box[0]), box[0] + box[2] - vb[2]);
      vb[1] = Math.min(Math.max(vb[1], box[1]), box[1] + box[3] - vb[3]);
    }
    function apply() {
      svg.setAttribute("viewBox", vb.join(" "));
      stage.className = "stage" + (k > 1.001 ? " zoomed" : "");
      zout.disabled = k <= 1.001; reset.disabled = k <= 1.001; zin.disabled = k >= 11.99;
      listeners.forEach(function (fn) { fn(k); });
    }
    function zoomAt(f, fx, fy) {
      var nk = Math.min(Math.max(k * f, 1), 12);
      if (Math.abs(nk - k) < 1e-6) return;
      var ux = vb[0] + fx * vb[2], uy = vb[1] + fy * vb[3];
      k = nk; vb[2] = box[2] / k; vb[3] = box[3] / k;
      vb[0] = ux - fx * vb[2]; vb[1] = uy - fy * vb[3];
      clamp(); apply();
    }
    function frac(x, y) {
      var r = svg.getBoundingClientRect();
      return [Math.min(Math.max((x - r.left) / r.width, 0), 1), Math.min(Math.max((y - r.top) / r.height, 0), 1)];
    }
    zin.addEventListener("click", function () { zoomAt(1.6, 0.5, 0.5); });
    zout.addEventListener("click", function () { zoomAt(1 / 1.6, 0.5, 0.5); });
    reset.addEventListener("click", function () { k = 1; vb = box.slice(); apply(); });
    svg.addEventListener("wheel", function (ev) {
      if (!ev.ctrlKey && !ev.metaKey) return;
      ev.preventDefault();
      var f = frac(ev.clientX, ev.clientY);
      zoomAt(Math.exp(-ev.deltaY * 0.01), f[0], f[1]);
    }, {passive: false});
    svg.addEventListener("pointerdown", function (ev) {
      pointers[ev.pointerId] = [ev.clientX, ev.clientY];
      var ids = Object.keys(pointers);
      if (ids.length === 1) { moved = 0; last = [ev.clientX, ev.clientY]; }
      if (ids.length === 2) {
        var a = pointers[ids[0]], b = pointers[ids[1]];
        pinch = {d: Math.hypot(a[0] - b[0], a[1] - b[1]) || 1};
        moved = 99;
      }
    });
    svg.addEventListener("pointermove", function (ev) {
      if (!pointers[ev.pointerId]) return;
      pointers[ev.pointerId] = [ev.clientX, ev.clientY];
      var ids = Object.keys(pointers);
      if (ids.length === 2 && pinch) {
        var a = pointers[ids[0]], b = pointers[ids[1]], d = Math.hypot(a[0] - b[0], a[1] - b[1]) || 1;
        var f = frac((a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
        zoomAt(d / pinch.d, f[0], f[1]); pinch.d = d;
        ev.preventDefault();
      } else if (ids.length === 1 && k > 1.001 && last) {
        var dx = ev.clientX - last[0], dy = ev.clientY - last[1];
        moved += Math.abs(dx) + Math.abs(dy);
        last = [ev.clientX, ev.clientY];
        if (moved > 6) {
          if (!svg.hasPointerCapture(ev.pointerId)) svg.setPointerCapture(ev.pointerId);
          stage.className = "stage zoomed dragging";
          var r = svg.getBoundingClientRect();
          vb[0] -= dx * vb[2] / r.width; vb[1] -= dy * vb[3] / r.height;
          clamp(); svg.setAttribute("viewBox", vb.join(" "));
        }
      }
    });
    function lift(ev) {
      delete pointers[ev.pointerId];
      if (Object.keys(pointers).length < 2) pinch = null;
      if (!Object.keys(pointers).length) { last = null; if (k > 1.001) stage.className = "stage zoomed"; }
    }
    svg.addEventListener("pointerup", lift);
    svg.addEventListener("pointercancel", lift);
    // A drag or pinch is not a click: swallow the click that ends it.
    svg.addEventListener("click", function (ev) { if (moved > 6) { ev.stopPropagation(); ev.preventDefault(); moved = 0; } }, true);
    svg.addEventListener("pointerover", function (ev) {
      for (var el = ev.target; el && el !== svg; el = el.parentNode) {
        if (el._info) { readout.textContent = el._info.replace(/\n/g, " \u00b7 "); return; }
      }
    });
    svg.addEventListener("pointerleave", function (ev) { if (ev.pointerType === "mouse" && !wrap.pinned) readout.textContent = idleText; });
    apply();
    return {
      el: wrap, svg: svg,
      scale: function () { var r = svg.getBoundingClientRect(); return (r.width || box[2]) / box[2] * k; },
      onZoom: function (fn) { listeners.push(fn); },
      say: function (text, pinned) { readout.textContent = text || idleText; wrap.pinned = !!pinned; }
    };
  }
  function shown(path) { var pre = DATA.prefix ? DATA.prefix + "/" : ""; return pre && path.indexOf(pre) === 0 ? path.slice(pre.length) : path; }
  function clipStart(text, max) { text = String(text); return text.length > max ? "\u2026" + text.slice(text.length - max + 1) : text; }
  // "RepositoryEventHandler.on_created" -> "Repository…Handler.on_created": keep both ends of a name.
  function clipName(text, max) {
    text = String(text);
    if (text.length <= max) return text;
    var dot = text.lastIndexOf("."), tail = dot > 0 ? text.slice(dot) : "";
    if (tail.length > max - 6) return clipStart(text, max);
    var room = max - 1 - tail.length, head = text.slice(0, dot > 0 ? dot : text.length);
    return head.slice(0, Math.ceil(room / 2)) + "\u2026" + head.slice(head.length - Math.floor(room / 2)) + tail;
  }
  function clip(text, max) { text = String(text); return text.length > max ? text.slice(0, Math.max(max - 1, 1)) + "…" : text; }
  function band(cx) {
    var bands = DATA.bands || [];
    if (!cx) return bands[bands.length - 1];
    for (var i = 0; i < bands.length - 1; i++) { if (bands[i].max === null || cx <= bands[i].max) return bands[i]; }
    return bands[bands.length - 2];
  }
  function row(k, v) { return h("div", {cls: "row"}, [h("span", {cls: "k", title: k}, k), h("span", {cls: "v"}, v)]); }
  function legend(items) {
    return h("div", {cls: "legend"}, items.map(function (it) {
      return h("span", {}, [h("i", {cls: it.sq ? "sq" : "", style: "background:" + it.color}), it.label]);
    }));
  }

  var app = document.getElementById("app");
  app.textContent = "";
  var head = h("header", {}, [h("h1", {}, DATA.title), h("div", {cls: "sub"}, DATA.subtitle || DATA.range || "")]);
  app.appendChild(head);

  if (DATA.kind === "repo-map") repoMap(); else diffReport();

  // ---------------------------------------------------------------- repo map
  function repoMap() {
    var tabs = h("nav", {cls: "tabs"});
    var views = { architecture: architectureView(), complexity: complexityView() };
    ["architecture", "complexity"].forEach(function (key) {
      var a = h("a", {href: "#" + key}, key === "architecture" ? "Architecture map" : "Complexity map");
      tabs.appendChild(a);
    });
    app.appendChild(tabs);
    var holder = h("div");
    app.appendChild(holder);
    function show() {
      var raw = decodeURIComponent((location.hash || "#architecture").slice(1));
      var key = raw.split(":")[0], pick = raw.indexOf(":") > 0 ? raw.slice(raw.indexOf(":") + 1) : null;
      if (!views[key]) key = "architecture";
      holder.textContent = "";
      holder.appendChild(views[key]);
      if (views[key].relabel) views[key].relabel();
      Array.prototype.forEach.call(tabs.children, function (a) { a.className = a.getAttribute("href") === "#" + key ? "on" : ""; });
      if (key === "architecture" && pick && views.architecture.selectPath) views.architecture.selectPath(pick);
    }
    window.addEventListener("hashchange", show);
    show();
  }

  function architectureView() {
    var A = DATA.architecture;
    var svg = s("svg", {viewBox: "0 0 " + A.width + " " + A.height, role: "img", "aria-label": "Architecture map"});
    var defs = s("defs");
    var pat = s("pattern", {id: "dots", width: 26, height: 26, patternUnits: "userSpaceOnUse"}, s("circle", {cx: 2, cy: 2, r: 1, fill: "#1d2128"}));
    defs.appendChild(pat); svg.appendChild(defs);
    svg.appendChild(s("rect", {width: A.width, height: A.height, fill: "url(#dots)"}));
    var bands = s("g");
    A.bands.forEach(function (b) {
      var p = A.clusters[b.a], q = A.clusters[b.b];
      var mx = (p.x + q.x) / 2, my = (p.y + q.y) / 2;
      var cx = mx + (A.width / 2 - mx) * 0.35, cy = my + (A.height / 2 - my) * 0.35;
      bands.appendChild(tip(s("path", {"class": "band", d: "M" + p.x + " " + p.y + " Q" + cx + " " + cy + " " + q.x + " " + q.y,
        fill: "none", stroke: p.color, "stroke-opacity": 0.34, "stroke-width": b.width, "stroke-linecap": "round"}),
        p.name + " ↔ " + q.name + ": " + b.w + " calls"));
    });
    svg.appendChild(bands);
    var dots = s("g");
    var circles = [];
    A.files.forEach(function (f, i) {
      var c = A.clusters[f.c];
      var shade = 0.62 + ((i * 37) % 30) / 100;
      var el = tip(s("circle", {"class": "file", cx: f.x, cy: f.y, r: f.s, fill: c.color, "fill-opacity": shade}),
        f.p + "\n" + f.loc + " lines · " + f.fn + " functions · max complexity " + f.cx);
      el.addEventListener("click", function (ev) { ev.stopPropagation(); select(i); });
      circles.push(el);
      dots.appendChild(el);
    });
    svg.appendChild(dots);
    var labels = s("g", {"class": "labels"});
    svg.appendChild(labels);
    var idleText = "Tap or hover a dot to name the file; tap it again for its callers. Pinch, ctrl + scroll or + to zoom.";
    var map = mapStage(svg, [0, 0, A.width, A.height], idleText);
    var order = A.clusters.map(function (c, i) { return i; }).sort(function (a, b) { return A.clusters[b].count - A.clusters[a].count; });
    function areaName(c) {
      var name = c.name === "(root)" ? (DATA.prefix || "root") : c.name;
      var parts = name.split("/");
      return name.length > 22 && parts.length > 2 ? "…/" + parts.slice(-2).join("/") : name;
    }
    // Greedy label placement: biggest areas first, each label tries above, below,
    // right and left of its area and is dropped if it would cover another label
    // or area. Font size is fixed in screen pixels, so zooming in reveals more.
    function placeLabels() {
      labels.textContent = "";
      var font = (NARROW.matches ? 11 : 13) / Math.max(map.scale(), 0.05), placed = [], skipped = [];
      function hitsDisc(b, c) {
        var nx = Math.max(b[0], Math.min(c.x, b[2])), ny = Math.max(b[1], Math.min(c.y, b[3]));
        return (nx - c.x) * (nx - c.x) + (ny - c.y) * (ny - c.y) < c.r * c.r;
      }
      // strict: a label covers no other label and no area; relaxed (second pass):
      // it may sit over other areas' dots, which stay clickable through it.
      function free(b, own, strict) {
        if (b[0] < 0 || b[1] < 0 || b[2] > A.width || b[3] > A.height) return false;
        for (var i = 0; i < placed.length; i++) { var p = placed[i]; if (b[0] < p[2] && b[2] > p[0] && b[1] < p[3] && b[3] > p[1]) return false; }
        for (var j = 0; j < A.clusters.length; j++) { if ((strict || A.clusters[j] === own) && hitsDisc(b, A.clusters[j])) return false; }
        return true;
      }
      function place(ci, strict) {
        var c = A.clusters[ci], name = areaName(c), count = String(c.count);
        var w = (name.length + count.length + 4) * font * 0.6, ht = font * 1.25, gap = font * 0.45;
        var up = c.y - c.r - gap - ht, down = c.y + c.r + gap, mid = c.y - ht / 2;
        var spots = [[c.x - w / 2, up], [c.x - w / 2, down], [c.x + c.r + gap, mid], [c.x - c.r - gap - w, mid],
          [c.x - w * 0.15, up], [c.x - w * 0.85, up], [c.x - w * 0.15, down], [c.x - w * 0.85, down]];
        for (var i = 0; i < spots.length; i++) {
          var b = [spots[i][0], spots[i][1], spots[i][0] + w, spots[i][1] + ht];
          if (!free(b, c, strict)) continue;
          placed.push(b);
          labels.appendChild(s("text", {x: b[0], y: b[3] - ht * 0.22, fill: "#f2f3f5", "font-size": font.toFixed(2), "font-weight": 700,
            "paint-order": "stroke", stroke: "#0d0f12", "stroke-width": (font * 0.28).toFixed(2)}, [
            s("tspan", {fill: c.color}, "● "), name, s("tspan", {fill: "#8b929c", "font-weight": 500}, "  " + count)]));
          return true;
        }
        return false;
      }
      order.forEach(function (ci) { if (!place(ci, true)) skipped.push(ci); });
      skipped.forEach(function (ci) { place(ci, false); });
    }
    var pending = false;
    function relabel() { if (!pending) { pending = true; requestAnimationFrame(function () { pending = false; placeLabels(); }); } }
    map.onZoom(relabel);
    window.addEventListener("resize", relabel);

    var panel = h("aside", {cls: "card panel"});
    function idle() {
      panel.textContent = "";
      add(panel, [h("p", {cls: "eyebrow"}, "Architecture map"), h("h2", {}, plural(DATA.summary.files, "file") + " in " + plural(A.clusters.length, "area")),
        h("p", {cls: "muted"}, "Each dot is a file, grouped by directory. Bands join areas whose functions call each other; thicker bands carry more calls. Click a file to light up every file that calls into it."),
        h("section", {}, [h("p", {cls: "eyebrow"}, "Busiest links")].concat(A.bands.slice().sort(function (a, b) { return b.w - a.w; }).slice(0, 8).map(function (b) {
          var full = A.clusters[b.a].name + " ↔ " + A.clusters[b.b].name;
          return h("div", {cls: "row", title: full}, [h("span", {cls: "k"}, [h("div", {}, clipStart(A.clusters[b.a].name, 40)),
            h("div", {cls: "muted"}, "↔ " + clipStart(A.clusters[b.b].name, 38))]), h("span", {cls: "v"}, plural(b.w, "call"))]);
        })))]);
    }
    function select(i) {
      var f = A.files[i];
      var callers = A.callers[String(i)] || [];
      svg.setAttribute("class", "selecting");
      circles.forEach(function (el) { el.setAttribute("class", "file"); });
      circles[i].setAttribute("class", "file sel");
      callers.forEach(function (j) { circles[j].setAttribute("class", "file hit"); circles[j].setAttribute("fill", "#f59e0b"); });
      panel.textContent = "";
      var b = band(f.cx);
      add(panel, [h("p", {cls: "eyebrow"}, "What breaks if this changes"), h("h2", {}, shown(f.p)),
        h("div", {cls: "big"}, String(callers.length)), h("div", {cls: "muted"}, callers.length === 1 ? "file calls into this one" : "files call into this one"),
        h("section", {}, [row("Lines", String(f.loc)), row("Functions", String(f.fn)), row("Max complexity", f.cx + " · " + b.label)]),
        h("section", {}, [h("p", {cls: "eyebrow"}, "Callers")].concat(callers.slice(0, 14).map(function (j) { return row(shown(A.files[j].p), ""); }))
          .concat(callers.length > 14 ? [h("div", {cls: "muted"}, "and " + (callers.length - 14) + " more")] : [])),
        h("p", {cls: "muted"}, "Click the background to clear.")]);
      map.say(shown(f.p) + " · " + plural(callers.length, "caller file") + (NARROW.matches ? " · details below" : ""), true);
    }
    svg.addEventListener("click", function () {
      svg.removeAttribute("class");
      circles.forEach(function (el, j) { el.setAttribute("class", "file"); el.setAttribute("fill", A.clusters[A.files[j].c].color); });
      idle();
      map.say(null);
    });
    idle();
    var view = h("div", {cls: "layout"}, [map.el, panel]);
    view.relabel = relabel;
    // Deep link: #architecture:<file path> opens with that file selected.
    view.selectPath = function (path) {
      for (var i = 0; i < A.files.length; i++) { if (A.files[i].p === path || shown(A.files[i].p) === path) { select(i); return; } }
    };
    return view;
  }

  function complexityView() {
    var C = DATA.complexity, P = DATA.panel;
    var pad = 20, size = C.size + pad * 2;
    var svg = s("svg", {"class": "square", viewBox: (-pad) + " " + (-pad) + " " + size + " " + size, role: "img", "aria-label": "Complexity map"});
    var leaves = s("g"), dirs = s("g"), labels = s("g", {"class": "labels"});
    C.nodes.forEach(function (n) {
      if (n.leaf) {
        var b = band(n.cx);
        leaves.appendChild(tip(s("circle", {cx: n.x, cy: n.y, r: Math.max(n.r - 0.4, 0.6), fill: b.color, "fill-opacity": 0.9}),
          n.p + "\n" + n.loc + " lines · max complexity " + n.cx + " (" + b.label + ")"));
      } else {
        dirs.appendChild(tip(s("circle", {cx: n.x, cy: n.y, r: n.r, fill: n.d === 1 ? "#11141a" : "none", "fill-opacity": 0.6,
          stroke: "#c9ced6", "stroke-opacity": n.d <= 1 ? 0.55 : 0.25, "stroke-width": n.d <= 1 ? 1.2 : 0.8}), n.p + " · mean max complexity " + n.avg));
        if (n.r > 42 && n.d <= 3) {
          var label = clip(n.n.split("/").pop().toUpperCase(), Math.floor(n.r / 5));
          labels.appendChild(s("text", {x: n.x, y: n.y - n.r + 15, "text-anchor": "middle", fill: "#d7dbe0", "font-size": 10.5, "font-weight": 700,
            "letter-spacing": "0.08em", "paint-order": "stroke", stroke: "#0d0f12", "stroke-width": 3}, [label + " ", s("tspan", {fill: band(n.avg).color}, String(n.avg))]));
        }
      }
    });
    svg.appendChild(dirs); svg.appendChild(leaves); svg.appendChild(labels);
    var panel = h("aside", {cls: "card panel"}, [
      h("p", {cls: "eyebrow"}, "Repository · " + plural(DATA.summary.files, "file")),
      h("h2", {}, "Complexity map"),
      h("div", {cls: "big"}, String(DATA.summary.median_max)), h("div", {cls: "muted"}, "median of each file's most complex function"),
      h("section", {}, [h("p", {cls: "eyebrow"}, "Needs attention")].concat(P.attention.map(function (d) { return row(d.path, plural(d.files, "file") + " · " + d.mean); }))),
      h("section", {}, [h("p", {cls: "eyebrow"}, "Most complex functions")].concat(P.complex.map(function (f) { return row(f.name + "  " + f.path, String(f.cx)); }))),
      P.hotspots.length ? h("section", {}, [h("p", {cls: "eyebrow"}, "Hotspots · churn × complexity")].concat(P.hotspots.map(function (f) { return row(f.path, plural(f.churn, "commit") + " · " + f.cx); }))) : null
    ]);
    var map = mapStage(svg, [-pad, -pad, size, size], "Tap or hover a dot to name the file. Pinch, ctrl + scroll or + to zoom.");
    var stage = h("div", {}, [map.el, legend(DATA.bands.map(function (b) { return {color: b.color, label: b.label + (b.max ? " ≤ " + b.max : "")}; })),
      h("div", {cls: "legend"}, "Disc = folder · dot size = lines of code · colour = cyclomatic complexity of the file's most complex function")]);
    return h("div", {cls: "layout"}, [stage, panel]);
  }

  // ------------------------------------------------------------- diff report
  function diffReport() {
    app.appendChild(h("p", {cls: "headline"}, DATA.headline));
    app.appendChild(h("div", {cls: "tiles"}, DATA.tiles.map(function (t) {
      return h("div", {cls: "tile"}, [h("p", {cls: "eyebrow"}, t.label), h("div", {cls: "n"}, String(t.value)), h("div", {cls: "note"}, t.note)]);
    })));

    app.appendChild(h("h3", {}, "Blast radius on the repo map"));
    app.appendChild(h("p", {cls: "lead"}, "Every indexed file, grouped by directory and sized by lines. Files this diff changes are lit; files that call the changed code are marked, and files further up the call chain are shaded."));
    var fills = {changed: "#f59e0b", caller: "#a78bfa", transitive: "rgba(167,139,250,0.42)", none: "#1f232a"};
    var roleText = {changed: "changed in this diff", caller: "calls changed code", transitive: "further up the call chain"};
    var treeHolder = h("div");
    // Phones get a portrait layout so cells stay big enough to see and tap.
    function drawTreemap() {
      var T = NARROW.matches && DATA.treemap_narrow ? DATA.treemap_narrow : DATA.treemap;
      var svg = s("svg", {viewBox: "0 0 " + T.width + " " + T.height, role: "img", "aria-label": "Blast radius treemap"});
      var text = s("g", {"class": "labels"}), hot = s("g", {"class": "labels"});
      T.cells.forEach(function (c) {
        if (c.leaf) {
          svg.appendChild(tip(s("rect", {x: c.x + 0.5, y: c.y + 0.5, width: Math.max(c.w - 1, 0.5), height: Math.max(c.h - 1, 0.5), rx: 1.5,
            fill: fills[c.role], stroke: "#0d0f12", "stroke-width": 0.6}), c.p + (c.role === "none" ? "" : "\n" + roleText[c.role])));
        } else {
          svg.appendChild(tip(s("rect", {x: c.x, y: c.y, width: c.w, height: c.h, fill: c.d === 1 ? "#121519" : "rgba(255,255,255,0.015)", stroke: "#2a2f37", "stroke-width": 0.8}), c.p + "/"));
          if (c.w > 46 && c.h > 22) {
            text.appendChild(s("text", {x: c.x + 5, y: c.y + 11.5, fill: c.role !== "dir" ? "#f5f5f5" : "#7d848e", "font-size": 10,
              "font-weight": c.role !== "dir" ? 700 : 500, "font-family": "ui-monospace, Menlo, monospace"}, clip(c.n, Math.floor((c.w - 8) / 6.1))));
          }
          if (c.role === "hotdir") {
            hot.appendChild(s("rect", {x: c.x + 0.5, y: c.y + 0.5, width: c.w - 1, height: c.h - 1, fill: "none", stroke: "#f59e0b", "stroke-width": 1.4, rx: 2}));
          }
        }
      });
      svg.appendChild(hot); svg.appendChild(text);
      treeHolder.textContent = "";
      treeHolder.appendChild(mapStage(svg, [0, 0, T.width, T.height], "Tap or hover a cell to name the file. Pinch, ctrl + scroll or + to zoom.").el);
    }
    drawTreemap();
    onNarrowChange(drawTreemap);
    app.appendChild(treeHolder);
    app.appendChild(legend([{color: fills.changed, label: "Changed in this diff", sq: true}, {color: fills.caller, label: "Calls changed code", sq: true},
      {color: "rgba(167,139,250,0.42)", label: "Further up the call chain", sq: true}, {color: fills.none, label: "Not reached", sq: true}]));

    if (DATA.impact.length) {
      app.appendChild(h("h3", {}, "Who calls what changed"));
      app.appendChild(h("p", {cls: "lead"}, "Changed symbols with callers outside this diff, from the code graph. Breaking changes come first."));
      var card = h("div", {cls: "card"});
      var list = h("div", {cls: "impact-list"});
      DATA.impact.forEach(function (row) { card.appendChild(impactRow(row)); list.appendChild(impactItem(row)); });
      card.appendChild(list);
      app.appendChild(card);
    }

    if (DATA.priority && DATA.priority.length > 1) {
      app.appendChild(h("h3", {}, "Review these files first"));
      app.appendChild(h("p", {cls: "lead"}, "Priority from 0 to 10, from reach, complexity, churn and co-change history."));
      app.appendChild(h("div", {cls: "card"}, DATA.priority.map(function (r) {
        return h("div", {cls: "row"}, [h("span", {cls: "k mono"}, r.path), h("span", {cls: "v"}, r.score.toFixed(1) + (r.reasons.length ? " · " + r.reasons.join("; ") : ""))]);
      })));
    }

    var left = h("div"), right = h("div");
    left.appendChild(h("h3", {}, "Suggested reading order"));
    left.appendChild(h("p", {cls: "lead"}, "Callees before callers, one independent change at a time."));
    var tb = h("tbody");
    DATA.order.forEach(function (o, i) {
      var where = "\u200e" + o.path + ":" + o.line + "\u200e";
      tb.appendChild(h("tr", {}, [h("td", {cls: "muted"}, String(i + 1)),
        h("td", {title: o.symbol + "\n" + o.path + ":" + o.line}, [h("code", {}, o.symbol), h("div", {cls: "sub-where mono"}, where)]),
        h("td", {cls: "c-where", title: o.path + ":" + o.line, style: "direction:rtl;text-align:left"}, h("code", {cls: "muted"}, where)), h("td", {}, h("span", {cls: "pill " + o.change}, o.change)), h("td", {}, o.outside ? String(o.outside) : "")]));
    });
    left.appendChild(h("div", {cls: "card"}, h("table", {}, [h("thead", {}, h("tr", {}, [["#", "c-num"], ["Symbol", "c-sym"], ["Where", "c-where"], ["Change", "c-change"], ["Callers", "c-callers"]].map(function (t) { return h("th", {cls: t[1], title: t[0]}, t[0]); }))), tb])));
    if (DATA.order_total > DATA.order.length) left.appendChild(h("p", {cls: "muted"}, "and " + plural(DATA.order_total - DATA.order.length, "more symbol")));

    right.appendChild(h("h3", {}, "May break"));
    if (DATA.breaking.length) {
      right.appendChild(h("div", {cls: "card"}, DATA.breaking.map(function (b) {
        return h("div", {cls: "row"}, [h("span", {cls: "k"}, b.symbol + "  " + b.path), h("span", {cls: "v"}, plural(b.callers, "caller") + " · " + b.reason)]);
      })));
    } else {
      right.appendChild(h("p", {cls: "lead"}, "No removed or incompatible symbol has callers outside this diff."));
    }
    right.appendChild(h("h3", {}, DATA.groups.length > 1 ? "This diff is " + DATA.groups.length + " independent changes" : "One connected change"));
    right.appendChild(h("div", {cls: "card"}, DATA.groups.map(function (g, i) {
      return h("div", {cls: "row"}, [h("span", {cls: "k"}, (i + 1) + ". " + g.slice(0, 3).join(", ") + (g.length > 3 ? " +" + (g.length - 3) : "")), h("span", {cls: "v"}, plural(g.length, "file"))]);
    }).concat(DATA.tests && DATA.tests.length ? [h("div", {cls: "muted"}, plural(DATA.tests.length, "test file") + " changed alongside: " + clip(DATA.tests.join(", "), 160))] : [])
      .concat(DATA.ungrouped.length ? [h("div", {cls: "muted"}, plural(DATA.ungrouped.length, "non-code file") + ": " + clip(DATA.ungrouped.join(", "), 160))] : [])));
    if (DATA.partners && DATA.partners.length) {
      right.appendChild(h("h3", {}, "Usually changes with these, but not in this diff"));
      right.appendChild(h("div", {cls: "card"}, DATA.partners.map(function (p) {
        return h("div", {cls: "row"}, [h("span", {cls: "k mono"}, p.partner), h("span", {cls: "v"}, "with " + p.path + " · " + p.shared_commits + "/" + p.commits + " commits")]);
      })));
    }
    var RT = DATA.run_tests;
    if (RT && (RT.tests.length || RT.untested.length)) {
      right.appendChild(h("h3", {}, "Tests to run"));
      var testRows = RT.tests.slice(0, 15).map(function (t) { return h("div", {cls: "row"}, [h("span", {cls: "k mono"}, t.path), h("span", {cls: "v"}, t.reasons.join("; "))]); });
      if (RT.command) testRows.push(h("div", {cls: "muted mono"}, RT.command));
      if (RT.untested.length) testRows.push(h("div", {cls: "muted"}, "No test found for: " + clip(RT.untested.join(", "), 160)));
      right.appendChild(h("div", {cls: "card"}, testRows));
    }
    var gaps = DATA.lanes.filter(function (l) { return l.status !== "available"; });
    if (gaps.length) {
      right.appendChild(h("h3", {}, "Not checked"));
      right.appendChild(h("div", {cls: "card"}, gaps.map(function (l) { return row(l.name + " · " + l.status, l.reason || ""); })));
    }
    app.appendChild(h("div", {cls: "grid2"}, [left, right]));
  }

  function impactRow(r) {
    var n = r.callers.length + (r.more ? 1 : 0);
    var rowH = 30, height = Math.max(n * rowH, rowH) + 14, W = 1100;
    var svg = s("svg", {viewBox: "0 0 " + W + " " + height, role: "img", "aria-label": r.symbol + " callers"});
    var symY = height / 2;
    var symColor = r.breaking ? "#f87171" : "#f59e0b";
    r.callers.forEach(function (c, i) {
      var y = 7 + i * rowH + rowH / 2;
      svg.appendChild(s("path", {d: "M430 " + y + " C540 " + y + " 560 " + symY + " 660 " + symY, fill: "none", stroke: c.test ? "#4b5563" : "#a78bfa", "stroke-opacity": 0.7, "stroke-width": 1.4}));
      svg.appendChild(s("rect", {x: 0, y: y - 11, width: 430, height: 22, rx: 11, fill: c.test ? "#1b1f25" : "#211b33", stroke: c.test ? "#374151" : "#5b4a8a"}));
      svg.appendChild(s("text", {x: 12, y: y + 4, "font-size": 12, fill: "#e7e9ec"}, [clipName(c.name, 32), s("tspan", {fill: "#8b929c"}, "  " + clipStart(c.path + (c.line ? ":" + c.line : ""), Math.max(58 - Math.min(c.name.length, 32), 12)))]));
    });
    if (r.more) {
      var yy = 7 + r.callers.length * rowH + rowH / 2;
      svg.appendChild(s("text", {x: 12, y: yy + 4, "font-size": 12, fill: "#8b929c"}, "and " + plural(r.more, "more caller")));
    }
    svg.appendChild(s("rect", {x: 660, y: symY - 14, width: 440, height: 28, rx: 14, fill: r.breaking ? "#2a1215" : "#2a1d08", stroke: symColor, "stroke-width": 1.5}));
    svg.appendChild(s("text", {x: 676, y: symY + 4.5, "font-size": 13, "font-weight": 650, fill: "#fff"}, [clipName(r.symbol, 34),
      s("tspan", {fill: symColor, "font-weight": 500}, "  " + (r.breaking ? "breaking " : "") + r.change), s("tspan", {fill: "#8b929c", "font-weight": 400}, "  " + clipStart(r.path, Math.max(54 - Math.min(r.symbol.length, 34) - r.change.length, 10)))]));
    return h("div", {cls: "impact-svg", style: "margin:6px 0 10px"}, svg);
  }

  // The same row as a stacked list, for screens too narrow for the diagram.
  function impactItem(r) {
    var color = r.breaking ? "breaking" : (r.change === "body" ? "" : r.change);
    return h("div", {cls: "impact-item"}, [
      h("div", {cls: "impact-target"}, [h("code", {}, r.symbol), h("span", {cls: "pill " + color}, (r.breaking ? "breaking " : "") + r.change)]),
      h("span", {cls: "impact-path mono"}, r.path),
      h("div", {cls: "eyebrow", style: "margin:10px 0 0"}, "Called by")
    ].concat(r.callers.map(function (c) {
      return h("div", {cls: "caller" + (c.test ? " test" : "")}, [h("code", {}, c.name), h("span", {cls: "p mono"}, c.path + (c.line ? ":" + c.line : ""))]);
    })).concat(r.more ? [h("div", {cls: "muted", style: "margin:6px 0 0 16px"}, "and " + plural(r.more, "more caller"))] : []));
  }
})();
</script>
</body>
</html>
"""
