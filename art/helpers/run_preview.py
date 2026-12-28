import math,subprocess,random
try: import cairo
except ImportError: import cairocffi as cairo
W,H,FPS,DUR=1280,720,30,20; PW=W//2; V=4.6
random.seed(4); peb=[(random.uniform(-14,14),random.uniform(0,40),random.uniform(.04,.16),random.random()) for _ in range(420)]
st=lambda x:0 if x<0 else 1 if x>1 else x*x*(3-2*x)
lane=[0.4,2.0,-.9,-2.6,-1.6]; NOWp=[2.6,1.5,-.2,-2.6,-3.4]; names='ABCDE'
N=5; T=2.9; S=3.7; LO,HI=-2.2,2.4      # every 2.5 s the last man sprints 3 s to the front
def new(i,t):
    """offset ahead of the squad's middle, and how hard he sprints (0..1)"""
    st0=0.3+i*T; C=N*T; u=(t-st0)%C if t>=st0 else None
    if u is None:                       # has not sprinted yet: starts in the group and falls back slowly
        a=0.4-.55*i; return a+(LO-a)*st(t/st0 if st0>1 else 1)*(1 if i else 0),0
    lo=0.4 if (i==0 and t-st0<C) else LO
    if u<S: return lo+(HI-lo)*st(u/S), math.sin(math.pi*min(1,u/S))**.6
    return HI+(LO-HI)*((u-S)/(C-S)),0
def now(i,t):
    k=st(t/2.2); a=0.4-.55*i; return a+(NOWp[i]-a)*k,(math.sin(math.pi*min(1,t/2.2)) if i==0 else 0)
def proj(x,y,z,cx):
    # camera behind and above, a bit from the side
    a=math.radians(28); X=x*math.cos(a)-y*math.sin(a); Y=x*math.sin(a)+y*math.cos(a)
    p=math.radians(34); D=15.5; d=D+Y*math.cos(p)-z*math.sin(p); u=Y*math.sin(p)+z*math.cos(p); f=820/d
    return cx+X*f,H*.56-u*f,f
def man(c,x,y,ph,sp,cx,nm,shade):
    q=lambda a,b,z:proj(x+a,y+b,z,cx)
    ex,ey,f=q(0,0,0); c.new_path()
    c.save(); c.translate(ex,ey); c.scale(f*.42,f*.2); c.arc(0,0,1,0,7); c.set_source_rgba(0,0,0,.30); c.fill(); c.restore()
    c.save(); c.translate(ex,ey); c.scale(f*.62,f*.33); c.arc(0,0,1,0,7); c.restore(); c.set_line_width(3+2*sp); c.set_source_rgba(*( (1,.62,.12,.95) if sp>.25 else (.35,.66,.95,.8))); c.stroke()
    lean=.13+.17*sp; bob=.05*abs(math.sin(ph)); hip=(0,0,.92+bob-.05*sp); ne=(0,lean+.12,1.43+bob-.06*sp); hd=(0,lean+.2,1.63+bob-.07*sp)
    def seg(a,b,w,col):
        p,r=q(*a),q(*b); c.move_to(*p[:2]); c.line_to(*r[:2]); c.set_line_width(w*f); c.set_line_cap(cairo.LINE_CAP_ROUND); c.set_source_rgb(*col); c.stroke()
    G=tuple(v*shade for v in(.27,.31,.25)); K=(.12,.11,.10); amp=.62+.28*sp; L=[]
    for s in(-1,1):
        th=math.sin(ph+(0 if s>0 else math.pi)); co=math.cos(ph+(0 if s>0 else math.pi)); h=amp*th; kn=max(0,co)*1.25+.15
        k=(s*.11,.45*math.sin(h),hip[2]-.45*math.cos(h)); ft=(s*.11,k[1]-.45*math.sin(kn-h),max(.06,k[2]-.45*math.cos(kn-h))); L.append((k,ft,s))
    for k,ft,s in L: seg((s*.09,0,hip[2]),k,.17,G); seg(k,ft,.13,K); seg(ft,(ft[0],ft[1]+.16,max(.04,ft[2]-.02)),.10,K)
    seg(hip,ne,.36,G); seg((0,-.10,1.0+bob),(0,lean-.12,1.28+bob),.24,(.30,.27,.20))
    g0,g1=(.28,lean+.02,1.10+bob),(-.18,lean+.62,1.30+bob); seg(g0,g1,.055,(.33,.20,.12)); seg(g1,(g1[0]-.10,g1[1]+.22,g1[2]+.05),.03,(.1,.1,.1))
    seg((.20,lean+.08,1.36+bob),(.26,lean+.12,1.12+bob),.11,G); seg((-.20,lean+.08,1.36+bob),(-.08,lean+.42,1.22+bob),.11,G)
    hx,hy,_=q(*hd); c.new_path(); c.arc(hx,hy,.115*f,0,7); c.set_source_rgb(.72,.56,.45); c.fill(); c.arc(hx,hy-.045*f,.155*f,math.pi,0); c.close_path(); c.set_source_rgb(.17,.20,.16); c.fill()
    tx,ty,_=q(0,0,2.12); c.select_font_face('DejaVu Sans',0,1); c.set_font_size(22); e=c.text_extents(nm); w_=e[2] if not hasattr(e,'width') else e.width
    c.move_to(tx-w_/2,ty); c.set_source_rgb(*((1,.68,.2) if sp>.25 else (1,1,1))); c.show_text(nm); c.new_path()
