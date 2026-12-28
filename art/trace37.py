"""1.8.35: the small trace on every infantry gun (own copy of each gun model, trace added to its muzzle action); carried MGs keep the
game's own trace action with a thinned effect; MG trace effects of the base game at 77 % width, the quad at 42 %."""
import sys,glob,os,re,json,pickle,struct; sys.path.insert(0,'/home/claude/asset'); from trace31 import *
AG='7e3d90b4c15a4f86a2d85b0f9c61e7d3'; O='art/armies/%s/soldiers/'%AG; TB='art/fx/fx_weapons/tracer_beams/'; W='fx_weapons\\tracer_beams\\rifle_tracer\\'
F=pickle.load(open('/tmp/energy1835t0.pkl','rb')); D=TB+'rifle_tracer/'
F[D+'vplus_thin_tracer_1.bfx']=beam(.136,length=8); F[D+'vplus_thin_smg_1.bfx']=beam(.124,length=8)   # pistols
GT='/tmp/gn/fxt/Data/art/fx/fx_weapons/tracer_beams/mg_tracer/mg_tracer_beam_%s.bfx'; NAT=lambda q:'soviet' if 'soviet' in q else 'aef' if re.search('aef|british',q) else 'german'
for a in('german','aef','soviet'): F[D+'vplus_mg_%s.bfx'%a]=open(GT%a,'rb').read()   # 1.8.40: SMGs and the StG 44 have the trace of the machine guns
F[D+'vplus_thin_smg_1.bfx']=beam(.124,length=8); F[D+'vplus_thin_atr_1.bfx']=beam(.179,length=10)   # 1.8.39: rifles another 10 %, SMGs and pistols as the rifle of 1.8.38
def widths(d,k):
    """scale the width keys of a beam effect; returns data, list of (old,new)"""
    b=bytearray(d); L=[]
    for i in range(len(d)-83):
        a,l,c,w=(struct.unpack_from('<2f',d,i+o) for o in(0,25,50,75))
        if a==(1,1) and c==(1,1) and l[0]==l[1] and .1<abs(l[0])<500 and .005<w[0]<20 and .005<w[1]<20: struct.pack_into('<2f',b,i+75,w[0]*k,w[1]*k); L.append((round(w[0],3),round(w[0]*k,3)))
    return bytes(b),L
mg={}
for p in sorted(glob.glob('/tmp/gn/fxt/Data/art/fx/fx_weapons/tracer_beams/mg_tracer/*.bfx')):
    n=os.path.basename(p)
    if 'aircraft' in n or '20mm' in n: continue
    d=open(p,'rb').read(); L=widths(d,1.)[1]; assert L,n;   # 1.8.38: all machine guns 10 % thinner; the quad .50 as thick as the Soviet machine gun was in 1.8.37 (.39)
    F[TB+'mg_tracer/'+n]=d; F[TB+'mg_tracer/vplus70_'+n]=d; mg[n[:-4]]=L
print('MG traces',mg)
for p in sorted(glob.glob('/tmp/gn/fxt/Data/art/fx/fx_weapons/tracer_beams/*/*.bfx')):   # 1.8.38: the game's own traces of hand guns in the same thin widths, for guns that have no flying bullet
    n=os.path.basename(p)[:-4]; g=os.path.basename(os.path.dirname(p))
    if g in('rifle_tracer','smg_tracer') and 'silencer' not in n: F[TB+g+'/'+n+'.bfx']=F[D+('vplus_thin_atr_1' if 'antitank' in n else 'vplus_mg_'+NAT(n.replace('brit','british')) if g=='smg_tracer' else 'vplus_thin_tracer_1')+'.bfx']; print('thin',g,n)
IR='/home/claude/iron/mdl/data/art/armies/'; 
def src(q):
    for r in sorted(glob.glob('/tmp/gn/gn/*/art/armies/'))+['/tmp/an/q/art/armies/','/tmp/up184/data/art/armies/',IR]:
        if os.path.exists(r+q+'.rgo') and os.path.exists(r+q+'.rgm'): return r+q
