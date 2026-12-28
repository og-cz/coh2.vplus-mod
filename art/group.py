"""looks grouped by squad: what the men of a squad share stays the same"""
_boot=[(788,268,1020,532),(703,530,932,792),(335,700,405,858),(0,878,172,945)]
def blackboots(n):
    t=F(n).astype(np.float32); m=np.zeros((1024,1024),bool)
    for a,b,c,d in _boot: m[b:d,a:c]=True
    m&=~((np.mgrid[:1024,:1024][1]>700)&(np.mgrid[:1024,:1024][1]<790)&(np.mgrid[:1024,:1024][0]<530)); L=t.mean(2); t[m]=np.array((15,15,16),np.float32)*(L[m]/np.median(L[m])).clip(.4,2.2)[:,None]; cv2.imwrite('final_%s.png'%n,t.clip(0,255).astype(np.uint8))
def bandcolor(src,out,col):
    """red armband -> another color"""
    t=F(src).astype(np.float32); b,g,r=t[...,0],t[...,1],t[...,2]; m=(r>1.6*g)&(r>1.6*b)&(r>45); m[:,:600]=False; m=cv2.GaussianBlur(cv2.dilate(m.astype(np.uint8),np.ones((3,3),np.uint8)).astype(np.float32),(0,0),.7)[...,None]; z=(t.min(2)>1)[...,None]
    t=t*(1-m)+np.array(col,np.float32)*(r/np.median(r[m[...,0]>.8]))[...,None].clip(.5,1.6)*m; cv2.imwrite('final_%s.png'%out,t.clip(0,255).astype(np.uint8))
trooper(H_O,'t86',BLK,BLK,GR,**N); trooper(H_O,'t88',BR,None,GR,**N); trooper(D_O,'t87',BLK,BLK,None,**N); trooper(D_O,'t89',BLK,BLK,GR,**N); trooper(D_O,'t91',BLK,BLK,GR); trooper(S_O,'t92',BLK,BLK,GR,**W); trooper(S_O,'t93',BLK,BLK,DK)
for n in ('t92','t93'): collar(n)
# gray armband
band('t32','_g'); bandcolor('_g','t32b',(58,56,54)); bandcolor('ss_white_tunic','t20b',(20,20,22))
_p=F('v_gray_coat_b').astype(np.float32); _q=F('ss_gray_long_coat').astype(np.float32); _k=(np.abs(_p-_q).max(2)>9).astype(np.uint8); _k[:, :700]=0; _k=cv2.morphologyEx(_k,cv2.MORPH_CLOSE,np.ones((31,31),np.uint8)); _k=cv2.morphologyEx(_k,cv2.MORPH_OPEN,np.ones((9,9),np.uint8)); _k=cv2.GaussianBlur(_k.astype(np.float32),(0,0),.7)[...,None]
cv2.imwrite('final_t84.png',(F('ss_leather_coat')*(1-_k)+(_p*1.12+6)*_k).clip(0,255).astype(np.uint8))
# SA: no crosses, black boots, police = brown tie, command = black tie
def satie(src,out,legs,black):
    sa(src,out,legs)
    if black: tie2(out)
    blackboots(out)
def tie2(n):
    use('officer'); t=F(n); f=Front(t,G['lod0_body'],-.24,.24,1.10,1.74,1800); m=np.zeros(f.c.shape[:2],np.float32)
    o=Front(F('v_sa_man'),G['lod0_body'],-.24,.24,1.10,1.74,1800); L=o.c.mean(2); sh=np.median(L[int(.27*f.H):int(.31*f.H),int(.18*f.W):int(.24*f.W)]); q=(f.mask([(-.024,1.70),(.024,1.70),(.040,1.45),(.034,1.30),(-.034,1.30),(-.040,1.45)])>.5)&(L<.62*sh)&(o.c[...,2]<78)
    c,l,st,_=cv2.connectedComponentsWithStats(cv2.morphologyEx(q.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((7,7),np.uint8))); q=l==1+st[1:,4].argmax(); k=cv2.GaussianBlur(q.astype(np.float32),(0,0),1.2)[...,None]; f.c=f.c*(1-k)+np.array((16,15,15),np.float32)*(L/np.median(L[q])).clip(.6,1.8)[...,None]*k; cv2.imwrite('final_%s.png'%n,f.back())
