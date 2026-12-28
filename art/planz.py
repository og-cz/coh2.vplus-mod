exec(open('/work/asset/troop.py').read().split("if __name__")[0])
exec(open('/work/asset/group.py').read())
P0=P_
exec(open('/work/asset/kepi.py').read())
GO=(48,122,158); _B=(24,42,58); _D=(17,31,44); _I=eagle((48,125,162)); _S=eagle((150,154,156)); _K=(20,20,21)
KE={'plain':kepi(_B,_B,(84,100,112),_D,y0=1.860,cz=.022,eagle_=_I),'red':kepi(_B,(17,15,78),GO,_D,y0=1.860,cz=.022,eagle_=_I),'black':kepi(_B,_K,(150,154,156),_D,y0=1.860,cz=.022,eagle_=_S),'dark':kepi(_K,_K,(150,154,156),(14,14,15),y0=1.860,cz=.022,eagle_=_S)}
exec(open('/work/asset/legs.py').read())
FGR=(43,52,45); LP={'army_volks':legpart('volks',(48,58,50)),'army_pio':legpart('pio',(46,54,47)),'army_gren':legpart('gren',GR,True,None),'dark_hmg':legpart('hmg',GR),'dark_pio':legpart('pio',(44,46,44)),
'ss_hmg':legpart('hmg',GR,False,(22,24,26)),'ss_pio':legpart('pio',(27,28,28)),'ss_gren':legpart('gren',(25,33,26),True),'ss_volks':legpart('volks',(34,44,36)),'gray_hmg':legpart('hmg',(47,48,47)),'gray_pio':legpart('pio',(27,27,27)),'sa_pio':legpart('pio',(30,50,66)),'blk_pio':legpart('pio',(20,20,21))}
def P_(k,t,h,c):
    global B
    if '~' in k: k,lg=k.split('~'); p=list(P_(k,t,h,c)); e=p[0]; p[0]=(e[0],e[1],nolegs(),e[3]); return p+[LP[lg]]
    if '!' in k:
        k,q=k.split('!'); B=['lod0_body','lod0_accessory_01']; p=list(man({'x':'officer','c':'coat'}[k],F(t),B,h)); e=p[1]; p[1]=(e[0],e[1],e[2],hair(h,c)); return p+[KE[q]]
    B=['lod0_body'] if k[0]=='o' and '+' in k else ['lod0_body','lod0_accessory_01']
    return P0(k.replace('O','o') if k[0]=='O' else k,t,h,c)
