"""1.8.46: vehicle markings. (1) Real 40 % look (see decals186.mix), one sheet for every paint of the German vehicles. (2) Soviet sheet: red stars and white lettering from his picture, no hammer and sickle.
german(files): called by the pack script on the finished asset pack; allied(dir): sheets of the uniform pack."""
import sys,re,glob,cv2,numpy as np; sys.path[:0]=['/home/claude/asset','/home/claude']
import army184 as A,decals186 as D,marksheet as MS,paint184 as PT
from mkasset3 import R,NRM
TPL=R+NRM['h']; K=2; RED=(34,34,176); SRC='/home/claude/asset/decal_src/soviet_kv2.webp'
def write(c,a,label): MS.rgt(c,a,'/tmp/_d46.rgt','tool:'+label.replace('/','\\')+'.tga',TPL); return open('/tmp/_d46.rgt','rb').read()
def paint(files,v,arm):
    best=None
    for k in files:
        if re.search(r'/pv_%s_%s(_\d)?_dif\.rgt$'%(re.escape(v),arm),k): open('/tmp/_e46.rgt','wb').write(files[k]); m=np.median(PT.load('/tmp/_e46.rgt')[...,:3].reshape(-1,3),0)[::-1]; best=m if best is None or m.sum()>best.sum() else best
    return best
def german(files):
    P=A.ROOT+'marks/'; out={}; n=0; use={}
    for arm,c0 in(('okw','k'),('ost','s')):
        c,a=D.make(arm); old=('marks\\%s_'%arm).encode()
        for k in sorted(files):
            if not k.endswith('.rgm') or old not in files[k]: continue
            m=re.search(r'/mv_(\w+)_%s\.rgm$'%arm,k); p=paint(files,m[1],arm) if m else None; p=np.array((58,59,58) if arm=='okw' else (82,74,56)) if p is None else p; q=tuple(int(round(x/10)*10) for x in p)
            if q not in out.setdefault(arm,{}): name='%s%02d'%(c0,len(out[arm])); out[arm][q]=name; x,y=D.mix(c,a,q); files[P+name+'_dif.rgt']=write(x,y,P+name+'_dif'); cv2.imwrite('/tmp/p184/m_%s.png'%name,np.dstack([x,y]))
            files[k]=files[k].replace(old,('marks\\%s_'%out[arm][q]).encode()); n+=1; use[k.split('/')[-1]]=(out[arm][q],q)
        files.pop(P+arm+'_dif.rgt',None)
    print('markings: %d models,'%n,{a:len(v) for a,v in out.items()},'sheets'); return use
def word(x0,y0,x1,y1,red=False,th=.36,bold=0):
    """clean shape out of his small picture; th = cut-off against the word's own full white/red, bold = thicker thin strokes"""
    i=cv2.imread(SRC)[y0:y1,x0:x1].astype(np.float32); g,r=i[...,1],i[...,2]; m=r.copy() if not red else np.where(g<150,r,0)
    m=np.clip(m/np.percentile(m[m>60],85),0,1); f=12; m=cv2.resize(m,None,fx=f,fy=f,interpolation=cv2.INTER_CUBIC); m=cv2.GaussianBlur(m,(0,0),f*.3)
    if bold: m=cv2.dilate(m,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(bold,bold)))
    m=np.clip((m-th)*8+.5,0,1); y,x=np.where(m>.5); return m[y.min():y.max()+1,x.min():x.max()+1]
def join(*w,gap=.28,h=300):
    r=[]
    for m in w: r+=[cv2.resize(m,(round(m.shape[1]*h/m.shape[0]),h),interpolation=cv2.INTER_AREA),np.zeros((h,int(h*gap)),np.float32)]
    return np.hstack(r[:-1])
def white(n,x0,y0,x1,y1,th=.45):
    """white word or number out of his two later sheets (soviet_t34.png, soviet_kv.png)"""
    m=cv2.imread('/home/claude/asset/decal_src/soviet_%s.png'%n)[...,2].astype(np.float32); g=float(np.median(m)); m=np.clip((m[y0:y1,x0:x1]-g)/(250-g),0,1)
    f=12; m=cv2.resize(m,None,fx=f,fy=f,interpolation=cv2.INTER_CUBIC); m=cv2.GaussianBlur(m,(0,0),f*.3); m=np.clip((m-th)*8+.5,0,1); y,x=np.where(m>.5); return m[y.min():y.max()+1,x.min():x.max()+1]
def soviet():
    """all lettering white, only the stars red (his wish of 07:03)"""
    S=MS.Sheet(); (bx,by,_),(sx,sy,_)=MS.BIG,MS.SM; fit=D.SG.fit; put=D.put; W=MS.W
    bey=white('t34',364,136,440,180); fas=white('t34',450,140,564,180); za=word(20,152,66,192); rod=word(132,150,218,190,th=.32,bold=5)
    fas=np.vstack([np.zeros((int(fas.shape[0]*.12),fas.shape[1]),np.float32),fas]); za_r=np.vstack([np.pad(cv2.resize(za,(330,300)),((0,40),(250,250))),cv2.resize(rod,(830,360))])
    put(S,fit(white('t34',484,284,554,336),200,104),383,64,W); put(S,fit(join(bey,fas,gap=.3),480,104),768,64,W); put(S,fit(za_r,236,120),383,192,W); put(S,fit(word(284,8,446,46),470,104),768,192,W); put(S,fit(white('kv',14,148,184,200),480,160),768,384,W)
    def star(x,y,r,c): S.poly([list(MS.star(x,1024-y,r))],c)
    star(sx,1024-sy,122,RED); star(bx,1024-by+14,248,RED)
    T={(320,578):('kv',22,330,93,370),(447,578):('t34',96,196,172,248),(319,704):('t34',394,278,448,334),(447,705):('kv',14,50,94,88),(319,832):('kv',148,94,220,135),(447,832):('t34',234,212,296,264)}
    for (x,y),c in T.items(): put(S,fit(white(*c),114,96),x,y,W)
    star(447,964,58,RED)
    o=MS.Sheet; MS.Sheet=lambda:S; c,a=MS.make('none'); MS.Sheet=o; return c,a
def allied(d):
    """d: the folder .../vehicles/marks/ of the unpacked uniform pack"""
    import os
    for k,p in(('sov',(70,73,50)),('usf',(66,66,46)),('uk',(62,62,42))):
        c,a=soviet() if k=='sov' else MS.make(k); x,y=D.mix(c,a,p); lab=d[d.index('art/armies'):]+k+'_dif'; open(d+k+'_dif.rgt','wb').write(write(x,y,lab)); cv2.imwrite('/tmp/p184/m_%s.png'%k,np.dstack([x,y])); print('sheet',k,x.shape,os.path.getsize(d+k+'_dif.rgt'))
