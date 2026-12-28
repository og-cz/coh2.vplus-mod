exec(open('/work/asset/kit.py').read())
import re
O='/tmp/'
# ---- layout ----
import mkasset as mk
exec(open('headview.py').read().split("HD=heads()")[0].split("bpos,")[1].split('\n',1)[1]); HD=heads()
def huv(V): B=V[:,-4:].astype(float); return np.stack([B[:,2]/256+(B[:,3]%32)/8192,B[:,1]/256+(B[:,0]%32)/8192],1)
def ball(c,r=.0125):
    P=[];U=[];T=[]; n=20
    for i in range(n+1):
        for j in range(n+1):
            a=np.pi*i/n; b=2*np.pi*j/n; P.append([c[0]+r*np.sin(a)*np.cos(b),c[1]+r*np.sin(a)*np.sin(b),c[2]+r*np.cos(a)]); U.append([.5+.5*np.sin(a/2)*np.cos(b),.5+.5*np.sin(a/2)*np.sin(b)])
    for i in range(n):
        for j in range(n): q=i*(n+1)+j; T+= [[q,q+1,q+n+2],[q,q+n+2,q+n+1]]
    im=np.full((128,128,3),(92,98,104),np.uint8); cv2.circle(im,(64,64),30,(48,58,68),-1,cv2.LINE_AA); cv2.circle(im,(64,64),13,(8,8,8),-1,cv2.LINE_AA); return np.array(P,np.float32),np.array(U),np.array(T),im
def head(n):
    ix,V,_=HD['base_head_'+n]; p=V[:,:12].copy().view('<f4'); u=huv(V); r=[(p,u,ix.astype(int),tex('/work/asset/head/base_head_%s_dif.rgt'%n))]
    for ex in (.372,.488):
        d=np.hypot(u[:,0]-ex,(u[:,1]-.53)); k=d<.03; c=p[k].mean(0); r.append(ball((c[0],c[1],p[k][:,2].max()-.0158)))
    return r
hands_=[]
for n,gg,P_,u_,st,el in load(C+'volksgrenadier/volksgrenadier.rgm')[0]:
    if n=='Hands': hands_=[(P_,u_,gg[0][1].astype(int),np.full((8,8,3),(88,112,150),np.uint8))]
def man(m,t,parts,h):
    use(m); return [(pos.copy(),UV.copy(),np.vstack([G[x] for x in parts]),t)]+head(h)+hands_
B=['lod0_body','lod0_accessory_01']; H_=['lod0_hat']; hm=None
OF=lambda t,h,hat=True:man('officer',t,B+(H_ if hat else []),h); CO=lambda t,h:man('coat',t,B+H_,h); SO=lambda t,h:man('hmg',t,['body','hat'],h)

F=lambda n:cv2.imread('/work/asset/final_%s.png'%n)
M={'o':lambda n,h:OF(F(n),h),'x':lambda n,h:OF(F(n),h,False),'c':lambda n,h:CO(F(n),h),'h':lambda n,h:SO(F(n),h)}
BG={'sa':(36,58,92),'blk':(40,34,96),'gray':(96,90,84),'grn':(62,92,66),'heer':(70,96,72),'dark':(40,62,42),'wht':(120,96,70)}
# icon: key -> (model, texture, head, background)
IC=dict(sa_men=('x','v_sa_man','05','sa'),sa_officer=('o','v_sa_leader','09','sa'),sa_storm=('o','sa_black','09','sa'),sa_brown=('o','sa_browncap','01','sa'),sa_guards=('h','sa_guard','09','sa'),sa_general=('c','sa_long_coat','01','sa'),
 ss_officer=('o','ss_black_officer','05','blk'),ss_guards=('h','ss_honor_guard','01','blk'),ss_white=('o','ss_white_tunic','09','blk'),ss_general=('c','v_ss_general_coat','09','blk'),
 gray_men=('h','v_gray_man_a','01','gray'),gray_officer=('o','v_gray_officer_a','05','gray'),gray_general=('o','v_gray_general','01','gray'),gray_coats=('c','ss_gray_long_coat','09','gray'),leather=('c','ss_leather_coat','05','gray'),
 green_men=('h','ss_green_soldier','09','grn'),green_officer=('o','ss_green_officer','05','grn'),green_general=('c','ss_green_general_coat','01','grn'),
 heer_men=('h','v_heer_man_a','09','heer'),heer_officer=('o','heer_officer','05','heer'),heer_guards=('h','v_heer_man_b','05','heer'),heer_general=('o','heer_general','01','heer'),heer_coat=('c','heer_general_coat','01','heer'),
 dark_men=('h','heer_soldier_dark','01','dark'),dark_officer=('o','heer_officer_dark','05','dark'),dark_general=('o','heer_general_dark','09','dark'))
