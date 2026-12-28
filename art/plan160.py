s=open('/work/asset/lineup.py').read(); exec(s[:s.index("def sheet(")])
MD['kc_a']=('o','v_kc_a'); MD['kc_c']=('o','v_kc_c')
P8=[[('OKW', 'Volksgrenadiers', [('sa_leader', ''), ('sa_man', ''), ('sa_man_b', ''), ('sa_black', ''), ('sa_allblack', '')]), ('OKW', 'Panzerfusiliers', [('gray_general', ''), ('gray_officer', ''), ('gray_man', ''), ('gray_man_b', ''), ('gray_officer_b', '')])], [('OKW', 'Obersoldaten', [('ss_white', ''), ('ss_officer', ''), ('ss_officer_b', ''), ('ss_officer_c', '')]), ('OKW', 'Fallschirmjager', [('ss_coat', ''), ('gray_coat', ''), ('gray_coat_b', ''), ('leather', '')])], [('OKW', 'Jaeger Light Infantry', [('green_officer', ''), ('green_man', ''), ('green_man_b', ''), ('green_man_c', '')]), ('OSTHEER', 'Grenadiers', [('heer_officer', ''), ('heer_man', ''), ('heer_man_b', ''), ('heer_man_c', '')])], [('OSTHEER', 'Panzergrenadiers', [('dark_officer', ''), ('dark_man', ''), ('dark_man_b', ''), ('dark_man', '')]), ('OSTHEER', 'Stormtroopers', [('ss_officer_b', ''), ('ss_guard', ''), ('ss_guard_b', ''), ('ss_guard', '')])], [('OSTHEER', 'Assault Grenadiers', [('heer_general', ''), ('heer_man_b', ''), ('heer_officer_b', ''), ('heer_man_c', ''), ('heer_man', '')]), ('OSTHEER', 'Urban Assault Panzergrenadiers', [('dark_general', ''), ('dark_man_b', ''), ('dark_officer_b', ''), ('dark_man', ''), ('dark_man_b', '')])], [('OSTHEER', 'Assault Officer', [('heer_coat', ''), ('ss_guard', ''), ('ss_guard_b', ''), ('ss_guard', ''), ('ss_guard_b', '')]), ('', '', [])]]
H,W,sw=470,1080,200; rows=[]; hs=['05','09','01','05','09']
for ln in P8:
    r=[]
    for army,name,men in ln:
        im=np.full((H+75,W,3),44,np.uint8); cv2.putText(im,name,(24,38),0,.95,(255,255,255),2,cv2.LINE_AA); w_=cv2.getTextSize(name,0,.95,2)[0][0]; cv2.putText(im,army,(24+w_+18,37),0,.55,(150,200,235) if army=='OKW' else (150,215,160),1,cv2.LINE_AA)
        for j,(m,g) in enumerate(men):
            k,t=MD[m]; p=M[k](t,hs[j]); a=render(p,22,H,330,0,2.09,bg=70).astype(np.float32); z=render(p,22,H,330,0,2.09,bg=71).astype(np.float32); on=cv2.GaussianBlur((np.abs(z-a).max(2)<.5).astype(np.float32),(0,0),.6)[...,None]
            x=int(24+sw*j-330/2+sw/2); xa,xb=max(0,x),min(W,x+330); q=im[56:56+H,xa:xb]; im[56:56+H,xa:xb]=(q*(1-on[:,xa-x:xb-x])+a[:,xa-x:xb-x]*on[:,xa-x:xb-x]).clip(0,255).astype(np.uint8)
            tw=cv2.getTextSize(g,0,.55,1)[0][0]; cv2.putText(im,g,(int(24+sw*j+sw/2-tw/2),H+84),0,.55,(170,200,225),1,cv2.LINE_AA)
        r.append(im)
    rows.append(np.hstack(r))
cv2.imwrite('/work/out/uniform/New default infantry.png',np.vstack(rows))
