"""1.8.42: flak position: only the meshes of the gun are painted. Sandbags, crates, boxes, cans and everything else keep the pixels of the game's own sheet. Run after army184.py."""
import sys,pickle,re,numpy as np,cv2; sys.path[:0]=['/home/claude/asset','/home/claude']
import army184 as A
FP='/tmp/p184/files.pkl'; F,t=pickle.load(open(FP,'rb')); SRC='west_german/structures/flak_gun_emplacement/flak_gun_emplacement'; GUN='geo_maingun_barrel geo_maingun_clip geo_shield_vertical geo_turret_horizontal geo_flakgun_base'.split()
O,_=A.tris(A.GUN['flak38'][0]); src='/tmp/src184/art/armies/west_german/structures/flak_gun_emplacement/flak_gun_emplacement_dif.rgt'; im0=A.PT.load(src); H,W=im0.shape[:2]
def mask(names,grow):
    m=np.zeros((H,W),np.uint8)
    for o in O:
        if o[0] in names:
            for q in np.round(o[3]*[W,H]*16).astype(np.int32): cv2.fillConvexPoly(m,q,255,cv2.LINE_8,4)
    return cv2.dilate(m,np.ones((grow,grow),np.uint8))
gun=mask(GUN,7); props=mask([o[0] for o in O if not o[0].startswith('geo_')],1); base=mask(['geo_flakgun_base'],7); both=(gun>0)&(props>0); print('gun %.3f props %.3f shared %.4f'%((gun>0).mean(),(props>0).mean(),both.mean()))
gun[(props>0)&(mask(GUN,1)==0)]=0; g=cv2.GaussianBlur(gun.astype(np.float32)/255,(0,0),1.)[...,None]
for a in('okw','ost'):
    k=A.ROOT+'pg_flak38_%s/pg_flak38_%s_dif.rgt'%(a,a); open('/tmp/_f.rgt','wb').write(F[k]); im=A.PT.load('/tmp/_f.rgt')[...,:3].astype(np.float32)
    top=(mask(['geo_shield_vertical'],1)>0); c=np.median(im[top],0); c/=c.mean()                      # the mounting is gun metal too: same colour as the shield, some earth stays
    y=im.mean(2,keepdims=True); b=cv2.GaussianBlur(base.astype(np.float32)/255,(0,0),1.)[...,None]*.8; im=im*(1-b)+np.clip(y*c*1.1,0,255)*b
    out=(im*g+im0[...,:3].astype(np.float32)*(1-g)).clip(0,255).astype(np.uint8); A.tex.write(np.ascontiguousarray(out),src,'/tmp/_a.rgt','tool:'+A.W(k[:-4])+'.tga'); F[k]=open('/tmp/_a.rgt','rb').read(); cv2.imwrite('/tmp/v42/fl_%s.jpg'%a,cv2.resize(out,(800,800)))
pickle.dump((F,t),open(FP,'wb')); print('flak position written')
