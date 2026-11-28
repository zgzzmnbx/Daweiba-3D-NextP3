"use strict";

// A downloaded 2° sequence stays compressed. Only a small window around the finger is decoded.
class P7OrbitSequence {
  constructor(records,redraw,masks=null) {
    this.masks=masks;
    this.records=new Map(records.map(([slot,left,top,data])=>[slot,{left,top,data}]));
    this.cache=new Map();
    this.redraw=redraw;
  }
  request(index,photos) {
    const slot=(index+180)%180;
    if(slot%5===0) return photos.frames.get("3:"+slot/5);
    let entry=this.cache.get(slot);
    if(entry) {
      this.cache.delete(slot);
      this.cache.set(slot,entry);
      return entry.frame;
    }
    const raw=this.records.get(slot);
    if(!raw) return;
    const mask=this.masks?.get("3:"+slot);
    if(this.masks && !mask) return;
    entry={};
    this.cache.set(slot,entry);
    if(this.cache.size>14) this.cache.delete(this.cache.keys().next().value);
    orbitPhoto(raw.left,raw.top,raw.data,mask).then(frame=>{
      entry.frame=frame;
      if(this.waiting===slot && this.cache.has(slot)) this.redraw();
    }).catch(()=>{this.cache.delete(slot);});
  }
  at(angle,photos) {
    const slot=Math.round(angle/2)%180;
    this.waiting=slot;
    const current=this.request(slot,photos);
    for(const delta of [-1,1,-2,2]) this.request(slot+delta,photos);
    return current;
  }
}

// One worker shades interleaved rows so that each receives part of the car and its shadow.
function shadeOrbitRows(settings,refs,depth,out,first,step) {
  const {w,h,p,f,vertical,floor,target,eyeX,eyeY,eyeZ,sw,sh,mix,tilt}=settings;
  const buffer=depth;
  out.fill(0);
  for(let row=0,y=first;y<h;row++,y+=step) {
    const up=(1-2*(y+.5)/h)/vertical,rayZ=-p.sp+up*p.cp,radial=-p.cp-up*p.sp;
    const shadowDistance=(floor-eyeZ)/rayZ;
    const groundVisible=eyeZ>floor && rayZ<0;
    for(let x=0,k=row*w;x<w;x++,k++) {
      const ground=buffer[k]===0;
      if(ground && !groundVisible) continue;
      const distance=ground ? shadowDistance : 1/buffer[k];
      const right=(2*(x+.5)/w-1)/f;
      const wx=eyeX+distance*(radial*p.sa+right*p.ca),wy=eyeY+distance*(-radial*p.ca+right*p.sa),wz=eyeZ+distance*rayZ;
      if(ground && (Math.abs(wx)>4.1 || Math.abs(wy)>3.1)) continue;
      let red=0,green=0,blue=0,alpha=0,sum=0;
      for(let j=0;j<refs.length;j++) {
        const s=refs[j],r=wx*s.sa-wy*s.ca,z=s.distance-r*s.cp-wz*s.sp;
        const u=.5+.5*f*(wx*s.ca+wy*s.sa)/z,v=.5-.5*vertical*(wz*s.cp-r*s.sp)/z;
        const px=u*1120-s.left-.5,py=v*510-s.top-.5;
        if(px<0 || py<0 || px>=s.w-1 || py>=s.h-1) continue;
        const dx=Math.min(sw-1,Math.max(0,(u*sw)|0)),dy=Math.min(sh-1,Math.max(0,(v*sh)|0));
        const inv=s.depth[dy*sw+dx],behind=inv ? z-1/inv : 0;
        const visibility=1-Math.max(0,Math.min(1,(behind-.045)/.105));
        const x0=px|0,y0=py|0,k0=4*(y0*s.w+x0),tex=s.rgba;
        if(ground) {
          const dark=1-Math.max(0,Math.min(1,(Math.max(tex[k0],tex[k0+1],tex[k0+2])-2)/7));
          alpha+=tex[k0+3]*mix[j]*dark*visibility;
        } else {
          const fx=px-x0,fy=py-y0,k1=k0+4*s.w;
          const a0=(1-fx)*(1-fy),a1=fx*(1-fy),a2=(1-fx)*fy,a3=fx*fy;
          const a=tex[k0+3]*a0+tex[k0+7]*a1+tex[k1+3]*a2+tex[k1+7]*a3;
          const weight=mix[j]*Math.max(0,Math.min(1,(a-25)/215))*(.008+.992*visibility);
          red+=(tex[k0]*a0+tex[k0+4]*a1+tex[k1]*a2+tex[k1+4]*a3)*weight;
          green+=(tex[k0+1]*a0+tex[k0+5]*a1+tex[k1+1]*a2+tex[k1+5]*a3)*weight;
          blue+=(tex[k0+2]*a0+tex[k0+6]*a1+tex[k1+2]*a2+tex[k1+6]*a3)*weight;
          alpha+=a*weight; sum+=weight;
        }
      }
      if(ground) {
        const ex=Math.max(0,Math.min(1,(Math.abs(wx+target[0])-2.6)/1.3));
        const ey=Math.max(0,Math.min(1,(Math.abs(wy+target[1])-1.3)/1.6));
        const fade=(1-ex*ex*(3-2*ex))*(1-ey*ey*(3-2*ey));
        out[4*k+3]=alpha*(1-Math.min(1,Math.abs(tilt)/12)*(1-fade));
      } else if(sum>.001) {
        out[4*k]=red/sum;out[4*k+1]=green/sum;out[4*k+2]=blue/sum;out[4*k+3]=alpha/sum;
      }
    }
  }
}

