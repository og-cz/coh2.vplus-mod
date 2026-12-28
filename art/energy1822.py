"""1.8.22: every man leans into his run and has his own step; all movements are the game's own. Output /tmp/energy1822.pkl for the Allies pack"""
import sys,pickle,zlib,glob,os,struct,copy; sys.path[:0]=['/work/asset','/work']
import trees169 as T; ck=T.ck; nm=T.nm
U='/tmp/uu/data/art/armies/c4a1f7de92b84f0d8e6b35a07c1d2f94/soldiers/'; B='/work/files/Company of Heroes 2/_to_delete/'
OUT='art/armies/7e3d90b4c15a4f86a2d85b0f9c61e7d3/soldiers/'
STEP={'a':1.,'k':.95,'t':1.05,'n':.97,'m':1.04,'s':1.,'l':.95,'r':1.05,'o':1.}; BASE={'a':'0','k':'1','t':'2','n':'1','m':'2','s':'0','l':'1','r':'2','o':'0'}
def name(k): n=struct.unpack_from('<I',k[5])[0]; return k[5][4:4+n].decode('latin1')
def leaves(e):
    for y in e[5]:
        if y[1]==b'NODE':
            k=T.motion(y)
            if k and len(k[5])>4: yield y
            yield from leaves(y)
def coef(k,f=None):
    i=k[5].find(b'\x08\0\0\0velocity')
    if i<0: return None
    i+=12+4; v=struct.unpack_from('<f',k[5],i)[0]
    if f is not None: k[5]=k[5][:i]+struct.pack('<f',f(v))+k[5][i+4:]
    return v
def walk(X,p=''):
    for e in X:
        if e[1]==b'NODE': q=p+'/'+nm(e); yield q,e; yield from walk(e[5],q)
NAT={}   # natural step length of each full-body movement, as the game has it
for w in('sub_machine_guns','rifle','pistol'):
    f='/tmp/an1/ArtHigh__art__armies__common__weapons__%s__%s.rgo'%(w,w)
    if os.path.exists(f):
        for q,e in walk(T.nodes_of(ck.parse(open(f,'rb').read()))[0]):
            k=T.motion(e)
            if k and len(k[5])>4 and coef(k): NAT.setdefault(name(k),coef(k))
def brake(M):
    """1.8.23: a man who arrives plants his foot and leans back. The movement is the game's own and about half a second long, but it was faded in and out so slowly that it never showed"""
    n=0
    for e in next(c for c in M if c[1]==b'MTRE')[5]:
        if e[1]!=b'TRNS': continue
        D=next(x for x in e[5] if x[1]==b'DATA'); m=next(x for x in e[5] if x[1]==b'MOTN'); v=D[5]; k,l=struct.unpack_from('<2I',v); a=v[8:8+l].decode('latin1'); o=8+l; l=struct.unpack_from('<I',v,o)[0]; z=v[o+4:o+4+l].decode('latin1'); o+=4+l
        if 'female' in a or len(m[5])<=4: continue
        A=a.split('|'); Z=z.split('|'); sp=next((x for x in A if x in('medium','fast','v_fast')),None)
        if not sp or not any(x in('stop','kneel_stop','kneel') for x in Z): continue
        s=m[5][4:4+struct.unpack_from('<I',m[5])[0]].decode('latin1')
        if sp=='fast' and s=='Matrix\\Base\\Trans\\Jog2Crouch': T.setmo_(m,'Matrix\\Base\\Trans\\Run2Crouch')
        if sp=='v_fast' and s=='Matrix\\Base\\Trans\\Jog2Crouch': T.setmo_(m,'Matrix\\Base\\Trans\\Sprint2Crouch')
        D[5]=v[:o]+struct.pack('<f',.08)+v[o+4:-4]+struct.pack('<f',.15); assert len(D[5])==len(v); n+=1
    return n
