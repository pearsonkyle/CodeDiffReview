// Record the README demo GIFs from freshly built reports.
//
//   cgc explain-diff f157cfb9 -f html -o /tmp/diff.html
//   cgc map -r src -o /tmp/map.html
//   node scripts/visuals/readme_gifs.js /tmp/diff.html /tmp/map.html [images] [file-to-select]
//
// Needs Node with `playwright` and ffmpeg on PATH. Each scene is recorded as a
// WebM with a drawn cursor, then turned into a palette-optimised GIF.
const fs = require("fs");
const os = require("os");
const path = require("path");
const { execFileSync } = require("child_process");
const { chromium, devices } = require("playwright");

const [diffHtml, mapHtml, outDir = "images", pick = "core/database.py"] = process.argv.slice(2);
if (!diffHtml || !mapHtml) {
  console.error("usage: readme_gifs.js <diff.html> <map.html> [out-dir] [file-to-select]");
  process.exit(2);
}
const url = (file, hash = "") => "file://" + path.resolve(file) + hash;
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "cgc-gifs-"));

// A visible cursor: headless video does not draw the real one.
const CURSOR = `
  window.addEventListener("DOMContentLoaded", () => {
    const c = document.createElement("div");
    c.style.cssText = "position:fixed;z-index:99999;left:-40px;top:-40px;width:18px;height:18px;margin:-9px 0 0 -9px;" +
      "border-radius:50%;background:rgba(255,255,255,.85);box-shadow:0 0 0 3px rgba(245,158,11,.55);pointer-events:none;" +
      "transition:transform .12s";
    document.body.appendChild(c);
    const at = (e) => { c.style.left = e.clientX + "px"; c.style.top = e.clientY + "px"; };
    window.addEventListener("pointermove", at, true);
    window.addEventListener("pointerdown", (e) => { at(e); c.style.transform = "scale(.7)"; }, true);
    window.addEventListener("pointerup", () => { c.style.transform = ""; }, true);
  });`;

async function record(browser, name, options, scene) {
  const ctx = await browser.newContext({ ...options, recordVideo: { dir: tmp, size: options.viewport } });
  await ctx.addInitScript(CURSOR);
  const page = await ctx.newPage();
  await scene(page);
  const video = page.video();
  await ctx.close();
  // Skip the blank first frames while the page loads.
  encode(["-ss", "0.6", "-i", await video.path()], name, options);
}

// Scrolling tears frames in screen recordings, so scrolling scenes are built
// from one clean screenshot per frame instead. The scene calls frame(n) to
// hold the current view for n frames.
async function recordFrames(browser, name, options, scene) {
  const dir = fs.mkdtempSync(path.join(tmp, "frames-"));
  const ctx = await browser.newContext(options);
  await ctx.addInitScript(CURSOR);
  const page = await ctx.newPage();
  let n = 0;
  const frame = async (hold = 1) => {
    const first = path.join(dir, String(n++).padStart(5, "0") + ".png");
    await page.screenshot({ path: first });
    for (let i = 1; i < hold; i++) fs.copyFileSync(first, path.join(dir, String(n++).padStart(5, "0") + ".png"));
  };
  await scene(page, frame);
  await ctx.close();
  encode(["-framerate", String(options.fps || 10), "-i", path.join(dir, "%05d.png")], name, options);
}

function encode(input, name, options) {
  const gif = path.join(outDir, name);
  const width = options.gifWidth || options.viewport.width;
  const fps = options.fps || 10;
  const filters = `fps=${fps},scale=${width}:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=bayer:bayer_scale=4:diff_mode=rectangle`;
  execFileSync("ffmpeg", ["-y", "-loglevel", "error", ...input, "-vf", filters, "-loop", "0", gif]);
  console.log("wrote", gif, Math.round(fs.statSync(gif).size / 1024) + " KB");
}

// Ease the page down by dy pixels over the given number of frames.
async function scrollFrames(page, frame, dy, frames) {
  const start = await page.evaluate(() => window.scrollY);
  for (let i = 1; i <= frames; i++) {
    const t = i / frames, eased = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
    await page.evaluate((y) => window.scrollTo(0, y), Math.round(start + dy * eased));
    await frame();
  }
}

async function glideFrames(page, frame, from, to, frames) {
  for (let i = 1; i <= frames; i++) {
    await page.mouse.move(from[0] + (to[0] - from[0]) * i / frames, from[1] + (to[1] - from[1]) * i / frames);
    await frame();
  }
}

async function glide(page, from, to, steps = 18) {
  await page.mouse.move(from[0], from[1]);
  await page.mouse.move(to[0], to[1], { steps });
}

async function smoothScroll(page, dy, pause) {
  await page.evaluate((y) => window.scrollBy({ top: y, behavior: "smooth" }), dy);
  await page.waitForTimeout(pause);
}

