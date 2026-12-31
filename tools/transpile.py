import sys,pickle,json
sys.path.insert(0,'tools')
from resolve import resolve
from iface import interface
T,M=pickle.load(open('Compendium.pkl','rb'))
MAT=M['WW_ES_Master']
K=lambda x:not isinstance(x,str)
def lit(v):
    if isinstance(v,(list,tuple)): return 'vec3(%s)'%','.join(lit(float(a)) for a in v[:3])
    s='%.7g'%float(v); return s if ('.' in s or 'e' in s) else s+'.0'
def S(x): return x[0] if isinstance(x[0],str) else lit(x[0])
def cv(x,t):
    v,s=x
    if (s=='f')==(t=='f'): return (v,t)
    if t=='f':
        if K(v): return (sum(a*b for a,b in zip(v,[.2126,.7152,.0722] if s=='c' else [1/3]*3)),'f')
        return ('dot(%s,%s)'%(v,'vec3(.2126,.7152,.0722)' if s=='c' else 'vec3(1.0/3.0)'),'f')
    return ([float(v)]*3 if K(v) else 'vec3(%s)'%v,t)
class Gen:
    def __init__(s): s.code=[];s.n=0;s.dyn=set()
    def var(s,expr,t):
        s.n+=1; nm='v%d'%s.n; s.code.append('%s %s=%s;'%('float' if t=='f' else 'vec3',nm,expr)); return (nm,t)
