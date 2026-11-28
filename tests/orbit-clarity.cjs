// Compare texture detail on the body at the same camera angle while the pointer is still down.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const {chromium} = require(process.env.P7_PLAYWRIGHT || "playwright-core");
const root = path.resolve(process.env.P7_SITE_DIR || path.join(__dirname, "../cockpit"));

async function run(browser, software) {
  const context = await browser.newContext({viewport:{width:1333,height:1073},deviceScaleFactor:1.5});
  try {
    const page=await context.newPage();
    await page.addInitScript(noGL=>{
      const get=HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext=function(kind,...args) {
        return kind==="webgl2" || (noGL && kind.includes("webgl")) ? null : get.call(this,kind,...args);
      };
    },software);
    let unlock;
    const detailGate=new Promise(resolve=>{unlock=resolve;});
    await page.route("http://p7.test/**",async route=>{
      const name=new URL(route.request().url()).pathname.slice(1)||"index.html";
      if (name.includes("-detail.") || name.includes("-dense.")) await detailGate;
      const types={".html":"text/html",".js":"text/javascript",".css":"text/css",".webp":"image/webp",".woff2":"font/woff2"};
      const file=name.startsWith("fixtures/") ? path.join(__dirname,name) : path.join(root,name);
      return fs.existsSync(file) ? route.fulfill({path:file,contentType:types[path.extname(file)]}) : route.fulfill({status:404});
    });
    await page.goto("http://p7.test/",{waitUntil:"domcontentloaded"});
    const table=page.locator("#turntable");
    await page.waitForFunction(()=>orbit.table.dataset.orbitReady==="true" && !!orbit.meshData);
    const box=await table.boundingBox(), x=box.x+box.width*.58, y=box.y+box.height*.55;
    const shift=degrees=>degrees*Math.max(342,box.width)/380;
    async function capture(reference) {
      if(software && typeof reference==="string") await page.waitForFunction(()=>{
        if(!orbit.tilt && orbit.dense?.at(orbit.angle,orbit.photos)) return true;
        const frame=orbit.software?.finished;
        return frame && frame.angle===orbit.angle && frame.tilt===orbit.tilt && frame.photos===orbit.photos;
      });
      return page.evaluate(async reference=>{
        const ref=new Image();
        ref.src=typeof reference==="number" ? orbit.posterURL(reference) : "/fixtures/"+reference;
        try {await ref.decode();} catch(error) {throw new Error("Could not decode reference "+ref.src+": "+error.message);}
        orbit.draw();
        const active=orbit.table.dataset.surface;
        const visible=active==="still"?orbit.poster:active==="mesh"?orbit.canvas:orbit.tiles;
        const c=document.createElement("canvas");
        c.width=1120;c.height=510;
        const ctx=c.getContext("2d",{willReadFrequently:true});
        function pixels(im) {
          ctx.fillStyle="#22232a";ctx.fillRect(0,0,c.width,c.height);
          ctx.drawImage(im,0,0,c.width,c.height);
          return ctx.getImageData(0,0,c.width,c.height).data;
        }
        const a=pixels(ref),b=pixels(visible),stride=c.width*4;
        let energy=0,retained=0,matched=0,total=0;
        // Ignore the silhouette and contact shadow. Correlate the native one-pixel
        // high-frequency signal inside the car so noise or an oversharpened outline cannot pass.
        function detail(im,i) {return im[i]*4-im[i-4]-im[i+4]-im[i-stride]-im[i+stride];}
        for(let by=146;by<376;by+=12)for(let bx=154;bx<966;bx+=12) {
          let native=0,observed=0;
          for(let y=by;y<by+12;y++)for(let x=bx;x<bx+12;x++) {
            const i=(y*c.width+x)*4+1;
            if(a[i]<45 || a[i]>229)continue;
            const expected=detail(a,i),actual=detail(b,i);
            native+=expected*expected;observed+=actual*actual;
            if(Math.abs(expected)<12)continue;
            retained+=expected*actual;energy+=expected*expected;
          }
          // At an intermediate viewpoint reflections change slightly. Compare fine edges in
          // each corresponding 12 px patch as well as the exact-position correlation above.
          if(native>900) {matched+=Math.sqrt(Math.min(native,observed));total+=Math.sqrt(native);}
        }
        return {score:retained/energy,edges:matched/total,angle:orbit.angle,pitch:orbit.level+orbit.tilt,
          width:visible.naturalWidth||visible.width,surface:active};
      },reference);
    }
    await page.mouse.move(x,y);await page.mouse.down();
    await page.mouse.move(x+shift(-30),y,{steps:12});
    await page.waitForFunction(()=>Math.abs(orbit.angle-330)<.2);
    const cold=await capture(33);
    await page.mouse.move(x+shift(-40),y,{steps:5});
    await page.waitForFunction(()=>Math.abs(orbit.angle-320)<.2);
    unlock();
    await page.waitForFunction(()=>!orbit.loading);
    const warm=await capture(32);
    await page.mouse.move(x+shift(-36),y,{steps:5});
    await page.waitForFunction(()=>Math.abs(orbit.angle-324)<.15);
    const middle=await capture("green-324-level.webp");
    const level=await page.evaluate(()=>orbit.level);
    await page.mouse.move(x+shift(-36),y-(16-level)*Math.max(200,box.height)/150,{steps:8});
    await page.waitForFunction(()=>Math.abs(orbit.level+orbit.tilt-16)<.15);
    const raised=await capture("green-324-16.webp");
    if(process.env.P7_CAPTURE_DIR) await page.screenshot({path:path.join(process.env.P7_CAPTURE_DIR,software?"software-held.png":"gpu-held.png")});
    await page.mouse.up();
    console.log(software?"Software":"WebGL",JSON.stringify({cold,warm,middle,raised}));
    for (const result of [cold,warm]) assert.ok(result.score>.62,
      "Fine body detail during drag fell to "+(100*result.score).toFixed(1)+"% of the native frame");
    for(const frame of [middle,raised]) assert.ok(frame.width>=1000 && frame.edges>.50,
      "Intermediate pose lost fine edges against an independently rendered Blender view: "+JSON.stringify(frame));
  } finally {await context.close();}
}

(async()=>{
  const browser=await chromium.launch({headless:true,executablePath:process.env.P7_CHROMIUM||undefined,args:["--no-proxy-server"]});
  try {
    const failures=[];
    for (const sw of [false,true]) try {await run(browser,sw);} catch(e) {failures.push(e);}
    if(failures.length) throw new AggregateError(failures,"Interactive clarity");
  } finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
