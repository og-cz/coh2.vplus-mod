"""1.8.37: exact sizes of the hit effects. Own copies of the game's effect files (same names, in the asset pack) with size, length, width, speed and start distance
of every particle multiplied; colour, timing and turning stay."""
import sys,glob,os,re,pickle,struct; sys.path.insert(0,'/home/claude/asset'); from bfx import *
R='/tmp/fxh/fxh/art/fx/fx_hit/'; P='art/fx/fx_hit/'
USE={'sprite':(1,),'beam':(0,5),'spray':(4,6)}
def scale(d,k,big=None):
    """big: sprites larger than this (glow, ring, flash) get another 40 % off"""
    b=bytearray(d); n=0
    for (p,h),L in blocks(d):
        for i in USE.get(H.get(h),()):
            if i<len(L):
                a,m,t,v=L[i]; f=struct.unpack_from('<%df'%m,d,v)
                assert all(x==x and abs(x)<1e4 for x in f),(p,i,f); q_=.6 if big and H.get(h)=='sprite' and max(map(abs,f))>big else 1; struct.pack_into('<%df'%m,b,v,*[x*k*q_ for x in f]); n+=1
    return bytes(b),n
K={}
for m in 'dirt metal snow wood ice'.split(): K[m+'/%s_flak_dense_hit'%m]=.286 if m=='metal' else .4        # 1.8.38: flak and autocannons .20 of the full size (was .35)
K['dirt/dirt_flak_hit']=.4
for x in('metal/metal_deflect_shell_combo_00','metal/metal_deflect_no_shell_combo_00','dirt/dirt_shell_medium_deflect','leaf/leaf_shell_medium_deflect'): K[x]=.8   # one bounce effect for all guns
for x in glob.glob(R+'**/*_shell_75mm_hit.bfx',recursive=True): K[x[len(R):-4]]=.75
for x in glob.glob(R+'**/*_shell_[89][80]mm_hit.bfx',recursive=True): K[x[len(R):-4]]=.9
for x in glob.glob(R+'**/*light_artillery_hit.bfx',recursive=True): K[x[len(R):-4]]=.85                     # high explosive shells of 75-76 mm: less, the area that hurts stays the same
K['metal/heavy_weapons/metal_shell_medium_hit']=.72                                                          # light guns on armour .7 -> .5
for x in 'dirt/dirt_bullet_hit dirt/dirt_bullet_deflect metal/metal_bullet_hit grass/grass_bullet_hit snow/snow_bullet_hit stone/stone_bullet_hit wood/wood_bullet_hit sand/sand_bullet_hit ice/ice_bullet_hit leaf/leaf_bullet_hit plants/foliage_bullet_hit'.split(): K[x]=.81   # 1.8.38: machine guns back to the effect of 1.8.36, .81 = twice 10 % smaller (1.8.39)
K['metal/metal_deflect_bullet']=K['stone/stone_bullet_deflect']=K['mud/mud_bullet_hit']=.81
F={}
for x,k in sorted(K.items()):
    d=open(R+x+'.bfx','rb').read(); e,n=scale(d,k,9. if 'flak' in x else None); assert n and len(e)==len(d) and e!=d,x; q=[c for c in re.findall(rb'[a-z0-9_]{6,}',d) if any(os.path.exists(p) for p in glob.glob(R+'**/'+c.decode()+'.bfx',recursive=True))] if len(d)<4000 else []
    F[P+x+'.bfx']=e; print('%-52s x%.2f %3d values changed'%(x,k,n),q or '')
d=open(R+'dirt/dirt_shell_medium_hit.bfx','rb').read(); F[P+'dirt/shell_small_hit.bfx']=scale(d,.5)[0]        # the game names this file but does not have it: light guns showed nothing on bare ground
d=open(R+'metal/metal_shell_small_hit.bfx','rb').read(); F[P+'metal/metal_flak_dense_hit.bfx']=scale(scale(d,.6,5.)[0],1.,4.)[0]   # 1.8.39: flak on armour is the small shell hit now; scaling the big burst left parts of its fireball and ring
if __name__=='__main__': pickle.dump(F,open('/tmp/impact37.pkl','wb')); print(len(F))
