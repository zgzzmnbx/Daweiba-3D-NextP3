import {
  AgXToneMapping, BufferAttribute, BufferGeometry, Color, DataTexture, DoubleSide,
  EquirectangularReflectionMapping, HalfFloatType, LinearFilter, LinearMipmapLinearFilter,
  Mesh, MeshBasicMaterial, MeshPhysicalMaterial, NoColorSpace, PerspectiveCamera, PlaneGeometry,
  PMREMGenerator, RectAreaLight, RepeatWrapping, RGBAFormat, Scene, ShaderChunk, SRGBColorSpace, Texture,
  Vector3, WebGLRenderer
} from "three";
import { HDRLoader } from "three/addons/loaders/HDRLoader.js";
import { RectAreaLightUniformsLib } from "three/addons/lights/RectAreaLightUniformsLib.js";
import { unzlibSync } from "three/addons/libs/fflate.module.js";

function bytes(encoded) {
  const str=atob(encoded), raw=new Uint8Array(str.length);
  for(let i=0;i<str.length;i++) raw[i]=str.charCodeAt(i);
  return raw;
}

async function imageTexture(data,mime) {
  const image=new Image();
  image.src="data:"+mime+";base64,"+data;
  await image.decode();
  const texture=new Texture(image);
  texture.colorSpace=SRGBColorSpace;
  texture.needsUpdate=true;
  return texture;
}

function geometry(buffer,batch) {
  const n=batch.count, stride=batch.uv?8:6;
  const columns=new Int16Array(buffer,batch.vertex,stride*n);
  const positions=new Float32Array(3*n), normals=new Int16Array(3*n);
  const uv=batch.uv?new Float32Array(2*n):null;
  for(let col=0;col<stride;col++) {
    let value=0;
    for(let i=0;i<n;i++) {
      value=(value+columns[col*n+i])<<16>>16;
      if(col<3) positions[3*i+col]=value*.0001;
      else if(col<6) normals[3*i+col-3]=value;
      else uv[2*i+col-6]=value/32767;
    }
  }
  const mesh=new BufferGeometry();
  mesh.setAttribute("position",new BufferAttribute(positions,3));
  mesh.setAttribute("normal",new BufferAttribute(normals,3,true));
  mesh.setAttribute("p7Occlusion",new BufferAttribute(new Uint8Array(buffer,batch.occlusion,n),1,true));
  mesh.setAttribute("p7KeyLights",new BufferAttribute(new Uint8Array(buffer,batch.keyLights,4*n),4,true));
  mesh.setAttribute("p7FillLight",new BufferAttribute(new Uint8Array(buffer,batch.fillLight,n),1,true));
  if(uv) mesh.setAttribute("uv",new BufferAttribute(uv,2));
  const IndexType=n>65535?Uint32Array:Uint16Array;
  mesh.setIndex(new BufferAttribute(new IndexType(buffer,batch.index,batch.indices),1));
  mesh.computeBoundingSphere();
  return mesh;
}

// A mipmapped, object-space roughness texture varies the metallic base beneath the smooth clearcoat.
function grainTexture() {
  const size=128, pixels=new Uint8Array(size*size*4);
  let random=7141;
  for(let i=0;i<pixels.length;i+=4) {
    random=(Math.imul(1664525,random)+1013904223)>>>0;
    pixels[i]=pixels[i+1]=pixels[i+2]=random>>>24;
    pixels[i+3]=255;
  }
  const texture=new DataTexture(pixels,size,size,RGBAFormat);
  texture.colorSpace=NoColorSpace;
  texture.wrapS=texture.wrapT=RepeatWrapping;
  texture.generateMipmaps=true;
  texture.minFilter=LinearMipmapLinearFilter;
  texture.magFilter=LinearFilter;
  texture.needsUpdate=true;
  return texture;
}

