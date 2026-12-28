exec(open('/tmp/q.py').read())
from collections import Counter,defaultdict
import filecmp
C=Counter(); ex=defaultdict(list); A='/tmp/y37/'; B='/tmp/y_t/'
fa={os.path.relpath(f,A) for f in glob.glob(A+'**/*',recursive=True) if os.path.isfile(f)}; fb={os.path.relpath(f,B) for f in glob.glob(B+'**/*',recursive=True) if os.path.isfile(f)}
print('gone',sorted(fa-fb)[:5],'new',sorted(fb-fa)[:9])
for r in sorted(fa&fb):
    if filecmp.cmp(A+r,B+r,False): continue
    if not r.endswith('.rgd'): C['FILE '+r.split('/')[-1]]+=1; continue
    a,b=(flat_idx(rgd.load(x+r)[1]) for x in(A,B))
    for k in set(a)|set(b):
        if a.get(k)!=b.get(k) and '0x3251a3ee' not in k and not(k=='/pbgid'): 
            q=re.sub(r'#\d+','',k); q=r.split('/')[2]+' '+q[-70:]; C[q]+=1; ex[q].append((r.split('/')[-1][:-4],a.get(k),b.get(k)))
for k,v in C.most_common(70): print(v,k,ex[k][:3])
