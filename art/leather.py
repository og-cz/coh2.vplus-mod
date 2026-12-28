exec(open('/work/asset/planz.py').read().split("def cell(")[0])
def rope(f,P,w):
    P=np.array(P,float); d=np.r_[0,np.cumsum(np.hypot(*np.diff(P,axis=0).T))]; s=np.arange(0,d[-1],.0042); X=np.stack([np.interp(s,d,P[:,0]),np.interp(s,d,P[:,1])],1); f.line([(x+.002,y-.003) for x,y in X],w+.007,(9,9,10)); f.line(X,w,(92,96,98)); t=np.gradient(X,axis=0); t/=np.linalg.norm(t,axis=1)[:,None]+1e-9
    for (x,y),(a,b) in zip(X[::2],t[::2]): f.line([(x-b*w*.5-a*.002,y+a*w*.5-b*.002),(x+b*w*.5+a*.003,y-a*w*.5+b*.003)],.0021,(135,139,141)); 
def curve(a,b,c,d,n=40): u=np.linspace(0,1,n)[:,None]; a,b,c,d=map(np.array,(a,b,c,d)); return (1-u)**3*a+3*u*(1-u)**2*b+3*u*u*(1-u)*c+u**3*d
def dress(src,out):
    use('officer'); t=F(src).astype(np.float32); yy,xx=np.mgrid[:1024,:1024]; m=((yy>562)&(yy<606)&(xx<706)&~((xx>158)&(xx<220))); t[m]=np.array((118,122,124),np.float32)*(1+.05*np.sin(xx[m]*.9))[:,None]
    for y in (568,583,599): q=m&(np.abs(yy-y)<1.6); t[q]=(48,50,52)
    f=Front(t,G['lod0_body'],-.24,.24,1.10,1.74,1800)
    rope(f,curve((-.185,1.690),(-.150,1.56),(-.070,1.50),(-.004,1.560)),.013); rope(f,curve((-.180,1.680),(-.170,1.47),(-.070,1.42),(-.004,1.552)),.012); rope(f,curve((-.180,1.676),(-.12,1.60),(-.06,1.565),(-.004,1.566)),.009)
    cv2.imwrite('final_%s.png'%out,f.back())
for s_,o_ in (('v_kc_a','t18'),('v_kc_c','t19')): cross(s_,o_+'x'); dress(s_,o_+'d')
def leathercoat(out,col,strap=None,src='ss_leather_coat',k=1.):
    t=F(src).astype(np.float32); s=t.max(2)-t.min(2); L=t.mean(2); yy,xx=np.mgrid[:1024,:1024]; ref=np.median(L[60:400,60:520]); hat=(yy>905)&(xx<720); holst=((xx>775)&(yy<560))|((yy>770)&(xx<165))|((xx>380)&(xx<475)&(yy>690)&(yy<840)); belt=(yy>455)&(yy<492)&(xx<770)
    m=(s<34)&(L>ref*.33)&(L<ref*2.1)&~hat&~holst&~belt; z=((yy>640)&(yy<800)&(xx>95)&(xx<320)); m&=~(z&((L>ref*1.75)|(L<ref*.45))); m=cv2.GaussianBlur(cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8)).astype(np.float32),(0,0),.7)[...,None]
    rr=np.random.RandomState(7).normal(0,1,(1024,1024)); a=cv2.GaussianBlur(rr,(0,0),14); a/=a.std(); b=cv2.GaussianBlur(rr,(0,0),2.2); b/=b.std(); g=(L/ref).clip(.35,2.)**1.15*(1+.055*a.clip(-1.5,1.5)+.05*b)
    t=t*(1-m)+np.array(col,np.float32)*k*g[...,None]*m; cv2.imwrite('final_%s.png'%out,t.clip(0,255).astype(np.uint8))
    if strap is not None:
        use('coat'); gk=[x for x in G if 'lod0_body' in x][0]; f=Front(F(out),G[gk],-.26,.26,1.08,1.76,1700); leather(f,[(-.110,1.72),(-.098,1.64),(.020,1.46),(.135,1.262)],.022,strap); rect(f,-.050,1.535,-.012,1.571,(112,116,118)); rect(f,-.043,1.541,-.019,1.565,np.array(strap)*.9); cv2.imwrite('final_%s.png'%out,f.back())
        flip(); f=Front(F(out),G[gk],-.26,.26,1.08,1.76,1700); leather(f,[(.110,1.72),(.095,1.64),(-.035,1.45),(-.150,1.262)],.022,strap); cv2.imwrite('final_%s.png'%out,f.back()); flip()
leathercoat('t96',(14,22,31),BLK); leathercoat('t97',(17,18,18),BLK); leathercoat('t98',(31,35,33),BLK)
for n in ('t96','t97'):   # black cap
    _t=F(n); _u=F('ss_black_long_coat'); _d=(np.abs(F('ss_leather_coat').astype(int)-_u).max(2)>5); _d[:845]=False; _d[:,720:]=False; _d[:890,455:]=False; _t[_d]=_u[_d]; cv2.imwrite('final_%s.png'%n,_t)
T.update({'18A':('o','t18x'),'19A':('o','t19x'),'18B':('o','t18d'),'19B':('o','t19d'),96:('c','t96'),97:('c','t97'),98:('c','t98'),'96h':('c+black','t96'),'97h':('c+black','t97')})
if __name__=='__main__':
    H,W=720,330; rows=[]
    def cellc(m,h,c,n,sub):
        im=np.full((H+70,W,3),70,np.uint8); im[:H]=render(P_(T[m][0],T[m][1],h,c),24,H,W,0,2.06,bg=70)
        for s,y,z in((n,H+28,.72),(sub,H+54,.5)): w=cv2.getTextSize(s,0,z,1)[0][0]; cv2.putText(im,s,((W-w)//2,y),0,z,(255,255,255),1,cv2.LINE_AA)
        return im
    def row(title,L):
        r=np.hstack([cellc(*x) for x in L]); r=np.hstack([r,np.full((r.shape[0],W*5-r.shape[1],3),70,np.uint8)]) if r.shape[1]<W*5 else r; hd=np.full((56,W*5,3),32,np.uint8); cv2.putText(hd,title,(18,39),0,.95,(110,215,255),2,cv2.LINE_AA); rows.append(np.vstack([hd,r]))
    row("KNIGHT'S CROSS A: cross strap",[('18A','09','gold','18','red armband'),('19A','05','blond','19',''),('19A','01','blond','19','')])
    row("KNIGHT'S CROSS B: silver belt and shoulder cord",[('18B','09','gold','18','red armband'),('19B','05','blond','19',''),('19B','01','blond','19','')])
    row('LEATHER COATS FOR THE TERROR OFFICER',[(96,'05','gold','96','brown leather, cap'),('96h','01','blond','96h','brown leather, helmet'),(97,'09','blond','97','black leather, cap'),('97h','05','blond','97h','black leather, helmet'),(98,'01','gold','98','dark gray leather, cap')])
    row('TERROR OFFICER: my suggestion',[(97,'09','blond','97','officer, StG 44'),('96h','05','blond','96h','MP 40'),(73,'01','gold','73','MP 40'),(74,'05','blond','74','MP 40')])
    cv2.imwrite('/work/out/uniform/V+ leather and belts.png',np.vstack(rows))
