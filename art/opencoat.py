exec(open('/work/asset/leather.py').read().split("if __name__")[0])
# 48: brown boots, belt and cross strap
t=F('v_heer_officer_b'); t[:412,:618]=F('heer_officer')[:412,:618]; cv2.imwrite('final__48.png',t); cross('_48','t48b',BR)
t=F('t48b').astype(np.float32); L=t.mean(2); m=np.zeros((1024,1024),bool)
for a,b,c,d in _boot: m[b:d,a:c]=True
m&=~((np.mgrid[:1024,:1024][1]>700)&(np.mgrid[:1024,:1024][1]<790)&(np.mgrid[:1024,:1024][0]<530)); t[m]=np.array((12,20,30),np.float32)*(L[m]/np.median(L[m])).clip(.45,2.)[:,None]**.8; cv2.imwrite('final_t48b.png',t.clip(0,255).astype(np.uint8))
# 49: cream tunic, red collar patches, green trousers
t=F('heer_general').astype(np.float32); yy,xx=np.mgrid[:1024,:1024]; L=t.mean(2); hh=cv2.cvtColor(t.astype(np.uint8),cv2.COLOR_BGR2HSV).astype(int); red=(t[...,2]>1.7*t[...,1])&(t[...,2]>55)
q=(yy<412)&(xx<618); t[q]=np.array((27,34,29),np.float32)*(cv2.GaussianBlur(np.where(red,np.median(L[q]),L).astype(np.float32),(0,0),.8)[q]/np.median(L[q])).clip(.4,1.8)[:,None]
c=((yy>=412)|(xx>=618))&~((yy>903)&(xx<645))&~((yy>860)&(yy<904)&(xx>225)&(xx<455))&(hh[...,0]>32)&(hh[...,0]<105)&(hh[...,1]>18)&(L<125)
for a_,b_,c_,d_ in _boot: c[b_:d_,a_:c_]=False
line=red&(xx>160)&(xx<205)&(yy>412)&(yy<800)&~((yy>555)&(yy<612)); c|=cv2.dilate(line.astype(np.uint8),np.ones((3,5),np.uint8))>0
c=cv2.GaussianBlur(cv2.morphologyEx(c.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8)).astype(np.float32),(0,0),.7)[...,None]; g=(np.where(line,np.median(L[c[...,0]>.8]),L)/np.median(L[c[...,0]>.8])).clip(.35,1.5)[...,None]**.55; t=t*(1-c)+np.array((101,119,126),np.float32)*g*c; _r=red&(xx>150)&(xx<215)&(yy>540)&(yy<625); t[cv2.dilate(_r.astype(np.uint8),np.ones((3,3),np.uint8))>0]=(20,42,66); cv2.imwrite('final_t49w.png',t.clip(0,255).astype(np.uint8))
T.update({48:('o','t48b'),49:('o','t49w'),18:('o','t18x'),19:('o','t19x'),24:('c','t97'),'98h':('c+gray','t98')})
leathercoat('t98n',(31,35,33)); leathercoat('t97n',(17,18,18))
retint(S_O,'t99',(50,55,51),(47,52,48)); collar('t99')
def smp(P,ix):
    """front depth of a mesh at (x,y)"""
    n=300; Z=np.full((n*2,n),-9.,np.float32); X=lambda x:(x+.3)/.6*n; Y=lambda y:y/2.1*n*2
    for f in ix:
        p=P[f]
        if p[:,2].mean()<-.02: continue
        gx,gy=np.meshgrid(np.arange(max(0,int(X(p[:,0].min()))),min(n,int(X(p[:,0].max()))+2)),np.arange(max(0,int(Y(p[:,1].min()))),min(2*n,int(Y(p[:,1].max()))+2)))
        if gx.size==0: continue
        w=bary(np.stack([X(p[:,0]),Y(p[:,1])],1),gx,gy)
        if w is None: continue
        k=np.minimum(np.minimum(w[0],w[1]),w[2])>=-.02; z=sum(w[i]*p[i,2] for i in range(3)); q=Z[gy[k],gx[k]]; Z[gy[k],gx[k]]=np.maximum(q,z[k])
    return lambda x,y:float(max(Z[int(np.clip(Y(y)+d,0,2*n-1)),int(np.clip(X(x)+e,0,n-1))] for d in (-2,0,2) for e in (-2,0,2)))
