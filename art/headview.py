exec(open('/work/asset/render.py').read())
import sys,struct; sys.path[:0]=['/work','/work/asset']; import rgt,mkasset as mk
bpos,bUV,bF=pos.copy(),UV.copy(),np.vstack([G['lod0_body'],G['lod0_accessory_01']])
def heads():
    o={}; L=mk.ck.parse(open('/work/asset/head/basehead.rgm','rb').read())
    def f(X):
        for e in X:
            if e[1]==b'MRGM':
                d=e[5][0][5]; n=e[3].decode().split(',')[1].strip('\0]'); 
                if not n.startswith('base_head'): continue
                c=struct.unpack_from('<I',d,5)[0]; ix=np.frombuffer(d,'<u2',c,9).reshape(-1,3); z=9+2*c; l=struct.unpack_from('<I',d,z+13)[0]; q=z+17+l; ne=struct.unpack_from('<I',d,q)[0]; el=struct.unpack_from('<%dI'%(3*ne),d,q+4); nv,st=struct.unpack_from('<2I',d,q+4+12*ne); V=np.frombuffer(d,np.uint8,nv*st,q+12+12*ne).reshape(nv,st); o[n]=(ix,V,el)
            elif e[0]==b'FOLD': f(e[5])
    f(L); return o
HD=heads()
def huv(V):
    B=V[:,-4:].astype(float); return np.stack([B[:,2]/256+(B[:,3]%32)/8192,B[:,1]/256+(B[:,0]%32)/8192],1)
def tex(n): m,_=rgt.mips('/work/asset/head/%s_dif.rgt'%n); return rgt.decode(*max(m,key=lambda x:x[0]))[0]
def withhead(body,n,ang,*a,**k):
    global pos,UV,F
    ix,V,_=HD[n]; t=tex(n); s=1024; T=np.hstack([body,cv2.resize(t,(s,s))]); 
    pos=np.vstack([bpos,V[:,:12].copy().view('<f4')]).astype(np.float32); u=huv(V); UV=np.vstack([bUV*[.5,1],np.stack([.5+u[:,0]/2,u[:,1]],1)]); F=np.vstack([bF,ix.astype(int)+len(bpos)]); return view(T,ang,*a,**k)
