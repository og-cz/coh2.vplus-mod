"""the game's head with the game's own eyes (for pictures)"""
import sys; sys.path.insert(0,'/work/asset'); from rgmio import *; import anym,glob,cv2,numpy as np
HP_=glob.glob('/tmp/bh/**/basehead.rgm',recursive=True)[0]; B_=open(HP_,'rb').read(); HK={'01':8,'07':2,'09':3,'10':14,'11':4,'12':9,'13':0}; _m={}
E_=anym.tex('/tmp/eye/eyes_dif.rgt')[...,:3].astype(np.uint8)
def geo(n):
    if n not in _m:
        r=Rgm(B_,HK[n]); T=r.tri(r.g[0][0]); T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]; _m[n]=(r.pos().astype(np.float32),r.uv(),T)
    return _m[n]
def eyes(which='00'):
    k='e'+which
    if k not in _m:
        r=Rgm(B_,13); T=np.vstack([r.tri('GEO_base_%sEye_%s'%(s,which)) for s in('Left','Right')]); T=T[(T[:,0]!=T[:,1])&(T[:,1]!=T[:,2])&(T[:,0]!=T[:,2])]; _m[k]=(r.pos().astype(np.float32),r.uv(),T,E_)
    return _m[k]
def head(n,c,which='00'):
    import variants as V; return [(*geo(n),np.ascontiguousarray(V.headtex(n,c)))]+[eyes(which)]
if __name__=='__main__':
    from rend import render; r=[]
    cv2.imwrite('/tmp/e.png',E_)
    for w in('00','01','10','11','20','30'): r.append(render(head('01','blond',w),-10,420,300,1.6,2.0,bg=70))
    q=[render(head(n,'blond'),a,420,300,1.6,2.0,bg=70) for n,a in (('07',-10),('09',-10),('10',-10),('11',-10),('01',90),('01',180))]; cv2.imwrite('/tmp/c.png',np.vstack([np.hstack(r),np.hstack(q)])); print(E_.shape)
    cv2.imwrite('/tmp/c3.png',np.hstack([cv2.resize(anym.tex(glob.glob('/tmp/bh/**/base_head_%s_dif.rgt'%n,recursive=True)[0])[...,:3],(500,400)) for n in ('01','09','07','11')]))