function orbitPixelWorker() {
  const cached=new Map();
  self.onmessage=({data})=>{
    const {settings,ids,added,removed,depth,pixels,first,step}=data;
    for(const id of removed) cached.delete(id);
    for(const photo of added) cached.set(photo.id,photo);
    shadeOrbitRows(settings,ids.map(id=>cached.get(id)),depth,pixels,first,step);
    self.postMessage({depth,pixels},[depth.buffer,pixels.buffer]);
  };
}

class P7OrbitPixelWorkers {
  constructor(count) {
    const source=new Blob([shadeOrbitRows.toString(),"\n(",orbitPixelWorker.toString(),")();"],{type:"text/javascript"});
    const url=URL.createObjectURL(source);
    this.parts=[];
    try {
      for(let i=0;i<count;i++) this.parts.push({worker:new Worker(url),known:new Set()});
    } catch(error) {this.close();throw error;}
    finally {URL.revokeObjectURL(url);}
  }
  close() {
    for(const part of this.parts) {
      part.worker.terminate();
      part.reject?.(Error("Software renderer closed"));
    }
  }
  async shade(settings,refs,buffer,output) {
    const step=this.parts.length,{w,h}=settings,ids=refs.map(r=>r.id);
    await Promise.all(this.parts.map((part,first)=>{
      const length=Math.ceil((h-first)/step)*w;
      const depth=part.depth?.length===length?part.depth:new Float32Array(length);
      const pixels=part.pixels?.length===4*length?part.pixels:new Uint8ClampedArray(4*length);
      for(let y=first,row=0;y<h;y+=step,row++) depth.set(buffer.subarray(y*w,(y+1)*w),row*w);
      const removed=[],added=[];
      for(const ref of refs) {
        if(!part.known.delete(ref.id)) {
          const {frame,...data}=ref;
          added.push(data);
        }
        part.known.add(ref.id);
      }
      while(part.known.size>8) {
        const oldest=part.known.values().next().value;
        removed.push(oldest);part.known.delete(oldest);
      }
      return new Promise((resolve,reject)=>{
        part.reject=reject;
        part.worker.onerror=e=>reject(Error(e.message||"Software worker failed"));
        part.worker.onmessage=({data})=>{
          part.reject=null;
          part.pixels=data.pixels;
          part.depth=data.depth;
          for(let y=first,row=0;y<h;y+=step,row++) {
            output.set(part.pixels.subarray(row*w*4,(row+1)*w*4),y*w*4);
          }
          resolve();
        };
        part.worker.postMessage({settings,ids,added,removed,depth,pixels,first,step},[depth.buffer,pixels.buffer]);
      });
    }));
  }
}