def opencoat(tex,strip=(455,494)):
    use('coat'); gk=[x for x in G if 'lod0_body' in x][0]; ix=G[gk]; P=pos.copy().astype(float); uv=UV.copy().astype(float); N=np.zeros_like(P); fn=np.cross(P[ix[:,1]]-P[ix[:,0]],P[ix[:,2]]-P[ix[:,0]])
    for i in range(3): np.add.at(N,ix[:,i],fn)
    key={}; 
    for i,p in enumerate(np.round(P,4)): key.setdefault(tuple(p),[]).append(i)
    for v in key.values(): N[v]=N[v].sum(0)
    N/=np.linalg.norm(N,axis=1)[:,None]+1e-9
    cu=uv[ix].mean(1)*1024; boots=((cu[:,0]>768)&(cu[:,1]<560))|(P[ix][:,:,1].max(1)<.36); ix=ix[~boots]
    if (N[:,2]*(P[:,2]-.0)).sum()<0: N=-N
    k=np.clip((1.75-P[:,1])/.2,0,1); P+=N*(.012+.010*k)[:,None]*(P[:,1]<1.74)[:,None]
    W=lambda y:np.interp(y,[.3,1.0,1.25,1.5,1.66,1.8],[.165,.125,.105,.088,.066,.05]); P=list(P); uv=list(uv); out=[]
    def new(a,b,s):
        d=lambda i:s*P[i][0]-W(P[i][1]); u=d(a)/(d(a)-d(b)); P.append(P[a]+(P[b]-P[a])*u); uv.append(uv[a]+(uv[b]-uv[a])*u); return len(P)-1
    for f in ix:
        if np.mean([P[i][2] for i in f])<.02 or max(P[i][1] for i in f)>1.735 and np.mean([P[i][2] for i in f])<.03: out.append(list(f)); continue
        for s in (1,-1):   # keep only what lies outside of the opening
            In=[s*P[i][0]>W(P[i][1]) for i in f]; poly=[]
            for j in range(3):
                a,b=f[j],f[(j+1)%3]
                if In[j]: poly.append(a)
                if In[j]!=In[(j+1)%3]: poly.append(new(a,b,s))
            for j in range(1,len(poly)-1): out.append([poly[0],poly[j],poly[j+1]])
    P=np.array(P); uv=np.array(uv); out=np.array(out)
    t=F(tex).copy(); a,b=strip; t[a:b,:770]=t[b+6:b+6+b-a,:770]; 
    # the front edges fall outwards below the belt
    e=(P[:,2]>.0)&(P[:,1]<1.2); P[e,0]*=1+.22*np.clip((1.2-P[e,1])/.8,0,1); P[e,2]+=.03*np.clip((1.2-P[e,1])/.8,0,1)
    parts=[(P.astype(np.float32),uv,out,t)]; lin=np.full((8,8,3),(23,24,24),np.uint8); Q=P.copy(); Q-=0.; parts.append(((P*np.array([.988,1,.985])).astype(np.float32),np.full_like(uv,.5),out[:,::-1],lin))
    S=smp(P,out); ys=np.linspace(1.700,1.27,26); prof=lambda y:np.interp(y,[1.27,1.45,1.555,1.562,1.60,1.70],[.0,.060,.098,.070,.092,.060])
    lt=cv2.resize(t[120:380,120:380],(256,256)).astype(np.float32)*1.75; cv2.rectangle(lt,(0,-20),(255,275),(17,19,18),5); lt=lt.clip(0,255).astype(np.uint8)
    for s in (1,-1):
        VP=[];VU=[];VT=[]; m=6
        for i,y in enumerate(ys):
            w=W(y)*1.0; o=prof(y)
            for j in range(m+1):
                x=s*(w-.004+o*j/m); z=S(x,y); z=z if z>-1 else S(s*(w+.012),y); VP.append((x,y,z+.010+.007*np.sin(np.pi*min(1,j/m*.9)))); VU.append((j/m,i/len(ys)))
        for i in range(len(ys)-1):
            for j in range(m): a=i*(m+1)+j; q=[[a,a+1,a+m+2],[a,a+m+2,a+m+1]]; VT+=q+[r[::-1] for r in q]
        parts.append((np.array(VP,np.float32),np.array(VU),np.array(VT),lt))
    return parts
