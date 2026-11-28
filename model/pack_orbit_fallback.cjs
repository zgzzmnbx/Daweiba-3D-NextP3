// Bake the 2° level ring with the viewer's own mesh, camera and native Blender photographs.
const fs=require("node:fs");
const path=require("node:path");
const {pathToFileURL}=require("node:url");
const {chromium}=require(process.env.P7_PLAYWRIGHT||"playwright-core");

async function main() {
  const root=path.resolve(process.argv[2]||path.join(__dirname,"../cockpit"));
  const paints=process.argv.slice(3);
  const browser=await chromium.launch({headless:true,executablePath:process.env.P7_CHROMIUM||undefined});
  try {
    const page=await browser.newPage();
    // Keep the baking page independent of the dashboard and its own background requests.
    const address=pathToFileURL(path.join(root,"orbit.js")).href;
    await page.goto(address);
    await page.setContent('<img id="car" src="assets/orbit/green/on/00.webp">');
    for(const name of ["orbit-camera.js","orbit-renderer.js"]) await page.addScriptTag({path:path.join(root,name)});
    await page.evaluate(async()=>{
      const canvas=document.createElement("canvas");
      canvas.width=1120;canvas.height=510;
      const gl=canvas.getContext("webgl",{alpha:true,antialias:true,depth:true});
      const renderer=new P7OrbitRenderer(canvas,await P7OrbitResources.mesh(),gl);
      gl.viewport(0,0,1120,510);
      const flat=document.createElement("canvas"),crop=document.createElement("canvas");
      flat.width=1120;flat.height=510;
      const ctx=flat.getContext("2d",{willReadFrequently:true}),cut=crop.getContext("2d");
      window.loadBake=async look=>{
        const photos=new P7OrbitPhotos();
        for(const part of ["base","detail"]) await photos.decode(await P7OrbitResources.frames(look+"-"+part,"auto"),()=>true);
        renderer.setPhotos(photos);
      };
      window.bakeRange=([first,last])=>{
        const records=[];
        for(let slot=first;slot<last;slot++) {
          if(slot%5===0) continue; // The 10° bearings already have original Cycles photographs.
          renderer.draw(slot*2);
          ctx.clearRect(0,0,1120,510);
          ctx.drawImage(canvas,0,0);
          const bytes=ctx.getImageData(0,0,1120,510).data;
          let l=1120,t=510,r=0,b=0;
          for(let y=0,n=3;y<510;y++) for(let x=0;x<1120;x++,n+=4) if(bytes[n]>3) {
            l=Math.min(l,x);t=Math.min(t,y);r=Math.max(r,x);b=Math.max(b,y);
          }
          if(r-l<100 || b-t<40) throw Error("Empty rendered pose "+slot);
          l=Math.max(0,l-3);t=Math.max(0,t-3);
          crop.width=Math.min(1120,r+4)-l;crop.height=Math.min(510,b+4)-t;
          cut.drawImage(flat,-l,-t);
          records.push([slot,l,t,crop.toDataURL("image/webp",.94).split(",")[1]]);
        }
        return records;
      };
    });
    for(const paint of paints.length?paints:["green","silver","purple","blue","yellow","graphite","matte"]) {
      for(const state of ["on","off"]) {
        const look=paint+"-"+state, key=look+"-dense";
        await page.evaluate(k=>window.loadBake(k),look);
        const rows=[];
        for(let i=0;i<180;i+=10) rows.push(...await page.evaluate(range=>window.bakeRange(range),[i,i+10]));
        if(rows.length!==144) throw Error("Incomplete 2° sequence");
        const file=path.join(root,"assets/orbit-hd",key+".js");
        fs.writeFileSync(file+".part",'P7OrbitAsset("hd-'+key+'",'+JSON.stringify(rows)+');\n');
        fs.renameSync(file+".part",file);
        console.log(look,rows.length,"native intermediate views",fs.statSync(file).size);
      }
    }
  } finally {await browser.close();}
}
main().catch(error=>{console.error(error);process.exitCode=1;});
