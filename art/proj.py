"""paint on the soldier as seen straight from the front and put it back on the flat texture"""
exec(open('/work/asset/render.py').read())
def bary(t,gx,gy):
    D=(t[1,1]-t[2,1])*(t[0,0]-t[2,0])+(t[2,0]-t[1,0])*(t[0,1]-t[2,1])
    if abs(D)<1e-7: return None
    a=((t[1,1]-t[2,1])*(gx-t[2,0])+(t[2,0]-t[1,0])*(gy-t[2,1]))/D; b=((t[2,1]-t[0,1])*(gx-t[2,0])+(t[0,0]-t[2,0])*(gy-t[2,1]))/D; return a,b,1-a-b
class Front:
    def __init__(s,tex,tris,x0,x1,y0,y1,K=3000):
        s.t=tex.astype(np.float32); s.x0,s.y1,s.K=x0,y1,K; s.W,s.H=int((x1-x0)*K),int((y1-y0)*K); X=-pos[:,0]; s.X=X; s.F=[]
        s.c=np.zeros((s.H,s.W,3),np.float32); z=np.full((s.H,s.W),-9.); s.id=np.full((s.H,s.W),-1)
        for f in tris:
            P=np.stack([X[f],pos[f,1],pos[f,2]],1); n=np.cross(P[1]-P[0],P[2]-P[0]); n/=np.linalg.norm(n)+1e-9
            q=s.px(np.stack([X[f],pos[f,1]],1)); a=np.maximum(np.floor(q.min(0)).astype(int),0); b=np.minimum(np.ceil(q.max(0)).astype(int),[s.W-1,s.H-1])
            if (b<a).any(): continue
            gx,gy=np.meshgrid(np.arange(a[0],b[0]+1),np.arange(a[1],b[1]+1)); w=bary(q,gx,gy)
            if w is None: continue
            zz=sum(w[i]*pos[f[i],2] for i in range(3)); m=(np.minimum(np.minimum(w[0],w[1]),w[2])>=-1e-3)&(zz>z[gy,gx])
            if not m.any(): continue
            u=sum(w[i]*UV[f[i],0] for i in range(3)); v=sum(w[i]*UV[f[i],1] for i in range(3))
            s.c[gy[m],gx[m]]=cv2.remap(s.t,(u*1024-.5).astype(np.float32),(v*1024-.5).astype(np.float32),cv2.INTER_LINEAR)[m]; z[gy[m],gx[m]]=zz[m]; s.id[gy[m],gx[m]]=len(s.F); s.F.append((f,abs(n[2])))
        s.z=z.astype(np.float32); s.vis=set(np.unique(s.id)); s.o=s.c.copy()
    def px(s,p): p=np.asarray(p,float); return np.stack([(p[...,0]-s.x0)*s.K,(s.y1-p[...,1])*s.K],-1)
    def mask(s,pts): m=np.zeros((s.H,s.W),np.uint8); cv2.fillPoly(m,[np.round(s.px(pts)*16).astype(np.int32)],255,cv2.LINE_AA,4); return m.astype(np.float32)/255
    def line(s,pts,w,col): m=np.zeros((s.H,s.W),np.uint8); cv2.polylines(m,[np.round(s.px(pts)*16).astype(np.int32)],False,255,max(1,int(w*s.K)),cv2.LINE_AA,4); s.put(m.astype(np.float32)/255,col)
    def put(s,m,col): m=m[...,None]; s.c=s.c*(1-m)+np.asarray(col,np.float32)*m
    def image(s,img,al,cx,cy,w,shadow=.7):
        h=w*img.shape[0]/img.shape[1]; q=s.px([(cx-w/2,cy+h/2),(cx+w/2,cy+h/2),(cx-w/2,cy-h/2)]); M=cv2.getAffineTransform(np.float32([[0,0],[img.shape[1],0],[0,img.shape[0]]]),np.float32(q))
        k=max(1,int(img.shape[1]/(w*s.K))); I=cv2.warpAffine(cv2.GaussianBlur(img,(0,0),.5*k+.1),M,(s.W,s.H),flags=cv2.INTER_AREA); A=cv2.warpAffine(cv2.GaussianBlur(al,(0,0),.5*k+.1),M,(s.W,s.H))
        s.put(cv2.GaussianBlur(A,(0,0),.0018*s.K)*shadow,(8,8,8)); s.put(A,I)
    def back(s):
        out=s.t.copy(); B=cv2.GaussianBlur(s.c,(0,0),max(.6,s.K/1500)); O=cv2.GaussianBlur(s.o,(0,0),max(.6,s.K/1500))
        for i,(f,nz) in enumerate(s.F):
            if i not in s.vis or nz<.12: continue
            q=UV[f]*1024; a=np.floor(q.min(0)-1).astype(int); b=np.ceil(q.max(0)+1).astype(int); gx,gy=np.meshgrid(np.arange(a[0],b[0]+1),np.arange(a[1],b[1]+1)); w=bary(q,gx+.5,gy+.5)
            if w is None: continue
            m=(np.minimum(np.minimum(w[0],w[1]),w[2])>=-.03)&(gx>=0)&(gy>=0)&(gx<1024)&(gy<1024)
            if not m.any(): continue
            c=s.px(np.stack([sum(w[j]*s.X[f[j]] for j in range(3)),sum(w[j]*pos[f[j],1] for j in range(3))],-1)).astype(np.float32)
            zt=sum(w[j]*pos[f[j],2] for j in range(3)); zb=cv2.remap(cv2.dilate(s.z,np.ones((3,3),np.uint8)) if 0 else s.z,c[...,0],c[...,1],cv2.INTER_NEAREST); ok=(zt>zb-.012)[...,None]; n=cv2.remap(B,c[...,0],c[...,1],cv2.INTER_LINEAR); o=cv2.remap(O,c[...,0],c[...,1],cv2.INTER_LINEAR); k=np.clip(np.abs(n-o).max(-1,keepdims=True)/5,0,1)*ok; gx_,gy_=gx[m],gy[m]; out[gy_,gx_]=(s.t[gy_,gx_]*(1-k[m])+n[m]*k[m])
        return np.clip(out,0,255).astype(np.uint8)
