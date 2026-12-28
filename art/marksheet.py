"""coloured marking sheets, one per army (upside down like the game's own sheets)"""
import sys,struct,zlib,numpy as np,cv2; sys.path[:0]=['/work','/work/asset']
import mkasset as mk,anym; ck=mk.ck; BD='/tmp/shd/bd/art_armies_%s_badges_default_dif.rgt'; BIG,SM=(767,253,250),(384,641,124); K=2
W=(198,205,207); BLK=(24,24,24); RED=(34,34,168); YEL=(40,170,214)   # BGR
class Sheet:
    def __init__(s): s.c=np.zeros((1024*K,1024*K,3),np.float32); s.a=np.zeros((1024*K,1024*K),np.float32)
    def lay(s,m,col): m=m[...,None]; s.c[:]=s.c*(1-m)+np.array(col,np.float32)*m; s.a[:]=np.maximum(s.a,m[...,0])
    def poly(s,P,col): m=np.zeros(s.a.shape,np.float32); cv2.fillPoly(m,[np.int32(np.round(np.array(q)*K*16)) for q in P],1.,cv2.LINE_AA,4); s.lay(m,col)
    def ring(s,cx,cy,r,w,col,gaps=0,rot=0.,gw=.20):
        m=np.zeros(s.a.shape,np.float32); cv2.circle(m,(int(cx*K),int(cy*K)),int(r*K),1.,int(w*K),cv2.LINE_AA)
        if gaps:
            y,x=np.mgrid[:1024*K,:1024*K]; t=np.arctan2(y/K-cy,x/K-cx)
            for g in range(gaps): d=np.abs((t-rot-g*2*np.pi/gaps+np.pi)%(2*np.pi)-np.pi); m*=np.clip((d-gw/2)*r*K+.5,0,1)
        s.lay(m,col)
star=lambda cx,cy,R,q=.382:[(cx+(R if k%2==0 else R*q)*np.sin(k*np.pi/5),cy+(R if k%2==0 else R*q)*np.cos(k*np.pi/5)) for k in range(10)]   # one point down = up on the tank
def cross(cx,cy,R,w): return [(cx-w,cy-R),(cx+w,cy-R),(cx+w,cy-w),(cx+R,cy-w),(cx+R,cy+w),(cx+w,cy+w),(cx+w,cy+R),(cx-w,cy+R),(cx-w,cy+w),(cx-R,cy+w),(cx-R,cy-w),(cx-w,cy-w)]
def edges(cx,cy,R,w,e): return [[(cx+a*x,cy+b*y) for x,y in((w,w),(R,w),(R,w+e),(w+e,w+e),(w+e,R),(w,R))] for a in(-1,1) for b in(-1,1)]
def orig(s,name,col,skip=(),grow=0,boxes=((254,0,512,1024),(510,508,1024,1024))):
    """numbers, plates and unit badges of the game's sheet in one fixed colour"""
    t=anym.tex(BD%name)[...,:3].astype(np.float32).max(2)/255; m=np.zeros((1024,1024),np.float32)
    for a,b,c,d in boxes: m[b:d,a:c]=t[b:d,a:c]
    for cx,cy,r in (BIG,SM): m[max(0,cy-r-6):cy+r+6,cx-r-6:cx+r+6]=0
    m=np.clip(m*1.5,0,1); s.lay(cv2.resize(m,(1024*K,1024*K),interpolation=cv2.INTER_CUBIC).clip(0,1),col)
