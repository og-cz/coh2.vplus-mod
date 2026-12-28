"""25 Dec, evening: new looks for the SA (ties, dark trousers, brown boots, better cloth for the command), quieter pea dot trousers. Runs after variants.py"""
import json,cv2,numpy as np
F=lambda n:cv2.imread('/work/asset/final_%s.png'%n).astype(np.float32); S=lambda n,t:cv2.imwrite('/work/asset/final_%s.png'%n,t.clip(0,255).astype(np.uint8)); YY,XX=np.mgrid[:1024,:1024]
LEGS=(YY<412)&(XX<618); BOOT=((XX>788)&(YY>266)&(YY<530))|((XX>702)&(XX<930)&(YY>530)&(YY<792))
hsv=lambda t:cv2.cvtColor(t.clip(0,255).astype(np.uint8),cv2.COLOR_BGR2HSV).astype(int)
soft=lambda m,s=.7:cv2.GaussianBlur(m.astype(np.float32),(0,0),s)[...,None]
def col(t,m,c,p=1.,lo=.3,hi=2.2):
    L=t.mean(2); k=soft(m); g=(L/np.median(L[m])).clip(lo,hi)[...,None]**p; return t*(1-k)+np.array(c,np.float32)*g*k
STRAP=lambda t:(lambda h:(YY>560)&(YY<870)&(XX<640)&(h[...,0]<13)&(h[...,1]>120)&(t[...,2]>60))(hsv(t))
BELT=((YY>562)&(YY<608)&(XX<706)&~((XX>158)&(XX<222)))
HOL=((XX>850)&(YY<252))
GOLD=lambda t:cv2.dilate(((t[...,2]>105)&(YY>440)&(YY<640)&(XX>140)&(XX<250)).astype(np.uint8),np.ones((3,3),np.uint8))>0
def tie(t):
    """black tie of design 12"""
    d=np.abs(F('t12')-F('t2')).max(2); m=(d>8)&~LEGS&(YY>600)&(YY<850)&(XX>150)&(XX<230); m=cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8)); k=soft(m,.6); return t*(1-k)+F('t12')*k
BRN=(17,24,33); BLK=(24,24,25); DKB=(26,35,43)
def sa(src,out,legs=None,boots=None,tied=False,leather=None,cloth=None):
    t=F(src); 
    if tied: t=tie(t)
    if cloth is not None:
        h=hsv(t); m=~LEGS&~BOOT&(h[...,0]>=12)&(h[...,0]<24)&(h[...,1]>100)&~STRAP(t)&~GOLD(t)&~((YY>850)&(XX<660)&((YY>905)|(XX>285))); m=cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8))>0; t=col(t,m,cloth,.95)
    if leather is not None: t=col(t,cv2.dilate(STRAP(t).astype(np.uint8),np.ones((3,3),np.uint8))>0,leather); t=col(t,BELT,leather); t=col(t,HOL,leather)
    if legs is not None: t=col(t,LEGS,legs)
    if boots is not None: t=col(t,BOOT&(t.max(2)<70),boots,.8,.5,2.)
    S(out,t)
def run():
    LB=(20,34,54)
    sa('t1','t127',legs=DKB,boots=BRN,tied=True,leather=LB); sa('t1','t128',legs=BLK,boots=BRN,tied=True,leather=LB); sa('t125','t129',legs=DKB,leather=LB); sa('t2','t130',legs=BLK,boots=None,leather=(20,20,22)); sa('t5','t5n',legs=DKB,tied=True,leather=LB)
    CB=(33,46,57); BL=(20,20,22)
    sa('t10','t131',legs=BLK,leather=BL,cloth=CB); sa('t11','t132',legs=BLK,leather=BL,cloth=CB); sa('t12','t133',legs=BLK,leather=BL,cloth=CB)
    # the general: dark brown coat, white shirt, black leather
    t=F('t14'); h=hsv(t); shirt=((YY>555)&(YY<665)&(XX>140)&(XX<310)&(h[...,1]>120)&(h[...,0]>14)&(t[...,2]>95)); shirt=cv2.morphologyEx(shirt.astype(np.uint8),cv2.MORPH_OPEN,np.ones((5,5),np.uint8)); n_,l_,st_,_=cv2.connectedComponentsWithStats(shirt); shirt=np.isin(l_,[i for i in range(1,n_) if st_[i,4]>900]); shirt=cv2.morphologyEx(shirt.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((9,9),np.uint8))>0; hol=((YY>748)&(YY<946)&(XX<158)&~((XX<82)&(YY<818)))|((XX>380)&(XX<470)&(YY>700)&(YY<820)&(h[...,0]<12)&(h[...,1]>120)); belt=(YY>448)&(YY<494)&(XX<765)&(h[...,0]<13)&(h[...,1]>110)&~((XX>175)&(XX<240))
    bt=((XX>770)&(YY<540)); m=~bt&(h[...,0]>=11)&(h[...,0]<25)&(h[...,1]>85)&~shirt&~hol&~belt&~(GOLD(t)&(YY>445)&(YY<500))&~((YY>855)&(YY<1024)&(XX>95)&(XX<720)); t=col(t,m,(31,42,52),.95)
    for q in (hol,belt): t=col(t,cv2.dilate(q.astype(np.uint8),np.ones((3,3),np.uint8))>0,BL)
    if shirt.any(): t=col(t,shirt,(19,26,33),.6)
    S('t134',t)
    for a,b in (('t95','t95m'),('t16g','t16m')):   # golden shirts -> muted tan, as on 23 and 104
        t=F(a); h=hsv(t); m=(h[...,0]>8)&(h[...,0]<30)&(h[...,1]>90)&(t[...,2]>40)&(YY>735)&(YY<965)&(XX>75)&(XX<335)|(h[...,0]>8)&(h[...,0]<30)&(h[...,1]>90)&(t[...,2]>40)&(YY>815)&(YY<965)&(XX>435)&(XX<685); t=col(t,cv2.dilate(m.astype(np.uint8),np.ones((3,3),np.uint8))>0,(50,68,82),1.,.5,1.5); S(b,t)
    # pea dot trousers: field colours instead of orange
    t=F('t118'); q=t[LEGS]; g=q.mean(1,keepdims=True); S('t118',np.where(LEGS[...,None],0,t)+0*t); u=t.copy(); u[LEGS]=(q*.24+g*.76)*np.array((.95,1.02,1.06)); S('t118',u)
    T=json.load(open('/tmp/designs.json')); T.update({'5':['x!red','t5n'],'127':['x!plain','t127'],'128':['x!plain','t128'],'129':['x!plain','t129'],'130':['x!plain','t130'],'10':['x!black','t131'],'11':['x!black','t132'],'12':['x!black','t133'],'14':['c!red','t134'],'95':['o','t95m'],'16':['o','t16m']}); json.dump(T,open('/tmp/designs.json','w'))
if __name__=='__main__': run()
