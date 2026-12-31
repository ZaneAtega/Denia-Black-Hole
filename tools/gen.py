import sys,json,glob; sys.path.insert(0,'tools')
from transpile import build
from vvm import *
O='/mnt/user-data/outputs/blackhole/src/'
class Ext(dict):  # engine inputs: offset 0 = 0, every other engine/owner value = 1
    def get(s,k,d=None): return 0.0 if k==0 else 1.0
def path(n): return (glob.glob('Assets/**/'+n+('.fbx' if n.startswith('Mod_') else '.png'),root_dir='assets',recursive=True)+[None])[0]
L=[('base','NE_Fx_Base','360003_Liudong1','Mod_Plane_12004',''),('bg','NE_Fx_BG','360003_Liudong2','Mod_Plane_12004',''),
('halo','NS_heidong02','360002_Liudong2','Mod_Shouanren_R1a03_ConeTw',''),('disk','NS_heidong_','360002_Liudong1','Mod_Daniya_HeiDong_360002',''),('ring','NS_heidong_','360002_Liudong','Mod_Daniya_HeiDong_360001','001')]
cfg={}
for ver in('SH','SH02'):
    d=json.load(open(f'assets/Assets/Niagara/NS_Fx_Daniya_{ver}.json')); cfg[ver]=[]
    ems={x['Outer']['ObjectName'].split(':')[-1].rstrip("'") for x in d if x['Type']=='NiagaraScript'}
    for name,em,mi,mesh,suf in L:
        em=next(e for e in sorted(ems) if e.startswith(em))
        src,r=build('MI_ES_IN_'+mi); open(O+'shaders/%s.frag.glsl'%name,'w').write(src)
        v,_,o,_=run(d,em,'spawn',ext=Ext()); inp=regs_of_inputs(d,em,o); inp[('f',0)]=v['Lifetime'][0]*0.5
        u,_,_,_=run(d,em,'update',inputs=inp,ext=Ext())
        pick=lambda k,z: u.get(k,v.get(k,z))
        cfg[ver].append(dict(name=name,mesh=mesh and path(mesh),color=pick('Color'+suf,[1,1,1,1]),scale=pick('Scale'+suf,[1,1,1]),quat=pick('MeshOrientation',[0,0,0,1]),
            dyn0=pick('DynamicMaterialParameter',[0,0,1,0]),dyn1=pick('DynamicMaterialParameter1',[1,0,0,0]),
            textures={k:path(r['tex'].get(k,'T_DefaultColorWhite_D')) for k in('Base','Second','Mask','Dissolve','Noise')}))
        print(ver,name,[round(a,2) for a in cfg[ver][-1]['color']],[round(a,2) for a in cfg[ver][-1]['scale']],cfg[ver][-1]['mesh'] is not None)
# PROTAL: the rift interior of Liexi01 (emitter Cave), used as an alternative background
d=json.load(open('assets/Assets/Niagara/NS_Fx_Daniya_R1a03_Liexi01.json'))
src,r=build('MI_Trans_Protal_360006_MP2'); open(O+'shaders/protal.frag.glsl','w').write(src)
v,_,o,_=run(d,'Cave_0','spawn',ext=Ext()); inp=regs_of_inputs(d,'Cave_0',o); inp[('f',0)]=v['Lifetime'][0]*0.5
u,_,_,_=run(d,'Cave_0','update',inputs=inp,ext=Ext()); pick=lambda k,z: u.get(k,v.get(k,z))
P=dict(name='protal',mesh=None,color=pick('Color',[1,1,1,1]),scale=[1,1,1],quat=[0,0,0,1],dyn0=pick('DynamicMaterialParameter',[0,0,1,0]),dyn1=pick('DynamicMaterialParameter1',[1,1,0,1]),
    textures={k:path(r['tex'].get(k,'T_DefaultColorWhite_D')) for k in('Base','Second','Mask','Dissolve','Noise')})
print('protal',P['color'],P['dyn0'],P['dyn1'])
for ver in cfg: cfg[ver].insert(0,P)
json.dump(cfg,open(O+'layers.json','w'),indent=1)
