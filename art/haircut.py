"""military haircut for the game's heads: shaved sides and neck that fade into a longer, combed top"""
import sys; sys.path.insert(0,'/work/asset'); import cv2,numpy as np,glob,anym; import headreal as H
COL={'blond':(76,102,118),'light':(88,114,129),'gold':(54,82,104),'brown':(28,46,64),'dark':(17,20,24)}
_p={}
def pmap(n):
    """3D position of every texture pixel"""
    if n in _p: return _p[n]
    P,U,T=H.geo(n); S=1024; M=np.full((S,S,3),np.nan,np.float32); q=U*S
    for f in T:
        a,b,c=q[f]; x0,y0=np.floor(q[f].min(0)).astype(int)-2; x1,y1=np.ceil(q[f].max(0)).astype(int)+3; x0,y0=max(x0,0),max(y0,0); gx,gy=np.meshgrid(np.arange(x0,min(x1,S)),np.arange(y0,min(y1,S))); d=(b[1]-c[1])*(a[0]-c[0])+(c[0]-b[0])*(a[1]-c[1])
        if abs(d)<1e-6 or gx.size==0: continue
        w0=((b[1]-c[1])*(gx-c[0])+(c[0]-b[0])*(gy-c[1]))/d; w1=((c[1]-a[1])*(gx-c[0])+(a[0]-c[0])*(gy-c[1]))/d; w2=1-w0-w1; k=np.minimum(np.minimum(w0,w1),w2)>-.12; M[gy[k],gx[k]]=(w0[...,None]*P[f[0]]+w1[...,None]*P[f[1]]+w2[...,None]*P[f[2]])[k]
    _p[n]=M; return M
_n=None
def strands(X,Y,Z):
    """streaks along the combing direction: from the parting over the head to both sides, swept back"""
    global _n
    if _n is None: r=np.random.RandomState(4); _n=[(lambda q:q/q.std())(cv2.GaussianBlur(r.normal(0,1,(2048,2048)).astype(np.float32),(0,0),sigmaX=sx,sigmaY=sy)) for sx,sy in((1.0,34),(2.6,60),(8,90))]
    s_=.085*np.arctan2(X-.036,np.maximum(Y-1.80,.012)); a=Z*.90+np.abs(s_)*.42+.0011*np.sin(s_*60+1); b=s_-Z*.35; u=np.abs(a*7200+900)%2047; v=np.abs(b*4200+900)%2047; f=lambda i:cv2.remap(_n[i],u.astype(np.float32),v.astype(np.float32),1); return f(0)*.62+f(1)*.34+f(2)*.20
