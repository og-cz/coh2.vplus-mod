"""26 Dec, night: closed necks for the SS command, gray armbands for the Knight's Cross men, Knight's Cross uniform for the Terror Officer's men, a green SS man for the SA squad, field caps for the political leaders, the Ostheer field officer in an open black coat"""
import cv2,numpy as np,json,figures as F_; from figures import *; import looks171 as L1; from looks171 import Fi,save,hsv,soft,tint,ln,rect,black_closed,armband_on,white_belt,straps,LEG,SLV,WH
BK=(32.9,32.3,32.9)
def band(gray=False):
    s=Fi('t18x'); r=F_.ARM(s)&(XX>690)&(YY>765); r=cv2.morphologyEx(r.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((61,61),np.uint8))>0; r=cv2.erode(r.astype(np.uint8),np.ones((3,3),np.uint8))>0
    if gray: red=F_.ARM(s); L=s.mean(2); v=np.where(red,s[...,2]*.43,L*np.where(L>70,.95,1.)); s=np.repeat(v[...,None],3,2)*np.array((1.,.99,.97),np.float32)
    return s,soft(r)
def on(t,b): s,k=b; return t*(1-k)+s*k
def nocross(t):
    """collar and chest of the plain SS soldier: closed neck, no Knight's Cross, no Iron Cross"""
    s=Fi('t69'); s=tint(s,L1.green(s)|LEG,(27,26,26)); m=np.zeros((1024,1024),bool); m[606:815,60:330]=True; m[606:858,112:285]=True; k=soft(m,1.); return t*(1-k)+s*k
def closed_coat(t):
    f=front('coat',t); V=[(-.074,1.80),(-.066,1.70),(-.050,1.64),(-.020,1.55),(.0,1.50),(.020,1.55),(.050,1.64),(.066,1.70),(.074,1.80)]; f.put(cv2.GaussianBlur(f.mask(V),(0,0),2.5),BK)
    f.line([(.0,1.672),(.030,1.60),(.052,1.50),(.056,1.33)],.0034,(12,12,13)); f.line([(.004,1.672),(.034,1.60),(.056,1.50),(.060,1.33)],.0018,(56,56,58))
    for s in(-1,1): f.line([(0,1.668),(s*.042,1.618),(s*.075,1.632)],.0030,(11,11,12)); f.line([(0,1.664),(s*.042,1.613),(s*.075,1.627)],.0016,(62,62,64))
    for x,y in((-.030,1.555),(.026,1.555),(-.034,1.455),(.030,1.455),(-.036,1.365),(.032,1.365)): f.put(f.mask(F_.circ(x,y,.0095)),(10,10,11)); f.put(f.mask(F_.circ(x,y,.0080)),(120,126,130)); f.put(f.mask(F_.circ(x-.002,y+.002,.0032)),(165,170,174))
    return f.back().astype(np.float32)
def crossbelt(t):
    f=front('officer',t); ln(f,[(-.118,1.735),(-.092,1.62),(-.030,1.45),(.055,1.22)],.021,(19,20,24)); rect(f,-.066,1.515,-.036,1.545,(120,126,130)); rect(f,-.061,1.520,-.041,1.540,(19,20,24)); t=f.back().astype(np.float32); flip(); f=Front(t.clip(0,255).astype(np.uint8),G['lod0_body'],-.26,.26,1.0,1.77,1700); ln(f,[(.112,1.735),(.080,1.60),(.0,1.42),(-.085,1.22)],.021,(19,20,24)); t=f.back().astype(np.float32); flip(); return t
def run():
    g=band(True); r=band()
    for n,c in ((150,(66,68,67)),(151,(55,57,57)),(152,(74,76,75))): t=black_closed(c); save('t%d'%(n+8),t); save('t%d'%n,on(t,g))
    save('t154',F_.neutral(closed_coat(Fi('t154')) if 0 else closed_coat(L154()),np.ones((1024,1024),bool)))
    save('t155',white_belt(straps(nocross(armband_on(black_closed())),'officer'))); save('t156',white_belt(straps(nocross(armband_on(black_closed())),'officer')))
    save('t161',on(crossbelt(Fi('t42')),r))
    t=Fi('t48b'); q=Fi('t50'); t[LEG]=q[LEG]; bt=((XX>700)&(YY>255)&(YY<792)); L=t.mean(2); t=np.where((bt&(t[...,2]>t[...,0]*1.5))[...,None],np.repeat(np.minimum(L*.62,44)[...,None],3,2),t); save('t166',t)
    T=json.load(open('/tmp/designs.json')); T.update({'154':['c','t154'],'155':['o+gray','t155'],'156':['o+gray','t156'],'158':['o','t158'],'159':['o+gray','t159'],'160':['o+gray','t160'],'161':['o','t161'],'162':['o+m43','t157'],'163':['o+m43','t42'],'164':['o+m43','t95m'],'165':['open','t42|t98n|m43'],'166':['open','t166|t97n']}); json.dump(T,open('/tmp/designs.json','w'))
def L154():
    """the long coat before its collar was closed (looks171 without the last step)"""
    return Fi('t154')
if __name__=='__main__': L1.run(); run()
