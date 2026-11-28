"use strict";

class P7Turntable {
  constructor(table, feedback) {
    this.table = table;
    this.feedback = feedback;
    this.poster = table.querySelector("img");
    this.canvas = table.querySelector(".orbit-mesh");
    this.tiles = table.querySelector(".orbit-tiles");
    this.presets = [...document.querySelectorAll("[data-view]")];
    this.hint = document.querySelector(".drag-hint span");
    this.angle = new URLSearchParams(location.search).get("view") === "rear" ? 130 : 0;
    this.look = "";
    this.frameRequest = 0;
    this.posterRequest = 0;
    this.lookVersion = 0;
    this.smallImages = new Map();
    this.rendererReady = this.startRenderer();
    this.canvas.addEventListener("webglcontextlost", e => {
      e.preventDefault();
      this.gpu = null;
      if (this.look) this.loadDense(this.look, this.lookVersion);
      this.schedule();
    });
    this.canvas.addEventListener("webglcontextrestored", () => {
      this.rendererReady = this.startRenderer();
      if (this.look) this.loadLook(this.look,++this.lookVersion);
    });
    const resize = () => {
      this.gpu?.resize(table.clientWidth, table.clientHeight);
      this.schedule();
    };
    if (window.ResizeObserver) new ResizeObserver(resize).observe(table);
    else window.addEventListener("resize", resize);
    this.presets.forEach(button => button.addEventListener("click", () => this.select(Number(button.dataset.view)*10)));
    table.addEventListener("keydown", e => {
      const next = {ArrowRight:this.angle+10, ArrowLeft:this.angle-10, ArrowUp:this.angle+10,
        ArrowDown:this.angle-10, Home:0, End:350}[e.key];
      if (next === undefined) return;
      e.preventDefault();
      this.select(next);
    });
    table.addEventListener("pointerdown", e => {
      if (!e.isPrimary || e.button !== 0) return;
      this.drag = {id:e.pointerId, x:e.clientX, start:this.angle, degrees:380/Math.max(342, table.clientWidth)};
      table.setPointerCapture(e.pointerId);
      if (this.atlasLook !== this.look && !this.loading) this.loadLook(this.look,++this.lookVersion);
    });
    table.addEventListener("pointermove", e => {
      if (this.drag?.id !== e.pointerId) return;
      this.move(this.drag.start + (e.clientX-this.drag.x)*this.drag.degrees);
    });
    const end = e => {
      if (this.drag?.id !== e.pointerId) return;
      if (e.type === "pointerup") this.move(this.drag.start + (e.clientX-this.drag.x)*this.drag.degrees);
      this.drag = null;
      this.settle();
      const upgrade = this.afterDrag;
      this.afterDrag = null;
      if (upgrade) requestAnimationFrame(upgrade);
    };
    for (const event of ["pointerup","pointercancel","lostpointercapture"]) table.addEventListener(event,end);
  }
  async startRenderer() {
    try {
      const gl = P7OrbitRenderer.context(this.canvas);
      if (!gl) return;
      this.mesh = this.mesh || P7OrbitResources.mesh();
      const gpu = new P7OrbitRenderer(this.canvas, await this.mesh, gl);
      gpu.resize(this.table.clientWidth, this.table.clientHeight);
      if (this.atlas) {
        gpu.texture(this.atlas);
        gpu.draw(this.angle);
      }
      this.gpu = gpu;
      this.dense = null;
      this.schedule();
    } catch {
      // Canvas 2D can still draw any direction from the decoded sheet.
      this.gpu = null;
    }
  }
  move(degrees) {
    const next = ((degrees % 360) + 360) % 360;
    if (this.angle === next) return;
    this.angle = next;
    this.posterRequest++;
    this.schedule();
  }
  select(degrees) {
    this.move(degrees);
    this.settle();
  }
  schedule() {
    if (this.frameRequest) return;
    this.frameRequest = requestAnimationFrame(() => {
      this.frameRequest = 0;
      this.draw();
    });
  }
  setLook(paint, lights, name) {
    const look = paint + "-" + (lights ? "on" : "off");
    if (look === this.look) return;
    this.look = look;
    this.name = name;
    this.lights = lights;
    this.folder = "assets/orbit/" + (paint === "silver" ? "" : paint+"/") + (lights ? "on/" : "off/");
    this.afterDrag = null;
    this.still = "";
    this.posterRequest++;
    this.ready(false);
    this.loadLook(look,++this.lookVersion);
    this.settle();
  }
  ready(loaded) {
    this.table.dataset.orbitReady = String(loaded);
    this.table.setAttribute("aria-busy",String(!loaded));
    this.hint.textContent = loaded ? "拖动环视" : "正在载入环视";
  }
  async loadLook(look, version) {
    this.loading = true;
    try {
      let small = this.smallImages.get(look);
      if (!small) {
        small = await this.readImage(look, "small", "high", version);
        if (version !== this.lookVersion) return;
        this.smallImages.set(look,small);
        if (this.smallImages.size > 3) this.smallImages.delete(this.smallImages.keys().next().value);
      }
      this.useAtlas(small);
      await this.rendererReady;
      if (version !== this.lookVersion) return;
      if (this.gpu) {
        const detail = await this.readImage(look, "detail", "low", version);
        this.whenStill(version, () => this.useAtlas(detail));
      } else {
        await this.loadDense(look,version);
      }
    } catch {
      if (version === this.lookVersion && this.atlasLook !== look) {
        this.loading = false;
        this.hint.textContent = "拖动重试环视";
        this.settle();
      }
    } finally {
      if (version === this.lookVersion) this.loading = false;
    }
  }
  async loadDense(look, version) {
    try {
      const dense = await this.readImage(look, "dense", "low", version);
      this.whenStill(version, () => {
        if (!this.gpu) {
          this.drawTile(dense, this.angle, true);
          this.dense = dense;
          this.schedule();
        }
      });
    } catch { /* The compact sheet covers the full circle on its own. */ }
  }
  async readImage(look, size, priority, version) {
    for (let attempt=0; attempt<3; attempt++) {
      if (version !== this.lookVersion) throw new Error("Appearance changed");
      try {
        if (size !== "dense") return await P7OrbitResources.image(look+"-"+size, priority);
        const img = new Image();
        img.fetchPriority = priority;
        img.src = P7OrbitResources.url("assets/turntable/"+look+"-dense.webp");
        await img.decode();
        return img;
      }
      catch (error) {
        if (attempt === 2) throw error;
        await new Promise(resolve => setTimeout(resolve, 250*(attempt+1)));
      }
    }
  }
  useAtlas(img) {
    if (this.atlasLook !== this.look) this.dense = null;
    this.atlas = img;
    this.atlasLook = this.look;
    if (this.gpu) {
      this.gpu.texture(img);
      if (!this.drag) this.gpu.draw(this.angle);
    }
    this.ready(true);
    this.schedule();
  }
  whenStill(version, work) {
    if (version !== this.lookVersion) return;
    if (this.drag) this.afterDrag = () => this.whenStill(version,work);
    else work();
  }
  posterURL(slot) {
    return P7OrbitResources.url(this.folder + String(slot).padStart(2,"0") + ".webp");
  }
  settle() {
    this.schedule();
    const slot = Math.round(this.angle/10) % 36;
    const distance = Math.abs(this.angle-slot*10);
    if ((Math.min(distance,360-distance) > .001) && (this.atlasLook === this.look || this.loading)) return;
    const url = this.posterURL(slot);
    const request = ++this.posterRequest;
    if (this.still === url) return;
    const load = async () => {
      for (let i=0; i<3 && request===this.posterRequest; i++) {
        try {
          const img = new Image();
          img.src = url;
          await img.decode();
          if (request !== this.posterRequest) return;
          this.poster.src = url;
          this.still = url;
          this.schedule();
          return;
        } catch {
          if (i<2) await new Promise(resolve=>setTimeout(resolve,350*(i+1)));
        }
      }
      if (request===this.posterRequest && !this.atlas) this.feedback("当前视角图像未能载入");
    };
    load();
  }
  drawTile(source, angle, dense) {
    const columns = dense ? 12 : 6;
    const step = dense ? 2 : 10;
    const index = Math.round(angle/step) % (360/step);
    const width = source.width/columns, height = source.height/(dense ? 15 : 6);
    if (this.tiles.width !== width) {
      this.tiles.width = width;
      this.tiles.height = height;
    }
    // Use CPU-backed blits in the software path; uploading the entire sheet stalls small GPUs.
    const ctx = this.tiles.getContext("2d",{willReadFrequently:true});
    ctx.clearRect(0,0,width,height);
    ctx.drawImage(source,(index%columns)*width,Math.floor(index/columns)*height,width,height,0,0,width,height);
    return index*step;
  }
  draw() {
    const slot = Math.round(this.angle/10) % 36;
    const close = Math.abs(this.angle/10-Math.round(this.angle/10)) < .0001;
    const exact = (close || this.atlasLook!==this.look) && this.still === this.posterURL(slot);
    let surface = "still", displayed = this.angle;
    if (this.atlas && (!exact || this.drag)) {
      if (this.gpu) {
        this.gpu.draw(this.angle);
        surface = "mesh";
      } else {
        displayed = this.drawTile(this.dense || this.atlas,this.angle,!!this.dense);
        surface = "tiles";
      }
    }
    this.table.dataset.surface = surface;
    const value = String(Math.min(359.99, Math.round(displayed*100)/100));
    const preset = this.presets.find(b => close && Number(b.dataset.view)===slot);
    const description = (preset ? preset.textContent+"视角，" : "") + Math.round(displayed)%360 + " 度";
    this.table.setAttribute("aria-valuenow",value);
    this.table.setAttribute("aria-valuetext",description);
    for (const b of this.presets) {
      const active = String(b===preset);
      if (b.getAttribute("aria-pressed")!==active) b.setAttribute("aria-pressed",active);
    }
    this.poster.alt = this.name + "小鹏 P7，" + description + "，位置灯" + (this.lights ? "点亮" : "关闭");
  }
}
