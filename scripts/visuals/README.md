# Report visuals

Two Node scripts for the HTML pages that `cgc map` and `cgc explain-diff -f html` write.
Both need Node and the `playwright` package (`npm i -D playwright && npx playwright install chromium`).

## Check layout after a change

Build the pages from something big, then run the checks:

```bash
cgc map -r . -o /tmp/map.html
cgc explain-diff HEAD~40..HEAD -f html -o /tmp/diff.html
node scripts/visuals/check_layout.js /tmp/map.html /tmp/diff.html
```

It opens both pages at phone, landscape phone, tablet, laptop, desktop, ultrawide and
portrait-monitor sizes and fails on horizontal overflow, covered or undersized controls,
overlapping map labels and page errors. It then drives the maps on a phone and a desktop:
tap a file, zoom with the buttons, drag to pan, tap while zoomed, reset, switch tabs, and
checks that phones get the portrait treemap, the stacked caller list and the folded table.

## Refresh the README screenshots

```bash
cgc explain-diff f157cfb9 -f html -o /tmp/diff.html   # the demo commit in the README
cgc map -r src -o /tmp/map.html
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
