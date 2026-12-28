import struct,random,glob,sys,os
sys.path[:0]=['/work/asset','/work']
import mkasset as m; ck=m.ck
def st(b,o): l=struct.unpack_from('<I',b,o)[0]; return b[o+4:o+4+l].decode('latin1'),o+4+l
def cond(b):
    n=struct.unpack_from('<I',b)[0]; o=4; r=[]
    for _ in range(n):
        t=struct.unpack_from('<I',b,o)[0]; g=b[o+4]; nm,o=st(b,o+5)
        if t==2: v,o=st(b,o); r.append((g,nm.lower(),v.lower()))
        else: a=struct.unpack_from('<2f',b,o) if t==4 else struct.unpack_from('<f',b,o)*2 ; o+=8 if t==4 else 4; r.append((g,nm.lower(),(t,)+a))
    k=struct.unpack_from('<%dI'%n,b,o); return r,k
def vars_(D):
    n=struct.unpack_from('<I',D)[0]; o=4
    for _ in range(n): o+=4+struct.unpack_from('<I',D,o)[0]
    n=struct.unpack_from('<I',D,o)[0]; o+=4; V={}
    for _ in range(n):
        a,o=st(D,o); c=struct.unpack_from('<I',D,o)[0]; o+=4; L=[]
        for _ in range(c): s,o=st(D,o); L.append(s)
        d,o=st(D,o); V[a.lower()]=d.lower()
    return V
def rules(path):
    M=next(c for c in ck.parse(open(path,'rb').read()) if c[1]==b'MODL')[5]; g=lambda t:next((c for c in M if c[1]==t),None)
    try: V=vars_(g(b'DTBP')[5])
    except Exception as e: V={}
    R=[]
    for c in (g(b'ACTC') or [0,0,0,0,0,[]])[5]:
        s=c[5]
        if b'setrandomvariable' in s:
            import re
            q=re.search(rb'Variable\0?(.{4})',s); w=[x.decode() for x in re.findall(rb'[\w.\-]+',s)]
            try: R.append((w[w.index('Variable')+1].lower(),float(w[w.index('Min')+1]),float(w[w.index('Max')+1])))
            except Exception: pass
    P=[];cur=None
    for e in g(b'MSBP')[5]:
        if e[1]==b'MSD ':
            b=e[5]
            if len(b)<=4: continue
            nm,o=st(b,0); n=struct.unpack_from('<I',b,o)[0]; o+=4; L=[]
            for _ in range(n): s,o=st(b,o); L.append(s.lower())
            cur=[nm,L,([],())]; P.append(cur)
        elif e[1]==b'CNBP' and cur: cur[2]=cond(e[5])
    return V,R,P
def draw(rl,state=(),seed=0):
    V,R,P=rl; V=dict(V); V.update({a.lower():b.lower() for a,b in state}); r=random.Random(seed)
    for n,a,b in R: V[n]=float(r.randint(int(a),int(b))) if b-a>1 else r.uniform(a,b)
    V.setdefault('gibs','off'); out=[]
    def ok(c):
        v=None; res=[]
        for (g,n,x),k in zip(*c):
            y=V.get(n)
            if isinstance(x,str): t=(y==x) if y is not None else x in('off','none','invisible','default')
            else: t=isinstance(y,float) and (x[1]<=y<=x[2] if x[1]!=x[2] else abs(y-x[1])<.01)
            if g: t=not t
            res.append(t)
        # link k: 0 and, 1 or with the next
        if not res: return True
        val=res[0]
        for i in range(1,len(res)): val=(val or res[i]) if c[1][i-1]==1 else (val and res[i])
        return val
    for n,L,c in P:
        if ok(c): out+=L
    return out
if __name__=='__main__':
    A=glob.glob('/work/iron/mdl/data/art/armies/7af1*')[0]
    for n,s in(('br_para',()),('br_rifle',(('edel_div','iron3'),)),('us_rifle',(('edel_div','3rd'),))):
        q=rules('%s/%s/%s.rgo'%(A,n,n)); print(n,q[0],q[1]); [print('   ',draw(q,s,i)) for i in range(3)]
    for f in glob.glob('/tmp/rg22/**/*.rgo',recursive=True):
        if 'basehead' in f: continue
        try: q=rules(f); print(os.path.basename(f),q[0],q[1]); print('  ',draw(q,(),1)); print('  ',[(a,b,c[0]) for a,b,c in q[2]][:6] if 'tommy' in f or 'conscript' in f else '')
        except Exception as e: print(f,repr(e))
