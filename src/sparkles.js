// NE_Fx_Base: the sparkle dots. Trajectories, colours and sizes come from the Niagara scripts (sparkles.json).
import * as THREE from 'three';
const SLOTS=32;          // at most 20/s * 1.2 s alive
// Taken from close-up.mp4, not from the data: how large this system appears next to the black hole.
export const ORBIT_SCALE=0.27;  // world units per Unreal cm, for positions
export const DOT_SCALE=0.5;     // the same, for dot size

export function createSparkles(data,material,geometry,scene){
  const meshes=Array.from({length:SLOTS},()=>{
    const m=material.clone();
    // clone() copies textures, so point the copies back at the loaded ones
    for(const k in material.uniforms) if(material.uniforms[k].value?.isTexture||k==='uRes') m.uniforms[k]=material.uniforms[k];
    m.uniforms.uFull.value=0; m.uniforms.uParticle.value=1; m.uniforms.uOffset={value:new THREE.Vector3()};
    m.uniforms.uDyn0.value.set(0,0,1,1); m.uniforms.uDyn1.value.set(1,1,0,1); // toolkit values for unbound parameters
    const mesh=new THREE.Mesh(geometry,m); mesh.renderOrder=5; mesh.frustumCulled=false; scene.add(mesh); return mesh;
  });
  return function update(time,version,visible){
    for(const m of meshes) m.visible=false;
    if(!visible) return;
    const list=data.particles[version], last=Math.floor(time*data.rate);
    for(let n=last;n>=0&&n>last-SLOTS;n--){
      const p=list[(n*37)%list.length], age=time-n/data.rate;
      if(age>=p.life) continue;
      const f=Math.min(age*data.fps,p.frames.length-1), i=Math.floor(f), j=Math.min(i+1,p.frames.length-1);
      const [x,y,z,size,r,g,b,a]=p.frames[i].map((v,c)=>v+(p.frames[j][c]-v)*(f-i));
      const mesh=meshes[n%SLOTS], u=mesh.material.uniforms;
      mesh.visible=true; u.uTime.value=age; u.uColor.value.set(r,g,b,a);
      u.uOffset.value.set(-y,z,x).multiplyScalar(ORBIT_SCALE);   // same axis mapping as the black hole meshes
      u.uScale.value.setScalar(Math.max(size,0)*100*DOT_SCALE); // plane is 1 m, i.e. 100 cm, half width
    }
  };
}
