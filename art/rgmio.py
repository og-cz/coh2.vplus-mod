"""Soldier .rgm: read, change triangles and vertices in place (same counts), write."""
import sys,struct,numpy as np; sys.path[:0]=['/work','/work/asset']; import mkasset as mk
ck=mk.ck
class Rgm:
    def __init__(s,b,k=None):
        s.head=b[:36]; s.L=ck.parse(b); M=[]
        def w(X):
            for e in X:
                if e[1]==b'MRGM': M.append(e)
                elif e[0]==b'FOLD': w(e[5])
        w(s.L); assert len(M)==1 or k is not None,len(M); s.K=M[k or 0][5]; s.n_=len(M); s.d=bytearray(s.K[0][5]); d=s.d; q=5; n=struct.unpack_from('<I',d,1)[0]; s.g=[]
        for _ in range(n):
            c=struct.unpack_from('<I',d,q)[0]; z=q+4+2*c; l=struct.unpack_from('<I',d,z+13)[0]; s.g.append([d[z+17:z+17+l].decode(),q+4,c,z+17]); q=z+17+l
        ne=struct.unpack_from('<I',d,q)[0]; s.nv,s.st=struct.unpack_from('<2I',d,q+4+12*ne); s.vo=q+12+12*ne; s.V=np.frombuffer(bytes(d[s.vo:s.vo+s.nv*s.st]),np.uint8).reshape(s.nv,s.st).copy()
    def tri(s,name): g=next(g for g in s.g if g[0]==name); return np.frombuffer(bytes(s.d[g[1]:g[1]+2*g[2]]),'<u2').reshape(-1,3).astype(int)
    def put(s,name,t):
        g=next(g for g in s.g if g[0]==name); t=np.asarray(t,int).reshape(-1,3); n=g[2]//3; assert len(t)<=n,(name,len(t),n); pad=int(t[0,0]) if len(t) else int(s.tri(name).min()); a=np.full((n,3),pad); a[:len(t)]=t; s.d[g[1]:g[1]+2*g[2]]=a.astype('<u2').tobytes()
    def pos(s): return s.V[:,:12].copy().view('<f4').astype(float)
    def setpos(s,i,p): s.V[i,:12]=np.asarray(p,'<f4').reshape(-1,3).copy().view(np.uint8).reshape(-1,12)
    def uv(s): B=s.V[:,32:36].astype(float); return np.stack([B[:,2]/256+(B[:,3]%32)/8192,B[:,1]/256+(B[:,0]%32)/8192],1)
    def setuv(s,i,u):
        U=np.clip(np.round(np.asarray(u,float).reshape(-1,2)*8192),0,8191).astype(int); hi0=s.V[i,32]&0xE0; hi3=s.V[i,35]&0xE0; s.V[i,34]=U[:,0]>>5; s.V[i,35]=hi3|(U[:,0]&31); s.V[i,33]=U[:,1]>>5; s.V[i,32]=hi0|(U[:,1]&31)
    def nrm(s): return (s.V[:,20:23].astype(float)/127.5-1)[:,::-1]
    def setvec(s,i,o,n): n=np.asarray(n,float).reshape(-1,3); n=n/(np.linalg.norm(n,axis=1,keepdims=True)+1e-9); s.V[i,o:o+3]=np.clip(np.round((n+1)*127.5),0,255).astype(np.uint8)[:,::-1]
    def out(s,fix=False):
        s.d[s.vo:s.vo+s.nv*s.st]=s.V.tobytes(); s.K[0][5]=bytes(s.d)
        if fix:   # first/last vertex of each group, and the triangle list of each bone
            r=[]
            for g in s.g: t=s.tri(g[0]); r+=[int(t.min()),int(t.max())]
            R=next(i for i in range(1,len(s.K)) if s.K[i][1]==b'DATA'); s.K[R][5]=struct.pack('<%dH'%len(r),*r)+s.K[R][5][2*len(r):]
            I=next(x for x in s.K if x[1]==b'BIMP')[5]; T=np.vstack([s.tri(g[0]) for g in s.g]); T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]; b=s.V[:,12:16].astype(int); w=s.V[:,16:20][:,[2,1,0,3]].astype(int); W=np.zeros((s.nv,len(I)))
            for j in range(4): np.add.at(W,(np.arange(s.nv),np.minimum(b[:,j],len(I)-1)),w[:,j])
            dom=W[T].sum(1).argmax(1)
            for p in range(len(I)): a=T[dom==p].ravel(); I[p][5]=struct.pack('<I',len(a))+a.astype('<u2').tobytes()
        return s.head+ck.ser(s.L)
    def rename(s,a,b):
        assert len(a)==len(b)
        for g in s.g:
            if g[0].startswith(a): n=g[0].replace(a,b,1); s.d[g[3]:g[3]+len(n)]=n.encode(); g[0]=n
