"""samples of the wear levels: python3 wear188.py out name:colourarmy ... ; levels in LV"""
import sys,pickle,cv2,numpy as np,re; import army184 as A,view184 as V
SKN=A.SKN; LV=(('worn','level 3 (same as now)'),('w4','level 4'),('w5','level 5'))
def one(n,arm,cond):
    i=0 if arm=='okw' else 1; r=list(SKN.T[n]); r[3+i]=cond; g=A.VEH[n][0]; return ('pv_%s_%s'%(n,arm),g+n+'/'+n,n,r[i],arm,cond,r[2] if i else 0,False)
def go(items,out,lv=LV,**kw):
    from multiprocessing import Pool
    J=[(one(n,a,c),n,a,l) for n,a,_ in items for c,l in lv]; F0=pickle.load(open('/tmp/p184/files.pkl','rb'))[0]
    with Pool(2) as p: R=p.map(A.job,[j[0] for j in J],chunksize=1)
    import copy; T=[]
    ROOT=A.ROOT
    for (j,n,a,l),(q,o) in zip(J,R):
        v=j[1]; A.READY.clear(); A.READY[q]=o; A.files.clear(); A.model(v,q,['..\\mv_%s_%s\\mv_%s_%s'%(n,a,n,a)]); F=dict(F0); F.update(A.files); V.TC.clear()
        L=[]
        for x in(q,'mv_%s_%s'%(n,a)): L+=V.tri(F,x)
        im=V.draw(L,**kw); cv2.rectangle(im,(0,0),(im.shape[1],26),(40,40,40),-1); cv2.putText(im,dict((x[0],x[2]) for x in items)[n]+' - '+l,(8,18),0,.52,(255,255,255),1,cv2.LINE_AA); T.append(im)
    k=len(lv); cv2.imwrite(out,np.vstack([np.hstack(T[x:x+k]) for x in range(0,len(T),k)]),[1,90])
if __name__=='__main__':
    c,a=__import__('decals186').make('ost'); cv2.imwrite('/tmp/p184/m_ost.png',np.dstack([c,a])); c,a=__import__('decals186').make('okw'); cv2.imwrite('/tmp/p184/m_okw.png',np.dstack([c,a]))
    I=[x.split(':') for x in sys.argv[2:]]; go([(n,a,l.replace('_',' ')) for n,a,l in I],sys.argv[1],W=700,H=430,yaw=125,pitch=12)
