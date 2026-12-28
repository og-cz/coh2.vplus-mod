exec(open('/work/asset/opencoat.py').read().split("if __name__=='__main__':")[-2] if False else open('/work/asset/opencoat.py').read()[:open('/work/asset/opencoat.py').read().rindex("if __name__=='__main__':")])
_z=open('/work/asset/planz.py').read(); exec(_z[_z.index("def cell("):_z.index("\ngo()\n")])
P9=P_
def P_(k,t,h,c): return openman('t99','t98n',h,c) if k=='open' else P9(k,t,h,c)
def leatherarmy(out,col,strap=None):
    """leather coat of the Army: no SS patches, collar and lapels in leather, brown belt"""
    t=F('heer_plain_coat').astype(np.float32); hh=cv2.cvtColor(t.astype(np.uint8),cv2.COLOR_BGR2HSV).astype(int); L=t.mean(2); yy,xx=np.mgrid[:1024,:1024]; ref=np.median(L[60:400,60:520]); neck=np.zeros((1024,1024),np.uint8); K=1024/840; cv2.fillPoly(neck,[np.int32(np.array([(176,528),(192,560),(222,652),(126,652),(156,560)])*K)],1)
    m=(hh[...,0]>32)&(hh[...,0]<110)&(hh[...,1]>14)&(L<ref*2.4)&~((yy>903)&(xx<720))&(neck==0); m=cv2.morphologyEx(m.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((5,5),np.uint8)); m[(yy>903)&(xx<720)]=0; m[neck>0]=0; m=cv2.GaussianBlur(m.astype(np.float32),(0,0),.7)[...,None]
    rr=np.random.RandomState(9).normal(0,1,(1024,1024)); a=cv2.GaussianBlur(rr,(0,0),14); a/=a.std(); b=cv2.GaussianBlur(rr,(0,0),2.2); b/=b.std(); g=(L/ref).clip(.45,1.9)**1.1*(1+.055*a.clip(-1.5,1.5)+.05*b)
    t=t*(1-m)+np.array(col,np.float32)*g[...,None]*m; cv2.imwrite('final_%s.png'%out,t.clip(0,255).astype(np.uint8))
    if strap is not None:
        use('coat'); gk=[x for x in G if 'lod0_body' in x][0]; f=Front(F(out),G[gk],-.26,.26,1.08,1.76,1700); leather(f,[(-.110,1.72),(-.098,1.64),(.020,1.46),(.135,1.262)],.022,strap); rect(f,-.050,1.535,-.012,1.571,(112,116,118)); rect(f,-.043,1.541,-.019,1.565,np.array(strap)*.9); cv2.imwrite('final_%s.png'%out,f.back())
        flip(); f=Front(F(out),G[gk],-.26,.26,1.08,1.76,1700); leather(f,[(.110,1.72),(.095,1.64),(-.035,1.45),(-.150,1.262)],.022,strap); cv2.imwrite('final_%s.png'%out,f.back()); flip()
leatherarmy('t100n',(29,32,31)); leatherarmy('t101',(25,27,27),BR); leatherarmy('t102',(14,22,31),BR); scarf('t98n','t103',(44,44,46)); leathercoat('t96',(14,22,31),BLK)
_t=F('t96'); _u=F('ss_black_long_coat'); _d=(np.abs(F('ss_leather_coat').astype(int)-_u).max(2)>5); _d[:845]=False; _d[:,720:]=False; _d[:890,455:]=False; _t[_d]=_u[_d]; cv2.imwrite('final_t96.png',_t)
bandcolor('v_ss_officer_b','_16',(60,58,56)); cross('_16','t16g')
leathercoat('t96n',(14,22,31)); leatherarmy('t102n',(14,22,31))
def P_(k,t,h,c):
    if k!='open': return P9(k,t,h,c)
    q=t.split('|'); return openman(q[0],q[1],h,c,len(q)<3)
T.update({99:('open','t99|t98n'),100:('open','t49w|t100n'),101:('c','t101'),102:('c','t102'),103:('c+gray','t103'),98:('c+gray','t98'),97:('c','t97'),96:('c','t96'),16:('o','t16g')}); T.update({101:('open','t54c|t100n'),102:('open','v_dark_officer_b|t102n'),103:('open','t70|t98n|h'),98:('open','t71|t98n|h'),97:('open','t19x|t97n'),96:('open','v_ss_officer_b|t96n')}); LEAD|={97,99,100,101,102,96}
def put(army,name,men):
    n=0
    for l in PL[army][1]:
        if isinstance(l,str): continue
        for i,(a,m) in enumerate(l):
            if a==name: l[i]=(a,men); n+=1
    assert n==1,(name,n)
put('OKW','Terror Officer',[(97,'StG 44')]+R('MP 40',98,18,96)); put('OKW','Field Officer',R('Luger',99)); put('OKW','4 Fallschirmjager',R('FG 42',79,76,77,103)); put('OKW','10 NEW: SS Command',[(23,'Luger')]+R('MP 40',95,16,19))
put('Ostheer','Assault Officer',[(100,'Luger')]+R('MP 40',63,64,65,66)); put('Ostheer','5 Urban Assault',R('MP 40',102,67,68,67,68)); put('Ostheer','10 NEW: Wehrmacht Command',[(50,'Luger')]+R('MP 40',48,49,101))
go()
used=sorted({m for A in PL.values() for l in A[1] if not isinstance(l,str) for _,q in l for m,_ in q}); print(len(used),used)
H,W=700,340; rows=[]
def cellc(m,h,c,n,sub,a=24,y0=0.):
    im=np.full((H+70,W,3),70,np.uint8); im[:H]=render(P_(T[m][0],T[m][1],h,c),a,H,W,y0,2.06,bg=70)
    for t_,y,z in((n,H+28,.72),(sub,H+54,.5)): w=cv2.getTextSize(t_,0,z,1)[0][0]; cv2.putText(im,t_,((W-w)//2,y),0,z,(255,255,255),1,cv2.LINE_AA)
    return im
def row(title,L):
    r=np.hstack([cellc(*x) for x in L]); r=np.hstack([r,np.full((r.shape[0],W*5-r.shape[1],3),70,np.uint8)]) if r.shape[1]<W*5 else r; hd=np.full((56,W*5,3),32,np.uint8); cv2.putText(hd,title,(18,39),0,.95,(110,215,255),2,cv2.LINE_AA); rows.append(np.vstack([hd,r]))
row('OSTHEER: OPEN LEATHER COATS',[(100,'05','gold','100','Assault Officer'),(101,'01','gold','101','Wehrmacht Command'),(102,'09','blond','102','Urban Assault'),(101,'01','gold','','close up',20,1.),(102,'09','blond','','close up',20,1.)])
row('OKW: TERROR OFFICER',[(97,'09','blond','97','officer, StG 44'),(98,'05','blond','98','MP 40'),(18,'01','gold','18','MP 40'),(96,'05','blond','96','MP 40'),(96,'05','blond','','close up',20,1.)])
row('OKW: FALLSCHIRMJAGER AND FIELD OFFICER',[(79,'09','gold','79','FG 42'),(76,'05','blond','76','FG 42'),(77,'01','brown','77','FG 42'),(103,'05','blond','103','FG 42'),(99,'05','gold','99','Field Officer, Luger')])
row('FROM THE SIDE AND BACK',[(100,'05','gold','100','',-35),(97,'09','blond','97','',-35),(103,'05','blond','103','',-35),(101,'01','gold','101','back',180),(96,'05','blond','96','back',180)])
cv2.imwrite('/work/out/uniform/V+ changed squads.png',np.vstack(rows))
