exec(open('/work/asset/render.py').read())
N=2; SZ=1024*N
B2=cv2.imread('/work/files/5bc42e9a-image.png'); base=cv2.imread('/tmp/base1.png')
# which way round is the symbol drawn? compare with a right-facing one turned 45 degrees and with its mirror image
g=np.zeros((101,101),np.uint8); R=lambda a,b,c,d:cv2.rectangle(g,(a,b),(c,d),255,-1)
R(43,8,57,92); R(8,43,92,57); R(43,8,92,22); R(78,43,92,92); R(8,78,57,92); R(8,8,22,57)      # right-facing: top arm points right, right arm down, bottom arm left, left arm up
cx,cy,rx,ry=650+504/3.2,890+238/3.2,114/3.2,132/3.2
d=cv2.cvtColor(cv2.warpAffine(B2,np.float32([[2*rx/101,0,cx-rx],[0,2*ry/101,cy-ry]]),(101,101),flags=cv2.WARP_INVERSE_MAP|cv2.INTER_LINEAR),cv2.COLOR_BGR2GRAY); dk=255-d
yy,xx=np.mgrid[:101,:101]; msk=((xx-50)**2+(yy-50)**2<44**2)
best={}
for nm,gg in (('right-facing',g),('mirrored',g[:,::-1])):
    best[nm]=max((np.corrcoef(cv2.warpAffine(gg,cv2.getRotationMatrix2D((50,50),a,s),(101,101))[msk],dk[msk])[0,1].round(3),a,s) for a in range(0,360,5) for s in (.75,.85,.95,1.05))
print('symbol as you painted it:',best)
# 3D position of every texel of the left sleeve
F0=[f for f in G['lod0_body'] if UV[f,0].min()>.64 and UV[f,1].min()>.78 and pos[f,0].max()<0 and pos[f,1].min()>1]
P3=np.full((SZ,SZ,3),np.nan,np.float32)
for f in F0:
    q=UV[f]*SZ; a,b=np.floor(q.min(0)-3).astype(int),np.ceil(q.max(0)+3).astype(int); gx,gy=np.meshgrid(np.arange(a[0],min(b[0]+1,SZ)),np.arange(a[1],min(b[1]+1,SZ))); D=(q[1,1]-q[2,1])*(q[0,0]-q[2,0])+(q[2,0]-q[1,0])*(q[0,1]-q[2,1])
    if abs(D)<1e-6: continue
    w0=((q[1,1]-q[2,1])*(gx-q[2,0])+(q[2,0]-q[1,0])*(gy-q[2,1]))/D; w1=((q[2,1]-q[0,1])*(gx-q[2,0])+(q[0,0]-q[2,0])*(gy-q[2,1]))/D; w2=1-w0-w1
    ins=(w0>=0)&(w1>=0)&(w2>=0); near=(np.minimum(np.minimum(w0,w1),w2)>-.25)&np.isnan(P3[gy,gx,0]); p=w0[...,None]*pos[f[0]]+w1[...,None]*pos[f[1]]+w2[...,None]*pos[f[2]]
    m=ins|near; P3[gy[m],gx[m]]=p[m]
S=np.unique(np.concatenate(F0)); up=S[(UV[S,0]*1024>735)&(UV[S,0]*1024<880)]; lo=S[(UV[S,0]*1024>850)&(UV[S,0]*1024<905)]; hi=S[(UV[S,0]*1024>735)&(UV[S,0]*1024<800)]
c0=pos[up].mean(0); ax=pos[lo].mean(0)-pos[hi].mean(0); ax/=np.linalg.norm(ax); print('upper arm axis',ax.round(2),'centre',c0.round(2))
v=P3-c0; t=(v*ax).sum(-1); r=v-t[...,None]*ax; out=np.array([-1.,0,0]); out-=out@ax*ax; out/=np.linalg.norm(out); side=np.cross(ax,out)
th=np.arctan2((r*side).sum(-1),(r*out).sum(-1)); rad=np.nanmedian(np.linalg.norm(r,axis=-1)[np.abs(t)<.05]); s=th*rad; print('arm radius',rad)
W=.105; T0=-.012; a=(t-T0)/W   # -.5 .. .5 across the band
band=np.abs(a)<=.5; big=cv2.resize(base,(SZ,SZ),interpolation=cv2.INTER_CUBIC).astype(np.float32)
L=big.mean(2); shade=np.clip(cv2.GaussianBlur(L,(0,0),1.2*N)/np.nanmean(L[band]),.55,1.45)[...,None]
rng=np.random.default_rng(3); weave=cv2.GaussianBlur(rng.normal(0,1,(SZ,SZ)).astype(np.float32),(0,0),1.1)[...,None]*9
red=np.array([38,30,158],np.float32); col=(red+weave)*(.72+.28*shade)
e=np.abs(np.abs(a)-.40)<.028; col[e]=np.array([20,18,18])*shade[e]                          # black edge lines
# your own disc: x = around the arm, y = along the arm (shoulder up); seen from outside
rd=.038; dx=(s-float(globals().get('sh_s',0)))/rd; dy=(t-T0)/rd; inside=(dx**2+dy**2<=1)
FLIP=1
mx=(cx+FLIP*dx*rx*.985).astype(np.float32); my=(cy+dy*ry*.985).astype(np.float32)
disc=cv2.remap(cv2.resize(B2,None,fx=1,fy=1),np.nan_to_num(mx),np.nan_to_num(my),cv2.INTER_CUBIC).astype(np.float32)*(.8+.2*shade)
col[inside]=disc[inside]
# back to the flat image; soft edge
al=np.clip((.5-np.abs(np.nan_to_num(a,nan=9)))*W/.0016,0,1)[...,None].astype(np.float32)
res=big*(1-al)+np.nan_to_num(col)*al; res=cv2.resize(res,(1024,1024),interpolation=cv2.INTER_AREA)
