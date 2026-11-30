// Layout checks for the web visualizer that `cdr visualize` serves (website/).
//
//   cdr visualize -r <small indexed repo> -p 8766      # leave it running
//   node scripts/visuals/check_visualizer.js "http://localhost:8766/explore?backend=http%3A%2F%2Flocalhost%3A8766&repo_path=<repo>"
//
// At six screen sizes, after the graph loads: no horizontal overflow, no control
// covered by another, none pushed off screen, and touch targets of at least 28 px on
// touch screens. Prints one JSON line per size; any non-empty list is a problem.
const { chromium } = require('playwright');
const url = process.argv[2];
const SIZES = [['phone',{viewport:{width:390,height:844},isMobile:true,hasTouch:true}],['phone-land',{viewport:{width:844,height:390},isMobile:true,hasTouch:true}],['tablet',{viewport:{width:768,height:1024},isMobile:true,hasTouch:true}],['laptop',{viewport:{width:1280,height:720}}],['ultrawide',{viewport:{width:2560,height:1080}}],['portrait',{viewport:{width:1080,height:1920}}]];
(async()=>{const b=await chromium.launch();
for (const [name,o] of SIZES){const ctx=await b.newContext({...o,deviceScaleFactor:1});const p=await ctx.newPage();const errs=[];p.on('pageerror',e=>errs.push(e.message));
await p.goto(url,{waitUntil:'load',timeout:60000}).catch(e=>errs.push('goto '+e.message));await p.waitForTimeout(15000);
const r=await p.evaluate(()=>{const masked=[],small=[],off=[];document.querySelectorAll('button, a, input, select, [role=button]').forEach(el=>{const bb=el.getBoundingClientRect();if(!bb.width||!bb.height)return;const st=getComputedStyle(el);if(st.visibility==='hidden'||st.opacity==='0')return;
if(bb.right>innerWidth+1||bb.left<-1||bb.bottom>innerHeight+1&&bb.top<innerHeight){off.push((el.getAttribute('aria-label')||el.textContent||el.tagName).trim().slice(0,24)+` @${Math.round(bb.left)},${Math.round(bb.top)} ${Math.round(bb.width)}x${Math.round(bb.height)}`);}
if(bb.bottom<0||bb.top>innerHeight||bb.right<0||bb.left>innerWidth)return;const hit=document.elementFromPoint(Math.min(Math.max(bb.left+bb.width/2,0),innerWidth-1),Math.min(Math.max(bb.top+bb.height/2,0),innerHeight-1));if(hit&&!(el===hit||el.contains(hit)||hit.contains(el)))masked.push((el.getAttribute('aria-label')||el.textContent||el.tagName).trim().slice(0,24)+' <- '+(hit.getAttribute('aria-label')||hit.className||hit.tagName).toString().slice(0,40));if(bb.width<28||bb.height<28)small.push((el.getAttribute('aria-label')||el.textContent||el.tagName).trim().slice(0,20)+` ${Math.round(bb.width)}x${Math.round(bb.height)}`)});
return {ox:document.documentElement.scrollWidth-innerWidth, masked:masked.slice(0,10), small:small.slice(0,12), off:off.slice(0,10), canv:[...document.querySelectorAll('canvas')].map(c=>{const q=c.getBoundingClientRect();return Math.round(q.width)+'x'+Math.round(q.height)})}});
console.log(name, JSON.stringify(r), errs.length?'ERR '+errs.join('|').slice(0,300):'');
await p.screenshot({path: require('path').join(require('os').tmpdir(), `cdr-visualizer-${name}.png`)});await ctx.close();}
await b.close();})();
