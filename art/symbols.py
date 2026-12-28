"""white unit signs for the flags and the picture corners, one per squad: drawn in the style of the game's own signs"""
import cv2,numpy as np
S=576; U=S/36.
def cv_(): return np.zeros((S,S),np.float32)
def P(m,pts,v=1.): cv2.fillPoly(m,[np.int32([(x*U*16,y*U*16) for x,y in pts])],v,cv2.LINE_AA,4); return m
def L(m,a,b,w,v=1.): cv2.line(m,(int(a[0]*U),int(a[1]*U)),(int(b[0]*U),int(b[1]*U)),v,max(1,int(w*U)),cv2.LINE_AA); return m
def C(m,c,r,w=None,v=1.): cv2.circle(m,(int(c[0]*U),int(c[1]*U)),int(r*U),v,-1 if w is None else int(w*U),cv2.LINE_AA); return m
def cut(m,q,gap=1.0): return np.clip(m-cv2.dilate(q,np.ones((int(gap*U)|1,)*2)),0,1)+q
def eagle(cx=18,cy=9,w=30,ring=True):
    """spread wings in steps, head to his right, ring in the claws"""
    m=cv_(); s=w/30.
    for sg in(-1,1):
        X=lambda x:cx+sg*x*s
        for i,(x1,y0) in enumerate(((15,-4.6),(13.2,-2.1),(11.2,.4),(9.0,2.9))): P(m,[(X(1.5),cy+(y0+.2)*s),(X(x1),cy+y0*s),(X(x1-1.6),cy+(y0+1.9)*s),(X(1.5),cy+(y0+2.0)*s)])
        P(m,[(X(0),cy-4*s),(X(3.4),cy-4*s),(X(2.6),cy+6*s),(X(0),cy+8*s)])
        P(m,[(X(.6),cy+6*s),(X(3.0),cy+7.0*s),(X(2.2),cy+9.2*s),(X(.6),cy+8.4*s)])
    C(m,(cx,cy-5.6*s),1.75*s); P(m,[(cx-1.2*s,cy-6.6*s),(cx-3.4*s,cy-5.3*s),(cx-1.2*s,cy-4.9*s)])
    if ring: r=3.5*s; c=(cx,cy+11.8*s); q=C(cv_(),c,r); m=cut(m,q,.6); C(m,c,r*.68,None,0.); hak(m,c,r*.52)
    return m.clip(0,1)
def hak(m,c,r):
    a=np.pi/4; w=r*.20
    for k in range(4):
        t=a+k*np.pi/2; R=lambda x,y:(c[0]+x*np.cos(t)-y*np.sin(t),c[1]+x*np.sin(t)+y*np.cos(t)); P(m,[R(-w,-w),R(w,-w),R(w,-r),R(-w,-r)]); P(m,[R(-w,-r),R(r*.85,-r),R(r*.85,-r+2*w),R(-w,-r+2*w)])
def wreath(cx,cy,r,op=40,n=7,l=4.2,w=2.0):
    m=cv_()
    for sg in(-1,1):
        for i in range(n):
            t=np.radians(90+sg*(6+(180-op-6)*i/(n-1))); c=np.array([cx+r*np.cos(t),cy+r*np.sin(t)]); d=np.array([-np.sin(t),np.cos(t)])*sg; o=np.array([np.cos(t),np.sin(t)])
            for u in(.55,-.55): e=d+o*u; e/=np.linalg.norm(e); f=np.array([-e[1],e[0]]); P(m,[tuple(c),tuple(c+e*l*.45+f*w/2),tuple(c+e*l),tuple(c+e*l*.45-f*w/2)])
    return m
