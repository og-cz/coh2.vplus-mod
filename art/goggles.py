"""the game's own helmet with goggles (Sturmpioneer) as an extra part"""
import glob,numpy as np,cv2,anym,meshes as M; from rgmio import Rgm
D='/tmp/gog_/gog/'
def rgm():
    s=Rgm(open(glob.glob(D+'*assault_pioneer.rgm')[0],'rb').read(),1); T=s.tri('GEO_helmet'); T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]; v,inv=np.unique(T,return_inverse=True); T=inv.reshape(-1,3); P=s.pos()[v].astype(float); U=s.uv()[v]; r=Rgm(M.rd(M.F_HMG)); hat=np.unique(r.tri('hat')); body=np.unique(r.tri('body')); assert len(P)<=len(body),(len(P),len(body))
    w=r.V[hat][:,16:20][:,2]; ref=r.V[hat[np.argmax(w)]].copy(); i=body[:len(P)]; fn=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); N=np.zeros((len(P),3)); [np.add.at(N,T[:,k],fn) for k in range(3)]
    h=r.tri('hat'); Ph=r.pos(); a=np.cross(Ph[h[:,1]]-Ph[h[:,0]],Ph[h[:,2]]-Ph[h[:,0]]); c=Ph[h].mean(1)-[0,1.88,.02]; same=np.sign((a*c).sum()); mine=np.sign((fn*(P[T].mean(1)-[0,1.88,.02])).sum())
    if same!=mine: T=T[:,::-1]
    if mine<0: N=-N
    r.V[i]=ref; r.setpos(i,P); r.setuv(i,U.clip(0,.9995)); r.setvec(i,20,N); N/=np.linalg.norm(N,axis=1)[:,None]+1e-9; t=np.cross([0,1,0],N); t[np.linalg.norm(t,axis=1)<.1]=[1,0,0]; r.setvec(i,24,np.cross(N,t)); r.setvec(i,28,t)
    r.put('body',i[T]); r.put('hat',np.full((1,3),int(hat[0]))); r.put('accessory_01',np.full((1,3),int(r.tri('accessory_01').min()))); return r.out(True)
def tex_():
    t=anym.tex(glob.glob(D+'*assault_pioneer_dif.rgt')[0])[...,:3].astype(np.float32); t=cv2.resize(t,(1024,1024)); return (t*.72).clip(0,255).astype(np.uint8)
