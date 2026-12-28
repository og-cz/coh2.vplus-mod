import sys; sys.path[:0]=['/work/asset','/work']
import wear188 as W,view184 as V
o=V.tri; V.tri=lambda F,x,*a,**k: [] if str(x).startswith('mv_') else o(F,x,*a,**k)
LV=(('fresh','condition 1'),('used','condition 2'),('worn','condition 3'),('w4','condition 4'),('w5','condition 5'))
for a,A in(('okw','OKW'),('ost','Ostheer')): W.go([('elefant',a,A+' Elefant'),('panther_ausf_g',a,A+' Panther')],'/tmp/doc/cond_%s.jpg'%a,LV,W=520,H=310,yaw=125,pitch=12); print(a,flush=True)