def iron(cx,cy,r,v=True):
    q=cv_()
    for k in range(4):
        t=k*np.pi/2; R=lambda x,y:(cx+x*np.cos(t)-y*np.sin(t),cy+x*np.sin(t)+y*np.cos(t)); P(q,[R(-.14*r,0),R(-.20*r,-.35*r),R(-.52*r,-r),R(0,-r*.90),R(.52*r,-r),R(.20*r,-.35*r),R(.14*r,0)])
    if v: e=cv2.erode(q,np.ones((int(1.0*U)|1,)*2)); e2=cv2.erode(q,np.ones((int(2.4*U)|1,)*2)); q=q-e+e2
    return q.clip(0,1)
def runes(cx,cy,h):
    m=cv_()
    for x in(-.36*h,.36*h): P(m,[(cx+x+a*h,cy+b*h) for a,b in((.02,-.5),(.24,-.5),(.06,-.08),(.27,-.08),(-.10,.5),(-.20,.5),(-.02,.08),(-.24,.08))])
    return m
def gun(kind,cx=18,cy=18,l=32,a=-35):
    G={'mp40':[(-16,-1.0),(-9,-1.4),(-9,-2.0),(3,-2.0),(3,-1.2),(15,-1.0),(15,.2),(3,.4),(2.4,1.4),(1.0,1.4),(1.6,8),(-.6,8),(-1.2,1.4),(-5,1.4),(-6.4,5),(-8.4,5),(-7.6,1.0),(-15,1.0)],'stg':[(-16,-1.6),(-8,-2.2),(3,-2.2),(3,-1.4),(12,-1.4),(12,-2.6),(13,-2.6),(13,-1.2),(16,-1.0),(16,0),(4,.6),(3,1.4),(1.6,1.4),(4,7.4),(1.4,8.2),(-1.4,1.6),(-4,1.6),(-5.4,5),(-7.6,5),(-6.6,1.2),(-16,3.2)]}[kind]; t=np.radians(a); s=l/32.; return P(cv_(),[(cx+(x*np.cos(t)-y*np.sin(t))*s,cy+(x*np.sin(t)+y*np.cos(t))*s) for x,y in G])
def shield(cx,cy,w,h,line=1.8):
    p=[(cx-w/2,cy-h/2),(cx+w/2,cy-h/2),(cx+w/2,cy+h*.12),(cx+w*.36,cy+h*.33),(cx,cy+h/2),(cx-w*.36,cy+h*.33),(cx-w/2,cy+h*.12)]; q=P(cv_(),p); return q-cv2.erode(q,np.ones((int(line*2*U)|1,)*2))
def star(cx,cy,r,n=5,k=.42,a0=-90): return P(cv_(),[(cx+(r if i%2==0 else r*k)*np.cos(np.radians(a0+i*180/n)),cy+(r if i%2==0 else r*k)*np.sin(np.radians(a0+i*180/n))) for i in range(2*n)])
def baton(cx,cy,l,a):
    m=cv_(); t=np.radians(a); d=np.array([np.cos(t),np.sin(t)]); c=np.array([cx,cy]); L(m,c-d*l/2,c+d*l/2,2.6)
    for s in(-1,1): L(m,c+s*d*l/2,c+s*d*(l/2-2.4),4.2)
    return m
def dagger(cx,cy,l,a):
    t=np.radians(a); s=l/30.; R=lambda x,y:(cx+(x*np.cos(t)-y*np.sin(t))*s,cy+(x*np.sin(t)+y*np.cos(t))*s); m=cv_(); P(m,[R(x,y) for x,y in((-1.9,-5),(1.9,-5),(1.7,10),(0,16),(-1.7,10))]); P(m,[R(x,y) for x,y in((-5,-7.4),(5,-7.4),(4,-5.2),(-4,-5.2))]); P(m,[R(x,y) for x,y in((-1.3,-13),(1.3,-13),(1.9,-10),(1.3,-7),(-1.3,-7),(-1.9,-10))]); P(m,[R(x,y) for x,y in((-3,-15.4),(3,-15.4),(2.2,-13),(-2.2,-13))]); return m