class Tree:
    def __init__(s,g,nodes,env): s.g=g;s.N={n['name']:n for n in nodes};s.env=env;s.memo={}
    def inp(s,n,i,t=None):
        k=n['inputs'][i] if isinstance(i,int) else next(x for x in n['inputs'] if x['id']==i)
        if k.get('from'): x=s.out(*k['from'][0][:2])
        else:
            v=k['v']; ty=k['t']
            x=((v[:3],'c' if 'Color' in ty else 'v') if isinstance(v,list) else (float(v or 0),'f'))
        return cv(x,t) if t else x
    def out(s,name,sid):
        key=(name,sid)
        if key not in s.memo: s.memo[key]=s.node(s.N[name],sid)
        return s.memo[key]
    def op(s,expr,args,t,fold):
        if all(K(a[0]) for a in args):
            try: return (fold(*[a[0] for a in args]),t)
            except ZeroDivisionError: return (0.0 if t=='f' else [0.0]*3,t)
        return s.g.var(expr.format(*[S(a) for a in args]),t)
    def node(s,n,sid):
        g=s.g;ty=n['type'].replace('ShaderNode','').replace('Node','');idx=[o['id'] for o in n['outputs']].index(sid)
        if n['mute']:
            f=next((i for i in n['inputs'] if i.get('from')),None); return s.out(*f['from'][0][:2])
        if ty=='Reroute': return s.inp(n,0)
        if ty=='GroupInput': return s.env[sid]() if sid in s.env else (0.0,'f')
        if ty=='Group':
            sub=T[n['id'][2:]]; env={}
            for i in n['inputs']:
                env[i['id']]=(lambda i=i:s.inp(n,i['id']))
            child=Tree(g,sub,env); o=next(x for x in sub if x['type']=='NodeGroupOutput')
            return child.inp(o,sid)
        if ty=='Value': v=n['outputs'][0]['v']; return (float(v),'f')
        if ty=='RGB': return (n['outputs'][0]['v'][:3],'c')
        if ty=='Math':
            o=n['c1'];A=lambda i:s.inp(n,i,'f')
            a=A(0)
            if o==2:
                if a[0]==0: return (0.0,'f')
                b=A(1)
                if b[0]==0: return (0.0,'f')
                if a[0]==1: r=b
                elif b[0]==1: r=a
                else: r=s.op('{0}*{1}',[a,b],'f',lambda x,y:x*y)
            elif o==0:
                b=A(1); r=b if a[0]==0 else a if b[0]==0 else s.op('{0}+{1}',[a,b],'f',lambda x,y:x+y)
            else:
                import math
                un={4:('sin({0})',math.sin),5:('cos({0})',math.cos),18:('abs({0})',abs),20:('floor({0})',math.floor),22:('fract({0})',lambda x:x-math.floor(x)),23:('sqrt(max({0},0.0))',lambda x:math.sqrt(max(x,0))),
                    25:('sign({0})',lambda x:(x>0)-(x<0)),14:('floor({0}+0.5)',lambda x:math.floor(x+.5)),27:('radians({0})',math.radians)}
                bi={1:('{0}-{1}',lambda x,y:x-y),3:('({1}==0.0?0.0:{0}/{1})',lambda x,y:x/y),10:('pow(max({0},0.0),{1})',lambda x,y:max(x,0)**y),12:('min({0},{1})',min),13:('max({0},{1})',max),
                    15:('step({0},{1})*(1.0-step({1},{0}))',lambda x,y:float(x<y)),16:('step({1},{0})*(1.0-step({0},{1}))',lambda x,y:float(x>y)),17:('mod({0},{1})',math.fmod),19:('atan({0},{1})',math.atan2)}
                if o in un: r=s.op(un[o][0],[a],'f',un[o][1])
                elif o in bi: r=s.op(bi[o][0],[a,A(1)],'f',bi[o][1])
                elif o==36: r=s.op('{0}*{1}+{2}',[a,A(1),A(2)],'f',lambda x,y,z:x*y+z)
                else: raise Exception('math %d %s'%(o,n['name']))
            if n['c2']&1: r=s.op('clamp({0},0.0,1.0)',[r],'f',lambda x:min(max(x,0),1))
            return r
        if ty=='VectorMath':
            o=n['c1'];A=lambda i:s.inp(n,i,'v');a=A(0)
            z=lambda f:(lambda *v:[f(*p) for p in zip(*v)])
            bi={0:('{0}+{1}',lambda x,y:x+y),1:('{0}-{1}',lambda x,y:x-y),2:('{0}*{1}',lambda x,y:x*y),3:('{0}/max({1},vec3(1e-9))',lambda x,y:x/y if y else 0),18:('min({0},{1})',min),19:('max({0},{1})',max)}
            if o in bi:
                b=A(1)
                if o==2 and (a[0]==[0]*3 or b[0]==[0]*3): return ([0.0]*3,'v')
                if o==2 and a[0]==[1]*3: return b
                if o==2 and b[0]==[1]*3: return a
                if o==0 and a[0]==[0]*3: return b
                if o in(0,1) and b[0]==[0]*3: return a
                return s.op(bi[o][0],[a,b],'v',z(bi[o][1]))
            if o==10:
                k=s.inp(n,3,'f')
                return a if k[0]==1 else s.op('{0}*{1}',[a,k],'v',lambda v,f:[x*f for x in v])
            if o==7: return s.op('dot({0},{1})',[a,A(1)],'f',lambda x,y:sum(p*q for p,q in zip(x,y)))
            if o==26: return s.op('{0}*{1}+{2}',[a,A(1),A(2)],'v',z(lambda x,y,w:x*y+w))
            if o==16: return s.op('fract({0})',[a],'v',z(lambda x:x%1))
            if o==13: return s.op('floor({0})',[a],'v',z(lambda x:x//1))
            if o==17: return s.op('abs({0})',[a],'v',z(abs))
            if o==9: return s.op('length({0})',[a],'f',lambda v:sum(x*x for x in v)**.5)
            if o==11: return s.op('normalize({0})',[a],'v',lambda v:[x/((sum(y*y for y in v)**.5) or 1) for x in v])
            raise Exception('vmath %d %s'%(o,n['name']))
        if ty=='Mix':
            st=n['storage'][1];dt=st['data_type'];t={0:'f',1:'v',2:'c'}[dt]
            ids=[i['id'] for i in n['inputs']]
            sfx='Float' if t=='f' else 'Vector' if t=='v' else 'Color'
            a=lambda:s.inp(n,'A_'+sfx,t); b=lambda:s.inp(n,'B_'+sfx,t)
            f=s.inp(n,'Factor_Vector','v') if (t=='v' and st.get('factor_mode')==1) else s.inp(n,'Factor_Float','f')
            if K(f[0]) and st.get('clamp_factor'): f=(min(max(f[0],0),1) if f[1]=='f' else f[0],f[1])
            blend=st.get('blend_type',0) if t=='c' else 0
            if K(f[0]) and f[0] in(0,[0,0,0]): return a()
            x,y=a(),b()
            if blend==0:
                if K(f[0]) and f[0] in(1,[1,1,1]): return y
                if x==y: return x
                return s.op('mix({0},{1},{2})',[x,y,f],t,lambda p,q,k:p+(q-p)*k if t=='f' else [i+(j-i)*(k if not isinstance(k,list) else k[c]) for c,(i,j) in enumerate(zip(p,q))])
            e={1:'mix({0},{0}+{1},{2})',2:'mix({0},{0}*{1},{2})',4:'mix({0},vec3(1.0)-(vec3(1.0)-{0})*(vec3(1.0)-{1}),{2})'}
            if blend not in e: raise Exception('blend %d %s'%(blend,n['name']))
            return g.var(e[blend].format(S(x),S(y),S(f)),t)
        if ty=='Clamp': return s.op('clamp({0},{1},{2})',[s.inp(n,i,'f') for i in (0,1,2)],'f',lambda v,l,h:min(max(v,l),h))
        if ty=='SeparateXYZ' or ty=='SeparateColor':
            v=s.inp(n,0,'v')
            return (v[0][idx],'f') if K(v[0]) else g.var('%s.%s'%(v[0],'xyz'[idx]),'f')
        if ty in('CombineXYZ','CombineColor'):
            return s.op('vec3({0},{1},{2})',[s.inp(n,i,'f') for i in (0,1,2)],'v' if ty=='CombineXYZ' else 'c',lambda *a:list(a))
        if ty=='VectorRotate':
            v,c,ang=s.inp(n,'Vector','v'),s.inp(n,'Center','v'),s.inp(n,'Angle','f')
            if ang[0]==0: return v
            return g.var('rotZ(%s,%s,%s)'%(S(v),S(c),S(ang)),'v')
        if ty=='UVMap': return ('vec3(%s,0.0)'%('vUv1' if '1' in n['name'] else 'vUv0'),'v')
        if ty=='TexCoord': return ('vec3(gl_FragCoord.xy/uRes,0.0)','v')
        if ty=='CameraData': return ([0.0,0.0,-1.0],'v') if idx==0 else (100.0,'f')
        if ty.endswith('SceneTime'): return ('uTime','f')
        if ty=='Attribute': return ('vec3(gl_FragCoord.xy/uRes,0.0)','v') if idx==1 else (0.0,'f')
        if ty=='EvaluateClosure':
            out=n['outputs'][idx]['n']; uv={i['n']:i for i in n['inputs']}
            slot={'Base Tex':('tBase','Base UV'),'Second Tex':('tSecond','Second UV'),'Mask Tex':('tMask','Mask UV'),'Dissolve Tex':('tDissolve','Dissolve UV'),'Noise Tex':('tNoise',None)}
            key=out[:-2] if out.endswith(' A') else out; tex,un=slot[key]
            k=uv[un] if un in uv else n['inputs'][1]
            coord=s.inp(n,k['id'],'v')
            r=g.var('%s,0.0).xy'%('vec3(texture2D(%s,%s.xy)'%(tex,S(coord))),'v') if False else None
            g.n+=1; nm='t%d'%g.n; g.code.append('vec4 %s=texture2D(%s,(%s).xy);'%(nm,tex,S(coord)))
            if out.endswith(' A'): return (nm+'.a','f')
            return (nm+'.rgb','c')
        if ty=='Gamma': return s.op('pow(max({0},vec3(0.0)),vec3({1}))',[s.inp(n,0,'v'),s.inp(n,1,'f')],'c',lambda v,p:[max(x,0)**p for x in v])
        raise Exception('node %s %s'%(n['type'],n['name']))
DYN={'Dyn Base Offset':'uDyn0.x','Dyn Mask Offset':'uDyn0.y','Dyn Noise Mul':'uDyn0.z','Dyn Second Offset':'uDyn0.w','Dyn Dissolve Amount':'uDyn1.x','Dyn Edge':'uDyn1.y','Dyn Dissolve Offset':'uDyn1.z','Dyn Distortion':'uDyn1.w'}
def build(mi):
    r=resolve(mi); g=Gen(); tmpl=next(n for n in MAT if n['name']=='Group'); ids={i['id']:i for i in tmpl['inputs']}
    root=Tree(g,MAT,{})
    env={}
    for nm,idn,typ,inp,dv in interface('NG_ES_Master'):
        if not inp: continue
        v=r['vals'].get(nm,dv)
        def f(nm=nm,idn=idn,typ=typ,v=v):
            if nm in DYN: return (DYN[nm],'f')
            if nm=='ParticleColor': return ('uColor.rgb','c')
            if nm=='ParticleColor A': return ('uColor.a','f')
            if nm in('Time','UV0','UV1'): return root.inp(tmpl,idn)
            if nm in('SceneLightColor',): return ([1.0]*3,'c')
            if nm=='GlobalOpacity': return (1.0,'f')
            if nm in('Color Gain','Alpha Add'): return root.inp(tmpl,idn)
            if isinstance(v,list): return (v[:3],'c' if 'Color' in typ else 'v')
            return (float(v or 0),'f')
        env[idn]=f
    master=Tree(g,T['NG_ES_Master'],env); o=next(x for x in T['NG_ES_Master'] if x['type']=='NodeGroupOutput')
    sid={nm:idn for nm,idn,t,inp,d in interface('NG_ES_Master') if not inp}
    em=master.inp(o,sid['Emission'],'c'); al=master.inp(o,sid['Alpha'],'f')
    # NG_ES_Master: Shader = Emission(colour) + Transparent(Alpha), so Alpha is transmittance
    g.code.append('gl_FragColor=vec4(max(%s,vec3(0.0)),clamp(%s,0.0,1.0));'%(S(em),S(al)))
    head='''// GENERATED from NG_ES_Master with %s. Do not edit by hand.
precision highp float;
uniform sampler2D tBase,tSecond,tMask,tDissolve,tNoise;
uniform float uTime; uniform vec2 uRes; uniform vec4 uColor,uDyn0,uDyn1;
varying vec2 vUv0,vUv1;
vec3 rotZ(vec3 v,vec3 c,float a){float s=sin(a),k=cos(a);vec3 p=v-c;return vec3(k*p.x-s*p.y,s*p.x+k*p.y,p.z)+c;}
void main(){
'''%mi
    return head+'\n'.join(g.code)+'\n}\n', r
