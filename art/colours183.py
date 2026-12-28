"""Plain faction paint for Ironside guns that come in camouflage. Each copy = his model with only the paint texture swapped (same-length path, so nothing else in the file moves)."""
import sys,os,cv2,numpy as np; sys.path[:0]=['/work/asset','/work']; import tex,rgt
SRC='/work/iron/mdl/data/art/armies/7af1b8de406c4148acf2d83ba9781ffa/'; IR='7af1b8de406c4148acf2d83ba9781ffa'; ME='7e3d90b4c15a4f86a2d85b0f9c61e7d3'
GELB=(107,89,58); GRAU=(57,61,65); BO=(74,77,55)      # RGB: the game's own Panther sand; dark grey; the game's own ISU-152 green
J=[('de_pak38','ge_pak38',GELB),('de_pak38','gr_pak38',GRAU),('de_mg08','ge_mg08',GELB),('de_mg08','gr_mg08',GRAU),('flak_88','gelb_88',GELB),('flak_88','grau_88',GRAU),('de_sfh18','ge_sfh18',GELB),('de_sfh18','gr_sfh18',GRAU),('sov_zis2','vps_zis2',BO),('sov_m30','vps_m30',BO)]
import anym
def keep(model,tex_,H,W):
    """leaves, sandbags, shells and cases keep their own colour: their place on the paint sheet comes from the model itself"""
    P,mats=anym.load(SRC+model+'/'+model+'.rgm'); M=np.zeros((H,W),np.uint8)
    for n,g,p,uv,st,el in P:
        if mats.get(n,'').lower()!=tex_: continue
        for a,b in g:
            if not any(x in a.lower() for x in ('branch','sandbag','_case','_live','_round','shell')): continue
            for t in np.asarray(b).reshape(-1,3).astype(int):
                u=uv[t].astype(float); u=u-np.floor(u.mean(0)); cv2.fillPoly(M,[np.round(u*[W,H]*16).astype(np.int32)],255,cv2.LINE_8,4)
    return cv2.dilate(M,np.ones((3,3),np.uint8))>0
def paint(name,rgb):
    im=rgt.decode(*max(rgt.mips(SRC+name.replace('_kit_dif','').replace('_dif','')+'/'+name+'.rgt')[0],key=lambda x:x[0]))[0]; H,W=im.shape[:2]; f=im.astype(np.float32)[...,::-1]
    Y=f@np.float32([.299,.587,.114]); s=cv2.GaussianBlur(f,(0,0),max(1.2,W/1024)); Ys=s@np.float32([.299,.587,.114])+1e-3; r,g,b=(s[...,i]/Ys for i in range(3))
    sat=np.maximum(np.maximum(r,g),b)-np.minimum(np.minimum(r,g),b); sov=name.startswith('sov')
    green=(g-r)*1.0; warm=(r-g); K=[]
    if sov: # green base; only the brown/tan blotches of the same brightness are camouflage; wood and brass are warmer
        wt=np.clip((sat-.06)/.10,0,1)*np.clip((.52-warm*1.6-np.clip(sat-.75,0,1)*4)/.12,0,1)*np.clip((.95-sat)/.15,0,1)
    else: wt=np.clip((sat-.13)/.10,0,1)*np.clip((1.35-sat)/.2,0,1)
    cls=[np.exp(-((r-g-c)/.09)**2) for c in ((-.12,.02,.14) if sov else (-.08,.13,.32))]; S=sum(cls)+1e-6; ref=[]
    for c in cls:
        m=(c/S>.6)&(wt>.6)&(Ys>28); ref.append(np.percentile(Ys[m],62) if m.sum()>500 else None)
    top=max((x for x in ref if x),default=80); ref=[x or top for x in ref]
    local=sum(c*q for c,q in zip(cls,ref))/S; tone=Y/local                               # 1 = clean paint of that patch
    low=cv2.GaussianBlur(np.clip(tone,.3,1.8),(0,0),W/110); tone=tone/np.clip(low,.75,1.5)**.55
    wt[keep(name.replace('_kit_dif','').replace('_dif',''),name,H,W)]=0
    wt=cv2.GaussianBlur(wt,(0,0),max(.8,W/2048)); T=np.float32(rgb); Ty=float(T@np.float32([.299,.587,.114]))
    chro=(f/(Y[...,None]+1e-3)-s/Ys[...,None]); out=T*np.clip(tone,0,2.3)[...,None]+chro*0.5*Ty*np.clip(tone,0,1.5)[...,None]
    warmth=np.clip(1-tone,0,.6)[...,None]*np.float32([5,2,-3]); out+=warmth                          # a little dust in the shadows
    hi=np.clip((Y-1.55*local)/20,0,1)*np.clip((.30-sat)/.15,0,1); wt=wt*(1-hi)                    # white stencils stay white
    o=f*(1-wt[...,None])+out*wt[...,None]; return np.clip(o,0,255).astype(np.uint8)[...,::-1]
def build():
    F={}; seen={}
    for old,new,rgb in J:
        assert len(old)==len(new); D='art/armies/%s/%s/'%(ME,new)
        dif=[old+'_dif']+([old+'_kit_dif'] if old=='de_sfh18' or old=='sov_m30' else [])
        for e in ('rgm','rgo','rga'):
            p=SRC+old+'/'+old+'.'+e
            if not os.path.exists(p): continue
            b=open(p,'rb').read(); n=0
            for t in dif:
                a=('art\\armies\\%s\\%s\\%s'%(IR,old,t)).encode(); c=('art\\armies\\%s\\%s\\%s'%(ME,new,t.replace(old,new))).encode(); n+=b.count(a); b=b.replace(a,c)
            x=('data\\art\\armies\\%s\\%s\\%s'%(IR,old,old)).encode(); y=('data\\art\\armies\\%s\\%s\\%s'%(ME,new,new)).encode(); b=b.replace(x,y); F[D+new+'.'+e]=b
            if e=='rgm': assert n>=2*len(dif),(old,n)
        for t in dif:
            im=paint(t,rgb); o='/tmp/col/%s.rgt'%t.replace(old,new); tex.write(im,SRC+old+'/'+t+'.rgt',o,'art\\armies\\%s\\%s\\%s'%(ME,new,t.replace(old,new))); F[D+t.replace(old,new)+'.rgt']=open(o,'rb').read(); cv2.imwrite(o[:-3]+'png',im)
        print(old,'->',new,len(b))
    return F
if __name__=='__main__':
    import pickle; F=build(); pickle.dump(F,open('/tmp/col/files.pkl','wb')); print(len(F),sum(map(len,F.values())))
