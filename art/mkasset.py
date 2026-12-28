"""Builds the V+ asset pack (SGA v7, laid out like the published Workshop asset packs). Each soldier = a copy of a base-game soldier model whose diffuse texture points into this pack."""
import sys,os,struct,zlib,hashlib,time; sys.path.insert(0,'/work/asset')
import importlib.util as u; s=u.spec_from_file_location('ck','/work/asset/chunk.py'); ck=u.module_from_spec(s); s.loader.exec_module(ck)
import tex,cv2
GUID='c4a1f7de92b84f0d8e6b35a07c1d2f94'; NAME='COH2 V+ Uniforms'
def retarget(rgm,old,new):
    """diffuse texture reference old -> new, in the texture list and in the material"""
    L=ck.parse(open(rgm,'rb').read()); o,n=old.encode(),new.encode(); c=0
    def f(X):
        nonlocal c
        for e in X:
            if e[1]==b'TSET' and e[3].rstrip(b'\0')==o:
                e[3]=e[3].replace(o,n); p=e[5][0]; k=struct.unpack_from('<I',p[5],0)[0]; t=p[5][4:4+k].replace(o,n); p[5]=struct.pack('<I',len(t))+t+p[5][4+k:]; c+=1
            elif e[1]==b'\0VAR':
                d=e[5]; a=struct.unpack_from('<I',d,0)[0]; key=d[4:4+a]; ty,k=struct.unpack_from('<2I',d,4+a); v=d[12+a:12+a+k]
                if v.rstrip(b'\0')==o: v=n+b'\0'; e[5]=d[:4+a]+struct.pack('<2I',ty,len(v))+v; c+=1
            elif e[0]==b'FOLD': f(e[5])
    f(L); assert c==2,c; return open(rgm,'rb').read()[:36]+ck.ser(L)
# weapons and props of the base game's Panzergrenadier: MP 40, StG 44 (mp44_default), rifles, Panzerfaust, grenades, engineer tools
ABP='model =\r\n{\r\n'+''.join('\t"%s",\r\n'%x.replace('/','\\\\') for x in ('../../../common/completemotiontree.abp','../../../common/engineer.abp','../../weapons/stielgranate_bundled/stielgranate_bundled','../../weapons/stielgranate/stielgranate',
    '../../weapons/rifle_kar98/rifle_kar98','../../weapons/smg_mp40/smg_mp40','../../weapons/pistol_luger/pistol_luger','../../weapons/rifle_g43_sniper/rifle_g43_sniper','../../../west_german/weapons/smg_mp44_default/smg_mp44_default',
    '../../../soviet/weapons/satchel_charge/satchel_charge','../../../common/props/medic_kit/medic_kit','../../weapons/rifle_grenade_launcher/rifle_grenade_launcher','../../weapons/riflegrenade_ggp40/riflegrenade_ggp40',
    '../../weapons/panzerfaust_100/panzerfaust_100'))+'\tMAIN,\r\n}\r\n'
def soldier(name,png,src_dir,hi_dir,base,army,files,nrm=None):
    d='art/armies/%s/soldiers/%s/'%(GUID,name); w=d.replace('/','\\')+name
    old='art\\armies\\%s\\soldiers\\%s\\%s_dif'%(army,base,base)
    abp=ABP; assert army=='german'; abp=abp.replace('MAIN','"%s"'%base)
    abp=abp.replace('"..\\\\..\\\\weapons\\\\','"..\\\\..\\\\..\\\\%s\\\\weapons\\\\'%army); assert abp.count('"%s"'%base)==1; abp=abp.replace('"%s"'%base,'"..\\\\..\\\\..\\\\%s\\\\soldiers\\\\%s\\\\%s"'%(GUID,name,name))
    files[d+name+'.abp']=abp.encode('latin1')
    for x in ('mua','muax','sua'): files[d+name+'.'+x]=open('%s/%s.%s'%(src_dir,base,x),'rb').read()
    files[d+name+'.rgm']=retarget('%s/%s.rgm'%(hi_dir,base),old,w+'_dif'); files[d+name+'.rgo']=open('%s/%s.rgo'%(hi_dir,base),'rb').read()
    if nrm:   # own normal map as well
        open('/tmp/_m.rgm','wb').write(files[d+name+'.rgm']); files[d+name+'.rgm']=retarget('/tmp/_m.rgm',old[:-3]+'nrm',w+'_nrm'); files[d+name+'_nrm.rgt']=open(nrm,'rb').read()
    tex.write(cv2.imread(png),'%s/%s_dif.rgt'%(src_dir,base),'/tmp/_t.rgt','tool:'+w+'_dif.tga'); files[d+name+'_dif.rgt']=open('/tmp/_t.rgt','rb').read()
