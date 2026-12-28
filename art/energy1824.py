"""1.8.24: the movements of the preview video (17 scenes) as movement sets of the game. Calm look and fight look are separate again, every army has its own ways of holding the gun and its own idles,
calm men stop standing, fighting men brake hard / go down on a knee; officer, elite and special guns have their own. All movements are the game's own. Output /tmp/energy1824.pkl"""
import sys,pickle,struct,copy,re,os,glob; sys.path[:0]=['/work/asset','/work']
import trees169 as T, dual as DU; ck=T.ck; nm=T.nm
U='/tmp/uu/data/art/armies/c4a1f7de92b84f0d8e6b35a07c1d2f94/soldiers/'; B='/work/files/Company of Heroes 2/_to_delete/'; OUT='art/armies/7e3d90b4c15a4f86a2d85b0f9c61e7d3/soldiers/'
STEP={'1':.97,'2':1.03}; R='ready\\'
rd=lambda f:open(f,'rb').read(); name=lambda k:k[5][4:4+struct.unpack_from('<I',k[5])[0]].decode('latin1')
def rename(k,s): l=struct.unpack_from('<I',k[5])[0]; k[5]=struct.pack('<I',len(s))+s.encode('latin1')+k[5][4+l:]
def coef(k,f):
    i=k[5].find(b'\x08\0\0\0velocity')
    if i<0: return
    i+=16; v=struct.unpack_from('<f',k[5],i)[0]; k[5]=k[5][:i]+struct.pack('<f',f(v))+k[5][i+4:]
def walk(X,p=''):
    for e in X:
        if e[1]==b'NODE': q=(p+'|' if p else '')+nm(e); yield q,e; yield from walk(e[5],q)
class Set:
    def __init__(s,d):
        s.f={os.path.basename(p).split('.')[-1]:rd(p) for p in glob.glob(d+'.*')} if isinstance(d,str) else d
        s.L=ck.parse(s.f['rgo']); t,s.M=T.nodes_of(s.L); s.A=ck.parse(s.f['rga']); s.X=next(c for c in s.A if c[1]==b'MODL')[5]; s.mt=next(c for c in s.M if c[1]==b'MTRE'); s.D={k.replace('<rootnode>|',''):e for k,e in walk(t)}
        s.an={nm(c).lower():c for c in s.M+s.X if c[1]==b'ANIM'}; s.rep=[]
    def ok(s,n): assert n.lower() in s.an,('no movement',n); return n
    def pool(s,path,P):
        """every pose below a node comes from the list P, all equally often"""
        e=s.D[path]; P=[s.ok(p) for p in P]; k=0
        for q in([x for x in e[5] if x[1]==b'NODE'] or[e]):
            L=list(T.leaves(q)) if q is not e else []
            if not L:
                m=T.motion(q)
                if m and len(m[5])>4: rename(m,P[k%len(P)]); k+=1
                continue
            for i,y in enumerate(L): T.setmo(y,P[(i+k)%len(P)])
            X=next(z for z in _par(q) if L[-1] in z); 
            for j in range(len(L),len(P)): z=copy.deepcopy(L[-1]); z[3]=b'v24_%02d\0'%j; T.setmo(z,P[(j+k)%len(P)]); X.append(z)
            T.even(q); k+=1
    def slot(s,used,src,ch=None):
        """a new movement is written over one of this file that nothing uses"""
        c=s.an[used.lower()]; s.sl=used; assert not any(used.lower()==name(T.motion(e)).lower() for e in s.D.values() if T.motion(e) and len(T.motion(e)[5])>4),used; c[5]=copy.deepcopy(src[5])
        if ch is not None: next(DU.walk(c[5],b'CHRC'))[5]=ch
        return used
    def trans(s,pre,frm,to,mo,a,b):
        """a move from one state to another; the old one between the same two is replaced"""
        F=pre+frm; Z=pre+to; tm=next(e for e in s.mt[5] if e[1]==b'TRNS' and next(x for x in e[5] if x[1]==b'CNBP')[5]==b'\0\0\0\0' and len(next(x for x in e[5] if x[1]==b'MOTN')[5])>4)
        assert F in s.D and Z in s.D,(F,Z); e=copy.deepcopy(tm); g=lambda t:next(x for x in e[5] if x[1]==t); m=g(b'MOTN'); c=lambda v:struct.pack('<I',len(v))+v.encode('latin1')
        if mo: rename(m,s.ok(mo))
        else: m[5]=s.nomo
        g(b'DATA')[5]=struct.pack('<I',5 if mo else 1)+c(F)+c(Z)+struct.pack('<f',a)+b'\0\1\0\0\0'+struct.pack('<f',b); s.mt[5].append(e); s.rep.append((frm,to,mo))
    def cut(s,pre,frm,to):
        n=len(s.mt[5]); s.mt[5][:]=[e for e in s.mt[5] if not(e[1]==b'TRNS' and paths(e)==(pre+frm,pre+to))]; return n-len(s.mt[5])
    def used(s,n): b=n.lower().encode('latin1'); return b in s.f['rgo'].lower()
    def free(s,pre): return next(nm(c) for c in s.X if c[1]==b'ANIM' and nm(c).startswith(pre) and not s.used(nm(c)) and nm(c).lower() not in {name(T.motion(e)).lower() for e in s.D.values() if T.motion(e) and len(T.motion(e)[5])>4})
    @property
    def nomo(s): return next(next(x for x in e[5] if x[1]==b'MOTN')[5] for e in s.mt[5] if e[1]==b'TRNS' and len(next(x for x in e[5] if x[1]==b'MOTN')[5])<=4)
    def step(s,c):
        for q,e in s.D.items():
            k=T.motion(e)
            if k and len(k[5])>4 and re.search(r'\|(slow|medium|fast)\|',q+'|') : coef(k,lambda v:v*c)
    def out(s,n):
        b=s.f['rgo']; a=s.f['rga']; F[OUT+n+'/'+n+'.rgo']=b[:36]+ck.ser(s.L); F[OUT+n+'/'+n+'.rga']=a[:36]+ck.ser(s.A)
        for x,v in s.f.items():
            if x not in('rgo','rga'): F[OUT+n+'/'+n+'.'+x]=v
