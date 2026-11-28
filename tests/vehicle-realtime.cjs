// The full vehicle must render and respond with every fallback photo pack blocked.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {chromium} = require(process.env.P7_PLAYWRIGHT || "playwright-core");
const root = path.resolve(process.env.P7_SITE_DIR || path.join(__dirname,"../cockpit"));
const url = process.env.P7_URL || "http://p7.test/";
const offline = url.startsWith("file:");
const types = {".html":"text/html",".css":"text/css",".js":"text/javascript",".png":"image/png",
  ".webp":"image/webp",".woff2":"font/woff2",".jpg":"image/jpeg"};
const photoPack = /\/assets\/(orbit-hd|turntable)\//;
const colors = ["green","silver","graphite","purple","blue","yellow","matte"];

async function setup(page,allowFallback) {
  const requests=[],errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  page.on("console",msg=>{if(msg.type()==="error" && /shader|webglprogram/i.test(msg.text())) errors.push(msg.text());});
  page.on("request",r=>requests.push(r.url()));
  if(!allowFallback) await page.route(photoPack,route=>route.abort());
  if(!process.env.P7_URL) await page.route("http://p7.test/**",route=>{
    if(!allowFallback && photoPack.test(route.request().url())) return route.abort();
    const name=new URL(route.request().url()).pathname.slice(1)||"index.html";
    const file=path.join(root,name);
    return fs.existsSync(file)?route.fulfill({path:file,contentType:types[path.extname(file)]}):route.fulfill({status:404});
  });
  await page.goto(url,{waitUntil:"domcontentloaded",timeout:90000});
  await waitLive(page);
  return {requests,errors};
}

function waitLive(page) {
  return page.waitForFunction(()=>orbit.table.dataset.surface==="live" &&
    orbit.live?.renderer.info.render.triangles>390000,null,{timeout:90000});
}

function pixels(page,channel=1) {
  return page.evaluate(channel=>{
    orbit.draw();
    const c=document.createElement("canvas");
    c.width=240;c.height=109;
    const ctx=c.getContext("2d",{willReadFrequently:true});
    ctx.drawImage(orbit.live.canvas,0,0,c.width,c.height);
    const bytes=ctx.getImageData(0,0,c.width,c.height).data;
    return Array.from({length:c.width*c.height},(_,i)=>bytes[i*4+channel]);
  },channel);
}

function changed(a,b,threshold,area=[0,0,240,109]) {
  let count=0;
  const [left,top,right,bottom]=area;
  for(let y=top;y<bottom;y++) for(let x=left;x<right;x++) {
    if(Math.abs(a[240*y+x]-b[240*y+x])>threshold) count++;
  }
  return count;
}

async function paint(page,key) {
  if(await page.locator('input[value="'+key+'"]').isChecked()) return;
  await page.locator("#paint-picker summary").click();
  await page.locator('label:has(input[value="'+key+'"])').click();
  await page.keyboard.press("Escape");
}

const pose=page=>page.evaluate(()=>[orbit.angle,orbit.tilt]);
async function testVehicle(browser) {
  const ctx=await browser.newContext({viewport:{width:1333,height:1073},deviceScaleFactor:1.5,offline});
  try {
    const page=await ctx.newPage();
    const {requests,errors}=await setup(page,false);
    assert.equal(await page.locator("footer").innerText(),"版本 0.3.0");
    assert.equal(await page.locator("#wheel-style").inputValue(),"stock");
    const base=await page.evaluate(()=>{
      const {canvas,renderer}=orbit.live;
      return [canvas.width,Math.round(Math.min(orbit.table.clientWidth,orbit.table.clientHeight*1120/510)*devicePixelRatio),
        renderer.info.render.triangles,orbit.paint];
    });
    assert.ok(Math.abs(base[0]-base[1])<=1,"Canvas must follow physical device pixels: "+base);
    assert.deepEqual(base.slice(2),[394700,"green"]); // includes the two ground triangles
    await page.locator('[data-view="4"]').click();
    const stock=await pixels(page);
    assert.ok(stock.filter(v=>v>25).length>2500);
    await page.selectOption("#wheel-style","cross");
    const white=await pixels(page);
    for(const box of [[38,50,76,87],[170,50,207,87]]) {
      assert.ok(changed(stock,white,35,box)>35,"Both visible wheels must actually change geometry");
    }
    assert.ok(changed(stock,white,8,[79,40,166,74])<5,"Wheel selection changed door pixels");
    assert.equal(await page.evaluate(()=>orbit.live.renderer.info.render.triangles),391516);
    const rect=await page.locator("#turntable").boundingBox(),x=rect.x+rect.width*.53,y=rect.y+rect.height*.53;
    await page.mouse.move(x,y);await page.mouse.down();
    await page.mouse.move(x+58,y-44,{steps:10});
    const held=await pixels(page);
    assert.ok(changed(white,held,20)>700);
    assert.equal(await page.evaluate(()=>orbit.live.canvas.width),base[0]);
    assert.equal(await page.locator("#turntable").getAttribute("data-surface"),"live");
    await page.mouse.move(x-55,y+5,{steps:10});
    assert.ok(changed(held,await pixels(page),20)>700);
    await page.mouse.up();
    const orientation=await pose(page);
    await paint(page,"yellow");
    assert.deepEqual(await pose(page),orientation);
    await page.locator('[data-view="13"]').click();
    const on=await pixels(page,0);
    await page.locator("#lights").click();
    assert.ok(changed(on,await pixels(page,0),8)>20,"Red tail-light emitters must switch in the rendered image");
    await page.locator("#turntable").press("Home");
    const off=await pixels(page);
    await page.locator("#lights").click();
    assert.ok(changed(off,await pixels(page),8)>15,"Front lamps must switch at the same angle");
    for(const angle of [88,-88]) {
      await page.evaluate(a=>orbit.select(325,a*2),angle);
      await pixels(page);
      assert.equal(Number(await page.locator("#turntable").getAttribute("data-elevation")),angle);
    }
    await page.locator('[data-view="0"]').click();
    const signatures=new Set();
    for(const color of colors) {
      await paint(page,color);
      for(const wheel of ["stock","cross"]) {
        await page.selectOption("#wheel-style",wheel);
        for(const light of [true,false]) {
          if((await page.locator("#lights").getAttribute("aria-pressed")==="true")!==light) await page.locator("#lights").click();
          const rgb=await pixels(page);
          let hash=2166136261;
          for(const value of rgb) hash=Math.imul(hash^value,16777619);
          signatures.add(hash);
        }
      }
    }
    assert.equal(signatures.size,28);
    await page.reload({waitUntil:"domcontentloaded"});await waitLive(page);
    assert.deepEqual(await page.evaluate(()=>[orbit.paint,orbit.wheel,orbit.lights]),["matte","cross",false]);
    assert.ok(!requests.some(u=>photoPack.test(u)),"Native mode requested photographs for projection");
    if(offline) assert.ok(!requests.some(u=>/^https?:/.test(u)),"Offline view requested the network");
    assert.deepEqual(errors,[]);
    console.log("Verified native pixels at "+base[0]+" px, both wheels, physical lights, 28 looks, drag, reversal, pitch limits and persistence.");
  } finally {await ctx.close();}
}

