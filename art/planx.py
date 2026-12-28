s=open('/work/asset/lineup.py').read(); exec(s[:s.index("def sheet(")])
import cv2,numpy as np
I=cv2.imread('final_heer_general_coat.png'); h=cv2.cvtColor(I,cv2.COLOR_BGR2HSV).astype(int)
H0,S0,V0=h[...,0],h[...,1],h[...,2]; red=((H0<9)|(H0>168))&(S0>150)&(V0>70); red=cv2.dilate(red.astype(np.uint8),np.ones((3,3)))>0
g=((H0>45)&(H0<95)&(S0>25)&(V0>50)); gm=np.median(I[g],0)
red&=~g; L=I.max(2).astype(float); O=I.astype(float); O[red]=(gm*0.8)[None]*(L[red]/max(1,np.median(L[red])))[:,None]
gold=(H0>15)&(H0<33)&(S0>120)&(V0>110)&~red; O[gold]=I[gold].max(1)[:,None]*np.array([.86,.86,.84])
cv2.imwrite('final_heer_plain_coat.png',O.clip(0,255).astype(np.uint8))
T={5:('o','v_sa_leader'),18:('o','v_kc_a'),19:('o','v_kc_c'),20:('o','ss_white_tunic'),21:('h','ss_honor_guard'),22:('h','v_guard_b'),23:('c','v_ss_general_coat'),37:('c','ss_gray_long_coat'),38:('c','v_gray_coat_b'),28:('h','v_gray_man_a'),30:('h','ss_gray_soldier_blackpants'),
44:('h','heer_soldier'),45:('h','v_heer_man_a'),46:('h','v_heer_man_b'),47:('h','v_heer_man_c'),48:('o','heer_officer'),49:('o','v_heer_officer_b'),51:('c','heer_general_coat'),52:('h','heer_soldier_dark'),53:('h','v_dark_man_b'),'NEW':('c','heer_plain_coat')}
W1,B1,G1=(255,255,255),(225,205,170),(150,215,160)
PL=[('OKW',B1,[("Knight's Cross",[(18,'StG 44'),(19,'StG 44'),(20,'MP 40'),(20,'MP 40')]),('SS General + Guard',[(23,'Luger'),(21,'MP 40'),(22,'MP 40')]),('Gray Coats',[(37,'Luger'),(38,'MP 40'),(28,'Kar 98k'),(30,'Kar 98k')])]),
('OSTHEER',G1,[('Grenadiers (no camo)',[(45,'Kar 98k'),(46,'Kar 98k'),(47,'Kar 98k'),(44,'Kar 98k')]),('Panzergrenadiers (no camo)',[(52,'MP 40'),(53,'MP 40'),(52,'MP 40'),(53,'MP 40')]),('Army General',[(51,'Luger'),(48,'StG 44'),(49,'StG 44')])]),
('MG TEAMS',W1,[('Ostheer MG',[('NEW','on the MG'),(45,'crew'),(46,'crew')]),('OKW MG',[(37,'on the MG'),(28,'crew'),(30,'crew')])])]
def go():
    H,sw=400,168; rows=[]; hs=['05','09','01']; C={}; n=0; W=11*sw+4*30
    for army,col,sq in PL:
        im=np.full((H+150,W,3),44,np.uint8); im[:44]=30; cv2.putText(im,army,(20,32),0,.95,col,2,cv2.LINE_AA); x0=30
        for name,men in sq:
            cv2.putText(im,name,(x0+4,80),0,.75,(255,255,255),2,cv2.LINE_AA)
            for m,g in men:
                n+=1; key=(m,hs[n%3])
                if key not in C:
                    p=M[T[m][0]](T[m][1],key[1]); a=render(p,24,H,300,0,2.09,bg=70).astype(np.float32); z=render(p,24,H,300,0,2.09,bg=71).astype(np.float32); C[key]=(a,cv2.GaussianBlur((np.abs(z-a).max(2)<.5).astype(np.float32),(0,0),.6)[...,None])
                a,on=C[key]; x=int(x0+sw/2-150); xa,xb=max(0,x),min(W,x+300); q=im[92:92+H,xa:xb]; im[92:92+H,xa:xb]=(q*(1-on[:,xa-x:xb-x])+a[:,xa-x:xb-x]*on[:,xa-x:xb-x]).clip(0,255).astype(np.uint8)
                for t_,y,sc,c in((str(m),H+113,.62,col),(g,H+138,.55,(200,200,200))): w=cv2.getTextSize(t_,0,sc,1)[0][0]; cv2.putText(im,t_,(int(x0+sw/2-w/2),y),0,sc,c,1,cv2.LINE_AA)
                x0+=sw
            x0+=30
        rows.append(im)
    cv2.imwrite('/work/out/uniform/V+ focused plan.png',np.vstack(rows))
go()