def rnd(e):
    """a list where one is picked at random (as the game's own lists)"""
    i=next(x for x in e[5] if x[1]==b'INFO'); i[5]=b'\2'+i[5][1:]
def _par(q):
    yield q[5]
    for y in q[5]:
        if y[1]==b'NODE': yield from _par(y)
def paths(e):
    v=next(x for x in e[5] if x[1]==b'DATA')[5]; l=struct.unpack_from('<I',v,4)[0]; a=v[8:8+l].decode('latin1'); o=8+l; l=struct.unpack_from('<I',v,o)[0]; return a,v[o+4:o+4+l].decode('latin1')
LEG=re.compile('leg|pelvis|spine')
W_={3:16,4:28}
def merge(parts):
    """parts: list of (channels blob, rule, only first moment). One movement out of several"""
    C=[]; D=bytearray(); done=set()
    for x,rule,first in parts:
        o,V=DU.chans(x)
        for a,ty,n,k,t,z in o:
            if a in done or not rule(a) or n<1: continue
            w=W_.get(ty); assert w,(a,ty); n_=1 if first else n
            while len(D)%16: D+=b'\0'
            p=len(D); D+=V[k:k+w*n_]; q=len(D); D+=(struct.pack('<f',0.) if first else V[t:t+4*n]); C.append((a,ty,n_,p,q,z)); done.add(a)
    while len(D)%16: D+=b'\0'
    return struct.pack('<2I',len(C),len(D))+b''.join(struct.pack('<I',len(c[0]))+c[0].encode('latin1')+struct.pack('<4If',*c[1:]) for c in C)+bytes(D)
