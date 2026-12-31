// Port of the toolkit's display stage: WW_GameBloom then WW_GameTonemap (default inputs, grading LUT off).
export const VERT=`varying vec2 v;void main(){v=position.xy*0.5+0.5;gl_Position=vec4(position.xy,0.0,1.0);}`;
// separable gaussian, radius r in texels of the source
export const BLUR=`precision highp float;uniform sampler2D a;uniform vec2 d;uniform float r;varying vec2 v;
void main(){vec3 s=texture2D(a,v).rgb;float n=1.0,sg=max(r/2.0,0.5);
for(int i=1;i<=32;i++){float x=float(i);if(x>ceil(r))break;float w=exp(-0.5*x*x/(sg*sg));
s+=(texture2D(a,v+d*x).rgb+texture2D(a,v-d*x).rgb)*w;n+=2.0*w;}
gl_FragColor=vec4(s/n,1.0);}`;
// a*wa + b*wb, minus threshold
export const MIX=`precision highp float;uniform sampler2D a,b;uniform float wa,wb,t;varying vec2 v;
void main(){gl_FragColor=vec4(max(texture2D(a,v).rgb-t,0.0)*wa+texture2D(b,v).rgb*wb,1.0);}`;
export const TONEMAP=`precision highp float;uniform sampler2D a,b;varying vec2 v;
void main(){vec3 x=clamp(texture2D(a,v).rgb+texture2D(b,v).rgb*0.95,0.0,65504.0);
vec3 y=clamp(((x*60.0+16.906)*x+0.64)/((x*60.0+0.79)*x+23.04)-0.027778,0.0,1.0);
gl_FragColor=vec4(pow(y,vec3(1.0/2.2)),1.0);}`;
// run(shader, uniforms, target): target null = screen. make(divisor): an HDR target at 1/divisor size.
export function display(run,make,scene,W,H){
  const k=H/1080, t={}; // bloom radii are pixel sizes, taken here as pixels of a 1080p frame
  for(const n of [1,2,4,8,16,32]) t[n]=[make(n),make(n),make(n)];
  const blur=(src,out,tmp,r,n)=>{run(BLUR,{a:src,d:[n/W,0],r},tmp);run(BLUR,{a:tmp,d:[0,n/H],r},out);return out;};
  const mix=(a,b,wa,wb,th,out)=>{run(MIX,{a,b,wa,wb,t:th},out);return out;};
  blur(scene,t[1][0],t[1][1],2*k,1);
  let src=mix(t[1][0],t[1][0],0.65,0,0.35,t[1][2]);
  for(const n of [2,4,8,16,32]) src=blur(src,t[n][0],t[n][1],1,n);
  const level=(n,size)=>blur(t[n][0],t[n][2],t[n][1],size/n*k,n);
  let acc=level(32,685.4); acc=mix(acc,acc,0.092,0,0,t[32][0]);
  for(const [n,size,w] of [[16,407,1.01],[8,106.4,0.376],[4,26.4,0.448]]) acc=mix(level(n,size),acc,w,1,0,t[n][0]);
  run(TONEMAP,{a:scene,b:acc},null);
}
