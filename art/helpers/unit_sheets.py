import cv2,numpy as np
D='/work/coh2.vplus-mod/docs/images/'; F=cv2.FONT_HERSHEY_SIMPLEX
O=cv2.imread('V+ cast OKW.png'); k=2320/1300
def c(x0,y0,x1,y1): return O[int(y0*k):int(y1*k),int(x0*k):int(x1*k)]
rows=[[(11,50,494,317),(506,50,894,317)],[(11,324,494,591),(506,324,894,591)],[(11,599,399,866),(411,599,799,866)],[(11,873,399,1140),(11,1148,303,1415),(925,599,1027,866)],[(316,1148,704,1415),(411,1422,704,1689),(11,1697,208,1964)]]
W=int(925*k); Y=[]
for r in rows:
    im=np.full((int(275*k),W,3),(46,44,43),np.uint8); x=8
    for q in r: t=c(*q); im[4:4+t.shape[0],x:x+t.shape[1]]=t; x+=t.shape[1]+20
    Y.append(im)
a=np.vstack(Y); cv2.imwrite(D+'units_okw.jpg',cv2.resize(a,None,fx=.66,fy=.66,interpolation=cv2.INTER_AREA),[1,88])
H=cv2.imread('V+ cast Ostheer.png')[int(45*k):int(1692*k),:int(1205*k)]; cv2.imwrite(D+'units_ost.jpg',cv2.resize(H,None,fx=.56,fy=.56,interpolation=cv2.INTER_AREA),[1,88])
A=cv2.imread('V+ cast Allied officers.png'); A=A[int(45*2100/1300):int(412*2100/1300)]; cv2.imwrite(D+'units_allied_officers.jpg',cv2.resize(A,None,fx=.62,fy=.62,interpolation=cv2.INTER_AREA),[1,88])
G=cv2.imread('V+ new guns army colours.png'); g=1770/1300; P=cv2.imread('V+ final plan vehicles and team weapons.png'); p=P.shape[1]/1100
def T(im,k,x,y,w,h,n):
    t=cv2.resize(im[int(y*k):int((y+h)*k),int(x*k):int((x+w)*k)],(380,264),interpolation=cv2.INTER_AREA); b=np.full((34,380,3),(62,60,60),np.uint8); cv2.putText(b,n,(10,23),F,.6,(240,240,240),1,cv2.LINE_AA); return cv2.copyMakeBorder(np.vstack([t,b]),6,6,6,6,cv2.BORDER_CONSTANT,value=(30,28,28))
L=[T(G,g,8+323*i,92,315,219,n) for i,n in enumerate(['Pak 38','MG 08 nest','8.8 cm Flak','sFH 18 howitzer'])]+[T(G,g,8+323*i,677,315,219,n) for i,n in enumerate(['ZiS-2, 57 mm','M-30, 122 mm','OB-25, 76 mm','BS-3, 100 mm'])]
L+=[T(P,p,x,y,213,148,n) for x,y,n in((8,540,'SU-152'),(8,779,'M2A1, 105 mm'),(445,779,'M2, 90 mm'),(663,779,'M1, 240 mm'))]
cv2.imwrite(D+'new_guns_and_tanks.jpg',np.vstack([np.hstack(L[i:i+4]) for i in(0,4,8)]),[1,88])