chrc=lambda e:next(DU.walk(e[5],b'CHRC'))[5]
F={}
base=lambda:Set({x:rd(B+('ArtHigh__basemotion.' if x in('rgo','rga','rgm') else 'ArtArmies__basemotion.')+x) for x in('rgo','rga','rgm','mua','muax','rpb','sua')})
BS=base(); J2S=BS.an[(R+'trans\\stand\\jog_2_stand').lower()]; PF=BS.an['aim\\stand\\stop\\arm_gestures\\pointforward']
SP3=('medium','fast','v_fast')
def subs(s,pre,sp): return [x for x in('ready|calm','ready|tense','ready|suppressed','ready|snow','aim') if pre+sp+'|'+x in s.D]
def stops(s,pre,calm,brake,knee,up=False,kn='kneel_stop'):
    """calm: he slows down and stays standing. Fight: he brakes hard (or goes down on a knee). knee: this man kneels"""
    st=lambda x:'stop'+x if pre+'stop'+x in s.D else 'stop'
    for sp in SP3:
        if pre+sp not in s.D: continue
        s.cut(pre,sp,'stop'); S_=subs(s,pre,sp)
        for a in list(S_): s.cut(pre,sp+'|'+a,'stop|'+a)
        Z=['stop'] if pre+'stop|ready|calm' not in s.D else ['stop|ready|calm','stop|ready|tense','stop|aim']
        for f in(S_ or['']):
            for z in Z:
                soft=(f=='ready|calm' or up) and z!='stop|aim'
                if soft: s.trans(pre,sp+('|'+f if f else ''),z,calm,*((.12,.35) if calm else (.35,.35)))
                else: s.trans(pre,sp+('|'+f if f else ''),z,(knee or brake)[sp],.08,.15)
# ---- legs ----
for n,arm,c in(('b1','',.97),('b2','',1.03),('bw1','w',.97),('bw2','w',1.03),('bf','f',1.)):
    s=base(); p='base|common|'; s.step(1.)
    for q,e in s.D.items():
        k=T.motion(e)
        if q.startswith(p) and k and len(k[5])>4 and re.search(r'\|(slow|medium|fast)\|',q): coef(k,lambda v:v*c)
    if arm=='w': k=T.motion(s.D[p+'medium|ready|tense']); rename(k,s.ok('Matrix\\Base\\Ready\\Crouch_Fast')); coef(k,lambda v:v*.8)   # OKW: the long strides of the fast run
    if arm=='f': rename(T.motion(s.D[p+'medium|ready|tense']),s.ok('Matrix\\Base\\Ready\\Stand_Medium'))                             # officer: upright also in a fight
    stops(s,p,R+'trans\\stand\\jog_2_stand',{'medium':'Matrix\\Base\\Trans\\Jog2Crouch','fast':'Matrix\\Base\\Trans\\Run2Crouch','v_fast':'Matrix\\Base\\Trans\\Sprint2Crouch'},{x:'Matrix\\Base\\Trans\\'+y+'2Kneel' for x,y in zip(SP3,('Jog','Run','Sprint'))} if n in('b2','bw2') else None,up=arm=='f')
    s.out('v_'+n)
# ---- rifle ----
CA=lambda *l:[R+'stand\\medium\\calm_ready_poses\\hub_%s\\%02d'%(x[0],int(x[1:])) for x in l]; TE=lambda *l:[R+'crouch\\medium\\tense_ready_poses\\hub_%s\\%02d'%(x[0],int(x[1:])) for x in l]
ST=lambda *l:[R+'stand\\stop\\calm_idles\\hub_%s\\%02d'%(x[0],int(x[1:])) for x in l]; KN=lambda *l:[R+'kneel\\stop\\calm_idles\\hub_%s\\%02d'%(x[0],int(x[1:])) for x in l]; CI=lambda *l:[R+'crouch\\stop\\tense_idles\\hub_%s\\idle%02d'%(x[0],int(x[1:])) for x in l]; KT=lambda *l:[R+'kneel\\stop\\tense_idles\\hub_%s\\%02d'%(x[0],int(x[1:])) for x in l]
#        calm hold                    fight hold                         calm idles                                    fight idles (crouched, kneeling)
RIF={'g':(CA('b2','a3','c4','a5'),TE('a4','a7','b1','c1','a1'),ST('a7','a6','a4','b1'),CI('a1','a2','b3','a3')),
     'w':(CA('c4','a5','b2'),TE('a7','c3','a4','b2'),CI('a7','c3','a3')+ST('a8'),CI('a1','a7','a2','b3')),
     'v':(CA('a3','c4','b2'),TE('c2','b1','c1'),ST('c1','b3','c5')+KN('b3'),CI('a1','b3','b4','a3')),
     'u':(CA('a5','b2','c4'),TE('a6','a4','c1'),ST('c4','c2','b5')+KN('c6'),CI('a1','a2','b3','a7')),
     'b':(CA('b2','a5','a3'),TE('b3','a7','c1'),ST('a3','b4','b6')+KN('b4'),CI('a1','a3','b3','b5'))}
