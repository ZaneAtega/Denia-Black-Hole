import sys,struct,json
sys.path.insert(0,'/home/claude/w/tools')
from blend import Blend

def idname(B,off,st): return B.get(off,st,'id.name')

def sockval(B,sock):
    t=B.get(sock,'bNodeSocket','type'); dv=B.get(sock,'bNodeSocket','default_value')
    b=B.blk(dv)
    if not b: return None
    st=B.structs[b[1]][0]; o=b[5]
    f=B.structs[b[1]][1]
    if 'value' in f:
        v=B.get(o,st,'value')
        if st.endswith(('Object','Image','Collection','Material','Texture')):
            ib=B.blk(v); return ib and B.cstr_id(v)
        if isinstance(v,list): v=[round(x,6) for x in v]
        elif isinstance(v,float): v=round(v,6)
        return v
    return None

def cstr_id(B,p):
    b=B.blk(p)
    if not b: return None
    st=B.structs[b[1]][0]
    try: return B.get(b[5],st,'id.name')
    except Exception: return st
Blend.cstr_id=cstr_id

def ramp(B,o):
    tot=B.get(o,'ColorBand','tot'); interp=B.get(o,'ColorBand','ipotype'); mode=B.get(o,'ColorBand','color_mode')
    f=B.structs[B.byname['ColorBand']][1]['data']; base=o+f[0]; sz=B.tlen['CBData']
    el=[]
    for i in range(tot):
        e=base+i*sz
        el.append([round(B.get(e,'CBData',k),4) for k in ('pos','r','g','b','a')])
    return dict(interp=interp,mode=mode,el=el)

def curves(B,o):
    out=[]
    f=B.structs[B.byname['CurveMapping']][1]['cm']; sz=B.tlen['CurveMap']
    for i in range(4):
        c=o+f[0]+i*sz; tot=B.get(c,'CurveMap','totpoint'); p=B.get(c,'CurveMap','curve')
        b=B.blk(p)
        if not b: continue
        ps=B.tlen['CurveMapPoint']
        out.append([[round(B.get(b[5]+j*ps,'CurveMapPoint','x'),4),round(B.get(b[5]+j*ps,'CurveMapPoint','y'),4),B.get(b[5]+j*ps,'CurveMapPoint','flag')&3] for j in range(tot)])
    return out

def tree(B,off):
    nodes={}; socks={}
    for p,b in B.lst(off,'bNodeTree','nodes'):
        o=b[5]
        n=dict(name=B.get(o,'bNode','name'),type=B.get(o,'bNode','idname'),label=B.get(o,'bNode','label'),
               c1=B.get(o,'bNode','custom1'),c2=B.get(o,'bNode','custom2'),c3=B.get(o,'bNode','custom3'),c4=B.get(o,'bNode','custom4'),
               mute=bool(B.get(o,'bNode','flag')&(1<<9)),inputs=[],outputs=[])
        idp=B.get(o,'bNode','id')
        if idp: n['id']=B.cstr_id(idp)
        st=B.blk(B.get(o,'bNode','storage'))
        if st:
            sn=B.structs[st[1]][0]; so=st[5]
            if sn=='ColorBand': n['ramp']=ramp(B,so)
            elif sn=='CurveMapping': n['curves']=curves(B,so)
            else:
                dct={}
                for k,fv in B.structs[st[1]][1].items():
                    if k.startswith('_pad') or k in('base','tex_mapping','color_mapping','iuser'): continue
                    if fv[2] or fv[1] not in ('char','short','int','float','int8_t','uint8_t','int32_t','int16_t'): continue
                    v=B.get(so,sn,k); dct[k]=v
                n['storage']=(sn,dct)
        for key,fld in (('inputs','inputs'),('outputs','outputs')):
            for sp,sb in B.lst(o,'bNode',fld):
                so=sb[5]
                s=dict(n=B.get(so,'bNodeSocket','name'),id=B.get(so,'bNodeSocket','identifier'),v=sockval(B,so),t=B.get(so,'bNodeSocket','idname'))
                socks[sp]=(n['name'],s,key)
                n[key].append(s)
        nodes[p]=n
    for p,b in B.lst(off,'bNodeTree','links'):
        o=b[5]
        fs=B.get(o,'bNodeLink','fromsock'); ts=B.get(o,'bNodeLink','tosock'); flag=B.get(o,'bNodeLink','flag')
        if fs in socks and ts in socks:
            fn,s1,_=socks[fs]; tn,s2,_=socks[ts]
            s2.setdefault('from',[]).append((fn,s1['id'],bool(flag&(1<<4)) if flag else False))
    return list(nodes.values())

def load(path):
    B=Blend(path); trees={}; mats={}; 
    for b in B.order:
        if b[0]=='NT': trees[B.get(b[5],'bNodeTree','id.name')[2:]]=tree(B,b[5])
        if b[0]=='MA':
            nm=B.get(b[5],'Material','id.name')[2:]; nt=B.get(b[5],'Material','nodetree')
            if nt: mats[nm]=tree(B,B.blk(nt)[5])
    return B,trees,mats

def fmt(nodes):
    out=[]
    byname={n['name']:n for n in nodes}
    def res(fn,sid,d=0):
        n=byname[fn]
        if n['type']=='NodeReroute' and n['inputs'][0].get('from'):
            f=n['inputs'][0]['from'][0]; return res(f[0],f[1])
        o=[x for x in n['outputs'] if x['id']==sid]
        return f"{fn}.{o[0]['n'] if o else sid}" + (f"[{sid}]" if o and len(n['outputs'])>1 and o[0]['n']!=sid else '')
    for n in nodes:
        if n['type'] in('NodeReroute','NodeFrame'): continue
        head=f"{n['name']} <{n['type'].replace('ShaderNode','')}>"
        if n['label']: head+=f" '{n['label']}'"
        if n['mute']: head+=' MUTED'
        t=n['type']
        if t in('ShaderNodeMath','ShaderNodeVectorMath'): head+=f" op={n['c1']}" + (' clamp' if n['c2']&1 and t=='ShaderNodeMath' else '')
        elif t in ('ShaderNodeMix','ShaderNodeMixRGB','ShaderNodeClamp','ShaderNodeMapRange'): head+=f" c1={n['c1']} c2={n['c2']}"
        elif n['c1'] or n['c2']: head+=f" c1={n['c1']} c2={n['c2']}"
        if 'id' in n: head+=f" id={n['id']}"
        if 'storage' in n: head+=f" {n['storage'][0]}{n['storage'][1]}"
        if 'ramp' in n: head+=f" ramp={n['ramp']}"
        if 'curves' in n: head+=f" curves={n['curves']}"
        out.append(head)
        for s in n['inputs']:
            if s.get('from'):
                out.append(f"    {s['n']}[{s['id']}] <- "+', '.join(res(f[0],f[1]) for f in s['from']))
            elif s['v'] is not None and s['t']!='NodeSocketVirtual':
                out.append(f"    {s['n']}[{s['id']}] = {s['v']}")
        if t in ('ShaderNodeValue','ShaderNodeRGB'):
            out.append(f"    => {n['outputs'][0]['v']}")
    return '\n'.join(out)
