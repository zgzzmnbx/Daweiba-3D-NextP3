"use strict";

// The classic data scripts work the same way over HTTP and in an extracted file:// cockpit.
const P7OrbitResources = (() => {
  const pending = new Map();
  const revision = new URL(document.querySelector("#car").src).search;
  const url = path => path + revision;
  window.P7OrbitAsset = (key, data, rig) => pending.get(key)?.resolve(key === "mesh" ? {data, rig} : data);
  function read(key, priority) {
    if (pending.has(key)) return pending.get(key).promise;
    const script = document.createElement("script");
    let resolve, reject;
    const promise = new Promise((yes, no) => { resolve = yes; reject = no; });
    pending.set(key, {promise, resolve});
    script.fetchPriority = priority;
    script.src = url("assets/turntable/" + key + ".js");
    script.onerror = () => reject(new Error("Missing turntable asset: " + key));
    script.onload = () => reject(new Error("Empty turntable asset: " + key));
    document.head.append(script);
    return promise.finally(() => { pending.delete(key); script.remove(); });
  }
  async function image(key, priority) {
    const payload = await read(key, priority);
    const img = new Image();
    img.src = "data:image/webp;base64," + payload;
    await img.decode();
    return img;
  }
  async function mesh() {
    const img = new Image();
    const {data, rig} = await read("mesh", "auto");
    img.src = "data:image/png;base64," + data;
    await img.decode();
    const canvas = document.createElement("canvas");
    canvas.width = img.width;
    canvas.height = img.height;
    const ctx = canvas.getContext("2d", {willReadFrequently:true});
    ctx.drawImage(img,0,0);
    const rgba = ctx.getImageData(0,0,img.width,img.height).data;
    const packed = new Uint8Array(rgba.length/4);
    for (let i=0; i<packed.length; i++) packed[i] = rgba[4*i];
    const buffer = packed.buffer;
    const [vertices, triangles] = new Uint32Array(buffer, 0, 2);
    const xyz = new Int16Array(buffer, 8, vertices * 3);
    const topology = new Uint16Array(buffer, 8 + xyz.byteLength, triangles*3);
    const positions = new Float32Array(vertices * 3);
    const indices = new Uint16Array(triangles * 3);
    for (let axis = 0; axis < 3; axis++) {
      let value = 0;
      for (let i = 0; i < vertices; i++) {
        value = (value + xyz[axis * vertices + i]) << 16 >> 16;
        positions[3 * i + axis] = value / 8192;
      }
    }
    let first = 0;
    for (let i = 0; i < triangles; i++) {
      first += topology[i];
      const second = first + topology[i + triangles];
      indices[3*i] = first;
      indices[3*i+1] = second;
      indices[3*i+2] = second + topology[i + 2*triangles];
    }
    return {positions, indices, rig};
  }
  return {image, mesh, url};
})();

