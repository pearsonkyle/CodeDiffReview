// Layout and interaction checks for the offline graph page (utils/visualize_graph.py),
// the page `cdr` opens when the web visualizer's assets are not installed.
//
//   python -c "from codegraphcontext.utils.visualize_graph import *; ..."  # or any saved page
//   node scripts/visuals/check_graph_page.js /tmp/graph.html
//
// At six screen sizes: no page overflow, a usable canvas, controls clear and at least
// 32 px, a sharp (devicePixelRatio) canvas, every node on screen after fitting, a tap
// on a node shows its details inside the canvas, + zooms and dragging pans.
const { chromium, devices } = require('playwright');
const file = require('path').resolve(process.argv[2] || '');
if (!process.argv[2]) { console.error('usage: check_graph_page.js <graph.html>'); process.exit(2); }
const SIZES = [['phone',{viewport:{width:390,height:844},isMobile:true,hasTouch:true}],['phone-land',{viewport:{width:844,height:390},isMobile:true,hasTouch:true}],['tablet',{viewport:{width:768,height:1024},isMobile:true,hasTouch:true}],['laptop',{viewport:{width:1280,height:720}}],['ultrawide',{viewport:{width:2560,height:1080}}],['portrait',{viewport:{width:1080,height:1920}}]];
function ok(c,m){console.log((c?'PASS ':'FAIL ')+m); if(!c) process.exitCode=1;}
(async()=>{const b=await chromium.launch();
for (const [name,o] of SIZES){const ctx=await b.newContext({...o,deviceScaleFactor:2});const p=await ctx.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));
await p.goto('file://'+file);await p.waitForTimeout(3500);
const r=await p.evaluate(()=>{const c=document.querySelector('canvas').getBoundingClientRect();const masked=[],small=[];document.querySelectorAll('button').forEach(el=>{const bb=el.getBoundingClientRect();const hit=document.elementFromPoint(bb.left+bb.width/2,bb.top+bb.height/2);if(!(hit===el||el.contains(hit)))masked.push(el.textContent);if(bb.width<32||bb.height<32)small.push(el.textContent)});
const legend=document.getElementById('legend').getBoundingClientRect();
return {ox:document.documentElement.scrollWidth-innerWidth, oy:document.documentElement.scrollHeight-innerHeight, canvasH:Math.round(c.height), canvasBottom:Math.round(c.bottom), vh:innerHeight, masked, small, legendOverlap: legend.top<c.bottom-1 && legend.left<c.right && getComputedStyle(document.getElementById('legend')).position==='absolute', bw:document.querySelector('canvas').width, cw:Math.round(c.width)}});
ok(r.ox<=0&&r.oy<=0,`${name}: no page overflow (${r.ox},${r.oy})`);
ok(r.canvasH>150,`${name}: canvas ${r.cw}x${r.canvasH}`);
ok(!r.masked.length&&!r.small.length,`${name}: controls clear and ≥32px ${r.masked} ${r.small}`);
ok(r.bw===r.cw*2,`${name}: canvas drawn at 2x density`);
// all nodes inside canvas after fit
const inside=await p.evaluate(()=>{let out=0;const ids=Object.keys(positions);ids.forEach(id=>{const q=positions[id];const sx=q.x*view.k+view.x, sy=q.y*view.k+view.y;if(sx<0||sy<0||sx>cssW||sy>cssH)out++});return [out,ids.length]});
ok(inside[0]===0,`${name}: all ${inside[1]} nodes fit on screen (${inside[0]} outside)`);
// tap a node
const pt=await p.evaluate(()=>{const n=GRAPH.nodes[0];const q=positions[n.id];const c=document.querySelector('canvas').getBoundingClientRect();return [c.left+q.x*view.k+view.x,c.top+q.y*view.k+view.y]});
if(o.hasTouch) await p.touchscreen.tap(pt[0],pt[1]); else await p.mouse.click(pt[0],pt[1]);
await p.waitForTimeout(100);
const tip=await p.evaluate(()=>{const t=document.getElementById('tooltip');const r=t.getBoundingClientRect();const c=document.getElementById('canvas-container').getBoundingClientRect();return {shown:t.style.display==='block',inside:r.left>=c.left&&r.right<=c.right+1&&r.top>=c.top&&r.bottom<=c.bottom+1}});
ok(tip.shown&&tip.inside,`${name}: tapping a node shows its details inside the canvas`);
const k0=await p.evaluate(()=>view.k);
const zi=p.locator('#zoom-in'); if(o.hasTouch) await zi.tap(); else await zi.click();
ok(await p.evaluate(()=>view.k)>k0,`${name}: + zooms`);
if(!o.hasTouch){const c=await p.locator('canvas').boundingBox();const x0=await p.evaluate(()=>view.x);await p.mouse.move(c.x+c.width*0.3,c.y+c.height*0.7);await p.mouse.down();await p.mouse.move(c.x+c.width*0.5,c.y+c.height*0.6,{steps:6});await p.mouse.up();ok(await p.evaluate(()=>view.x)!==x0,`${name}: drag pans`);}
const fz=p.locator('#zoom-fit'); if(o.hasTouch) await fz.tap(); else await fz.click();
ok(errs.length===0,`${name}: no page errors ${errs.join('|')}`);
await p.screenshot({path: require('path').join(require('os').tmpdir(), `cdr-graph-${name}.png`)});
await ctx.close();}
await b.close();})();