async function testRecovery(browser) {
  const ctx=await browser.newContext({offline});
  try {
    const page=await ctx.newPage();
    const {errors}=await setup(page,true);
    await page.selectOption("#wheel-style","cross");
    await paint(page,"purple");
    await page.evaluate(()=>{orbit.select(312,19);window.loss=orbit.live.renderer.getContext().getExtension("WEBGL_lose_context");loss.loseContext();});
    await page.waitForFunction(()=>orbit.mode==="photos" && orbit.table.dataset.orbitDetail==="true" &&
      ["mesh","tiles"].includes(orbit.table.dataset.surface),null,{timeout:90000});
    assert.deepEqual(await pose(page),[312,19]);
    await page.locator("#lights").click();
    await page.evaluate(()=>loss.restoreContext());await waitLive(page);
    assert.deepEqual(await page.evaluate(()=>[orbit.angle,orbit.tilt,orbit.paint,orbit.wheel,orbit.lights]),[312,19,"purple","cross",false]);
    assert.ok((await pixels(page)).some(v=>v>75));
    assert.deepEqual(errors,[]);
    console.log("Context loss and recovery preserved the view and the look selected during fallback.");
  } finally {await ctx.close();}
}

async function testTouch(browser) {
  const ctx=await browser.newContext({viewport:{width:844,height:390},deviceScaleFactor:2,hasTouch:true,isMobile:true,offline});
  try {
    const page=await ctx.newPage();
    await setup(page,false);
    const table=page.locator("#turntable");
    await table.scrollIntoViewIfNeeded();
    const box=await table.boundingBox(),x=box.x+box.width*.45,y=box.y+box.height*.65;
    await page.evaluate(()=>{
      const vehicle=orbit.live,draw=vehicle.draw.bind(vehicle);
      window.gestureFrames=[];
      vehicle.draw=(angle,tilt)=>{
        draw(angle,tilt);
        if(orbit.drag) window.gestureFrames.push([performance.now(),angle,tilt,vehicle.canvas.width]);
      };
    });
    const cdp=await ctx.newCDPSession(page);
    const touch=(type,points)=>cdp.send("Input.dispatchTouchEvent",{type,touchPoints:points});
    await touch("touchStart",[{x,y}]);
    for(let i=0;i<38;i++) {
      const dx=i<22?i*2:42-(i-21)*3;
      await touch("touchMove",[{x:x+dx,y:y-i*.55}]);
    }
    const held=await pixels(page);
    await touch("touchEnd",[]);
    const frames=await page.evaluate(()=>window.gestureFrames);
    assert.ok(new Set(frames.map(f=>f[1])).size>=18,"Too few actual touch poses");
    assert.equal(new Set(frames.map(f=>f[3])).size,1);
    assert.ok(frames.some(f=>f[1]>300) && frames.some(f=>f[1]>1 && f[1]<100));
    assert.ok(frames.at(-1)[2]>5 && held.filter(v=>v>40).length>800);
    const intervals=frames.slice(1).map((f,i)=>f[0]-frames[i][0]).sort((a,b)=>a-b);
    console.log("Touch drag drew "+frames.length+" frames, "+frames[0][3]+" px across, median observed interval "+
      intervals[Math.floor(intervals.length/2)].toFixed(1)+" ms.");
  } finally {await ctx.close();}
}

(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.P7_CHROMIUM,args:["--no-proxy-server","--enable-unsafe-swiftshader"]});
  try {
    await testVehicle(browser);
    if(!process.env.P7_URL || offline) {
      await testRecovery(browser);
      await testTouch(browser);
    }
  } finally {await browser.close();}
})().catch(e=>{console.error(e);process.exitCode=1;});
