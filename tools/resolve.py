import sys,json,glob,os,pickle
sys.path.insert(0,'/home/claude/w/tools')
from iface import interface
E='/home/claude/w/assets/Assets/'
rows=json.load(open('/home/claude/w/toolkit/data/master_map.json'))
trees,mats=pickle.load(open('/home/claude/w/Compendium.pkl','rb'))
tmpl=next(n for n in mats['WW_ES_Master'] if n['name']=='Group')
def jl(name):
    f=glob.glob(E+'**/'+name+'.json',recursive=True)
    return json.load(open(f[0])) if f else None
def chain(name):
    out=[];
    while name:
        d=jl(name)
        if d is None: return out,name
        d=d[0] if isinstance(d,list) else d
        p=d['Properties']; out.append(p)
        name=p.get('Parent',{}).get('ObjectName','').split("'")[1] if p.get('Parent') else None
    return out,None
def resolve(mi):
    ch,missing=chain(mi); master=missing
    sc={};col={};tex={};sw={};base={}
    for p in reversed(ch):
        for x in p.get('ScalarParameterValues',[]): sc[x['ParameterInfo']['Name']]=x['ParameterValue']
        for x in p.get('VectorParameterValues',[]):
            v=x['ParameterValue']; col[x['ParameterInfo']['Name']]=[v['R'],v['G'],v['B'],v['A']]
        for x in p.get('TextureParameterValues',[]):
            if x.get('ParameterValue'): tex[x['ParameterInfo']['Name']]=x['ParameterValue']['ObjectName'].split("'")[1]
        for x in p.get('StaticParameters',{}).get('StaticSwitchParameters',[]):
            if x.get('bOverride'): sw[x['ParameterInfo']['Name']]=x['Value']
        base.update(p.get('BasePropertyOverrides',{}))
    # Unset parameters take the game's master defaults (child instances win)
    d=json.load(open('/home/claude/w/masters/%s.json'%master))
    for e in d:
        ce=e.get('CachedExpressionData') or e.get('Properties',{}).get('CachedExpressionData')
        pr=(ce or {}).get('Parameters')
        if not pr: continue
        for i,v in zip(pr.get('RuntimeEntries',{}).get('ParameterInfos',[]),pr.get('ScalarValues',[])): sc.setdefault(i['Name'],v)
        for i,v in zip(pr.get('RuntimeEntries[1]',{}).get('ParameterInfos',[]),pr.get('VectorValues',[])):
            if isinstance(v,dict): col.setdefault(i['Name'],[v['R'],v['G'],v['B'],v['A']])
        break
    for a,b in rows['defaults']['renames'].items():
        if a in sc: sc.setdefault(b,sc[a])
        if a in col: col.setdefault(b,col[a])
    row=rows['masters'][master]
    iface=interface('NG_ES_Master')
    ids={s['id']:s for s in tmpl['inputs']}
    vals={};src={}
    for nm,idn,typ,inp,dv in iface:
        if not inp or typ=='NodeSocketClosure' or idn not in ids: continue
        s=ids[idn]; vals[nm]=s['v']; src[nm]='template'
        if row.get('reset_unset') and nm not in row.get('reset_keep',[]) and not s.get('from') and dv is not None:
            vals[nm]=dv; src[nm]='iface'
    typ={nm:t for nm,i,t,inp,d in iface}
    def put(k,v,why):
        vals[k]=v; src[k]=why
    done=set()
    for k,sn in rows['defaults']['uv_switches'].items():
        if k in col:
            hot=[i for i,v in enumerate(col[k]) if abs(v)>1e-6]
            put(sn,0.0 if hot==[0] else 1.0,'json'); done.add(sn)
    put('Additive',base.get('BlendMode')=='BLEND_Additive','json'); done.add('Additive')
    masked=base.get('BlendMode')=='BLEND_Masked'
    put('UseAlphaTest',masked,'blend'); done.add('UseAlphaTest')
    if masked: put('OpacityMaskClipValue',base.get('OpacityMaskClipValue',.3333),'blend'); put('AlphaTestOffset',0.333,'blend'); done|={'OpacityMaskClipValue','AlphaTestOffset'}
    for nm in vals:
        if typ.get(nm)=='NodeSocketBool' and nm not in done and (nm in sw or nm in ('UseNoise','UseSecondTex','UseMaskTex','UseDissolve')):
            put(nm,sw.get(nm,row.get('switch_defaults',{}).get(nm,False)),'switch'); done.add(nm)
    for nm in vals:
        if nm in done: continue
        t=typ[nm]
        if t in('NodeSocketFloat','NodeSocketInt') or t.startswith('NodeSocketFloat'):
            if nm in sc: put(nm,sc[nm],'json')
            elif nm in sw: put(nm,int(sw[nm]),'json')
            elif nm.endswith(' A') and nm[:-2] in col: put(nm,col[nm[:-2]][3],'json')
        elif t in('NodeSocketColor',) and nm in col: put(nm,col[nm][:3]+[1.0],'json')
        elif t.startswith('NodeSocketVector') and nm in col: put(nm,col[nm][:3],'json')
    for k,v in row.get('force',{}).items(): put(k,v,'force')
    if 'base_uv_offset_prerot' in row.get('rules',[]) and 'Base_UV_Offset' in col and vals.get('UseClampY'):
        put('Base_UV_Offset PreRot',col['Base_UV_Offset'][:3],'rule'); put('Base_UV_Offset',[0,0,0],'rule')
    if 'uvswitch_routing' in row.get('rules',[]) and not sw.get('UseAllUV'):
        for key,sn in (('Noise_UVSwitch','UVSwitch'),('Base_UVSwitch','Base_UVSwitch G'),('Second_UVSwitch','Second_UVSwitch G'),('Mask_UVSwitch','Mask_UVSwitch G'),('Dissolve_UVSwitch','Dissolve_UVSwitch G')):
            if key in col: put(sn,col[key][1],'json')
    if 'uvswitch_routing' in row.get('rules',[]) and vals.get('UseSecondTex') and abs(vals.get('Base_bAddSecond',0))>1e-9: put('UseAddMix',True,'rule')
    used=set(vals)
    return dict(master=master,vals=vals,src=src,tex=tex,sw=sw,base=base,sc=sc,col=col,unused=[k for k in list(sc)+list(col) if k not in used])
MATS={'ring':'MI_ES_IN_360002_Liudong','disk':'MI_ES_IN_360002_Liudong1','halo':'MI_ES_IN_360002_Liudong2','bg':'MI_Trans_Protal_360006_MP2'}
