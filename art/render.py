"""quick preview of a soldier model with a texture (orthographic, front / left / back / right)"""
import sys,cv2,numpy as np
sys.argv=['x','q']; exec(open('/tmp/ren.py').read())
B=V[:,32:36].astype(float); UV=np.stack([B[:,2]/256+(B[:,3]%32)/8192,B[:,1]/256+(B[:,0]%32)/8192],1)
F=np.vstack([G['lod0_body'],G['lod0_hat'],G['lod0_accessory_01']])
def view(tex,ang,H=1000,W=620,y0=0.0,y1=2.05,gain=1.9):
    a=np.radians(ang); c,s=np.cos(a),np.sin(a); P=pos.copy(); x=P[:,0]*c+P[:,2]*s; z=-P[:,0]*s+P[:,2]*c; k=H/(y1-y0); X=W/2-x*k; Y=(y1-P[:,1])*k   # looking along -z at the front
    img=np.full((H,W,3),70,np.float32); zb=np.full((H,W),-9.); th,tw=tex.shape[:2]; t=tex.astype(np.float32)
    Q=np.stack([-x,P[:,1],z],1); fn=np.cross(Q[F[:,1]]-Q[F[:,0]],Q[F[:,2]]-Q[F[:,0]]); vn=np.zeros_like(Q); 
    for j in range(3): np.add.at(vn,F[:,j],fn)
    vn/=np.linalg.norm(vn,axis=1,keepdims=True)+1e-9; sg=1 if (vn[:,2]*z).sum()>0 else -1; vn*=sg; Ld=np.array([.35,.55,.76]); Ld/=np.linalg.norm(Ld)
    for f in F:
        px,py=X[f],Y[f]; x0,x1_=int(max(0,px.min())),int(min(W-1,px.max()+1)); yy0,yy1=int(max(0,py.min())),int(min(H-1,py.max()+1))
        if x1_<x0 or yy1<yy0: continue
        D=(py[1]-py[2])*(px[0]-px[2])+(px[2]-px[1])*(py[0]-py[2])
        if abs(D)<1e-6: continue
        gx,gy=np.meshgrid(np.arange(x0,x1_+1),np.arange(yy0,yy1+1)); w0=((py[1]-py[2])*(gx-px[2])+(px[2]-px[1])*(gy-py[2]))/D; w1=((py[2]-py[0])*(gx-px[2])+(px[0]-px[2])*(gy-py[2]))/D; w2=1-w0-w1
        zz=w0*z[f[0]]+w1*z[f[1]]+w2*z[f[2]]; m=(w0>=-1e-4)&(w1>=-1e-4)&(w2>=-1e-4)&(zz>zb[yy0:yy1+1,x0:x1_+1])
        if not m.any(): continue
        u=(w0*UV[f[0],0]+w1*UV[f[1],0]+w2*UV[f[2],0])[m]; v=(w0*UV[f[0],1]+w1*UV[f[1],1]+w2*UV[f[2],1])[m]; n=(w0[...,None]*vn[f[0]]+w1[...,None]*vn[f[1]]+w2[...,None]*vn[f[2]])[m]
        l=.45+.75*np.clip(n@Ld,0,1); col=t[np.clip((v*th).astype(int),0,th-1),np.clip((u*tw).astype(int),0,tw-1)]
        sub=img[yy0:yy1+1,x0:x1_+1]; o_=col*l[:,None]*gain; sub[m]=np.where(o_>150,150+105*(1-np.exp(-(o_-150)/105)),o_); zb[yy0:yy1+1,x0:x1_+1][m]=zz[m]
    return np.clip(img,0,255).astype(np.uint8)
def sheet(tex,out,y0=0.0,y1=2.05,H=900,W=560,names=('FRONT','LEFT ARM SIDE','BACK','RIGHT ARM SIDE'),angs=(0,90,180,-90)):
    r=[]
    for n,a in zip(names,angs):
        v=view(tex,a,H,W,y0,y1); cv2.putText(v,n,(14,34),cv2.FONT_HERSHEY_SIMPLEX,.85,(255,255,255),2,cv2.LINE_AA); r.append(v)
    cv2.imwrite(out,np.hstack(r))