def sga(out,files,info):
    B=0x98; names=bytearray(); fo=[]; fi=[]; blobs=[]; drives=[]; pos=0; now=int(time.time())
    def name(t): o=len(names); names.extend(t.encode('latin1')+b'\0'); return o
    for alias,tree in ((b'data',files),(b'info',info)):
        base=len(fo); lst=['']; dirs={''}
        for p in tree:
            q=p.split('/')[:-1]
            for i in range(len(q)): dirs.add('/'.join(q[:i+1]))
        kids=lambda p:sorted(x for x in dirs if x and (x.rsplit('/',1)[0] if '/' in x else '')==p); span={}
        def rec(p):
            k=kids(p); st=len(lst); lst.extend(k); span[p]=(st,st+len(k))
            for x in k: rec(x)
        rec(''); f0=len(fi); rng={}
        def files_of(p):
            s=len(fi)
            for q in sorted(x for x in tree if (x.rsplit('/',1)[0] if '/' in x else '')==p):
                z=zlib.compress(tree[q],9); fi.append([q.rsplit('/',1)[-1],len(z),len(tree[q]),zlib.crc32(z)&0xffffffff]); blobs.append(z)
            rng[p]=(s,len(fi)) if len(fi)>s else (0,0)
            for x in kids(p): files_of(x)
        files_of('')
        for p in lst: fo.append([name(p.replace('/','\\')),base+span[p][0],base+span[p][1],*rng[p]])
        drives.append((alias,base,len(fo),f0,len(fi),base))
    F=b''
    for (n,cs,ds,crc) in fi: F+=struct.pack('<5I2B2I',name(n),pos,cs,ds,now,1,1,crc,0); pos+=cs
    toc=bytearray(40); dp=40
    for a,*v in drives: toc+=a.ljust(64,b'\0')*2+struct.pack('<5I',*v)
    fp=len(toc)
    for x in fo: toc+=struct.pack('<5I',*x)
    ip=len(toc); toc+=F; np_=len(toc); toc+=names; hp=len(toc)
    struct.pack_into('<10I',toc,0,dp,len(drives),fp,len(fo),ip,len(fi),np_,len(fo)+len(fi),hp,262144)
    gid=next(iter(info)).split('.')[0]; assert len(gid)==32 and all(gid in q or not q.startswith('art/armies/') for q in files)
    head=b'_ARCHIVE'+struct.pack('<2H',7,0)+gid.encode('utf-16-le').ljust(128,b'\0')+struct.pack('<3I',len(toc),B+len(toc)+256,1); assert len(head)==B
    open(out,'wb').write(head+toc+b'\0'*256+b''.join(blobs))
if __name__=='__main__':
    files={}; soldier('ss_officer','/work/asset/ss_black_v4.png','/work/asset/src/off/ArtGermanEF','/work/asset/src/off/ArtHigh','officer','german',files,'/work/asset/ss_black_nrm.rgt')
    info={GUID+'.info':('hidden = false\r\nname = "%s"\r\ndescription = "Uniforms for COH2 V+ Mod. This item only holds the art; it does nothing without the mod."\r\ndependencies = \r\n{\r\n}\r\n'%NAME).encode()}
    out=sys.argv[1]; sga(out,files,info); print(out,os.path.getsize(out),[ (k.split('/')[-1],len(v)) for k,v in files.items()])
