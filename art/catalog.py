s=open('/work/asset/lineup.py').read(); exec(s[:s.index("def sheet(")])
CATALOG_=[('SA','SA (brown)',(120,175,215),[
('x','v_sa_man','SA man','brown pants, black boots'),('x','v_sa_man_b','SA man','black pants, brown tie'),('x','v_sa_man_c','SA man','brown boots, Iron Cross'),('x','sa_man_dark','SA man','dark brown pants'),
('o','v_sa_leader','SA leader','brown tie, brown boots'),('o','v_sa_leader_b','SA leader','black armband'),('o','sa_leader','SA leader','first version'),('o','sa_leader_blackboots','SA leader','black boots'),
('o','sa_browncap','SA leader','black belt'),('o','sa_black','SA staff guard','black cap, red armband'),('o','v_sa_black_b','SA staff guard','black armband'),('o','v_sa_black_c','SA staff guard','no armband'),
('o','v_sa_allblack','SA all black','black shirt'),('c','sa_long_coat','SA general','long brown coat')]),
('SS','SS (black, gray, green)',(225,225,225),[
('o','ss_black_officer','Black officer','white shirt, armband'),('o','v_ss_officer_b','Black officer','brown shirt'),('o','v_ss_officer_c','Black officer','no armband'),('o','v_kc_a',"Knight's Cross",'armband'),('o','v_kc_c',"Knight's Cross",'no armband'),('o','ss_white_tunic','White tunic','black pants'),('h','ss_honor_guard','Honor guard','white belt'),
('h','v_guard_b','Honor guard','black belt'),('c','v_ss_general_coat','SS general','coat, white lapels'),('c','ss_black_long_coat','SS general','plain black coat'),('c','ss_leather_coat','Leather coat','white shirt'),('c','v_leather_b','Leather coat','brown shirt'),('h','ss_gray_soldier','Gray soldier','first version'),('h','v_gray_man_a','Gray soldier','gray pants'),
('h','v_gray_man_b','Gray soldier','darker jacket'),('h','ss_gray_soldier_blackpants','Gray soldier','black pants'),('o','ss_gray_officer','Gray officer','white shirt'),('o','v_gray_officer_a','Gray officer','brown shirt'),('o','v_gray_officer_b','Gray officer','gray armband'),('o','ss_gray_officer_blackpants','Gray officer','black pants'),('o','v_gray_general','Gray general','brown shirt'),
('o','ss_gray_general_blackpants','Gray general','black pants'),('c','ss_gray_long_coat','Gray long coat','white shirt'),('c','v_gray_coat_b','Gray long coat','gray armband'),('h','ss_green_soldier','Green SS soldier','black belt'),('h','v_green_man_b','Green SS soldier','brown belt, gray pants'),('h','v_green_man_c','Green SS soldier','second version'),('o','ss_green_officer','Green SS officer',''),
('c','ss_green_general_coat','Green SS general','long coat')]),
('Wehrmacht','WEHRMACHT (green)',(150,215,160),[
('h','heer_soldier','Heer soldier','brown pants'),('h','v_heer_man_a','Heer soldier','gray pants'),('h','v_heer_man_b','Heer soldier','brown belt'),('h','v_heer_man_c','Heer soldier','darker jacket'),('o','heer_officer','Heer officer','black belt'),('o','v_heer_officer_b','Heer officer','brown belt'),('o','heer_general','Heer general','red collar'),
('c','heer_general_coat','Heer general','coat, red lapels'),('h','heer_soldier_dark','Dark green soldier','gray pants'),('h','v_dark_man_b','Dark green soldier','brown belt'),('o','heer_officer_dark','Dark green officer','gray pants'),('o','v_dark_officer_b','Dark green officer','green pants'),('o','heer_general_dark','Dark green general','brown boots')])]
def make_():
    H,CW,n=430,236,0; hs=['05','09','01']
    for key,title,col,L in CATALOG_:
        cells=[]
        for k,t,a_,b_ in L:
            n+=1; im=np.full((H+92,CW,3),44,np.uint8); p=M[k](t,hs[n%3]); a=render(p,24,H,300,0,2.09,bg=70).astype(np.float32); z=render(p,24,H,300,0,2.09,bg=71).astype(np.float32); on=cv2.GaussianBlur((np.abs(z-a).max(2)<.5).astype(np.float32),(0,0),.6)[...,None]; o=(300-CW)//2
            im[8:8+H]=(im[8:8+H]*(1-on[:,o:o+CW])+a[:,o:o+CW]*on[:,o:o+CW]).clip(0,255).astype(np.uint8)
            cv2.putText(im,str(n),(8,40),0,1.05,col,2,cv2.LINE_AA)
            for t_,y,sc,c in((a_,H+36,.58,(255,255,255)),(b_,H+60,.47,(190,190,190))): w=cv2.getTextSize(t_,0,sc,1)[0][0]; cv2.putText(im,t_,((CW-w)//2,y),0,sc,c,1,cv2.LINE_AA)
            cells.append(im)
        while len(cells)%7: cells.append(np.full_like(cells[0],44))
        hd=np.full((64,CW*7,3),30,np.uint8); cv2.putText(hd,title,(20,43),0,1.,col,2,cv2.LINE_AA)
        out='/work/out/uniform/All designs - %s.png'%key; cv2.imwrite(out,np.vstack([hd]+[np.hstack(cells[i:i+7]) for i in range(0,len(cells),7)])); print(out,n)
make_()
