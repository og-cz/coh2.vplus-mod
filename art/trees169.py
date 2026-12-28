"""animation trees of V+ (1.6.9): the game's own trees with more standing / kneeling poses, both hands on the gun, and with the guns the old rifle tree does not know (FG 42, M1 carbine ...)"""
import struct,re,random,os,copy
import mkasset as m; ck=m.ck
O_='/tmp/an1/'; N_='/tmp/w1/'
def rd(a,p,w,x):
    for q in ('ArtHigh__','ArtArmies__'):
        f=a+q+'art__armies__common__weapons__%s__%s.%s'%(w,w,x)
        if os.path.exists(f): return open(f,'rb').read()
R='ready\\'
S=[R+'stand\\stop\\calm_idles\\hub_a\\%02d'%i for i in(2,3,4,6,8)]
KC=[R+'kneel\\stop\\calm_idles\\hub_a\\%02d'%i for i in(1,3,5,6,8)]
KT=[[R+'kneel\\stop\\tense_idles\\hub_%s\\%02d'%(h,i) for i in l] for h,l in(('a',(1,2,3,4,5,6,7)),('b',(1,2,3,4,6,7,8)),('c',(1,2,3,4,6,7,8)))]
C=[[R+'crouch\\stop\\tense_idles\\hub_%s\\idle%02d'%(h,i) for i in l] for h,l in(('a',(1,2,3,4,6,7)),('b',(3,4,5,6)),('c',(3,4,5,6,7)))]   # poses measured: a gun more than 9 cm from both hands is left out
sS=[R+'stand\\stop\\calm_idles\\calm_idle_stand_%02d'%i for i in range(1,8)]; sK=[R+'kneel\\stop\\calm_idles\\smg_idle_kneel_calm_%02d'%i for i in range(1,6)]; sT=[R+'kneel\\stop\\tense_idles\\smg_idles_kneel_tense_%02d'%i for i in range(1,6)]; sC=[R+'crouch\\stop\\tense_idles\\hub_a\\idle_tense_a_%02d'%i for i in range(1,10)]+[R+'crouch\\stop\\tense_idles\\hub_b\\idle_tense_b_%02d'%i for i in range(1,4)]
# style -> poses of the rifle tree, poses of the submachine gun tree
POOL={'g':(S+S+C[2],sS+sC[:3]),'t':(C[0]+C[1]+C[2]+S[:2],sC+sS[:2]),'a':(S+S+C[0]+C[1]+C[2],sS+sC[2:8]),'k':(KC+KT[0]+KT[1][:3],sK+sT[:3]),'l':(KT[1]+KC[:3]+KT[2][:3],sT+sK[2:]),'n':(KT[2]+KC[2:]+KT[0][3:],sK[1:]+sT)}
POOL['r']=POOL['k']
# 1.7.8: every kind of soldier walks and runs in his own way. All movements are the game's own; those of sgt_, hub_ and calm_ move only the upper body, so they fit any speed
MC=['jog_calm_mtx0%d\\ready\\crouch\\medium\\stand_medium_0%d'%(i,i) for i in range(1,6)]; MT=['jog_tense_mtx0%d\\ready\\crouch\\medium\\crouch_medium_0%d'%(i,i) for i in range(1,7)]; RT=['run_tense_0%d\\crouch_fast_0%d'%(i,i) for i in(1,2,3)]
SG=lambda h:[R+'crouch\\medium\\sgt_tense_idles\\hub_%s\\%s'%(h,x) for x in({'a':('01','03','05','07','08'),'b':('01','03','05','07','08'),'c':('01','02','04','06','08')}[h])]
CR=lambda h,l:[R+'stand\\medium\\calm_ready_poses\\hub_%s\\%02d'%(h,i) for i in l]; FC=lambda *l:[R+'stand\\fast\\calm_idles\\hub_a\\%02d'%i for i in l]
RUN={'a':(MC+CR('a',(1,3)),MT+SG('b')[:2],RT+FC(1,2)),'k':(CR('b',(1,2,3,4))+MC[3:],SG('b')+MT[2:4],FC(3,4)+RT[:1]),'t':(MC[:3]+CR('a',(2,4)),SG('a')+MT[4:],RT[1:2]+FC(1,6)),'l':(CR('a',(1,2,3,4,5,6)),MT[:3]+SG('b')[:3],RT[2:]+FC(6,7)),'n':(CR('a',(5,6))+MC[1:4],SG('a')[:3]+MT[:2],RT[:1]+FC(7,2)),'r':(SG('c'),SG('c'),SG('c'))}   # r: gun held up, Knight's Cross squad only
TR_=lambda h,l:[R+'crouch\\medium\\tense_ready_poses\\hub_%s\\%02d'%(h,i) for i in l]; TF=lambda h:[R+'crouch\\fast\\tense_ready_poses\\hub_%s\\%02d'%(h,i) for i in(1,2,3,4)]; CF=lambda *l:[R+'stand\\fast\\calm_ready_poses\\hub_a\\%02d'%i for i in l]
RUNR={'k':(CR('a',(1,3,6)),TR_('b',(1,2,3,4,5,6,7)),CF(4,5,6),TF('b')),'t':(CR('a',(4,5)),TR_('c',(1,2,3,4,6,7,8)),CF(2,7,8),TF('a')),'l':(CR('b',(1,2,3,4)),TR_('b',(1,3,5))+TR_('c',(2,4,6)),CF(1,3),TF('b')[:2]+TF('a')[2:]),'n':(CR('a',(2,6))+CR('c',(1,2)),TR_('a',(1,2,3,4,6,7,8)),CF(5,1,7),TF('a')[:2]+TF('b')[2:])}
def leaves(e):
    for y in e[5]:
        if y[1]==b'NODE':
            k=motion(y)
            if k and len(k[5])>4: yield y
            yield from leaves(y)
