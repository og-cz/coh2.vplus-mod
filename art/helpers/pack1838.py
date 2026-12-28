import sys,os,glob,pickle; sys.path[:0]=['/work/asset','/work']; import mkasset as m
sys.path.insert(0,glob.glob('/work/sga-tools')[0])
import subprocess,shutil; shutil.rmtree('/tmp/ap1838',ignore_errors=True); os.makedirs('/tmp/ap1838'); subprocess.run(['python3',sys.path[0]+'/sga_extract.py','/tmp/VPlus_Allies_183.sga','/tmp/ap1838'],stdout=subprocess.DEVNULL,check=True)
files={os.path.relpath(p,'/tmp/ap1838/data'):open(p,'rb').read() for p in glob.glob('/tmp/ap1838/data/**/*',recursive=True) if os.path.isfile(p)}; n0=len(files)
F,_=pickle.load(open('/tmp/p184/files.pkl','rb')); low={k.lower():k for k in files}
for k,v in F.items(): files.pop(low.get(k.lower()),None); files[k]=v
A,ABP,DROP=pickle.load(open('/tmp/p184/add187.pkl','rb')); low={k.lower():k for k in files}; print('drop',[bool(files.pop(low.get(k.lower()),None)) for k in DROP])
for k,v in A.items(): files.pop(low.get(k.lower()),None); files[k]=v
N=pickle.load(open('/tmp/newtrees.pkl','rb')); files.update({k.replace('c4a1f7de92b84f0d8e6b35a07c1d2f94','7e3d90b4c15a4f86a2d85b0f9c61e7d3'):v for k,v in N.items()}); files.update(pickle.load(open('/tmp/energy1837.pkl','rb'))); i=glob.glob('/tmp/ap1838/info/*')[0]; m.sga('/tmp/VPlus_Allies_1838.sga',files,{os.path.basename(i):open(i,'rb').read()}); print(n0,len(files),os.path.getsize('/tmp/VPlus_Allies_1837.sga'),open(i).read()[:900])
