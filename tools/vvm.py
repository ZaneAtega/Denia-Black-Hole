import json,struct,math,sys
N=("done add sub mul div mad lerp rcp rsq sqrt neg abs exp exp2 log log2 sin cos tan asin acos atan atan2 ceil floor fmod frac trunc clamp min max pow round sign step random noise "
"cmplt cmple cmpgt cmpge cmpeq cmpneq select addi subi muli divi clampi mini maxi absi negi signi randomi cmplti cmplei cmpgti cmpgei cmpeqi cmpneqi and or xor not shl shr land lor lxor lnot "
"f2i i2f f2b b2f i2b b2i in_f in_i in_h in_naf in_nai in_nah out_f out_i out_h acquire extfunc execidx noise2d noise3d enter exit update_id acquire_id").split()
AR={1:'add sub mul div atan2 fmod min max pow step cmplt cmple cmpgt cmpge cmpeq cmpneq addi subi muli divi mini maxi cmplti cmplei cmpgti cmpgei cmpeqi cmpneqi and or xor shl shr land lor lxor'}
ar={}
for n in AR[1].split(): ar[n]=2
for n in 'mad lerp clamp select clampi'.split(): ar[n]=3
for n in 'rcp rsq sqrt neg abs exp exp2 log log2 sin cos tan asin acos atan ceil floor frac trunc round sign random noise absi negi signi randomi not lnot f2i i2f f2b b2f i2b b2i'.split(): ar[n]=1
def scripts(d,emitter):
    out={}
    for x in d:
        if x['Type']=='NiagaraScript' and x['Outer']['ObjectName'].split(':')[-1].rstrip("'")==emitter:
            out['spawn' if 'Spawn' in x['Name'] else 'update']=x['Properties']
    return out
def disasm(vm):
    b=bytes(vm['ByteCode']); i=0; ins=[]
    funcs=vm.get('CalledVMExternalFunctions',[])
    def u16():
        nonlocal i; v=b[i]|(b[i+1]<<8); i+=2; return v
    while i<len(b):
        op=N[b[i]]; i+=1
        if op in ar:
            fl=b[i]; i+=1
            src=[('c' if fl>>k&1 else 'r',u16()) for k in range(ar[op])]
            ins.append((op,src,u16()))
        elif op in('done','exit'): ins.append((op,[],None))
        elif op=='enter': ins.append((op,[u16()],None))
        elif op.startswith('in_'):
            ds=u16(); reg=u16(); ins.append((op,[ds,reg],u16()))
        elif op.startswith('out_'):
            fl=b[i]; i+=1; ds=u16(); idx=u16(); src=('c' if fl&1 else 'r',u16()); ins.append((op,[ds,idx,src],u16()))
        elif op=='acquire':
            fl=b[i]; i+=1; ds=u16(); n=u16(); ins.append((op,[ds,('c' if fl&1 else 'r',n)],u16()))
        elif op=='execidx': ins.append((op,[],u16()))
        elif op=='extfunc':
            fi=b[i]; i+=1; f=funcs[fi]
            ni,no=f['_ni'],f['_no']
            src=[]
            for k in range(ni):
                v=u16(); src.append(('r' if v&0x8000 else 'c',v&0x7fff))
            ins.append((op,[fi,src],[u16() for _ in range(no)]))
        else: raise Exception('op %s at %d'%(op,i))
    return ins

def curve_luts(d,emitter,stage):
    res={}
    for x in d:
        if x['Type']=='NiagaraScript' and x['Outer']['ObjectName'].split(':')[-1].rstrip("'")==emitter and ('Spawn' in x['Name'])==(stage=='spawn'):
            for c in x['Properties'].get('CachedDefaultDataInterfaces',[]):
                idx=int(c['DataInterface']['ObjectPath'].rsplit('.',1)[1])
                res[c['Name']]=(d[idx]['Type'],d[idx].get('Properties',{}))
    return res
def sample(kind,p,t):
    lut=p.get('ShaderLUT')
    if lut is None: return ('NOLUT',)
    n={'NiagaraDataInterfaceCurve':1,'NiagaraDataInterfaceVector2DCurve':2,'NiagaraDataInterfaceVectorCurve':3,'NiagaraDataInterfaceColorCurve':4,'NiagaraDataInterfaceVector4Curve':4}[kind]
    m=len(lut)//n; t0=p.get('LUTMinTime',0.0); t1=p.get('LUTMaxTime',1.0)
    u=0 if t1<=t0 else min(max((t-t0)/(t1-t0),0),1)*(m-1)
    i=int(u); j=min(i+1,m-1); f=u-i
    return [lut[i*n+k]*(1-f)+lut[j*n+k]*f for k in range(n)]
def layout(vm):
    out=[];ints=[]
    for a in vm['Attributes']:
        t=a['TypeDef']['ClassStructOrEnum']['ObjectName'].split("'")[1]
        n={'NiagaraFloat':1,'LinearColor':4,'Vector4':4,'Vector':3,'Vector2D':2,'Quat':4,'NiagaraInt32':1,'NiagaraBool':1,'NiagaraPosition':3}.get(t)
        if t in('NiagaraInt32','NiagaraBool') or n is None:
            ints.append(a['Name']); continue
        out.append((a['Name'],n))
    return out,ints