def even(e):
    """all movements of a list equally often (the game takes the first one mostly)"""
    for y in leaves(e):
        i=next((x for x in y[5] if x[1]==b'INFO'),None)
        if i and len(i[5])==9: i[5]=i[5][:5]+struct.pack('<f',1.)
def runs(rt,w,style,n):
    k=0; kids=lambda e:{nm(x):x for x in e[5] if x[1]==b'NODE'}
    if w=='sub_machine_guns':
        P=RUN[style]
        for sp,md,pool in(('medium','calm',P[0]),('medium','tense',P[1]),('fast','calm',P[2]),('fast','tense',P[2])):
            e=find(rt,('weapon','submachinegun','weapon','-',sp,'ready',md)); c=kids(e)
            for q in([c['-']]+([c['sgt']] if style=='r' else []) if '-' in c else [e]): k+=fill(q,pool,n+sp+md+nm(q)); even(q)
    elif w=='rifle':
        P=RUNR.get(style)
        for sp,md,i in(('medium','calm',0),('medium','tense',1),('fast','calm',2),('fast','tense',3)):
            e=find(rt,('weapon','rifle','common','weapon','-',sp,'ready',md))
            if P:
                for q in[x for x in e[5] if x[1]==b'NODE']: k+=fill(q,P[i],n+sp+md+nm(q)); even(q)
            else: even(e)
    return k
def cn(v): return len(v).to_bytes(4,'little')+v
def nodes_of(L):
    M=next(c for c in L if c[1]==b'MODL')[5]; return next(c for c in M if c[1]==b'MTRE')[5],M
nm=lambda e:e[3].rstrip(b'\0').decode('latin1')
def find(X,path):
    for p in path: e=next(x for x in X if x[1]==b'NODE' and nm(x)==p); X=e[5]
    return e
def motion(e): return next((k for k in e[5] if k[1]==b'MOTN'),None)
def setmo(e,name):
    k=motion(e); n=struct.unpack_from('<I',k[5])[0]; k[5]=struct.pack('<I',len(name))+name.encode('latin1')+k[5][4+n:]
