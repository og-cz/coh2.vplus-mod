exec(open('/work/asset/render.py').read())
K=4000; XW,Y1,Y0=.16,1.765,1.455; CW,CH=int(2*XW*K),int((Y1-Y0)*K)
px=lambda x,y:((np.asarray(x)+XW)*K,(Y1-np.asarray(y))*K)
def P_(pts): return np.array([[(x+XW)*K,(Y1-y)*K] for x,y in pts])
tex0=cv2.imread('/work/asset/ss_black_v2.png').astype(np.float32)
# front facing torso triangles (true view: x' = -x)
X=-pos[:,0]; FT=[]
for f in G['lod0_body']:
    q=UV[f]*1024
    if q[:,0].max()>380 or q[:,1].min()<580 or q[:,1].max()>905: continue
    A,B_,C_=[np.array([X[i],pos[i,1],pos[i,2]]) for i in f]; n=np.cross(B_-A,C_-A); n/=np.linalg.norm(n)+1e-9
    if pos[f,1].max()<1.45 or np.abs(X[f]).min()>.16 or pos[f,2].mean()<-.03: continue
    FT.append((f,abs(n[2])))
def bary(tri,gx,gy):
    D=(tri[1,1]-tri[2,1])*(tri[0,0]-tri[2,0])+(tri[2,0]-tri[1,0])*(tri[0,1]-tri[2,1])
    if abs(D)<1e-7: return None
    w0=((tri[1,1]-tri[2,1])*(gx-tri[2,0])+(tri[2,0]-tri[1,0])*(gy-tri[2,1]))/D; w1=((tri[2,1]-tri[0,1])*(gx-tri[2,0])+(tri[0,0]-tri[2,0])*(gy-tri[2,1]))/D; return w0,w1,1-w0-w1
# canvas = the jacket seen from the front, without light
can=np.zeros((CH,CW,3),np.float32); zc=np.full((CH,CW),-9.)
for f,nz in FT:
    t=np.stack(px(X[f],pos[f,1]),1); a=np.floor(t.min(0)).astype(int); b=np.ceil(t.max(0)).astype(int); a=np.maximum(a,0); b=np.minimum(b,[CW-1,CH-1])
    if (b<a).any(): continue
    gx,gy=np.meshgrid(np.arange(a[0],b[0]+1),np.arange(a[1],b[1]+1)); w=bary(t,gx,gy)
    if w is None: continue
    z=sum(w[i]*pos[f[i],2] for i in range(3)); m=(w[0]>=-1e-3)&(w[1]>=-1e-3)&(w[2]>=-1e-3)&(z>zc[gy,gx])
    if not m.any(): continue
    u=sum(w[i]*UV[f[i],0] for i in range(3)); v=sum(w[i]*UV[f[i],1] for i in range(3))
    can[gy[m],gx[m]]=cv2.remap(tex0,(u*1024-.5).astype(np.float32),(v*1024-.5).astype(np.float32),cv2.INTER_LINEAR)[m]; zc[gy[m],gx[m]]=z[m]
orig=can.copy(); have=zc>-5
yy,xx=np.mgrid[:CH,:CW].astype(np.float32); wx=xx/K-XW; wy=Y1-yy/K
# 1) collar tabs move outwards a little, fading out to the side, to make room for the shirt
sm=lambda e0,e1,v:(lambda t:t*t*(3-2*t))(np.clip((v-e0)/(e1-e0),0,1))
amp=.0125*sm(1.625,1.655,wy)*(1-sm(.040,.078,np.abs(wx)))*sm(.0,.012,np.abs(wx))
can=cv2.remap(can,((wx-np.sign(wx)*amp+XW)*K).astype(np.float32),yy,cv2.INTER_LINEAR)
# cloth to fill with, taken from the plain chest
rng=np.random.default_rng(5); tile=orig[int((Y1-1.625)*K):int((Y1-1.585)*K),int((XW+.045)*K):int((XW+.105)*K)]; g_=np.tile(np.vstack([np.hstack([tile,tile[:,::-1]]),np.hstack([tile[::-1],tile[::-1,::-1]])]),(6,4,1))[:CH,:CW]
def poly(pts): m=np.zeros((CH,CW),np.uint8); cv2.fillPoly(m,[np.round(P_(pts)*16).astype(np.int32)],255,cv2.LINE_AA,4); return m.astype(np.float32)/255
def put(m,col,a=1.): 
    global can; m=(m*a)[...,None]; can=can*(1-m)+np.asarray(col,np.float32)*m