def extra(p,q,o):
    """the files next to a model: physics (.rpb, without it a dropped gun hangs in the air), outline box, animation"""
    r=[]; REN={'p_mp40_l':('german/weapons/smg_mp40/smg_mp40',b'mp40',b'mp4l'),'p_stg_l':('german/weapons/smg_mp44/smg_mp44',b'mp44',b'mp4m'),'p_luger_l':('german/weapons/pistol_luger/pistol_luger',b'luger',b'lugel'),'p_luger_r':('german/weapons/pistol_luger/pistol_luger',b'luger',b'lugar')}
    z=REN.get(q.split('/')[-1]); L=glob.glob('/tmp/rb/rb/*/art/armies/'+(z[0] if z else q)+'.*')+[x for x in glob.glob(p+'.*') if x[-4:] in('.rpb','.sua','.mua','.rga') or x.endswith('.muax')]
    for x in L:
        b=open(x,'rb').read(); e=x.split('.')[-1]
        if z:
            for f_ in (bytes.lower,bytes.upper,bytes.capitalize): b=b.replace(f_(z[1]),f_(z[2]))
        F[o+'.'+e]=b; r.append(e)
    return sorted(set(r))
def lists(d):
    o=[]
    def w(a,e):
        for h,b,x,ty,nm in chunks(d,a,e):
            if ty[:4]==b'FOLD': w(b,x)
            elif ty==b'DATAACTN': o.append((nm.rstrip(b'\0'),d[b:x]))
    w(36,len(d)); return o
def arg(b,key):   # value of a named text parameter, last occurrence
    k=struct.pack('<I',len(key))+key; i=b.rfind(k)
    if i<0: return None
    i+=len(k); n=struct.unpack_from('<I',b,i)[0]; return b[i+4:i+4+n].decode('latin1')
use=set()
for f in glob.glob('/tmp/y34/data/art/armies/soviet/soldiers/at_gun/vplus1824_*.abp'):
    for m in re.findall(r'"([^"]+)"',open(f,'rb').read().decode('latin1')): use.add(re.sub(r'^(\.\./)+','',m.replace('\\\\','/')).lower())
