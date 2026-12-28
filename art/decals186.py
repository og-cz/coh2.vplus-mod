"""1.8.6: his decals of 28 Dec for OKW (black lettering, white lettering on the dark vehicles) and the white open cross of the Ostheer"""
import sys; sys.path[:0]=['/home/claude/asset','/home/claude']
import cv2,numpy as np,marksheet as MS,signs186 as SG
U='/home/claude/asset/decal_src/'; K=2; W=MS.W; BL=MS.BLK
def up(m,w,h,f=8):
    """black shape of his picture -> clean mask that fits w x h (sheet pixels)"""
    ys,xs=np.where(m>.5); m=m[ys.min():ys.max()+1,xs.min():xs.max()+1]; s=min(w/m.shape[1],h/m.shape[0])*K; b=cv2.resize(m,None,fx=f,fy=f,interpolation=cv2.INTER_CUBIC); b=cv2.GaussianBlur(b,(0,0),f*.45); b=np.clip((b-.5)*4+.5,0,1); return cv2.resize(b,(round(m.shape[1]*s),round(m.shape[0]*s)),interpolation=cv2.INTER_AREA)
def put(S,m,cx,cy,col):   # cx,cy as seen (y down); the sheet lies upside down
    c=np.zeros((1024*K,1024*K),np.float32); h,w=m.shape; x,y=round(cx*K-w/2),round(cy*K-h/2); c[y:y+h,x:x+w]=m; S.lay(c[::-1].copy(),col); return c
def edge(S,m,cx,cy,r,fill=False):
    p=int(r*K)+4; q=np.pad(m,p); e=cv2.GaussianBlur(cv2.dilate(q,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(int(2*r*K)+1,)*2)),(0,0),.7)
    if fill: e=np.maximum(e,cv2.morphologyEx(q,cv2.MORPH_CLOSE,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(fill*K,)*2)))
    put(S,e,cx,cy,W); put(S,m,cx,cy,BL)
rd=lambda f:cv2.imread(U+f,-1)
eagle=1-np.clip((rd('81f611f0-image.png')[...,:3].astype(np.float32).max(2)-60)/110,0,1)
de=rd('46698ace-image.png')[...,3].astype(np.float32)/255; de[:, :]=np.where(np.arange(de.shape[1])<560,de,0)
n,l,st,_=cv2.connectedComponentsWithStats((de>.4).astype(np.uint8)); 
for i in range(1,n):
    if st[i,4]<60: de[l==i]=0
ss=(rd('88a1db89-image.png')[...,:3].astype(np.float32).max(2)/255); _q=rd('b05bcd48-image.png').astype(np.float32); sa=_q[...,3]/255*(1-_q[...,:3].max(2)/255)
nazi=1-np.clip((rd('b6e57b77-image.png')[14:236,46:382,:3].astype(np.float32).max(2)-60)/130,0,1); nazi[:, :]*=1
n,l,st,_=cv2.connectedComponentsWithStats((nazi>.4).astype(np.uint8))
for i in range(1,n):
    if st[i,0]<76 and st[i,1]>150: nazi[l==i]=0
_h=np.zeros((900,900),np.float32)
for r_,l_ in enumerate(('X.XXX','X.X..','XXXXX','..X.X','XXX.X')):
    for c_,x_ in enumerate(l_):
        if x_=='X': _h[200+100*r_:300+100*r_,200+100*c_:300+100*c_]=1
hk=cv2.warpAffine(_h,cv2.getRotationMatrix2D((449.5,449.5),45,1.),(900,900),flags=cv2.INTER_LINEAR); hk=cv2.resize(hk,(225,225),interpolation=cv2.INTER_AREA)
def two(S,f,w,h,cx,cy):
    i=rd(f).astype(np.float32); a=i[...,3]/255; b=a*i[...,:3].max(2)/255; r=min(w/a.shape[1],h/a.shape[0])*K; z=(round(a.shape[1]*r),round(a.shape[0]*r)); q=lambda m:cv2.resize(m,z,interpolation=cv2.INTER_AREA if r<1 else cv2.INTER_CUBIC).clip(0,1)
    put(S,q(a),cx,cy,BL); put(S,q(b),cx,cy,W)
def plate(t,w,h):
    from PIL import Image,ImageDraw,ImageFont
    f=ImageFont.truetype('/tmp/fnt/germania-one-latin-400-normal.ttf',400); b=f.getbbox(t); I=Image.new('L',(b[2]-b[0],b[3]-b[1]),0); ImageDraw.Draw(I).text((-b[0],-b[1]),t,255,f); m=cv2.resize(np.array(I,np.float32)/255,(w*K,h*K),interpolation=cv2.INTER_AREA); o=np.zeros((96*K,444*K),np.float32); y,x=(96*K-h*K)//2,(444*K-w*K)//2; o[y:y+h*K,x:x+w*K]=m; return o
def clear(S,x0,y0,x1,y1): S.a[(1024-y1)*K:(1024-y0)*K,x0*K:x1*K]=0
VER='A'
crp=lambda f:1-rd(f)[14:,10:930,:3].astype(np.float32).max(2)/255
def img(f):
    i=rd(f)[14:200,10:900].astype(np.float32); m=(1-i[...,:3].max(2)/255)*i[...,3]/255
    n,l,st,_=cv2.connectedComponentsWithStats((m>.35).astype(np.uint8)); 
    for j in range(1,n):
        if st[j,4]<400: m[l==j]=0
    y,x=np.where(m>.5); m=m[y.min():y.max()+1,x.min():x.max()+1]; return cv2.GaussianBlur(cv2.resize(m,None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC),(0,0),1.5).clip(0,1)