def bolt(): return None
def make():
    o={}; wr=wreath(18,21,12.2)
    o['ss_officer']=cut(eagle(18,9.5,31,False),star(18,26.5,6.8),.8)
    o['okw_field_officer']=cut(wreath(18,20.5,13.0,50,7),eagle(18,13,21,False)+0,.8).clip(0,1)+iron(18,27.5,4.6,False); 
    o['white_tunics']=cut(cut(runes(18,18,23),dagger(18,18,34,0),1.4),cv_(),.1)
    o['leather_coats']=cut(eagle(18,8.5,30,False),gun('stg',18,25,32,-12),1.)
    q=star(18,18,17.2,8,.80); C(q,(18,18),11.2,None,0.); o['sa_police']=(q+eagle(18,15.6,19,False)).clip(0,1)
    o['knights_cross']=P(P(iron(18,22.5,12.6),[(16.2,9.6),(19.8,9.6),(24.5,.8),(20.2,.8),(18,5.6)]),[(16.2,9.6),(19.8,9.6),(15.8,.8),(11.5,.8)])
    o['guard_command']=cut(shield(18,18,27,33,1.9),runes(18,17,16),.4)
    o['ss_command']=cut(eagle(18,8.5,32,False),runes(18,26,15),1.0)
    o['political_command']=cut(wreath(18,21,14.2,70,7,5.0,2.4),eagle(18,12.5,28,True),.7)
    o['wehrmacht_command']=cut(eagle(18,8.0,29,False),(baton(18,25.5,25,-32)+baton(18,25.5,25,32)).clip(0,1),1.)
    o['assault_officer']=cut(eagle(18,8.0,29,False),gun('mp40',18,24,32,-10),1.)
    o['jaeger_officer']=cut(eagle(18,8.0,29,False),oak(18,26),.9)
    o['field_officer']=cut(eagle(18,8.0,29,False),iron(18,26.5,8.4,False),.9)
    o['reserves']=cut(shield(18,18,25,30,2.0),star(18,17,8.5),.4)
    return {k:v.clip(0,1) for k,v in o.items()}
def oak(cx,cy):
    m=cv_()
    for a in(-52,0,52):
        t=np.radians(a-90); d=np.array([np.cos(t),np.sin(t)]); f=np.array([-d[1],d[0]]); b=np.array([cx,cy+6.5]); L(m,b,b+d*13,1.6)
        for i,(l,w) in enumerate(((3.5,2.4),(6.6,3.1),(9.6,2.6),(12,1.6))): C(m,b+d*l+f*w*.62,w*.72); C(m,b+d*l-f*w*.62,w*.72)
    return m
def png(m,n=36):
    """white with the soft dark edge the game's signs have"""
    a=cv2.resize(np.pad(m,int(U*1.2)),(n,n),interpolation=cv2.INTER_AREA); a=np.clip(a*1.15,0,1); sh=np.clip(cv2.GaussianBlur(cv2.dilate(a,np.ones((3,3))),(0,0),1.3)*.75,0,1); al=np.maximum(a,sh); c=np.where(al>0,a/np.maximum(al,1e-3),0); return np.dstack([(c*245)[...,None].repeat(3,2),al*255]).clip(0,255).astype(np.uint8)
if __name__=='__main__':
    O='/work/coh2.vplus-mod/tools/uniform_icons/'; r=[]
    for k,m in make().items(): p=png(m); cv2.imwrite(O+'s_%s.png'%k,p); a=p[...,3:]/255.; x=(p[...,:3]*a+60*(1-a)).astype(np.uint8); r.append(np.hstack([cv2.resize(x,(216,216),interpolation=cv2.INTER_NEAREST),cv2.copyMakeBorder(x,0,180,0,40,cv2.BORDER_CONSTANT,value=(60,60,60))])); cv2.putText(r[-1],k,(4,210),0,.5,(0,255,255),1)
    while len(r)%5: r.append(np.zeros_like(r[0]))
    cv2.imwrite('/tmp/c.png',np.vstack([np.hstack(r[i:i+5]) for i in range(0,len(r),5)]))