M={}; skip={}; size=0
for q in sorted(use):
    n=q.split('/')[-1]
    if not re.match(r'(rifle|smg|lmg|old_|pistol_|west_german_(rifle|smg|pistol)|mg42_light|bren_gun|boys|m3_grease|p_(luger|mp40|stg)_)',n) or 'launcher' in n or n.endswith(('.abp','_prop')) or 'grenade' in n: continue
    p=src(q)
    if not p: skip[q]='no source'; continue
    d=open(p+'.rgo','rb').read(); L=lists(d); assert d[:36]+edit(d,36,len(d),lambda t,a,b:b)==d
    tr=[(a,b) for a,b in L if b'tracer' in a and b'silencer' not in a and b'assassinate' not in a]
    fire=[(a,b) for a,b in L if b'fx_weapons\\muzzles' in b and not re.search(rb'grenade|nis|flare|wake|suppressor',a)]
    lmg=bool(re.search(r'lmg|mg42_light|bren_gun|old_mg34|old_vickers|m1918a2|fg42',n)); new='t_'+n
    if lmg:
        assert tr,n; c=[0]
        def fn(ty,nm_,b):
            if ty==b'DATAACTN' and b'tracer' in nm_:
                for a in mg:
                    s=S(('fx_weapons\\tracer_beams\\mg_tracer\\'+a).encode()); 
                    if s in b: b=b.replace(s,S(('fx_weapons\\tracer_beams\\mg_tracer\\vplus70_'+a).encode())); c[0]+=1; break
                else:
                    m=re.search(rb'fx_weapons\\tracer_beams\\rifle_tracer\\rifle_tracer_\w+',b)
                    if m: b=b.replace(S(m[0]),S((W+'vplus_thin_tracer_1').encode())); c[0]+=1
            return b
        e=d[:36]+edit(d,36,len(d),fn); assert c[0],n; how='own trace thinned'
    else:
        if not fire: skip[q]='no muzzle action'; continue
        if tr: B=arg(tr[0][1],b'self_marker'); T_=arg(tr[0][1],b'other')
        else:
            i=fire[0][1].find(b'fx_weapons\\muzzles'); k=S(b'self_marker'); j=fire[0][1].find(k,i)+len(k); z=struct.unpack_from('<I',fire[0][1],j)[0]; B=fire[0][1][j+4:j+4+z].decode(); t=re.findall(rb'[\w]+_target',d); T_=t[0].decode() if t else None
        if re.search('mp44|stg|mkb42',n) and 'vg15' not in n: T_='mp40_target'   # 1.8.43: the original weapon files name the MP 40's target for the StG 44 too
        if not B or not T_ or B in('marker',''): skip[q]=('markers',B,T_); continue
        eff=W+('vplus_thin_atr_1' if re.search('pzb|ptr|boys',n) else 'vplus_thin_smg_1' if re.search('pistol|luger',n) else 'vplus_mg_'+NAT(q) if re.search('smg|mp40|stg|grease',n) else 'vplus_thin_tracer_1')
        x=fx(b'fx_orphan',eff,orientation='toward_other',length='distance',self_marker=B,other=T_)
        X9=[x] if re.search('pzb|ptr|boys',n) else []   # 1.8.44: no trace on hand guns; anti-tank rifles and machine guns keep theirs
        names={a for a,_ in fire}; names={sorted(names)[0]} if len(names)>1 and not n.startswith(('lmg','old')) else names; c=[0]
        def fn(ty,nm_,b):
            if ty==b'DATAACTN' and nm_ in names: c[0]+=1; return struct.pack('<I',struct.unpack_from('<I',b)[0]+len(X9))+b[4:]+b''.join(X9)
            if ty==b'DATAACTN' and re.search('pistol|luger',n):   # pistols without a flying bullet: the rifle's thin trace, not the one of the SMGs
                m=re.search(rb'fx_weapons\\tracer_beams\\smg_tracer\\smg_tracer_beam_\w+',b)
                if m: b=b.replace(S(m[0]),S((W+'vplus_thin_smg_1').encode()))
            return b
        e=d[:36]+edit(d,36,len(d),fn); assert c[0]>=1,n; how=(eff.split('\\')[-1],B,T_,[a.decode() for a in names],len(fire))
    assert new not in {v for v in M.values()},new
    F[O+'%s/%s.rgo'%(new,new)]=e; F[O+'%s/%s.rgm'%(new,new)]=open(p+'.rgm','rb').read(); X_=extra(p,q,O+'%s/%s'%(new,new)); size+=len(e)+os.path.getsize(p+'.rgm'); M[q]=new; print(n,how,X_)
for x in glob.glob('/tmp/kf/ArtGermanEF/art/armies/german/weapons/rifle_kar98/rifle_kar98.*'):
    if not x.endswith('.rgt'): F[O+'p_kar98_v/p_kar98_v.'+x.split('.')[-1]]=open(x,'rb').read()   # the rifle falls when its owner dies
k=O+'p_kar98_v/p_kar98_v.rgo'; d=F[k]; n_=[0]
def fk(ty,nm_,b):   # 1.8.44: the Volksgrenadiers' rifle too
    if ty==b'DATAACTN' and b'vplus_thin' in b: i=b.rfind(S(b'fx_orphan')); assert b'vplus_thin' in b[i:] and b'vplus_thin' not in b[:i]; n_[0]+=1; return struct.pack('<I',struct.unpack_from('<I',b)[0]-1)+b[4:i]
    return b
F[k]=d[:36]+edit(d,36,len(d),fk); assert n_==[1]; print('Kar98k trace off',n_)
k=O+'v_mg/v_mg.rgo'; d=F[k]; a_=S(b'fx_weapons\\tracer_beams\\mg_tracer\\mg_tracer_beam_german'); n_=[0]
def fm(ty,nm_,b):
    if ty==b'DATAACTN' and a_ in b: n_[0]+=1; return b.replace(a_,S(b'fx_weapons\\tracer_beams\\mg_tracer\\vplus70_mg_tracer_beam_german'))
    return b
F[k]=d[:36]+edit(d,36,len(d),fm); print('carried MG 42 trace',n_)
print('guns',len(M),'MB',size/1e6); print('skipped',skip); json.dump(M,open('/home/claude/coh2-vanillaPLUS/tools/trace_guns.json','w'),indent=0); pickle.dump(F,open('/tmp/energy1837t.pkl','wb'))
