_f=open('/work/asset/full.py').read(); exec(_f[:_f.index("go()\nused")])
def shirt(src,out,col,box):
    """golden shirt -> muted tan"""
    t=F(src).astype(np.float32); hh=cv2.cvtColor(t.astype(np.uint8),cv2.COLOR_BGR2HSV).astype(int); yy,xx=np.mgrid[:1024,:1024]; m=(hh[...,0]>8)&(hh[...,0]<30)&(hh[...,1]>90)&(t[...,2]>40)&np.logical_or.reduce([(yy>=b)&(yy<d)&(xx>=a)&(xx<c) for a,b,c,d in box]); L=t.mean(2); print(src,'shirt px',m.sum())
    k=cv2.GaussianBlur(cv2.dilate(m.astype(np.uint8),np.ones((3,3),np.uint8)).astype(np.float32),(0,0),.7)[...,None]; t=t*(1-k)+np.array(col,np.float32)*(L/np.median(L[m])).clip(.5,1.5)[...,None]*k; cv2.imwrite('final_%s.png'%out,t.clip(0,255).astype(np.uint8))
TAN=(50,68,82)
shirt('v_ss_general_coat','t23',TAN,[(75,560,340,860),(480,730,680,810)])
# 104: gray-brown officer with general's patches, tan shirt, black tie
_s=F('v_gray_general').astype(np.float32); _g=F('v_gray_officer_a').astype(np.float32); _b=F('v_ss_officer_b').astype(np.float32); _c=((np.abs(_g-_b).max(2)>7)&(_g.max(2)-_g.min(2)<40)).astype(np.uint8); _c=cv2.morphologyEx(_c,cv2.MORPH_CLOSE,np.ones((3,3),np.uint8)); _d=np.abs(_s-_g).max(2)>10; _c[_d&(np.mgrid[:1024,:1024][0]>740)]=0; _L=_s.mean(2); _k=cv2.GaussianBlur(_c.astype(np.float32),(0,0),.6)[...,None]; _n=np.median(_L[_c>0]); _s=_s*(1-_k)+np.array((30,34,39),np.float32)*(_L/_n).clip(.3,2.2)[...,None]**.8*_k; cv2.imwrite('final__104.png',_s.clip(0,255).astype(np.uint8)); shirt('_104','t104',TAN,[(80,740,330,960),(440,820,680,960)])
for s_,o_ in (('v_kc_a','t106'),('v_kc_c','t107')): dress(s_,o_)
# paint spots: belt of 49, tie of the SA general
_t=F('t49w').astype(np.float32); _y,_x=np.mgrid[:1024,:1024]; _m=(_x>165)&(_x<200)&((_y>535)&(_y<562)|(_y>606)&(_y<632))&(_t[...,2]>1.6*_t[...,0]); _m=cv2.dilate(_m.astype(np.uint8),np.ones((3,3),np.uint8))>0; _t[_m]=(101,119,126); cv2.imwrite('final_t49w.png',_t.astype(np.uint8))
T.update({23:('c','t23'),104:('o','t104'),105:('o','t19x'),106:('o','t106'),107:('o','t107')}); LEAD|={104,105,106,107}
put('OKW','Terror Officer',[(97,'StG 44')]+R('MP 40',98,18,105)); put('OKW','10 NEW: SS Command',[(23,'Luger')]+R('MP 40',95,16,104)); put('OKW',"8 NEW: Knight's Cross",R('StG 44',106,107,107))
if __name__=='__main__':
    import json; used=sorted({m for A in PL.values() for l in A[1] if not isinstance(l,str) for _,q in l for m,_ in q}); json.dump({str(m):T[m] for m in used},open('/tmp/designs.json','w')); json.dump({a:[(n,q) for l in A[1] if not isinstance(l,str) for n,q in l] for a,A in PL.items()},open('/tmp/plan.json','w')); print(len(used)); [print(m,T[m]) for m in used]
    z=[render(P_(T[m][0],T[m][1],h,c),24,620,400,.9,2.06,bg=70) for m,h,c in ((23,'09','gold'),(104,'05','blond'),(105,'01','gold'),(106,'05','blond'),(14,'09','gold'),(100,'05','blond'))]; cv2.imwrite('/tmp/l.png',np.hstack(z)); go()