// Reproject the neighboring Blender views in azimuth and elevation onto the exterior mesh.
class P7OrbitRenderer {
  static context(canvas) {
    return canvas.getContext("webgl", {alpha:true, antialias:true, depth:true, powerPreference:"low-power", failIfMajorPerformanceCaveat:true});
  }
  constructor(canvas, mesh, gl = P7OrbitRenderer.context(canvas)) {
    if (!gl) throw new Error("WebGL unavailable");
    this.gl = gl;
    this.canvas = canvas;
    this.camera = new P7OrbitCamera(mesh.rig);
    const rig = this.camera.rig;
    const vert = `
      attribute vec3 point;
      uniform vec4 camera, sources[4], ranges;
      uniform vec3 target;
      uniform float lens, distanceToCamera;
      varying highp vec3 projectionA, projectionB, projectionC, projectionD;
      varying highp vec2 floorXY;
      vec3 project(vec3 world, vec4 direction, float distanceToEye) {
        vec3 p = world - target;
        float radial = dot(p.xy, vec2(direction.x, -direction.y));
        return vec3(dot(p.xy,direction.yx)*lens,
          (p.z*direction.w-radial*direction.z)*lens*(1120.0/510.0),
          distanceToEye-radial*direction.w-p.z*direction.z);
      }
      void main() {
        vec3 view = project(point,camera,distanceToCamera);
        gl_Position = vec4(view.xy, view.z - 2.0, view.z);
        projectionA=project(point,sources[0],ranges.x);
        projectionB=project(point,sources[1],ranges.y);
        projectionC=project(point,sources[2],ranges.z);
        projectionD=project(point,sources[3],ranges.w);
        floorXY=point.xy;
      }`;
    const frag = `
      precision highp float;
      varying highp vec3 projectionA, projectionB, projectionC, projectionD;
      varying highp vec2 floorXY;
      uniform sampler2D atlas, elevations, depthViews;
      uniform vec4 tiles[4], weights, ranges;
      uniform vec2 inset, elevatedInset;
      uniform float ground, depthPass, distanceToCamera, softenShadow;
      float shadow(vec4 p) {
        float value = max(max(p.r,p.g),p.b) / max(p.a,0.001);
        return p.a * (1.0-smoothstep(0.008,0.035,value));
      }
      void accumulate(vec3 p, vec4 tile, vec2 cell, float weight, float range,
                      inout vec4 color, inout float total) {
        if (weight<0.00001) return;
        vec2 uv=vec2(.5)+vec2(.5,-.5)*p.xy/p.z;
        if(any(lessThan(uv,vec2(0))) || any(greaterThan(uv,vec2(1)))) return;
        vec4 texel;
        if(tile.z<0.) texel=texture2D(elevations,tile.xy+clamp(uv,elevatedInset,1.-elevatedInset)*abs(tile.zw));
        else texel=texture2D(atlas,tile.xy+clamp(uv,inset,1.-inset)*tile.zw);
        vec4 depth=texture2D(depthViews,(cell+vec2(uv.x,1.-uv.y))*.5);
        float metres=range-4.+8.*(depth.r+depth.g/255.);
        float visibility=1.-depth.a*smoothstep(.045,.15,p.z-metres);
        if(ground>.5) {color.a+=weight*shadow(texel)*visibility; return;}
        float contribution=weight*smoothstep(.1,.94,texel.a)*mix(.008,1.,visibility);
        color+=texel*contribution;
        total+=contribution;
      }
      void main() {
        if (depthPass>0.5) {
          float metres = clamp((1.0/gl_FragCoord.w-distanceToCamera+4.)/8.0,0.0,0.9999);
          vec2 packedDepth = fract(metres*vec2(1.0,255.0));
          gl_FragColor = vec4(packedDepth.x-packedDepth.y/255.0,packedDepth.y,0,1);
          return;
        }
        vec4 color=vec4(0); float total=0.;
        accumulate(projectionA,tiles[0],vec2(0,0),weights.x,ranges.x,color,total);
        accumulate(projectionB,tiles[1],vec2(1,0),weights.y,ranges.y,color,total);
        accumulate(projectionC,tiles[2],vec2(0,1),weights.z,ranges.z,color,total);
        accumulate(projectionD,tiles[3],vec2(1,1),weights.w,ranges.w,color,total);
        if(ground>.5) {
          vec2 edge=smoothstep(vec2(2.6,1.3),vec2(3.9,2.9),abs(floorXY));
          color.a*=mix(1.,(1.-edge.x)*(1.-edge.y),softenShadow);
          gl_FragColor=color; return;
        }
        if(total<.001) discard;
        gl_FragColor=color/total;
      }`;
    const program = gl.createProgram();
    for (const [type, text] of [[gl.VERTEX_SHADER, vert], [gl.FRAGMENT_SHADER, frag]]) {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, text);
      gl.compileShader(shader);
      if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(shader));
      gl.attachShader(program, shader);
      gl.deleteShader(shader);
    }
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
    gl.useProgram(program);
    gl.uniform3fv(gl.getUniformLocation(program,"target"),rig.target);
    gl.uniform1f(gl.getUniformLocation(program,"lens"),rig.focalScale);
    this.point = gl.getAttribLocation(program, "point");
    this.u = Object.fromEntries(["camera","distanceToCamera","sources[0]","tiles[0]","ranges","weights","ground","inset","elevatedInset","depthPass","softenShadow"].map(n => [n, gl.getUniformLocation(program,n)]));
    function upload(kind, data) {
      const buffer = gl.createBuffer();
      gl.bindBuffer(kind, buffer);
      gl.bufferData(kind, data, gl.STATIC_DRAW);
      return buffer;
    }
    this.body = upload(gl.ARRAY_BUFFER, mesh.positions);
    this.floor = upload(gl.ARRAY_BUFFER, new Float32Array([-4,-3,-.001,4,-3,-.001,-4,3,-.001,4,3,-.001]));
    upload(gl.ELEMENT_ARRAY_BUFFER, mesh.indices);
    this.count = mesh.indices.length;
    gl.enableVertexAttribArray(this.point);
    function texture(filter) {
      const tex = gl.createTexture();
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, filter);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, filter);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      return tex;
    }
    this.appearance = texture(gl.LINEAR);
    gl.activeTexture(gl.TEXTURE2);
    this.raisedAppearance = texture(gl.LINEAR);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array(4));
    gl.uniform1i(gl.getUniformLocation(program,"elevations"),2);
    gl.activeTexture(gl.TEXTURE1);
    this.depthTexture = texture(gl.NEAREST);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,896,408,0,gl.RGBA,gl.UNSIGNED_BYTE,null);
    this.depthBuffer = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER,this.depthBuffer);
    gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,this.depthTexture,0);
    gl.bindRenderbuffer(gl.RENDERBUFFER,gl.createRenderbuffer());
    gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_COMPONENT16,896,408);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,gl.getParameter(gl.RENDERBUFFER_BINDING));
    if (gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE) throw new Error("Depth views unavailable");
    gl.bindFramebuffer(gl.FRAMEBUFFER,null);
    gl.uniform1i(gl.getUniformLocation(program,"depthViews"),1);
    gl.activeTexture(gl.TEXTURE0);
    this.sector = -1;
    gl.pixelStorei(gl.UNPACK_PREMULTIPLY_ALPHA_WEBGL, true);
    this.maxTexture = gl.getParameter(gl.MAX_TEXTURE_SIZE);
    gl.enable(gl.DEPTH_TEST);
  }
  texture(img, raised=false) {
    const gl = this.gl;
    const rows=raised ? this.camera.extraRows : 6;
    if (img.width > this.maxTexture || img.height > this.maxTexture) {
      const reduced = document.createElement("canvas");
      const scale = Math.min(this.maxTexture/img.width, this.maxTexture/img.height);
      reduced.width = 6*Math.floor(img.width*scale/6);
      reduced.height = rows*Math.floor(img.height*scale/rows);
      reduced.getContext("2d").drawImage(img,0,0,reduced.width,reduced.height);
      img = reduced;
    }
    gl.activeTexture(raised ? gl.TEXTURE2 : gl.TEXTURE0);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,img);
    gl.uniform2f(raised ? this.u.elevatedInset : this.u.inset, 3/img.width, rows*.5/img.height);
    gl.activeTexture(gl.TEXTURE0);
    if (raised) this.hasElevations=true;
    return true;
  }
  resize(width, height) {
    const density = Math.min(window.devicePixelRatio || 1, 1.5);
    const w = Math.max(2, Math.min(1120, Math.round(Math.min(width, height*1120/510)*density)));
    const h = Math.round(w*510/1120);
    if (this.canvas.width !== w || this.canvas.height !== h) {
      this.canvas.width = w;
      this.canvas.height = h;
    }
    this.gl.viewport(0,0,w,h);
  }
  draw(angle,tilt=0) {
    const gl = this.gl, u = this.u;
    const view=this.camera.view(angle,tilt,this.hasElevations);
    const key=view.sources.map(s=>s.key).join("/");
    function pointCamera(pose) {
      gl.uniform4f(u.camera,pose.sa,pose.ca,pose.sp,pose.cp);
      gl.uniform1f(u.distanceToCamera,pose.distance);
    }
    // Reject a source photograph where a closer part of the car would occlude the point.
    // Source depths are reused while the camera stays between the same photographs.
    if (this.sector !== key) {
      const sources=[], tiles=[], ranges=[];
      for (let i=0;i<4;i++) {
        const s=view.sources[i] || view.sources[0], p=s.pose;
        sources.push(p.sa,p.ca,p.sp,p.cp);
        tiles.push(s.x/6,s.y/s.rows,(s.raised?-1:1)/6,1/s.rows);
        ranges.push(p.distance);
      }
      gl.uniform4fv(u["sources[0]"],sources);
      gl.uniform4fv(u["tiles[0]"],tiles);
      gl.uniform4fv(u.ranges,ranges);
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D,this.appearance);
      gl.bindFramebuffer(gl.FRAMEBUFFER,this.depthBuffer);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.uniform1f(u.depthPass,1);
      gl.bindBuffer(gl.ARRAY_BUFFER,this.body);
      gl.vertexAttribPointer(this.point,3,gl.FLOAT,false,0,0);
      for (let side=0; side<view.sources.length; side++) {
        gl.viewport((side%2)*448,Math.floor(side/2)*204,448,204);
        pointCamera(view.sources[side].pose);
        gl.drawElements(gl.TRIANGLES,this.count,gl.UNSIGNED_SHORT,0);
      }
      gl.bindFramebuffer(gl.FRAMEBUFFER,null);
      gl.viewport(0,0,this.canvas.width,this.canvas.height);
      gl.uniform1f(u.depthPass,0);
      gl.bindTexture(gl.TEXTURE_2D,this.depthTexture);
      gl.activeTexture(gl.TEXTURE0);
      this.sector = key;
    }
    pointCamera(view.camera);
    const w=view.weights;
    gl.uniform4f(u.weights,w[0],w[1],w[2]||0,w[3]||0);
    gl.uniform1f(u.softenShadow,Math.min(1,Math.abs(tilt)/12));
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.floor);
    gl.vertexAttribPointer(this.point,3,gl.FLOAT,false,0,0);
    gl.uniform1f(u.ground,1);
    gl.depthMask(false);
    if (this.camera.rig.target[2]+view.camera.sp*view.camera.distance>0) gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
    gl.depthMask(true);
    gl.bindBuffer(gl.ARRAY_BUFFER,this.body);
    gl.vertexAttribPointer(this.point,3,gl.FLOAT,false,0,0);
    gl.uniform1f(u.ground,0);
    gl.drawElements(gl.TRIANGLES,this.count,gl.UNSIGNED_SHORT,0);
  }
}
