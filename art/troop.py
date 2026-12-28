s=open('/work/asset/plany.py').read(); exec(s[:s.index("T={1:")])
BLK=(19,19,21); 
def leather(f,pts,w,col):
    c=np.array(col,float); f.line(pts,w+.006,(10,12,11)); f.line(pts,w,c); f.line([(x-w*.28,y) for x,y in pts],.0022,c*1.9+8); f.line([(x+w*.3,y) for x,y in pts],.002,c*.45)
def rect(f,x0,y0,x1,y1,col): f.put(f.mask([(x0,y0),(x1,y0),(x1,y1),(x0,y1)]),col)
def trooper(src,out,strap=BLK,belt=None,legs=None,tunic=None,cross=False,pouch=True,straps=True,shirt=False):
    use('officer'); t=F(src).astype(np.float32); h=cv2.cvtColor(t.astype(np.uint8),cv2.COLOR_BGR2HSV); L=t.max(2); yy,xx=np.mgrid[:1024,:1024]
    zone=(yy>555)&(yy<612)&(xx<706); 
    if belt is not None:
        m=zone&~((xx>158)&(xx<220)); old=(h[...,1]>95)&(h[...,0]<25)&(L>28)|(L<60)&(yy>566)&(yy<600); m&=old; ref=max(20,np.median(L[m])); g=(L/ref).clip(.35,1.7)[...,None]; k=cv2.GaussianBlur(m.astype(np.float32),(0,0),.7)[...,None]; t=t*(1-k)+np.array(belt,np.float32)*g*k
    if legs is not None:
        m=(yy<412)&(xx<618); g=(t[m].mean(1)/t[m].mean()); t[m]=np.array(legs,np.float32)*g[:,None]
    f=Front(t,G['lod0_body'],-.24,.24,1.10,1.74,1800); im=f.c.clip(0,255).astype(np.uint8); m=np.zeros(im.shape[:2],np.float32)
    P=[(-.034,1.597,.036,1.664),(-.012,1.655,.012,1.700)] if not shirt else []
    P+=[(-.030,1.548,.004,1.592),(.078,1.549,.172,1.577)]+([(.082,1.410,.118,1.447)] if cross else [(.064,1.410,.133,1.508)])
    for a,b,c,d in P: m=np.maximum(m,f.mask([(a,b),(c,b),(c,d),(a,d)]))
    m=cv2.dilate((m>.3).astype(np.uint8),np.ones((5,5),np.uint8))&(f.id>=0).astype(np.uint8); q=cv2.inpaint(im,m,7,cv2.INPAINT_TELEA); n=rng.normal(0,2.2,m.shape)[...,None]; f.c=np.where(m[...,None]>0,q+n,f.c).astype(np.float32)
    if not cross:      # the clean pocket of the other side, mirrored
        mm=cv2.GaussianBlur(f.mask([(.052,1.362),(.196,1.362),(.196,1.556),(.052,1.556)]),(0,0),5)[...,None]; mi=f.c[:,::-1]; f.c=f.c*(1-mm)+mi*mm
    if not shirt:   # the button under the closed collar
        e=[(.004+.0095*np.cos(w),1.632+.0095*np.sin(w)) for w in np.linspace(0,6.3,30)]; f.line([(-.017,1.70),(-.017,1.60)],.003,np.median(im[im.shape[0]//2-200:im.shape[0]//2,im.shape[1]//2-60:im.shape[1]//2-30].reshape(-1,3),0)*.6); f.put(f.mask(e),(120,126,122))
    # plain shoulder straps
    y_=f.y1-np.mgrid[:f.H,:f.W][0]/f.K; x_=f.x0+np.mgrid[:f.H,:f.W][1]/f.K; hi=((y_>1.62)&(np.abs(x_)>.105)&((f.c.max(2)>95)|(f.c[...,2]>f.c[...,1]*1.5))).astype(np.uint8); hi=cv2.dilate(hi,np.ones((5,5),np.uint8)); med=np.median(im[(y_>1.52)&(y_<1.6)&(np.abs(x_)<.2)&(f.id>=0)],0); f.put(cv2.GaussianBlur(hi.astype(np.float32),(0,0),1),med*.62)
    if straps:
        for sx in (-1,1): leather(f,[(sx*.098,1.72),(sx*.094,1.62),(sx*.083,1.44),(sx*.076,1.285)],.023,strap); rect(f,sx*.088-.015,1.505,sx*.088+.015,1.531,(120,124,126)); rect(f,sx*.088-.0095,1.511,sx*.088+.0095,1.525,np.array(strap)*.9)
    if pouch:
        c=np.array(strap,float)*1.15
        for sx in (-1,1):
            for i in range(3):
                x=sx*(.070+.038*i); a,b=x-.0172,x+.0172; rect(f,a-.003,1.163,b+.003,1.292,(8,9,8)); rect(f,a,1.166,b,1.289,c); rect(f,a,1.222,b,1.289,c*1.35+3); rect(f,a,1.219,b,1.224,(8,8,8)); rect(f,a,1.283,b,1.289,c*2+8); rect(f,x-.004,1.196,x+.004,1.236,c*.7); rect(f,x-.0032,1.203,x+.0032,1.209,(128,132,134))
    t=f.back().astype(np.float32)
    if straps:
        flip(); f=Front(t,G['lod0_body'],-.24,.24,1.10,1.74,1800)
        for sx in (-1,1): leather(f,[(sx*.090,1.72),(sx*.070,1.62),(sx*.006,1.505)],.023,strap)
        leather(f,[(0,1.50),(0,1.262)],.021,strap); e=lambda r:[(r*np.cos(w),1.503+r*np.sin(w)) for w in np.linspace(0,6.3,30)]; f.put(f.mask(e(.017)),(125,129,131)); f.put(f.mask(e(.0105)),np.array(strap)*.7); t=f.back().astype(np.float32); flip()
    for _ in (0,):
        if tunic is not None:
            hh=cv2.cvtColor(t.clip(0,255).astype(np.uint8),cv2.COLOR_BGR2HSV).astype(int); L=t.mean(2); m=(yy>=412)&(hh[...,0]>38)&(hh[...,0]<100)&(hh[...,1]>22)|((yy<395)&(xx>=618)&(xx<850)&(hh[...,0]>38)&(hh[...,0]<100)); m=cv2.GaussianBlur(m.astype(np.float32),(0,0),.8)[...,None]; ref=np.median(L[m[...,0]>.8]); t=t*(1-m)+np.array(tunic,np.float32)*(L/ref)[...,None]*m
    cv2.imwrite('final_%s.png'%out,t.clip(0,255).astype(np.uint8))
BR=(19,28,44); GR=(43,44,43); BN=(33,44,53); SL=(51,47,43); DK=(25,25,25); BLB=(17,17,18); _O=[(0,0,0)]
def helm(src,out,col):
    t=F(src).astype(np.float32); L=t.mean(2); use('hmg'); m=np.zeros((1024,1024),np.uint8)
    for f in G['hat']: cv2.fillPoly(m,[np.int32(UV[f]*1024)],1)
    m=cv2.dilate(m,np.ones((5,5),np.uint8))>0; g=(L/np.median(L[m])).clip(.4,1.8)[...,None]; o=t.copy(); o[m]=(np.array(col,np.float32)*g)[m]; cv2.imwrite('final_%s.png'%out,o.clip(0,255).astype(np.uint8))
helm('v_heer_man_b','helm_army',(35,39,36)); helm('ss_green_soldier','helm_ss',(27,28,27))
def collar(n,coat=False):
    """black collar for the SS"""
    t=F(n).astype(np.float32); b,g,r=t[...,0],t[...,1],t[...,2]; yy,xx=np.mgrid[:1024,:1024]
    z=(((yy>695)&(yy<800)&(xx>75)&(xx<330))|((yy>735)&(yy<800)&(xx>475)&(xx<670))|((yy>735)&(xx<85)&(yy<835))) if coat else (((yy>785)&(yy<905)&(xx>105)&(xx<275))|((yy>852)&(yy<925)&(xx>455)&(xx<610))|((yy>870)&(yy<960)&(xx>575)&(xx<655)))
    m=z&(g>1.18*r)&(t.max(2)<125)
    if not coat:
        P=np.zeros((1024,1024),np.uint8); cv2.fillPoly(P,[np.int32([(112,872),(150,806),(178,800),(188,826),(200,800),(228,798),(264,872),(238,896),(140,896)])],1); m&=(P>0)|(yy>850)&(xx>280)
    m=cv2.GaussianBlur(cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((3,3),np.uint8)).astype(np.float32),(0,0),.7)[...,None]; L=t.mean(2,keepdims=True); cv2.imwrite('final_%s.png'%n,(t*(1-m)+np.array((15,15,16))*(L/45).clip(.7,1.6)*m).clip(0,255).astype(np.uint8))
def retint(src,out,tunic=None,legs=None):
    t=F(src).astype(np.float32); yy,xx=np.mgrid[:1024,:1024]; hh=cv2.cvtColor(t.astype(np.uint8),cv2.COLOR_BGR2HSV).astype(int); L=t.mean(2)
    if legs is not None:
        m=(yy<412)&(xx<618); red=(t[...,2]>1.7*t[...,1])&(t[...,2]>60); red=cv2.dilate(red.astype(np.uint8),np.ones((3,3),np.uint8))>0; m&=~red; t[m]=np.array(legs,np.float32)*(L[m]/np.median(L[m])).clip(.3,2)[:,None]
    if tunic is not None:
        m=((yy>=412)|(xx>=618))&(hh[...,0]>38)&(hh[...,0]<100)&(hh[...,1]>22); m=cv2.GaussianBlur(m.astype(np.float32),(0,0),.8)[...,None]; t=t*(1-m)+np.array(tunic,np.float32)*(L/np.median(L[m[...,0]>.8]))[...,None]*m
    cv2.imwrite('final_%s.png'%out,t.clip(0,255).astype(np.uint8))
def tie(src,out):
    use('officer'); t=F(src); f=Front(t,G['lod0_body'],-.24,.24,1.10,1.74,1800); L=f.c.mean(2); sh=np.median(L[int(.25*f.H):int(.35*f.H),int(.3*f.W):int(.36*f.W)]); m=f.mask([(-.024,1.70),(.024,1.70),(.040,1.45),(.034,1.30),(-.034,1.30),(-.040,1.45)])>.5
    m&=(L<.62*sh)&(f.c[...,2]<78)
    n,l,st,_=cv2.connectedComponentsWithStats(cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((7,7),np.uint8))); k=1+st[1:,4].argmax(); m=cv2.GaussianBlur((l==k).astype(np.float32),(0,0),1.2)[...,None]; g=(L/np.median(L[l==k])).clip(.5,1.8)[...,None]
    f.c=f.c*(1-m)+np.array((17,15,15),np.float32)*g*m; cv2.imwrite('final_%s.png'%out,f.back())
H_O='v_heer_officer_b'; D_O='v_dark_officer_b'; S_O='ss_green_officer'
N=dict(straps=False); W=dict(straps=False,pouch=False)
trooper(H_O,'t63',BLK,BLK,GR); trooper(H_O,'t64',BR,None,None,**N); trooper(H_O,'t65',BLK,BLK,BN,**W); trooper(H_O,'t66',BLK,BLK,(38,47,41)); trooper(H_O,'t80',BLK,BLK,GR,**N)
trooper(D_O,'t67',BLK,BLK,GR,**N); trooper(D_O,'t68',BLK,BLK,None); trooper(D_O,'t81',BR,BR,GR,**W)
trooper(S_O,'t69',BLK,BLK,None); trooper(S_O,'t70',BLK,BLK,GR,**N); trooper(S_O,'t75',BLK,BLK,None,**W); trooper(S_O,'t76',BR,BR,DK,**N); trooper(S_O,'t77',BLK,BLK,DK,**W)
trooper(S_O,'t71',BLK,BLK,GR,(64,64,61),**N); trooper(S_O,'t72',BLK,BLK,DK,(58,58,56),**W)
trooper(S_O,'t31',BLK,BLK,GR,(66,66,63),**W); retint(S_O,'t32',(64,64,61),DK)
trooper('ss_black_officer','t73',BLK,None,None,shirt=True,**N); trooper('ss_black_officer','t74',(200,204,206),(150,153,155),None,shirt=True,pouch=False)
for n in ('t69','t70','t75','t76','t77','t71','t72','t31','t32'): collar(n)
retint(S_O,'t42'); collar('t42'); retint('ss_green_general_coat','t43'); collar('t43',True); retint('c_green_soldier_coat','t62'); collar('t62',True)
retint('heer_general','t50',None,(51,47,43)); retint('heer_general_dark','t56',None,(51,47,43)); retint('v_heer_officer_b','t49',None,SL)

def sa(src,out,legs=None,boots=None):
    '''SA: tie, belt and holster in the brown of the shirt'''
    use('officer'); t=F(src); f=Front(t,G['lod0_body'],-.24,.24,1.10,1.74,1800); L=f.c.mean(2); c=f.c[int(.27*f.H):int(.31*f.H),int(.18*f.W):int(.24*f.W)].reshape(-1,3); shc=np.median(c,0); sh=shc.mean(); m=f.mask([(-.024,1.70),(.024,1.70),(.040,1.45),(.034,1.30),(-.034,1.30),(-.040,1.45)])>.5
    m&=(L<.62*sh)&(f.c[...,2]<78); n,l,st,_=cv2.connectedComponentsWithStats(cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((7,7),np.uint8))); m=l==1+st[1:,4].argmax(); g=(L/np.median(L[m])).clip(.6,1.5)[...,None]**.6; e=cv2.GaussianBlur(cv2.dilate(m.astype(np.uint8),np.ones((7,7),np.uint8)).astype(np.float32),(0,0),2)[...,None]; f.c=f.c*(1-e*.45); k=cv2.GaussianBlur(m.astype(np.float32),(0,0),1.)[...,None]
    f.c=f.c*(1-k)+shc*.86*g*k; t=f.back().astype(np.float32); yy,xx=np.mgrid[:1024,:1024]; L=t.mean(2)
    z=((yy>560)&(yy<608)&(xx<706)&~((xx>158)&(xx<220)))|((xx>850)&(yy<252))|((xx>618)&(xx<702)&(yy>300)&(yy<416)&(t[...,2]>1.5*t[...,0])&(L<70))
    for q in (z&(yy>450),z&(yy<450)): kk=cv2.GaussianBlur(q.astype(np.float32),(0,0),.7)[...,None]; t=t*(1-kk)+shc*.80*(L/np.median(L[q])).clip(.72,1.3)[...,None]**.8*kk
    if legs is not None: q=(yy<412)&(xx<618); t[q]=np.array(legs,np.float32)*(L[q]/np.median(L[q])).clip(.3,2)[:,None]
    cv2.imwrite('final_%s.png'%out,t.clip(0,255).astype(np.uint8))
