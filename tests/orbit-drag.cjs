// Verify the pixels presented during a touch gesture, including the no-WebGL path.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {chromium} = require(process.env.P7_PLAYWRIGHT || "playwright-core");

const root = path.resolve(process.env.P7_SITE_DIR || path.join(__dirname, "../cockpit"));
const url = process.env.P7_URL || "http://p7.test/";
const sleep = ms => new Promise(resolve=>setTimeout(resolve,ms));

async function checkCamera(page) {
  const scores = await page.evaluate(async () => {
    const sample = document.createElement("canvas");
    sample.width = 280;
    sample.height = 128;
    const ctx = sample.getContext("2d",{willReadFrequently:true});
    function silhouette(img) {
      ctx.clearRect(0,0,sample.width,sample.height);
      ctx.drawImage(img,0,0,sample.width,sample.height);
      const bytes=ctx.getImageData(0,0,sample.width,sample.height).data;
      return Uint8Array.from({length:bytes.length/4},(_,i)=>
        bytes[i*4+3]>145 && Math.max(bytes[i*4],bytes[i*4+1],bytes[i*4+2])>28);
    }
    const result=[];
    for (const slot of [0,4,9,13]) {
      const poster=new Image();
      poster.src=orbit.posterURL(slot);
      await poster.decode();
      const expected=silhouette(poster);
      orbit.gpu.draw(slot*10);
      const actual=silhouette(orbit.canvas);
      let both=0, either=0;
      for (let i=0;i<actual.length;i++) {
        both+=actual[i]&expected[i];
        either+=actual[i]|expected[i];
      }
      result.push(both/either);
    }
    orbit.gpu.draw(orbit.angle);
    return result;
  });
  assert.ok(scores.every(score=>score>.94),"Rendered silhouette overlap: "+scores);
  console.log("Preset silhouette overlap:",scores.map(s=>s.toFixed(3)).join(", "));
}

