exec(open('/work/asset/icons.py').read().split("if __name__=='__main__':")[0])
s=open('/work/coh2.vplus-mod/tools/build_vplus.py').read(); i=s.index("LUGER, KAR_R"); ns={}; exec(s[i:s.index("SA_NO_ABILITY = (",i)],ns)
U={}; exec(open('mkasset2.py').read()[open('mkasset2.py').read().index("_h=("):open('mkasset2.py').read().index("# men who can")],U)
MD={u[0]:(('x' if 'hat' in u[3] else {'officer':'o','coat':'c','hmg':'h'}[u[2]]),u[1]) for u in U['UNITS']}; C_={}
def fig(m,h):
    if (m,h) not in C_:
        k,t=MD[m]; P=M[k](t,h); a=render(P,14,360,250,0,2.09,bg=70).astype(np.float32); z=render(P,14,360,250,0,2.09,bg=71).astype(np.float32); on=(np.abs(z-a).max(2)<.5).astype(np.float32)[...,None]; C_[m,h]=(a,cv2.GaussianBlur(on,(0,0),.6)[...,None])
    return C_[m,h]
def sheet(rows,out):
    W=1980; R=[]
    for ln in rows:
        im=np.full((430,W,3),44,np.uint8); x=20
        for q in ln:
            n=sum(c for _,_,c in q[6]); w=70*n+110; x0=x
            cv2.putText(im,q[4],(x0+4,26),0,.62,(255,255,255),2,cv2.LINE_AA); T={}; [T.__setitem__(ns['GUN_153'][gu],T.get(ns['GUN_153'][gu],0)+c) for _,gu,c in q[6]]; g=' + '.join('%d %s'%(c,k) for k,c in T.items()); cv2.putText(im,g,(x0+4,50),0,.45,(170,200,225),1,cv2.LINE_AA); cx=x0-45; hs=['05','09','01','05','01','09']; j=0
            for m,_,c in q[6]:
                for _ in range(c):
                    a,on=fig(m,hs[j%6]); X=cx; xa,xb=max(0,X),min(W,X+250); r=im[62:422,xa:xb]; im[62:422,xa:xb]=(r*(1-on[:,xa-X:xb-X])+a[:,xa-X:xb-X]*on[:,xa-X:xb-X]).clip(0,255).astype(np.uint8); cx+=70; j+=1
            x+=max(w,210)
        R.append(im)
    cv2.imwrite(out,np.vstack(R).clip(0,255).astype(np.uint8))
Q=[q[:6]+(q[6][::-1],)+q[7:] if q[2]=='ss_trio' else q for q in ns['SQUADS_153']]; o=[q for q in Q if q[0]=='west_german']; h=[q for q in Q if q[0]=='german']; O2='/work/out/uniform/'
sheet([o[:4],o[4:9],o[9:13],o[13:]],O2+'OKW squads.png'); sheet([h[:3],h[3:6],h[6:]],O2+'Ostheer squads.png')