// Depth is used only for geometry and occlusion. Color always comes from native Blender pixels.
class P7SoftwareOrbit {
  constructor(mesh) {
    this.camera=new P7OrbitCamera(mesh.rig);
    this.points=mesh.positions;
    this.indices=mesh.indices;
    this.projected=new Float32Array(this.points.length);
    this.views=new Map();
    this.sampler=document.createElement("canvas");
    this.reader=this.sampler.getContext("2d",{willReadFrequently:true});
    this.nextSource=0;
    this.sourceWidth=336;
    this.sourceHeight=153;
  }
  depthMap(pose, result, w, h) {
    const {points,indices,projected} = this;
    const {sa,ca,sp,cp,distance} = pose;
    const [tx,ty,tz]=this.camera.rig.target, f=this.camera.rig.focalScale;
    for (let i=0;i<points.length;i+=3) {
      const x=points[i]-tx, y=points[i+1]-ty, z=points[i+2]-tz, radial=x*sa-y*ca;
      const inv=1/(distance-radial*cp-z*sp);
      projected[i]=w*(.5+.5*f*(x*ca+y*sa)*inv);
      projected[i+1]=h*(.5-.5*f*(1120/510)*(z*cp-radial*sp)*inv);
      projected[i+2]=inv;
    }
    result.fill(0);
    for (let i=0;i<indices.length;i+=3) {
      const a=3*indices[i], b=3*indices[i+1], c=3*indices[i+2];
      const ax=projected[a], ay=projected[a+1], bx=projected[b], by=projected[b+1], cx=projected[c], cy=projected[c+1];
      const x0=Math.max(0,Math.ceil(Math.min(ax,bx,cx)-.5)), x1=Math.min(w-1,Math.floor(Math.max(ax,bx,cx)-.5));
      const y0=Math.max(0,Math.ceil(Math.min(ay,by,cy)-.5)), y1=Math.min(h-1,Math.floor(Math.max(ay,by,cy)-.5));
      if(x1<x0 || y1<y0) continue;
      const dx1=bx-ax, dy1=by-ay, dx2=cx-ax, dy2=cy-ay, area=dx1*dy2-dy1*dx2;
      if(Math.abs(area)<.00001) continue;
      const du=dy2/area, dv=-dy1/area;
      const za=projected[a+2], dz1=projected[b+2]-za, dz2=projected[c+2]-za;
      for(let y=y0;y<=y1;y++) {
        let u=((x0+.5-ax)*dy2-(y+.5-ay)*dx2)/area;
        let v=((y+.5-ay)*dx1-(x0+.5-ax)*dy1)/area;
        for(let x=x0,k=y*w+x0;x<=x1;x++,k++,u+=du,v+=dv) {
          if(u<0 || v<0 || u+v>1) continue;
          const inverse=za+u*dz1+v*dz2;
          if(inverse>result[k]) result[k]=inverse;
        }
      }
    }
    return result;
  }
  source(view,frame) {
    let entry=this.views.get(view.key);
    if(entry?.frame===frame) return entry;
    const image=frame.image;
    this.sampler.width=image.width;
    this.sampler.height=image.height;
    this.reader.drawImage(image,0,0);
    const sw=this.sourceWidth,sh=this.sourceHeight;
    entry={...view.pose,id:++this.nextSource,frame,left:frame.left,top:frame.top,w:image.width,h:image.height,
      rgba:this.reader.getImageData(0,0,image.width,image.height).data,
      depth:entry?.depth||this.depthMap(view.pose,new Float32Array(sw*sh),sw,sh)};
    if(this.views.size>=10) this.views.delete(this.views.keys().next().value);
    this.views.set(view.key,entry);
    return entry;
  }
  dimensions(canvas) {
    const width=Math.min(canvas.clientWidth,canvas.clientHeight*1120/510)*(window.devicePixelRatio||1);
    const w=Math.min(1120,Math.max(2,Math.round(width))),h=Math.round(w*510/1120);
    return {w,h};
  }
  prepare(w,h,angle,tilt,photos) {
    if(!this.output || this.output.width!==w || this.output.height!==h) {
      this.output=this.reader.createImageData(w,h);
      this.spare=this.reader.createImageData(w,h);
      this.depth=new Float32Array(w*h);
    }
    if(this.output===this.finished?.image) [this.output,this.spare]=[this.spare,this.output];
    const {camera:p,sources,weights}=this.camera.view(angle,tilt,photos);
    const refs=[],mix=[];
    for(let j=0;j<sources.length;j++) if(weights[j]>.00001) {
      refs.push(this.source(sources[j],photos.frames.get(sources[j].key)));mix.push(weights[j]);
    }
    this.depthMap(p,this.depth,w,h);
    const f=this.camera.rig.focalScale,vertical=f*(1120/510),target=this.camera.rig.target;
    const floor=-target[2]-.001,sw=this.sourceWidth,sh=this.sourceHeight;
    const eyeX=p.distance*p.sa*p.cp,eyeY=-p.distance*p.ca*p.cp,eyeZ=p.distance*p.sp;
    return {refs,settings:{w,h,p,f,vertical,floor,target,eyeX,eyeY,eyeZ,sw,sh,mix,tilt}};
  }
  present(canvas,image) {
    if(canvas.width!==image.width || canvas.height!==image.height) {canvas.width=image.width;canvas.height=image.height;}
    canvas.getContext("2d",{willReadFrequently:true}).putImageData(image,0,0);
  }
  request(canvas,angle,tilt,photos,redraw) {
    const {w,h}=this.dimensions(canvas), revision=photos.revision;
    const previous=this.finished;
    const available=previous?.photos===photos && previous.image.width===w;
    if(available && this.painted!==previous) {
      this.present(canvas,previous.image);
      this.painted=previous;
    }
    if(this.working || (available && previous.angle===angle && previous.tilt===tilt && previous.revision===revision)) return available;
    const {refs,settings}=this.prepare(w,h,angle,tilt,photos);
    if(!this.workers && !this.workerFailed && navigator.hardwareConcurrency>1) {
      try {this.workers=new P7OrbitPixelWorkers(Math.min(6,navigator.hardwareConcurrency-1));}
      catch {this.workerFailed=true;}
    }
    const frame={photos,angle,tilt,revision,image:this.output};
    if(!this.workers) {
      shadeOrbitRows(settings,refs,this.depth,this.output.data,0,1);
      this.present(canvas,this.output);
      this.finished=this.painted=frame;
      return true;
    }
    this.working=true;
    this.workers.shade(settings,refs,this.depth,this.output.data).then(()=>{this.finished=frame;}).catch(()=>{
      this.workers?.close();this.workers=null;this.workerFailed=true;
    }).finally(()=>{this.working=false;redraw();});
    return available;
  }
  close() {
    this.workers?.close();
    this.workers=null;
  }
}
