s=open('/work/asset/lineup.py').read(); exec(s[:s.index("def sheet(")])
MD['kc_a']=('o','v_kc_a'); MD['kc_c']=('o','v_kc_c')
P8=[[('OKW','SA Sturm',[('sa_leader','Luger'),('sa_man','Kar 98k'),('sa_man_b','Kar 98k'),('sa_allblack','Kar 98k')]),('OKW','SS Patrol',[('gray_officer','Kar 98k'),('gray_man','MG 42'),('gray_man_b','Kar 98k'),('gray_man','Kar 98k')])],
[('OKW','Waffen-SS Tank Hunters',[('green_man','Panzerschreck'),('green_man_b','Panzerschreck'),('green_man_c','MP 40'),('green_man','MP 40')]),('OKW',"Knight's Cross",[('kc_a','StG 44'),('kc_c','StG 44'),('kc_a','StG 44'),('kc_c','StG 44')])],
[('OKW','SS High Command',[('sa_leader','MP 40'),('ss_coat','Luger'),('sa_leader_b','MP 40')]),('OSTHEER','Army High Command',[('ss_guard','StG 44'),('heer_coat','Luger'),('ss_guard_b','StG 44')])],
[('OSTHEER','Heer Veterans',[('heer_officer','Luger'),('heer_man','G43'),('heer_man_b','G43'),('heer_man_c','G43')]),('OSTHEER','Raiders',[('dark_man','MP 40'),('dark_man_b','MP 40'),('dark_man','MP 40'),('dark_man_b','MP 40')])]]
H,W,sw=470,900,205; rows=[]; hs=['05','09','01','05']
for ln in P8:
    r=[]
    for army,name,men in ln:
        im=np.full((H+105,W,3),44,np.uint8); cv2.putText(im,name,(24,38),0,.95,(255,255,255),2,cv2.LINE_AA); w_=cv2.getTextSize(name,0,.95,2)[0][0]; cv2.putText(im,army,(24+w_+18,37),0,.55,(150,200,235) if army=='OKW' else (150,215,160),1,cv2.LINE_AA)
        for j,(m,g) in enumerate(men):
            k,t=MD[m]; p=M[k](t,hs[j]); a=render(p,22,H,330,0,2.09,bg=70).astype(np.float32); z=render(p,22,H,330,0,2.09,bg=71).astype(np.float32); on=cv2.GaussianBlur((np.abs(z-a).max(2)<.5).astype(np.float32),(0,0),.6)[...,None]
            x=int(24+sw*j-330/2+sw/2); xa,xb=max(0,x),min(W,x+330); q=im[56:56+H,xa:xb]; im[56:56+H,xa:xb]=(q*(1-on[:,xa-x:xb-x])+a[:,xa-x:xb-x]*on[:,xa-x:xb-x]).clip(0,255).astype(np.uint8)
            tw=cv2.getTextSize(g,0,.55,1)[0][0]; cv2.putText(im,g,(int(24+sw*j+sw/2-tw/2),H+84),0,.55,(170,200,225),1,cv2.LINE_AA)
        r.append(im)
    rows.append(np.hstack(r))
cv2.imwrite('/work/out/uniform/V+ 8 squads plan.png',np.vstack(rows))