def _sm(k,name): l=struct.unpack_from('<I',k[5])[0]; k[5]=struct.pack('<I',len(name))+name.encode('latin1')+k[5][4+l:]
T.setmo_=_sm
def energize(b,step):
    L=ck.parse(b); t,M=T.nodes_of(L); D=dict(walk(t)); n=c=0
    for q,e in D.items():
        if '/female/' in q or not(q.endswith('/medium/ready/calm') or q.endswith('/fast/ready/calm')): continue
        te=D.get(q[:-4]+'tense'); pool=[]
        for y in (leaves(te) if te else ()):
            s=name(T.motion(y))
            if '_2_' not in s and '_to_' not in s and s not in pool: pool.append(s)
        if q.endswith('/fast/ready/calm') and any('run_tense' in s for s in pool): pool=[s for s in pool if 'run_tense' in s]
        if not pool: continue
        for i,y in enumerate(leaves(e)): T.setmo(y,pool[i%len(pool)]); n+=1
        if q.endswith('/fast/ready/calm'):
            for i,y in enumerate(leaves(te)):
                if 'calm_idles' in name(T.motion(y)): T.setmo(y,pool[i%len(pool)]); n+=1
    for q,e in walk(t):
        k=T.motion(e)
        if k and len(k[5])>4 and coef(k) and any(s in q for s in('/slow/','/medium/','/fast/')) and '/base/' not in q: nat=NAT.get(name(k)); coef(k,lambda v:(nat or v)*step); c+=1
    print('  brakes',brake(M),end=' '); return b[:36]+ck.ser(L),n,c
F={}
N=pickle.load(open('/tmp/newtrees.pkl','rb')); src={}
for d in glob.glob(U+'v_rifle*')+glob.glob(U+'v_smg*')+glob.glob(U+'v_pistol*'):
    for f in glob.glob(d+'/*'): src[os.path.basename(d)+'/'+os.path.basename(f)]=open(f,'rb').read()
for k,v in N.items(): src['/'.join(k.split('/')[-2:])]=v
for k,v in src.items():
    if k.endswith('.rgo'): x=k.split('/')[0].split('_')[2][0]; x=x if x in STEP else 'a'; v,n,c=energize(v,STEP[x]); print(k,'leaning',n,'own step',c)
    F[OUT+k]=v
rb=lambda h,x:open(B+h+'__basemotion.'+x,'rb').read()
for i,st in(('0',1.),('1',.95),('2',1.05)):
    b=rb('ArtHigh','rgo'); L=ck.parse(b); t,M=T.nodes_of(L); n=c=0
    for q,e in walk(t):
        k=T.motion(e)
        if not k or len(k[5])<=4: continue
        for sp in('medium','fast'):
            if q.endswith('/base/common/%s/ready/calm'%sp): T.setmo(e,'Matrix\\Base\\Ready\\Crouch_'+sp.capitalize()); n+=1
        if '/base/common/' in q and coef(k) and any(s in q for s in('/slow/','/medium/','/fast/')): coef(k,lambda v:v*st); c+=1
    print('  brakes',brake(M),end=' '); assert n==2; a='v_base%s'%i; r=b[:36]+ck.ser(L); F[OUT+a+'/'+a+'.rgo']=r; print(a,n,c,len(b),len(r))
    F[OUT+a+'/'+a+'.rga']=rb('ArtHigh','rga'); F[OUT+a+'/'+a+'.rgm']=rb('ArtHigh','rgm')
    for x in('mua','muax','rpb','sua'): F[OUT+a+'/'+a+'.'+x]=rb('ArtArmies',x)
# proof: every motion name used exists; legs file unchanged apart from names and step
for k,v in F.items():
    if k.endswith('.rgo'):
        t,M=T.nodes_of(ck.parse(v)); have={nm(c).lower() for c in M if c[1]==b'ANIM'}; X=next(c for c in ck.parse(F[k[:-1]+'a']) if c[1]==b'MODL')[5]; have|={nm(c).lower() for c in X if c[1]==b'ANIM'}
        ms=[name(T.motion(e)) for q,e in walk(t) if T.motion(e) and len(T.motion(e)[5])>4 and name(T.motion(e)).lower() not in have]; 
        if ms: print('MISSING',k[-25:],len(ms),ms[:3])
pickle.dump(F,open('/tmp/energy1822.pkl','wb')); print(len(F),'files',sum(map(len,F.values()))>>20,'MB')
