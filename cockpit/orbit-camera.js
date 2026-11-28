"use strict";

// Blender world axes, lens and framing are shared by both renderers.
class P7OrbitCamera {
  constructor(rig = {radius:8.8, rise:.97, target:[-.07,0,.69], focalScale:110/36, start:-40}) {
    this.rig = rig;
    this.level = Math.atan2(rig.rise, rig.radius)*180/Math.PI;
    this.distance = Math.hypot(rig.radius, rig.rise);
    const elevations=rig.elevations || [-88,-52,-22,25,55,88];
    const bearings=rig.elevatedBearings || 12;
    const pitches = [...elevations,this.level].sort((a,b)=>a-b);
    this.levelRow=pitches.indexOf(this.level);
    this.extraRows=elevations.length*(bearings/6);
    this.rings = pitches.map((pitch, row) => {
      const raised = row !== this.levelRow;
      const count = raised ? bearings : 36;
      return Array.from({length:count}, (_, index) => {
        const x = index%6, y = Math.floor(index/6) + (raised ? elevations.indexOf(pitch)*bearings/6 : 0);
        return {pose:this.pose(index*360/count,pitch), raised, x, y, rows:raised ? this.extraRows : 6,
          key:row+":"+index};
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
  view(angle, tilt, elevated) {
    const pitch = Math.max(-88, Math.min(88,this.level+tilt));
    let lower=this.levelRow, upper=this.levelRow, fraction=0;
    if (elevated && Math.abs(tilt)>.0001) {
      upper=this.pitches.findIndex(p=>p>=pitch);
      lower=Math.max(0,upper-1);
      if (lower!==upper) fraction=(pitch-this.pitches[lower])/(this.pitches[upper]-this.pitches[lower]);
      if (fraction>=1) {lower=upper; fraction=0;}
    }
    const sources=[], weights=[];
    const append = (row, weight) => {
      const ring=this.rings[row], position=((angle%360+360)%360)*ring.length/360;
      const i=Math.floor(position), blend=position-i;
      sources.push(ring[i],ring[(i+1)%ring.length]);
      weights.push(weight*(1-blend),weight*blend);
    };
    append(lower,1-fraction);
    if (upper!==lower) append(upper,fraction);
    return {camera:this.pose(angle,pitch), sources, weights};
  }
}
