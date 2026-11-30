# Report visuals

Two Node scripts for the HTML pages that `cdr map` and `cdr explain-diff -f html` write.
Both need Node and the `playwright` package (`npm i -D playwright && npx playwright install chromium`).

## Check layout after a change

Build the pages from something big, then run the checks:

```bash
cdr map -r . -o /tmp/map.html
cdr explain-diff HEAD~40..HEAD -f html -o /tmp/diff.html
node scripts/visuals/check_layout.js /tmp/map.html /tmp/diff.html
```

It opens both pages at phone, landscape phone, tablet, laptop, desktop, ultrawide and
portrait-monitor sizes and fails on horizontal overflow, covered or undersized controls,
overlapping map labels and page errors. It then drives the maps on a phone and a desktop:
tap a file, zoom with the buttons, drag to pan, tap while zoomed, reset, switch tabs, and
checks that phones get the portrait treemap, the stacked caller list and the folded table.

## Refresh the README screenshots

```bash
cdr explain-diff f157cfb9 -f html -o /tmp/diff.html   # the demo commit in the README
cdr map -r src -o /tmp/map.html
node scripts/visuals/readme_screenshots.js /tmp/diff.html /tmp/map.html images core/database.py
```

The last argument is the file selected in the architecture screenshot.

## Record the README GIFs

Same inputs; needs ffmpeg as well:

```bash
node scripts/visuals/readme_gifs.js /tmp/diff.html /tmp/map.html images core/database.py
```

It writes `cgc-map-demo.gif` (select a file, zoom, pan, switch views), `cgc-explain-diff-demo.gif`
(hover the treemap, scroll the report) and `cgc-phone-demo.gif` (the same on an iPhone-sized
screen). Scrolling scenes are assembled from one screenshot per frame, because screen recordings
tear while the page scrolls.

## Check the other graph pages

`cdr` has two more visual pages, and each has its own check at the same screen sizes:

```bash
# The offline graph page (used when the web visualizer's assets are not installed)
node scripts/visuals/check_graph_page.js /tmp/graph.html

# The web visualizer: build it, start it on a small indexed repo, then check it
(cd website && npm ci && npm run build) && ./scripts/sync_viz_dist.sh
cdr visualize -r path/to/small/repo -p 8766 &
node scripts/visuals/check_visualizer.js "http://localhost:8766/explore?backend=http%3A%2F%2Flocalhost%3A8766&repo_path=$(python -c 'import urllib.parse,os;print(urllib.parse.quote(os.path.abspath("path/to/small/repo"),safe=""))')"
```
