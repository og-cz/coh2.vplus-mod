import sys,pickle,zlib; sys.path[:0]=['/work/asset','/work']
import trees169 as T
S,C,sS,sC,MC,MT,RT,SG,CR,FC,TR,TF,CF=T.S,T.C,T.sS,T.sC,T.MC,T.MT,T.RT,T.SG,T.CR,T.FC,T.TR_,T.TF,T.CF
T.POOL['m']=(S[:3]+C[0]+C[1],sS[:4]+sC[4:9]); T.POOL['s']=(S[2:]+C[2]+C[0][3:],sS[3:]+sC[:5])
T.RUN['m']=(CR('b',(1,4))+MC[2:3],SG('a')[3:]+MT[3:5],FC(3,6)); T.RUN['s']=(MC[:1]+CR('a',(2,6)),MT[5:]+SG('b')[3:],RT[1:2]+FC(4))
T.RUNR['m']=(CR('b',(2,4)),TR('a',(1,3,6)),CF(3,6),TF('b')[1:3]); T.RUNR['s']=(CR('c',(1,2)),TR('c',(1,4,8)),CF(8,2),TF('a')[1:3])
F={}; made=set(); root='art/armies/c4a1f7de92b84f0d8e6b35a07c1d2f94/soldiers/'
for w,x in(('rifle','m'),('rifle','s'),('sub_machine_guns','l'),('sub_machine_guns','m'),('sub_machine_guns','s')): T.tree(F,made,root,w,x)
pickle.dump(F,open('/tmp/newtrees.pkl','wb')); print(len(F),sum(map(len,F.values()))//1024,'KB, packed',sum(len(zlib.compress(v,6)) for v in F.values())//1024)
import os
u='/tmp/uu/data/'+root; print([ (x,open(u+'v_smg_k/v_smg_k.'+x,'rb').read()==F[root+'v_smg_l/v_smg_l.'+x]) for x in('rga','rgm')], os.listdir(u+'v_smg_k'))
