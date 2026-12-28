import numpy as np
"""1.8.24: the movements of the preview video (17 scenes) as movement sets of the game. Calm look and fight look are separate again, every army has its own ways of holding the gun and its own idles,
calm men stop standing, fighting men brake hard / go down on a knee; officer, elite and special guns have their own. All movements are the game's own. Output /tmp/energy1835.pkl"""
import sys,pickle,struct,copy,re,os,glob; sys.path[:0]=['/work/asset','/work']
import trees169 as T, dual as DU; ck=T.ck; nm=T.nm
U='/tmp/uu/data/art/armies/c4a1f7de92b84f0d8e6b35a07c1d2f94/soldiers/'; B='/work/files/Company of Heroes 2/_to_delete/'; OUT='art/armies/7e3d90b4c15a4f86a2d85b0f9c61e7d3/soldiers/'
STEP={'1':.95,'2':1.05}; R='ready\\'
rd=lambda f:open(f,'rb').read(); name=lambda k:k[5][4:4+struct.unpack_from('<I',k[5])[0]].decode('latin1')
def rename(k,s): l=struct.unpack_from('<I',k[5])[0]; k[5]=struct.pack('<I',len(s))+s.encode('latin1')+k[5][4+l:]
def coef(k,f):
    i=k[5].find(b'\x08\0\0\0velocity')
    if i<0: return
    i+=16; v=struct.unpack_from('<f',k[5],i)[0]; k[5]=k[5][:i]+struct.pack('<f',f(v))+k[5][i+4:]
def walk(X,p=''):
    for e in X:
        if e[1]==b'NODE': q=(p+'|' if p else '')+nm(e); yield q,e; yield from walk(e[5],q)
import dual as DW
def _q(x,c,t):
    """rotations of one bone at the moments t"""
    o,d=x; w={3:4,4:7,5:12}[c[1]]; f=np.frombuffer(d,'<f4',w*c[2],c[3]).reshape(-1,w)[:,:4].astype(float); T_=np.frombuffer(d,'<f4',c[2],c[4]).astype(float)
    for a in range(1,len(f)):
        if f[a]@f[a-1]<0: f[a]=-f[a]
    q=np.stack([np.interp(t,T_,f[:,a]) for a in range(4)],1) if len(f)>1 else np.repeat(f,len(t),0); return q/np.linalg.norm(q,axis=1)[:,None]
def _mul(a,b): x,y,z,w=np.moveaxis(a,-1,0); X,Y,Z,W=np.moveaxis(b,-1,0); return np.stack([w*X+x*W+y*Z-z*Y,w*Y-x*Z+y*W+z*X,w*Z+x*Y-y*X+z*W,w*W-x*X-y*Y-z*Z],-1)
_inv=lambda q:q*np.array([-1,-1,-1,1.])
def _mean(q): m=q.mean(0); return m/np.linalg.norm(m)
def _pow(q,g):
    q=q*np.where(q[...,3:]<0,-1,1); a=np.arccos(np.clip(q[...,3:],-1,1)); v=q[...,:3]/np.maximum(np.sin(a),1e-9); return np.concatenate([v*np.sin(a*g),np.cos(a*g)],-1)