async function exercise(browser, software) {
  const context = await browser.newContext({viewport:{width:844,height:390}, hasTouch:true, isMobile:true});
  try {
    const page = await context.newPage();
    const errors = [], imageRequests = [];
    let dragging = false;
    page.on("pageerror",e=>errors.push(e.message));
    page.on("request",r=>{ if (dragging && r.url().includes("/assets/")) imageRequests.push(r.url()); });
    if (!process.env.P7_URL) await page.route("http://p7.test/**", async route => {
      const rel = new URL(route.request().url()).pathname.slice(1) || "index.html";
      const file = path.join(root,rel);
      if (!fs.existsSync(file)) return route.fulfill({status:404});
      if (rel.startsWith("assets/")) await sleep(150);
      const mime = {".html":"text/html",".js":"text/javascript",".css":"text/css",".webp":"image/webp",".woff2":"font/woff2"};
      await route.fulfill({path:file,contentType:mime[path.extname(file)]});
    });
    await page.addInitScript(noGL=>{
      // These assertions exercise the photographic WebGL 1 and software paths.
      const getContext = HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext = function(kind,...args) {
        return kind==="webgl2" || (noGL && kind.includes("webgl")) ? null : getContext.call(this,kind,...args);
      };
      const mini = document.createElement("canvas");
      mini.width = 40; mini.height = 18;
      const ctx = mini.getContext("2d",{willReadFrequently:true});
      window.poses = new Set();
      function sample(canvas) {
        ctx.clearRect(0,0,40,18);
        ctx.drawImage(canvas,0,0,40,18);
        const bytes = ctx.getImageData(0,0,40,18).data;
        let h = 2166136261;
        for (const b of bytes) h = Math.imul(h^b,16777619);
        window.poses.add(h);
      }
      const triangles = WebGLRenderingContext.prototype.drawElements;
      WebGLRenderingContext.prototype.drawElements = function(...args) {
        triangles.apply(this,args);
        if (window.inspectDrag && this.canvas.classList.contains("orbit-mesh") && !this.getParameter(this.FRAMEBUFFER_BINDING)) sample(this.canvas);
      };
      const blit = CanvasRenderingContext2D.prototype.drawImage;
      CanvasRenderingContext2D.prototype.drawImage = function(...args) {
        blit.apply(this,args);
        if (window.inspectDrag && this.canvas.classList.contains("orbit-tiles")) sample(this.canvas);
      };
      const put=CanvasRenderingContext2D.prototype.putImageData;
      CanvasRenderingContext2D.prototype.putImageData=function(...args) {
        put.apply(this,args);
        if (window.inspectDrag && this.canvas.classList.contains("orbit-tiles")) sample(this.canvas);
      };
    },software);
    await page.goto(url,{waitUntil:"domcontentloaded",timeout:60000});
    await page.waitForFunction(sw=>orbit.table.dataset.orbitDetail==="true" && (sw ? !!orbit.dense : !!orbit.gpu),software,{timeout:90000});
    if (!software) await checkCamera(page);
    const table = page.locator("#turntable");
    await table.scrollIntoViewIfNeeded();
    const box = await table.boundingBox(), x=box.x+box.width*.42, y=box.y+box.height*.6;
    const cdp = await context.newCDPSession(page);
    const send = (type,dx,dy=0) => cdp.send("Input.dispatchTouchEvent",{type,touchPoints:type==="touchEnd"?[]:[{id:1,x:x+dx,y:y+dy}]});
    await page.evaluate(()=>{window.inspectDrag=true;});
    dragging = true;
    await send("touchStart",0);
    for (let i=1;i<=18;i++) { await send("touchMove",-i*2.2); await sleep(12); }
    await page.waitForFunction(()=>Number(document.querySelector("#turntable").getAttribute("aria-valuenow"))>300);
    for (let i=1;i<=46;i++) { await send("touchMove",-39.6+i*3.25); await sleep(12); }
    await send("touchEnd",0);
    dragging = false;
    await sleep(100);
    const count = await page.evaluate(()=>{window.inspectDrag=false;return window.poses.size;});
    const value = Number(await table.getAttribute("aria-valuenow"));
    const expected = (46*3.25-39.6)*380/Math.max(342,box.width);
    assert.ok(Math.abs(expected-value)<(software?1.1:.15), String(value));
    assert.ok(count>=25, "Only "+count+" distinct painted poses during the drag");
    const orientation=()=>page.evaluate(()=>[orbit.angle,orbit.tilt,document.querySelector(".shell").scrollTop]);
    const before=await orientation();
    await page.evaluate(()=>{window.poses.clear(); window.inspectDrag=true;});
    dragging=true;
    await send("touchStart",0);
    for(let i=1;i<=24;i++) {await send("touchMove",0,-2.5*i); await sleep(14);}
    await send("touchEnd",0);
    await sleep(60);
    const high=await orientation();
    const verticalFrames=await page.evaluate(()=>window.poses.size);
    assert.ok(Math.abs(high[0]-before[0])<.01 && high[1]-before[1]>23 && high[2]===before[2],String(high));
    assert.ok(verticalFrames>=12,"Only "+verticalFrames+" distinct vertical poses");
    await send("touchStart",0);
    for(let i=1;i<=15;i++) {await send("touchMove",2*i,1.5*i); await sleep(14);}
    await send("touchEnd",0);
    dragging=false;
    await sleep(80);
    const diagonal=await orientation();
    assert.ok(diagonal[0]-high[0]>12 && high[1]-diagonal[1]>8 && diagonal[1]>0);
    assert.deepEqual(imageRequests,[]);
    await page.locator("#lights").tap();
    await page.locator("summary").tap();
    await page.locator('label:has(input[value="purple"])').tap();
    await page.waitForFunction(sw=>orbit.look==="purple-off" && orbit.table.dataset.orbitDetail==="true" && (sw ? !!orbit.dense : !!orbit.gpu),software,{timeout:90000});
    assert.deepEqual((await orientation()).slice(0,2),diagonal.slice(0,2));
    await page.locator('[data-view="13"]').tap();
    await page.waitForFunction(()=>new URL(document.querySelector("#car").currentSrc).pathname.endsWith("/purple/off/13.webp"));
    assert.equal((await orientation())[1],0);
    await table.focus();
    for(let i=0;i<10;i++) await page.keyboard.press("ArrowUp");
    await page.waitForFunction(()=>orbit.table.dataset.elevation==="88.00");
    await page.keyboard.press("ArrowDown");
    await page.waitForFunction(()=>orbit.table.dataset.elevation==="78.00");
    for(let i=0;i<18;i++) await page.keyboard.press("ArrowDown");
    await page.waitForFunction(()=>orbit.table.dataset.elevation==="-88.00");
    await page.keyboard.press("Home");
    await page.waitForFunction(()=>!orbit.tilt && !orbit.angle && orbit.table.dataset.surface==="still");
    assert.deepEqual(errors,[]);
    console.log(software?"Canvas 2D":"WebGL",count,"horizontal and",verticalFrames,"vertical poses; diagonal touch, limits, reversal, release, paint, lights and reset passed.");
  } finally { await context.close(); }
}

(async()=>{
  const browser=await chromium.launch({executablePath:process.env.P7_CHROMIUM||undefined,headless:true,args:["--no-proxy-server"]});
  try {
    await exercise(browser,false);
    if (!process.env.P7_URL) await exercise(browser,true);
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1;});
