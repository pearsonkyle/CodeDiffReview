// Layout and interaction checks for the HTML reports, at phone, tablet and desktop sizes.
//
//   cdr map -r . -o /tmp/map.html
//   cdr explain-diff <big-range> -f html -o /tmp/diff.html
//   node scripts/visuals/check_layout.js /tmp/map.html /tmp/diff.html
//
// Fails (exit 1) on horizontal overflow, a control covered by something else,
// a tap target under 32 px, overlapping map labels, a page error, or broken
// zoom / pan / tap behaviour. Needs Node with the `playwright` package.
const path = require("path");
const { chromium, devices } = require("playwright");

const [mapArg, diffArg] = process.argv.slice(2);
if (!mapArg || !diffArg) {
  console.error("usage: check_layout.js <map.html> <diff.html>");
  process.exit(2);
}
const mapFile = path.resolve(mapArg), diffFile = path.resolve(diffArg);
function ok(c, msg) { console.log((c ? "PASS " : "FAIL ") + msg); if (!c) process.exitCode = 1; }

const SIZES = [
  ["phone", { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true }],
  ["phone-landscape", { viewport: { width: 844, height: 390 }, isMobile: true, hasTouch: true }],
  ["tablet", { viewport: { width: 768, height: 1024 }, isMobile: true, hasTouch: true }],
  ["laptop", { viewport: { width: 1280, height: 720 } }],
  ["desktop", { viewport: { width: 1920, height: 1080 } }],
  ["ultrawide", { viewport: { width: 2560, height: 1080 } }],
  ["portrait-monitor", { viewport: { width: 1080, height: 1920 } }],
];

async function staticChecks(browser) {
  for (const file of [mapFile, diffFile]) {
    for (const hash of file === mapFile ? ["#architecture", "#complexity"] : [""]) {
      for (const [name, opts] of SIZES) {
        const ctx = await browser.newContext({ ...opts, deviceScaleFactor: 1 });
        const page = await ctx.newPage();
        const errs = [];
        page.on("pageerror", (e) => errs.push(e.message));
        await page.goto("file://" + file + hash);
        await page.waitForTimeout(250);
        const r = await page.evaluate(() => {
          const masked = [], small = [];
          document.querySelectorAll("button, a, select, input").forEach((el) => {
            const b = el.getBoundingClientRect();
            if (!b.width || !b.height || b.bottom < 0 || b.top > window.innerHeight) return;
            const hit = document.elementFromPoint(b.left + b.width / 2, b.top + b.height / 2);
            if (hit && !(el === hit || el.contains(hit))) masked.push(el.textContent.trim().slice(0, 30));
            if (b.height < 32 || b.width < 32) small.push(el.textContent.trim().slice(0, 20));
          });
          const svg = document.querySelector(".stage svg").getBoundingClientRect();
          return { overflow: document.documentElement.scrollWidth - window.innerWidth, masked, small,
            svgFits: svg.right <= window.innerWidth + 1 && svg.left >= -1 };
        });
        const tag = `${path.basename(file)}${hash} @ ${name}`;
        ok(r.overflow <= 0 && r.svgFits, `${tag}: no horizontal overflow`);
        ok(!r.masked.length, `${tag}: no covered controls ${r.masked.join(", ")}`);
        ok(!r.small.length, `${tag}: tap targets at least 32 px ${r.small.join(", ")}`);
        ok(!errs.length, `${tag}: no page errors ${errs.join(" | ")}`);
        await ctx.close();
      }
    }
  }
}