KNT=KT('a2','a1','a3','a4'); rot=lambda l,n:l[n:]+l[:n]
def kneelaim(s,pre):
    """a man who fights from the knee also aims, shoots and reloads there"""
    n=m=0; have=s.an
    for q,e in s.D.items():
        if not q.startswith(pre+'stop|aim|') : continue
        k=T.motion(e)
        if not k or len(k[5])<=4: continue
        a=name(k)
        if q.startswith(pre+'stop|aim|fidget'): z=None
        else: z=next((x for x in(re.sub(r'(?i)(crouch|stand)_stop',r'Kneel_Stop',a),re.sub(r'\\(crouch|stand)\\stop',r'\\kneel\\stop',a),re.sub(r'reload_crouch',r'reload_kneel',re.sub(r'\\(crouch|stand)\\stop',r'\\kneel\\stop',a)),re.sub(r'reload_',r'reload_kneel_',re.sub(r'\\(crouch|stand)\\stop',r'\\kneel\\stop',a))) if x!=a and x.lower() in have),None)
        if z: rename(k,z); n+=1
        else: m+=1; MISS.add(a)
    return n,m
MISS=set()
for a,(c,t,i,f) in RIF.items():
    for v in '12':
        s=Set(U+'v_rifle_a/v_rifle_a'); p='rifle|common|weapon|-|'; p='weapon|'+p; j=int(v)*2-2
        s.pool(p+'medium|ready|calm',rot(c,j%len(c))); s.pool(p+'medium|ready|tense',rot(t,j%len(t))); s.pool(p+'stop|ready|calm|-',rot(i,j%len(i))); s.pool(p+'stop|ready|tense|-',rot(f,j%len(f)) if v=='1' else KNT)
        h=s.an[rot(c,j%len(c))[0].lower()]; sl=s.slot(s.free(R+'stand\\'),J2S,merge([(chrc(J2S),lambda x:LEG.search(x),False),(chrc(h),lambda x:x.startswith('bone:') and not re.search('rig|ctrl|helper',x),True)]))
        stops(s,p,sl,{'medium':'Matrix\\JogToCrouch','fast':'Matrix\\RunToCrouch','v_fast':'Matrix\\SprintToCrouch'},{'medium':'Matrix\\JogToKneel','fast':'Matrix\\RunToKneel','v_fast':'Matrix\\SprintToKneel'} if v=='2' else None)
        k=kneelaim(s,p) if v=='2' else 0
        for q,e in s.D.items():
            m=T.motion(e)
            if m and len(m[5])>4 and re.search(r'common\|weapon\|-\|(slow|medium|fast)\|',q): coef(m,lambda x:x*STEP[v])
        s.out('v_rifle_%s%s'%(a,v)); print('rifle',a,v,'kneeling shots',k,len(s.rep),'stops')
