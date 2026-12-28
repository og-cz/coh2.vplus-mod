_f=open('/work/asset/last.py').read(); exec(_f[:_f.index("if __name__=='__main__':")])
for k,v in KE.items(): cv2.imwrite('/tmp/kepi_%s.png'%k,v[3])
D='/work/coh2.vplus-mod/tools/uniform_icons/'
G_={'o':(40,62,42),'k':(62,58,54),'b':(40,34,96),'sa':(36,58,92),'w':(120,96,70),'gr':(62,92,66)}
IC3={63:'o',55:'o',58:'o',60:'o',102:'o',65:'o',51:'o',50:'o',48:'o',59:'o',100:'o',79:'gr',42:'gr',32:'k',85:'k',1:'sa',18:'b',14:'sa',23:'b',31:'b',99:'k',97:'b',20:'w'}
HR_=('09','gold'),('05','blond'),('01','gold'); r=[]
for i,(m,bk) in enumerate(IC3.items()):
    h,c=HR_[i%3]; P=P_(T[m][0],T[m][1],h,c); H=W=256; a=render(P,16,H,W,1.50,2.05,bg=70).astype(np.float32); z=render(P,16,H,W,1.50,2.05,bg=71).astype(np.float32); on=(np.abs(z-a).max(2)<.5).astype(np.float32); on=cv2.GaussianBlur(cv2.erode(on,np.ones((3,3))),(0,0),.8)[...,None]
    bg=np.ones((H,W,3),np.float32)*np.array(G_[bk],np.float32)*np.linspace(1.35,.6,H)[:,None,None]; bg*=1-.45*cv2.GaussianBlur(on[...,0],(0,0),7.7)[...,None]; im=cv2.resize(bg*(1-on)+np.clip(a*1.08,0,255)*on,(64,64),interpolation=cv2.INTER_AREA); im=np.clip(cv2.addWeighted(im,1.45,cv2.GaussianBlur(im,(0,0),1.),-.45,0),0,255); im[[0,1,-1,-2]]=(24,24,26); im[:,[0,1,-1,-2]]=(24,24,26); im=im.astype(np.uint8); cv2.imwrite(D+'u%d.png'%m,im); r.append(cv2.resize(im,None,fx=3,fy=3,interpolation=cv2.INTER_NEAREST))
r.append(np.zeros_like(r[0])); cv2.imwrite('/tmp/icons3.png',np.vstack([np.hstack(r[j:j+8]) for j in range(0,24,8)]))
