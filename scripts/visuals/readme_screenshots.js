// Regenerate the README screenshots from freshly built reports.
//
//   cgc explain-diff <revspec> -f html -o /tmp/diff.html
//   cgc map -r src -o /tmp/map.html
//   node scripts/visuals/readme_screenshots.js /tmp/diff.html /tmp/map.html [images] [file-to-select]
//
// Needs Node with the `playwright` package and a Chromium it can launch.
const path = require("path");
const { chromium } = require("playwright");

const [diffHtml, mapHtml, outDir = "images", pick = "core/database.py"] = process.argv.slice(2);
if (!diffHtml || !mapHtml) {
  console.error("usage: readme_screenshots.js <diff.html> <map.html> [out-dir] [file-to-select]");
  process.exit(2);
}
const url = (file, hash = "") => "file://" + path.resolve(file) + hash;
const out = (name) => path.join(outDir, name);

async function shot(browser, target, size, name, clipTo) {
  const page = await browser.newPage({ viewport: size, deviceScaleFactor: 1 });
  await page.goto(target);
  await page.waitForTimeout(300);
  if (clipTo) {
    const top = await page.evaluate((text) => {
      const el = [...document.querySelectorAll("h3")].find((h) => h.textContent.includes(text));
      if (!el) return null;
      return el.getBoundingClientRect().top + window.scrollY - 24;
    }, clipTo);
    if (top === null) throw new Error(`section "${clipTo}" not in ${target}`);
    await page.setViewportSize({ width: size.width, height: Math.ceil(top + size.height) });
    await page.screenshot({ path: out(name), clip: { x: 0, y: top, width: size.width, height: size.height } });
  } else {
    await page.screenshot({ path: out(name) });
  }
  await page.close();
  console.log("wrote", out(name));
}

(async () => {
  const browser = await chromium.launch();
  try {
    await shot(browser, url(diffHtml), { width: 1500, height: 1100 }, "cgc-explain-diff.png");
    await shot(browser, url(diffHtml), { width: 1500, height: 900 }, "cgc-explain-diff-callers.png", "Who calls what changed");
    await shot(browser, url(mapHtml, "#architecture:" + encodeURIComponent(pick)), { width: 1500, height: 900 }, "cgc-map-architecture.png");
    await shot(browser, url(mapHtml, "#complexity"), { width: 1500, height: 1100 }, "cgc-map-complexity.png");
  } finally {
    await browser.close();
  }
})().catch((err) => { console.error(err); process.exit(1); });