# ---- submachine gun ----
sS=lambda *l:[R+'stand\\stop\\calm_idles\\calm_idle_stand_%02d'%x for x in l]; sK=lambda *l:[R+'kneel\\stop\\calm_idles\\smg_idle_kneel_calm_%02d'%x for x in l]; sC=lambda *l:[R+'crouch\\stop\\tense_idles\\hub_%s\\idle_tense_%s_%02d'%(x[0],x[0],int(x[1:])) for x in l]; sT=[R+'kneel\\stop\\tense_idles\\smg_idles_kneel_tense_%02d'%x for x in range(1,6)]
SG=lambda *l:[R+'crouch\\medium\\sgt_tense_idles\\hub_%s\\%02d'%(x[0],int(x[1:])) for x in l]; AIM=['aim\\crouch\\medium\\aim\\aim']; RTN=['run_tense_0%d\\crouch_fast_0%d'%(i,i) for i in(1,2,3)]; MC='aim\\crouch\\stop\\aim\\m_centre'
SMG={'g':(CA('a1','a2','b1'),SG('a1','a3','c2'),sS(1,2,3),sC('a1','a2','a3')),'w':(CA('a4','a5'),AIM,sC('a4','a5')+sS(6),[MC]+sC('a1','a4')),'v':(CA('b2','b3','a5'),SG('b1','b3','c2'),sS(4,5)+sK(2),sC('a5','a6','b1')),
     'u':(CA('a3','a4','a6'),SG('a5','a7','b5'),sS(5,6,7)+sK(4),sC('a7','a8','a2')),'b':(CA('b4','a2','a5'),SG('a1','b7','c4'),sK(1,3)+sS(3,7),sC('a9','b2','a1')),
     'e':(AIM,AIM,sS(1,4,6),[MC]+sC('a1')),'f':(CA('a1'),CA('a1','a2'),None,None),'d':(CA('a1','a3'),AIM,sS(1,2,4),None)}
sb={'medium':'Matrix\\SMG\\JogToCrouch','fast':'Matrix\\SMG\\RunToCrouch','v_fast':'Matrix\\SMG\\SprintToCrouch'}; sk={x:y.replace('Crouch','Kneel') for x,y in sb.items()}
for a,(c,t,i,f) in SMG.items():
    for v in('12' if a not in 'fd' else '1'):
        s=Set(U+('v_smg_d/v_smg_d' if a=='d' else 'v_smg_a/v_smg_a')); p='weapon|submachinegun|weapon|-|'; j=int(v)-1; g=[]
        if a=='f': g=[s.slot(s.free(R+'stand\\'),PF)]; i=sS(1,2,4,6)+g; f=sS(1,4)+g
        for m,l in(('medium|ready|calm',c),('medium|ready|tense',t)):
            for q in('|-','|sgt'): s.pool(p+m+q,rot(l,j%len(l)))
        s.pool(p+'stop|ready|calm|-',rot(i,j%len(i)))
        if f: s.pool(p+'stop|ready|tense|-',(rot(f,j%len(f)) if v=='1' else sT))
        if p+'fast|ready|tense' in s.D: s.pool(p+'fast|ready|tense',RTN)
        stops(s,p,'Matrix\\SMG\\JogToStand',sb,sk if v=='2' else None,up=a=='f'); k=kneelaim(s,p) if v=='2' else 0
        for q,e in s.D.items():
            m=T.motion(e)
            z=re.search(r'weapon\|-\|(slow|medium|fast)\|(ready\|tense)?',q)   # same clock as the legs, so arms and steps go together
            if m and len(m[5])>4 and z: st_=1. if a in 'fd' else STEP[v]; coef(m,lambda x:x*st_ if z[1]=='slow' else {'medium':.25,'fast':.15}[z[1]]*st_*(.8 if a=='w' and z[1]=='medium' and z[2] else 1.))
        n='v_smg_'+a+(v if a not in 'fd' else ''); s.out(n); print(n,'kneeling shots',k,len(s.rep),'stops')
print('no kneeling version:',len(MISS),sorted(MISS)[:40])
# ---- pistol ----
for n in 'okt':
    s=Set(U+'v_pistol_%s/v_pistol_%s'%(n,n)); p='weapon|pistol|weapon|-|'; stops(s,p,None,{'medium':'Matrix\\Pistol\\Trans\\Jog2Crouch','fast':'Matrix\\Pistol\\Trans\\Run2Crouch','v_fast':'Matrix\\Pistol\\Trans\\Sprint2Crouch'},None); s.out('v_pistol_'+n)
