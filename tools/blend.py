import struct,sys,re
class Blend:
    def __init__(s,path):
        d=s.d=open(path,'rb').read()
        assert d[:7]==b'BLENDER'
        hs=int(d[7:9]); o=hs
        s.blocks={}; s.order=[]
        while o<len(d):
            code,sdna,old,ln,nr=struct.unpack_from('<4siQqq',d,o); o+=32
            b=(code.rstrip(b'\0').decode('latin1'),sdna,old,ln,nr,o)
            s.order.append(b); s.blocks.setdefault(old,b); o+=ln
            if code==b'ENDB': break
        s._dna(next(b for b in s.order if b[0]=='DNA1'))
    def _dna(s,b):
        d=s.d; o=b[5]
        def al(o): return b[5]+((o-b[5]+3)&~3)
        assert d[o:o+4]==b'SDNA'; o+=4
        def strs(o,tag):
            assert d[o:o+4]==tag,(d[o:o+4],tag); n=struct.unpack_from('<i',d,o+4)[0]; o+=8; r=[]
            for i in range(n):
                e=d.index(b'\0',o); r.append(d[o:e].decode()); o=e+1
            return r,al(o)
        names,o=strs(o,b'NAME'); types,o=strs(o,b'TYPE')
        assert d[o:o+4]==b'TLEN'; o+=4
        tlen=struct.unpack_from('<%dh'%len(types),d,o); o=al(o+2*len(types))
        assert d[o:o+4]==b'STRC'; n=struct.unpack_from('<i',d,o+4)[0]; o+=8
        s.structs=[]; s.byname={}
        for i in range(n):
            t,nf=struct.unpack_from('<hh',d,o); o+=4; fields={}; off=0
            for j in range(nf):
                ft,fn=struct.unpack_from('<hh',d,o); o+=4
                nm=names[fn]; tn=types[ft]
                isptr=nm.startswith('*') or nm.startswith('(*')
                cnt=1
                for m in re.findall(r'\[(\d+)\]',nm): cnt*=int(m)
                size=(8 if isptr else tlen[ft])*cnt
                key=re.sub(r'\[.*','',nm).lstrip('*(').split(')')[0]
                fields[key]=(off,tn,isptr,cnt,size,nm)
                off+=size
            s.structs.append((types[t],fields)); s.byname[types[t]]=len(s.structs)-1
        s.tlen=dict(zip(types,tlen))
    def get(s,off,sname,field):
        f=s.structs[s.byname[sname]][1]
        if '.' in field:
            a,rest=field.split('.',1); fo=f[a]
            return s.get(off+fo[0],fo[1],rest)
        if field not in f: return None
        fo,tn,isptr,cnt,size,nm=f[field]; o=off+fo; d=s.d
        if isptr: return struct.unpack_from('<Q',d,o)[0]
        if tn=='char' and cnt>1: return d[o:o+size].split(b'\0')[0].decode('utf8','replace')
        fmt={'char':'b','uchar':'B','short':'h','ushort':'H','int':'i','float':'f','double':'d','int8_t':'b','uint8_t':'B','int16_t':'h','uint16_t':'H','int32_t':'i','uint32_t':'I','int64_t':'q','uint64_t':'Q'}.get(tn)
        if fmt is None: return o
        v=struct.unpack_from('<%d%s'%(cnt,fmt),d,o)
        return v[0] if cnt==1 else list(v)
    def blk(s,ptr):
        return s.blocks.get(ptr)
    def lst(s,off,sname,field):
        """iterate a ListBase field"""
        f=s.structs[s.byname[sname]][1][field]; p=struct.unpack_from('<Q',s.d,off+f[0])[0]
        while p:
            b=s.blocks[p]; yield p,b
            p=struct.unpack_from('<Q',s.d,b[5])[0]  # next is first member
    def cstr(s,ptr):
        b=s.blocks.get(ptr)
        if not b: return None
        return s.d[b[5]:b[5]+b[3]].split(b'\0')[0].decode('utf8','replace')