def _wide(q): m=_mean(q); return np.degrees(2*np.arccos(np.clip(abs(q@m),0,1))).max()
NAT={}; SW=[]; GRID=np.linspace(0,1,37); RUN_=re.compile(r'^ready\\(stand|crouch)\\medium\\'); TOP_='bone:metarig_'
def swing(s,n):
    """1.8.27: the carrying poses held the chest nearly still (about 5 degrees) on running legs; the free run of the game swings it about 17. The swing of that run goes back in, same moment of the step; the head stays calm, gun and hands hang on the chest and move with it"""
    if not re.match(r'v_(rifle|smg)_',n): return
    k_=0; REST={z[0]:z[2].T for z in DW.skel(s.f['rgm'])}
    for e in DW.walk(s.A,b'ANIM'):
        a=nm(e); m=RUN_.match(a)
        if not m or 'to_hub' in a or '_2_hub' in a or 'trans' in a: continue
        h=next(DW.walk(e[5],b'CHRC'),None)
        if h is None: continue
        o,d=x=DW.chans(h[5]); C={c[0]:c for c in o}
        if any(TOP_+b not in C for b in('spine1','spine2','ribcage','neck1')) or C[TOP_+'spine1'][2]<5: continue
        L=lambda b:_q(x,C[TOP_+b],GRID) if C[TOP_+b][2] else np.repeat(DW.m2q(REST['metarig_'+b])[None],37,0); s1,s2,rb,nk=map(L,('spine1','spine2','ribcage','neck1')); old=_wide(s2)
        if old>16: continue
        if m[1] not in NAT:
            y=DW.chans(next(DW.walk(BS.an['ready\\%s\\medium\\forward'%m[1]][5],b'CHRC'))[5]); NAT[m[1]]=_q(y,next(c for c in y[0] if c[0]==TOP_+'spine2'),GRID)
        volk='_k' in n
        if volk: h[5]=_lean(h[5],DW.skel(s.f['rgm']),np.full(37,13. if m[1]=='stand' else 13.)); o,d=x=DW.chans(h[5]); C={c[0]:c for c in o}; s1=L('spine1')
        nat=NAT[m[1]]; g=(1.45 if volk else 1.)*(1.1 if m[1]=='stand' else 1.45)*(1.12 if n.endswith('2') else 1.)*(1.1 if '_w' in n or volk else 1.); dl=_pow(_mul(nat,_inv(_mean(nat))),g); new=_mul(dl,np.repeat(_mean(s2)[None],37,0))
        Ro=_mul(_mul(s1,s2),rb); Rn=_mul(_mul(s1,new),rb); nn=_mul(_pow(_mul(_inv(Rn),Ro),.75),nk); d=bytearray(d)
        if not(np.isfinite(new).all() and np.isfinite(nn).all() and np.isfinite(old)): continue   # written in another way; already alive in the game
        for b,q in(('spine2',new),('neck1',nn)):
            q=q.copy()
            for r in range(1,37):
                if q[r]@q[r-1]<0: q[r]=-q[r]
            while len(d)%16: d+=b'\0'
            p0=len(d); d+=q.astype('<f4').tobytes(); p1=len(d); d+=GRID.astype('<f4').tobytes(); C[TOP_+b][1:]=[3,37,p0,p1,C[TOP_+b][5]]
        while len(d)%16: d+=b'\0'
        h[5]=struct.pack('<2I',len(o),len(d))+b''.join(struct.pack('<I',len(c[0]))+c[0].encode('latin1')+struct.pack('<4If',*c[1:]) for c in o)+bytes(d); k_+=1
        if volk: h[5]=pump(h[5],DW.skel(s.f['rgm']),m[1],11.)
        SW.append((n,a,old,_wide(new)))
    print('  swing',n,k_,'moves; chest from %.0f to %.0f degrees'%tuple(np.median([z[2:] for z in SW if z[0]==n],0)) if k_ else '')
def _ax(deg): a=np.radians(np.asarray(deg,float))/2; z=np.zeros_like(a); return np.stack([np.sin(a),z,z,np.cos(a)],-1)   # turn over the shoulders' line: + leans forward
def _lean(x,S,deg,t=None):
    """1.8.28: tips the whole upper body forward or back over the hips; deg = one value for every moment"""
    t=GRID if t is None else t; o,d=DW.chans(x); C={c[0]:c for c in o}; R_={z[0]:z[2].T for z in S}; g=lambda b:_q((o,d),C[TOP_+b],t) if TOP_+b in C and C[TOP_+b][2] else np.repeat(DW.m2q(R_['metarig_'+b])[None],len(t),0)
    P=g('pelvis'); s1=_mul(_mul(_inv(P),_mul(_ax(deg),P)),g('spine1')); return _put(o,d,{'spine1':s1})
def _put(o,d,Q):
    C={c[0]:c for c in o}; d=bytearray(d)
    for b,q in Q.items():
        q=q.copy(); assert np.isfinite(q).all()
        for r in range(1,len(q)):
            if q[r]@q[r-1]<0: q[r]=-q[r]
        while len(d)%16: d+=b'\0'
        if TOP_+b not in C: o.append([TOP_+b,3,0,0,0,1.]); C[TOP_+b]=o[-1]
        p0=len(d); d+=q.astype('<f4').tobytes(); p1=len(d); d+=np.linspace(0,1,len(q)).astype('<f4').tobytes(); C[TOP_+b][1:]=[3,len(q),p0,p1,C[TOP_+b][5]]
    while len(d)%16: d+=b'\0'
    return struct.pack('<2I',len(o),len(d))+b''.join(struct.pack('<I',len(c[0]))+c[0].encode('latin1')+struct.pack('<4If',*c[1:]) for c in o)+bytes(d)
