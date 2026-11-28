"use strict";

// Blender world axes, lens and framing are shared by both renderers.
class P7OrbitCamera {
  constructor(rig = {radius:15.35, rise:.35, target:[-.07,0,.69], focalScale:190/36, start:-40}) {
    this.rig = rig;
    this.level = Math.atan2(rig.rise, rig.radius)*180/Math.PI;
    this.distance = Math.hypot(rig.radius, rig.rise);
    const elevations=rig.elevations || [-88,-52,-22,25,55,88];
    const bearings=rig.elevatedBearings || 12;
    const pitches = [...elevations,this.level].sort((a,b)=>a-b);
    this.levelRow=pitches.indexOf(this.level);
    this.rings = pitches.map((pitch, row) => {
      const raised = row !== this.levelRow;
      const count = raised ? bearings : 36;
      return Array.from({length:count}, (_, index) => {
        return {pose:this.pose(index*360/count,pitch),key:row+":"+index};
      });
    });
    this.pitches = pitches;
  }
  pose(angle, pitch) {
    const yaw = (angle+this.rig.start)*Math.PI/180, rad = pitch*Math.PI/180;
    const sa=Math.sin(yaw), ca=Math.cos(yaw), sp=Math.sin(rad), cp=Math.cos(rad);
    let distance = this.distance;
    if (pitch !== this.level) {
      const [tx,ty,tz] = this.rig.target;
      const scale = this.rig.focalScale*(1120/510)/.91;
      for (const x of [-2.5085,2.5085]) for (const y of [-1.13,1.13]) for (const z of [0,1.427]) {
        const radial=(x-tx)*sa-(y-ty)*ca, dz=z-tz;
        distance=Math.max(distance, radial*cp+dz*sp+Math.abs(dz*cp-radial*sp)*scale);
      }
    }
    return {sa,ca,sp,cp,distance};
  }
  view(angle, tilt, photos) {
    const pitch = Math.max(-88, Math.min(88,this.level+tilt));
    const rows=photos.rows;
    const above=rows.find(row=>this.pitches[row]>=pitch);
    const upper=above===undefined ? rows[rows.length-1] : above;
    const previous=rows[Math.max(0,rows.indexOf(upper)-1)];
    const lower=pitch>=this.pitches[upper] ? upper : previous;
    const fraction=lower===upper ? 0 : (pitch-this.pitches[lower])/(this.pitches[upper]-this.pitches[lower]);
    const sources=[], weights=[];
    const append = (row, weight) => {
      if(weight<=0) return;
      const ring=this.rings[row], position=((angle%360+360)%360)*ring.length/360;
      const slots=photos.slots[row];
      let next=slots.findIndex(slot=>slot>position);
      if(next===-1) next=0;
      const first=slots[(next+slots.length-1)%slots.length], last=slots[next];
      const span=(last-first+ring.length)%ring.length;
      const mix=span ? ((position-first+ring.length)%ring.length)/span : 0;
      sources.push(ring[first]);
      weights.push(weight*(1-mix));
      if (span) {sources.push(ring[last]); weights.push(weight*mix);}
    };
    append(lower,1-fraction);
    if (upper!==lower) append(upper,fraction);
    return {camera:this.pose(angle,pitch), sources, weights};
  }
}
