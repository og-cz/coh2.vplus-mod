s=open('/work/asset/lineup.py').read(); exec(s[:s.index("def sheet(")])
MD['kc_a']=('o','v_kc_a'); MD['kc_c']=('o','v_kc_c')
P8=[[('OKW','Oberkommando Deutschland',[('ss_guard','StG 44'),('sa_coat','Luger'),('ss_coat','Luger'),('green_coat','Luger'),('ss_guard_b','StG 44')]),('OSTHEER','Oberkommando des Heeres',[('ss_guard','StG 44'),('heer_general','Luger'),('heer_coat','Luger'),('dark_general','Luger'),('ss_guard_b','StG 44')])],
[('OKW','Ritterkreuz',[('ss_white','StG 44'),('kc_a','StG 44'),('ss_officer_b','StG 44'),('kc_c','StG 44')]),('OKW','Mantelgruppe',[('gray_general','Luger'),('gray_coat','G43'),('gray_coat_b','G43'),('leather','G43'),('leather_b','G43')])],
[('OKW','SA Sturmtrupp',[('sa_leader','Luger'),('sa_man','Kar 98k'),('sa_man_b','Kar 98k'),('sa_allblack','Kar 98k')]),('OKW','SA Stabswache',[('sa_leader_b','MP 40'),('sa_black','MP 40'),('sa_black_b','MP 40'),('sa_black_c','MP 40')])],
[('OKW','SS Streife',[('gray_officer','Kar 98k'),('gray_man','MG 42'),('gray_man_b','Kar 98k'),('gray_officer_b','Kar 98k')]),('OKW','Panzerknacker',[('green_officer','MP 40'),('green_man','Panzerschreck'),('green_man_b','Panzerschreck'),('green_man_c','MP 40')])],
[('OSTHEER','Heer Veteranen',[('heer_officer','Luger'),('heer_man','G43'),('heer_man_b','G43'),('heer_man_c','G43'),('heer_officer_b','G43')]),('OSTHEER','Stosstrupp',[('dark_officer','MP 40'),('dark_man','MP 40'),('dark_man_b','MP 40'),('dark_officer_b','MP 40')])]]
used={m for l in P8 for q in l for m,_ in q[2]}; print('not used:',sorted(set(MD)-used))
H,W,sw=470,1080,200; rows=[]; hs=['05','09','01','05','09']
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
cv2.imwrite('/work/out/uniform/V+ 10 squads plan.png',np.vstack(rows))
