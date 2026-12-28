import os,sys,hashlib,shutil,subprocess
# args: save-name  test.bin old new  allies.bin old new
H=os.path.expanduser('~'); C=H+'/mnt/Company of Heroes 2'; md=lambda p:hashlib.md5(open(p,'rb').read()).hexdigest()
S=C+'/_vplus_saves/'+sys.argv[1]; J=[]
for dst,(b,o,n) in zip((C+'/mods/tuning/VPlus_Test.sga',C+'/mods/assets/VPlus_Allies.sga'),(sys.argv[2:5],sys.argv[5:8])):
    assert md(dst)==o,(dst,md(dst)); open(dst,'r+b').close(); x=H+'/'+b+'.new'
    subprocess.run(['zstd','-q','-d','-f','--long=29','--patch-from='+dst,C+'/_to_delete/'+b,'-o',x],check=True); assert md(x)==n,('new',b); J.append((x,dst,o,n))
os.makedirs(S,exist_ok=True)
for x,d,o,n in J: shutil.copyfile(d,S+'/'+os.path.basename(d)); assert md(S+'/'+os.path.basename(d))==o
for x,d,o,n in J:
    b=open(x,'rb').read()
    with open(d,'r+b') as f: f.write(b); f.truncate(); f.flush(); os.fsync(f.fileno())
    assert md(d)==n; print('ok',os.path.basename(d),len(b)); os.remove(x)
for b in (sys.argv[2],sys.argv[5]): open(C+'/_to_delete/'+b,'wb').close()
