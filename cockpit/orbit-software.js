"use strict";

// The software path uses the same mesh, camera and Cycles views as WebGL. Only
// the tilted image is rasterized here; the level ring retains its fast 2° blits.
class P7SoftwareOrbit {
  constructor(mesh) {
    this.camera=new P7OrbitCamera(mesh.rig);
    this.points=mesh.positions;
    this.indices=mesh.indices;
    this.projected=new Float32Array(this.points.length);
    this.width=336;
    this.height=153;
    this.views=new Map();
    this.sampler=document.createElement("canvas");
    this.sampler.width=this.width;
    this.sampler.height=this.height;
    this.reader=this.sampler.getContext("2d",{willReadFrequently:true});
    this.output=this.reader.createImageData(this.width,this.height);
    this.depth=new Float32Array(this.width*this.height);
  }
  depthMap(pose, result) {
    const {width:w,height:h,points,indices,projected} = this;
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
  source(view, image) {
    let entry=this.views.get(view.key);
    if(!entry) {
      entry={...view.pose,depth:this.depthMap(view.pose,new Float32Array(this.width*this.height))};
      if(this.views.size>=12) this.views.delete(this.views.keys().next().value);
      this.views.set(view.key,entry);
    }
    if(entry.image!==image) {
      const tw=image.width/6, th=image.height/view.rows;
      this.reader.clearRect(0,0,this.width,this.height);
      this.reader.drawImage(image,tw*view.x,th*view.y,tw,th,0,0,this.width,this.height);
      entry.rgba=this.reader.getImageData(0,0,this.width,this.height).data;
      entry.image=image;
    }
    return entry;
  }
  draw(canvas, angle, tilt, level, raised) {
    const {width:w,height:h}=this;
    const {camera:p,sources,weights}=this.camera.view(angle,tilt,!!raised);
    const refs=sources.map((s,i)=>weights[i]>.00001 ? this.source(s,s.raised?raised:level) : null);
    this.depthMap(p,this.depth);
    const f=this.camera.rig.focalScale, vertical=f*(1120/510), floor=-this.camera.rig.target[2]-.001;
    const eyeX=p.distance*p.sa*p.cp, eyeY=-p.distance*p.ca*p.cp, eyeZ=p.distance*p.sp;
    const out=this.output.data;
    out.fill(0);
    for(let y=0;y<h;y++) {
      const up=(1-2*(y+.5)/h)/vertical, rayZ=-p.sp+up*p.cp;
      const radial=-p.cp-up*p.sp;
      for(let x=0,k=y*w;x<w;x++,k++) {
        const ground=this.depth[k]===0;
        if(ground && (eyeZ<=floor || rayZ>=0)) continue;
        const d=ground ? (floor-eyeZ)/rayZ : 1/this.depth[k];
        const right=(2*(x+.5)/w-1)/f;
        const wx=eyeX+d*(radial*p.sa+right*p.ca), wy=eyeY+d*(-radial*p.ca+right*p.sa), wz=eyeZ+d*rayZ;
        if(ground && (Math.abs(wx)>4.1 || Math.abs(wy)>3.1)) continue;
        let red=0,green=0,blue=0,alpha=0,sum=0;
        for(let j=0;j<refs.length;j++) {
          const s=refs[j];
          if(!s) continue;
          const r=wx*s.sa-wy*s.ca, depth=s.distance-r*s.cp-wz*s.sp;
          const u=w*(.5+.5*f*(wx*s.ca+wy*s.sa)/depth);
          const v=h*(.5-.5*vertical*(wz*s.cp-r*s.sp)/depth);
          const sx=Math.floor(u), sy=Math.floor(v);
          if(sx<0||sy<0||sx>=w||sy>=h) continue;
          const n=sy*w+sx, offset=4*n, tex=s.rgba;
          const behind=s.depth[n] ? depth-1/s.depth[n] : 0;
          const visible=1-Math.max(0,Math.min(1,(behind-.045)/.105));
          if(ground) {
            const dark=1-Math.max(0,Math.min(1,(Math.max(tex[offset],tex[offset+1],tex[offset+2])-2)/7));
            alpha+=tex[offset+3]*weights[j]*dark*visible;
          } else {
            const x0=Math.min(w-2,Math.max(0,Math.floor(u-.5))), y0=Math.min(h-2,Math.max(0,Math.floor(v-.5)));
            const fx=Math.max(0,Math.min(1,u-.5-x0)), fy=Math.max(0,Math.min(1,v-.5-y0));
            const k0=4*(y0*w+x0), k1=k0+4*w;
            const w00=(1-fx)*(1-fy), w01=fx*(1-fy), w10=(1-fx)*fy, w11=fx*fy;
            const a=tex[k0+3]*w00+tex[k0+7]*w01+tex[k1+3]*w10+tex[k1+7]*w11;
            const weight=weights[j]*Math.max(0,Math.min(1,(a-25)/215))*(.008+.992*visible);
            red+=(tex[k0]*w00+tex[k0+4]*w01+tex[k1]*w10+tex[k1+4]*w11)*weight;
            green+=(tex[k0+1]*w00+tex[k0+5]*w01+tex[k1+1]*w10+tex[k1+5]*w11)*weight;
            blue+=(tex[k0+2]*w00+tex[k0+6]*w01+tex[k1+2]*w10+tex[k1+6]*w11)*weight;
            alpha+=a*weight; sum+=weight;
          }
        }
        if(ground) {
          const ex=Math.max(0,Math.min(1,(Math.abs(wx+this.camera.rig.target[0])-2.6)/1.3));
          const ey=Math.max(0,Math.min(1,(Math.abs(wy+this.camera.rig.target[1])-1.3)/1.6));
          const fade=(1-ex*ex*(3-2*ex))*(1-ey*ey*(3-2*ey));
          out[4*k+3]=alpha*(1-Math.min(1,Math.abs(tilt)/12)*(1-fade));
        }
        else if(sum>.001) {
          out[4*k]=red/sum; out[4*k+1]=green/sum; out[4*k+2]=blue/sum; out[4*k+3]=alpha/sum;
        }
      }
    }
    if(canvas.width!==w || canvas.height!==h) {canvas.width=w; canvas.height=h;}
    canvas.getContext("2d",{willReadFrequently:true}).putImageData(this.output,0,0);
  }
}
