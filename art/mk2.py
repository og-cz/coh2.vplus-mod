s=open('tie.py').read()
def r(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a)); s=s.replace(a,b)
r(".astype(np.float32)\n# front facing",""".astype(np.float32)
# lift the two collar badges off the closed collar (they go back on the open one)
ty_,tx_=np.mgrid[:1024,:1024].astype(np.float32); art=tex0.copy(); plain=np.tile(tex0[640:700,560:640],(18,13,1))[:1024,:1024]
BD=((-1,151.5,-59),(1,232.5,59))
for sd,cx_,ang in BD:
    a_=np.radians(ang); al=np.array([np.cos(a_),np.sin(a_)]); ac=np.array([-al[1],al[0]]); dx_,dy_=tx_-cx_,ty_-848.; l_=dx_*al[0]+dy_*al[1]; k_=dx_*ac[0]+dy_*ac[1]
    m_=((np.abs(l_)<43)&(np.abs(k_)<23)).astype(np.float32); m_=cv2.GaussianBlur(m_,(0,0),2)[...,None]; tex0=tex0*(1-m_)+plain*m_
# front facing""")
r("amp=.0125*","amp=0*")
r("CL=(-.063,1.648); CR=(.063,1.648)","CL=(-.108,1.617); CR=(.108,1.617)")
r("VL=curve([(-.039,1.708),(-.031,1.640),(-.008,1.571)]); VR=curve([(.039,1.708),(.026,1.628),ap])","VL=curve([(-.062,1.728),(-.043,1.640),(-.008,1.566)]); VR=curve([(.062,1.728),(.038,1.632),ap])")
r("LL=[(-.063,1.643),(-.088,1.628),(-.052,1.585),(-.010,1.553)]; LR=[(.063,1.643),(.088,1.628),(.048,1.580),","LL=[(-.094,1.610),(-.119,1.594),(-.066,1.565),(-.010,1.550)]; LR=[(.094,1.610),(.119,1.594),(.062,1.562),")
r("[(s_*.034,1.668),(s_*.063,1.646)],20","[(s_*.041,1.632),(s_*.094,1.610),(s_*.108,1.617),(s_*.113,1.662)],20"); r("[(s_*.034,1.668),(s_*.063,1.646)],8","[(s_*.041,1.632),(s_*.094,1.610),(s_*.108,1.617),(s_*.113,1.662)],8")
r("[(-.034,1.70),(-.045,1.665),CL]","[(-.060,1.74),(-.10,1.70),CL]"); r("[CR,(.045,1.665),(.034,1.70)]","[CR,(.10,1.70),(.060,1.74)]")
r("[(.036,1.730),(-.036,1.730)]","[(.060,1.750),(-.060,1.750)]")
r("(s_*.010,1.730),(s_*.040,1.730),(s_*.0325,1.672),(s_*.0215,1.650),(s_*.0075,1.676)","(s_*.010,1.750),(s_*.064,1.750),(s_*.052,1.680),(s_*.034,1.645),(s_*.0085,1.678)")
r("(-.0070,1.670),(.0070,1.670),(.0135,1.600),(.0145,1.54),(-.0175,1.54),(-.0135,1.600)","(-.0085,1.670),(.0085,1.670),(.0175,1.600),(.0185,1.54),(-.0215,1.54),(-.0175,1.600)")
r("(-.0125,1.7100),(.0125,1.7100),(.0078,1.669),(-.0078,1.669)","(-.0155,1.7100),(.0155,1.7100),(.0100,1.669),(-.0100,1.669)")
r("# opening edges over the shirt","""# collar badges, lying on the open collar
for sd,cx_,ang in BD:
    a_=np.radians(ang); al=np.array([np.cos(a_),np.sin(a_)])*(1 if sd<0 else -1); ac=np.array([-al[1],al[0]])*sd; c_=np.array([cx_,848.])
    src=[c_-36*al-14.5*ac,c_-36*al+14.5*ac,c_+36*al-14.5*ac]; dst=P_([(sd*.0600,1.6950),(sd*.0950,1.6870),(sd*.0500,1.6310)])
    M=cv2.getAffineTransform(np.float32(src),np.float32(dst)); w_=cv2.warpAffine(art,M,(CW,CH),flags=cv2.INTER_CUBIC); q_=np.array([dst[0],dst[1],dst[1]+dst[2]-dst[0],dst[2]])
    m=np.zeros((CH,CW),np.uint8); cv2.fillPoly(m,[np.round(q_).astype(np.int32)],255); put(cv2.GaussianBlur(m.astype(np.float32)/255,(0,0),3),0,0); mm=cv2.GaussianBlur(m.astype(np.float32)/255,(0,0),3)[...,None]; can=can*(1-mm)+w_*mm
# opening edges over the shirt""")
r("np.where(cy>1.655,.080,.125)",".125"); r("(.12 if cy.mean()<1.655 else .25)",".08")
open('tie2.py','w').write(s)