ALIAS=(('rifle_fg42_visible','rifle_bar_visible'),('rifle_garand_visible','m1garand_visible'),('rifle_m1_carbine_visible','m1garand_visible'),('rifle_lee_enfield_visible','leeenfield_visible'),('rifle_boys_at_visible','rifle_ptrs41_visible'),('lmg_vickers_visible','lmg_dp28_visible'))
def pc(b):
    """conditions of a node: list of (type, not, name, value), list of links"""
    n=struct.unpack_from('<I',b)[0]; o=4; r=[]
    for _ in range(n):
        t=struct.unpack_from('<I',b,o)[0]
        if t!=2: return None
        g=b[o+4]; o+=5; l=struct.unpack_from('<I',b,o)[0]; a=b[o+4:o+4+l]; o+=4+l; l=struct.unpack_from('<I',b,o)[0]; v=b[o+4:o+4+l]; o+=4+l; r.append([t,g,a,v])
    k=list(struct.unpack_from('<%dI'%n,b,o)); assert o+4*n==len(b); return r,k
def wc(r,k): return struct.pack('<I',len(r))+b''.join(struct.pack('<IB',t,g)+cn(a)+cn(v) for t,g,a,v in r)+struct.pack('<%dI'%len(k),*k)
def alias(L):
    T,M=nodes_of(L); c=[0]
    def f(X):
        for e in X:
            if e[1]==b'NODE': f(e[5])
            if e[1]!=b'CNBP': continue
            q=pc(e[5])
            if q is None: continue
            r,k=q
            for new,old in ALIAS:
                if any(x[2]==new.encode() for x in r): continue
                i=next((i for i,x in enumerate(r) if x[2]==old.encode()),None)
                if i is None: continue
                on=r[i][3]==b'on'
                if on and k[i]==0: k[i]=1   # one gun OR the other
                r.insert(i+1,[r[i][0],r[i][1],new.encode(),r[i][3]]); k.insert(i+1,1 if on else 0); c[0]+=1
            e[5]=wc(r,k)
    f(T); D=next(x for x in M if x[1]==b'DTBP'); b=D[5]; o=4
    for _ in range(struct.unpack_from('<I',b)[0]): o+=4+struct.unpack_from('<I',b,o)[0]
    n=struct.unpack_from('<I',b,o)[0]; add=[a for a,_ in ALIAS if cn(a.encode()) not in b]
    D[5]=b[:o]+struct.pack('<I',n+len(add))+b''.join(cn(a.encode())+struct.pack('<I',2)+cn(b'off')+cn(b'on')+cn(b'off') for a in add)+b[o+4:]; return c[0]
def fill(parent,pool,seed,skip=()):
    """leaf poses below a node take the poses of the list in turn; more leaves are added when the list is longer"""
    r=random.Random(seed); p=pool[:]; r.shuffle(p); leaves=[]
    def f(X):
        for e in X:
            if e[1]!=b'NODE' or nm(e) in skip: continue
            k=motion(e)
            if k and len(k[5])>4: leaves.append((e,X))
            f(e[5])
    f(parent[5])
    for i,(e,_) in enumerate(leaves): setmo(e,p[i%len(p)])
    e,X=leaves[-1]
    for j in range(len(leaves),len(p)): q=copy.deepcopy(e); q[3]=b'vplus_%02d\0'%j; setmo(q,p[j]); X.append(q)
    return max(len(leaves),len(p))
def have(b):
    M=next(c for c in ck.parse(b) if c[1]==b'MODL')[5]; return {nm(c) for c in M if c[1]==b'ANIM'}
def kneelfix(T,hold):
    c=[0]
    def f(X):
        for e in X:
            if e[1]==b'NODE':
                k=motion(e)
                if k and len(k[5])>4:
                    n=k[5][4:4+struct.unpack_from('<I',k[5])[0]].decode('latin1'); y=hold(n)
                    if y: setmo(e,y); c[0]+=1
                f(e[5])
    f(T); return c[0]
KN=R+'kneel\\stop\\calm_idles\\'; KGRIP=('01','03','05','06','08','03')
def hold(o):
    if o.startswith(KN) and ('hub_b\\' in o or '_to_b' in o or o in(KN+'hub_a\\02',KN+'hub_c\\06')): k=re.findall(r'\d+$',o); return KN+'hub_a\\'+KGRIP[int(k[0])%6 if k else 0]
