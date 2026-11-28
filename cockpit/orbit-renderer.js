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

// Project the two neighboring Cycles photographs onto the actual exterior mesh.
// Camera basis, lens and target match model/studio.py. The moving silhouette is geometric.
class P7OrbitRenderer {
  static context(canvas) {
    return canvas.getContext("webgl", {alpha:true, antialias:true, depth:true, powerPreference:"low-power", failIfMajorPerformanceCaveat:true});
  }
  constructor(canvas, mesh, gl = P7OrbitRenderer.context(canvas)) {
    if (!gl) throw new Error("WebGL unavailable");
    this.gl = gl;
    this.canvas = canvas;
    // Earlier mesh packs did not carry their camera calibration.
    const rig = mesh.rig || {radius:8.8, rise:.97, target:[-.07,0,.69], focalScale:110/36, start:-40};
    this.startAngle = rig.start;
    const vert = `
      attribute vec3 point;
      uniform vec2 camera, previous, following;
      uniform vec3 target, lens;
      varying highp vec3 projectionA, projectionB;
      vec3 project(vec3 world, vec2 bearing) {
        vec3 p = world - target;
        vec2 slope = normalize(lens.xy);
        float radial = dot(p.xy, vec2(bearing.x, -bearing.y));
        float depth = length(lens.xy) - dot(vec2(radial, p.z), slope);
        return vec3(dot(p.xy, bearing.yx) * lens.z,
          (p.z*slope.x - radial*slope.y) * lens.z * (1120.0/510.0), depth);
      }
      void main() {
        vec3 view = project(point, camera);
        gl_Position = vec4(view.xy, view.z - 2.0, view.z);
        projectionA = project(point, previous);
        projectionB = project(point, following);
      }`;
    const frag = `
      precision highp float;
      varying highp vec3 projectionA, projectionB;
      uniform sampler2D atlas, depthViews;
      uniform vec2 tileA, tileB, inset;
      uniform float fraction, ground, depthPass;
      uniform float nearDepth;
      vec4 sampleView(vec3 p, vec2 tile) {
        vec2 uv = vec2(0.5) + vec2(0.5,-0.5) * p.xy / p.z;
        if (any(lessThan(uv,vec2(0.0))) || any(greaterThan(uv,vec2(1.0)))) return vec4(0.0);
        return texture2D(atlas, (tile + clamp(uv, inset, 1.0-inset))/6.0);
      }
      float shadow(vec4 p) {
        float value = max(max(p.r,p.g),p.b) / max(p.a,0.001);
        return p.a * (1.0-smoothstep(0.008,0.035,value));
      }
      float visible(vec3 projection, float halfIndex) {
        vec2 uv = vec2(0.5) + 0.5*projection.xy/projection.z;
        if (any(lessThan(uv,vec2(0))) || any(greaterThan(uv,vec2(1)))) return 0.0;
        vec4 depth = texture2D(depthViews, vec2((halfIndex+uv.x)*0.5, uv.y));
        float metres = nearDepth + 8.0*(depth.r+depth.g/255.0);
        return 1.0 - depth.a*smoothstep(0.045,0.15,projection.z-metres);
      }
      void main() {
        if (depthPass>0.5) {
          float metres = clamp((1.0/gl_FragCoord.w-nearDepth)/8.0,0.0,0.9999);
          vec2 packedDepth = fract(metres*vec2(1.0,255.0));
          gl_FragColor = vec4(packedDepth.x-packedDepth.y/255.0,packedDepth.y,0,1);
          return;
        }
        vec4 a = sampleView(projectionA,tileA), b = sampleView(projectionB,tileB);
        float va=visible(projectionA,0.0), vb=visible(projectionB,1.0);
        if (ground > 0.5) {
          gl_FragColor = vec4(0.0,0.0,0.0,mix(shadow(a)*va,shadow(b)*vb,fraction));
          return;
        }
        float wa = (1.0-fraction)*smoothstep(0.1,0.94,a.a)*mix(0.008,1.0,va);
        float wb = fraction*smoothstep(0.1,0.94,b.a)*mix(0.008,1.0,vb);
        if (wa+wb < 0.001) discard;
        gl_FragColor = (a*wa+b*wb)/(wa+wb);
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
    gl.uniform3f(gl.getUniformLocation(program,"lens"),rig.radius,rig.rise,rig.focalScale);
    gl.uniform1f(gl.getUniformLocation(program,"nearDepth"),Math.hypot(rig.radius,rig.rise)-4);
    this.point = gl.getAttribLocation(program, "point");
    this.u = Object.fromEntries(["camera","previous","following","tileA","tileB","fraction","ground","inset","depthPass"].map(n => [n, gl.getUniformLocation(program,n)]));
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
    gl.activeTexture(gl.TEXTURE1);
    this.depthTexture = texture(gl.NEAREST);
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,896,204,0,gl.RGBA,gl.UNSIGNED_BYTE,null);
    this.depthBuffer = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER,this.depthBuffer);
    gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,this.depthTexture,0);
    gl.bindRenderbuffer(gl.RENDERBUFFER,gl.createRenderbuffer());
    gl.renderbufferStorage(gl.RENDERBUFFER,gl.DEPTH_COMPONENT16,896,204);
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
  texture(img) {
    const gl = this.gl;
    if (img.width > this.maxTexture || img.height > this.maxTexture) {
      const reduced = document.createElement("canvas");
      const scale = Math.min(this.maxTexture/img.width, this.maxTexture/img.height);
      reduced.width = 6*Math.floor(img.width*scale/6);
      reduced.height = 6*Math.floor(img.height*scale/6);
      reduced.getContext("2d").drawImage(img,0,0,reduced.width,reduced.height);
      img = reduced;
    }
    gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,img);
    gl.uniform2f(this.u.inset, 3/img.width, 3/img.height);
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
  draw(angle) {
    const gl = this.gl, u = this.u;
    const from = Math.floor(angle/10), to = (from+1)%36;
    const startAngle = this.startAngle;
    function bearing(name, deg) {
      const rad = (deg+startAngle)*Math.PI/180;
      gl.uniform2f(name, Math.sin(rad), Math.cos(rad));
    }
    // Reject a source photograph where a closer part of the car would occlude the point.
    // The two source depths are reused at every intermediate angle within this sector.
    if (this.sector !== from) {
      gl.activeTexture(gl.TEXTURE1);
      gl.bindTexture(gl.TEXTURE_2D,this.appearance);
      gl.bindFramebuffer(gl.FRAMEBUFFER,this.depthBuffer);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.uniform1f(u.depthPass,1);
      gl.bindBuffer(gl.ARRAY_BUFFER,this.body);
      gl.vertexAttribPointer(this.point,3,gl.FLOAT,false,0,0);
      for (let side=0; side<2; side++) {
        gl.viewport(side*448,0,448,204);
        bearing(u.camera,(from+side)*10);
        gl.drawElements(gl.TRIANGLES,this.count,gl.UNSIGNED_SHORT,0);
      }
      gl.bindFramebuffer(gl.FRAMEBUFFER,null);
      gl.viewport(0,0,this.canvas.width,this.canvas.height);
      gl.uniform1f(u.depthPass,0);
      gl.bindTexture(gl.TEXTURE_2D,this.depthTexture);
      gl.activeTexture(gl.TEXTURE0);
      this.sector = from;
    }
    bearing(u.camera, angle); bearing(u.previous, from*10); bearing(u.following, to*10);
    gl.uniform2f(u.tileA, from%6, Math.floor(from/6));
    gl.uniform2f(u.tileB, to%6, Math.floor(to/6));
    gl.uniform1f(u.fraction, angle/10-from);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.bindBuffer(gl.ARRAY_BUFFER, this.floor);
    gl.vertexAttribPointer(this.point,3,gl.FLOAT,false,0,0);
    gl.uniform1f(u.ground,1);
    gl.depthMask(false);
    gl.drawArrays(gl.TRIANGLE_STRIP,0,4);
    gl.depthMask(true);
    gl.bindBuffer(gl.ARRAY_BUFFER,this.body);
    gl.vertexAttribPointer(this.point,3,gl.FLOAT,false,0,0);
    gl.uniform1f(u.ground,0);
    gl.drawElements(gl.TRIANGLES,this.count,gl.UNSIGNED_SHORT,0);
  }
}
