"""unit icons and portraits in the game's own style: no coloured square, the head alone with a small white sign, portraits on old paper"""
import sys; s=open('/tmp/chk.py').read(); exec(s[:s.index("if __name__")]); sys.path.insert(0,'/tmp/ui'); import dec
I=dec.I; OUT='/work/coh2.vplus-mod/tools/uniform_icons/'; al=os.listdir(R0); f=lambda a:next((x for x in al if x.split('_')[0]=='u%s'%a),None) or next(x for x in sorted(al) if re.match(r'u%s(?!\d)'%re.match(r'\d+',str(a)).group(),x))
u='Icons_units_unit_'
import symbols as SY
# picture: man, head, colour, sign (the game's own by unit name, or one of the new signs with +)
UNIT={63:('63al1','01','blond','german_grenadier'),55:('55c','09','gold','german_panzer_grenadier'),58:('58g','11','light','german_assault_grenadier'),60:('60f','13','blond','german_stormtroopers'),65:('65a','07','gold','german_ostruppen'),51:(51,'10','gold','german_luftwaffe_new'),50:(50,'13','dark','+wehrmacht_command'),48:('48c','01','blond','german_officer'),59:(166,'10','blond','+field_officer'),100:(100,'12','brown','+assault_officer'),102:(102,'07','light','german_urban'),114:('114gl2','12','brown','+jaeger_officer'),57:('57h','11','brown','+reserves'),
 79:('79g','09','blond','west_german_volksgrenadi'),42:('42c','01','light','west_german_waffen_honor'),32:('32c','12','gold','west_german_panzerfusili'),121:('121al7','13','blond','west_german_fallschirm'),120:('120bl7','10','light','west_german_jaeger'),97:(97,'10','blond','west_german_terror_offic'),
 85:(25,'11','brown','+leather_coats'),1:(127,'07','gold','+sa_police'),18:('150','09','blond','+knights_cross'),145:(145,'12','blond','+guard_command'),23:('153c','13','blond','+ss_command'),31:(31,'11','blond','+ss_officer'),99:(99,'10','gold','+okw_field_officer'),20:(20,'07','light','+white_tunics'),140:('162c','01','blond','+political_command')}
SIGN=UNIT
def sign(n):
    """the white sign in the corner of the game's picture, with its shadow"""
    if n[0]=='+':
        p=SY.png(SY.make()[n[1:]],28).astype(np.float32); m=np.zeros((64,64),np.float32); m[1:29,1:29]=p[...,0]/245*p[...,3]/255; return m.clip(0,1)
    k=[x for x in I if x.startswith(u+n)]; k=u+n if u+n in k else sorted(k,key=len)[0]; a=I[k].astype(np.float32); m=(a[...,:3].min(2)>150)&(a[...,:3].max(2)-a[...,:3].min(2)<28)&(a[...,3]>120); m[26:]=0; m[:,28:]=0
    q,l,st,_=cv2.connectedComponentsWithStats(m.astype(np.uint8),connectivity=8); m=np.isin(l,[i for i in range(1,q) if st[i,4]>=6 and st[i,0]<20]); return m.astype(np.float32)
HD={}
def head_(look,W,H,y0,y1,ang,cx):
    P=man_(f(look),*HD.get(look,('09','blond'))); a=render(P,ang,H,W,y0,y1,bg=40,cx=cx).astype(np.float32); z=render(P,ang,H,W,y0,y1,bg=44,cx=cx).astype(np.float32); on=(np.abs(z-a).max(2)<.5).astype(np.float32); on=cv2.GaussianBlur(cv2.erode(on,np.ones((3,3))),(0,0),.9); return a,on
import roster as Ro_
def painted(a):
    """less like a 3D model, more like the painted heads of the game: soft planes, stronger light and shadow"""
    b=cv2.bilateralFilter(a.clip(0,255).astype(np.uint8),9,26,7).astype(np.float32); L=b.mean(2,keepdims=True); b=L+(b-L)*.74; b=255*(b/255).clip(0,1)**1.42*1.0+13; return cv2.addWeighted(b,1.55,cv2.GaussianBlur(b,(0,0),3),-.55,0).clip(0,255)
