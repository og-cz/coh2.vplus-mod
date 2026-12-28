"""parts.npz -> vplus_kubelwagen.rgm + textures (dif BC1, nrm BC3), all in /tmp/kub/out"""
import sys,glob,os; sys.path[:0]=['/work','/work/asset']; from veh import *; import cv2,tex
N='vplus_kubelwagen'; G_='c4a1f7de92b84f0d8e6b35a07c1d2f94'; D='art\\armies\\%s\\vehicles\\%s\\%s'%(G_,N,N); OLD='art\\armies\\west_german\\vehicles\\kubelwagen\\kubelwagen'; OUT='/tmp/kub/out/'; os.makedirs(OUT,exist_ok=True)
S=1.137; OY=.965; Z=np.load('/tmp/kub/parts.npz'); src=glob.glob('/tmp/kub/hi/**/kubelwagen.rgm',recursive=True)[0]
raw=open(src,'rb').read(); L=ck.parse(raw); M=meshes(L)[1]; K=M[5]; g,el,V0,tail,h0=read(K[0][5]); P0=V0[:,:12].copy().view('<f4')
def game(a):   # blender -> game: x=-X, y=Z, z=-Y (mirrors, so the winding is reversed)
    p=np.stack([-a[:,0]*S,a[:,2]*S+OY,-a[:,1]*S],1); n=np.stack([-a[:,3],a[:,5],-a[:,4]],1); mi=a[:,8].astype(int); u=(a[:,6]+(mi-1)%2)/2; v=((1-a[:,7])+(mi-1)//2)/2
    q=np.concatenate([p,n,np.stack([u,v],1)],1).reshape(-1,3,8)[:,::-1]; return q.copy()
body=game(Z['body']); W={}
gb={x[0]:(P0[np.unique(x[1])].min(0),P0[np.unique(x[1])].max(0)) for x in g}
for k,n in(('wfl','GEO_frontwheel_left'),('wfr','GEO_frontwheel_right'),('wrl','GEO_wheel_left_rear_A'),('wrr','GEO_wheel_right_rear_A')):
    q=game(Z[k]); lo,hi=gb[n]; c=(lo+hi)/2; f=q[...,:3].reshape(-1,3); m=(f.min(0)+f.max(0))/2; r=(hi[1]-lo[1])/(f[:,1].max()-f[:,1].min()); q[...,:3]=(q[...,:3]-m)*np.array([1,r,r])+c; W[n]=q.astype(np.float32); print(n,'radius x%.3f'%r,'moved',(c-m).round(3))
st=game(Z['steer']); f=st[...,:3].reshape(-1,3); lo,hi=gb['GEO_steeringwheel']; mv=(lo+hi)/2-(f.min(0)+f.max(0))/2; print('steering moved',mv.round(3)); st[...,:3]+=mv
# the MG post of the game's car, plain dark metal
T=g[0][1]; k={}; idm=np.array([k.setdefault(tuple(p.round(4)),len(k)) for p in P0]); par=list(range(len(k)))
def r_(a):
    while par[a]!=a: par[a]=par[par[a]]; a=par[a]
    return a
for t in T:
    a,b,c=(int(idm[i]) for i in t); par[r_(a)]=r_(b); par[r_(b)]=r_(c)
C={}
for t in T: C.setdefault(r_(int(idm[t[0]])),[]).append(t)
nv=lambda i:(V0[i,20:23].astype(float)/127.5-1)[::-1]; post=[]
for ts in C.values():
    q=P0[np.unique(ts)]
    if abs(q[:,0]).max()<.06 and q[:,1].max()>1.18 and -.25<q[:,2].mean()<0: post+=[[[*P0[i],*nv(i),.2,.09] for i in t] for t in ts]
post=np.array(post); print('post',len(post),post[...,1].min(),post[...,1].max()); body=np.concatenate([body,post])
def flat(q):
    q=q.copy(); c=(q[...,:3].reshape(-1,3).min(0)+q[...,:3].reshape(-1,3).max(0))/2; a=np.radians(9)*(-1 if c[0]<0 else 1); R=np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]]); q[...,:3]=(q[...,:3]-c)@R.T+c-[0,.07,0]; q[...,3:6]=q[...,3:6]@R.T; q[...,1]=np.maximum(q[...,1],0); return q