def _bob(x,k):
    """more weight in the step: the hips drop and rise further"""
    o,d=DW.chans(x); d=bytearray(d); c=next((c for c in o if c[0]==TOP_+'pelvis' and c[1]==4 and c[2]>5),None)
    if c is None: return x,0
    f=np.frombuffer(d,'<f4',7*c[2],c[3]).reshape(-1,7).copy(); y=f[:,5]; f[:,5]=y.mean()+(y-y.mean())*k-.008; d[c[3]:c[3]+28*c[2]]=f.astype('<f4').tobytes()
    return struct.pack('<2I',len(o),len(d))+b''.join(struct.pack('<I',len(c[0]))+c[0].encode('latin1')+struct.pack('<4If',*c[1:]) for c in o)+bytes(d),1
G97=np.linspace(0,1,97); YB={}
def _pos(x,c,t):
    o,d=x; f=np.frombuffer(d,'<f4',7*c[2],c[3]).reshape(-1,7)[:,4:7].astype(float); T_=np.frombuffer(d,'<f4',c[2],c[4]).astype(float); return np.stack([np.interp(t,T_,f[:,a]) for a in range(3)],1) if len(f)>1 else np.repeat(f,len(t),0)
def _put2(o,d,Q):
    """whole tracks: turn, or turn and place"""
    C={c[0][5:]:c for c in o}; d=bytearray(d)
    for b,(q,ps) in Q.items():
        q=q.copy(); assert np.isfinite(q).all()
        for r in range(1,len(q)):
            if q[r]@q[r-1]<0: q[r]=-q[r]
        while len(d)%16: d+=b'\0'
        p0=len(d); d+=(q if ps is None else np.concatenate([q,ps],1)).astype('<f4').tobytes(); p1=len(d); d+=np.linspace(0,1,len(q)).astype('<f4').tobytes(); C[b][1:]=[3 if ps is None else 4,len(q),p0,p1,C[b][5]]
    while len(d)%16: d+=b'\0'
    return struct.pack('<2I',len(o),len(d))+b''.join(struct.pack('<I',len(c[0]))+c[0].encode('latin1')+struct.pack('<4If',*c[1:]) for c in o)+bytes(d)
def sprint(s,w=.8,off=-.375):
    """1.8.30: the strides of the real sprint inside the run the squad uses all the time; same moment of every step, so the arms stay in time"""
    n=0
    for e in list(DW.walk(s.A,b'ANIM')):
        m=re.fullmatch(r'(?i)ready\\(stand|crouch)\\medium\\(forward|left45|left90|right45|right90)',nm(e))
        if not m: continue
        h=next(DW.walk(e[5],b'CHRC')); o,d=x=DW.chans(h[5]); y=DW.chans(next(DW.walk(s.an['ready\\stand\\v_fast\\'+m[2].lower()][5],b'CHRC'))[5]); Y={c[0]:c for c in y[0]}; Q={}; t2=(G97+off)%1.; t2[-1]=t2[0]
        for c in o:
            b=c[0][5:]
            if not re.match(r'metarig_(pelvis|[lr]leg)',b) or c[0] not in Y or c[1] not in(3,4) or Y[c[0]][1] not in(3,4) or not c[2] or not Y[c[0]][2]: continue
            a,z=_q(x,c,G97),_q(y,Y[c[0]],t2); q=_mul(a,_pow(_mul(_inv(a),z),w)); ps=None
            if c[1]==4: ps=_pos(x,c,G97); ps=ps*(1-w)+(_pos(y,Y[c[0]],t2) if Y[c[0]][1]==4 else ps)*w
            Q[b]=(q,ps)
        assert 'metarig_pelvis' in Q and 'metarig_lleg1' in Q and len(Q)>=8,(nm(e),sorted(Q)); h[5]=_put2(o,d,Q); n+=1
        if m[2].lower()=='forward': v=Q['metarig_pelvis'][1][:,1]; YB[m[1].lower()]=(v-v.mean())/np.abs(v-v.mean()).max()
    print('sprint strides in',n,'runs; hips move',{k:1 for k in YB}); assert n==10