function physicalMaterial(name,desc,model,screen,grain) {
  const mat=new MeshPhysicalMaterial({
    name,color:new Color().fromArray(desc.color),metalness:desc.metal,roughness:desc.rough,
    clearcoat:desc.coat,clearcoatRoughness:desc.coatRough,ior:desc.ior,
    specularIntensity:Math.min(1,2*desc.specular),side:DoubleSide,
    emissive:new Color().fromArray(desc.emission),emissiveIntensity:desc.strength,
    opacity:desc.opacity,transparent:desc.opacity<1,depthWrite:desc.opacity===1
  });
  if(desc.opacity<1) mat.forceSinglePass=true;
  if(name==="22 · Centre display") {
    mat.map=mat.emissiveMap=screen;
    mat.color.setRGB(1,1,1);
    mat.emissive.setRGB(1,1,1);
  }
  const surface=desc.opacity<1?(name.startsWith("02 ·")||name.startsWith("26 ·")?"rakedGlass":"sideGlass"):
    name===model.paintMaterial?"paint":name.startsWith("21 ·")?"cabin":name.startsWith("07 ·")?"rubber":
    name.startsWith("10 ·")||name.includes("machined face")?"alloy":"plain";
  mat.customProgramCacheKey=()=>surface;
  mat.onBeforeCompile=shader=>{
    shader.vertexShader=shader.vertexShader.replace("#include <common>",
      "#include <common>\nattribute float p7Occlusion; attribute vec4 p7KeyLights; attribute float p7FillLight; varying vec2 p7AOFill; varying vec4 p7Lights; varying vec3 p7Position;")
      .replace("#include <begin_vertex>","#include <begin_vertex>\np7AOFill=vec2(p7Occlusion,p7FillLight); p7Lights=p7KeyLights; p7Position=position;");
    shader.fragmentShader=shader.fragmentShader.replace("#include <common>",
      "#include <common>\nvarying vec2 p7AOFill; varying vec4 p7Lights; varying vec3 p7Position; uniform sampler2D p7Grain;");
    shader.fragmentShader=shader.fragmentShader.replace("#include <lights_fragment_begin>",
      ShaderChunk.lights_fragment_begin.replace("rectAreaLight = rectAreaLights[ i ];",`
        rectAreaLight = rectAreaLights[ i ];
        #if UNROLLED_LOOP_INDEX < 4
          rectAreaLight.color *= p7Lights[UNROLLED_LOOP_INDEX];
        #else
          rectAreaLight.color *= p7AOFill.y;
        #endif`));
    shader.fragmentShader=shader.fragmentShader.replace("#include <aomap_fragment>",`
      #include <aomap_fragment>
      float p7AO=p7AOFill.x;
      reflectedLight.indirectDiffuse *= mix(${surface==="cabin"?"0.014":"0.27"},1.0,p7AO);
      reflectedLight.indirectSpecular *= mix(${surface==="cabin"?"0.025":"0.42"},1.0,p7AO);
      #ifdef USE_CLEARCOAT
        clearcoatSpecularIndirect *= mix(0.65,1.0,p7AO);
      #endif`);
    if(desc.opacity<1) {
      // Match Blender's angle-dependent tint and its two different laminate reflection strengths.
      const weight=surface==="rakedGlass"?.66:.15;
      shader.fragmentShader=shader.fragmentShader.replace("#include <opaque_fragment>",`
        float facing=1.0-clamp(dot(normal,normalize(vViewPosition)),0.0,1.0);
        vec3 laminate=mix(vec3(0.003,0.007,0.012),vec3(0.014,0.027,0.044),facing);
        outgoingLight=mix(laminate,outgoingLight,${weight.toFixed(2)});
        #include <opaque_fragment>`);
    } else if(surface==="rubber"||surface==="alloy"||surface==="paint") {
      shader.uniforms.p7Grain={value:grain};
      const textureScale=surface==="rubber"?3.4:surface==="alloy"?8.0:5.0;
      const variation=surface==="rubber"?.095:surface==="alloy"?.045:.052;
      shader.fragmentShader=shader.fragmentShader.replace("#include <roughnessmap_fragment>",`
        #include <roughnessmap_fragment>
        vec2 grainUV=(p7Position.xy+vec2(0.53,0.79)*p7Position.z)*${textureScale.toFixed(2)};
        float grainValue=texture2D(p7Grain,grainUV).r-0.5;
        roughnessFactor=clamp(roughnessFactor+grainValue*${variation.toFixed(3)},0.045,1.0);`);
    }
  };
  return mat;
}

