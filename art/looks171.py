"""26 Dec: Knight's Cross men in closed black tunics with grey breeches, SS command (binocular officer, long coat with white straps, two honour guards), SS officer in a camouflage jacket"""
import cv2,numpy as np,json,figures as F_
from figures import *
A='/work/asset/'; Fi=lambda n:cv2.imread(A+'final_%s.png'%n).astype(np.float32); yy,xx=np.mgrid[:1024,:1024]
def save(n,t): cv2.imwrite(A+'final_%s.png'%n,t.clip(0,255).astype(np.uint8))
def hsv(t): return cv2.cvtColor(t.clip(0,255).astype(np.uint8),cv2.COLOR_BGR2HSV).astype(int)
soft=lambda m,s=.7:cv2.GaussianBlur(m.astype(np.float32),(0,0),s)[...,None]
LEG=(yy<412)&(xx<618); HAT=(yy>858)&(xx<655); SLV=(xx>=655)&(yy>775)
def green(t): h=hsv(t); return (h[...,0]>36)&(h[...,0]<102)&(h[...,1]>16)&~HAT
def tint(t,m,col,p=.9): L=t.mean(2); g=(L/np.median(L[m])).clip(.4,1.9)[...,None]**p; k=soft(m); return t*(1-k)+np.array(col,np.float32)*g*k
def black_closed(pants=None):
    t=Fi('t42'); t=tint(t,green(t)|LEG,(27,26,26)); s=Fi('t18x'); t[HAT]=s[HAT]
    if pants is not None: p=Fi('t48b'); L=p.mean(2); t[LEG]=(np.array(pants,np.float32)*(L/np.median(L[LEG]))[...,None])[LEG]
    return t
def armband_on(t): s=Fi('t18x'); m=soft(SLV); return t*(1-m)+s*m
def white_belt(t,y0=562,y1=599,keep=(158,220)):
    m=(yy>y0)&(yy<y1)&(xx<706)&~((xx>keep[0])&(xx<keep[1])); L=t.mean(2); g=(L/np.median(L[m])).clip(.75,1.2)[...,None]; k=soft(m,.6); return t*(1-k)+np.array((186,194,196),np.float32)*g*k
WH=(186,194,196)
def ln(f,pts,w,col): f.line(pts,w+.005,(14,14,15)); f.line(pts,w,np.array(col,float)); f.line([(x+w*.3,y) for x,y in pts],.002,np.array(col,float)*.78)
def rect(f,a,b,c,d,col): f.put(f.mask([(a,b),(c,b),(c,d),(a,d)]),np.array(col,float))
def straps(t,kind,pouches=False,low=1.285):
    f=F_.front(kind,t)
    for s in (-1,1): ln(f,[(s*.098,1.72),(s*.094,1.62),(s*.083,1.44),(s*.076,low)],.024,WH); rect(f,s*.088-.012,1.500,s*.088+.012,1.524,(120,126,130)); rect(f,s*.088-.007,1.505,s*.088+.007,1.519,(150,156,158))
    if pouches:
        for s in (-1,1):
            for i in range(3): x=s*(.070+.037*i); rect(f,x-.0185,1.165,x+.0185,1.330,(6,6,6)); rect(f,x-.0165,1.168,x+.0165,1.327,(26,26,26)); rect(f,x-.0165,1.268,x+.0165,1.327,(34,34,34)); rect(f,x-.0165,1.265,x+.0165,1.269,(8,8,8)); rect(f,x-.0035,1.225,x+.0035,1.285,(20,20,20)); rect(f,x-.003,1.232,x+.003,1.239,(120,126,130))
    t=f.back().astype(np.float32); flip(); f=Front(t.clip(0,255).astype(np.uint8),G['lod0_body'],-.26,.26,1.0,1.77,1700)
    for s in (-1,1): ln(f,[(s*.090,1.72),(s*.070,1.62),(s*.006,1.505)],.024,WH)
    ln(f,[(0,1.50),(0,low-.02)],.022,WH); f.put(f.mask(F_.circ(0,1.503,.017)),(125,130,132)); f.put(f.mask(F_.circ(0,1.503,.010)),np.array(WH)*.8); t=f.back().astype(np.float32); flip(); return t
def camo():
    t=Fi('t42'); c=Fi('t120'); BOOT=((xx>788)&(yy>266)&(yy<530))|((xx>702)&(xx<930)&(yy>530)&(yy<775)); m=green(t)&~LEG&~BOOT; h=hsv(c); ok=((h[...,1]>62)&(c.max(2)>18)); ok=cv2.erode(ok.astype(np.uint8),np.ones((3,3),np.uint8))>0
    ok=cv2.morphologyEx(ok.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))>0; bad=~ok; bad|=(yy>535)&(yy<615)&(xx<330); src=c.copy()
    for dx,dy in ((330,0),(-330,0),(0,-120),(330,-120),(180,-110),(-180,-130),(420,60)):
        s=np.roll(c,(-dy,-dx),(0,1)); o=np.roll(~bad&(yy>412)&(yy<830)&(xx<700),(-dy,-dx),(0,1)); k=bad&o; src[k]=s[k]; bad=bad&~k
    L=t.mean(2); g=(L/cv2.GaussianBlur(L,(0,0),25)).clip(.75,1.25)[...,None]; k=soft(m); return t*(1-k)+src*g*k
def run():
    save('t150',black_closed((66,68,67))); save('t151',black_closed((55,57,57))); save('t152',black_closed((74,76,75)))
    save('t153',white_belt(armband_on(black_closed())))
    t=Fi('t23'); L=t.mean(2); h=hsv(t); w=(xx<330)&((L>120)&(h[...,1]<40))&~((yy>440)&(yy<510)&(xx>155)&(xx<225)); tabs=(yy>680)&(yy<770)&(((xx>95)&(xx<165))|((xx>250)&(xx<318)))   # white lapels and edge -> black, badges stay
    btn=(yy>425)&(yy<560)&(xx>225)&(xx<270); w&=~tabs&~btn; w=cv2.dilate(w.astype(np.uint8),np.ones((5,5),np.uint8))>0; k=soft(w&~tabs,.8); t=t*(1-k)+np.array((32.9,32.3,32.9),np.float32)*k
    br=(h[...,0]>8)&(h[...,0]<30)&(h[...,1]>60)&(yy>640)&(yy<800)&(xx>130)&(xx<270); k=soft(br); t=t*(1-k)+np.array((32.9,32.3,32.9),np.float32)*k
    save('t154',F_.neutral(straps(white_belt(t,456,486,(165,235)),'coat',True,1.30),np.ones((1024,1024),bool)))
    save('t155',white_belt(straps(Fi('ss_black_officer'),'officer'))); save('t156',white_belt(straps(armband_on(black_closed()),'officer')))
    save('t157',camo())
    T=json.load(open('/tmp/designs.json')); T.update({'150':['o','t150'],'151':['o','t151'],'152':['o','t152'],'153':['o','t153'],'154':['c','t154'],'155':['o+gray','t155'],'156':['o+gray','t156'],'157':['o','t157']}); json.dump(T,open('/tmp/designs.json','w'))
if __name__=='__main__':
    run(); o=[cv2.resize(cv2.imread(A+'final_t%d.png'%n),(460,460)) for n in range(150,158)]; cv2.imwrite('/tmp/tx.png',(np.vstack([np.hstack(o[:4]),np.hstack(o[4:])]).astype(np.float32)*1.5).clip(0,255).astype(np.uint8))
