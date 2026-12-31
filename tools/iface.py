import sys,struct,pickle
sys.path.insert(0,'/home/claude/w/tools')
from blend import Blend
B=Blend('/home/claude/w/Compendium.raw')
def interface(name):
    for b in B.order:
        if b[0]=='NT' and B.get(b[5],'bNodeTree','id.name')[2:]==name:
            res=[]
            def panel(off):
                arr=B.get(off,'bNodeTreeInterfacePanel','items_array'); n=B.get(off,'bNodeTreeInterfacePanel','items_num')
                if not arr: return
                a=B.blocks[arr][5]
                for i in range(n):
                    p=struct.unpack_from('<Q',B.d,a+8*i)[0]; ib=B.blocks[p]; st=B.structs[ib[1]][0]; o=ib[5]
                    if st=='bNodeTreeInterfacePanel': panel(o)
                    elif st=='bNodeTreeInterfaceSocket':
                        nm=B.cstr(B.get(o,st,'name')); idn=B.cstr(B.get(o,st,'identifier')); typ=B.cstr(B.get(o,st,'socket_type'))
                        flag=B.get(o,st,'flag'); dv=None
                        sd=B.blk(B.get(o,st,'socket_data'))
                        if sd:
                            sn=B.structs[sd[1]][0]; f=B.structs[sd[1]][1]
                            if 'value' in f: dv=B.get(sd[5],sn,'value')
                        res.append((nm,idn,typ,flag&1,dv))
            tree_if=b[5]+B.structs[B.byname['bNodeTree']][1]['tree_interface'][0]
            root=tree_if+B.structs[B.byname['bNodeTreeInterface']][1]['root_panel'][0]
            panel(root)
            return res
