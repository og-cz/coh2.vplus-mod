from rgmio import *
A_='/work/asset/src/'; F_OFF=A_+'off/ArtHigh/officer.rgm'; F_COAT=A_+'m2/officer/skins/winter/ArtHigh/officer.rgm'; F_HMG=A_+'m2/hmg/ArtHigh/hmg.rgm'
rd=lambda f:open(f,'rb').read()
def drop(r,words):
    for g in r.g:
        if any(w in g[0] for w in words): t=r.tri(g[0]); r.put(g[0],np.full((1,3),int(t.min())))
def officer(hat=True,holster=True):
    r=Rgm(rd(F_OFF)); w=([] if hat else ['hat'])+([] if holster else ['accessory']); drop(r,w); return r.out() if w else rd(F_OFF)
def coat(hat=True):
    r=Rgm(rd(F_COAT)); 
    if not hat: drop(r,['hat'])
    return r.out()
def helmet(): r=Rgm(rd(F_HMG)); drop(r,['body','accessory']); return r.out()
def cap():
    """round SA cap: its own shape in the slots of the helmet model, fixed to the head"""
    src=open('/work/asset/kepi.py').read(); ns={}; exec(src,ns); P,U,T,_=ns['kepi']((1,1,1),(1,1,1),(1,1,1),(1,1,1),y0=1.860,cz=.022); r=Rgm(rd(F_HMG)); hat=np.unique(r.tri('hat')); body=np.unique(r.tri('body')); assert len(P)<=len(body)
    w=r.V[hat][:,16:20][:,2]; ref=r.V[hat[np.argmax(w)]].copy(); n=len(P); i=body[:n]
    fn=np.cross(P[T[:,1]]-P[T[:,0]],P[T[:,2]]-P[T[:,0]]); c=P[T].mean(1)-np.array([0,1.90,.02]); vis=len(T)-64   # outside: winding along the outward normal
    out=T.copy(); f=(fn[:vis]*c[:vis]).sum(1)<0; out[:vis][f]=out[:vis][f][:,::-1]; N=np.zeros((n,3)); fn=np.cross(P[out[:vis,1]]-P[out[:vis,0]],P[out[:vis,2]]-P[out[:vis,0]])
    for k in range(3): np.add.at(N,out[:vis,k],fn)
    r.V[i]=ref; r.setpos(i,P); r.setuv(i,U.clip(0,.9995)); r.setvec(i,20,N); N/=np.linalg.norm(N,axis=1)[:,None]+1e-9; t=np.cross([0,1,0],N); t[np.linalg.norm(t,axis=1)<.1]=[1,0,0]; r.setvec(i,24,np.cross(N,t)); r.setvec(i,28,t)
    t_=i[out]; r.put('body',t_); r.put('hat',np.full((1,3),int(hat[0]))); r.put('accessory_01',np.full((1,3),int(r.tri('accessory_01').min()))); return r.out(True)
W=lambda y:np.interp(y,[.3,1.0,1.25,1.5,1.66,1.8],[.165,.125,.105,.088,.066,.05])
def open_body():
    """uniform under the open coat: only what can be seen through the opening. No separate far-away versions."""
    r=Rgm(rd(F_OFF)); P=r.pos(); T=r.tri('lod0_body'); ct=P[T].mean(1); mn=np.abs(P[T][:,:,0]).min(1); wv=np.interp(ct[:,1],[1.0,1.25,1.5,1.66,1.8],[.125,.105,.088,.066,.05])
    hid=((mn>wv+.022)&(ct[:,1]>.92)&(ct[:,1]<1.715))|((np.abs(ct[:,0])>.150)&(ct[:,1]>.92)&(ct[:,1]<1.80))|((ct[:,2]<-.015)&(ct[:,1]>.44)&(ct[:,1]<1.66))
    v=np.unique(T); lo=v[(P[v,1]<.95)&(P[v,1]>.40)]; q=P[lo].copy(); q[:,0]*=.93; r.setpos(lo,q); r.put('lod0_body',T[~hid]); return r,hid
def open_body_bytes(hat=True):
    r,_=open_body(); drop(r,['lod1','lod2','accessory']+([] if hat else ['hat'])); 
    for a,b in (('lod0','prt0'),('lod1','prt1'),('lod2','prt2')): r.rename(a,b)
    return r.out()
def open_rgo(f):
    b=rd(f)
    for a,c in ((b'lod0_',b'prt0_'),(b'lod1_',b'prt1_'),(b'lod2_',b'prt2_')): b=b.replace(a,c)
    return b
