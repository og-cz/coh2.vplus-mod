import sys,pickle; sys.path[:0]=['/work/asset','/work']
import wear188 as W,army184 as A,view184 as V,cv2,numpy as np
F,t=pickle.load(open('/tmp/p184/files.pkl','rb'))
NM={'tiger':'Tiger','panther_ausf_g':'Panther','king_tiger_sdkfz_182':'King Tiger','jagdtiger':'Jagdtiger','sturmtiger':'Sturmtiger','hetzer':'Hetzer','jagdpanzer_iv_sdkfz_162':'Jagdpanzer IV','stug_iii':'StuG III','panzer_iv_sdkfz_ausf_i':'Panzer IV','ostwind_flak_panzer':'Ostwind','brummbar':'Brummbaer','elefant':'Elefant','panzer_ii_luchs_sdkfz_123':'Luchs','puma_sdkfz_234':'Puma','sdkfz_222':'Sd.Kfz. 222','sdkfz_250':'Sd.Kfz. 250','halftrack':'Half-track','halftrack_sdkfz_251':'Sd.Kfz. 251','halftrack_sdkfz_251_flak':'251/17 Flak','halftrack_sdkfz_251_infrared':'251 Infrared','panzerwerfer':'Panzerwerfer 42','opel_blitz':'Opel Blitz','sws_halftrack':'sWS','goliath':'Goliath','kubelwagen':'Kuebelwagen',
 'pak40':'Pak 40','pak43':'Pak 43','lefh18':'leFH 18','grw34':'GrW 34 mortar','pak36':'Pak 36','m120':'12 cm mortar','grw36':'8 cm mortar','leig18':'leIG 18','rak43':'Raketenwerfer 43','flak38':'Flak 38'}
C={'kub':'Kuebelwagen gray','medium':'medium gray','wgrey':'dark gray','faded':'light gray','cool15':'light cool gray','coold':'dark cool gray','dg':'dunkelgelb','dusty':'dusty yellow','earth':'earth yellow','ochre':'ochre','beige':'beige'}
BIG={'pv_jagdtiger_':'pv_jagdtiger_%s_dif','pv_halftrack_sdkfz_251_flak_':'pv_halftrack_sdkfz_251_flak_%s_1_dif'}; _t=V.tri; _x=V.texture; CUR=[None]
def tri(F,name,path=None):
    CUR[0]=next((b%name[-3:] for a,b in BIG.items() if name.startswith(a)),None); return _t(F,name,path)
def texture(m,F):
    if CUR[0]: n=CUR[0].replace('_1_dif','').replace('_dif',''); m='art\\armies\\'+A.ME+'\\vehicles\\'+n+'\\'+CUR[0]
    return _x(m,F)
V.tri=tri; V.texture=texture
T=A.SKN.T; L={'fresh':1,'used':2,'worn':3,'w4':4,'w5':5}
for i,a in enumerate(('okw','ost')):
    I=[(('pv_%s_%s'%(n,a),),'%s - %s, condition %d'%(NM[n],C[T[n][i]],L[T[n][3+i]])) for n in A.VEH if 'pv_%s_%s'%(n,a) in str(list(F)[:0]) or any('/pv_%s_%s.rgm'%(n,a) in k for k in F)]
    V.sheet(F,I,'/tmp/doc/vehicles_%s.jpg'%a,5,W=400,H=280,yaw=145,gain=1.45); print(a,len(I),flush=True)
    I=[(('pg_%s_%s'%(n,a),),'%s - %s'%(NM[n],C[T[n][i]])) for n in A.GUN if any('/pg_%s_%s.rgm'%(n,a) in k for k in F)]
    V.sheet(F,I,'/tmp/doc/guns_%s.jpg'%a,5,W=400,H=280,yaw=215,gain=1.45); print('guns',a,len(I),flush=True)
