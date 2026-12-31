# Runs the NE_Fx_Base (sparkle) scripts per particle and stores their trajectories.
import json,sys; from sim import particle
out={}
for ver in('SH','SH02'):
    d=json.load(open(f'assets/Assets/Niagara/NS_Fx_Daniya_{ver}.json')); out[ver]=[]
    for i in range(64):
        life,v,f=particle(d,1000+i*17)
        out[ver].append(dict(life=round(life,3),frames=[[round(x,5) for x in u['Position']+[u['Scale'][0]]+u['Color']] for u in f]))
json.dump(dict(fps=30,rate=20,particles=out),open('/mnt/user-data/outputs/blackhole/src/sparkles.json','w'),separators=(',',':'))