T={1:('x','v_sa_man'),2:('x','v_sa_man_b'),3:('x','v_sa_man_c'),13:('o','v_sa_allblack'),5:('o','v_sa_leader'),10:('o','sa_black'),11:('o','v_sa_black_b'),12:('o','v_sa_black_c'),14:('c','sa_long_coat'),16:('o','v_ss_officer_b'),17:('o','v_ss_officer_c'),18:('o','v_kc_a'),19:('o','v_kc_c'),20:('o','ss_white_tunic'),21:('h','ss_honor_guard'),22:('h','v_guard_b'),23:('c','v_ss_general_coat'),
28:('h','v_gray_man_a'),29:('h','v_gray_man_b'),30:('h','ss_gray_soldier_blackpants'),32:('o','v_gray_officer_a'),37:('c','ss_gray_long_coat'),38:('c','v_gray_coat_b'),39:('h','ss_green_soldier'),40:('h','v_green_man_b'),41:('h','v_green_man_c'),42:('o','ss_green_officer'),
44:('h','heer_soldier'),45:('h','v_heer_man_a'),46:('h','v_heer_man_b'),47:('h','v_heer_man_c'),48:('o','heer_officer'),49:('o','v_heer_officer_b'),50:('o','heer_general'),51:('c','heer_general_coat'),52:('h','heer_soldier_dark'),53:('h','v_dark_man_b'),54:('o','heer_officer_dark'),55:('o','v_dark_officer_b'),

4:('x','sa_man_dark'),6:('o','v_sa_leader_b'),7:('o','sa_leader'),8:('o','sa_leader_blackboots'),9:('o','sa_browncap'),25:('c','ss_leather_coat'),26:('c','v_leather_b'),31:('o','ss_gray_officer'),35:('o','v_gray_general'),43:('c','ss_green_general_coat'),33:('o','v_gray_officer_b'),56:('o','heer_general_dark'),
57:('c+army','c_army_soldier_coat'),58:('O+army','t49'),59:('c','heer_plain_coat'),60:('O+dark','v_dark_officer_b'),61:('c+gray','c_gray_soldier_coat'),62:('c+green','t62'),
63:('o+army','t63'),64:('o+army','t64'),65:('o+army','t65'),66:('o+army','t66'),80:('o+army','t80'),67:('o+dark','t67'),68:('o+dark','t68'),81:('o+dark','t81'),
69:('o+green','t69'),70:('o+green','t70'),75:('o+green','t75'),76:('o+green','t76'),77:('o+green','t77'),79:('O+green','t42'),71:('o+gray','t71'),72:('o+gray','t72'),73:('o+black','t73'),74:('o+black','t74')}
T.update({31:('o','t31b'),32:('o','t32'),33:('o','v_gray_officer_b'),42:('o','t42'),83:('o','t42b'),43:('c','t43'),49:('o','t49'),50:('o','t50'),58:('O+army','v_heer_officer_b'),24:('c','ss_black_long_coat'),84:('c+gray','ss_leather_coat'),85:('c+gray','v_leather_b'),82:('o+black~blk_pio','t82'),
64:('o+army~army_volks','t64'),66:('o+army~army_pio','t66'),80:('o+army~army_gren','t80'),67:('o+dark~dark_hmg','t67'),81:('o+dark~dark_pio','t81'),70:('o+green~ss_hmg','t70'),75:('o+green~ss_pio','t75'),76:('o+green~ss_gren','t76'),71:('o+gray~gray_hmg','t71'),72:('o+gray~gray_pio','t72')})
T.update({32:('o','t32b'),84:('c+gray','t84'),64:('o+army~army_volks','t64'),88:('o+army~army_volksg','t88'),86:('o+army','t86'),87:('o+dark','t87'),89:('o+dark~dark_pio','t89'),91:('o+dark','t91'),92:('o+green~ss_hmg','t92'),93:('o+green','t93'),94:('o','t20b')})
LP['army_volksg']=legpart('volks',GR)
for _n,_h in {63:'army',64:'army',65:'army',66:'army',67:'dark',68:'dark',69:'green',70:'green',75:'green',76:'green',77:'green',71:'gray',72:'gray'}.items(): T[_n]=('o+'+_h,'t%d'%_n)
T[82]=('o+black','t82'); T.update({95:('o','t95'),83:('o','t83c'),31:('o','t31c'),16:('o','t16c'),48:('o','t48c'),49:('o','t49c'),54:('o','t54c')})
LEAD={95,94,83,24,79,5,6,7,8,9,10,14,16,17,18,19,20,23,25,26,31,32,33,35,37,38,42,43,48,49,50,51,54,55,56,58,59,60}
R=lambda g,*m:[(x,g) for x in m]
H0='HQ (TECH 0) - engineers stay the same'; H1='INFANTRY BUILDING - 10 squads'; H2='WEAPONS'
PL={'Ostheer':((150,215,160),[H0,
 [('Officer',R('Luger',48)),('Field Officer',R('Luger',59)),('Assault Officer',[(49,'Luger')]+R('MP 40',63,64,65,66))],
 [('Jaeger Officer',R('Kar 98k',60,67,68,67,68))],H1,
 [('1 Grenadiers',R('Kar 98k',63,64,66,57)),('2 Panzergrenadiers',R('MP 40',55,67,68,67))],
 [('3 Assault Grenadiers',R('MP 40',58,63,64,65,66)),('4 Stormtroopers',R('StG 44',60,68,67,68))],
 [('5 Urban Assault',R('MP 40',54,67,68,67,68)),('6 Sniper',R('Sniper rifle',68))],
 [('7 Ostruppen',R('Kar 98k',65,57,65,66,57,65))],[('8 Ostruppen Reserves',R('Kar 98k',57,65,65,57,65,66))],
 [('9 Luftwaffe Officer',[(51,'Luger')]+R('MP 40',58,64,63,66)),('10 NEW: Wehrmacht Command',[(50,'Luger')]+R('MP 40',48,49,54))],H2,
 [('MG team',[(57,'on the MG'),(63,'crew'),(64,'crew')]),('Gun crews',R('crew',65,66,64))]]),
'OKW':((225,205,170),[H0,
 [('NEW: SS Officer',R('Luger',31)),('Field Officer',R('Luger',83)),('Terror Officer',[(24,'StG 44')]+R('MP 40',73,82,74))],
 [('NEW: White Tunics',R('MP 40',20,94))],H1,
 [('1 Volksgrenadiers',R('Kar 98k',79,69,70,75,69)),('2 Obersoldaten',R('Kar 98k',42,75,76,77))],
 [('3 Panzerfusiliers',R('G43',32,71,72,71,61)),('4 Fallschirmjager',R('FG 42',79,76,77,70))],
 [('5 Jaeger',R('G43 scoped',42,69,70,62)),('6 NEW: Leather Coats',R('StG 44',25,84,26,85))],
 [('7 NEW: SA Police',R('Kar 98k',5,1,2,1,2,1))],
 [("8 NEW: Knight's Cross",R('StG 44',18,19,19))],
 [('9 NEW: SA Command',[(14,'Luger')]+R('MP 40',10,11,12)),('10 NEW: SS Command',[(23,'Luger')]+R('MP 40',95,16,82))],H2,
 [('MG team',[(62,'on the MG'),(69,'crew'),(70,'crew')]),('Gun crews',R('crew',75,69,77))]])}
