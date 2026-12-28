"""1.8.35: smaller hit effects. The game picks a hit effect by name: hit_<munition>_<material>.action, each with its own size. These are copies with own names and smaller sizes; the originals stay."""
import sys,glob,os,re,pickle,struct; sys.path.insert(0,'/work/asset'); from trace31 import *
A='/tmp/act/act/art/actions/weapons/'; ALL={os.path.basename(p):p for p in glob.glob(A+'*.action')}
SETS={'vpi_':(.25,('bullet','smg','pistol','sniper','sniper_antitank','mg_phosphorus','hmg','antitank_light')),'vpm_':(.5,('hmg','hmg_large','bullet')),'vpa_':(.4,('20mmshell','flak','flak_dense','flak_dense_small','antitank_light'))}
KEEP=re.compile(r'_(flesh|human)\.action$')
def num(b,k):
    n=[0]
    def f(m): n[0]+=1; v=('%.3f'%(float(m[2])*k)).rstrip('0').rstrip('.'); return m[1][:-4]+S(v.encode())
    out=b''; i=0
    for key in(b'scale',b'length'):
        q=S(key); o=b''; i=0
        while True:
            j=b.find(q,i)
            if j<0: o+=b[i:]; break
            j2=j+len(q); L=struct.unpack_from('<I',b,j2)[0]; v=b[j2+4:j2+4+L]
            try: x=float(v); w=('%.3f'%(x*k)).rstrip('0').rstrip('.').encode() or b'0'; n[0]+=key==b'scale'
            except ValueError: w=v
            o+=b[i:j2]+S(w); i=j2+4+L
        b=o
    return b,n[0]
F={}; rep={}
mats=sorted({re.sub(r'^(hit|deflect)_bullet_','',n)[:-7] for n in ALL if re.match(r'(hit|deflect)_bullet_',n)}); print(len(mats),mats)
for pre,(k,L) in SETS.items():
    for m in L:
        c=z=0
        for kind in('hit','deflect'):
            for mat in mats:
                n='%s_%s_%s.action'%(kind,m,mat)
                if n not in ALL: continue
                d=open(ALL[n],'rb').read(); new='%s_%s%s_%s'%(kind,pre,m,mat); h=list(chunks(d,36,len(d))); assert len(h)==1 and h[0][3]==b'DATAACTN',n
                o,b,e,ty,nm=h[0]; body=d[b:e]
                if not KEEP.search(n): body,q=num(body,k); z+=q
                nn=new.encode()+b'\0'; F['art/actions/weapons/'+new+'.action']=d[:o]+d[o:o+12]+struct.pack('<2I',len(body),len(nn))+d[o+20:o+28]+nn+body; c+=1
        rep[pre+m]=(c,z)
print(rep,len(F)); pickle.dump(F,open('/tmp/impact35.pkl','wb'))
x=F['art/actions/weapons/hit_vpi_bullet_dirt.action']; y=open(ALL['hit_bullet_dirt.action'],'rb').read(); print(re.findall(rb'[ -~]{2,}',x)[2:40]); print(re.findall(rb'[ -~]{2,}',y)[2:40]); print(list(chunks(x,36,len(x))))
