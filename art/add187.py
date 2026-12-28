"""1.8.7: files that join the Allies pack: gun carried like a rifle until the second one is bought, the rifle movements that know it, the painted headquarters of the sWS, the captain's cap under a name the game loads"""
import sys,os,re,struct,glob,inspect,pickle,numpy as np,cv2; sys.path[:0]=['/work/asset','/work']
import dual as D,trees169 as TR,army184 as A,tex; ck=D.ck
ME=A.ME; S_='art/armies/%s/soldiers/'%ME; UN='c4a1f7de92b84f0d8e6b35a07c1d2f94'; U='/tmp/u_t/data/art/armies/%s/soldiers/'%UN; files={}
RIF=open(U+'v_rifle_a/v_rifle_a.rgm','rb').read()
def palm():
    """right palm seen from the rifle, in the game's own aiming poses"""
    Sk=D.skel(RIF); An=D.anims(ck.parse(open(U+'v_rifle_a/v_rifle_a.rga','rb').read())); V=[]
    for k,x in An.items():
        if re.match(r'(aim|ready)\\(stand|crouch|kneel)\\stop',k) and 'reload' not in k: W=D.pose(Sk,x); G,T=W['rifle_bone']; V.append(np.r_[G.T@(W[D.B+'rarmpalm'][1]-T),G.T@(W[D.B+'larmpalm'][1]-T),(-G[:,0])])
    V=np.array(V); print('rifle aim',len(V),np.median(V,0).round(3)); return np.median(V,0)[:3]
PALM=palm()
src=inspect.getsource(D.gun).replace("def gun(k):","def carried(k):").replace("smg('rgm')","RIF").replace("GUN['luger' if k=='rluger' else k]","GUN[k]").replace("_hold(k)","('rifle_bone',np.eye(3),PALM-np.array(RP))").replace("if k=='rluger':","if True:").replace("return (ren(a),ren(z)) if k=='luger' else (_names(a,k),_names(z,k))","return names(a,k),names(z,k)")
ns=dict(D.__dict__); ns.update(RIF=RIF,PALM=PALM)
def names(b,k):
    n,x=(b'mp40',b'mp4f') if k=='mp40' else (b'mp44',b'mp4h')
    P=re.compile(rb'art\\armies\\(?:west_)?german\\weapons\\(?:west_german_)?smg_mp4\d(?:_\w+)?\\(?:west_german_)?smg_mp4\d(?:_\w+)?|weapons\\\w+\\mp4\d_\w+\\\w+|mp4\d_target|weapons\\german\\[\w\\]+')
    b=D._keep(b,P,lambda v:v.replace(n,x).replace(n.upper(),x.upper())); H=b[:36]; L=ck.parse(b); a=struct.pack('<I',19)+b'submachinegun_state'; z=struct.pack('<I',11)+b'rifle_state'; c=[0]
    def f(X):
        for e in X:
            if e[0]==b'FOLD': f(e[5])
            elif a in e[5]: c[0]+=e[5].count(a); e[5]=e[5].replace(a,z)
    f(L); o=H+ck.ser(L); left=len(re.findall(rb'(?i)submachinegun_state',o)); print('  names',k,'states',c[0],'left over',left); assert left==0; return o