def eagle(tint):
    B=cv2.imread('/work/files/baaed1a9-image.png')[492:1046,788:1902]; g=cv2.cvtColor(B,cv2.COLOR_BGR2GRAY); m=(np.abs(B.astype(int)-62).max(2)>14).astype(np.uint8); m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8)); n,l,st,_=cv2.connectedComponentsWithStats(m); k=1+st[1:,4].argmax(); m=(l==k).astype(np.uint8)
    cs,_=cv2.findContours(m,cv2.RETR_EXTERNAL,cv2.CHAIN_APPROX_NONE); m[:]=0; cv2.drawContours(m,cs,-1,1,-1); s=np.clip((g.astype(np.float32)-95)/110,.12,1.1)[...,None]; return s*np.array(tint,np.float32),m.astype(np.float32)

def ironcross(ribbon=0.):
    """black cross, silver rim all round, optional red-white-black ribbon above. returns image, alpha (cross is 400 px wide)"""
    n=400; h=int(n*(1+ribbon)); m=np.zeros((h,n),np.uint8); oy=h-n; s=np.linspace(0,1,30); hw=.085+.30*s**1.9
    for w in range(4):
        a=w*np.pi/2; c,q=np.cos(a),np.sin(a); y=.02+.47*s; P=np.concatenate([np.stack([hw,y],1),np.stack([-hw[::-1],y[::-1]],1)]); R=np.stack([P[:,0]*c-P[:,1]*q,P[:,0]*q+P[:,1]*c],1); cv2.fillPoly(m,[np.int32((R+.5)*n+[0,oy])],255,cv2.LINE_AA)
    cv2.rectangle(m,(160,oy+160),(240,oy+240),255,-1); inn=cv2.erode(m,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(43,43)))
    I=np.zeros((h,n,3),np.float32); A=np.zeros((h,n),np.float32)
    if ribbon:
        a,b=118,282; top=int(oy*.0); bot=oy+14
        for x0,x1,cl in ((a,b,(24,23,23)),(a+22,b-22,(176,182,186)),(a+44,b-44,(34,28,168))): I[top:bot,x0:x1]=cl
        A[top:bot,a:b]=1
    I[m>127]=(178,183,187); g=cv2.dilate(inn,np.ones((9,9),np.uint8)); I[(g>127)]=(120,124,128); I[inn>127]=(17,16,16); A=np.maximum(A,m.astype(np.float32)/255); return I,A
def medal(f,cx,cy,w,ribbon=0.):
    I,A=ironcross(ribbon); f.image(I,A,cx,cy+w*ribbon/2,w,.9)
