import cv2,numpy as np
base0=cv2.imread('/work/asset/ss_officer_dif.png'); b=base0.astype(np.float32)
# 1) chevron on the sleeve -> plain cloth from the same sleeve, beside it
x0,y0,x1,y1=750,860,818,932; m=np.zeros((1024,1024),np.float32); m[y0:y1,x0:x1]=1; m=cv2.GaussianBlur(m,(0,0),2.5)[...,None]
src=b[y0-6-(y1-y0)+8:y1-6-(y1-y0)+8+0,x0+34:x1+34] ; pad=b.copy(); dy,dx=-60,62
sh=np.roll(np.roll(b,-dy,0),-dx,1); b=b*(1-m)+sh*m
# 2) the SS runes: the game mirrors this part of the texture, so they are drawn mirrored here
c=np.array([152.3,843.0]); a=np.radians(-51.5); u=np.array([np.cos(a),np.sin(a)]); w=np.array([-u[1],u[0]])
yy,xx=np.mgrid[:1024,:1024].astype(np.float32); px,py=xx-c[0],yy-c[1]; l=px*u[0]+py*u[1]; k=px*w[0]+py*w[1]
sx=(c[0]+l*u[0]-k*w[0]).astype(np.float32); sy=(c[1]+l*u[1]-k*w[1]).astype(np.float32); fl=cv2.remap(b.astype(np.float32),sx,sy,cv2.INTER_CUBIC)
M=np.clip(1.5-np.maximum(np.abs(l)/17.5,np.abs(k)/9.2)*1.0,0,1); M=((np.abs(l)<17.5)&(np.abs(k)<9.2)).astype(np.float32); M=cv2.GaussianBlur(M,(0,0),.7)[...,None]
b=b*(1-M)+fl*M
cv2.imwrite('/tmp/base1.png',np.clip(b,0,255).astype(np.uint8))