def line(pts,wd,col,a=1.,blur=0):
    m=np.zeros((CH,CW),np.uint8); cv2.polylines(m,[np.round(P_(pts)*16).astype(np.int32)],False,255,wd,cv2.LINE_AA,4); m=m.astype(np.float32)/255
    if blur: m=cv2.GaussianBlur(m,(0,0),blur)
    put(m,col,a)
def curve(pts,n=24):   # smooth line through points
    p=np.array(pts,float); t=np.linspace(0,1,len(p)); s=np.linspace(0,1,n); 
    c=[np.polyfit(t,p[:,i],min(len(p)-1,2)) for i in (0,1)]; return [(np.polyval(c[0],q),np.polyval(c[1],q)) for q in s]
CL=(-.063,1.648); CR=(.063,1.648)                               # lower corners of the collar
ap=(-.013,1.552)                                                 # where the lapels cross
VL=curve([(-.039,1.708),(-.031,1.640),(-.008,1.571)]); VR=curve([(.039,1.708),(.026,1.628),ap])
LL=[(-.063,1.643),(-.088,1.628),(-.052,1.585),(-.010,1.553)]; LR=[(.063,1.643),(.088,1.628),(.048,1.580),(-.013,1.542),(-.0187,1.525)]
# 2) lapels: plain cloth over the old front edge and the two upper buttons
area=poly([(-.034,1.70),(-.045,1.665),CL]+LL[:-1]+[(-.022,1.556),(-.022,1.535),(.030,1.535),(.030,1.558)]+LR[:3][::-1]+[CR,(.045,1.665),(.034,1.70)]); area=cv2.GaussianBlur(area,(0,0),5)
put(area,g_)
fold=np.exp(-((wx*0+0))) 
# lapel edges: shadow outside, light seam inside
for L_ in (LL,LR):
    line(L_,26,(6,6,6),.75,7); line(L_,9,(70,70,70),.95); 
    ins=[(x*.90 if abs(x)>.02 else x,y+.0045) for x,y in L_[1:-1]]; line(ins,6,(48,48,48),.6)
for s_ in (-1,1):                                               # seam between collar and lapel, collar edge
    line([(s_*.034,1.668),(s_*.063,1.646)],20,(6,6,6),.7,5); line([(s_*.034,1.668),(s_*.063,1.646)],8,(66,66,66),.9)
# 3) shirt
V_=VL+VR[::-1]+[(.036,1.730),(-.036,1.730)]
shirt=poly(V_); put(shirt,(150,152,154)); sh=cv2.GaussianBlur(shirt,(0,0),16); put(shirt,(92,94,97),1); put(shirt*np.clip(sh*1.9-.75,0,1),(158,161,163))
# shirt collar points
for s_ in (-1,1):
    fl=[(s_*.0085,1.6945),(s_*.010,1.730),(s_*.040,1.730),(s_*.0325,1.672),(s_*.0215,1.650),(s_*.0075,1.676)]; m=poly(fl)*shirt; put(cv2.GaussianBlur(poly([(x,y-.003) for x,y in fl]),(0,0),7)*shirt,(95,97,100),.7); put(m,(188,190,192)); line(fl[3:]+[fl[0]],8,(88,90,94),.95)
