import pickle,sys; from trace31 import *
F=pickle.load(open('/tmp/energy1835.pkl','rb')); O='art/armies/7e3d90b4c15a4f86a2d85b0f9c61e7d3/soldiers/'; D='art/fx/fx_weapons/tracer_beams/rifle_tracer/'; W='fx_weapons\\tracer_beams\\rifle_tracer\\'
raw=open('/tmp/an/q/art/armies/german/weapons/rifle_kar98/rifle_kar98.rgo','rb').read(); F.pop(D+'vplus_thin_tracer_1.bfx')
M='marker_motion_blur'; B='marker_kar98_barrel_end'
if 'diag' in sys.argv:
    for n,c in (('blue',(40,90,255)),('green',(40,255,40)),('red',(255,30,30)),('pink',(255,40,255))): F[D+'vplus_t_%s.bfx'%n]=beam(.4,c)
    acts=[fx(b'fx_attach','fx_weapons\\tracers\\small_shell',.001,scale='1',self_marker=M,stop_with_marker='true'),fx(b'fx_attach',W+'vplus_t_blue',.001,self_marker=M,stop_with_marker='true'),fx(b'fx_attach',W+'vplus_t_green',.001,stop_with_marker='true')]
    ex=[fx(b'fx_orphan',W+'vplus_t_red',orientation='toward_other',length='distance',self_marker=B,other='kar98_target'),fx(b'fx_orphan',W+'vplus_t_pink',length='40',self_marker=B)]
else:   # tested in game: the streak flies from the muzzle to the target like in the base game; the bullet itself is untouched
    F[D+'vplus_thin_tracer_1.bfx']=beam(.09,length=8)
    F[O+'p_kar98_v/p_kar98_v.rgo']=gun(raw,[fx(b'fx_orphan',W+'vplus_thin_tracer_1',orientation='toward_other',length='distance',self_marker=B,other='kar98_target')])
    pickle.dump(F,open('/tmp/energy1835t0.pkl','wb')); print(len(F)); raise SystemExit
rgo,rgm=bullet(acts); F[O+'p_bullet_v/p_bullet_v.rgo']=rgo; F[O+'p_bullet_v/p_bullet_v.rgm']=rgm; F[O+'p_kar98_v/p_kar98_v.rgo']=gun(raw,ex)
pickle.dump(F,open('/tmp/energy1835t0.pkl','wb')); print(len(F))
