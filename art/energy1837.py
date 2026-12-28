"""1.8.37, on top of 1.8.35: (1) a killed man falls the way the bullet pushes him (the game's own eight directions, also when he stands), (2) Volksgrenadiers stop, go down and aim in about .35-.4 s (was .5-.73),
(3) sizes of the hit effects, (4) a small blood puff under the name that the game's own blood action uses (that file is empty in the game)."""
import sys,pickle,re,struct; sys.path[:0]=['/home/claude/asset','/home/claude']
import trees169 as T,impact37 as I; ck=T.ck; nm=T.nm
F=pickle.load(open('/tmp/energy1837t.pkl','rb')); O='art/armies/7e3d90b4c15a4f86a2d85b0f9c61e7d3/soldiers/'
def nodes(X,p=''):
    for e in X:
        if e[1]==b'NODE': q=(p+'|' if p else '')+nm(e); yield q,e; yield from nodes(e[5],q)
low=[]
for k in sorted(F):
    m=re.fullmatch(re.escape(O)+r'(v_b\w+)/\1\.rgo',k)
    if not m or m[1]=='v_baz': continue
    b=F[k]; L=ck.parse(b); t,_=T.nodes_of(L); N={q.replace('<rootnode>|',''):e for q,e in nodes(t)}; P='death|dead|custom'
    lo,sn,cu=N[P+'|low'],N[P+'|sniper_death'],N[P]; c=next(x for x in lo[5] if x[1]==b'CNBP'); S=lambda x:struct.pack('<I',len(x))+x
    old=struct.pack('<I',3)+b'\0'+S(b'death_intensity')+struct.pack('<fI',30.,2); assert c[5].count(old)==1,(k,c[5]); c[5]=c[5].replace(old,struct.pack('<I',2)+b'\0'+S(b'reaction')+S(b'sniped_death'))   # 1.8.39: a man who stands is killed with one of the 8 ordinary falls
    X=cu[5]; i=next(j for j,x in enumerate(X) if x is sn); X.remove(lo); X.insert(i,lo)
    for w in('|stopped','|motion'):
        f=next(x for x in N[P+'|sniper_death'+w][5] if x[1]==b'INFO'); assert f[5][:4]==struct.pack('<I',1); f[5]=struct.pack('<I',2)+f[5][4:]     # any of the falls, not always the first
    e=b[:36]+ck.ser(L); F[k]=e; low.append(m[1]); assert ck.ser(ck.parse(e))==e[36:]
print('falls by direction:',low)
Q=re.compile(r'(trans_)?jog_(2|to|left45_to|left90_to|right45_to|right90_to)_(crouch|kneel)$'); U=re.compile(r'kneel_(to|2)_jog$')
for n,(a,u) in {'v_bk1':(.36,.24),'v_bk2':(.40,.26),'v_rifle_k1':(.38,.24),'v_rifle_k2':(.40,.26)}.items():
    c=[]
    for x in('rga','rgo'):
        k=O+n+'/'+n+'.'+x; b=F[k]; L=ck.parse(b); s=0
        def go(X):
            global s
            for e in X:
                if e[1]==b'ANIM' and e[5] and isinstance(e[5],list) and e[5][0][1]==b'CMPS':
                    w=nm(e).lower().split('\\')[-1]; z=a if Q.search(w) else u if U.search(w) else None   # 1.8.39: run to crouch and kneel have their full length again (momentum)
                    if z and 'prone' not in nm(e).lower():
                        i=next(y for y in e[5][0][5] if y[1]==b'INFO'); o=struct.unpack_from('<f',i[5])[0]; assert .2<o<1.5,(w,o); i[5]=struct.pack('<f',min(z,o))+i[5][4:]; c.append((w,round(o,2),z))
                elif e[0]==b'FOLD' and isinstance(e[5],list): go(e[5])
        go(L); e=b[:36]+ck.ser(L); assert len(e)==len(b); F[k]=e
    assert c,n; print(n,len(c),c[:14])
# 1.8.43: officers run with the legs, starts and stops of their men (v_bk1), but stay upright at a jog in a fight
for k in [k for k in F if k.startswith(O+'v_bk1/v_bk1.')]: F[k.replace('v_bk1','v_bkf')]=F[k]
k=O+'v_bkf/v_bkf.rgo'; b=F[k]; L=ck.parse(b); t,_=T.nodes_of(L); n_=0
for q,e in nodes(t):   # 1.8.44: upright at every speed, in a fight too
    m=re.fullmatch(r'base\|common\|(slow|medium|fast)\|(ready\|tense|aim\|crouch)',q.replace('<rootnode>|',''))
    if m: T.setmo(e,'Matrix\\Base\\'+('Aim' if m[2]=='aim|crouch' and m[1]!='fast' else 'Ready')+'\\Stand_'+m[1].capitalize()); n_+=1
F[k]=b[:36]+ck.ser(L); assert n_==6; print('officer legs',n_)
# 1.8.45: officers hold their gun upright and calm at every speed (one gun, two guns, rifle, pistol); their legs are v_bkf
def upright(a,d):
    for k in [k for k in F if k.startswith(O+a+'/'+a+'.')]: F[k.replace(a,d)]=F[k]
    k=O+d+'/'+d+'.rgo'; b=F[k]; L=ck.parse(b); t,_=T.nodes_of(L); H=[(q.replace('<rootnode>|',''),T.motion(e)) for q,e in nodes(t)]; H=[(q,m) for q,m in H if m and len(m[5])>4]; w=lambda m:b'stand' in m[5].lower(); c={}
    for sp in('slow','medium','fast'):
        good=[bytes(m[5]) for q,m in H if '|%s|ready|calm'%sp in q and w(m) and not re.search(r'to_?hub|_to_|_2_',m[5].decode('latin1'))]
        bad=[m for q,m in H if ('|%s|ready|calm'%sp in q or '|%s|ready|tense'%sp in q or sp=='fast' and '|fast|aim' in q and 'pistol' in a) and not w(m)]
        for i_,m in enumerate(bad if good else []): m[5]=good[i_%len(good)]
        c[sp]=(len(good),len(bad))
    F[k]=b[:36]+ck.ser(L); assert ck.ser(ck.parse(F[k]))==F[k][36:]; print('officer arms',a,'->',d,c)
for a_,d_ in(('v_smg_f','v_smg_f'),('v_smg_d1','v_smg_df'),('v_rifle_k1','v_rifle_f'),('v_pistol_o','v_pistol_o'),('v_pistol_k','v_pistol_f')): upright(a_,d_)
F.update(I.F); d=open(I.R+'flesh/flesh_bullet_hit_mist_00.bfx','rb').read(); F['art/fx/fx_hit/flesh/flesh_bullet_hit_combo_spray_00.bfx']=I.scale(d,.8)[0]
pickle.dump(F,open('/tmp/energy1837.pkl','wb')); print(len(F))
