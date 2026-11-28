// Exercise the visible wheel control and inspect the pixels delivered by the orbit renderer.
const assert = require("node:assert/strict");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require(process.env.P7_PLAYWRIGHT || "playwright-core");
const root = path.resolve(process.env.P7_SITE_DIR || path.join(__dirname,"../cockpit"));
const url = process.env.P7_URL || pathToFileURL(path.join(root,"index.html")).href;
const storage = "xpeng-e29.cockpit.1";

async function run(browser, software) {
  const context = await browser.newContext({viewport:software?{width:390,height:844}:{width:1440,height:900},hasTouch:software});
  const page = await context.newPage();
  try {
    await page.addInitScript(noGL=>{
      const original=HTMLCanvasElement.prototype.getContext;
      HTMLCanvasElement.prototype.getContext=function(kind,...args) {
        return kind==="webgl2" || (noGL && kind.includes("webgl")) ? null : original.call(this,kind,...args);
      };
    },software);
    await page.goto(url,{waitUntil:"domcontentloaded"});
    const picker=page.getByRole("combobox",{name:"轮毂样式"});
    assert.equal(await picker.count(),1,"The vehicle appearance panel needs a wheel selector");
    assert.deepEqual(await picker.locator("option").allTextContents(),["原款轮毂","白色十字"]);
    async function ready(look) {
      await page.waitForFunction(([look,sw])=>orbit.look===look && !orbit.loading &&
        orbit.table.dataset.orbitDetail==="true" && orbit.meshWheel===orbit.wheel &&
        (sw?!!orbit.dense:!!orbit.gpu),[look,software],{timeout:120000});
    }
    async function sample(style,slot=4) {
      await picker.selectOption(style);
      await ready("green-on"+(style==="cross"?"-cross":""));
      return page.evaluate(slot=>{
        orbit.select(slot*10);orbit.draw();
        const frame=orbit.photos.frames.get("3:"+slot);
        const canvas=document.createElement("canvas");canvas.width=1120;canvas.height=510;
        const ctx=canvas.getContext("2d",{willReadFrequently:true});
        ctx.drawImage(frame.image,frame.left,frame.top);
        const pixels=ctx.getImageData(0,0,1120,510).data;
        const out=[];
        for(let y=0;y<510;y+=4) for(let x=0;x<1120;x+=4) {
          const i=(y*1120+x)*4;
          out.push((pixels[i]+pixels[i+1]+pixels[i+2])/3|0);
        }
        return out;
      },slot);
    }
    async function displayedPixels() {
      if(software) await page.waitForFunction(()=>{
        const frame=orbit.software?.finished;
        return frame && frame.angle===orbit.angle && frame.tilt===orbit.tilt &&
          frame.photos===orbit.photos && frame.revision===orbit.photos.revision;
      });
      return page.evaluate(()=>{
        orbit.draw();
        const source=orbit.table.dataset.surface==="mesh"?orbit.canvas:orbit.tiles;
        const canvas=document.createElement("canvas");canvas.width=240;canvas.height=109;
        const ctx=canvas.getContext("2d",{willReadFrequently:true});ctx.drawImage(source,0,0,240,109);
        const bytes=ctx.getImageData(0,0,240,109).data;
        return Array.from({length:240*109},(_,i)=>bytes[4*i+1]);
      });
    }
    assert.equal(await picker.inputValue(),"stock");
    const before=await sample("stock"), after=await sample("cross");
    let wheelChanges=0, glassChanges=0;
    for(let i=0;i<after.length;i++) {
      const y=Math.floor(i/280)*4;
      if(y>250 && after[i]-before[i]>45) wheelChanges++;
      if(y<180 && Math.abs(after[i]-before[i])>8) glassChanges++;
    }
    assert.ok(wheelChanges>120,"White blades must visibly replace the stock spokes: "+wheelChanges);
    assert.ok(glassChanges<20,"Changing wheels altered the roof or upper glass: "+glassChanges);
    assert.equal(await page.locator("#turntable").getAttribute("data-surface"),"tiles");
    await page.reload({waitUntil:"domcontentloaded"});
    assert.equal(await picker.inputValue(),"cross");
    await ready("green-on-cross");
    const table=page.locator("#turntable"),box=await table.boundingBox();
    await page.mouse.move(box.x+box.width*.52,box.y+box.height*.53);
    await page.mouse.down();
    await page.mouse.move(box.x+box.width*.63,box.y+box.height*.42,{steps:8});
    const pos=await page.evaluate(()=>[orbit.angle,orbit.tilt]);
    assert.ok(pos[0]>25 && pos[1]>8);
    await picker.selectOption("stock");
    await ready("green-on");
    const oldTilt=await displayedPixels();
    await picker.selectOption("cross");
    await ready("green-on-cross");
    const newTilt=await displayedPixels();
    assert.ok(newTilt.filter((v,i)=>v-oldTilt[i]>35).length>35,"Held tilted wheel stayed stock");
    await picker.selectOption("stock");
    await picker.selectOption("cross");
    await ready("green-on-cross");
    assert.deepEqual(await page.evaluate(()=>[orbit.angle,orbit.tilt]),pos);
    await page.mouse.up();
    await page.locator("#paint-picker summary").click();
    await page.locator("label:has(input[value=blue])").click();
    await ready("blue-on-cross");
    await page.locator("#lights").click();
    await ready("blue-off-cross");
    assert.deepEqual(await page.evaluate(()=>[orbit.angle,orbit.tilt]),pos);
    for(const view of ["前侧","侧面","后侧","正后"]) {
      await page.getByRole("button",{name:view,exact:true}).click();
      await page.waitForFunction(()=>orbit.table.dataset.surface==="tiles");
    }
    if(process.env.P7_ALL_WHEELS && software) {
      await page.getByRole("button",{name:"侧面",exact:true}).click();
      for(const paint of ["green","silver","graphite","purple","blue","yellow","matte"]) {
        await page.locator("#paint-picker summary").click();
        await page.locator('label:has(input[value='+paint+'])').click();
        for(const lights of [true,false]) {
          if((await page.locator("#lights").getAttribute("aria-pressed"))!==String(lights)) await page.locator("#lights").click();
          await ready(paint+"-"+(lights?"on-cross":"off-cross"));
          assert.deepEqual(await page.evaluate(()=>[orbit.angle,orbit.tilt,orbit.photos.frames.size]),[40,0,108]);
        }
      }
      console.log("All 14 paint/light combinations retained white wheels and the side view.");
    }
    await page.evaluate(key=>localStorage.setItem(key,JSON.stringify({paint:"blue",wheels:"unknown"})),storage);
    await page.reload({waitUntil:"domcontentloaded"});
    assert.equal(await picker.inputValue(),"stock");
    assert.equal(await page.locator("#paint-name").textContent(),"星芒蓝");
    console.log(software?"software / narrow":"WebGL",wheelChanges,"brighter wheel samples;",glassChanges,"upper-body differences");
  } finally {await context.close();}
}
(async()=>{
  const browser=await chromium.launch({executablePath:process.env.P7_CHROMIUM,headless:true,args:["--enable-unsafe-swiftshader","--allow-file-access-from-files"]});
  try {await run(browser,false); await run(browser,true);} finally {await browser.close();}
})().catch(error=>{console.error(error);process.exitCode=1;});
