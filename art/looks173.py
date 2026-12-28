"""26 Dec, morning: some camouflage trousers for Ostheer, camouflage for the four raiders, no Iron Cross on the chest of the Terror Officer's men and of two Knight's Cross men"""
import cv2,numpy as np,json; import looks172 as L2; from looks171 import Fi,save,hsv,soft,LEG,HAT,xx,yy
def pattern():
    """splinter pattern of the camouflage tunic with straps, pouches and buttons filled up from the cloth around"""
    c=Fi('t113'); h=hsv(c); bad=~((yy>412)&(yy<900)&(xx<700)); L=c.mean(2); hole=(L<14)|((h[...,1]<28)&(L>74))|((h[...,0]<11)&(h[...,1]>125))|((yy>535)&(yy<615))|((h[...,0]<14)&(yy>520)&(yy<650))
    for a,b,e,f in((95,565,215,880),(195,565,275,880),(320,640,420,900),(455,565,625,900)): hole|=(xx>a)&(xx<e)&(yy>b)&(yy<f)
    bad|=cv2.dilate(hole.astype(np.uint8),np.ones((5,5),np.uint8))>0; bad|=yy>815; src=c.copy(); good0=~bad
    for dx,dy in ((0,-118),(0,118),(200,-118),(-200,-118),(330,0),(-330,0),(120,-130),(-120,-130),(270,-90),(-270,-110),(60,-190),(400,-60),(-400,-100),(180,-240),(-180,-240),(0,-300),(300,-250),(-300,-250),(100,-350),(-100,-360),(0,-400)):
        s=np.roll(c,(-dy,-dx),(0,1)); o=np.roll(good0,(-dy,-dx),(0,1)); k=bad&o; src[k]=s[k]; bad&=~k
    return src,bad
def legs(t,P):
    L=t.mean(2); b=cv2.GaussianBlur(L,(0,0),30); g=(L/b).clip(.55,1.5)[...,None]; q=np.zeros_like(t); q[0:412,0:618]=P[415:827,0:618]; k=soft(LEG); return t*(1-k)+q*g*.92*k
def nochest(t):
    """the other pocket instead of the one with the Iron Cross"""
    a=t[650:748,64:158][:,::-1]; k=np.zeros((98,94),np.float32); k[4:-4,4:-4]=1; k=cv2.GaussianBlur(k,(0,0),1.6)[...,None]; t=t.copy(); t[650:748,219:313]=t[650:748,219:313]*(1-k)+a*k; return t
def run():
    P,bad=pattern(); T=json.load(open('/tmp/designs.json'))
    for n,src,sp in ((176,'t66','o+army'),(177,'t111','o+army'),(178,'t68','o+dark')): save('t%d'%n,legs(Fi(src),P)); T[str(n)]=[sp,'t%d'%n]
    for n in (158,159,160,151,152): save('t%d'%n,nochest(Fi('t%d'%n)))
    # raiders: camouflage tops for all four, two with camouflage trousers as well
    c=Fi('t117'); k=soft(LEG); full=lambda t:t*(1-k)+c*k
    save('t162',nochest(Fi('t157'))); save('t163',full(Fi('t116'))); t=Fi('t116'); g=Fi('t67'); save('t164',t*(1-k)+g*k); save('t165',full(nochest(Fi('t157'))))
    T.update({'162':['o+m43','t162'],'163':['o+m43','t163'],'164':['o+m43','t164'],'165':['o+m43','t165']}); json.dump(T,open('/tmp/designs.json','w'))
if __name__=='__main__': L2.L1.run(); L2.run(); run()
