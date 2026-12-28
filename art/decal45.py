"""1.8.45: new marking sheets into the finished paint files (no repaint). Run after army184.py and flak42.py."""
import sys,pickle; sys.path[:0]=['/home/claude/asset','/home/claude']
import army184 as A,cv2,numpy as np
FP='/tmp/p184/files.pkl'; F,t=pickle.load(open(FP,'rb')); A.files.clear(); A.sheets(); n=0
for k,v in A.files.items():
    if k.endswith(('marks/okw_dif.rgt','marks/ost_dif.rgt')): assert k in F,k; F[k]=v; n+=1
assert n==2; pickle.dump((F,t),open(FP,'wb')); print('decal sheets',n)