for _n,(_t,_q) in {1:('t1','plain'),2:('t2','plain'),5:('t5','red'),10:('t10','black'),11:('t11','black'),12:('t12','black'),14:('t14','red')}.items(): T[_n]=(('c' if _n==14 else 'x')+'!'+_q,_t)
def cell(m,h,c,C={}):
    if (m,h,c) not in C:
        p=P_(T[m][0],T[m][1],h,c); a=render(p,24,H,260,0,2.09,bg=70).astype(np.float32); z=render(p,24,H,260,0,2.09,bg=71).astype(np.float32); C[m,h,c]=(a,cv2.GaussianBlur((np.abs(z-a).max(2)<.5).astype(np.float32),(0,0),.6)[...,None])
    return C[m,h,c]
H,sw=350,150
def go(only=None):
    for army,(col,lines) in PL.items():
        W=9*sw+3*34; rows=[]; hd=np.full((60,W,3),30,np.uint8); cv2.putText(hd,army.upper(),(20,42),0,1.1,col,2,cv2.LINE_AA); rows.append(hd); n=0; no=0
        for sq in lines:
            if isinstance(sq,str):
                b_=np.full((46,W,3),62,np.uint8); cv2.putText(b_,sq,(20,32),0,.75,col,2,cv2.LINE_AA); rows.append(b_); continue
            im=np.full((H+118,W,3),44,np.uint8); x0=34
            for name,men in sq:
                new='NEW' in name; cv2.putText(im,name,(x0,34),0,.72,(110,215,255) if new else (255,255,255),2,cv2.LINE_AA)
                for m,g in men:
                    if m in LEAD: c=('blond','gold','blond')[no%3]; no+=1
                    else: c=('blond','gold','brown','blond','black')[n%5]
                    a,on=cell(m,('09','05','01')[n%3],c); n+=1; x=int(x0+sw/2-130); xa,xb=max(0,x),min(W,x+260); q=im[44:44+H,xa:xb]; o=slice(xa-x,xb-x); im[44:44+H,xa:xb]=(q*(1-on[:,o])+a[:,o]*on[:,o]).clip(0,255).astype(np.uint8)
                    for t_,y,sc,cc in((str(m),H+64,.6,col),(g,H+88,.5,(200,200,200))): w=cv2.getTextSize(t_,0,sc,1)[0][0]; cv2.putText(im,t_,(int(x0+sw/2-w/2),y),0,sc,cc,1,cv2.LINE_AA)
                    x0+=sw
                x0+=34
            rows.append(im)
        cv2.imwrite('/work/out/uniform/V+ %s plan.png'%army,np.vstack(rows))

go()
zz=[render(P_(T[m][0],T[m][1],h,c),24,620,400,.9,2.06,bg=70) for m,h,c in ((23,'09','gold'),(95,'05','blond'),(16,'01','gold'),(82,'05','blond'),(31,'09','blond'),(83,'05','gold'),(48,'01','blond'),(49,'09','gold'),(54,'05','blond'),(50,'01','gold'))]
Z=np.vstack([np.hstack(zz[:5]),np.hstack(zz[5:])]); cv2.imwrite('/work/out/uniform/V+ officers close up.png',Z)

g={'dark green':{95,42,83,92,93,62,69,70,75,76,77,79},'gray':{25,26,84,85,31,32,33,61,71,72},'brown':{1,2,3,5,6,8,10,11,12,14},'black/white':{16,17,18,19,20,94,23,24,73,74,82}}
al=[m for l in PL['OKW'][1] if not isinstance(l,str) for n,q in l for m,_ in q]; print(len(al),{k:round(100*sum(m in v for m in al)/len(al)) for k,v in g.items()})
