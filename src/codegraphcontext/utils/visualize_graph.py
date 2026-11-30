# src/codegraphcontext/utils/visualize_graph.py
"""
Utility functions for generating code graph visualizations.

Provides a programmatic API for converting graph query results into
interactive HTML visualizations, complementing the `cdr visualize` CLI command.
"""

from __future__ import annotations

import json
import os
import tempfile
import webbrowser
from html import escape as html_escape
from pathlib import Path
from typing import Any, Dict, List, Optional

from .debug_log import debug_log, error_logger, info_logger


# ---------------------------------------------------------------------------
# Node / edge colour palette (mirrors the website's dark-mode theme)
# ---------------------------------------------------------------------------

_NODE_COLORS: Dict[str, str] = {
    "Function": "#6366f1",   # indigo
    "Class":    "#10b981",   # emerald
    "Interface":"#f59e0b",   # amber
    "File":     "#3b82f6",   # blue
    "Module":   "#8b5cf6",   # violet
    "Variable": "#ec4899",   # pink
    "default":  "#94a3b8",   # slate
}

_EDGE_COLORS: Dict[str, str] = {
    "CALLS":      "#6366f1",
    "INHERITS":   "#10b981",
    "IMPORTS":    "#3b82f6",
    "DEFINES":    "#f59e0b",
    "default":    "#64748b",
}


# ---------------------------------------------------------------------------
# Public helpers
# ---------------------------------------------------------------------------

def node_color(label: str) -> str:
    """Return the hex colour string for a given node label."""
    return _NODE_COLORS.get(label, _NODE_COLORS["default"])


def edge_color(rel_type: str) -> str:
    """Return the hex colour string for a given relationship type."""
    return _EDGE_COLORS.get(rel_type, _EDGE_COLORS["default"])


def _json_for_script(data: Any) -> str:
    """Serialise ``data`` for inlining inside a ``<script>`` element.

    ``json.dumps`` escapes quotes and backslashes but leaves ``<``, ``>`` and
    ``&`` alone, so a node name or file path containing ``</script>`` closes
    the element early and the rest of the document is parsed as markup. Those
    three characters only ever appear inside string literals, so replacing
    them with their ``\\uXXXX`` form keeps the payload valid JSON and valid
    JavaScript while making it inert as markup.
    """
    return (
        json.dumps(data, indent=2)
        .replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
    )