bandcolor('v_sa_leader_b','_l',(20,20,22)); _t=F('v_sa_leader_b'); cv2.imwrite('final__l.png',(_t*(1-_m)+_a*_m).clip(0,255).astype(np.uint8))
SP=(27,48,63); satie('_l','t5',SP,False); satie('v_sa_man','t1',SP,False); satie('v_sa_man_b','t2',SP,False)
BK=(24,24,25); satie('_l','t10',BK,True); satie('v_sa_leader_b','t11',BK,True); satie('v_sa_man_b','t12',BK,True)
_t=F('sa_long_coat').astype(np.float32); _t[_w]=np.array((30,66,92),np.float32)*(_t.mean(2)[_w]/170)[:,None].clip(.6,1.2); _g=F('ss_gray_long_coat').astype(np.float32); _tm=((_g.mean(2)<60)&(_g.max(2)-_g.min(2)<16)&(_x>192)&(_x<232)&(_y>640)&(_y<742)).astype(np.uint8); _tm=cv2.GaussianBlur(cv2.morphologyEx(_tm,cv2.MORPH_OPEN,np.ones((3,3),np.uint8)).astype(np.float32),(0,0),.8)[...,None]; _t=_t*(1-_tm)+np.array((17,16,16),np.float32)*_tm
cv2.imwrite('final_t14.png',_t.clip(0,255).astype(np.uint8))

# the first mix: officer trousers, high boots, black and brown shoulder straps
OBN=(33,44,53); OGR=(38,47,41)
trooper(H_O,'t63',BLK,BLK,GR); trooper(H_O,'t64',BR,None,None); trooper(H_O,'t65',BLK,BLK,OBN); trooper(H_O,'t66',BLK,BLK,OGR)
trooper(D_O,'t67',BLK,BLK,GR); trooper(D_O,'t68',BR,BR,None)
trooper(S_O,'t69',BLK,BLK,None); trooper(S_O,'t70',BR,BR,GR); trooper(S_O,'t75',BLK,BLK,DK); trooper(S_O,'t76',BR,BR,None); trooper(S_O,'t77',BLK,BLK,GR)
trooper(S_O,'t71',BLK,BLK,GR,(64,64,61)); trooper(S_O,'t72',BLK,BLK,DK,(58,58,56))
for n in ('t69','t70','t75','t76','t77','t71','t72'): collar(n)

# dark green SS officer, open collar, brown shirt, black tie: the cloth is where the gray and the black version differ
_s=F('v_gray_officer_a').astype(np.float32); _b=F('v_ss_officer_b').astype(np.float32); _c=((np.abs(_s-_b).max(2)>7)&(_s.max(2)-_s.min(2)<40)).astype(np.uint8); _c=cv2.morphologyEx(_c,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8)); _L=_s.mean(2); _q=np.mgrid[:1024,:1024][0]<412
_k=cv2.GaussianBlur(_c.astype(np.float32),(0,0),.6)[...,None]; _n=np.median(_L[_c>0]); _s=_s*(1-_k)+np.array((25,30,24),np.float32)*(_L/_n).clip(.3,2.2)[...,None]**.75*_k; cv2.imwrite('final_t95.png',_s.clip(0,255).astype(np.uint8))
def cross(src,out,col=BLK):
    '''one strap from the right shoulder to the left hip, front and back'''
    use('officer'); f=Front(F(src),G['lod0_body'],-.24,.24,1.10,1.74,1800); leather(f,[(-.105,1.725),(-.098,1.66),(.010,1.475),(.128,1.268)],.021,col); rect(f,-.050,1.548,-.014,1.582,(118,122,124)); rect(f,-.043,1.554,-.021,1.576,np.array(col)*.9); cv2.imwrite('final_%s.png'%out,f.back())
    flip(); f=Front(F(out),G['lod0_body'],-.24,.24,1.10,1.74,1800); leather(f,[(.105,1.725),(.095,1.64),(-.035,1.45),(-.150,1.268)],.021,col); cv2.imwrite('final_%s.png'%out,f.back()); flip()
cross('t95','t95'); cross('t42b','t83c'); cross('t31b','t31c'); cross('v_ss_officer_b','t16c'); cross('heer_officer','t48c'); cross('v_heer_officer_b','t49c',BR); cross('heer_officer_dark','t54c')
