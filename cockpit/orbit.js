"use strict";

class P7Turntable {
  constructor(table, feedback) {
    this.table=table;
    this.feedback=feedback;
    this.poster=table.querySelector("img");
    this.canvas=table.querySelector(".orbit-mesh");
    this.liveCanvas=table.querySelector(".orbit-live");
    this.tiles=table.querySelector(".orbit-tiles");
    this.presets=[...document.querySelectorAll("[data-view]")];
    this.hint=document.querySelector(".drag-hint span");
    this.angle=new URLSearchParams(location.search).get("view")==="rear" ? 130 : 0;
    this.tilt=0;
    this.level=Math.atan2(.35,15.35)*180/Math.PI;
    this.look="";
    this.wheel="stock";
    this.meshes=new Map();
    this.geometryRequest=0;
    this.lookVersion=0;
    this.posterRequest=0;
    this.frameRequest=0;
    this.mode="starting";
    this.primaryRequest=0;
    this.primaryReady=Promise.resolve().then(()=>this.startPrimary());
    this.liveCanvas.addEventListener("webglcontextlost",e=>{
      e.preventDefault();
      this.primaryRequest++;
      this.live?.dispose();
      this.live=null;
      this.enablePhotos();
    });
    this.liveCanvas.addEventListener("webglcontextrestored",()=>{
      this.primaryReady=this.startPrimary();
    });
    this.canvas.addEventListener("webglcontextlost",e=>{
      e.preventDefault();
      this.gpu=null;
      if(this.look && this.mode==="photos") this.loadDense(this.look,this.lookVersion);
      this.schedule();
    });
    this.canvas.addEventListener("webglcontextrestored",()=>{
      if(this.mode==="photos") this.rendererReady=this.startRenderer();
    });
    const resize=entries=>{
      const box=entries?.[0], physical=box?.devicePixelContentBoxSize?.[0];
      const dpr=window.devicePixelRatio||1;
      const cssWidth=box?.contentRect.width||0;
      const ratio=physical && cssWidth && Math.abs(physical.inlineSize-cssWidth*dpr)<=1
        ? physical.inlineSize/cssWidth : dpr;
      this.pixelRatio=ratio;
      this.live?.resize(table.clientWidth,table.clientHeight,ratio);
      if(this.mode==="photos") this.gpu?.resize(table.clientWidth,table.clientHeight);
      this.schedule();
    };
    if(window.ResizeObserver) {
      const observer=new ResizeObserver(resize);
      try {observer.observe(table,{box:"device-pixel-content-box"});} catch {observer.observe(table);}
    }
    window.addEventListener("resize",()=>resize());
    this.presets.forEach(b=>b.addEventListener("click",()=>this.select(Number(b.dataset.view)*10)));
    table.addEventListener("keydown",e=>{
      const next={ArrowRight:[this.angle+10,this.tilt],ArrowLeft:[this.angle-10,this.tilt],
        ArrowUp:[this.angle,this.tilt+10],ArrowDown:[this.angle,this.tilt-10],Home:[0,0],End:[350,0]}[e.key];
      if(!next) return;
      e.preventDefault();
      this.select(...next);
    });
    table.addEventListener("pointerdown",e=>{
      if(!e.isPrimary || e.button!==0) return;
      this.drag={id:e.pointerId,x:e.clientX,y:e.clientY,
        yawStep:380/Math.max(342,table.clientWidth),tiltStep:150/Math.max(200,table.clientHeight)};
      table.setPointerCapture(e.pointerId);
      if(this.mode!=="photos") return;
      if(!this.meshData) this.rendererReady=this.startRenderer();
      if(!this.loading && this.table.dataset.orbitDetail!=="true") this.loadLook(this.look,this.lookVersion);
      else if(this.meshData && !this.gpu && !this.dense && !this.denseRequest) this.loadDense(this.look,this.lookVersion);
    });
    const track=e=>{
      const d=this.drag;
      if(d?.id!==e.pointerId) return;
      this.move(this.angle+(e.clientX-d.x)*d.yawStep,this.tilt-(e.clientY-d.y)*d.tiltStep);
      d.x=e.clientX; d.y=e.clientY;
    };
    table.addEventListener("pointermove",track);
    const end=e=>{
      if(this.drag?.id!==e.pointerId) return;
      if(e.type==="pointerup") track(e);
      this.drag=null;
      this.settle();
    };
    for(const event of ["pointerup","pointercancel","lostpointercapture"]) table.addEventListener(event,end);
  }
  async startPrimary() {
    const request=++this.primaryRequest;
    try {
      const gl=this.liveCanvas.getContext("webgl2",{alpha:true,antialias:true,depth:true,
        premultipliedAlpha:true,powerPreference:"high-performance",failIfMajorPerformanceCaveat:true});
      if(!gl || (!gl.getExtension("EXT_color_buffer_float") && !gl.getExtension("EXT_color_buffer_half_float"))) {
        this.enablePhotos();
        return;
      }
      this.liveAssets ||= Promise.all(["engine","model","studio"].map(part=>
        this.retry(()=>P7OrbitResources.vehicle(part),()=>true)))
        .catch(error=>{this.liveAssets=null;throw error;});
      const [engine,model,studio]=await this.liveAssets;
      if(request!==this.primaryRequest) return;
      const live=await engine.create(this.liveCanvas,gl,model,studio);
      if(request!==this.primaryRequest) {live.dispose();return;}
      this.live=live;
      this.mode="live";
      this.lookVersion++;
      this.geometryRequest++;
      this.posterRequest++;
      this.software?.close();
      this.software=null;
      this.gpu?.setPhotos(new P7OrbitPhotos());
      this.photos=this.dense=null;
      this.loading=false;
      this.level=live.orbit.level;
      live.resize(this.table.clientWidth,this.table.clientHeight,this.pixelRatio);
      live.appearance(this.paint,this.lights,this.wheel);
      this.table.dataset.orbitDetail="true";
      this.ready(true);
      this.schedule();
    } catch(error) {
      if(request!==this.primaryRequest) return;
      console.warn("P7 real-time renderer unavailable",error);
      this.live?.dispose();
      this.live=null;
      this.enablePhotos();
    }
  }
  enablePhotos() {
    if(this.mode==="photos") return;
    this.mode="photos";
    this.table.dataset.surface=this.wheel==="cross"?"pending":"still";
    this.rendererReady=this.startRenderer();
    if(this.look) this.startPhotos();
  }
  async retry(work,current) {
    for(let i=0;current();i++) {
      try {return await work();}
      catch(error) {
        if(i===2) throw error;
        await new Promise(done=>setTimeout(done,250*(i+1)));
      }
    }
  }
  async startRenderer() {
    const style=this.wheel, request=++this.geometryRequest;
    const current=()=>request===this.geometryRequest;
    try {
      if(!this.meshes.has(style)) this.meshes.set(style,this.retry(()=>P7OrbitResources.mesh(style),()=>true)
        .catch(error=>{this.meshes.delete(style);throw error;}));
      const data=await this.meshes.get(style);
      if(!current()) return;
      this.meshData=data;
      this.meshWheel=style;
      this.camera=new P7OrbitCamera(this.meshData.rig);
      this.level=this.camera.level;
      this.software?.close();
      this.software=null;
      if(this.gpu) this.gpu.setGeometry(data);
      else {
        const gl=P7OrbitRenderer.context(this.canvas);
        if(!gl) {this.schedule();return;}
        const gpu=new P7OrbitRenderer(this.canvas,data,gl);
        gpu.resize(this.table.clientWidth,this.table.clientHeight);
        if(this.photos) gpu.setPhotos(this.photos);
        this.gpu=gpu;
        this.dense=null;
      }
    } catch {
      if(!current()) return;
      this.gpu=null;
    }
    this.schedule();
  }
  move(degrees,tilt=this.tilt) {
    const next=((degrees%360)+360)%360;
    const height=Math.max(-88-this.level,Math.min(88-this.level,tilt));
    if(this.angle===next && this.tilt===height) return;
    this.angle=next;
    this.tilt=Math.abs(height)<.0001 ? 0 : height;
    this.posterRequest++;
    this.schedule();
  }
  select(degrees,tilt=0) {
    this.move(degrees,tilt);
    this.settle();
  }
  schedule() {
    if(this.frameRequest) return;
    this.frameRequest=requestAnimationFrame(()=>{this.frameRequest=0;this.draw();});
  }
  setLook(paint,lights,name,wheel="stock") {
    const paintLook=paint+"-"+(lights?"on":"off");
    const look=paintLook+(wheel==="cross"?"-cross":"");
    if(look===this.look) return;
    this.paint=paint;
    this.paintLook=paintLook;
    if(this.wheel!==wheel) {
      this.wheel=wheel;
      this.meshData=null;
      this.meshWheel=null;
      if(this.mode==="photos") this.rendererReady=this.startRenderer();
    }
    this.look=look;
    this.name=name;
    this.lights=lights;
    this.folder="assets/orbit/"+(paint==="silver"?"":paint+"/")+(lights?"on/":"off/");
    if(this.mode!=="photos") {
      this.live?.appearance(paint,lights,wheel);
      this.ready(!!this.live);
      this.settle();
      return;
    }
    this.startPhotos();
  }
  startPhotos() {
    this.posterRequest++;
    const version=++this.lookVersion;
    this.still="";
    this.photos=new P7OrbitPhotos();
    this.loadedPacks=new Set();
    this.dense=null;
    this.denseRequest=null;
    this.software?.views.clear();
    if(this.software) this.software.finished=this.software.painted=null;
    this.gpu?.setPhotos(this.photos);
    this.table.dataset.orbitDetail="false";
    this.ready(false);
    this.loadLook(this.look,version);
    this.settle();
  }
  ready(loaded) {
    this.table.dataset.orbitReady=String(loaded);
    this.table.setAttribute("aria-busy",String(!loaded));
    this.hint.textContent=loaded?"左右旋转，上下俯仰":this.mode==="starting"?"正在载入三维模型":"正在载入环视";
  }
  async loadLook(look,version) {
    const current=()=>version===this.lookVersion;
    const paint=this.paintLook, cross=this.wheel==="cross";
    const photos=this.photos, packs=this.loadedPacks;
    this.loading=true;
    const load=async size=>{
      if(packs.has(size)) return;
      await this.retry(async()=>{
        const [records,masks]=await Promise.all([P7OrbitResources.frames(paint+"-"+size,size==="base"?"high":"auto"),
          cross?P7OrbitResources.wheelLayer(size):null]);
        if(current()) await photos.decode(records,current,()=>this.schedule(),masks);
      },current);
      if(!current()) return;
      packs.add(size);
      if(size==="base") this.ready(true);
      this.schedule();
    };
    try {
      // Start with native pixels at a few bearings. Later packs add camera angles at the same scale.
      await load("base");
      if(!current()) return;
      const extras=["detail","elev-base","elev-detail"].map(load);
      await this.rendererReady;
      if(current() && !this.gpu) extras.push(this.loadDense(look,version));
      await Promise.allSettled(extras);
    } catch {
      if(current()) this.hint.textContent="拖动重试环视";
    } finally {
      if(current()) {
        this.loading=false;
        this.table.dataset.orbitDetail=String(packs.size===4);
        this.schedule();
      }
    }
  }
  loadDense(look,version) {
    if(this.denseRequest) return this.denseRequest;
    const current=()=>version===this.lookVersion && !this.gpu;
    const paint=this.paintLook,cross=this.wheel==="cross";
    this.denseRequest=this.retry(()=>Promise.all([P7OrbitResources.frames(paint+"-dense","auto"),
      cross?P7OrbitResources.wheelLayer("dense"):null]),current).then(result=>{
      if(current() && result) this.dense=new P7OrbitSequence(result[0],()=>this.schedule(),result[1]);
    }).catch(()=>{}).finally(()=>{
      if(version===this.lookVersion) {this.denseRequest=null; this.schedule();}
    });
    return this.denseRequest;
  }
  posterURL(slot) {
    return P7OrbitResources.url(this.folder+String(slot).padStart(2,"0")+".webp");
  }
  settle() {
    this.schedule();
    if(this.live) return;
    if(this.wheel==="cross" || this.tilt || Math.abs(this.angle/10-Math.round(this.angle/10))>.0001) return;
    const slot=Math.round(this.angle/10)%36, url=this.posterURL(slot);
    if(this.mode!=="photos") {
      if(this.poster.getAttribute("src")!==url) this.poster.src=url;
      return;
    }
    if(this.still===url) return;
    const request=++this.posterRequest, version=this.lookVersion;
    const img=new Image();
    this.retry(async()=>{img.src=url;await img.decode();},()=>version===this.lookVersion).then(()=>{
      if(version!==this.lookVersion || !img.naturalWidth) return;
      // Direct HTTP posters can seed the renderer even when the first photo pack is still in flight.
      // A file:// image cannot be uploaded to a WebGL texture. The data packs also work offline.
      if(location.protocol!=="file:" && !this.photos.frames.has("3:"+slot)) this.photos.add(3,slot,img);
      if(request===this.posterRequest) {this.poster.src=url; this.still=url;}
      this.schedule();
    }).catch(()=>{if(request===this.posterRequest && !this.photos.rows.length) this.feedback("当前视角图像未能载入");});
  }
  blit(frame) {
    if(this.software) this.software.painted=null;
    if(this.tiles.width!==1120 || this.tiles.height!==510) {this.tiles.width=1120;this.tiles.height=510;}
    const ctx=this.tiles.getContext("2d",{willReadFrequently:true});
    ctx.clearRect(0,0,1120,510);
    ctx.drawImage(frame.image,frame.left,frame.top);
  }
  draw() {
    const slot=Math.round(this.angle/10)%36;
    const close=!this.tilt && Math.abs(this.angle/10-Math.round(this.angle/10))<.0001;
    let surface=this.wheel==="cross" && !this.photos?.rows.length ? this.table.dataset.surface || "still" : "still";
    if(this.live) {
      this.live.draw(this.angle,this.tilt);
      surface="live";
    } else if(this.mode==="starting" && this.wheel==="cross") {
      surface="pending";
    } else if(this.photos?.rows.length && !(close && this.still===this.posterURL(slot))) {
      // At a photographed bearing the reprojection is an identity. A direct native blit
      // avoids filtering the same pixels twice. The tolerance is below one screen pixel.
      const atPhoto=!this.tilt && Math.abs(this.angle/10-Math.round(this.angle/10))<.002;
      const exact=atPhoto && this.photos.frames.get("3:"+slot);
      const baked=!this.tilt && !this.gpu && this.dense?.at(this.angle,this.photos);
      if(exact || baked) {
        this.blit(exact||baked); surface="tiles";
      } else if(this.gpu && this.meshWheel===this.wheel) {
        this.gpu.draw(this.angle,this.tilt); surface="mesh";
      } else if(this.meshData) {
        this.software ||= new P7SoftwareOrbit(this.meshData);
        const shown=this.software.request(this.tiles,this.angle,this.tilt,this.photos,()=>this.schedule());
        surface=shown ? "tiles" : this.table.dataset.surface || "still";
      } else {
        this.camera ||= new P7OrbitCamera();
        const {sources,weights}=this.camera.view(this.angle,this.tilt,this.photos);
        this.blit(this.photos.frames.get(sources[weights.indexOf(Math.max(...weights))].key)); surface="tiles";
      }
    }
    this.table.dataset.surface=surface;
    this.table.dataset.elevation=(this.level+this.tilt).toFixed(2);
    const preset=this.presets.find(b=>close && Number(b.dataset.view)===slot);
    const description=(preset?preset.textContent+"视角，":"")+"方位 "+Math.round(this.angle)%360+" 度，俯仰 "+Math.round(this.level+this.tilt)+" 度";
    this.table.setAttribute("aria-valuenow",String(Math.min(359.99,Math.round(this.angle*100)/100)));
    this.table.setAttribute("aria-valuetext",description);
    for(const b of this.presets) {
      const active=String(b===preset);
      if(b.getAttribute("aria-pressed")!==active) b.setAttribute("aria-pressed",active);
    }
    this.poster.alt=this.name+"小鹏 P7，"+(this.wheel==="cross"?"白色十字":"原款")+"轮毂，"+description+"，位置灯"+(this.lights?"点亮":"关闭");
  }
}