tiny=lambda n:body[np.argsort(np.linalg.norm(np.cross(body[:,1,:3]-body[:,0,:3],body[:,2,:3]-body[:,0,:3]),axis=1))[200:201]]
S_={'GEO_chassis_shaker':body,'GEO_steeringwheel':st,**W,'GEO_critical_wheel_rr':flat(W['GEO_wheel_right_rear_A']),'GEO_critical_wheel_rl':flat(W['GEO_wheel_left_rear_A']),'GEO_critical_wheel_fr':flat(W['GEO_frontwheel_right']),'GEO_critical_wheel_fl':flat(W['GEO_frontwheel_left'])}
enc=lambda n:np.clip(np.round((n/(np.linalg.norm(n,axis=1,keepdims=True)+1e-9)+1)*127.5),0,255).astype(np.uint8)[:,::-1]
VV=[]; GG=[]; base=0; rng=[]
for nm,ix,mid in g:
    q=S_.get(nm); q=tiny(nm) if q is None else q; pal=int(V0[ix[0,0],12]); d1=q[:,1]-q[:,0]; d2=q[:,2]-q[:,0]; det=d1[:,6]*d2[:,7]-d2[:,6]*d1[:,7]; ok=abs(det)>1e-10; det=np.where(ok,det,1)[:,None]
    tu=np.where(ok[:,None],(d1[:,:3]*d2[:,7:8]-d2[:,:3]*d1[:,7:8])/det,[1,0,0]); tv=np.where(ok[:,None],(d2[:,:3]*d1[:,6:7]-d1[:,:3]*d2[:,6:7])/det,[0,1,0]); nz=lambda x:x/(np.linalg.norm(x,axis=1,keepdims=True)+1e-9); tu,tv=nz(tu),nz(tv)
    f=q.reshape(-1,8); key=np.round(np.concatenate([f[:,:3]*5000,f[:,3:6]*60,f[:,6:]*8192],1)).astype(int); key=np.concatenate([key,np.repeat(np.sign(det).astype(int),3,0)],1); _,fi,inv=np.unique(key,axis=0,return_index=True,return_inverse=True); inv=inv.ravel(); n=len(fi)
    TU=np.zeros((n,3)); TV=np.zeros((n,3)); np.add.at(TU,inv,np.repeat(tu,3,0)); np.add.at(TV,inv,np.repeat(tv,3,0)); f=f[fi]; nn=nz(f[:,3:6]); TU=nz(TU-nn*(TU*nn).sum(1,keepdims=True)); TV=nz(TV-nn*(TV*nn).sum(1,keepdims=True))
    v=np.zeros((n,V0.shape[1]),np.uint8); v[:,:12]=f[:,:3].astype('<f4').copy().view(np.uint8).reshape(n,12); v[:,12:16]=pal; v[:,16:20]=V0[0,16:20]; v[:,20:23]=enc(nn); v[:,24:27]=enc(TV); v[:,28:31]=enc(TU)
    U=np.clip(np.round(f[:,6:]*8192),0,8191).astype(int); v[:,34]=U[:,0]>>5; v[:,35]=0xE0|(U[:,0]&31); v[:,33]=U[:,1]>>5; v[:,32]=U[:,1]&31; v[:,36:40]=[0,0,0,0xE0]
    t=inv.reshape(-1,3); t=t[(t[:,0]!=t[:,1])&(t[:,1]!=t[:,2])&(t[:,0]!=t[:,2])]; GG.append((nm,(t+base).astype('<u2'),mid,pal)); VV.append(v); rng+=[base,base+n-1]; base+=n
assert base<65535,base; V=np.vstack(VV)
b=bytes([h0])+struct.pack('<I',len(GG))
for nm,ix,mid,_ in GG: b+=struct.pack('<I',ix.size)+ix.tobytes()+mid+struct.pack('<I',len(nm))+nm.encode()
b+=struct.pack('<I',len(el))+b''.join(struct.pack('<3I',*e) for e in el)+struct.pack('<2I',len(V),V.shape[1])+V.tobytes()+tail; K[0][5]=b
R=next(i for i in range(1,len(K)) if K[i][1]==b'DATA'); o=np.frombuffer(K[R][5],'<u2',26).tolist(); w=[]; q=0
assert o==[x for gg in g for x in(int(np.unique(gg[1]).min()),int(np.unique(gg[1]).max()))]; K[R][5]=struct.pack('<26H',*rng)+K[R][5][52:]
I=next(x for x in K if x[1]==b'BIMP')[5]; assert len(I)==10
for p in range(10):
    old=np.frombuffer(I[p][5],'<u2',offset=4); chk=np.concatenate([x[1].ravel() for x in g if V0[x[1][0,0],12]==p]); assert np.array_equal(old,chk),p
    a=np.concatenate([x[1].ravel() for x in GG if x[3]==p]); I[p][5]=struct.pack('<I',len(a))+a.astype('<u2').tobytes()
