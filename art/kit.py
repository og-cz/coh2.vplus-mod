exec(open('/work/asset/proj.py').read()); exec(open('/work/asset/anym.py').read()); from rend import render
C='/work/asset/coats/'; OFF=(pos.copy(),UV.copy(),dict(G))
def use(m):
    global pos,UV,G
    if m=='officer': pos,UV,G=OFF[0].copy(),OFF[1].copy(),dict(OFF[2]); return
    p,sel={'coat':('offw/officer.rgm','officer'),'hmg':('hmg/hmg.rgm','hmg')}[m]
    for n,g,P,uv,st,el in load(C+p)[0]:
        if n==sel: pos,UV,G=P.copy(),uv.copy(),{a:i.astype(int) for a,i in g}
def flip():
    global pos; pos=pos*np.array([-1,1,-1],np.float32)
def grid(t,tris,x0,x1,y0,y1,K):
    f=Front(t,tris,x0,x1,y0,y1,K); im=np.clip(f.c*2.2,0,255).astype(np.uint8)
    for i in np.arange(np.ceil(x0*50)/50,x1,.02): x=int((i-x0)*K); cv2.line(im,(x,0),(x,8 if round(i*50)%5 else 22),(0,255,255),1); (round(i*50)%5==0) and cv2.putText(im,'%.2f'%i,(x+2,20),0,.4,(0,255,255),1)
    for i in np.arange(np.ceil(y0*50)/50,y1,.02): y=int((y1-i)*K); cv2.line(im,(0,y),(8 if round(i*50)%5 else 22,y),(0,255,255),1); (round(i*50)%5==0) and cv2.putText(im,'%.2f'%i,(24,y+4),0,.4,(0,255,255),1)
    return im
