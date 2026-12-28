"""the same uniforms without the painted rifle pouches, for men who carry the real MP 40 / StG 44 pouches"""
import cv2,numpy as np,shutil,os; src_=open('/work/asset/troop.py').read(); A='/work/asset/final_%s.png'
exec(src_[:src_.index("BR=(19")]); i=src_.index("BR=(19"); exec(src_[i:src_.index("\n",i)]); H_O='v_heer_officer_b'; D_O='v_dark_officer_b'; S_O='ss_green_officer'
def run():
    J={'t63':(H_O,BLK,BLK,GR,None,True),'t64':(H_O,BR,None,None,None,False),'t66':(H_O,BLK,BLK,(38,47,41),None,True),'t67':(D_O,BLK,BLK,GR,None,False),'t68':(D_O,BLK,BLK,None,None,True),'t71':(S_O,BLK,BLK,GR,(64,64,61),False)}
    for n,(src,st,be,le,tu,sp) in J.items():
        trooper(src,'_a',st,be,le,tu,straps=False,pouch=True); trooper(src,'_b',st,be,le,tu,straps=False,pouch=False); a,b=[cv2.imread(A%x).astype(np.float32) for x in('_a','_b')]; m=(np.abs(a-b).max(2)>10).astype(np.uint8); m=cv2.morphologyEx(m,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8)); m=cv2.dilate(m,np.ones((3,3),np.uint8)); k=cv2.GaussianBlur(m.astype(np.float32),(0,0),.8)[...,None]; t=cv2.imread(A%n).astype(np.float32); cv2.imwrite(A%(n+'np'),(t*(1-k)+b*k).clip(0,255).astype(np.uint8))
    import sleeves,variants as V; sleeves.paint('t64np','t111np'); sleeves.paint('t66np','t112np'); V.camo('t68np','t113np','tunic','splinter',21); V.camo('t67np','t114np','tunic','splinter',35)
    for x in('_a','_b'): os.remove(A%x)
if __name__=='__main__': run()