open(OUT+N+'.rgm','wb').write(raw[:36]+ck.ser(L)); print('verts',len(V),'tris',sum(len(x[1]) for x in GG))
import mkasset as mk
for s in('dif','nrm'): r=mk.retarget(OUT+N+'.rgm',OLD+'_'+s,D+'_'+s); open(OUT+N+'.rgm','wb').write(r)
# textures
rd=lambda i,s:cv2.imread('/tmp/kub/0/Material.00%d_%s'%(i,s)); dif=np.zeros((2048,2048,3),np.uint8); nx=np.zeros((2048,2048),np.uint8); ny=nx.copy(); gl=nx.copy()
for i in(1,2,3,4):
    y,x=((i-1)//2)*1024,((i-1)%2)*1024; s=np.s_[y:y+1024,x:x+1024]; c=rd(i,'baseColor.png').astype(np.float32); m=rd(i,'metallicRoughness_metal.jpg')[...,:1]/255.; ao=rd(i,'metallicRoughness_occl.jpg')[...,:1]/255.; ro=rd(i,'metallicRoughness_rough.jpg')[...,0]/255.; n=rd(i,'normal.jpg')
    dif[s]=np.clip(c*(1-.62*m)*(.35+.65*ao)*.80,0,255); nx[s]=n[...,2]; ny[s]=255-n[...,1]; gl[s]=np.clip(20+40*(1-ro),0,255)
cv2.imwrite(OUT+'dif.png',dif); tex.write(dif,'/tmp/kub/src/kubelwagen_dif.rgt',OUT+N+'_dif.rgt','tool:'+D+'_dif.tga')
def alpha(a):
    h,w=a.shape; B=a.reshape(h//4,4,w//4,4).transpose(0,2,1,3).reshape(-1,16).astype(np.int32); hi,lo=B.max(1),B.min(1); same=hi==lo; pal=np.stack([hi,lo]+[((7-j)*hi+j*lo)//7 for j in range(1,7)],1); ix=abs(B[:,:,None]-pal[:,None]).argmin(2); ix[same]=0; o=np.zeros((len(B),8),np.uint8); o[:,0]=hi; o[:,1]=lo; bits=(ix.astype(np.uint64)<<(3*np.arange(16,dtype=np.uint64))).sum(1)
    for j in range(6): o[:,2+j]=(bits>>np.uint64(8*j))&np.uint64(255)
    return o
import zlib
d=open('/tmp/kub/src/kubelwagen_nrm.rgt','rb').read(); X=ck.parse(d); tx=next(c for c in next(c for c in X if c[1]==b'TSET')[5] if c[1]==b'TXTR'); tx[3]=('tool:'+D+'_nrm.tga').encode()+b'\0'; dx=tx[5][0][5]; gt=lambda t:next(c for c in dx if c[1]==t)
im=np.dstack([np.full_like(gl,44),ny,gl]); a=nx; ms=[]; lv=0
while True:
    h,w=a.shape; p=lambda z:z if min(h,w)>=4 else cv2.copyMakeBorder(z,0,4-h,0,4-w,cv2.BORDER_REPLICATE); co=np.frombuffer(tex.bc1(p(im)),np.uint8).reshape(-1,8); bl=np.concatenate([alpha(p(a)),co],1).tobytes(); ms.append(struct.pack('<4I',lv,w,h,len(bl))+bl)
    if w==1: break
    im=cv2.resize(im,(w//2,h//2),interpolation=cv2.INTER_AREA); a=cv2.resize(a,(w//2,h//2),interpolation=cv2.INTER_AREA); lv+=1
ms=ms[::-1]; tm=struct.pack('<I',len(ms)); td=b''
for r in ms: z=zlib.compress(r,9); z=z if len(z)<len(r) else r; tm+=struct.pack('<2I',len(r),len(z)); td+=z
gt(b'TMAN')[5]=tm; gt(b'TDAT')[5]=td; open(OUT+N+'_nrm.rgt','wb').write(d[:36]+ck.ser(X))