def tree(files,made,root,w,style):
    """w: rifle, sub_machine_guns, rifle_new"""
    n='v_%s_%s'%({'rifle':'rifle','sub_machine_guns':'smg','rifle_new':'riflen'}[w],style)
    if n in made: return n
    made.add(n); src=N_ if w=='rifle_new' else O_; g=lambda x:rd(src,'',w,x); b=g('rgo'); L=ck.parse(b); T,M=nodes_of(L); rga=g('rga'); P=POOL[style][w=='sub_machine_guns']; rt=T[0][5] if nm(T[0])=='<rootnode>' else T
    if w=='rifle':
        a=alias(L); p=find(rt,('weapon','rifle','common','weapon','-','stop','ready','calm','-')); k=fill(p,P,n,('female','hubfemale')); kneelfix(T,hold)
    elif w=='rifle_new':
        a=0; p=find(rt,('weapon','rifle_new','common','weapon','-','stop','ready','-','-')); k=fill(find(p[5],('stand',)),[R+'stand\\stop\\calm_idles\\stand_idle_%02d'%i for i in(1,2,3)]+S+C[0][:3]+C[2][:3],n)
        A=ck.parse(rga); X=next(c for c in A if c[1]==b'MODL')[5]; Q=next(c for c in ck.parse(rd(O_,'','rifle','rga')) if c[1]==b'MODL')[5]; need=set(S+C[0][:3]+C[2][:3]); got=[c for c in Q if c[1]==b'ANIM' and nm(c) in need]; assert len(got)==len(need); i=max(i for i,c in enumerate(X) if c[1]==b'ANIM'); X[i+1:i+1]=got; rga=rga[:36]+ck.ser(A)
    else:
        a=0; p=find(rt,('weapon','submachinegun','weapon','-','stop','ready','calm','-')); k=fill(p,P,n)
    k2=runs(rt,w,style,n); ok={x.lower() for x in have(rga)}|{nm(c).lower() for c in M if c[1]==b'ANIM'}; miss=[x for x in(P+sum((list(q) for q in(RUN[style] if w=='sub_machine_guns' else RUNR.get(style,()))),[]) if w!='rifle_new' else []) if x.lower() not in ok]; assert not miss,miss
    d=root+n+'/'; files[d+n+'.rgo']=b[:36]+ck.ser(L); files[d+n+'.rga']=rga
    for x in ('rgm','mua','muax','sua','rpb'):
        v=g(x)
        if v: files[d+n+'.'+x]=v
    print('animations',n,'poses',k,'runs',k2,'conditions with more guns',a); return n
def shells(files,root):
    """artillery shells without the drawn line in the air: the light trail effect is left out, sound, flight and impact stay"""
    o=[]
    for s in ('shell_heavy','shell_medium','shell_heavy_offmap','shell_medium_offmap'):
        f=lambda x,h:open('/tmp/w4/%s__art__armies__common__projectiles__%s__%s.%s'%(h,s,s,x),'rb').read(); b=f('rgo','ArtHigh'); L=ck.parse(b); _,M=nodes_of(L); B=next(c for c in M if c[1]==b'BBPC'); n0=len(B[5]); act=[nm(c) for c in next(c for c in M if c[1]==b'ACTC')[5] if b'fx_weapons\\tracers\\artillery_shell' in c[5] or b'mortar_blur' in c[5]]
        B[5]=[v for v in B[5] if not any(cn(a.encode()) in k[5] for a in act for k in v[5] if k[1]==b'BBPD')]; assert act and len(B[5])<n0,(s,act); n='x_'+s
        files[root+n+'/'+n+'.rgo']=b[:36]+ck.ser(L); files[root+n+'/'+n+'.rgm']=f('rgm','ArtHigh')
        for x in('mua','muax','sua'): files[root+n+'/'+n+'.'+x]=f(x,'ArtArmies')
        o.append((s,act,n0-len(B[5])))
    print('shells without trail:',o)
