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
    this.tilt = 0;
    this.level = Math.atan2(.35,15.35)*180/Math.PI;
    this.look = "";
    this.frameRequest = 0;
    this.posterRequest = 0;
    this.lookVersion = 0;
    this.smallImages = new Map();
    this.afterDrag = [];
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
      const next = {ArrowRight:[this.angle+10,this.tilt], ArrowLeft:[this.angle-10,this.tilt],
        ArrowUp:[this.angle,this.tilt+10], ArrowDown:[this.angle,this.tilt-10], Home:[0,0], End:[350,0]}[e.key];
      if (next === undefined) return;
      e.preventDefault();
      this.select(...next);
    });
    table.addEventListener("pointerdown", e => {
      if (!e.isPrimary || e.button !== 0) return;
      this.drag = {id:e.pointerId, x:e.clientX, y:e.clientY,
        yawStep:380/Math.max(342,table.clientWidth), tiltStep:150/Math.max(200,table.clientHeight)};
      table.setPointerCapture(e.pointerId);
      if (this.atlasLook !== this.look && !this.loading) this.loadLook(this.look,++this.lookVersion);
    });
    const track = e => {
      const d=this.drag;
      if (d?.id !== e.pointerId) return;
      this.move(this.angle+(e.clientX-d.x)*d.yawStep,this.tilt-(e.clientY-d.y)*d.tiltStep);
      d.x=e.clientX; d.y=e.clientY;
    };
    table.addEventListener("pointermove",track);
    const end = e => {
      if (this.drag?.id !== e.pointerId) return;
      if (e.type === "pointerup") track(e);
      this.drag = null;
      this.settle();
      const upgrades=this.afterDrag.splice(0);
      if (upgrades.length) requestAnimationFrame(()=>upgrades.forEach(apply=>apply()));
    };
    for (const event of ["pointerup","pointercancel","lostpointercapture"]) table.addEventListener(event,end);
  }
  async startRenderer() {
    try {
      const gl = P7OrbitRenderer.context(this.canvas);
      this.mesh = this.mesh || P7OrbitResources.mesh();
      this.meshData = await this.mesh;
      this.camera = new P7OrbitCamera(this.meshData.rig);
      this.level = this.camera.level;
      if (!gl) {this.schedule(); return;}
      const gpu = new P7OrbitRenderer(this.canvas, this.meshData, gl);
      gpu.resize(this.table.clientWidth, this.table.clientHeight);
      if (this.atlas) {
        gpu.texture(this.atlas);
        if (this.elevated) gpu.texture(this.elevated,true);
        gpu.draw(this.angle,this.tilt);
      }
      this.gpu = gpu;
      this.software = null;
      this.dense = null;
      this.schedule();
    } catch {
      // Keep the decoded views available if the mesh or WebGL is unavailable.
      this.gpu = null;
      this.schedule();
    }
  }
  move(degrees,tilt=this.tilt) {
    const next = ((degrees % 360) + 360) % 360;
    const height = Math.max(-88-this.level,Math.min(88-this.level,tilt));
    if (this.angle === next && this.tilt === height) return;
    this.angle = next;
    this.tilt = Math.abs(height)<.0001 ? 0 : height;
    this.posterRequest++;
    this.schedule();
  }
  select(degrees,tilt=0) {
    this.move(degrees,tilt);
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
    this.afterDrag.length = 0;
    this.still = "";
    this.posterRequest++;
    this.ready(false);
    this.loadLook(look,++this.lookVersion);
    this.settle();
  }
  ready(loaded) {
    this.table.dataset.orbitReady = String(loaded);
    this.table.setAttribute("aria-busy",String(!loaded));
    this.hint.textContent = loaded ? "左右旋转，上下俯仰" : "正在载入环视";
  }
  async compact(look,size,version) {
    const key=look+"-"+size;
    if (this.smallImages.has(key)) return this.smallImages.get(key);
    const img=await this.readImage(look,size,"high",version);
    if (version===this.lookVersion) {
      this.smallImages.set(key,img);
      if (this.smallImages.size>6) this.smallImages.delete(this.smallImages.keys().next().value);
    }
    return img;
  }
  async loadLook(look, version) {
    this.loading = true;
    try {
      const extra=this.compact(look,"elev-small",version).catch(()=>null);
      const small=await this.compact(look,"small",version);
      if (version !== this.lookVersion) return;
      this.useAtlas(small);
      const raised=await extra;
      if (version !== this.lookVersion) return;
      if (raised) this.useElevated(raised);
      await this.rendererReady;
      if (version !== this.lookVersion) return;
      const horizon=this.readImage(look,"detail","low",version).then(img=>
        this.whenStill(version,()=>this.useAtlas(img)));
      const elevation=this.readImage(look,"elev-detail","low",version).then(img=>
        this.whenStill(version,()=>this.useElevated(img)));
      await Promise.all([horizon,elevation,this.gpu ? null : this.loadDense(look,version)]);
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
          if (!this.tilt) this.drawTile(dense, this.angle, true);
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
    if (this.atlasLook !== this.look) {
      this.dense=null;
      this.elevated=null;
      if (this.gpu) this.gpu.hasElevations=false;
      this.software?.views.clear();
    }
    this.atlas = img;
    this.atlasLook = this.look;
    if (this.gpu) {
      this.gpu.texture(img);
      if (!this.drag) this.gpu.draw(this.angle,this.tilt);
    }
    this.ready(true);
    this.schedule();
  }
  useElevated(img) {
    this.elevated=img;
    if (this.gpu) this.gpu.texture(img,true);
    this.schedule();
  }
  whenStill(version, work) {
    if (version !== this.lookVersion) return;
    if (this.drag) this.afterDrag.push(()=>this.whenStill(version,work));
    else work();
  }
  posterURL(slot) {
    return P7OrbitResources.url(this.folder + String(slot).padStart(2,"0") + ".webp");
  }
  settle() {
    this.schedule();
    if (this.tilt) return;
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
    this.blit(source,columns,dense?15:6,index%columns,Math.floor(index/columns));
    return index*step;
  }
  blit(source,columns,rows,x,y) {
    const width = source.width/columns, height = source.height/rows;
    if (this.tiles.width !== width || this.tiles.height !== height) {
      this.tiles.width = width;
      this.tiles.height = height;
    }
    // Use CPU-backed blits in the software path; uploading the entire sheet stalls small GPUs.
    const ctx = this.tiles.getContext("2d",{willReadFrequently:true});
    ctx.clearRect(0,0,width,height);
    ctx.drawImage(source,x*width,y*height,width,height,0,0,width,height);
  }
  draw() {
    const slot = Math.round(this.angle/10) % 36;
    const close = !this.tilt && Math.abs(this.angle/10-Math.round(this.angle/10)) < .0001;
    const exact = !this.tilt && (close || this.atlasLook!==this.look) && this.still === this.posterURL(slot);
    let surface = "still", displayed = this.angle;
    if (this.atlas && (!exact || this.drag)) {
      if (this.gpu) {
        this.gpu.draw(this.angle,this.tilt);
        surface = "mesh";
      } else if (this.tilt && this.meshData) {
        this.software ||= new P7SoftwareOrbit(this.meshData);
        this.software.draw(this.tiles,this.angle,this.tilt,this.atlas,this.elevated);
        surface = "tiles";
      } else if (this.tilt && this.elevated) {
        this.camera ||= new P7OrbitCamera();
        const {sources,weights}=this.camera.view(this.angle,this.tilt,true);
        const s=sources[weights.indexOf(Math.max(...weights))];
        this.blit(s.raised?this.elevated:this.atlas,6,s.rows,s.x,s.y);
        surface = "tiles";
      } else {
        displayed = this.drawTile(this.dense || this.atlas,this.angle,!!this.dense);
        surface = "tiles";
      }
    }
    this.table.dataset.surface = surface;
    this.table.dataset.elevation = (this.level+this.tilt).toFixed(2);
    const value = String(Math.min(359.99, Math.round(displayed*100)/100));
    const preset = this.presets.find(b => close && Number(b.dataset.view)===slot);
    const description = (preset ? preset.textContent+"视角，" : "") + "方位 "+Math.round(displayed)%360+" 度，俯仰 "+Math.round(this.level+this.tilt)+" 度";
    this.table.setAttribute("aria-valuenow",value);
    this.table.setAttribute("aria-valuetext",description);
    for (const b of this.presets) {
      const active = String(b===preset);
      if (b.getAttribute("aria-pressed")!==active) b.setAttribute("aria-pressed",active);
    }
    this.poster.alt = this.name + "小鹏 P7，" + description + "，位置灯" + (this.lights ? "点亮" : "关闭");
  }
}