PATCH=(785/1024,10/1024,1010/1024,255/1024); LINING=(890/1024,400/1024)
def open_coat():
    r=Rgm(rd(F_COAT)); V0=r.V.copy(); P=r.pos(); uv=r.uv(); N=r.nrm(); ix=r.tri('lod0_body'); cu=uv[ix].mean(1)*1024; boots=((cu[:,0]>768)&(cu[:,1]<560))|(P[ix][:,:,1].max(1)<.36); ix=ix[~boots]
    k=np.clip((1.75-P[:,1])/.2,0,1); P=P+N*(.012+.010*k)[:,None]*(P[:,1]<1.74)[:,None]; P=list(P); uv=list(uv); don=list(range(len(P))); out=[]
    def new(a,b,s):
        d=lambda i:s*P[i][0]-W(P[i][1]); u=d(a)/(d(a)-d(b)); P.append(P[a]+(P[b]-P[a])*u); uv.append(uv[a]+(uv[b]-uv[a])*u); don.append(don[a] if u<.5 else don[b]); return len(P)-1
    memo={}
    for f in ix:
        if np.mean([P[i][2] for i in f])<.02 or max(P[i][1] for i in f)>1.735 and np.mean([P[i][2] for i in f])<.03: out.append(list(f)); continue
        for s in (1,-1):
            In=[s*P[i][0]>W(P[i][1]) for i in f]; poly=[]
            for j in range(3):
                a,b=int(f[j]),int(f[(j+1)%3])
                if In[j]: poly.append(a)
                if In[j]!=In[(j+1)%3]:
                    q=(min(a,b),max(a,b),s)
                    if q not in memo: memo[q]=new(q[0],q[1],s)
                    poly.append(memo[q])
            for j in range(1,len(poly)-1): out.append([poly[0],poly[j],poly[j+1]])
    P=np.array(P); uv=np.array(uv); out=np.array(out); don=np.array(don); e=(P[:,2]>0)&(P[:,1]<1.2); f_=np.clip((1.2-P[e,1])/.8,0,1); P[e,0]*=1+.22*f_; P[e,2]+=.03*f_
    use=np.unique(out); m={int(a):i for i,a in enumerate(use)}; sh=np.vectorize(m.get)(out); n=len(use); pos=[P[use]]; U=[uv[use]]; D=[don[use]]; NN=[N[don[use]]]; TR=[sh]
    inner=np.unique(sh); pos.append(P[use]*np.array([.988,1,.985])); U.append(np.tile(LINING,(n,1))); D.append(don[use]); NN.append(-N[don[use]]); cc=P[use][sh].mean(1); slv=(np.abs(cc[:,0])>.19)&(cc[:,1]>.93); TR.append(sh[~slv][:,::-1]+n); base=2*n   # no lining in the sleeves
    # turned-out collar: follows the front of the coat
    q=P[use]; fr=q[:,2]>.0
    def zf(x,y): d=np.hypot((q[fr,0]-x),(q[fr,1]-y)*.7); j=np.argsort(d)[:4]; w=1/(d[j]+.004); return float((q[fr,2][j]*w).sum()/w.sum()),int(D[0][np.where(fr)[0][j[0]]])
    ys=np.linspace(1.700,1.27,15); prof=lambda y:np.interp(y,[1.27,1.45,1.555,1.562,1.60,1.70],[.0,.060,.098,.070,.092,.060]); M=4
    for s in (1,-1):
        VP=[];VU=[];VD=[];VT=[]
        for i,y in enumerate(ys):
            for j in range(M+1): x=s*(W(y)-.004+prof(y)*j/M); z,d=zf(x,y); VP.append((x,y,z+.013+.007*np.sin(np.pi*min(1,j/M*.9)))); VU.append((PATCH[0]+(PATCH[2]-PATCH[0])*j/M,PATCH[1]+(PATCH[3]-PATCH[1])*i/len(ys))); VD.append(d)
        VP=np.array(VP)
        for i in range(len(ys)-1):
            for j in range(M):
                a=i*(M+1)+j
                for t in ([a,a+1,a+M+2],[a,a+M+2,a+M+1]):
                    if np.linalg.norm(np.cross(VP[t[1]]-VP[t[0]],VP[t[2]]-VP[t[0]]))<1e-7: continue
                    if np.cross(VP[t[1]]-VP[t[0]],VP[t[2]]-VP[t[0]])[2]<0: t=t[::-1]
                    VT+=[t]
        VT=np.array(VT); nn=np.zeros_like(VP); fn=np.cross(VP[VT[:,1]]-VP[VT[:,0]],VP[VT[:,2]]-VP[VT[:,0]])
        for k_ in range(3): np.add.at(nn,VT[:,k_],fn)
        pos.append(VP); U.append(np.array(VU)); D.append(np.array(VD)); NN.append(nn); TR+=[VT+base,VT[:,::-1]+base]; base+=len(VP)
    pos=np.vstack(pos); U=np.vstack(U); D=np.concatenate(D); NN=np.vstack(NN); T=np.vstack(TR); assert len(pos)<=r.nv,(len(pos),r.nv); cap_=sum(g[2]//3 for g in r.g); assert len(T)<=cap_,(len(T),cap_)
    i=np.arange(len(pos)); r.V[i]=V0[D]; r.setpos(i,pos); r.setuv(i,U.clip(0,.9995)); r.setvec(i,20,NN); k=0
    for g in r.g: c=g[2]//3; part=T[k:k+c]; r.put(g[0],part if len(part) else np.zeros((1,3),int)); k+=c
    for a,b in (('lod0','prt0'),('lod1','prt1'),('lod2','prt2')): r.rename(a,b)
    return r.out(True),len(pos),len(T)
if __name__=='__main__':
    b,n,t=open_coat(); print('open coat: vertices',n,'triangles',t); print('cap',len(cap()),'body',len(open_body_bytes()))