def pic(k,W,H,y0,y1):
    m,t,h,b=IC[k]; P=M[m](t,h); a=render(P,16,H*4,W*4,y0,y1,bg=70).astype(np.float32); z=render(P,16,H*4,W*4,y0,y1,bg=71).astype(np.float32); on=(np.abs(z-a).max(2)<.5).astype(np.float32); on=cv2.erode(on,np.ones((3,3))); on=cv2.GaussianBlur(on,(0,0),.8)[...,None]
    c=np.array(BG[b],np.float32); yy=np.linspace(1.35,.6,H*4)[:,None,None]; bg=np.ones((H*4,W*4,3),np.float32)*c*yy; sh=cv2.GaussianBlur(on[...,0],(0,0),W*.12)[...,None]; bg*=1-.45*sh; im=bg*(1-on)+np.clip(a*1.08,0,255)*on; return cv2.resize(im,(W,H),interpolation=cv2.INTER_AREA)
if __name__=='__main__':
    import os; os.makedirs('/work/coh2.vplus-mod/tools/uniform_icons',exist_ok=True); D='/work/coh2.vplus-mod/tools/uniform_icons/'; r=[]
    for k in IC:
        i=pic(k,64,64,1.50,2.05); i=cv2.addWeighted(i,1.45,cv2.GaussianBlur(i,(0,0),1.),-.45,0); i=np.clip(i,0,255); i[[0,1,-1,-2]]=(24,24,26); i[:,[0,1,-1,-2]]=(24,24,26); i=i.astype(np.uint8); cv2.imwrite(D+k+'.png',i); r.append(cv2.resize(i,None,fx=3,fy=3,interpolation=cv2.INTER_NEAREST))
    while len(r)%9: r.append(np.zeros_like(r[0]))
    cv2.imwrite('/tmp/icons.png',np.vstack([np.hstack(r[j:j+9]) for j in range(0,len(r),9)]))
    def trio(ks,b,out):
        W,H=152,190; S=4; im=np.ones((H*S,W*S,3),np.float32)*np.array(b,np.float32)*np.linspace(1.4,.5,H*S)[:,None,None]
        for k,cx,sc in ks:
            m,t,h,_=IC[k]; P=M[m](t,h); w=int(560*sc); hh=int(760*sc); y0=1.02
            A=render(P,16 if cx<=0 else -16,hh,w,y0,2.05,bg=70).astype(np.float32); Z=render(P,16 if cx<=0 else -16,hh,w,y0,2.05,bg=71).astype(np.float32); on=(np.abs(Z-A).max(2)<.5).astype(np.float32); on=cv2.GaussianBlur(cv2.erode(on,np.ones((3,3))),(0,0),.8)[...,None]
            x=int(W*S/2+cx*W*S-w/2); y=H*S-hh; xa,xb=max(0,x),min(W*S,x+w); A,on=A[:,xa-x:xb-x],on[:,xa-x:xb-x]; sh=cv2.GaussianBlur(on[...,0],(0,0),14)[...,None]; R=im[y:,xa:xb]; R=R*(1-.45*sh); im[y:,xa:xb]=R*(1-on)+A*on
        im=np.clip(cv2.resize(im,(W,H),interpolation=cv2.INTER_AREA),0,255).astype(np.uint8); cv2.imwrite(D+out,im); return im
    Q=[trio((('gray_general',.27,.80),('sa_officer',-.27,.80),('ss_officer',0,.92)),(48,44,74),'portrait_okw.png'),trio((('dark_general',.27,.80),('heer_officer',-.27,.80),('heer_general',0,.92)),(66,92,68),'portrait_heer.png')]
    cv2.imwrite('/tmp/port.png',cv2.resize(np.hstack(Q),None,fx=3,fy=3))