def build_graph_data(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Convert raw node/edge dicts from a graph query into a JSON-serialisable
    structure understood by the CGC web visualiser.

    Parameters
    ----------
    nodes:
        List of dicts with at minimum ``id`` and ``label`` keys.
        Optional keys: ``name``, ``file_path``, ``line_number``.
    edges:
        List of dicts with at minimum ``source``, ``target``, and ``type`` keys.

    Returns
    -------
    dict
        ``{"nodes": [...], "edges": [...]}`` ready for ``json.dumps``.
    """
    serialised_nodes = []
    for node in nodes:
        node_id = node.get("id") or node.get("name", "unknown")
        label = node.get("label", "Function")
        name = node.get("name", str(node_id))
        file_path = node.get("file_path", "")
        if name == "<module>" and file_path:
            name = Path(file_path).name
        serialised_nodes.append({
            "id":        str(node_id),
            "label":     label,
            "name":      name,
            "file_path": file_path,
            "line":      node.get("line_number"),
            "color":     node_color(label),
        })

    serialised_edges = []
    for edge in edges:
        rel_type = edge.get("type", "CALLS")
        serialised_edges.append({
            "source": str(edge.get("source", "")),
            "target": str(edge.get("target", "")),
            "type":   rel_type,
            "color":  edge_color(rel_type),
            "label":  edge.get("label", rel_type),
        })

    return {"nodes": serialised_nodes, "edges": serialised_edges}


def render_html(
    graph_data: Dict[str, Any],
    title: str = "CGC Code Graph",
) -> str:
    """
    Render a self-contained HTML string for the given graph data.

    The generated page uses an inline force-directed layout via vanilla JS
    so it works in any modern browser without external dependencies.

    Parameters
    ----------
    graph_data:
        Output of :func:`build_graph_data`.
    title:
        Page ``<title>`` and heading text.

    Returns
    -------
    str
        Complete HTML document as a string.
    """
    graph_json = _json_for_script(graph_data)
    safe_title = html_escape(title)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>{safe_title}</title>
  <style>
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{ height: 100%; }}
    body {{
      background: #0f172a;
      color: #e2e8f0;
      font-family: 'JetBrains Mono', 'Fira Code', ui-monospace, monospace;
      height: 100vh;
      height: 100dvh;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }}
    #header {{
      flex: none;
      padding: 8px 12px 8px 20px;
      background: #1e293b;
      border-bottom: 1px solid #334155;
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px 12px;
    }}
    #header h1 {{ font-size: 1rem; font-weight: 600; color: #6366f1; overflow-wrap: anywhere; }}
    #header span {{ font-size: 0.75rem; color: #64748b; }}
    #controls {{ margin-left: auto; display: flex; gap: 6px; }}
    #controls button {{
      min-width: 36px; height: 36px; padding: 0 10px;
      border-radius: 8px; border: 1px solid #334155; background: #0f172a; color: #e2e8f0;
      font: 600 15px/1 ui-sans-serif, -apple-system, 'Segoe UI', Roboto, sans-serif;
      cursor: pointer; touch-action: manipulation;
    }}
    #controls button:focus-visible {{ outline: 2px solid #6366f1; outline-offset: 2px; }}
    #canvas-container {{
      flex: 1;
      min-height: 0;
      width: 100%;
      position: relative;
    }}
    canvas {{ display: block; width: 100%; height: 100%; touch-action: none; cursor: grab; }}
    canvas.dragging {{ cursor: grabbing; }}
    #tooltip {{
      position: absolute;
      background: #1e293b;
      border: 1px solid #334155;
      border-radius: 6px;
      padding: 8px 12px;
      font-size: 0.75rem;
      pointer-events: none;
      display: none;
      max-width: min(280px, calc(100% - 16px));
      overflow-wrap: anywhere;
      z-index: 10;
    }}
    #tooltip .node-name {{ color: #818cf8; font-weight: 700; }}
    #tooltip .node-meta {{ color: #94a3b8; margin-top: 4px; }}
    #legend {{
      position: absolute;
      bottom: 16px;
      right: 16px;
      max-height: calc(100% - 32px);
      overflow: auto;
      background: #1e293be6;
      border: 1px solid #334155;
      border-radius: 8px;
      padding: 12px;
      font-size: 0.7rem;
      pointer-events: none;
    }}
    .legend-item {{
      display: flex;
      align-items: center;
      gap: 6px;
      margin-bottom: 4px;
    }}
    .legend-dot {{
      width: 10px;
      height: 10px;
      border-radius: 50%;
      flex-shrink: 0;
    }}
    /* Phones: the legend becomes a strip under the graph instead of covering it. */
    @media (max-width: 640px), (max-height: 480px) {{
      #header {{ padding-left: 12px; }}
      #legend {{
        position: static; flex: none; display: flex; flex-wrap: wrap; gap: 4px 12px;
        max-height: 30vh; border-radius: 0; border-width: 1px 0 0; padding: 8px 12px;
      }}
      .legend-item {{ margin-bottom: 0; }}
    }}
  </style>
</head>
<body>
  <div id="header">
    <h1>🏗 {safe_title}</h1>
    <span id="stats"></span>
    <div id="controls">
      <button type="button" id="zoom-out" aria-label="Zoom out" title="Zoom out">&minus;</button>
      <button type="button" id="zoom-in" aria-label="Zoom in" title="Zoom in">+</button>
      <button type="button" id="zoom-fit" aria-label="Fit" title="Fit the graph to the screen">Fit</button>
    </div>
  </div>
  <div id="canvas-container">
    <canvas id="graph-canvas" role="img" aria-label="Code graph. Drag to pan, pinch or scroll to zoom, tap a node for details."></canvas>
    <div id="tooltip">
      <div class="node-name" id="tip-name"></div>
      <div class="node-meta" id="tip-meta"></div>
    </div>
  </div>
  <div id="legend"></div>

  <script>
    const GRAPH = {graph_json};

    // ---- canvas setup: sized in CSS pixels, drawn at the screen's pixel density ----
    const container = document.getElementById('canvas-container');
    const canvas = document.getElementById('graph-canvas');
    const ctx = canvas.getContext('2d');
    let cssW = 1, cssH = 1, dpr = 1;
    const view = {{ k: 1, x: 0, y: 0 }};   // screen = world * k + (x, y)
    let pinned = null;                      // the node whose details a tap pinned

    function resize() {{
      dpr = window.devicePixelRatio || 1;
      cssW = Math.max(container.clientWidth, 1);
      cssH = Math.max(container.clientHeight, 1);
      canvas.width = Math.round(cssW * dpr);
      canvas.height = Math.round(cssH * dpr);
    }}
    resize();

    // ---- stats ----
    document.getElementById('stats').textContent =
      `${{GRAPH.nodes.length}} nodes · ${{GRAPH.edges.length}} edges`;

    // ---- legend (text only, never parsed as HTML) ----
    const seen = {{}};
    const legendEl = document.getElementById('legend');
    GRAPH.nodes.forEach(n => {{
      if (!seen[n.label]) {{
        seen[n.label] = n.color;
        const item = document.createElement('div');
        item.className = 'legend-item';
        const dot = document.createElement('div');
        dot.className = 'legend-dot';
        dot.style.background = n.color;
        item.appendChild(dot);
        item.appendChild(document.createTextNode(n.label));
        legendEl.appendChild(item);
      }}
    }});
    resize();  // the legend strip may have taken height on phones

    // ---- force simulation (simple spring layout) in world coordinates ----
    const W = () => cssW;
    const H = () => cssH;
    const nodeMap = {{}};
    const positions = {{}};
    const velocities = {{}};

    GRAPH.nodes.forEach((n, i) => {{
      const angle = (i / GRAPH.nodes.length) * 2 * Math.PI;
      const r = Math.min(W(), H()) * 0.35;
      positions[n.id]  = {{ x: W()/2 + r*Math.cos(angle), y: H()/2 + r*Math.sin(angle) }};
      velocities[n.id] = {{ x: 0, y: 0 }};
      nodeMap[n.id] = n;
    }});

    function simulate() {{
      const k  = 80;
      const kc = 5000;
      const dt = 0.4;
      const damping = 0.85;

      GRAPH.nodes.forEach(a => {{
        let fx = 0, fy = 0;
        // repulsion
        GRAPH.nodes.forEach(b => {{
          if (a.id === b.id) return;
          const dx = positions[a.id].x - positions[b.id].x;
          const dy = positions[a.id].y - positions[b.id].y;
          const dist = Math.sqrt(dx*dx + dy*dy) || 1;
          const f = kc / (dist*dist);
          fx += (dx/dist)*f;
          fy += (dy/dist)*f;
        }});
        // spring attraction
        GRAPH.edges.forEach(e => {{
          let other = null;
          if (e.source === a.id) other = e.target;
          if (e.target === a.id) other = e.source;
          if (!other || !positions[other]) return;
          const dx = positions[other].x - positions[a.id].x;
          const dy = positions[other].y - positions[a.id].y;
          const dist = Math.sqrt(dx*dx + dy*dy) || 1;
          const f = (dist - k) * 0.05;
          fx += (dx/dist)*f;
          fy += (dy/dist)*f;
        }});
        // center pull
        fx += (W()/2 - positions[a.id].x) * 0.005;
        fy += (H()/2 - positions[a.id].y) * 0.005;

        velocities[a.id].x = (velocities[a.id].x + fx*dt) * damping;
        velocities[a.id].y = (velocities[a.id].y + fy*dt) * damping;
        positions[a.id].x += velocities[a.id].x;
        positions[a.id].y += velocities[a.id].y;
      }});
    }}

    // Fit every node (plus its label) inside the canvas, never zooming in past 1.5x.
    function fit() {{
      const ids = Object.keys(positions);
      if (!ids.length) return;
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      ids.forEach(id => {{
        const p = positions[id];
        x0 = Math.min(x0, p.x - 40); x1 = Math.max(x1, p.x + 40);
        y0 = Math.min(y0, p.y - 16); y1 = Math.max(y1, p.y + 30);
      }});
      const k = Math.min(cssW / (x1 - x0), cssH / (y1 - y0), 1.5);
      view.k = k;
      view.x = (cssW - (x1 - x0) * k) / 2 - x0 * k;
      view.y = (cssH - (y1 - y0) * k) / 2 - y0 * k;
    }}

    function draw() {{
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.clearRect(0, 0, canvas.width, canvas.height);
      ctx.setTransform(dpr * view.k, 0, 0, dpr * view.k, dpr * view.x, dpr * view.y);
      // edges
      GRAPH.edges.forEach(e => {{
        const s = positions[e.source];
        const t = positions[e.target];
        if (!s || !t) return;
        ctx.beginPath();
        ctx.moveTo(s.x, s.y);
        ctx.lineTo(t.x, t.y);
        ctx.strokeStyle = e.color + '99';
        ctx.lineWidth = 1.5;
        ctx.stroke();
        // arrowhead, drawn at the edge of the target node
        const angle = Math.atan2(t.y - s.y, t.x - s.x);
        const tipX = t.x - 13*Math.cos(angle), tipY = t.y - 13*Math.sin(angle);
        const r = 9;
        ctx.beginPath();
        ctx.moveTo(tipX - r*Math.cos(angle-0.35), tipY - r*Math.sin(angle-0.35));
        ctx.lineTo(tipX, tipY);
        ctx.lineTo(tipX - r*Math.cos(angle+0.35), tipY - r*Math.sin(angle+0.35));
        ctx.strokeStyle = e.color;
        ctx.lineWidth = 1.5;
        ctx.stroke();
      }});
      // nodes
      GRAPH.nodes.forEach(n => {{
        const p = positions[n.id];
        ctx.beginPath();
        ctx.arc(p.x, p.y, 12, 0, 2*Math.PI);
        ctx.fillStyle = n.color;
        ctx.fill();
        ctx.strokeStyle = n === pinned ? '#ffffff' : '#0f172a';
        ctx.lineWidth = 2;
        ctx.stroke();
        // label
        ctx.fillStyle = '#e2e8f0';
        ctx.font = '10px monospace';
        ctx.textAlign = 'center';
        let displayName = n.name;
        if (displayName === '<module>' && n.file_path) {{
          displayName = n.file_path.split('/').pop();
        }}
        ctx.fillText(displayName.length > 16 ? displayName.slice(0,14)+'…' : displayName, p.x, p.y + 24);
      }});
    }}

    // Settle the layout, then fit it to the screen; keep fitting while it settles
    // unless the user has taken over the view.
    let frame = 0, userMoved = false;
    function loop() {{
      if (frame < 200) {{ simulate(); if (!userMoved) fit(); }}
      frame++;
      draw();
      requestAnimationFrame(loop);
    }}
    loop();

    window.addEventListener('resize', () => {{ resize(); if (!userMoved) fit(); }});

    // ---- zoom and pan ----
    function zoomAt(f, sx, sy) {{
      const k = Math.min(Math.max(view.k * f, 0.05), 8);
      f = k / view.k;
      view.x = sx - (sx - view.x) * f;
      view.y = sy - (sy - view.y) * f;
      view.k = k;
      userMoved = true;
    }}
    document.getElementById('zoom-in').addEventListener('click', () => zoomAt(1.4, cssW/2, cssH/2));
    document.getElementById('zoom-out').addEventListener('click', () => zoomAt(1/1.4, cssW/2, cssH/2));
    document.getElementById('zoom-fit').addEventListener('click', () => {{ userMoved = false; fit(); }});
    canvas.addEventListener('wheel', e => {{
      e.preventDefault();
      const rect = canvas.getBoundingClientRect();
      zoomAt(Math.exp(-e.deltaY * 0.0015), e.clientX - rect.left, e.clientY - rect.top);
    }}, {{ passive: false }});

    // ---- tooltip: hover with a mouse, tap with a finger ----
    const tooltip  = document.getElementById('tooltip');
    const tipName  = document.getElementById('tip-name');
    const tipMeta  = document.getElementById('tip-meta');
    function nodeAt(sx, sy) {{
      const wx = (sx - view.x) / view.k, wy = (sy - view.y) / view.k;
      const reach = Math.max(14, 22 / view.k);  // at least a 22 px target on screen
      let hit = null, best = Infinity;
      GRAPH.nodes.forEach(n => {{
        const p = positions[n.id];
        const d = Math.hypot(wx - p.x, wy - p.y);
        if (d < reach && d < best) {{ best = d; hit = n; }}
      }});
      return hit;
    }}
    function showTip(n, sx, sy) {{
      if (!n) {{ tooltip.style.display = 'none'; return; }}
      tipName.textContent = n.name;
      tipMeta.textContent = [
        n.label,
        n.file_path ? n.file_path.split('/').pop() : '',
        n.line ? `line ${{n.line}}` : '',
      ].filter(Boolean).join(' · ');
      tooltip.style.display = 'block';
      // keep the tooltip inside the canvas
      const w = tooltip.offsetWidth, h = tooltip.offsetHeight;
      const left = sx + 16 + w > cssW ? Math.max(8, sx - 16 - w) : sx + 16;
      const top = Math.min(Math.max(8, sy - 8), Math.max(8, cssH - h - 8));
      tooltip.style.left = left + 'px';
      tooltip.style.top  = top + 'px';
    }}

    const pointers = new Map();
    let moved = 0, pinch = 0, last = null;
    function local(e) {{ const r = canvas.getBoundingClientRect(); return [e.clientX - r.left, e.clientY - r.top]; }}
    canvas.addEventListener('pointerdown', e => {{
      pointers.set(e.pointerId, local(e));
      if (pointers.size === 1) {{ moved = 0; last = local(e); }}
      if (pointers.size === 2) {{
        const [a, b] = [...pointers.values()];
        pinch = Math.hypot(a[0] - b[0], a[1] - b[1]) || 1;
        moved = 99;
      }}
      canvas.setPointerCapture(e.pointerId);
    }});
    canvas.addEventListener('pointermove', e => {{
      const [sx, sy] = local(e);
      if (!pointers.has(e.pointerId)) {{
        if (e.pointerType === 'mouse' && !pinned) showTip(nodeAt(sx, sy), sx, sy);
        return;
      }}
      pointers.set(e.pointerId, [sx, sy]);
      if (pointers.size === 2) {{
        const [a, b] = [...pointers.values()];
        const d = Math.hypot(a[0] - b[0], a[1] - b[1]) || 1;
        zoomAt(d / pinch, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2);
        pinch = d;
      }} else if (last) {{
        moved += Math.abs(sx - last[0]) + Math.abs(sy - last[1]);
        if (moved > 6) {{
          view.x += sx - last[0]; view.y += sy - last[1];
          userMoved = true;
          canvas.classList.add('dragging');
          tooltip.style.display = 'none';
        }}
        last = [sx, sy];
      }}
    }});
    function lift(e) {{
      const wasTap = pointers.size === 1 && moved <= 6 && e.type === 'pointerup';
      pointers.delete(e.pointerId);
      if (!pointers.size) {{ last = null; canvas.classList.remove('dragging'); }}
      if (wasTap) {{
        const [sx, sy] = local(e);
        pinned = nodeAt(sx, sy);
        showTip(pinned, sx, sy);
      }}
    }}
    canvas.addEventListener('pointerup', lift);
    canvas.addEventListener('pointercancel', lift);
    canvas.addEventListener('pointerleave', e => {{ if (e.pointerType === 'mouse' && !pinned) tooltip.style.display = 'none'; }});
  </script>
</body>
</html>"""
    return html


def open_in_browser(
    graph_data: Dict[str, Any],
    title: str = "CGC Code Graph",
    output_path: Optional[str] = None,
) -> str:
    """
    Write the visualization HTML to a file and open it in the default browser.

    Parameters
    ----------
    graph_data:
        Output of :func:`build_graph_data`.
    title:
        Page title shown in the browser tab and heading.
    output_path:
        Optional explicit file path for the HTML output.
        If *None* a temporary file is created.

    Returns
    -------
    str
        Absolute path to the generated HTML file.
    """
    html = render_html(graph_data, title=title)

    if output_path:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8")
        abs_path = str(path.resolve())
    else:
        fd, abs_path = tempfile.mkstemp(suffix=".html", prefix="cgc_graph_")
        os.close(fd)
        Path(abs_path).write_text(html, encoding="utf-8")

    info_logger(f"[VISUALIZE] Graph written to {abs_path}")
    debug_log(f"[VISUALIZE] Opening browser: {abs_path}")

    webbrowser.open(f"file://{abs_path}")
    return abs_path


def save_graph_html(
    nodes: List[Dict[str, Any]],
    edges: List[Dict[str, Any]],
    output_path: str,
    title: str = "CGC Code Graph",
) -> str:
    """
    Convenience wrapper: build graph data and save as HTML in one call.

    Parameters
    ----------
    nodes:
        Raw node dicts (see :func:`build_graph_data`).
    edges:
        Raw edge dicts (see :func:`build_graph_data`).
    output_path:
        File path for the HTML output.
    title:
        Page title.

    Returns
    -------
    str
        Absolute path to the saved HTML file.
    """
    graph_data = build_graph_data(nodes, edges)
    return open_in_browser(graph_data, title=title, output_path=output_path)