import numpy as np,cv2
def render(parts,ang,H=1000,W=600,y0=0.,y1=2.05,gain=1.9,bg=70,cx=0.):
    """parts: list of (pos,uv,tris,tex)"""
    a=np.radians(ang); c,s=np.cos(a),np.sin(a); img=np.full((H,W,3),bg,np.float32); zb=np.full((H,W),-9.); k=H/(y1-y0); Ld=np.array([.35,.55,.76]); Ld/=np.linalg.norm(Ld)
    for P,UV,F,tex in parts:
        x=P[:,0]*c+P[:,2]*s; z=-P[:,0]*s+P[:,2]*c; X=W/2-(x-cx)*k; Y=(y1-P[:,1])*k; th,tw=tex.shape[:2]; t=tex.astype(np.float32); Q=np.stack([-x,P[:,1],z],1)
        # smooth normals over welded positions
        _,inv=np.unique(P.round(4),axis=0,return_inverse=True); inv=inv.ravel(); fn=np.cross(Q[F[:,1]]-Q[F[:,0]],Q[F[:,2]]-Q[F[:,0]]); vn=np.zeros((inv.max()+1,3))
        for j in range(3): np.add.at(vn,inv[F[:,j]],fn)
        vn=vn[inv]; vn/=np.linalg.norm(vn,axis=1,keepdims=True)+1e-9; vn*=1 if (vn[:,2]*z)[np.unique(F)].sum()>0 else -1
        for f in F:
            px,py=X[f],Y[f]; x0,x1=int(max(0,px.min())),int(min(W-1,px.max()+1)); a0,a1=int(max(0,py.min())),int(min(H-1,py.max()+1))
            if x1<x0 or a1<a0: continue
            D=(py[1]-py[2])*(px[0]-px[2])+(px[2]-px[1])*(py[0]-py[2])
            if abs(D)<1e-6: continue
            gx,gy=np.meshgrid(np.arange(x0,x1+1),np.arange(a0,a1+1)); w0=((py[1]-py[2])*(gx-px[2])+(px[2]-px[1])*(gy-py[2]))/D; w1=((py[2]-py[0])*(gx-px[2])+(px[0]-px[2])*(gy-py[2]))/D; w2=1-w0-w1
            zz=w0*z[f[0]]+w1*z[f[1]]+w2*z[f[2]]; m=(w0>=-1e-4)&(w1>=-1e-4)&(w2>=-1e-4)&(zz>zb[a0:a1+1,x0:x1+1])
            if not m.any(): continue
            u,v=[(w0*UV[f[0],i]+w1*UV[f[1],i]+w2*UV[f[2],i])[m] for i in (0,1)]; n=(w0[...,None]*vn[f[0]]+w1[...,None]*vn[f[1]]+w2[...,None]*vn[f[2]])[m]
            l=.45+.75*np.clip(n@Ld,0,1); mp=[(q*d-.5).astype(np.float32).reshape(-1,1) for q,d in ((u%1,tw),(v%1,th))]
            col=np.concatenate([cv2.remap(t,mp[0][i:i+30000],mp[1][i:i+30000],cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE) for i in range(0,len(u),30000)]).reshape(-1,3)
            o=col*l[:,None]*gain; img[a0:a1+1,x0:x1+1][m]=np.where(o>150,150+105*(1-np.exp(-(o-150)/105)),o); zb[a0:a1+1,x0:x1+1][m]=zz[m]
    return np.clip(img,0,255).astype(np.uint8)
