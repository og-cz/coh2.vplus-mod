"""real hair for the men without a cap: the head's own scalp, lifted, combed back from a side parting"""
from gear2 import *; import variants as V_
def scalp():
    r=Rgm(open(V_.HEADF,'rb').read(),9); P=r.pos(); N=r.nrm(); T=r.tri('GEO_base_head_12'); N/=np.linalg.norm(N,axis=1)[:,None]+1e-9
    _,i,inv=np.unique(P.round(4),axis=0,return_index=True,return_inverse=True); inv=inv.ravel(); P=P[i]; N=N[i]; T=inv[T]; T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]
    # hairline: height above which hair grows, by direction (front high, temples, over the ears, low at the back)
    def line(p):
        a=np.abs(np.degrees(np.arctan2(p[:,0],p[:,2]-.030))); return np.interp(a,[0,25,42,60,75,88,100,118,140,180],[1.888,1.890,1.880,1.855,1.838,1.834,1.832,1.790,1.752,1.745])
    ct=P[T].mean(1); T=T[(P[T][:,:,1].max(1)>line(ct)-.01)&(ct[:,1]>1.73)]
    for _ in range(1):   # finer
        E={}; Pn=list(P); Nn=list(N); out=[]
        def mid(a,b):
            k=(min(a,b),max(a,b))
            if k not in E: E[k]=len(Pn); Pn.append((Pn[a]+Pn[b])/2); q=Nn[a]+Nn[b]; Nn.append(q/np.linalg.norm(q))
            return E[k]
        for a,b,c in T: d,e,f=mid(a,b),mid(b,c),mid(c,a); out+=[(a,d,f),(d,b,e),(f,e,c),(d,e,f)]
        P=np.array(Pn); N=np.array(Nn); T=np.array(out)
    u=np.unique(T); m=np.full(len(P),-1); m[u]=range(len(u)); P,N,T=P[u],N[u],m[T]; h=P[:,1]-line(P); return P,N,T,h
CX,CY,CW,CH=500,855,480,130; DX,DY,DW,DH=112,874,380,110   # free place on the gear sheet
def hair(c='blond',slant=0):
    """only the long top: thick at the crown, highest above the forehead, thin at the shaved edge"""
    P,N,T,_=scalp(); an=np.abs(np.degrees(np.arctan2(P[:,0],P[:,2]-.030))); lo=np.interp(an,[0,10,26,42,58,90,130,180],[1.885,1.887,1.894,1.892,1.880,1.874,1.868,1.866]); lo=lo-slant*np.clip(P[:,0]/.045,-.3,1)*np.interp(an,[45,75],[1,0]); h=P[:,1]-lo; T=T[h[T].max(1)>-.012]
    u=np.unique(T); m=np.full(len(P),-1); m[u]=range(len(u)); P,N,T,h=P[u],N[u],m[T],h[u]; g=np.clip(h/.026,0,1); front=np.interp(P[:,2],[.03,.095],[0,1]); lift=np.interp(h,[-.014,-.002,.004],[-.0075,-.0020,.0010])+g**.7*(.0085+.0065*front*np.clip(h/.012,0,1)); part=np.exp(-((P[:,0]-.036)/.006)**2)*(P[:,2]>-.03)*g; lift-=.0045*part
    d=N.copy(); d[:,1]=np.abs(d[:,1])+.25; d/=np.linalg.norm(d,axis=1)[:,None]; Q=P+d*lift[:,None]; th=np.arctan2(P[:,0],np.maximum(P[:,1]-1.80,.012)); CX,CY,CW,CH=(500,855,480,130) if c=='blond' else (DX,DY,DW,DH); U=np.stack([(CX+3+(th/3.0+.5).clip(0,1)*(CW-6))/1024,(CY+3+((P[:,2]+.115)/.245).clip(0,1)*(CH-6))/1024],1); return Q,U,T,N
def paint(im):
    strip(im,'blond',CX,CY,CW,CH); strip(im,'dark',DX,DY,DW,DH); return im
def strip(im,c,CX,CY,CW,CH):
    import haircut as C; assert im[CY:CY+CH,CX:CX+CW].max()==0,'hair place taken'
    th=((np.arange(CW)-3)/(CW-6)-.5)*3.0; z=(np.arange(CH)-3)/(CH-6)*.245-.115; th,z=np.meshgrid(th,z); s=C.strands((.085*np.sin(th)).astype(np.float32),(1.80+.085*np.cos(th)).astype(np.float32),z.astype(np.float32)); s=s.reshape(CH,CW); im[CY:CY+CH,CX:CX+CW]=(np.array(C.COL[c],np.float32)*np.clip(1+.27*s,.40,1.55)[...,None]).clip(0,255); return im
def rgm_hair(c='blond',slant=0):
    P,U,T,N=hair(c,slant); hat=np.unique(HB.tri('hat')); hv=hat[np.argmax(HB.V[hat][:,18])]; return put(P,U,T,N,np.full(len(P),hv))
if __name__=='__main__': P,U,T,N=hair(); print(len(P),len(T)); rgm_hair()
