s=open('/work/asset/lineup.py').read(); exec(s[:s.index("def sheet(")])
import cv2,numpy as np
rng=np.random.RandomState(3)
def scarf(src,out,col,plain=False):
    I=cv2.imread('final_%s.png'%src).astype(float); K=1024/840; z=np.zeros((1024,1024),np.float32)
    cv2.fillPoly(z,[np.int32(np.array([(176,528),(192,560),(222,652),(126,652),(156,560)])*K)],1.); cv2.circle(z,(int(32*K),int(633*K)),int(34*K),1.,-1)
    n=cv2.GaussianBlur(rng.rand(1024,1024),(0,0),1.6); n=(n-n.mean())/n.std(); yy=np.mgrid[:1024,:1024][0]; k=1+.10*n+.16*np.sin(yy/4.2+.02*np.arange(1024)[None])
    z=cv2.GaussianBlur(z,(0,0),1.)[...,None]; I=I*(1-z)+np.array(col)*k[...,None]*z
    if plain:                                     # a soldier's coat: gray buttons
        h=cv2.cvtColor(I.clip(0,255).astype(np.uint8),cv2.COLOR_BGR2HSV); g=(h[...,0]>12)&(h[...,0]<35)&(h[...,1]>70)&(h[...,2]>70); g[int(370*K):int(410*K)]=False; g[int(600*K):,:int(140*K)]=False; g[int(570*K):int(680*K),int(310*K):int(390*K)]=False; I[g]=I[g].max(1)[:,None]*np.array([.8,.82,.8])
    cv2.imwrite('final_%s.png'%out,I.clip(0,255).astype(np.uint8))
scarf('heer_plain_coat','c_army_soldier_coat',(58,58,56),True); scarf('ss_gray_long_coat','c_gray_soldier_coat',(44,44,46)); scarf('ss_green_general_coat','c_green_soldier_coat',(50,54,52))
HT={}
def hair(n,c):
    if (n,c) in HT: return HT[n,c]
    t=tex('/work/asset/head/base_head_%s_dif.rgt'%n); H,W=t.shape[:2]; f=t.astype(np.float32); L=cv2.GaussianBlur(f.mean(2),(0,0),W/300); y,x=np.mgrid[:H,:W]; x=x/W; y=y/H
    if n=='01': m=(y>.36)&(x<.845)&((x<.27)|(x>.61)|(y>.78))&~((y>.84)&(x>.33)&(x<.53))
    elif n=='05': m=(L<84)&(y>.27)&(x<.862)&~((x>.31)&(x<.585)&(y<.66))
    else: m=(L<78)&(y>.27)&(x<.855)&~((y>.86)&(x>.33)&(x<.53))&~((x>.27)&(x<.6)&(y<.64))
    m=cv2.GaussianBlur(m.astype(np.float32),(0,0),W/130)[...,None]; ref=np.median(f.mean(2)[m[...,0]>.8]); g=(f.mean(2)/ref).clip(.45,2.0)**.75
    C={'blond':(58,82,99),'gold':(33,56,76),'brown':(24,37,51),'black':(17,18,20)}[c]; HT[n,c]=(f*(1-m)+g[...,None]*np.array(C,np.float32)*m).clip(0,255).astype(np.uint8); return HT[n,c]
HELM={'army':'v_heer_man_b','dark':'heer_soldier_dark','gray':'v_gray_man_a','green':'ss_green_soldier'}
def P_(k,t,h,c):
    k,_,hel=k.partition('+')
    if hel: p=man({'c':'coat','o':'officer'}[k],F(t),B,h); q=man('hmg',F(HELM[hel]),['hat'],h)[0]; p=p+[q]
    else: p=M[k](t,h)
    p=list(p); e=p[1]; p[1]=(e[0],e[1],e[2],hair(h,c)); return p