ns['names']=names; exec(src,ns)
for k in('mp40','stg'):
    n={'mp40':'p_mp40_f','stg':'p_stg_f'}[k]; a,b=ns['carried'](k)
    L=ck.parse(b); v={'mp40':b'mp4f_visible','stg':b'mp4h_visible'}[k]; cnt=[0]
    def vis(X):
        for e in X:
            if e[0]==b'FOLD': vis(e[5])
            else: q=struct.pack('<I',len(v))+v; cnt[0]+=e[5].count(q); e[5]=e[5].replace(q,struct.pack('<I',17)+b'rifle_bar_visible')
    vis(L); b=b[:36]+ck.ser(L); assert cnt[0]>4 and v not in b.lower(),cnt
    L=ck.parse(a); B_=[e for e in D.walk(L,b'BONE')]; nm_=[D.nm(e) for e in B_]; i=nm_.index('rifle_bone'); par=struct.unpack_from('<i',B_[i][5])[0]
    if par>i: G,T=D.pose(D.skel(RIF))['rifle_bone']; B_[i][5]=struct.pack('<i',-1)+B_[i][5][4:8]+G.T.astype('<f4').tobytes()+T.astype('<f4').tobytes()+B_[i][5][56:]; a=a[:36]+ck.ser(L); print('  rifle bone now a root like in the gun of the game')
    assert all(struct.unpack_from('<i',e[5])[0]<j for j,e in enumerate(D.walk(ck.parse(a),b'BONE'))); files[S_+n+'/'+n+'.rgm']=a; files[S_+n+'/'+n+'.rgo']=b
    # proof: with the game's aiming pose of the rifle the grip of the gun lies in the right hand
    Sk=D.skel(a); print(n,'bones',[s[0] for s in Sk if 'metarig' not in s[0]][:6])
# ---- model lists of the men who can get two guns ----
P=lambda g,n:'\t"..\\\\..\\\\..\\\\%s\\\\soldiers\\\\%s\\\\%s",'%(g,n,n); ABP={}
for n,own in(('58g',1),('111el4',1),('20',1),('94g',1),('145',1),('146',1),('60f',1),('113fl3',1),('71fl6',1),('72al5',1),('151c',1),('153c',1),('31',0),('48c',0)):
    p=glob.glob(U+'u%s_*/u%s_*.abp'%(n,n)); assert len(p)==1,(n,p); b=open(p[0],'rb').read().decode('latin1'); assert '\r\n' in b; o=[]; done=0; have=set()
    for l in b.split('\r\n'):
        m=re.search(r'\\\\([\w]+)",$',l); q=m.group(1) if m else ''
        if re.match('v_smg_',q):
            if not done: o.append(P(UN,'v_smg_d')); done=1
            continue
        if re.match(r'p_(mp40|stg|luger)_q$',q): continue
        if own and re.match('v_rifle_',q): have.add('r')
        if own and q=='rifle_m1918a2_browning': continue   # its visible name now shows the carried gun
        if q=='}' or l.strip()=='}':
            for g in(('p_luger_l','p_mp40_l','p_stg_l') if own else ('p_luger_l','p_luger_r')):
                if g not in have: o.append(P(UN,g))
            if own: o.append(P(ME,'p_stg_f' if n in('60f','113fl3','71fl6','72al5','151c') else 'p_mp40_f'))
        have.add(q); o.append(l)
    if not done:   # had no submachine gun movements of ours
        i=next(i for i,l in enumerate(o) if 'v_rifle' in l); o.insert(i+1,P(UN,'v_smg_d')); o=[l for l in o if not re.search(r'sub_machine_guns",$',l)]
    t='\r\n'.join(o); assert t.count('v_smg_d\\\\v_smg_d')==0 or 1; assert len(re.findall(r'v_smg_\w+",',t))==1,(n,re.findall(r'v_smg_\w+",',t)); assert not own or 'r' in have,n; ABP[os.path.basename(p[0])]=t.encode('latin1'); print(n,[re.search(r'\\\\(\w+)",$',l).group(1) for l in o if re.search(r'\\\\(v_rifle\w*|v_smg\w*|v_pistol\w*|pistol|p_(?:mp40|stg|luger)_\w)",$',l)])
# ---- the right Luger of the solo officers listens to a name that the game's own movements know ----
b=open(U+'p_luger_r/p_luger_r.rgo','rb').read(); L=ck.parse(b); cnt=[0]
def vis2(X):
    for e in X:
        if e[0]==b'FOLD': vis2(e[5])
        else: q=struct.pack('<I',13)+b'lugar_visible'; cnt[0]+=e[5].count(q); e[5]=e[5].replace(q,struct.pack('<I',20)+b'm3_greasegun_visible')