sm=lambda v,a,b:(lambda t:t*t*(3-2*t))(np.clip((v-a)/(b-a),0,1))
def headtex(n,c):
    t0=anym.tex(glob.glob('/tmp/bh/**/base_head_%s_dif.rgt'%n,recursive=True)[0]); t=cv2.resize(anym.tex(glob.glob('/tmp/bh/**/base_head_%s_dif.rgt'%n,recursive=True)[0])[...,:3],(1024,1024),interpolation=cv2.INTER_CUBIC).astype(np.float32); M=pmap(n); ok=~np.isnan(M[...,0]); X,Y,Z=[np.nan_to_num(M[...,i],nan=0.) for i in range(3)]; L=t.mean(2); Ls=cv2.GaussianBlur(L,(0,0),2)
    an=np.abs(np.degrees(np.arctan2(X,Z-.030))); scalp=ok&(Y>np.interp(an,[0,30,50,68,78,96,108,125,180],[1.886,1.890,1.880,1.835,1.800,1.800,1.795,1.752,1.748])); yy,xx=np.mgrid[:1024,:1024]/1024.; er=lambda k:np.minimum(((xx-.234)/(.040*k))**2+((yy-.455)/(.098*k))**2,((xx-.640)/(.040*k))**2+((yy-.455)/(.098*k))**2); ear=er(1.)<1; keep=np.clip(1.35-er(1.),0,.35)/.35
    fore=ok&(an<25)&(Y>1.845)&(Y<1.868); skin=np.median(t[fore],0); r=np.random.RandomState(7); g1=cv2.GaussianBlur(r.normal(0,1,L.shape).astype(np.float32),(0,0),.8); g1/=g1.std(); g2=cv2.GaussianBlur(r.normal(0,1,L.shape).astype(np.float32),(0,0),9); g2/=g2.std(); hair=np.array(COL[c],np.float32)
    # 1) everything dark (old hair) on the scalp becomes shaved skin
    soft=cv2.GaussianBlur((scalp&~ear).astype(np.float32),(0,0),5); nk=ok&(an>150)&(Y>1.70)&(Y<1.735); neck=np.median(t[nk],0) if nk.sum()>200 else skin; w_=sm(Y,1.74,1.83)[...,None]; skin_=neck*(1-w_)+(skin*.55+neck*.45)*w_; bare=skin_*(.97+.03*g2)[...,None]; dn=np.clip(.22+.95*sm(Y,1.775,1.885)+.10*g1*sm(Y,1.77,1.84),0,1.2)[...,None]; stub=bare*(1-.50*dn)+hair*.34*dn; stub=stub*(1+.05*g1)[...,None]; dark=np.clip((np.median(L[fore])*.80-Ls)/14,0,1) if n!='01' else np.ones_like(L); k=np.maximum(dark*sm(soft,.2,.9),sm(soft,.55,1.)*sm(Y,1.752,1.80))[...,None]; o=t*(1-k)+stub*k
    # leftovers of the old hair around the ears and on the neck
    ring=ok&~ear&((an>70)&(Y>1.725)|(an>46)&(Y>1.80)|(Y>1.873))&(Y<1.90); m=(ring&(Ls<np.median(L[fore])*(.62 if n!='01' else .80))).astype(np.float32); m=cv2.GaussianBlur(cv2.dilate(m,np.ones((5,5))),(0,0),4)[...,None]; o=o*(1-m)+np.where((an>46)[...,None],stub,bare*.93)*m
    # 2) fade and combed top
    lo=np.interp(an,[0,10,26,42,58,90,130,180],[1.884,1.886,1.893,1.890,1.874,1.862,1.852,1.846]); hi=np.interp(an,[0,10,26,42,58,90,130,180],[1.889,1.891,1.899,1.899,1.894,1.892,1.888,1.886]); d=sm(Y,lo,hi)*ok; grain=np.clip(d*1.9-.45+.33*g1*(1-d),0,1); s=strands(X,Y,Z); col=hair*np.clip(1+.27*s,.40,1.55)[...,None]; edge=.80+.20*sm(Y,hi,hi+.02); a=(grain*(.35+.65*d))[...,None]; o=o*(1-a)+col*edge[...,None]*a
    pt=np.exp(-((X-.036)/.0014)**2)*sm(Y,1.885,1.90)*(Z>-.03)*ok; o=o*(1-.45*pt[...,None])+(skin*.7)*.45*pt[...,None]
    ref=np.median(L[ear]); e=(keep*np.clip((Ls-ref*(.42 if n!='11' else .72))/(ref*.18),0,1)); e=cv2.GaussianBlur(e.astype(np.float32),(0,0),1.5)[...,None]; o=o*(1-e)+t*e
    # one skin colour from the neck to the scalp: no seam
    b=ok&(Y>1.715)&(Y<1.80)&(an>80)&~ear; w=(cv2.GaussianBlur(b.astype(np.float32),(0,0),10)*np.exp(-((Y-1.757)/.020)**2))[...,None]*(1-keep[...,None]); o=o*(1-w)+cv2.GaussianBlur(o.astype(np.float32),(0,0),14)*w*(1+.03*g1[...,None])
    return cv2.resize(o.clip(0,255).astype(np.uint8),(t0.shape[1],t0.shape[0]),interpolation=cv2.INTER_AREA)
if __name__=='__main__':
    from rend import render; r=[]
    for n,c in (('01','blond'),('07','gold'),('09','light'),('10','gold'),('11','brown'),('12','blond'),('13','blond')):
        T_=headtex(n,c); r.append(np.vstack([render([(*H.geo(n),T_),H.eyes()],a,400,290,1.62,2.0,bg=70) for a in(-15,-95,180)]))
    cv2.imwrite('/tmp/c.png',np.hstack(r))
