import sys; sys.path[:0]=['/work/asset','/work']
import army184 as A,view184 as V,pickle,cv2,numpy as np
from multiprocessing import Pool
SKN=A.SKN; F0=pickle.load(open('/tmp/p184/files.pkl','rb'))[0]
G=[('flak38','Flak 38'),('pak40','Pak 40'),('pak43','Pak 43'),('pak36','Pak 36'),('leig18','leIG 18'),('rak43','Raketenwerfer 43'),('lefh18','leFH 18'),('m120','12 cm mortar')]
def job(x):
    j,b=x; SKN.OSTBLACK=b; return A.job(j)
def go(kind,arm,b,label,out):
    i=0 if arm=='okw' else 1; J=[(('pg_%s_%s'%(n,arm),A.GUN[n][0],n,kind or SKN.T[n][i],arm,'used',0,True),b) for n,_ in G]
    with Pool(2) as p: R=p.map(job,J,chunksize=1)
    T=[]
    for (j,_),(q,o),(n,l) in zip(J,R,G):
        A.READY.clear(); A.READY[q]=o; A.files.clear(); A.model(j[1],q,[]); F=dict(F0); F.update(A.files); V.TC.clear()
        L=V.tri(F,q); im=V.draw(L,W=520,H=360,yaw=145,pitch=20); cv2.rectangle(im,(0,0),(520,24),(40,40,40),-1); cv2.putText(im,l+' - '+label,(6,17),0,.5,(255,255,255),1,cv2.LINE_AA); T.append(im)
    cv2.imwrite(out,np.vstack([np.hstack(T[:4]),np.hstack(T[4:])]),[1,90])
if __name__=='__main__':
    go('steel','okw',False,'OKW new','/tmp/g_okw.jpg')
    go(None,'ost',False,'Ostheer now','/tmp/g_ost.jpg'); go(None,'ost',True,'Ostheer with black metal','/tmp/g_ost2.jpg')
