"""load any soldier .rgm -> list of (material, group, tris, pos, uv); viewer via per-part textures"""
import sys,struct,cv2,numpy as np; sys.path[:0]=['/work','/work/asset']; import rgt,mkasset as mk
SZ_={0:4,1:8,2:4,3:12,4:12,5:16,8:4,9:4,11:12,14:4,15:4}
def load(rgm):
    L=mk.ck.parse(open(rgm,'rb').read()); parts=[]; mats={}
    def f(X):
        for e in X:
            if e[1]==b'MTRL':
                for v in e[5]:
                    if isinstance(v[5],bytes) and b'diffuse' in v[5][:40]: mats[e[3].rstrip(b'\0').decode()]=v[5][-90:].split(b'\\')[-1].rstrip(b'\0').decode('latin1')
            if e[1]==b'MRGM':
                d=e[5][0][5]; n=e[3].decode().split(',',1)[1].rstrip('\0]'); q=5; g=[]
                while True:
                    c=struct.unpack_from('<I',d,q)[0]
                    if c==0 or c%3 or c>90000: break
                    ix=np.frombuffer(d,'<u2',c,q+4).reshape(-1,3); z=q+4+2*c; l=struct.unpack_from('<I',d,z+13)[0]
                    if l>80: break
                    g.append((d[z+17:z+17+l].decode('latin1'),ix)); q=z+17+l
                ne=struct.unpack_from('<I',d,q)[0]; el=struct.unpack_from('<%dI'%(3*ne),d,q+4); nv,st=struct.unpack_from('<2I',d,q+4+12*ne); V=np.frombuffer(d,np.uint8,nv*st,q+12+12*ne).reshape(nv,st)
                off=0; uo=None; el=[el[i:i+3] for i in range(0,len(el),3)]
                uo={36:32,40:32,44:36}.get(st,st-4)
                B=V[:,uo:uo+4].astype(float); uv=np.stack([B[:,2]/256+(B[:,3]%32)/8192,B[:,1]/256+(B[:,0]%32)/8192],1)
                parts.append((n,g,V[:,:12].copy().view('<f4'),uv,st,el))
            elif e[0]==b'FOLD': f(e[5])
    f(L); return parts,mats
def tex(p): m,_=rgt.mips(p); return rgt.decode(*max(m,key=lambda x:x[0]))[0]