async function interactionChecks(b) {
  for (const [label, opts] of [['phone', devices['iPhone 13']], ['desktop', {viewport:{width:1440,height:900}}]]) {
    const ctx = await b.newContext(opts);
    const p = await ctx.newPage();
    const errs = []; p.on('pageerror', e => errs.push(e.message));
    await p.goto('file://' + mapFile);
    await p.waitForTimeout(200);
    const svg = p.locator('.stage svg').first();
    const vb0 = await svg.getAttribute('viewBox');
    const labels0 = await p.locator('.stage svg .labels text').count();
    ok(labels0 > 0, `${label}: architecture shows ${labels0} labels`);
    // labels never overlap each other
    const overlap = await p.evaluate(() => { const r=[...document.querySelectorAll('.stage svg .labels text')].map(t=>t.getBoundingClientRect()); let n=0; for(let i=0;i<r.length;i++)for(let j=i+1;j<r.length;j++){const a=r[i],c=r[j]; if(a.left<c.right-1&&a.right>c.left+1&&a.top<c.bottom-1&&a.bottom>c.top+1)n++;} return n; });
    ok(overlap === 0, `${label}: no overlapping labels (${overlap})`);
    // tap a file dot through any label
    const tap = opts.hasTouch ? 'tap' : 'click';
    const dot = p.locator('circle.file').nth(5);
    await dot[tap]({force: true});
    ok(await p.locator('aside h2').first().textContent() !== null && (await p.locator('aside .eyebrow').first().textContent()).includes('What breaks'), `${label}: tapping a file opens its callers panel`);
    ok((await p.locator('.readout').first().textContent()).includes('caller'), `${label}: readout names the tapped file`);
    // zoom in with the button
    await p.locator('button[aria-label="Zoom in"]').first()[tap]();
    await p.locator('button[aria-label="Zoom in"]').first()[tap]();
    const vb1 = await svg.getAttribute('viewBox');
    ok(vb1 !== vb0, `${label}: + zooms (${vb0} -> ${vb1})`);
    const labels1 = await p.locator('.stage svg .labels text').count();
    ok(labels1 >= labels0, `${label}: zooming keeps or reveals labels (${labels0} -> ${labels1})`);
    // drag pans and does not change selection
    const before = await p.locator('aside h2').first().textContent();
    const box = await svg.boundingBox();
    await p.mouse.move(box.x + box.width*0.5, box.y + box.height*0.5);
    await p.mouse.down(); await p.mouse.move(box.x + box.width*0.3, box.y + box.height*0.4, {steps: 8}); await p.mouse.up();
    const vb2 = await svg.getAttribute('viewBox');
    ok(vb2 !== vb1, `${label}: drag pans when zoomed`);
    ok(await p.locator('aside h2').first().textContent() === before, `${label}: drag does not clear or change the selection`);
    // tap a visible dot while zoomed
    const hit = await p.evaluate(() => { const r=document.querySelector('.stage svg').getBoundingClientRect(); const els=[...document.querySelectorAll('circle.file')].filter(c=>{const b=c.getBoundingClientRect(); return b.left>r.left+10&&b.right<r.right-10&&b.top>r.top+10&&b.bottom<r.bottom-10;}); return els.length; });
    ok(hit > 0, `${label}: ${hit} dots visible while zoomed`);
    const pt = await p.evaluate(() => { const r=document.querySelector('.stage svg').getBoundingClientRect(); const c=[...document.querySelectorAll('circle.file')].find(c=>{const b=c.getBoundingClientRect(); return b.left>r.left+10&&b.right<r.right-10&&b.top>r.top+10&&b.bottom<r.bottom-10;}); const b=c.getBoundingClientRect(); return [b.left+b.width/2,b.top+b.height/2, Math.round(b.width)]; });
    if (opts.hasTouch) await p.touchscreen.tap(pt[0], pt[1]); else await p.mouse.click(pt[0], pt[1]);
    ok((await p.locator('aside .eyebrow').first().textContent()).includes('What breaks'), `${label}: tapping a zoomed dot (${pt[2]}px wide) selects it`);
    await p.locator('button[aria-label="Reset zoom"]').first()[tap]();
    ok(await svg.getAttribute('viewBox') === vb0, `${label}: reset restores the full view`);
    // complexity tab
    await p.locator('.tabs a', {hasText: 'Complexity'})[tap]();
    await p.waitForTimeout(100);
    ok(await p.locator('svg.square').count() === 1, `${label}: complexity tab opens`);
    const leaf = await p.evaluate(() => { const c=[...document.querySelectorAll('svg.square circle')].filter(c=>c._info && !c._info.includes('mean max')).sort((a,b)=>b.r.baseVal.value-a.r.baseVal.value)[0]; const r=c.getBoundingClientRect(); return [r.left+r.width/2, r.top+r.height/2]; });
    if (opts.hasTouch) await p.touchscreen.tap(leaf[0], leaf[1]); else await p.mouse.move(leaf[0], leaf[1]);
    ok((await p.locator('.readout').first().textContent()).includes('lines'), `${label}: complexity dot names its file`);
    await p.locator('.tabs a', {hasText: 'Architecture'})[tap]();
    ok(await p.locator('.stage svg .labels text').count() > 0, `${label}: labels come back after switching tabs`);
    ok(errs.length === 0, `${label}: no page errors ${errs.join('|')}`);
    // diff report
    await p.goto('file://' + diffFile); await p.waitForTimeout(200);
    const tw = await p.locator('.stage svg').first().getAttribute('viewBox');
    ok(label === 'phone' ? tw.endsWith('420 640') : tw.endsWith('1160 560'), `${label}: treemap uses the ${label === 'phone' ? 'portrait' : 'wide'} layout (${tw})`);
    const rect = await p.evaluate(() => { const r=[...document.querySelectorAll('.stage svg rect')].filter(r=>r._info && !r._info.endsWith('/')).find(r=>r.getBoundingClientRect().width>20); r.scrollIntoView({block:'center'}); const b=r.getBoundingClientRect(); return [b.left+b.width/2,b.top+b.height/2]; });
    if (opts.hasTouch) await p.touchscreen.tap(rect[0], rect[1]); else await p.mouse.move(rect[0], rect[1]);
    ok((await p.locator('.readout').first().textContent()).includes('/'), `${label}: tapping a treemap cell names it`);
    const list = await p.locator('.impact-list').isVisible(), dia = await p.locator('.impact-svg').first().isVisible();
    ok(label === 'phone' ? (list && !dia) : (!list && dia), `${label}: caller view is ${list ? 'list' : 'diagram'}`);
    const where = await p.locator('td.c-where').first().isVisible();
    ok(label === 'phone' ? !where : where, `${label}: Where column ${where ? 'shown' : 'folded under the symbol'}`);
    ok(errs.length === 0, `${label}: no page errors on diff ${errs.join('|')}`);
    await ctx.close();
  }
}

(async () => {
  const browser = await chromium.launch();
  try {
    await staticChecks(browser);
    await interactionChecks(browser);
  } finally {
    await browser.close();
  }
})().catch((err) => { console.error(err); process.exit(1); });
