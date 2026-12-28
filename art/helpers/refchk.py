import sys,os,glob,re
S=glob.glob('/work/sga-tools')[0]; sys.path.insert(0,S)
import rgd
from flat import flat_idx
d,guid=sys.argv[1],sys.argv[2]
A=d+'/attrib/attrib/'
names={os.path.basename(f)[:-4] for f in glob.glob(A+'**/*.rgd',recursive=True)}
miss=set(); n=0
for f in glob.glob(A+'**/*.rgd',recursive=True):
    n+=1
    try: Fl=flat_idx(rgd.load(f)[1])
    except Exception as e: miss.add(('LOADFAIL',f)); continue
    for k,v in Fl.items():
        if isinstance(v,str) and v.startswith(guid+':'):
            nm=v.split(':',1)[1]
            if nm and nm not in names: miss.add((nm,f[len(A):]))
print(n,'files; missing',len(miss)); [print(' ',m) for m in list(miss)[:10]]
