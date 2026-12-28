import army184 as A,view184 as V,pickle,cv2,numpy as np
from multiprocessing import Pool
SKN=A.SKN; F0=pickle.load(open('/tmp/p184/files.pkl','rb'))[0]; T=[]
G=[('pak40','Pak 40'),('leig18','Infantry gun'),('flak38','Flak 38'),('lefh18','leFH 18')]; SKN.P.V['gunmetal']=((27.,28.,30.),)+tuple(SKN.P.V['kub'][1:]); K=[('kub','Kubelwagen dark'),('gunmetal','black like MP 40')]
J=[('pg_%s_okw'%n,A.GUN[n][0],n,k,'okw',SKN.T[n][3],0,True) for k,_ in K for n,_ in G]
with Pool(2) as p: R=p.map(A.job,J,chunksize=1)
for j,(q,o) in zip(J,R):
    A.READY.clear(); A.READY[q]=o; A.files.clear(); A.model(j[1],q,[]); F=dict(F0); F.update(A.files); V.TC.clear(); im=V.draw(V.tri(F,q),W=520,H=360,yaw=140,pitch=22)
    cv2.rectangle(im,(0,0),(520,24),(40,40,40),-1); cv2.putText(im,dict(G)[j[2]]+' - '+dict(K)[j[3]],(6,17),0,.5,(255,255,255),1,cv2.LINE_AA); T.append(im)
cv2.imwrite('/tmp/s.jpg',np.vstack([np.hstack(T[:4]),np.hstack(T[4:])]))