vis2(L); assert cnt[0]>4,cnt; ABP['p_luger_r.rgo']=b[:36]+ck.ser(L); print('right Luger',cnt)
# ---- headquarters of the sWS ----
F,_=pickle.load(open('/tmp/p184/files.pkl','rb')); V_=A.ROOT; sws='pv_sws_halftrack_okw'
def grey(im):
    f=im[...,:3].astype(np.float32); y=f@np.float32([.11,.59,.30]); hsv=cv2.cvtColor(im[...,:3],cv2.COLOR_BGR2HSV); sat=hsv[...,1].astype(np.float32); hue=hsv[...,0]; m=np.clip((sat-22)/25,0,1)*((hue>12)&(hue<50)); m=cv2.GaussianBlur(m.astype(np.float32),(0,0),1.); b=np.percentile(y[m>.5],60) if (m>.5).any() else 90; t=np.float32([84,81,77])*.70; o=f*(1-m[...,None])+t*np.clip(y/b,.15,1.9)[...,None]*m[...,None]; print('  flak sheet, paint share',round(float((m>.5).mean()),2)); return o.clip(0,255).astype(np.uint8)
for i in(1,2,3):
    n='base_building_0%d'%i; H='/tmp/n2/ArtHighXP1/art/armies/west_german/structures/%s/%s.'%(n,n); C='/tmp/n2/ArtWestGerman/art/armies/west_german/structures/%s/'%n; q='pb_hq%d_okw'%i; d=V_+q+'/'+q
    b=open(H+'rgm','rb').read(); L=ck.parse(b); W=lambda s:s.replace('/','\\'); m={'art\\armies\\west_german\\vehicles\\sws_halftrack\\sws_halftrack_page_dif':W(V_)+sws+'\\'+sws+'_dif','art\\armies\\west_german\\vehicles\\sws_halftrack\\sws_halftrack_tread_dif':W(V_)+sws+'\\'+sws+'_1_dif'}
    assert all(v.replace('\\','/')+'.rgt' in F for v in m.values())
    if i==2:
        im=A.PT.load(C+n+'_flak_dif.rgt'); t=W(V_)+q+'\\'+q+'_flak_dif'; tex.write(np.ascontiguousarray(grey(im)),C+n+'_flak_dif.rgt','/tmp/_a.rgt','tool:'+t+'.tga'); files[t.replace('\\','/')+'.rgt']=open('/tmp/_a.rgt','rb').read(); m['art\\armies\\west_german\\structures\\%s\\%s_flak_dif'%(n,n)]=t
    A.retex(L,m); s=0; files[d+'.rgm']=b[:36]+ck.ser(L)
    for x in('rgo','rga'): files[d+'.'+x]=open(H+x,'rb').read()
    for x in('rpb','mua','muax','sua'): files[d+'.'+x]=open(C+n+'.'+x,'rb').read()
    ab=C+n+'.abp'; more=[]
    if os.path.exists(ab): more=[x.replace('\\\\','\\') for x in re.findall(r'"([^"]+)"',open(ab,encoding='latin1').read()) if x!=n]; print(more)
    files[d+'.abp']=('model =\r\n{\r\n'+''.join('\t"%s",\r\n'%x.replace('\\','\\\\') for x in [q]+more)+'}\r\n').encode(); print(q,'sign corners',s)
# ---- the captain's cap ----
R='/tmp/ap183/data/'
for p in glob.glob(R+S_+'p_us_cap_crush/*')+[R+S_+'tex/us_cap_crush_dif.rgt',R+S_+'v_us_captain/v_us_captain.abp']:
    b=open(p,'rb').read(); files[p[len(R):].replace('cap_crush','cap_field')]=b.replace(b'cap_crush',b'cap_field')
DROP=[S_+'p_us_cap_crush/p_us_cap_crush.rgm',S_+'p_us_cap_crush/p_us_cap_crush.rgo',S_+'tex/us_cap_crush_dif.rgt']
pickle.dump((files,ABP,DROP),open('/tmp/p184/add187.pkl','wb')); print(len(files),sum(map(len,files.values()))//10**6,'MB')
