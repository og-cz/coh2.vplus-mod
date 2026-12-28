"""1.8.37, on top of 1.8.35: (1) a killed man falls the way the bullet pushes him (the game's own eight directions, also when he stands), (2) Volksgrenadiers stop, go down and aim in about .35-.4 s (was .5-.73),
(3) sizes of the hit effects, (4) a small blood puff under the name that the game's own blood action uses (that file is empty in the game)."""
import sys,pickle,re,struct; sys.path[:0]=['/work/asset','/work']
import trees169 as T,impact37 as I; ck=T.ck; nm=T.nm
F=pickle.load(open('/tmp/energy1837t.pkl','rb')); O='art/armies/7e3d90b4c15a4f86a2d85b0f9c61e7d3/soldiers/'
def nodes(X,p=''):
    for e in X:
        if e[1]==b'NODE': q=(p+'|' if p else '')+nm(e); yield q,e; yield from nodes(e[5],q)
low=[]
for k in sorted(F):
    m=re.fullmatch(re.escape(O)+r'(v_b\w+)/\1\.rgo',k)
    if not m or m[1]=='v_baz': continue
    b=F[k]; L=ck.parse(b); t,_=T.nodes_of(L); n=0
    for q,e in nodes(t):
        if q.replace('<rootnode>|','')=='death|dead|custom|low':
            c=next(x for x in e[5] if x[1]==b'CNBP'); w=b'death_intensity'+struct.pack('<f',30.); assert c[5].count(w)==1; c[5]=c[5].replace(w,b'death_intensity'+struct.pack('<f',-1.)); n+=1
    assert n==1,(k,n); e=b[:36]+ck.ser(L); assert len(e)==len(b); F[k]=e; low.append(m[1])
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
                    w=nm(e).lower().split('\\')[-1]; z=a if Q.search(w) else u if U.search(w) else None
                    if z and 'prone' not in nm(e).lower():
                        i=next(y for y in e[5][0][5] if y[1]==b'INFO'); o=struct.unpack_from('<f',i[5])[0]; assert .2<o<1.5,(w,o); i[5]=struct.pack('<f',min(z,o))+i[5][4:]; c.append((w,round(o,2),z))
                elif e[0]==b'FOLD' and isinstance(e[5],list): go(e[5])
        go(L); e=b[:36]+ck.ser(L); assert len(e)==len(b); F[k]=e
    assert c,n; print(n,len(c),c[:14])
F.update(I.F); d=open(I.R+'flesh/flesh_bullet_hit_mist_00.bfx','rb').read(); F['art/fx/fx_hit/flesh/flesh_bullet_hit_combo_spray_00.bfx']=I.scale(d,.8)[0]
pickle.dump(F,open('/tmp/energy1837.pkl','wb')); print(len(F))
