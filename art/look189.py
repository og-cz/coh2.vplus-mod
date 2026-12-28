import sys; sys.path[:0]=['/work/asset','/work']
import army184 as A,view184 as V,pickle,cv2,numpy as np
from multiprocessing import Pool
SKN=A.SKN; F0=pickle.load(open('/tmp/p184/files.pkl','rb'))[0]
def go(items,out,cols):
    J=[]
    for n,kind,c,l in items:
        if n in A.VEH: J.append(('pv_%s_okw'%n,A.VEH[n][0]+n+'/'+n,n,kind,'okw',c,0,False))
        else: J.append(('pg_%s_okw'%n,A.GUN[n][0],n,kind,'okw',c,0,True))
    with Pool(2) as p: R=p.map(A.job,J,chunksize=1)
    T=[]
    for j,(q,o),(n,_,_,l) in zip(J,R,items):
        mk='mv_%s_okw'%n if n in A.VEH else None; A.READY.clear(); A.READY[q]=o; A.files.clear(); A.model(j[1],q,['..\\\\%s\\\\%s'%(mk,mk)] if mk else []); F=dict(F0); F.update(A.files); V.TC.clear(); L=V.tri(F,q)+(V.tri(F,mk) if mk else [])
        im=V.draw(L,W=640,H=420,yaw=130,pitch=17); cv2.rectangle(im,(0,0),(640,24),(40,40,40),-1); cv2.putText(im,l,(6,17),0,.52,(255,255,255),1,cv2.LINE_AA); T.append(im)
    cv2.imwrite(out,np.vstack([np.hstack(T[i:i+cols]) for i in range(0,len(T),cols)]),[1,90])
if __name__=='__main__':
    go([('elefant','faded','worn','Elefant light gray - level 3'),('elefant','faded','w4','Elefant - new 4 (slight)'),('elefant','faded','w5','Elefant - new 5 (a bit more)'),
        ('tiger','wgrey','worn','Tiger dark - level 3'),('tiger','wgrey','w4','Tiger - new 4 (slight)'),('tiger','wgrey','w5','Tiger - new 5 (a bit more)')],'/tmp/l1.jpg',3)
    go([('puma_sdkfz_234','cool15','worn','Puma new cool gray'),('jagdpanzer_iv_sdkfz_162','cool15','worn','Jagdpanzer IV new cool gray'),('panzer_ii_luchs_sdkfz_123','cool15','worn','Luchs new cool gray'),
        ('puma_sdkfz_234','cool','worn','Puma old cool gray'),('puma_sdkfz_234','faded','worn','Puma light gray'),('panther_ausf_g','medium','worn','Panther medium - level 3')],'/tmp/l2.jpg',3)
