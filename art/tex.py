"""image -> CoH2 .rgt (BC1), using an existing .rgt as the template"""
import sys,struct,zlib,numpy as np,cv2; sys.path.insert(0,'/work/asset'); sys.path.insert(0,'/work')
import importlib.util as u; s=u.spec_from_file_location('ck','/work/asset/chunk.py'); ck=u.module_from_spec(s); s.loader.exec_module(ck)
def bc1(img):   # BGR uint8, multiple of 4
    h,w=img.shape[:2]; P=img[:,:,::-1].astype(np.float32).reshape(h//4,4,w//4,4,3).transpose(0,2,1,3,4).reshape(-1,16,3); n=len(P)
    m=P.mean(1,keepdims=True); X=P-m; C=np.einsum('nij,nik->njk',X,X); v=np.ones((n,3),np.float32)
    for _ in range(12): v=np.einsum('njk,nk->nj',C,v); v/=np.linalg.norm(v,axis=1,keepdims=True)+1e-9
    t=np.einsum('nij,nj->ni',X,v); lo,hi=t.min(1),t.max(1); A=m[:,0]+v*hi[:,None]; B=m[:,0]+v*lo[:,None]
    q=lambda c:(np.clip(np.round(c[:,0]*31/255),0,31).astype(int)<<11)|(np.clip(np.round(c[:,1]*63/255),0,63).astype(int)<<5)|np.clip(np.round(c[:,2]*31/255),0,31).astype(int)
    d=lambda c:np.stack([(c>>11&31)*255/31,(c>>5&63)*255/63,(c&31)*255/31],-1).astype(np.float32)
    W=np.array([1,0,2/3,1/3],np.float32); best=None
    for it in range(4):
        a,b=q(A),q(B); sw=a<b; a,b=np.where(sw,b,a),np.where(sw,a,b)
        p=d(a)[:,None]*W[None,:,None]+d(b)[:,None]*(1-W)[None,:,None]; E=((P[:,:,None]-p[:,None])**2).sum(-1); ix=E.argmin(2); eq=a==b; ix[eq]=0; e=np.take_along_axis(E,ix[:,:,None],2).sum((1,2))
        if best is None: best=[a.copy(),b.copy(),ix.copy(),e.copy()]
        else:
            g=e<best[3]; 
            for j,x in enumerate((a,b,ix,e)): best[j][g]=x[g]
        w=W[ix]; aa=(w*w).sum(1); bb=((1-w)**2).sum(1); ab=(w*(1-w)).sum(1); ax=(w[:,:,None]*P).sum(1); bx=((1-w)[:,:,None]*P).sum(1); D=aa*bb-ab*ab; ok=D>1e-4; D=np.where(ok,D,1)
        A=np.where(ok[:,None],(ax*bb[:,None]-bx*ab[:,None])/D[:,None],A); B=np.where(ok[:,None],(bx*aa[:,None]-ax*ab[:,None])/D[:,None],B)
    a,b,ix,_=best; o=np.zeros((n,8),np.uint8); o[:,0]=a&255;o[:,1]=a>>8;o[:,2]=b&255;o[:,3]=b>>8
    bits=(ix.astype(np.uint32)<<(2*np.arange(16,dtype=np.uint32))).sum(1).astype(np.uint32)
    for j in range(4): o[:,4+j]=bits>>(8*j)&255
    return o.tobytes()
def write(img,tpl,out,label):
    d=open(tpl,'rb').read(); L=ck.parse(d); txtr=next(c for c in next(c for c in L if c[1]==b'TSET')[5] if c[1]==b'TXTR'); txtr[3]=label.encode()+b'\0'
    dx=txtr[5][0][5]; g=lambda t:next(c for c in dx if c[1]==t); W,H=struct.unpack_from('<2I',g(b'TFMT')[5]); assert img.shape[:2]==(H,W)
    ms=[]; im=img; lv=0
    while True:
        h,w=im.shape[:2]; p=im if min(h,w)>=4 else cv2.copyMakeBorder(im,0,4-h,0,4-w,cv2.BORDER_REPLICATE); b=bc1(p); ms.append(struct.pack('<4I',lv,w,h,len(b))+b)
        if w==1 and h==1: break
        im=cv2.resize(im,(max(1,w//2),max(1,h//2)),interpolation=cv2.INTER_AREA); lv+=1
    ms=ms[::-1]; tm=struct.pack('<I',len(ms)); td=b''
    for r in ms:
        z=zlib.compress(r,9); 
        if len(z)>=len(r): z=r
        tm+=struct.pack('<2I',len(r),len(z)); td+=z
    g(b'TMAN')[5]=tm; g(b'TDAT')[5]=td; open(out,'wb').write(d[:36]+ck.ser(L))
