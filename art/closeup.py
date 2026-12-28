s=open('/work/asset/lineup.py').read(); exec(s[:s.index("Q=[") if "Q=[" in s else s.index("Q=ns")])
R=[]
for keys in (('sa_men','sa_storm'),('sa_officer','gray_general'),('gray_coats','gray_men')):
    cols=[]
    for k in keys:
        q=next(q for q in ns['SQUADS_153'] if q[2]==k); hs=['05','09','01','05']; j=0
        for m,_,c in q[6]:
            for _ in range(c):
                t,p=MD[m]; a=render(M[t](p,hs[j%4]),40,620,330,0,2.09).astype(np.uint8).copy()
                if j==0: cv2.putText(a,q[4],(10,28),0,.7,(255,255,255),2,cv2.LINE_AA)
                cols.append(a); j+=1
    while len(cols)<7: cols.append(np.full_like(cols[0],cols[0][2,-3]))
    R.append(np.hstack(cols[:7]))
cv2.imwrite('/work/out/uniform/SA and gray close up.png',np.vstack(R))