T={1:('x','v_sa_man'),2:('x','v_sa_man_b'),3:('x','v_sa_man_c'),13:('o','v_sa_allblack'),5:('o','v_sa_leader'),10:('o','sa_black'),11:('o','v_sa_black_b'),12:('o','v_sa_black_c'),14:('c','sa_long_coat'),16:('o','v_ss_officer_b'),17:('o','v_ss_officer_c'),18:('o','v_kc_a'),19:('o','v_kc_c'),20:('o','ss_white_tunic'),21:('h','ss_honor_guard'),22:('h','v_guard_b'),23:('c','v_ss_general_coat'),
28:('h','v_gray_man_a'),29:('h','v_gray_man_b'),30:('h','ss_gray_soldier_blackpants'),32:('o','v_gray_officer_a'),37:('c','ss_gray_long_coat'),38:('c','v_gray_coat_b'),39:('h','ss_green_soldier'),40:('h','v_green_man_b'),41:('h','v_green_man_c'),42:('o','ss_green_officer'),
44:('h','heer_soldier'),45:('h','v_heer_man_a'),46:('h','v_heer_man_b'),47:('h','v_heer_man_c'),48:('o','heer_officer'),49:('o','v_heer_officer_b'),50:('o','heer_general'),51:('c','heer_general_coat'),52:('h','heer_soldier_dark'),53:('h','v_dark_man_b'),54:('o','heer_officer_dark'),55:('o','v_dark_officer_b'),
'A':('c+army','c_army_soldier_coat'),'B':('o+army','v_heer_officer_b'),'C':('c','heer_plain_coat'),'D':('o+dark','v_dark_officer_b'),'E':('c+gray','c_gray_soldier_coat'),'F':('c+green','c_green_soldier_coat')}
LEAD={5,10,14,16,17,18,19,20,23,32,37,38,42,48,49,50,51,54,55,'B','C','D'}
R=lambda g,*m:[(x,g) for x in m]
PL={'Ostheer':((150,215,160),[
 [('Grenadiers',R('Kar 98k',45,46,47,'A')),('Panzergrenadiers',R('MP 40',55,52,53,52))],
 [('Assault Grenadiers',R('MP 40','B',44,45,46,47)),('Stormtroopers',R('StG 44','D',53,52,53))],
 [('Urban Assault',R('MP 40',55,52,53,52,53)),('MG team',[('A','on the MG'),(45,'crew'),(46,'crew')]),('Sniper',R('Sniper rifle',52))],
 [('Ostruppen',R('Rifle',44,'A',44,47,'A',44))],
 [('Assault Officer',[(51,'Luger')]+R('MP 40','C','B',44,45)),('NEW: Wehrmacht Command',[(50,'Luger')]+R('MP 40',48,49,54))]]),
'OKW':((225,205,170),[
 [('Volksgrenadiers (SA)',R('Kar 98k',5,1,2,3,13)),('Obersoldaten (SS)',R('Kar 98k',16,21,22,21))],
 [('Panzerfusiliers (SS)',R('G43',32,28,29,30,'E')),('Fallschirmjager (SS)',R('FG 42',37,38,'E',28))],
 [('Jaeger (green SS)',R('G43 scoped',42,39,40,'F')),('MG team',[('E','on the MG'),(28,'crew'),(30,'crew')])],
 [("NEW: Knight's Cross",R('StG 44',18,19,18)),('NEW: White Tunics',R('MP 40',20,20))],
 [('NEW: SA Command',[(14,'Luger')]+R('MP 40',10,11,12)),('NEW: SS Command',[(23,'Luger')]+R('MP 40',17,21,22))]])}
def cell(m,h,c,C={}):
    if (m,h,c) not in C:
        p=P_(T[m][0],T[m][1],h,c); a=render(p,24,H,260,0,2.09,bg=70).astype(np.float32); z=render(p,24,H,260,0,2.09,bg=71).astype(np.float32); C[m,h,c]=(a,cv2.GaussianBlur((np.abs(z-a).max(2)<.5).astype(np.float32),(0,0),.6)[...,None])
    return C[m,h,c]
H,sw=350,150
def go(only=None):
    for army,(col,lines) in PL.items():
        W=9*sw+3*34; rows=[]; hd=np.full((60,W,3),30,np.uint8); cv2.putText(hd,army.upper(),(20,42),0,1.1,col,2,cv2.LINE_AA); rows.append(hd); n=0; no=0
        for sq in lines:
            im=np.full((H+118,W,3),44,np.uint8); x0=34
            for name,men in sq:
                new=name.startswith('NEW'); cv2.putText(im,name,(x0,34),0,.72,(110,215,255) if new else (255,255,255),2,cv2.LINE_AA)
                for m,g in men:
                    if m in LEAD: c=('blond','gold','blond')[no%3]; no+=1
                    else: c=('blond','gold','brown','blond','black')[n%5]
                    a,on=cell(m,('09','05','01')[n%3],c); n+=1; x=int(x0+sw/2-130); xa,xb=max(0,x),min(W,x+260); q=im[44:44+H,xa:xb]; o=slice(xa-x,xb-x); im[44:44+H,xa:xb]=(q*(1-on[:,o])+a[:,o]*on[:,o]).clip(0,255).astype(np.uint8)
                    for t_,y,sc,cc in((str(m),H+64,.6,col),(g,H+88,.5,(200,200,200))): w=cv2.getTextSize(t_,0,sc,1)[0][0]; cv2.putText(im,t_,(int(x0+sw/2-w/2),y),0,sc,cc,1,cv2.LINE_AA)
                    x0+=sw
                x0+=34
            rows.append(im)
        cv2.imwrite('/work/out/uniform/V+ %s plan.png'%army,np.vstack(rows))
# close-up of the new men
zz=[]
for m,h,c in (('A','09','blond'),('B','05','blond'),('C','01','gold'),('D','09','gold'),('E','05','brown'),('F','01','blond'),(1,'05','blond'),(2,'09','gold'),(18,'05','gold')):
    p=P_(T[m][0],T[m][1],h,c); zz.append(render(p,24,620,420,1.0,2.06,bg=70))
cv2.imwrite('/tmp/z.png',np.vstack([np.hstack(zz[:5]),np.hstack(zz[5:]+[zz[0]*0+44])]))
if len(__import__('sys').argv)>1: go()