# ---- special guns ----
G=lambda d,h:Set({x.split('.')[-1]:rd(x) for x in glob.glob('/tmp/wpn/art/armies/'+d+'.rg[amo]')}|{x.split('.')[-1]:rd(x) for x in glob.glob(h)})
s=G('common/weapons/flamethrowers/flamethrowers','/tmp/wx/flamethrowers.*'); p='weapon|flamethrower|weapon|-|'; fl=lambda h,*l:[R+'crouch\\medium\\tense_idles\\hub_%s\\%02d'%(h,x) for x in l]
s.pool(p+'medium|ready|calm',fl('b',1,2,3)); s.pool(p+'medium|ready|tense',fl('a',1,2,3))
stops(s,p,None,{'medium':'Matrix\\Flamethrower\\Jog2Crouch','fast':'Matrix\\Flamethrower\\Run2Crouch'},None); s.out('v_flame'); print('flame',sorted(s.f),s.rep)
s=G('common/weapons/bazooka/bazooka','/tmp/wx/bazooka.*'); p='weapon|bazooka|weapon|-|'; bz=lambda k,h,*l:[R+k+'\\medium\\idles\\hub_%s\\%02d'%(h,x) for x in l]
mo=copy.deepcopy(T.motion(s.D[p+'fast|ready|calm|01']))
for m,l in(('calm',bz('stand','a',1,2,3)),('tense',bz('crouch','b',1,2,3))):
    e=s.D[p+'medium|ready|'+m]; y=next(iter(T.leaves(e))); k=T.motion(y); k[5]=mo[5]; rename(k,s.ok(l[0])); y.__setitem__(5,y[5])
    for x_,q in enumerate(l[1:]): z=copy.deepcopy(y); z[3]=b'v24_%d\0'%x_; rename(T.motion(z),s.ok(q)); e[5].append(z)
    rnd(e)
s.pool(p+'stop|-|ready|tense',[R+'kneel\\stop\\tense_idles\\hub_a\\%02d'%x for x in(1,3,2)])
for q,e in s.D.items():   # he shoots from the knee
    k=T.motion(e)
    if q.startswith(p+'stop|-|aim|') and k and len(k[5])>4:
        a=name(k); z=next((x for x in(re.sub('Stand_|Crouch_','Kneel_',a),re.sub(r'\\(crouch|stand)\\stop',r'\\kneel\\stop',a).replace('piat_stand','pait_kneel')) if x!=a and x.lower() in s.an),None); print('  bazooka',a,'->',z); z and rename(k,z)
for sp,x in zip(SP3,('Jog','Run','Sprint')):
    s.cut(p,sp,'stop'); S_=subs(s,p,sp)
    for f in S_ or['']:
        for z in('stop|-|ready|calm','stop|-|ready|tense','stop|-|aim'):
            if f=='ready|calm' and z.endswith('calm'): s.trans(p,sp+'|'+f,z,None,.35,.35)
            else: s.trans(p,sp+('|'+f if f else ''),z,'Matrix\\%sToKneel'%('Run' if x=='Jog' and 'matrix\\jogtokneel' not in s.an else x),.08,.15)
s.out('v_baz'); print('bazooka',len(s.rep))
s=G('german/weapons/mg42_light/mg42_light','/tmp/w1/ArtGermanEF__art__armies__german__weapons__mg42_light__mg42_light.*'); p='weapon|mg42-light|weapon|-|'
src=s.an[(R+'stand\\stop\\calm_idles\\hub_b\\01').lower()]; sl=s.slot(s.free(R+'stand\\'),src,merge([(chrc(src),lambda x:not re.search('leg[12a]|legtoe|legankle|pelvis',x) or 'bipod' in x,False)]))
y=next(iter(T.leaves(s.D[p+'medium|ready|calm']))); k=T.motion(y); k[5]=T.motion(s.D[p+'stop|ready|calm|hubb|1'])[5]; rename(k,sl)
stops(s,p,None,{'medium':'Matrix\\LMG\\Trans\\Jog2Crouch','fast':'Matrix\\LMG\\Trans\\Run2Crouch','v_fast':'Matrix\\LMG\\Trans\\Sprint2Crouch'},None); s.out('v_mg'); print('mg',sl,sorted(s.f),len(s.rep))
pickle.dump(F,open('/tmp/energy1824.pkl','wb')); print(len(F),'files',sum(map(len,F.values()))>>20,'MB')