async function center(page, selector, filter) {
  return page.evaluate(([sel, f]) => {
    const els = [...document.querySelectorAll(sel)];
    const el = f ? els.find((e) => (e._info || e.textContent || "").includes(f)) : els[0];
    const r = el.getBoundingClientRect();
    return [r.left + r.width / 2, r.top + r.height / 2];
  }, [selector, filter]);
}

async function mapScene(page) {
  await page.goto(url(mapHtml));
  await page.waitForTimeout(700);
  const target = await center(page, "circle.file", pick);
  await glide(page, [200, 650], [target[0] - 120, target[1] + 90]);
  await page.waitForTimeout(250);
  await glide(page, [target[0] - 120, target[1] + 90], target, 14);
  await page.waitForTimeout(400);
  await page.mouse.click(target[0], target[1]);
  await page.waitForTimeout(1800);
  const plus = await center(page, 'button[aria-label="Zoom in"]');
  await glide(page, target, plus, 16);
  await page.mouse.click(plus[0], plus[1]);
  await page.waitForTimeout(500);
  await page.mouse.click(plus[0], plus[1]);
  await page.waitForTimeout(700);
  const stage = await page.locator(".stage svg").boundingBox();
  const mid = [stage.x + stage.width * 0.55, stage.y + stage.height * 0.55];
  await glide(page, plus, mid, 14);
  await page.mouse.down();
  await page.mouse.move(mid[0] + 160, mid[1] + 60, { steps: 24 });
  await page.mouse.up();
  await page.waitForTimeout(900);
  const reset = await center(page, 'button[aria-label="Reset zoom"]');
  await glide(page, [mid[0] + 160, mid[1] + 60], reset, 14);
  await page.mouse.click(reset[0], reset[1]);
  await page.waitForTimeout(700);
  const tab = await center(page, ".tabs a", "Complexity");
  await glide(page, reset, tab, 18);
  await page.mouse.click(tab[0], tab[1]);
  await page.waitForTimeout(900);
  const dot = await page.evaluate(() => {
    const c = [...document.querySelectorAll("svg.square circle")].filter((c) => c._info && !c._info.includes("mean max"))
      .sort((a, b) => b.r.baseVal.value - a.r.baseVal.value)[0];
    const r = c.getBoundingClientRect();
    return [r.left + r.width / 2, r.top + r.height / 2];
  });
  await glide(page, tab, dot, 20);
  await page.waitForTimeout(1600);
}

async function diffScene(page, frame) {
  await page.goto(url(diffHtml));
  await page.waitForTimeout(600);
  await frame(12);
  const hot = await page.evaluate(() => {
    const cells = [...document.querySelectorAll(".stage svg rect")].filter((r) => r._info && r.getAttribute("fill") === "#f59e0b");
    return cells.slice(0, 3).map((c) => { const r = c.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; });
  });
  let at = [700, 260];
  for (const p of hot) { await glideFrames(page, frame, at, p, 6); at = p; await frame(8); }
  await page.mouse.move(1380, 840);
  for (let i = 0; i < 4; i++) { await scrollFrames(page, frame, 520, 8); await frame(9); }
  await frame(8);
}

async function phoneScene(page, frame) {
  await page.goto(url(mapHtml));
  await page.waitForTimeout(500);
  await frame(6);
  const plus = await center(page, 'button[aria-label="Zoom in"]');
  for (let i = 0; i < 2; i++) { await page.touchscreen.tap(plus[0], plus[1]); await page.waitForTimeout(150); await frame(4); }
  const dot = await page.evaluate(() => {
    const r = document.querySelector(".stage svg").getBoundingClientRect();
    const c = [...document.querySelectorAll("circle.file")].map((c) => [c, c.getBoundingClientRect()])
      .filter(([, b]) => b.left > r.left + 30 && b.right < r.right - 30 && b.top > r.top + 30 && b.bottom < r.bottom - 30)
      .sort((a, b) => b[1].width - a[1].width)[0][1];
    return [c.left + c.width / 2, c.top + c.height / 2];
  });
  await page.touchscreen.tap(dot[0], dot[1]);
  await page.waitForTimeout(150);
  await frame(10);
  await scrollFrames(page, frame, 300, 6);
  await frame(10);
  await page.goto(url(diffHtml));
  await page.waitForTimeout(500);
  await frame(8);
  for (let i = 0; i < 4; i++) { await scrollFrames(page, frame, 560, 7); await frame(7); }
}

(async () => {
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch();
  try {
    await record(browser, "cgc-map-demo.gif", { viewport: { width: 1400, height: 860 }, gifWidth: 900 }, mapScene);
    await recordFrames(browser, "cgc-explain-diff-demo.gif", { viewport: { width: 1400, height: 860 }, gifWidth: 820, fps: 8 }, diffScene);
    const phone = devices["iPhone 13"];
    await recordFrames(browser, "cgc-phone-demo.gif", { ...phone, gifWidth: 300, fps: 8 }, phoneScene);
  } finally {
    await browser.close();
    fs.rmSync(tmp, { recursive: true, force: true });
  }
})().catch((err) => { console.error(err); process.exit(1); });
