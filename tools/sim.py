import sys,json,random; sys.path.insert(0,'tools'); from vvm import *
EM='NE_Fx_Base_4'; DT=1/30
class Ext(dict):
    def __init__(s,dt): s.dt=dt
    def get(s,k,d=None): return s.dt if k==0 else 1.0
def particle(d,seed):
    rnd=random.Random(seed).random
    v,_,o,_=run(d,EM,'spawn',ext=Ext(0.0),rnd=rnd)
    life=v['Lifetime'][0]; inp=regs_of_inputs(d,EM,o); inp[('f',0)]=0.0; frames=[]
    r2=random.Random(seed+1).random
    for i in range(int(life/DT)):
        u,_,o,_=run(d,EM,'update',inputs=inp,ext=Ext(DT),rnd=r2); inp=regs_of_inputs(d,EM,o); frames.append(u)
    return life,v,frames
if __name__=='__main__':
    d=json.load(open('assets/Assets/Niagara/NS_Fx_Daniya_SH.json'))
    for s in range(3):
        life,v,f=particle(d,s*17)
        print('life',round(life,2),'spawn pos',[round(a,2) for a in v['Position']],'attrs',list(v) if s==0 else '')
        for i in (0,3,len(f)//4,len(f)//2,3*len(f)//4,len(f)-1):
            u=f[i]; print('   t',round(i*DT,2),'pos',[round(a,2) for a in u['Position']],'scale',round(u['Scale'][0],4),'col',[round(a,2) for a in u['Color']],'age',round(u['NormalizedAge'][0],2))
