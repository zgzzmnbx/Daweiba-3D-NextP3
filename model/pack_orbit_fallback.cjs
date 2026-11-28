// Generate the 2-degree software-rendering fallback with the same camera and mesh as the viewer.
// Requires playwright-core and Chromium; neither is included in the shipped cockpit.
const fs = require("node:fs");
const path = require("node:path");
const {pathToFileURL} = require("node:url");
const {chromium} = require(process.env.P7_PLAYWRIGHT || "playwright-core");

async function main() {
  const root = path.resolve(process.argv[2] || path.join(__dirname, "../cockpit"));
  const browser = await chromium.launch({headless:true, executablePath:process.env.P7_CHROMIUM || undefined});
  try {
    const page = await browser.newPage();
    await page.goto(pathToFileURL(path.join(root, "index.html")).href);
    await page.evaluate(async () => {
      const canvas = document.createElement("canvas");
      const gl = canvas.getContext("webgl",{alpha:true,antialias:true,depth:true});
      const renderer = new P7OrbitRenderer(canvas, await P7OrbitResources.mesh(), gl);
      canvas.width = 336;
      canvas.height = 153;
      renderer.gl.viewport(0,0,336,153);
      window.bakeOrbit = async look => {
        const atlas = await P7OrbitResources.image(look+"-detail","high");
        renderer.texture(atlas);
        const sheet = document.createElement("canvas");
        sheet.width = 12*canvas.width;
        sheet.height = 15*canvas.height;
        const ctx = sheet.getContext("2d");
        for (let i=0; i<180; i++) {
          renderer.draw(i*2);
          ctx.drawImage(canvas,(i%12)*canvas.width,Math.floor(i/12)*canvas.height);
        }
        return sheet.toDataURL("image/webp",.78).split(",")[1];
      };
    });
    for (const color of ["green","silver","graphite","purple","blue","yellow","matte"]) {
      for (const lights of ["on","off"]) {
        const look = color+"-"+lights;
        const data = Buffer.from(await page.evaluate(k=>window.bakeOrbit(k), look),"base64");
        fs.writeFileSync(path.join(root,"assets/turntable",look+"-dense.webp"),data);
        console.log(look,data.length);
      }
    }
  } finally { await browser.close(); }
}
main().catch(error=>{console.error(error);process.exitCode=1;});