def sheet(k):
    """k: okw, okd (dark vehicles) or ost"""
    S=MS.Sheet(); (bx,by,_),(sx,sy,_)=MS.BIG,MS.SM
    if k=='ost':
        MS.orig(S,'german',MS.W)
        for x,y,R in((bx,by,236),(sx,sy,116)): S.poly(MS.edges(x,y,R,R*.185,R*.125),MS.W)
        clear(S,254,0,511,128); e_=cv2.imread('/home/claude/asset/decal_src/heer_eagle.png')[...,:3].astype(np.float32).max(2)/255; e_=np.clip((e_-.40)/.35,0,1); n,l,st,_=cv2.connectedComponentsWithStats((e_>.5).astype(np.uint8))
        for j in range(1,n):
            x0,y0,w0,h0=st[j,:4]
            if x0==0 or y0==0 or x0+w0>=e_.shape[1] or y0+h0>=e_.shape[0]: e_[l==j]=0      # the white round the shield
        put(S,up(e_,170,122),383,64,W)      # 322 -> the eagle of his picture, without the shield
        return S
    T=W   # 1.8.7: all lettering white
    for x,y,R in((bx,by,236),(sx,sy,116)): S.poly([MS.cross(x,y,R,R*.17)],MS.BLK); S.poly(MS.edges(x,y,R,R*.150,R*.085),MS.W)
    put(S,SG.fit(img('71ce466d-image.png'),470,84),768,64,T); put(S,SG.fit(img('292e428b-image.png'),470,100),768,192,T); put(S,up(de,496,170),768,384,T)
    put(S,up(nazi,246,122),383,64,W); put(S,up(hk,118,118),383,192,W); put(S,up(ss,100,104),320,578,W)
    m=up(sa,100,100); dc=np.zeros((112*K,112*K),np.float32); cv2.circle(dc,(56*K,56*K),53*K,1.,-1,cv2.LINE_AA); put(S,dc,447,578,W); put(S,m,447,578,BL)
    two(S,'d90ebe97-image.png',112,112,319,704); two(S,'9393ceb0-image.png',118,118,447,705); put(S,SG.fit(SG.trident(),104,112),319,832,W); put(S,SG.fit(SG.lehr(),118,112),447,832,W)
    h=MS.Sheet(); MS.orig(h,'german',MS.W); q=h.a[::-1][(512)*K:640*K,384*K:512*K]; put(S,SG.fit(cv2.GaussianBlur(q,(0,0),.6),112,104),447,960,W)      # steel helmet of Grossdeutschland, the game's own drawing
    return S
def make(k):
    S=sheet(k); o=MS.Sheet; MS.Sheet=lambda:S; c,a=MS.make('none'); MS.Sheet=o
    if k=='okw':   # 1.8.8: number plates and Deutschland without chips, so they stay clean from far away
        y0,y1,x0,x1=1024-500,1024,512,1024; m=cv2.resize(S.a,(1024,1024),interpolation=cv2.INTER_AREA)[y0:y1,x0:x1]; m=np.clip(cv2.GaussianBlur(m,(0,0),.6)*1.25,0,1); a[y0:y1,x0:x1]=(m*255).astype(np.uint8); c[y0:y1,x0:x1]=np.uint8(W)
    return soft(c,a,*((.75,) if k=='okw' else (.84,(190,203,210))))
def soft(c,a,op=.75,col=(182,195,202)):
    """1.8.45: the white is a softer, warmer white at 75 %, a little uneven like old paint; black stays solid"""
    f=c.astype(np.float32); lum=f.max(2); w=np.clip((lum-40)/110,0,1)[...,None]; r=np.random.default_rng(45); n=cv2.GaussianBlur(r.normal(0,1,(1024,1024)).astype(np.float32),(0,0),9); n/=n.std(); m=cv2.GaussianBlur(r.normal(0,1,(1024,1024)).astype(np.float32),(0,0),1.6); m/=m.std()
    k=np.clip(op+.05*n+.03*m,op-.15,op+.09)[...,None]; o=f*(1-w)+np.array(col,np.float32)*w; al=a.astype(np.float32)[...,None]*(1-w+w*k)
    return o.clip(0,255).astype(np.uint8),al[...,0].clip(0,255).astype(np.uint8)
if __name__=='__main__':
    T_=[]
    for k,n,bg in(('okw','OKW',(0x5E,0x67,0x69)),('ost','Ostheer',(152,138,99))):
        c,a=make(k); a=a[...,None]/255.; g=(c*a+np.array(bg[::-1])*(1-a)).astype(np.uint8)[::-1][:,236:]; h_=np.full((70,g.shape[1],3),30,np.uint8); cv2.putText(h_,n,(16,46),0,.95,(120,214,255),2,cv2.LINE_AA); T_.append(np.pad(np.vstack([h_,g]),((0,0),(0,14),(0,0)),constant_values=30))
    cv2.imwrite('/mnt/user-data/outputs/uniform/New decals.png',np.hstack(T_))
