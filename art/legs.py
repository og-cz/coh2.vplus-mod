import anym as _an
LEGS={'hmg':('hmg/hmg.rgm','hmg','body','hmg/hmg_dif.rgt'),'volks':('volksgrenadier/volksgrenadier.rgm','Uniform','GEO_uniform','volksgrenadier/volksgrenadier_dif.rgt'),'pfus':('panzerfusilier/panzerfusilier.rgm','Uniform','GEO_uniform','panzerfusilier/panzerfusilier_body_dif.rgt'),
'pio':('pioneer/pioneer.rgm','pioneer','body','pioneer/pioneer_dif.rgt'),'pg':('panzer_grenadier/panzer_grenadier.rgm','panzer_grenadier','body','panzer_grenadier/panzer_grenadier_dif.rgt'),'gren':('gren/grenadier.rgm','grenadier','body','gren/grenadier_body_dif.rgt'),'wehr':('wehrmacht/wehrmacht.rgm','Body','AX_Wehrmacht_Body01','wehrmacht/wehrmacht_dif.rgt'),'brig':('brig/brigadefuhrer.rgm','Uniform','GEO_uniform','brig/bridgadefuhrer_dif.rgt'),'ost':('ostruppen/ostruppen.rgm','ostruppen_body','body','ostruppen/ostruppen_body_dif.rgt')}
_LG={}
def legmesh(n,cut=.97):
    if n not in _LG:
        f,sel,g,tx=LEGS[n]
        for nm,gs,P,uv,st,el in load(C+f)[0]:
            if nm==sel: ix=dict(gs)[g].astype(int); break
        _LG[n]=(P.copy(),uv.copy(),ix,_an.tex('/work/asset/coats/'+tx))
    P,uv,ix,t=_LG[n]; k=(P[ix][:,:,1].max(1)<cut)&(np.abs(P[ix][:,:,0]).max(1)<.36); return P,uv,ix[k],t
def nolegs():
    use('officer'); ix=G['lod0_body']; c=UV[ix].mean(1)*1024; x,y=c[:,0],c[:,1]
    leg=((y<414)&(x<619))|((x>788)&(y>268)&(y<532))|((x>703)&(x<932)&(y>530)&(y<792))|((x>335)&(x<405)&(y>700)&(y<858))|((x<172)&(y>878)&(y<945)); return ix[~leg]
def legpart(n,col,flat=False,boots=None):
    """the legs of another soldier in one plain color; boots stay (or get their own color)"""
    P,uv,ix,t=legmesh(n); P=P.copy(); y=P[:,1]; k=np.clip((y-.90)/.05,0,1)[:,None]; P[:,[0,2]]=P[:,[0,2]]*(1-.16*k); P[:,1]-= (.012*k)[:,0]
    b={'hmg':.40,'volks':.40,'pio':.17,'gren':.31}[n]; T=t.astype(np.float32); s=T.shape[0]; m=np.zeros(T.shape[:2],np.uint8); m2=m.copy(); c=P[ix][:,:,1].mean(1)
    for f,h in zip(ix,c): cv2.fillPoly(m if h>b else m2,[np.int32(uv[f]*[T.shape[1],s])],1)
    m=cv2.dilate(m,np.ones((5,5),np.uint8))>0; m2=(cv2.dilate(m2,np.ones((3,3),np.uint8))>0)&~m; L=cv2.GaussianBlur(T.mean(2),(0,0),1); r=np.random.RandomState(4).normal(0,1,T.shape[:2]); r=cv2.GaussianBlur(r,(0,0),1.1); r/=r.std()
    g=(1+.07*r) if flat else (L/np.median(L[m])).clip(.72 if n=='volks' else .5,1.6)**.8*(1+.04*r); o=T.copy(); o[m]=(np.array(col,np.float32)*g[...,None])[m]
    if n=='gren': o[m2]=np.array((22,23,24),np.float32)*(L[m2]/np.median(L[m2])).clip(.35,2)[:,None]
    elif boots is None: o[m2]=np.array((17,17,18),np.float32)*(L[m2]/np.median(L[m2])).clip(.35,2)[:,None]
    if boots is not None: o[m2]=(np.array(boots,np.float32)*(L/np.median(L[m2])).clip(.3,2)[...,None])[m2]
    return P,uv,ix,o.clip(0,255).astype(np.uint8)