class LiveVehicle {
  constructor(canvas,context,model) {
    this.canvas=canvas;
    this.model=model;
    this.renderer=new WebGLRenderer({canvas,context,alpha:true,antialias:true,premultipliedAlpha:true});
    this.renderer.outputColorSpace=SRGBColorSpace;
    this.renderer.toneMapping=AgXToneMapping;
    this.renderer.toneMappingExposure=1;
    this.renderer.setClearColor(0,0);
    this.scene=new Scene();
    this.rig=model.camera;
    this.orbit=new P7OrbitCamera(this.rig);
    const [x,y,z]=this.rig.target;
    this.target=new Vector3(x,z,-y);
    this.camera=new PerspectiveCamera(2*Math.atan(1/(this.rig.focalScale*1120/510))*180/Math.PI,1120/510,.5,100);
    this.materials=new Map();
    this.wheels={stock:[],cross:[]};
    this.textures=[];
  }
  async build(studio) {
    const [screen,contact]=await Promise.all([imageTexture(studio.screen,"image/jpeg"),imageTexture(studio.shadow,"image/png")]);
    const grain=grainTexture();
    this.textures.push(screen,contact,grain);
    const hdr=new HDRLoader().setDataType(HalfFloatType).parse(bytes(studio.environment).buffer);
    const map=new DataTexture(hdr.data,hdr.width,hdr.height,RGBAFormat,hdr.type);
    map.mapping=EquirectangularReflectionMapping;
    map.flipY=hdr.flipY;map.colorSpace=hdr.colorSpace;map.minFilter=map.magFilter=LinearFilter;map.needsUpdate=true;
    const filter=new PMREMGenerator(this.renderer);
    try {this.sky=filter.fromEquirectangular(map);} finally {map.dispose();filter.dispose();}
    this.scene.environment=this.sky.texture;
    RectAreaLightUniformsLib.init();
    for(const source of studio.lights) {
      const brightness=source.power/(Math.PI*source.width*source.height);
      const light=new RectAreaLight(new Color().fromArray(source.color),brightness,source.width,source.height);
      light.position.fromArray(source.position);
      light.up.fromArray(source.up);
      light.lookAt(light.position.clone().add(new Vector3().fromArray(source.forward)));
      this.scene.add(light);
    }
    const unpacked=unzlibSync(bytes(this.model.buffer));
    const buffer=unpacked.byteOffset===0?unpacked.buffer:unpacked.slice().buffer;
    for(const batch of this.model.batches) {
      if(!this.materials.has(batch.material)) this.materials.set(batch.material,physicalMaterial(
        batch.material,this.model.materials[batch.material],this.model,screen,grain));
      const part=geometry(buffer,batch);
      const mesh=new Mesh(part,this.materials.get(batch.material));
      mesh.name=batch.pane||batch.material;
      if(batch.pane) {
        // Give each transparent pane its own centre for back-to-front sorting.
        const centre=part.boundingSphere.center.clone();
        part.translate(-centre.x,-centre.y,-centre.z);mesh.position.copy(centre);
      }
      if(batch.wheel!=="both") {
        this.wheels[batch.wheel].push(mesh);
        mesh.visible=batch.wheel==="stock";
      }
      this.scene.add(mesh);
    }
    const shadowMaterial=new MeshBasicMaterial({map:contact,color:0x000000,transparent:true,
      depthWrite:false,opacity:.84,toneMapped:false});
    shadowMaterial.onBeforeCompile=shader=>{
      shader.fragmentShader=shader.fragmentShader.replace("#include <map_fragment>",`
        #include <map_fragment>
        vec2 edge=min(vMapUv,1.0-vMapUv);
        diffuseColor.a*=smoothstep(0.0,0.16,edge.x)*smoothstep(0.0,0.20,edge.y);`);
    };
    this.floor=new Mesh(new PlaneGeometry(...studio.floorSize),shadowMaterial);
    this.floor.rotation.x=-Math.PI/2;this.floor.position.y=-.0015;this.floor.renderOrder=-1;
    this.scene.add(this.floor);
  }
  appearance(paint,lights,wheel) {
    const values=this.model.paints[paint],mat=this.materials.get(this.model.paintMaterial);
    mat.color.fromArray(values[0]);
    [mat.metalness,mat.roughness,mat.clearcoat,mat.clearcoatRoughness]=values.slice(1);
    for(const [name,p] of Object.entries(this.model.lamps[lights?"on":"off"])) {
      const lamp=this.materials.get(name);
      lamp.color.fromArray(p.color);lamp.emissive.fromArray(p.emission);lamp.emissiveIntensity=p.strength;
    }
    for(const [style,meshes] of Object.entries(this.wheels)) for(const m of meshes) m.visible=style===wheel;
  }
  resize(width,height,pixels) {
    const ratio=pixels||window.devicePixelRatio||1;
    const w=Math.max(2,Math.min(3584,this.renderer.capabilities.maxTextureSize,Math.round(Math.min(width,height*1120/510)*ratio)));
    const h=Math.max(1,Math.round(w*510/1120));
    if(this.canvas.width!==w||this.canvas.height!==h)this.renderer.setSize(w,h,false);
  }
  draw(yaw,tilt) {
    const p=this.orbit.pose(yaw,this.orbit.level+tilt);
    this.camera.position.set(this.target.x+p.distance*p.sa*p.cp,this.target.y+p.distance*p.sp,
      this.target.z+p.distance*p.ca*p.cp);
    this.camera.lookAt(this.target);
    this.floor.visible=this.camera.position.y>0;
    this.renderer.render(this.scene,this.camera);
  }
  dispose() {
    this.scene.traverse(o=>{if(o.isMesh)o.geometry.dispose();});
    this.materials.forEach(m=>m.dispose());
    this.floor?.material.dispose();
    this.sky?.dispose();
    this.textures.forEach(t=>t.dispose());
    this.renderer.dispose();
  }
}

async function create(canvas,context,model,studio) {
  if(model.format!==2 || studio.lights.length!==5) throw new Error("Incompatible P7 studio or geometry");
  const vehicle=new LiveVehicle(canvas,context,model);
  try {await vehicle.build(studio);return vehicle;} catch(error) {vehicle.dispose();throw error;}
}

window.P7OrbitAsset("vehicle-engine",{create});