F=lambda b: struct.unpack('<f',struct.pack('<I',b&0xffffffff))[0]
def run(d,emitter,stage,inputs=None,ext=None,rnd=lambda:0.5,trace=False):
    props=scripts(d,emitter)[stage]; vm=props['CachedScriptVM']
    luts=curve_luts(d,emitter,stage)
    fns=vm.get('CalledVMExternalFunctions',[])
    for f in fns:
        ni=sum(1 for _ in f['InputParamLocations']); f['_ni']=ni; f['_no']=f['NumOutputs']
    ins=disasm(vm)
    lit=bytes(vm['ScriptLiterals']); base=ins[0][1][0]   # first stat-scope id = first literal
    consts={}
    R={}
    def rd(s,kind='f'):
        t,a=s
        if t=='r': return R.get(a,0)
        if a>=base:
            return struct.unpack_from('<f' if kind=='f' else '<i',lit,a-base)[0]
        consts[a]=consts.get(a,0)+1
        return ({} if ext is None else ext).get(a,0)
    outs={}; iouts={}
    for op,src,dst in ins:
        if op in('enter','exit','done'): continue
        if op.startswith('in_'):
            R[dst]=(inputs or {}).get((op[3],src[1]),0); continue
        if op.startswith('out_'):
            v=rd(src[2],'f' if op=='out_f' else 'i'); (outs if op=='out_f' else iouts)[dst]=v; continue
        if op=='acquire': R[dst]=0; continue
        if op=='execidx': R[dst]=0; continue
        if op=='extfunc':
            fi,a=src; f=fns[fi]; args=[rd(x) for x in a]
            key=[k for k in luts if f['OwnerName'].replace('Emitter.',emitter_prefix(k))==k]
            if not key: key=[k for k in luts if k.split('.',1)[1]==f['OwnerName'].split('.',1)[1]]
            v=sample(*luts[key[0]],args[-1])
            for reg,val in zip(dst,v): R[reg]=val
            continue
        ints=op.endswith('i') and op not in() or op in('and','or','xor','not','shl','shr','land','lor','lxor','lnot')
        if op in ('i2f',): R[dst]=float(rd(src[0],'i')); continue
        if op=='f2i': R[dst]=int(rd(src[0])); continue
        if op in('addi','subi','muli','divi','clampi','mini','maxi','absi','negi','cmplti','cmplei','cmpgti','cmpgei','cmpeqi','cmpneqi','and','or'):
            a=[rd(s,'i') for s in src]
        else: a=[rd(s) for s in src]
        x=a[0]; y=a[1] if len(a)>1 else None; z=a[2] if len(a)>2 else None
        E={'add':lambda:x+y,'addi':lambda:x+y,'sub':lambda:x-y,'subi':lambda:x-y,'mul':lambda:x*y,'muli':lambda:x*y,
        'div':lambda:x/y if y else 0.0,'mad':lambda:x*y+z,'lerp':lambda:x+(y-x)*z,'rcp':lambda:1/x if x else 0.0,'rsq':lambda:x**-.5 if x>0 else 0,
        'sqrt':lambda:math.sqrt(max(x,0)),'neg':lambda:-x,'abs':lambda:abs(x),'sin':lambda:math.sin(x),'cos':lambda:math.cos(x),'atan2':lambda:math.atan2(x,y),
        'floor':lambda:math.floor(x),'ceil':lambda:math.ceil(x),'fmod':lambda:math.fmod(x,y) if y else 0,'frac':lambda:x-math.floor(x),'trunc':lambda:math.trunc(x),
        'clamp':lambda:min(max(x,y),z),'min':lambda:min(x,y),'max':lambda:max(x,y),'mini':lambda:min(x,y),'maxi':lambda:max(x,y),'pow':lambda:x**y,
        'random':lambda:rnd()*x,'randomi':lambda:int(rnd()*x),'cmplt':lambda:x<y,'cmple':lambda:x<=y,'cmpgt':lambda:x>y,'cmpge':lambda:x>=y,'cmpeq':lambda:x==y,'cmpneq':lambda:x!=y,
        'cmplti':lambda:x<y,'cmpgti':lambda:x>y,'cmpeqi':lambda:x==y,'select':lambda:y if x else z,'i2b':lambda:bool(x),'b2i':lambda:int(x),'land':lambda:x and y,'lor':lambda:x or y,'lnot':lambda:not x}
        E.update({'divi':lambda:int(x/y) if y else 0,'f2b':lambda:bool(x),'b2f':lambda:float(x),'exp':lambda:math.exp(x),'step':lambda:float(y>=x),'round':lambda:round(x),'asin':lambda:math.asin(x),'acos':lambda:math.acos(x),'sign':lambda:(x>0)-(x<0),'clampi':lambda:min(max(x,y),z),'negi':lambda:-x,'absi':lambda:abs(x),'cmplei':lambda:x<=y,'cmpgei':lambda:x>=y,'cmpneqi':lambda:x!=y,'and':lambda:x&y,'or':lambda:x|y});R[dst]=E[op]()
    lay,ints=layout(vm); vals={}; i=0
    for n,k in lay:
        vals[n]=[outs.get(i+j,0) for j in range(k)]; i+=k
    return vals,consts,outs,iouts
def emitter_prefix(k): return k.split('.')[0]+'.'
def regs_of_inputs(d,emitter,outs):
    """map update-script input registers from spawn outputs (same attribute order)"""
    return {('f',k):v for k,v in outs.items()}
