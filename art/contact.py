exec(open('/work/asset/anym.py').read()); from rend import render
C='/work/asset/coats/'; r=[]
for lab,p,ts,sk in (('OKW brigadefuhrer','brig/brigadefuhrer.rgm',{'Uniform':'brig/bridgadefuhrer_dif.rgt'},''),('OKW brigadefuhrer WINTER','brigw/brigadefuhrer.rgm',{'Uniform':'brigw/bridgadefuhrer_dif.rgt'},''),('Ostheer officer WINTER','offw/officer.rgm',{'officer':'offw/officer_dif.rgt'},'lod1 lod2'),('Osttruppen WINTER','ostw/ostruppen_winter.rgm',{'15 - Default':'ostw/ostruppen_winter_body_dif.rgt'},''),('Grenadier','gren/grenadier.rgm',{'grenadier':'gren/grenadier_body_dif.rgt','grenadier_accessory':'grenw/grenadier_dif.rgt','grenadier_hat':'gren/grenadier_hat_dif.rgt'},'LOD'),('Grenadier WINTER','grenw/grenadier.rgm',{'grenadier':'grenw/grenadier_dif.rgt'},'LOD')):
    P,_=load(C+p); L=[]
    for n,g,pos,uv,st,el in P:
        if n in ts:
            t=tex(C+ts[n]); print(lab,n,t.shape); cv2.imwrite('/tmp/t_%s_%s.png'%(p.split('/')[0],n[:4].strip()),t); L.append((pos,uv,np.vstack([i for a,i in g if not any(a.startswith(q) for q in sk.split())]),t))
    im=np.vstack([render(L,0,640,400),render(L,150,640,400)]); cv2.putText(im,lab,(8,24),0,.7,(255,255,255),2); r.append(im)
cv2.imwrite('/tmp/c.png',np.hstack(r))