def panel(c,x0,t,fn,ti,sub,ph):
    c.save(); c.rectangle(x0,0,PW,H); c.clip(); g=cairo.LinearGradient(0,0,0,H); g.add_color_stop_rgb(0,.36,.33,.27); g.add_color_stop_rgb(1,.50,.43,.33); c.set_source(g); c.paint(); cx=x0+PW/2
    for a,b,r,v in peb:
        y=(b-V*t)%40-16
        if y>16: continue
        X,Y,f=proj(a,y,0,cx); c.new_path(); c.save(); c.translate(X,Y); c.scale(max(1,r*f*(1.6+2*v)),max(.8,r*f*.6)); c.arc(0,0,1,0,7); c.restore(); q=.30+.32*v; c.set_source_rgba(q,q*.88,q*.70,.75); c.fill()
    M=[(fn(i,t),i) for i in range(N)]
    for (o,s),i in sorted(M,key=lambda m:-(m[0][0]*math.cos(.49)+lane[m[1]]*math.sin(.49))): man(c,lane[i],o,ph[i],s,cx,names[i],.92+.05*(i%3))
    c.rectangle(x0,0,PW,86); c.set_source_rgba(0,0,0,.55); c.fill(); c.set_source_rgb(1,1,1); c.set_font_size(27); c.move_to(x0+22,37); c.show_text(ti); c.set_font_size(18); c.set_source_rgb(.88,.88,.85); c.move_to(x0+22,67); c.show_text(sub); c.restore()
p=subprocess.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgra','-s','%dx%d'%(W,H),'-r',str(FPS),'-i','-','-c:v','libx264','-crf','20','-pix_fmt','yuv420p','-movflags','+faststart','/work/out/preview/volks_run_preview.mp4'],stdin=subprocess.PIPE)
phA=[i*1.3 for i in range(N)]; phB=phA[:]; pa=[now(i,0)[0] for i in range(N)]; pb=[new(i,0)[0] for i in range(N)]; mx=0
for fr in range(FPS*DUR):
    t=fr/FPS
    for i in range(N):
        a,b=now(i,t)[0],new(i,t)[0]; va,vb=V+(a-pa[i])*FPS,V+(b-pb[i])*FPS; pa[i],pb[i]=a,b; mx=max(mx,vb); phA[i]+=va/FPS*1.95; phB[i]+=vb/FPS*1.95
    s=cairo.ImageSurface(cairo.FORMAT_ARGB32,W,H); c=cairo.Context(s)
    panel(c,0,t,now,'NOW (1.8.37)','Only A sprints, then the order stays',phA); panel(c,PW,t,new,'NEW (plan)','A sprints, the others catch up, then B, then C ...',phB)
    c.set_source_rgb(0,0,0); c.rectangle(PW-2,0,4,H); c.fill(); s.flush(); p.stdin.write(bytes(s.get_data()))
p.stdin.close(); p.wait(); print('top speed vs jog',mx/V)
