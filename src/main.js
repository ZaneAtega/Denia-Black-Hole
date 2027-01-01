import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {FBXLoader} from 'three/addons/loaders/FBXLoader.js';
import {display,VERT} from './display.js';
import {createSparkles} from './sparkles.js';

const renderer=new THREE.WebGLRenderer(); document.body.appendChild(renderer.domElement);
const scene=new THREE.Scene(), camera=new THREE.PerspectiveCamera(40,1,0.1,200);
camera.position.set(0,0,12); new OrbitControls(camera,renderer.domElement);
const text=u=>fetch(u).then(r=>{if(!r.ok)throw new Error(u);return r.text()});
const cache={}, res=new THREE.Vector2();
const tex=(file,linear)=>cache[file+linear]??=new THREE.TextureLoader().loadAsync(file).then(t=>{
  t.wrapS=t.wrapT=THREE.RepeatWrapping;
  t.anisotropy=renderer.capabilities.getMaxAnisotropy();
  // No texture JSONs supplied: colour textures assumed sRGB, normal/flow maps linear.
  if(!linear)t.colorSpace=THREE.SRGBColorSpace;
  return t;});

const config=await (await fetch('src/layers.json')).json();
const vert=await text('src/shaders/layer.vert.glsl');
// Calibrated by eye-level measurement against reference.png; not part of the Blender data. 1.0 = the material as authored.
const BACKGROUND_GAIN=0.65;
const ORDER={protal:0,base:0,bg:1,halo:2,disk:3,ring:4}, meshes=[], sparkleLook={};
for(const [version,layers] of Object.entries(config)){
  for(const l of layers){
    if(l.name==='protal'&&version!=='SH') continue; // one shared background
    let geo=new THREE.PlaneGeometry(2,2);
    if(l.mesh){ const fbx=await new FBXLoader().loadAsync(l.mesh); fbx.traverse(o=>{if(o.isMesh)geo=o.geometry}); }
    geo.setAttribute('aUv1',geo.attributes.uv1||geo.attributes.uv2||geo.attributes.uv);
    const t=l.textures;
    const uniforms={uTime:{value:0},uRes:{value:res},uParticle:{value:0},uFull:{value:['protal','base','bg'].includes(l.name)?1:0},
      uColor:{value:new THREE.Vector4(...l.color.map((c,i)=>l.name==='protal'&&i<3?c*BACKGROUND_GAIN:c))},uDyn0:{value:new THREE.Vector4(...l.dyn0)},uDyn1:{value:new THREE.Vector4(...l.dyn1)},
      uQuat:{value:new THREE.Vector4(...l.quat)},uScale:{value:new THREE.Vector3(...l.scale)}};
    for(const k of ['Base','Second','Mask','Dissolve','Noise']) uniforms['t'+k]={value:await tex(t[k],k==='Noise')};
    const mesh=new THREE.Mesh(geo,new THREE.ShaderMaterial({uniforms,vertexShader:vert,
      fragmentShader:await text(`src/shaders/${l.name}.frag.glsl`),
      transparent:true,depthTest:false,depthWrite:false,side:THREE.DoubleSide,
      blending:THREE.CustomBlending,blendSrc:THREE.OneFactor,blendDst:THREE.SrcAlphaFactor,blendSrcAlpha:THREE.ZeroFactor,blendDstAlpha:THREE.OneFactor}));
    // the 360003_Liudong1 layer is the sparkle particle's material, not a background
    if(l.name==='base'){ sparkleLook[version]={material:mesh.material,geometry:geo}; continue; }
    mesh.renderOrder=ORDER[l.name]; mesh.frustumCulled=false; mesh.userData={version,name:l.name};
    scene.add(mesh); meshes.push(mesh);
  }
}

// SH is shown by default (closest to close-up.mp4). R swaps Liexi01's Protal background for the SH/SH02 planes.
let shown='SH', background='protal';
function show(){ for(const m of meshes){ const {version,name}=m.userData, v=shown==='both'||shown===version;
  m.visible=name==='protal'?background==='protal':name==='bg'?background==='planes'&&v:v; }}
show();

// Sparkles: one pool per buff, following the same 1/2/3 switches. P toggles them.
const sparkleData=await (await fetch('src/sparkles.json')).json();
const sparkles=Object.entries(sparkleLook).map(([version,l])=>[version,createSparkles(sparkleData,l.material,l.geometry,scene)]);
let sparklesOn=true;

// Display stage: the toolkit's bloom and tone curve (display.js)
const hdr=new THREE.WebGLRenderTarget(1,1,{type:THREE.HalfFloatType,samples:4,depthBuffer:false});
const quad=new THREE.Mesh(new THREE.PlaneGeometry(2,2)), flat=new THREE.Scene().add(quad), mats={}, targets=[];
quad.frustumCulled=false;
function run(src,values,target){
  const m=mats[src]??=new THREE.ShaderMaterial({vertexShader:VERT,fragmentShader:src,depthTest:false,depthWrite:false,
    uniforms:Object.fromEntries(Object.keys(values).map(k=>[k,{value:null}]))});
  for(const [k,v] of Object.entries(values)) m.uniforms[k].value=v?.isWebGLRenderTarget?v.texture:Array.isArray(v)?new THREE.Vector2(...v):v;
  quad.material=m; renderer.setRenderTarget(target); renderer.render(flat,camera);
}
let used=0;
const make=n=>{const t=targets[used++]??=new THREE.WebGLRenderTarget(1,1,{type:THREE.HalfFloatType,depthBuffer:false});
  const w=Math.ceil(res.x/n),h=Math.ceil(res.y/n); if(t.width!==w||t.height!==h)t.setSize(w,h); return t;};

function resize(){ renderer.setSize(innerWidth,innerHeight); 
  renderer.getDrawingBufferSize(res); hdr.setSize(res.x,res.y); camera.aspect=innerWidth/innerHeight; camera.updateProjectionMatrix(); }
addEventListener('resize',resize); resize();
addEventListener('keydown',e=>{const k=e.key.toLowerCase();
  if('123'.includes(k)){shown={1:'SH',2:'SH02',3:'both'}[k];show();}
  if(k==='p')sparklesOn=!sparklesOn;
  if(k==='r'){background=background==='protal'?'planes':'protal';show();}});
const clock=new THREE.Clock();
renderer.setAnimationLoop(()=>{const t=clock.getElapsedTime();
  for(const o of meshes) o.material.uniforms.uTime.value=t; used=0; for(const [version,update] of sparkles) update(t,version,sparklesOn&&(shown==='both'||shown===version));
  renderer.setRenderTarget(hdr); renderer.render(scene,camera); display(run,make,hdr,res.x,res.y);});

// debug: press I to show only the background, press again to restore
let isolate = false, sparklesBefore = true;
addEventListener('keydown', e => {
  if (e.key.toLowerCase() !== 'i') return;
  isolate = !isolate;
  if (isolate) {
    sparklesBefore = sparklesOn;
    sparklesOn = false;
    for (const m of meshes) m.visible = m.userData.name === 'protal';
  } else {
    sparklesOn = sparklesBefore;
    show();
  }
});