def pump(x,S,md,deg):
    """gun and both arms go up and down together with every step, about the line through the shoulders, so the hands stay on the gun"""
    o,d=X=DW.chans(x); C={c[0][5:]:c for c in o if c[0].startswith('bone:')}; N=[z[0] for z in S]; W={}
    for b,p,rr,tt in S:
        c=C.get(b); q=_q(X,c,G97) if c and c[2] else np.repeat(DW.m2q(rr.T)[None],97,0); ps=_pos(X,c,G97) if c and c[2] and c[1]==4 else np.repeat(tt[None],97,0)
        if p>=0: P,O=W[N[p]]; ps=O+_rot(P,ps); q=_mul(P,q)
        W[b]=(q,ps)
    y=np.interp((G97-.03)%1.,G97,YB[md]); a=y*deg; L=W['metarig_larmupper1'][1]; R_=W['metarig_rarmupper1'][1]; ax=L-R_; ax/=np.linalg.norm(ax,axis=1)[:,None]; ax*=np.where(ax[:,:1]<0,1,-1); h=np.radians(a)/2; K=np.concatenate([ax*np.sin(h)[:,None],np.cos(h)[:,None]],1); mid=(L+R_)/2; Q={}
    for b in('metarig_larmupper1','metarig_rarmupper1','rifle_bone'):
        if b not in C: return x
        P,O=W[N[S[N.index(b)][1]]]; q,ps=W[b]; Q[b]=(_mul(_inv(P),_mul(K,q)),_rot(_inv(P),mid+_rot(K,ps-mid)-O) if b=='rifle_bone' else (_pos(X,C[b],G97) if C[b][1]==4 else None))
    return _put2(o,d,Q)