def icon(m):
    l_=str(UNIT[m][0]); HD[l_]=UNIT[m][1:3]; a,on=head_(l_,320,320,1.615,2.012,-9,0.); a=painted(a); y=np.arange(320)[:,None]; on=on*np.clip((312-y)/22,0,1)*np.clip(np.minimum(np.arange(320),319-np.arange(320))/16,0,1)[None]
    al_=cv2.resize(on,(58,58),interpolation=cv2.INTER_AREA); c=cv2.resize(a*on[...,None],(58,58),interpolation=cv2.INTER_AREA)/np.maximum(al_,1e-3)[...,None]; c=cv2.addWeighted(c,1.4,cv2.GaussianBlur(c,(0,0),.9),-.4,0)
    o=np.zeros((64,64,4),np.float32); o[4:62,6:64,:3]=c; o[4:62,6:64,3]=al_; g=sign(UNIT[m][3]); sh=cv2.GaussianBlur(cv2.dilate(g,np.ones((3,3))),(0,0),.9)*.8; A=o[...,3]; na=sh+A*(1-sh); o[...,:3]=(np.array((14,14,14))*sh[...,None]+o[...,:3]*(A*(1-sh))[...,None])/np.maximum(na,1e-3)[...,None]; o[...,3]=na
    o[...,:3]=o[...,:3]*(1-g[...,None])+np.array((236,238,238))*g[...,None]; o[...,3]=np.maximum(o[...,3],g); o[...,3]*=255; return o.clip(0,255).astype(np.uint8)
def paper():
    k=[x for x in I if 'portraits_unit' in x and '_s' in x and 'german' in x and I[x].shape[:2]==(190,152)]; S_=np.stack([I[x][...,:3] for x in k]).astype(np.float32); return np.median(S_,0),I['Icons_portraits_unit_german_officer_s_portrait'] if 'Icons_portraits_unit_german_officer_s_portrait' in I else I[k[0]]
def portrait(look):
    med,ref=paper(); H,W=190*3,152*3; a,on=head_(look,W,H,1.47,2.03,-10,0.); a=painted(a); y,x=np.mgrid[:H,:W]; on=on*np.clip((H-54-y)/60,0,1)*np.clip(np.minimum(x-20,W-20-x)/46,0,1); a=cv2.resize(a,(152,190),interpolation=cv2.INTER_AREA); on=cv2.resize(on.astype(np.float32),(152,190),interpolation=cv2.INTER_AREA)[...,None]
    y,x=np.mgrid[:190,:152]; e=np.clip(np.minimum(np.minimum(x-14,137-x)/16,np.minimum(y-5,176-y)/9),0,1)[...,None]; r=np.random.RandomState(3); n=cv2.GaussianBlur(r.normal(0,1,(190,152)).astype(np.float32),(0,0),11); n/=n.std(); sm=np.array((196,212,216),np.float32)*(1-.26*np.clip(1-((x-76)/62.)**2-((y-80)/85.)**2,0,1)[...,None])+n[...,None]*7
    bg=ref[...,:3].astype(np.float32)*(1-e)+sm*e; o=bg*(1-on)+a*1.12*on; o=o.clip(0,255); return np.dstack([o,ref[...,3]]).astype(np.uint8)
if __name__=='__main__':
    r=[]
    for m in SIGN: i=icon(m); cv2.imwrite(OUT+'u%d.png'%m,i); r.append((str(m),i))
    import subprocess; subprocess.run(['python3','/work/asset/symbols.py'],check=True)
    for n,l in (('okw','150'),('heer','50')): cv2.imwrite(OUT+'portrait_%s.png'%n,portrait(l))
    P_=[]
    for k,(l,h,c) in Ro_.PORTRAIT.items(): HD[str(l)]=(h,c); i=portrait(str(l)); cv2.imwrite(OUT+'p_%s.png'%k,i); P_.append(i[...,:3])
    while len(P_)%10: P_.append(np.zeros((190,152,3),np.uint8))
    cv2.imwrite('/tmp/ports.png',np.vstack([np.hstack(P_[j:j+10]) for j in range(0,len(P_),10)]))
    def on(i,bg=(58,62,60)): k=i[...,3:]/255.; return (i[...,:3]*k+np.array(bg)*(1-k)).astype(np.uint8)
    og=[on(I[u+x]) for x in ('german_grenadier','german_officer','german_stormtroopers','west_german_volksgrenadiers','german_sniper') if u+x in I]; og=[cv2.copyMakeBorder(x[:64,:64],0,64-x[:64].shape[0],0,64-x[:,:64].shape[1],cv2.BORDER_CONSTANT) for x in og]
    c=[on(i) for _,i in r]+og; 
    while len(c)%10: c.append(np.zeros((64,64,3),np.uint8))
    g=np.vstack([np.hstack(c[j:j+10]) for j in range(0,len(c),10)]); g=cv2.resize(g,None,fx=3,fy=3,interpolation=cv2.INTER_CUBIC); p=np.hstack([cv2.resize(on(cv2.imread(OUT+'portrait_%s.png'%n,-1)),None,fx=2.5,fy=2.5) for n in ('okw','heer')]+[cv2.resize(on(I['Icons_portraits_unit_german_officer_s_portrait'][:190,:152]),(380,475))])
    p=cv2.copyMakeBorder(p,0,0,0,g.shape[1]-p.shape[1],cv2.BORDER_CONSTANT); cv2.imwrite('/tmp/c.png',np.vstack([g,p]))
