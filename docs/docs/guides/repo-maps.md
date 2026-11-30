# Repository Maps

`cdr map` writes one self-contained HTML page with two views of an indexed repository: an **architecture map** and a **complexity map**. The page works offline, on phones and on wide screens.

```bash
cdr index .
cdr map --open                   # writes cdr-map.html and opens it
cdr map -r src -o src-map.html   # map one folder
cdr map --all                    # also draw fixtures, vendored and generated code
```

| Option | Meaning |
| :--- | :--- |
| `--repo`, `-r` | Repository or folder to map (default: the current directory's git root). |
| `--output`, `-o` | HTML file to write (default `cdr-map.html`). |
| `--open` | Open the page in a browser. |
| `--all` | Include test fixtures, vendored, generated, example, bench and build folders, which are left out by default. |
| `--context`, `-c` | Use a named context's database. |

---

## 1. Architecture Map

Files are dots grouped by directory into areas; bands join areas whose functions call each other, and thicker bands carry more calls. Click or tap a file to light up every file that calls into it and see them listed under **What breaks if this changes**. Click the background to clear.

![Clicking core/database.py lights up the 13 files that call it, then the map zooms, pans, resets and switches to the complexity view](../images/cgc-map-demo.gif)

A link can open the page with a file already selected: `cdr-map.html#architecture:core/database.py`.

---

## 2. Complexity Map

Folders are nested discs; files are sized by lines and coloured by the cyclomatic complexity of their most complex function, from *Simple* (≤ 5) to *Very high* (> 50). The side panel lists the folders that need attention, the most complex functions, and hotspots: files that change often and are complex.

![Complexity map: nested discs per folder, files coloured from simple to very high cyclomatic complexity, with a side panel of the most complex functions and hotspots](../images/cgc-map-complexity.png)

---

## 3. Controls on Any Screen

| Action | Mouse | Touch |
| :--- | :--- | :--- |
| Name a file | Hover it | Tap it |
| Zoom | Ctrl/⌘ + scroll, or the + and − buttons | Pinch, or the + and − buttons |
| Pan | Drag once zoomed in | Drag once zoomed in |
| Reset | **Reset** button | **Reset** button |

The buttons sit under the drawing, never on top of it. Area labels never overlap and stay a readable size, so zooming in reveals more of them. On phones the diff report switches to a portrait treemap, a stacked caller list and a narrower table.

<p align="center"><img src="../../images/cgc-phone-demo.gif" width="300" alt="On a phone: zooming the architecture map, tapping a file to see its callers, then scrolling a diff explanation"></p>

---

## 4. Privacy and Safety

The page has no network access: no CDN, no external fonts, and a Content Security Policy that blocks outside requests. Repository names and paths reach the page only as text, never as HTML.

---

## 5. Checking the Pages After a Change

`scripts/visuals/` in the repository holds the layout checks used during development. They open the map, the diff report and the other graph pages at phone, tablet, laptop, ultrawide and portrait-monitor sizes, and fail on overflow, covered or undersized controls, overlapping labels, page errors or broken zoom, pan and tap. See `scripts/visuals/README.md`.