OP={}
def openman(body,coat,h,c,cap=True):
    global B
    B=['lod0_body','lod0_accessory_01']; p=list(man('officer',F(body),['lod0_body']+(['lod0_hat'] if cap else []),h)); e=p[1]; p[1]=(e[0],e[1],e[2],hair(h,c)); a=p[0]; ct=a[0][a[2]].mean(1); wv=np.interp(ct[:,1],[1.0,1.25,1.5,1.66,1.8],[.125,.105,.088,.066,.05]); mn=np.abs(a[0][a[2]][:,:,0]).min(1); hid=((mn>wv+.022)&(ct[:,1]>.92)&(ct[:,1]<1.715))|((np.abs(ct[:,0])>.150)&(ct[:,1]>.92)&(ct[:,1]<1.80))|((ct[:,2]<-.015)&(ct[:,1]>.44)&(ct[:,1]<1.66)); q=a[0].copy(); lo=(q[:,1]<.95)&(q[:,1]>.40); q[lo,0]*=.93; p[0]=(q,a[1],a[2][~hid],a[3])
    if not cap: p.append(man('hmg',F('helm_ss'),['hat'],h)[0])
    if coat not in OP: OP[coat]=opencoat(coat)
    return p+OP[coat]
if __name__=='__main__':
    H,W=720,360; rows=[]
    def cellc(m,h,c,n,sub,a=24,y0=0.):
        im=np.full((H+70,W,3),70,np.uint8); im[:H]=render(openman('t99','t98n',h,c) if m=='open' else P_(T[m][0],T[m][1],h,c),a,H,W,y0,2.06,bg=70)
        for t_,y,z in((n,H+28,.72),(sub,H+54,.5)): w=cv2.getTextSize(t_,0,z,1)[0][0]; cv2.putText(im,t_,((W-w)//2,y),0,z,(255,255,255),1,cv2.LINE_AA)
        return im
    def row(title,L):
        r=np.hstack([cellc(*x) for x in L]); r=np.hstack([r,np.full((r.shape[0],W*5-r.shape[1],3),70,np.uint8)]) if r.shape[1]<W*5 else r; hd=np.full((56,W*5,3),32,np.uint8); cv2.putText(hd,title,(18,39),0,.95,(110,215,255),2,cv2.LINE_AA); rows.append(np.vstack([hd,r]))
    row('NEW 99: OPEN LEATHER COAT',[('open','05','gold','99','front'),('open','05','gold','','from the side',-35),('open','05','gold','','side',75),('open','05','gold','','back',180),('open','05','gold','','close up',20,1.)])
    row('OSTHEER',[(48,'09','blond','48','brown boots, belt, cross strap'),(49,'05','gold','49','white tunic general'),(49,'05','gold','','close up',20,1.)])
    row('OKW: TERROR OFFICER',[(97,'09','blond','97','officer, StG 44'),('98h','05','blond','98','MP 40'),(18,'01','gold','18','MP 40'),(74,'05','blond','74','MP 40')])
    row("OKW: KNIGHT'S CROSS (A)",[(18,'09','gold','18','StG 44'),(19,'05','blond','19','StG 44'),(19,'01','blond','19','StG 44')])
    cv2.imwrite('/work/out/uniform/V+ new officers and open coat.png',np.vstack(rows))
