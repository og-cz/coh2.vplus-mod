"""CoH2 .rgt texture (BC1/BC3) -> full-size BGR image"""
import struct,zlib,sys,numpy as np,cv2
def mips(p):
    d=open(p,'rb').read(); j=d.find(b'DATATMAN'); n=struct.unpack_from('<I',d,j+28)[0]; pr=[struct.unpack_from('<2I',d,j+32+8*i) for i in range(n)]
    k=d.find(b'DATATDAT'); o=k+28; out=[]
    for u,c in pr:
        r=d[o:o+c]; o+=c
        if u!=c: r=zlib.decompress(r)
        m,w,h,s=struct.unpack_from('<4I',r,0); out.append((w,h,r[16:16+s]))
    f=d.find(b'DATATFMT'); return out,struct.unpack_from('<6I',d,f+28)
def decode(w,h,b):
    nb=(w//4)*(h//4); bs=len(b)//nb; a=np.frombuffer(b,np.uint8).reshape(nb,bs)[:,bs-8:]
    c0=a[:,0].astype(int)|a[:,1].astype(int)<<8; c1=a[:,2].astype(int)|a[:,3].astype(int)<<8
    def c(v): return np.stack([(v>>11&31)*255/31,(v>>5&63)*255/63,(v&31)*255/31],-1)
    A,B=c(c0),c(c1); four=((c0>c1)|(bs==16))[:,None]
    pal=np.stack([A,B,np.where(four,(2*A+B)/3,(A+B)/2),np.where(four,(A+2*B)/3,0)],1)
    ix=a[:,4].astype(np.uint32)|a[:,5].astype(np.uint32)<<8|a[:,6].astype(np.uint32)<<16|a[:,7].astype(np.uint32)<<24
    sel=np.stack([(ix>>(2*t))&3 for t in range(16)],1)
    px=pal[np.arange(nb)[:,None],sel].reshape(h//4,w//4,4,4,3).transpose(0,2,1,3,4).reshape(h,w,3)
    return np.round(px).astype(np.uint8)[:,:,::-1],bs
if __name__=='__main__':
    m,f=mips(sys.argv[1]); w,h,b=max(m,key=lambda x:x[0]); im,bs=decode(w,h,b); print(w,h,'block bytes',bs,'fmt',f,'mips',len(m)); cv2.imwrite(sys.argv[2],im)