flat=np.maximum(area,shirt)   # here the old buttons and the front edge must also go from the normal map
# 4) tie
tie=poly([(-.0070,1.670),(.0070,1.670),(.0135,1.600),(.0145,1.54),(-.0175,1.54),(-.0135,1.600)])*shirt; put(cv2.GaussianBlur(tie,(0,0),8)*shirt,(70,72,75),.8); put(tie,(20,19,19))
kn=poly([(-.0125,1.7100),(.0125,1.7100),(.0078,1.669),(-.0078,1.669)]); put(kn,(27,26,26)); line([(-.0078,1.669),(.0078,1.669)],8,(4,4,4),.95); line([(-.0035,1.660),(-.0065,1.585)],13,(58,56,56),.75,4); line([(-.0045,1.692),(-.003,1.674)],12,(66,64,64),.8,3)
# opening edges over the shirt
for E_ in (VL,VR): line(E_,18,(8,8,8),.8,4); line([(x+(-.002 if E_ is VL else .002),y) for x,y in E_],8,(74,74,74),.95)
# thin white edge of the shirt collar along the neck opening
rim=np.zeros((CH,CW),np.float32); top=np.full(CW,np.nan)
h=have.argmax(0).astype(float); ok=have.any(0); d_=yy-h[None]; rim=((d_>=-2)&(d_<.0062*K)&(np.abs(wx)>.026)&(np.abs(wx)<.078)&ok[None]).astype(np.float32); rim*=(1-sm(.060,.078,np.abs(wx))); put(cv2.GaussianBlur(rim,(0,0),2.5),(180,182,184))
can=np.where(have[...,None],can,orig)
NM=np.zeros((1024,1024),np.float32); out=tex0.copy(); W=np.zeros((1024,1024),np.float32); cb=cv2.GaussianBlur(can,(0,0),2.6); filled=cb.copy()
# fill outside the silhouette so the rim gets no background
inv=(~have).astype(np.uint8); 
for f,nz in sorted(FT,key=lambda t:t[1]):
    q=UV[f]*1024; a=np.floor(q.min(0)-1).astype(int); b=np.ceil(q.max(0)+1).astype(int); gx,gy=np.meshgrid(np.arange(a[0],b[0]+1),np.arange(a[1],min(b[1],1023)+1)); w=bary(q,gx+.5,gy+.5)
    if w is None: continue
    m=np.minimum(np.minimum(w[0],w[1]),w[2])>=-.02
    if not m.any(): continue
    cx=sum(w[i]*X[f[i]] for i in range(3)); cy=sum(w[i]*pos[f[i],1] for i in range(3)); mx=((cx+XW)*K).astype(np.float32); my=((Y1-cy)*K).astype(np.float32)
    c=cv2.remap(can,mx,my,cv2.INTER_LINEAR); c2=cv2.remap(cb,mx,my,cv2.INTER_LINEAR); o=cv2.remap(orig,mx,my,cv2.INTER_LINEAR); hv=cv2.remap(have.astype(np.float32),mx,my,cv2.INTER_LINEAR)
    k=(np.clip(np.abs(c2-cv2.remap(cv2.GaussianBlur(orig,(0,0),2.6),mx,my,cv2.INTER_LINEAR)).max(-1)/4,0,1)*(hv>.6)*(cy>1.50)*(np.abs(cx)<np.where(cy>1.655,.080,.125))*np.clip((nz-(.12 if cy.mean()<1.655 else .25))/.15,0,1))[...,None]
    fm=cv2.remap(flat,mx,my,cv2.INTER_LINEAR)*(cy>1.525); NM[gy[m],gx[m]]=np.maximum(NM[gy[m],gx[m]],fm[m])
    n_=tex0[gy,gx]*(1-k)+c2*k; out[gy[m],gx[m]]=n_[m]; W[gy[m],gx[m]]=np.maximum(W[gy[m],gx[m]],k[...,0][m])
out=np.clip(out,0,255).astype(np.uint8)
