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
  .tabs a { color:var(--muted); text-decoration:none; padding:6px 14px; border:1px solid var(--line); border-radius:8px; font-size:13px; }
  .tabs a.on { color:var(--text); background:var(--panel); border-color:#3a414c; }
  .layout { display:grid; grid-template-columns:minmax(0,1fr) 360px; gap:20px; align-items:start; }
  .card { background:var(--panel); border:1px solid var(--line); border-radius:12px; padding:16px 18px; }
  .stage { background:radial-gradient(circle at 50% 45%, #15181e 0%, #0d0f12 75%); border:1px solid var(--line); border-radius:14px; overflow:hidden; }
  .stage svg { display:block; width:100%; height:auto; }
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
  .tile .n { font-size:30px; font-weight:650; font-variant-numeric:tabular-nums; }
  .tile .note { color:var(--muted); font-size:12px; }
  .headline { font-size:18px; margin:18px 0 0; max-width:1100px; }
  h3 { font-size:17px; margin:34px 0 4px; }
  p.lead { color:var(--muted); margin:0 0 14px; max-width:900px; }
  table { width:100%; border-collapse:collapse; font-size:13px; table-layout:fixed; }
  td { overflow:hidden; text-overflow:ellipsis; white-space:nowrap; }
  th { text-align:left; color:var(--muted); font-weight:600; font-size:11px; letter-spacing:.06em; text-transform:uppercase; padding:6px 10px; border-bottom:1px solid var(--line); }
  td { padding:7px 10px; border-bottom:1px solid #1c2026; vertical-align:top; }
  td code, .mono { font-family:ui-monospace, SFMono-Regular, Menlo, monospace; font-size:12px; }
  .pill { display:inline-block; padding:1px 8px; border-radius:999px; font-size:11px; border:1px solid var(--line); color:var(--muted); }
  .pill.breaking { color:#fecaca; border-color:#7f1d1d; background:#2a1215; }
  .pill.signature, .pill.removed, .pill.renamed { color:#fde68a; border-color:#78350f; }
  .pill.added { color:#bbf7d0; border-color:#14532d; }
  .grid2 { display:grid; grid-template-columns:minmax(0,1.4fr) minmax(0,1fr); gap:28px; }
  .grid2 > div { min-width:0; }
  .stage svg.square { max-height:860px; width:auto; max-width:100%; margin:0 auto; }
  svg text { font-family:ui-sans-serif, -apple-system, "Segoe UI", Roboto, sans-serif; }
  .file { cursor:pointer; transition:opacity .15s; }
  svg.selecting .file { opacity:.12; }
  svg.selecting .file.hit { opacity:1; }
  svg.selecting .file.sel { opacity:1; stroke:#fff; stroke-width:1.6; }
  svg.selecting .band { opacity:.08; }
  @media (max-width: 1100px) { .layout, .grid2 { grid-template-columns:1fr; } .tiles { grid-template-columns:repeat(2,1fr); } }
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
  function tip(el, text) { el.appendChild(s("title", {}, text)); return el; }
  function shown(path) { var pre = DATA.prefix ? DATA.prefix + "/" : ""; return pre && path.indexOf(pre) === 0 ? path.slice(pre.length) : path; }
  function clipStart(text, max) { text = String(text); return text.length > max ? "\u2026" + text.slice(text.length - max + 1) : text; }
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
    var labels = s("g");
    A.clusters.forEach(function (c) {
      var y = c.y - c.r - 5;
      if (y < 16) y = c.y + c.r + 22;
      var g = s("g", {transform: "translate(" + c.x + "," + y + ")"});
      var name = c.name === "(root)" ? (DATA.prefix || "root") : c.name;
      var t = s("text", {x: 0, y: 0, "text-anchor": "middle", fill: "#f2f3f5", "font-size": 15, "font-weight": 700, "paint-order": "stroke", stroke: "#0d0f12", "stroke-width": 4}, [
        s("tspan", {fill: c.color}, "● "), name, s("tspan", {fill: "#8b929c", "font-weight": 500}, "  " + c.count)]);
      g.appendChild(t);
      labels.appendChild(g);
    });
    svg.appendChild(labels);

    var panel = h("aside", {cls: "card panel"});
    function idle() {
      panel.textContent = "";
      add(panel, [h("p", {cls: "eyebrow"}, "Architecture map"), h("h2", {}, DATA.summary.files + " files in " + A.clusters.length + " areas"),
        h("p", {cls: "muted"}, "Each dot is a file, grouped by directory. Bands join areas whose functions call each other; thicker bands carry more calls. Click a file to light up every file that calls into it."),
        h("section", {}, [h("p", {cls: "eyebrow"}, "Busiest links")].concat(A.bands.slice().sort(function (a, b) { return b.w - a.w; }).slice(0, 8).map(function (b) {
          return row(A.clusters[b.a].name + " ↔ " + A.clusters[b.b].name, b.w + " calls");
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
        h("div", {cls: "big"}, String(callers.length)), h("div", {cls: "muted"}, "files call into this one"),
        h("section", {}, [row("Lines", String(f.loc)), row("Functions", String(f.fn)), row("Max complexity", f.cx + " · " + b.label)]),
        h("section", {}, [h("p", {cls: "eyebrow"}, "Callers")].concat(callers.slice(0, 14).map(function (j) { return row(shown(A.files[j].p), ""); }))
          .concat(callers.length > 14 ? [h("div", {cls: "muted"}, "and " + (callers.length - 14) + " more")] : [])),
        h("p", {cls: "muted"}, "Click the background to clear.")]);
    }
    svg.addEventListener("click", function () {
      svg.removeAttribute("class");
      circles.forEach(function (el, j) { el.setAttribute("class", "file"); el.setAttribute("fill", A.clusters[A.files[j].c].color); });
      idle();
    });
    idle();
    var view = h("div", {cls: "layout"}, [h("div", {cls: "stage"}, svg), panel]);
    // Deep link: #architecture:<file path> opens with that file selected.
    view.selectPath = function (path) {
      for (var i = 0; i < A.files.length; i++) { if (A.files[i].p === path) { select(i); return; } }
    };
    return view;
  }

  function complexityView() {
    var C = DATA.complexity, P = DATA.panel;
    var pad = 20, size = C.size + pad * 2;
    var svg = s("svg", {"class": "square", viewBox: (-pad) + " " + (-pad) + " " + size + " " + size, role: "img", "aria-label": "Complexity map"});
    var leaves = s("g"), dirs = s("g"), labels = s("g");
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
      h("p", {cls: "eyebrow"}, "Repository · " + DATA.summary.files + " files"),
      h("h2", {}, "Complexity map"),
      h("div", {cls: "big"}, String(DATA.summary.median_max)), h("div", {cls: "muted"}, "median of each file's most complex function"),
      h("section", {}, [h("p", {cls: "eyebrow"}, "Needs attention")].concat(P.attention.map(function (d) { return row(d.path, d.files + " files · " + d.mean); }))),
      h("section", {}, [h("p", {cls: "eyebrow"}, "Most complex functions")].concat(P.complex.map(function (f) { return row(f.name + "  " + f.path, String(f.cx)); }))),
      P.hotspots.length ? h("section", {}, [h("p", {cls: "eyebrow"}, "Hotspots · churn × complexity")].concat(P.hotspots.map(function (f) { return row(f.path, f.churn + " commits · " + f.cx); }))) : null
    ]);
    var stage = h("div", {}, [h("div", {cls: "stage"}, svg), legend(DATA.bands.map(function (b) { return {color: b.color, label: b.label + (b.max ? " ≤ " + b.max : "")}; })),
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
    var T = DATA.treemap;
    var svg = s("svg", {viewBox: "0 0 " + T.width + " " + T.height, role: "img", "aria-label": "Blast radius treemap"});
    var fills = {changed: "#f59e0b", caller: "#a78bfa", transitive: "rgba(167,139,250,0.42)", none: "#1f232a"};
    T.cells.forEach(function (c) {
      if (c.leaf) {
        svg.appendChild(tip(s("rect", {x: c.x + 0.5, y: c.y + 0.5, width: Math.max(c.w - 1, 0.5), height: Math.max(c.h - 1, 0.5), rx: 1.5,
          fill: fills[c.role], stroke: "#0d0f12", "stroke-width": 0.6}), c.p + (c.role === "none" ? "" : " · " + c.role)));
      } else {
        svg.appendChild(s("rect", {x: c.x, y: c.y, width: c.w, height: c.h, fill: c.d === 1 ? "#121519" : "rgba(255,255,255,0.015)", stroke: "#2a2f37", "stroke-width": 0.8}));
        if (c.w > 46 && c.h > 22) {
          svg.appendChild(s("text", {x: c.x + 5, y: c.y + 11.5, fill: c.role !== "dir" ? "#f5f5f5" : "#7d848e", "font-size": 10,
            "font-weight": c.role !== "dir" ? 700 : 500, "font-family": "ui-monospace, Menlo, monospace"}, clip(c.n, Math.floor((c.w - 8) / 6.1))));
        }
      }
    });
    T.cells.forEach(function (c) {
      if (c.role === "hotdir") {
        svg.appendChild(s("rect", {x: c.x + 0.5, y: c.y + 0.5, width: c.w - 1, height: c.h - 1, fill: "none", stroke: "#f59e0b", "stroke-width": 1.4, rx: 2}));
      }
    });
    app.appendChild(h("div", {cls: "stage"}, svg));
    app.appendChild(legend([{color: fills.changed, label: "Changed in this diff", sq: true}, {color: fills.caller, label: "Calls changed code", sq: true},
      {color: "rgba(167,139,250,0.42)", label: "Further up the call chain", sq: true}, {color: fills.none, label: "Not reached", sq: true}]));

    if (DATA.impact.length) {
      app.appendChild(h("h3", {}, "Who calls what changed"));
      app.appendChild(h("p", {cls: "lead"}, "Changed symbols with callers outside this diff, from the code graph. Breaking changes come first."));
      var card = h("div", {cls: "card"});
      DATA.impact.forEach(function (row) { card.appendChild(impactRow(row)); });
      app.appendChild(card);
    }

    var left = h("div"), right = h("div");
    left.appendChild(h("h3", {}, "Suggested reading order"));
    left.appendChild(h("p", {cls: "lead"}, "Callees before callers, one independent change at a time."));
    var tb = h("tbody");
    DATA.order.forEach(function (o, i) {
      tb.appendChild(h("tr", {}, [h("td", {cls: "muted"}, String(i + 1)), h("td", {title: o.symbol}, h("code", {}, o.symbol)),
        h("td", {title: o.path + ":" + o.line, style: "direction:rtl;text-align:left"}, h("code", {cls: "muted"}, "\u200e" + o.path + ":" + o.line + "\u200e")), h("td", {}, h("span", {cls: "pill " + o.change}, o.change)), h("td", {}, o.outside ? String(o.outside) : "")]));
    });
    left.appendChild(h("div", {cls: "card"}, h("table", {}, [h("thead", {}, h("tr", {}, [["#", "6%"], ["Symbol", "36%"], ["Where", "34%"], ["Change", "13%"], ["Callers", "11%"]].map(function (t) { return h("th", {style: "width:" + t[1]}, t[0]); }))), tb])));
    if (DATA.order_total > DATA.order.length) left.appendChild(h("p", {cls: "muted"}, "and " + (DATA.order_total - DATA.order.length) + " more symbols"));

    right.appendChild(h("h3", {}, "May break"));
    if (DATA.breaking.length) {
      right.appendChild(h("div", {cls: "card"}, DATA.breaking.map(function (b) {
        return h("div", {cls: "row"}, [h("span", {cls: "k"}, b.symbol + "  " + b.path), h("span", {cls: "v"}, b.callers + " callers · " + b.reason)]);
      })));
    } else {
      right.appendChild(h("p", {cls: "lead"}, "No removed or incompatible symbol has callers outside this diff."));
    }
    right.appendChild(h("h3", {}, DATA.groups.length > 1 ? "This diff is " + DATA.groups.length + " independent changes" : "One connected change"));
    right.appendChild(h("div", {cls: "card"}, DATA.groups.map(function (g, i) {
      return h("div", {cls: "row"}, [h("span", {cls: "k"}, (i + 1) + ". " + g.slice(0, 3).join(", ") + (g.length > 3 ? " +" + (g.length - 3) : "")), h("span", {cls: "v"}, g.length + " files")]);
    }).concat(DATA.tests && DATA.tests.length ? [h("div", {cls: "muted"}, DATA.tests.length + " test files changed alongside: " + clip(DATA.tests.join(", "), 160))] : [])
      .concat(DATA.ungrouped.length ? [h("div", {cls: "muted"}, DATA.ungrouped.length + " non-code files: " + clip(DATA.ungrouped.join(", "), 160))] : [])));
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
      svg.appendChild(s("text", {x: 12, y: y + 4, "font-size": 12, fill: "#e7e9ec"}, [clipStart(c.name, 32), s("tspan", {fill: "#8b929c"}, "  " + clipStart(c.path + (c.line ? ":" + c.line : ""), Math.max(58 - Math.min(c.name.length, 32), 12)))]));
    });
    if (r.more) {
      var yy = 7 + r.callers.length * rowH + rowH / 2;
      svg.appendChild(s("text", {x: 12, y: yy + 4, "font-size": 12, fill: "#8b929c"}, "and " + r.more + " more callers"));
    }
    svg.appendChild(s("rect", {x: 660, y: symY - 14, width: 440, height: 28, rx: 14, fill: r.breaking ? "#2a1215" : "#2a1d08", stroke: symColor, "stroke-width": 1.5}));
    svg.appendChild(s("text", {x: 676, y: symY + 4.5, "font-size": 13, "font-weight": 650, fill: "#fff"}, [clipStart(r.symbol, 34),
      s("tspan", {fill: symColor, "font-weight": 500}, "  " + (r.breaking ? "breaking " : "") + r.change), s("tspan", {fill: "#8b929c", "font-weight": 400}, "  " + clipStart(r.path, Math.max(54 - Math.min(r.symbol.length, 34) - r.change.length, 10)))]));
    return h("div", {style: "margin:6px 0 10px"}, svg);
  }
})();
</script>
</body>
</html>
"""