def make(k):
    s=Sheet(); (bx,by,bR),(sx,sy,sR)=BIG,SM
    if k=='ost':
        orig(s,'german',W)
        for x,y,R in((bx,by,248),(sx,sy,122)): w,e=R*.25,R*.25; s.poly([cross(x,y,R,w)],BLK); s.poly(edges(x,y,R,w,e),W)
    if k=='okw':
        orig(s,'west_german',W)
        for x,y,R in((bx,by,248),(sx,sy,122)): s.poly(edges(x,y,R,R*.19,R*.28),W)
    if k=='usf':
        orig(s,'aef',W)
        for x,y,R in((bx,by,248),(sx,sy,122)): s.ring(x,y,R*.80,R*.15,W,5,np.pi/2,.34); s.poly([star(x,y,R*.98)],W)
    if k=='sov':
        orig(s,'soviet',W); R=246
        s.poly([star(bx,by-14,R*1.02)],YEL); s.poly([star(bx,by-14,R*.90)],RED)
        t=anym.tex(BD%'soviet')[...,:3].astype(np.float32).max(2)/255; m=np.zeros((1024,1024),np.float32); m[sy-sR-4:sy+sR+4,sx-sR-4:sx+sR+4]=t[sy-sR-4:sy+sR+4,sx-sR-4:sx+sR+4]; m=np.clip(m*1.5,0,1); s.lay(cv2.resize(m,(1024*K,)*2).clip(0,1),YEL)
    if k=='uk':
        orig(s,'british',W)
        for x,y,R in((bx,by,248),(sx,sy,122)): s.ring(x,y,R*.925,R*.12,W); s.poly([star(x,y,R*.80)],W)
    r=np.random.RandomState(9); n=cv2.GaussianBlur(r.normal(0,1,(1024,1024)).astype(np.float32),(0,0),2.2); n/=n.std(); g=cv2.GaussianBlur(r.normal(0,1,(1024,1024)).astype(np.float32),(0,0),30); g/=g.std()
    c=cv2.resize(s.c,(1024,1024),interpolation=cv2.INTER_AREA); a=cv2.resize(s.a,(1024,1024),interpolation=cv2.INTER_AREA); c/=np.maximum(cv2.resize((s.a>0).astype(np.float32),(1024,1024),interpolation=cv2.INTER_AREA),1e-3)[...,None]
    c=c*(1+.045*n+.05*g)[...,None]; a=a*np.where(n>2.25,0,1)   # paint: a little uneven, a few chips
    # colour runs on under the edge, so no dark seam appears
    h=a<.02; col=c.copy(); w=(~h).astype(np.float32)
    for q in(3,9,25): b=cv2.GaussianBlur(col*w[...,None],(0,0),q); d=cv2.GaussianBlur(w,(0,0),q); f=(w==0)&(d>1e-4); col[f]=(b/np.maximum(d,1e-6)[...,None])[f]; w=np.where(f,1.,w).astype(np.float32)
    return col.clip(0,255).astype(np.uint8),(a.clip(0,1)*255).astype(np.uint8)
def rgt(col,al,out,label,tpl):
    """BC3 with real see-through; frame of a game file of the same kind and size"""
    import tex; b=open(tpl,'rb').read(); L=ck.parse(b); tx=next(c for c in next(c for c in L if c[1]==b'TSET')[5] if c[1]==b'TXTR'); tx[3]=label.encode()+b'\0'; dx=tx[5][0][5]; g=lambda t:next(c for c in dx if c[1]==t); f=struct.unpack_from('<6I',g(b'TFMT')[5]); assert f[:2]==(1024,1024) and f[4]==15,f
    ms=[]; im,a=col,al; lv=0
    while 1:
        h,w=im.shape[:2]; p,q=(im,a) if min(h,w)>=4 else (cv2.copyMakeBorder(im,0,4-h,0,4-w,cv2.BORDER_REPLICATE),cv2.copyMakeBorder(a,0,4-h,0,4-w,cv2.BORDER_REPLICATE)); H,X=q.shape
        c=np.frombuffer(tex.bc1(p),np.uint8).reshape(-1,8); B=q.reshape(H//4,4,X//4,4).transpose(0,2,1,3).reshape(-1,16); lvl=np.round(B/255*7).astype(int); ix=np.where(lvl==7,0,np.where(lvl==0,1,8-lvl)).astype(np.uint64); bits=(ix<<(3*np.arange(16,dtype=np.uint64))).sum(1); o=np.zeros((len(B),16),np.uint8); o[:,0]=255
        for j in range(6): o[:,2+j]=(bits>>np.uint64(8*j))&np.uint64(255)
        o[:,8:]=c; o=o.tobytes(); ms.append(struct.pack('<4I',lv,w,h,len(o))+o)
        if w==1 and h==1: break
        im=cv2.resize(im,(max(1,w//2),max(1,h//2)),interpolation=cv2.INTER_AREA); a=cv2.resize(a,(max(1,w//2),max(1,h//2)),interpolation=cv2.INTER_AREA); lv+=1
    tm=struct.pack('<I',len(ms)); td=b''
    for r in ms[::-1]: z=zlib.compress(r,9); z=z if len(z)<len(r) else r; tm+=struct.pack('<2I',len(r),len(z)); td+=z
    g(b'TMAN')[5]=tm; g(b'TDAT')[5]=td; open(out,'wb').write(b[:36]+ck.ser(L))
if __name__=='__main__':
    V=[]
    for k in('ost','okw','usf','sov','uk'): c,a=make(k); cv2.imwrite('/tmp/ms_%s.png'%k,np.dstack([c,a])); f=a[...,None]/255.; V.append(cv2.resize((c*f+np.array((70,85,80))*(1-f)).astype(np.uint8)[::-1],(500,500),interpolation=cv2.INTER_AREA))
    cv2.imwrite('/tmp/ms.png',np.vstack([np.hstack(V[:3]),np.hstack(V[3:]+[V[0]*0])]))