def _rot(q,v): u_=q[:,:3]; return v+2*np.cross(u_,np.cross(u_,v)+q[:,3:]*v)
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
        swing(s,n)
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
def stops(*a,**k): pass
def kneelaim(*a): return 0
_c=coef
def coef(k,f): _c(k,f)
# ---- legs ----
for n,arm,c in(('b1','',.95),('b2','',1.05),('bw1','w',.95),('bw2','w',1.05),('bk1','k',.95),('bk2','k',1.05),('bf','f',1.)):
    s=base(); p='base|common|'; s.step(1.)
    for q,e in s.D.items():
        k=T.motion(e)
        if q.startswith(p) and k and len(k[5])>4 and re.search(r'\|(slow|medium|fast)\|',q): coef(k,lambda v:v*c)
    if 0: k=T.motion(s.D[p+'medium|ready|tense']); rename(k,s.ok('Matrix\\Base\\Ready\\Crouch_Fast')); coef(k,lambda v:v*.8)   # OKW: the long strides of the fast run
    if arm=='f': rename(T.motion(s.D[p+'medium|ready|tense']),s.ok('Matrix\\Base\\Ready\\Stand_Medium'))                             # officer: upright also in a fight
    stops(s,p,R+'trans\\stand\\jog_2_stand',{'medium':'Matrix\\Base\\Trans\\Jog2Crouch','fast':'Matrix\\Base\\Trans\\Run2Crouch','v_fast':'Matrix\\Base\\Trans\\Sprint2Crouch'},{x:'Matrix\\Base\\Trans\\'+y+'2Kneel' for x,y in zip(SP3,('Jog','Run','Sprint'))} if n in('b2','bw2') else None,up=arm=='f')
    if arm=='k':
        sprint(s,w=0.)   # 1.8.35: normal jog strides again, the long sprint strides looked like slow motion
        for e in s.mt[5]:   # legs brake at once
            if e[1]==b'TRNS' and paths(e)==(p+'medium',p+'stop'):
                q_=next(x for x in e[5] if x[1]==b'DATA'); b_=q_[5]; assert b_[-13:-9]==struct.pack('<f',.3) and b_[-4:]==struct.pack('<f',.3),b_[-13:]; q_[5]=b_[:-13]+struct.pack('<f',.12)+b_[-9:-4]+struct.pack('<f',.2); print('leg brake quicker')
        have={paths(e) for e in s.mt[5] if e[1]==b'TRNS'}; print('leg starts there:',[z for z in have if z[0]==p+'stop'])
        for z_ in('medium','fast','v_fast'):
            if p+z_ in s.D and (p+'stop',p+z_) not in have: s.trans(p,'stop',z_,None,.1,.1)   # 1.8.32: legs step at once instead of gliding half a second in a slow blend
        for q,e in s.D.items():   # longer strides: fewer of them for the same way (jog .25, sprint in between)
            k_2=T.motion(e)
            if re.search(r'common\|medium\|',q) and k_2 and len(k_2[5])>4: _c(k_2,lambda v:v*1.12)   # 1.8.35: quick steps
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
RIF['k']=RIF['w']; KNT=KT('a2','a1','a3','a4'); rot=lambda l,n:l[n:]+l[:n]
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
        s.pool(p+'medium|ready|calm',rot(c,j%len(c))); s.pool(p+'medium|ready|tense',rot(t,j%len(t))); s.pool(p+'stop|ready|calm|-',rot(i,j%len(i))); s.pool(p+'stop|ready|tense|-',rot(f,j%len(f)))
        h=s.an[rot(c,j%len(c))[0].lower()]; sl=s.slot(s.free(R+'stand\\'),J2S,merge([(chrc(J2S),lambda x:LEG.search(x),False),(chrc(h),lambda x:x.startswith('bone:') and not re.search('bone:(rig|ctrl|helper)|leg|toe|pelvis',x),True)]))
        s.trans(p,'medium|ready|calm','stop|ready|calm',sl,.2,.2); s.trans(p,'medium|ready|tense','stop|ready|tense','Matrix\\JogToCrouch',.2,.2)   # the same two stops, with the same soft change, that the game's submachine guns have
        if a=='k':   # 1.8.28 Volksgrenadiers: they push off with the body ahead and brake with the body behind; the game itself has no push off at all
            S_=DW.skel(s.f['rgm']); t_=GRID; bump=lambda top,at:top*np.where(t_<at,np.sin(t_/at*np.pi/2),np.cos((t_-at)/(1-at)*np.pi/2)); busy={s.sl.lower()}
            fr=lambda:next(nm(c_) for c_ in s.X if c_[1]==b'ANIM' and nm(c_).startswith(R+'stand\\') and not s.used(nm(c_)) and nm(c_).lower() not in busy and nm(c_).lower() not in {name(T.motion(e)).lower() for e in s.D.values() if T.motion(e) and len(T.motion(e)[5])>4})
            z=next(DW.walk(s.an[sl.lower()][5],b'CHRC')); z[5]=_lean(z[5],S_,bump(-7.,.4))
            j2c=s.an[(R+'transitions\\crouch\\jog_2_crouch')]; n2=fr(); s.slot(n2,j2c,_lean(chrc(j2c),S_,bump(-9.,.35))); busy.add(n2.lower()); s.sl=sl
            tm=[e for e in s.mt[5] if e[1]==b'TRNS' and paths(e)==(p+'medium|ready|tense',p+'stop|ready|tense')]; assert len(tm)==1; rename(next(x for x in tm[0][5] if x[1]==b'MOTN'),s.ok(n2))
            for md in('calm','tense'): s.trans(p,'stop|ready|'+md,'medium|ready|'+md,None,.12,.12)   # 1.8.32: the body goes into the leaning, swinging run right away
            kn=v=='2'   # 1.8.33: dash, brake low, gun up while braking; every second man goes down on a knee and fights there
            if kn: s.pool(p+'stop|ready|tense|-',KNT); print('  kneeling fight poses',kneelaim(s,p),sorted(MISS)[:6])
            for z_ in('stop|aim','stop|ready|tense'):
                for f_ in('medium|ready|tense','medium|ready|calm'):
                    if z_=='stop|ready|tense' and f_.endswith('calm'): continue
                    s.cut(p,f_,z_); s.trans(p,f_,z_,'Matrix\\JogToKneel' if kn else 'Matrix\\JogToCrouch',.12,.15)
                if kn: s.cut(p,z_,'medium|ready|tense'); s.trans(p,z_,'medium|ready|tense','Matrix\\KneelToJog',.1,.12)
                else: s.cut(p,z_,'medium|ready|tense'); s.trans(p,z_,'medium|ready|tense',None,.12,.12)
            s.sl=sl
        k=0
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
    for v in('12' if a!='f' else '1'):
        s=Set(U+('v_smg_d/v_smg_d' if a=='d' else 'v_smg_a/v_smg_a')); p='weapon|submachinegun|weapon|-|'; j=int(v)-1; g=[]
        if a=='f': g=[s.slot(s.free(R+'stand\\'),PF)]; i=sS(1,2,4,6)+g; f=sS(1,4)+g
        for m,l in((('medium|ready|tense',t),) if a=='e' else ()):
            for q in('|-','|sgt'): s.pool(p+m+q,rot(l,j%len(l)))
        if a=='f':   # upright in a fight too, with the moving arms of the calm run
            for q in('|-','|sgt'): s.pool(p+'medium|ready|tense'+q,[name(T.motion(y)) for y in T.leaves(s.D[p+'medium|ready|calm|-'])])
        s.pool(p+'stop|ready|calm|-',rot(i,j%len(i)))
        if f: s.pool(p+'stop|ready|tense|-',rot(f,j%len(f)))
        if 0: s.pool(p+'fast|ready|tense',RTN)
        stops(s,p,'Matrix\\SMG\\JogToStand',sb,sk if v=='2' else None,up=a=='f'); k=0
        for q,e in s.D.items():
            m=T.motion(e)
            z=re.search(r'weapon\|-\|(slow|medium|fast)\|(ready\|tense)?',q)   # same clock as the legs, so arms and steps go together
            if m and len(m[5])>4 and z: st_=1. if a=='f' else STEP[v]; coef(m,lambda x:x*st_)
        n='v_smg_'+a+(v if a!='f' else ''); s.out(n); print(n,'kneeling shots',k,len(s.rep),'stops')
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
s.out('v_baz'); print('bazooka',len(s.rep))
s=G('german/weapons/mg42_light/mg42_light','/tmp/w1/ArtGermanEF__art__armies__german__weapons__mg42_light__mg42_light.*'); p='weapon|mg42-light|weapon|-|'
src=s.an[(R+'stand\\stop\\calm_idles\\hub_b\\01').lower()]; sl=s.slot(s.free(R+'stand\\'),src,merge([(chrc(src),lambda x:not re.search('leg[12a]|legtoe|legankle|pelvis',x) or 'bipod' in x,False)]))
y=next(iter(T.leaves(s.D[p+'medium|ready|calm']))); k=T.motion(y); k[5]=T.motion(s.D[p+'stop|ready|calm|hubb|1'])[5]; rename(k,sl)
stops(s,p,None,{'medium':'Matrix\\LMG\\Trans\\Jog2Crouch','fast':'Matrix\\LMG\\Trans\\Run2Crouch','v_fast':'Matrix\\LMG\\Trans\\Sprint2Crouch'},None); s.out('v_mg'); print('mg',sl,sorted(s.f),len(s.rep))
F[OUT+'p_mp40_f/p_mp40_f.rgm']=open('/tmp/p_mp40_f.rgm','rb').read()   # its rifle bone hangs on the chest like in every rifle of the game
K_='/work/van/art/armies/german/weapons/rifle_kar98/rifle_kar98.rgm'; b_=rd('/tmp/an/q/art/armies/german/weapons/rifle_kar98/rifle_kar98.rgo'); o1,n1=b'kar98_tracer',b'vplus_tracer'; o2=b'fx_weapons\\tracer_beams\\rifle_tracer\\rifle_tracer_german'; n2=b'fx_weapons\\tracer_beams\\rifle_tracer\\vplus_thin_tracer_1'; assert len(o2)==len(n2) and b_.count(o1)==1 and b_.count(o2)==1,(len(o2),len(n2),b_.count(o1),b_.count(o2))
F[OUT+'p_kar98_v/p_kar98_v.rgm']=rd(K_); F[OUT+'p_kar98_v/p_kar98_v.rgo']=b_.replace(o1,n1).replace(o2,n2)
fx=__import__('base64').b64decode(open('/tmp/rifle_tracer.b64').read()); w0=struct.pack('<2f',.15,.15); assert len(fx)==573 and fx.count(w0)==1,(len(fx),fx.count(w0)); F['art/fx/fx_weapons/tracer_beams/rifle_tracer/vplus_thin_tracer_1.bfx']=fx.replace(w0,struct.pack('<2f',.12,.12))
pickle.dump(F,open('/tmp/energy1835.pkl','wb')); print(len(F),'files',sum(map(len,F.values()))>>20,'MB')
