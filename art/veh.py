"""vehicle .rgm: exact reader / writer of the merged meshes"""
import sys,struct,numpy as np; sys.path.insert(0,'/work/asset')
import importlib.util as u; s=u.spec_from_file_location('ck','/work/asset/chunk.py'); ck=u.module_from_spec(s); s.loader.exec_module(ck)
def meshes(L):
    r=[]
    def f(X):
        for e in X:
            if e[1]==b'MRGM': r.append(e)
            elif e[0]==b'FOLD': f(e[5])
    f(L); return r
def read(d):
    n=struct.unpack_from('<I',d,1)[0]; q=5; g=[]
    for _ in range(n):
        c=struct.unpack_from('<I',d,q)[0]; ix=np.frombuffer(d,'<u2',c,q+4).reshape(-1,3); z=q+4+2*c; mid=d[z:z+13]; l=struct.unpack_from('<I',d,z+13)[0]; nm=d[z+17:z+17+l].decode('latin1'); g.append([nm,ix,mid]); q=z+17+l
    ne=struct.unpack_from('<I',d,q)[0]; el=[struct.unpack_from('<3I',d,q+4+12*i) for i in range(ne)]; q+=4+12*ne; nv,st=struct.unpack_from('<2I',d,q); V=np.frombuffer(d,np.uint8,nv*st,q+8).reshape(nv,st); return g,el,V,d[q+8+nv*st:],d[0]
