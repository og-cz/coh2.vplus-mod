"""real division signs, drawn new: 2nd Panzer (trident), Panzer Lehr (L in a rhombus), 23rd Panzer (Eiffel Tower)"""
import cv2,numpy as np
K=2
def fit(m,w,h):
    y,x=np.where(m>.5); m=m[y.min():y.max()+1,x.min():x.max()+1]; r=min(w/m.shape[1],h/m.shape[0])*K; return cv2.resize(m,(round(m.shape[1]*r),round(m.shape[0]*r)),interpolation=cv2.INTER_AREA)
new=lambda:np.zeros((1200,1200),np.float32)
def poly(m,P,v=1.): cv2.fillPoly(m,[np.int32(P)],v,cv2.LINE_AA)
def trident():
    m=new(); poly(m,[(550,200),(650,200),(650,1120),(550,1120)])
    cv2.ellipse(m,(600,430),(300,270),0,0,180,1.,95,cv2.LINE_AA)
    for x in(300,900): poly(m,[(x-47,440),(x-47,230),(x+47,230),(x+47,440)])
    for x,y in((300,90),(600,30),(900,90)): poly(m,[(x,y),(x+105,y+245),(x+30,y+215),(x-30,y+215),(x-105,y+245)])
    return m
def lehr():
    m=new(); q=lambda d:[(330+d*.9,220+d),(1130-d*1.55,220+d),(870-d*.9,980-d),(70+d*1.55,980-d)]
    poly(m,q(0)); poly(m,q(62),0.); sh=lambda x,y:(x-(y-600)*.342,y)
    poly(m,[sh(*p) for p in((470,370),(585,370),(585,735),(790,735),(790,835),(470,835))]); return m
def eiffel():
    m=new(); L=[(600,30),(618,150),(632,330),(660,520),(705,700),(780,880),(900,1130)]; R=[(1200-x,y) for x,y in L][::-1]; poly(m,L+R)
    cv2.ellipse(m,(600,1130),(165,215),0,180,360,0.,-1,cv2.LINE_AA); poly(m,[(600,745),(648,850),(552,850)],0.); poly(m,[(600,560),(626,660),(574,660)],0.)
    for y,w in((520,95),(700,145),(885,215)): poly(m,[(600-w,y-20),(600+w,y-20),(600+w,y+20),(600-w,y+20)])
    return m
