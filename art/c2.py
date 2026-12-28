exec(open('/work/asset/anym.py').read()); from rend import render; import glob,os
C='/work/asset/coats/'; r=[]
for s in 'volksgrenadier panzerfusilier panzer_grenadier pioneer wehrmacht hmg mortar ostruppen'.split():
    P,M=load(C+s+'/'+s+'.rgm'); L=[]; print('\n##',s,M)
    for n,g,pos,uv,st,el in P:
        print(' ',n,st,len(pos),[(a,len(i)) for a,i in g if 'LOD' not in a.upper() or 'LOD0' in a.upper()])
        f=C+s+'/'+M.get(n,'x')+'.rgt'; T=[i for a,i in g if 'LOD' not in a.upper() or 'LOD0' in a.upper()]
        if os.path.exists(f) and T: L.append((pos,uv,np.vstack(T),tex(f)))
    im=np.vstack([render(L,0,640,400),render(L,150,640,400)]) if L else np.zeros((1280,400,3),np.uint8); cv2.putText(im,s,(8,24),0,.7,(255,255,255),2); r.append(im)
cv2.imwrite('/tmp/c.png',np.vstack([np.hstack(r[:4]),np.hstack(r[4:])]))