TN=(36,66,86); DB=(24,40,55)
sa('v_sa_leader','t5'); sa('v_sa_man','t1',TN); sa('v_sa_man_b','t2',DB); sa('v_sa_leader_b','t6',TN); sa('v_sa_man_c','t3'); sa('v_sa_leader','t10',(24,24,25)); sa('v_sa_leader_b','t11',(24,24,25)); sa('v_sa_man_b','t12',(24,24,25))
# general of the SA: brown shirt and tie
_t=F('sa_long_coat').astype(np.float32); _y,_x=np.mgrid[:1024,:1024]; _z=((_y>640)&(_y<800)&(_x>145)&(_x<275))|((_y>735)&(_y<835)&(_x<85))|((_y>755)&(_y<800)&(_x>505)&(_x<640)); _s=_t.max(2)-_t.min(2); _w=_z&(_s<32)&(_t.mean(2)>95); _k=_z&(_s<26)&(_t.mean(2)<48)&(_x>185)&(_x<240)
_t[_w]=np.array((30,66,92),np.float32)*(_t.mean(2)[_w]/170)[:,None].clip(.6,1.2); _t[_k]=np.array((24,52,72),np.float32); cv2.imwrite('final_t14.png',_t.clip(0,255).astype(np.uint8))
# armband of the black officer on other officers
_a=F('ss_black_officer').astype(np.float32); _c=F('v_ss_officer_c').astype(np.float32); _m=(np.abs(_a-_c).max(2)>14).astype(np.uint8); _m[:, :600]=0; _m=cv2.morphologyEx(_m,cv2.MORPH_CLOSE,np.ones((9,9),np.uint8)); _m=cv2.GaussianBlur(_m.astype(np.float32),(0,0),.7)[...,None]
def band(src,out): cv2.imwrite('final_%s.png'%out,(F(src)*(1-_m)+_a*_m).clip(0,255).astype(np.uint8))
band('t42','t42b'); band('ss_gray_officer','t31b')
trooper('v_ss_officer_c','t82',BLK,None,None,shirt=True,**N)
HELM.update(black='ss_honor_guard',army='helm_army',dark='helm_army',gray='helm_ss',green='helm_ss'); B=['lod0_body']
if __name__=='__main__':
    z=[]
    for t,hh in (('t63','army'),('t64','army'),('t65','army'),('t67','dark'),('t81','dark'),('t69','green'),('t70','green'),('t76','green'),('t77','green'),('t71','gray'),('t72','gray'),('t73','black')): z.append(render(P_('o+'+hh,t,'05','blond'),24,600,330,.0,2.06,bg=70))
    B=['lod0_body','lod0_accessory_01']
    for k,t in (('o','t31'),('o','t32'),('o','t42'),('c','t43'),('c+green','t62'),('o','t50'),('o','t49'),('x','t5'),('x','t2')): z.append(render(P_(k,t,'09','gold'),24,600,330,.9,2.06,bg=70))
    cv2.imwrite('/tmp/tr.png',np.vstack([np.hstack(z[i:i+7]) for i in (0,7,14)]))
