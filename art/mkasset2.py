"""V+ asset pack, all uniforms. python3 mkasset2.py out.sga  (list: UNITS)"""
import sys,os,struct; sys.path.insert(0,'/work/asset'); import mkasset as m,tex,cv2
R='/work/asset/'; F=R+'final_%s.png'
BASES={'officer':(R+'src/off/ArtGermanEF',R+'src/off/ArtHigh','officer','art\\armies\\german\\soldiers\\officer\\officer',None),
 'coat':(R+'src/m2/officer/skins/winter/ArtGermanEF',R+'src/m2/officer/skins/winter/ArtHigh','officer','art\\armies\\german\\soldiers\\officer\\skins\\winter\\officer',R+'src/off/ArtHigh/officer.rgo'),
 'hmg':(R+'src/m2/hmg/ArtGermanEF',R+'src/m2/hmg/ArtHigh','hmg','art\\armies\\german\\soldiers\\hmg\\hmg',None)}
# folder name in the pack, texture, model, parts left out, own normal map
_h=('accessory',)
UNITS=[('ss_officer','v_kc_a','officer',(),1),('ss_officer_b','v_ss_officer_b','officer',(),1),('ss_officer_c','v_kc_c','officer',(),1),('ss_white','ss_white_tunic','officer',(),1),('ss_coat','v_ss_general_coat','coat',(),0),('ss_guard','ss_honor_guard','hmg',_h,0),('ss_guard_b','v_guard_b','hmg',_h,0),
 ('sa_leader','v_sa_leader','officer',(),0),('sa_leader_b','v_sa_leader_b','officer',(),0),('sa_black','sa_black','officer',(),0),('sa_black_b','v_sa_black_b','officer',(),0),
 ('sa_man','v_sa_man','officer',('hat',),0),('sa_man_b','v_sa_man_b','officer',('hat',),0),('sa_allblack','v_sa_allblack','officer',(),0),('sa_black_c','v_sa_black_c','officer',(),0),('sa_coat','sa_long_coat','coat',(),0),
 ('gray_man','v_gray_man_a','hmg',_h,0),('gray_man_b','v_gray_man_b','hmg',_h,0),('gray_officer','v_gray_officer_a','officer',(),1),('gray_officer_b','v_gray_officer_b','officer',(),1),('gray_general','v_gray_general','officer',(),1),
 ('gray_coat','ss_gray_long_coat','coat',(),0),('gray_coat_b','v_gray_coat_b','coat',(),0),('leather','ss_leather_coat','coat',(),0),('leather_b','v_leather_b','coat',(),0),
 ('green_man','ss_green_soldier','hmg',_h,0),('green_man_b','v_green_man_b','hmg',_h,0),('green_man_c','v_green_man_c','hmg',_h,0),('green_officer','ss_green_officer','officer',(),0),('green_coat','ss_green_general_coat','coat',(),0),
 ('heer_man','v_heer_man_a','hmg',_h,0),('heer_man_b','v_heer_man_b','hmg',_h,0),('heer_man_c','v_heer_man_c','hmg',_h,0),('heer_officer','heer_officer','officer',(),0),('heer_officer_b','v_heer_officer_b','officer',(),0),('heer_general','heer_general','officer',(),0),('heer_coat','heer_general_coat','coat',(),0),
 ('dark_man','heer_soldier_dark','hmg',_h,0),('dark_man_b','v_dark_man_b','hmg',_h,0),('dark_officer','heer_officer_dark','officer',(),0),('dark_officer_b','v_dark_officer_b','officer',(),0),('dark_general','heer_general_dark','officer',(),0)]
# men who can carry a pistol: same list as the game's own officer (common pistol = the animations of the hand and arm), plus the rifles and the StG 44
G_='../../../german/weapons/'
PISTOL='model =\r\n{\r\n'+''.join('\t"%s",\r\n'%x.replace('/','\\\\') for x in ('../../../common/completemotiontree.abp','../../../common/weapons/pistol/pistol','../../../common/props/medic_kit/medic_kit',G_+'smg_mp40/smg_mp40',G_+'pistol_luger/pistol_luger',G_+'stielgranate/stielgranate',
    G_+'rifle_kar98/rifle_kar98','../../../west_german/weapons/smg_mp44_default/smg_mp44_default',G_+'panzerfaust_100/panzerfaust_100'))+'\t"%s",\r\n}\r\n'
PISTOL_MEN=('heer_coat',)   # the officer with the Luger; everybody else carries rifles, machine pistols or picked up guns
NO_PISTOL=tuple(u[0] for u in UNITS if u[0] not in PISTOL_MEN)
FG42=('ss_coat','gray_coat','gray_coat_b','leather')
def hide(b,words):
    L=m.ck.parse(b); n=0
    def f(X):
        nonlocal n
        for e in X:
            if e[1]==b'MRGM':
                c=e[5][0]; d=bytearray(c[5]); q=5
                while True:
                    k=struct.unpack_from('<I',d,q)[0]
                    if k==0 or k%3 or k>90000: break
                    z=q+4+2*k; l=struct.unpack_from('<I',d,z+13)[0]
                    if l>80: break
                    nm=d[z+17:z+17+l].decode('latin1').lower()
                    if any(w in nm for w in words): d[q+4:z]=d[q+4:q+6]*k; n+=1       # every triangle collapses into one point
                    q=z+17+l
                c[5]=bytes(d)
            elif e[0]==b'FOLD': f(e[5])
    f(L); assert n>=1,n; return b[:36]+m.ck.ser(L)
def build(units):
    files={}
    for name,png,base,no,nrm in units:
        src,hi,b,ref,rgo=BASES[base]; d='art/armies/%s/soldiers/%s/'%(m.GUID,name); w=d.replace('/','\\')+name
        abp=m.ABP.replace('MAIN','"%s"'%b).replace('"..\\\\..\\\\weapons\\\\','"..\\\\..\\\\..\\\\german\\\\weapons\\\\'); assert abp.count('"%s"'%b)==1; files[d+name+'.abp']=abp.replace('"%s"'%b,'"..\\\\..\\\\..\\\\%s\\\\soldiers\\\\%s\\\\%s"'%(m.GUID,name,name)).encode('latin1')
        if base!='hmg' and name not in NO_PISTOL: files[d+name+'.abp']=(PISTOL%('..\\\\..\\\\..\\\\%s\\\\soldiers\\\\%s\\\\%s'%(m.GUID,name,name))).encode('latin1')
        if name not in PISTOL_MEN:   # guns the standard squads can pick up or are given
            k_=files[d+name+'.abp']; q_=b'german\\\\weapons\\\\rifle_kar98\\\\rifle_kar98",\r\n'; assert k_.count(q_)==1,k_
            more=b'\t"..\\\\..\\\\..\\\\british\\\\weapons\\\\boys_at_rifle\\\\boys_at_rifle",\r\n'+(b'\t"..\\\\..\\\\..\\\\west_german\\\\weapons\\\\rifle_fg42\\\\rifle_fg42",\r\n' if name in FG42 else b''); files[d+name+'.abp']=k_.replace(q_,q_+more)
        for x in ('mua','muax','sua'): files[d+name+'.'+x]=open('%s/%s.%s'%(src,b,x),'rb').read()
        g=m.retarget('%s/%s.rgm'%(hi,b),ref+'_dif',w+'_dif')
        if nrm: open('/tmp/_m.rgm','wb').write(g); g=m.retarget('/tmp/_m.rgm',ref+'_nrm',w+'_nrm'); files[d+name+'_nrm.rgt']=open(R+'ss_black_nrm.rgt','rb').read()
        files[d+name+'.rgm']=hide(g,no) if no else g; files[d+name+'.rgo']=open(rgo or '%s/%s.rgo'%(hi,b),'rb').read()
        I=cv2.imread(F%png); assert I is not None,png; tex.write(I,'%s/%s_dif.rgt'%(src,b),'/tmp/_t.rgt','tool:'+w+'_dif.tga'); files[d+name+'_dif.rgt']=open('/tmp/_t.rgt','rb').read()
    return files
if __name__=='__main__':
    f=build(UNITS); K_='src/kubel/'; k_='vplus_kubelwagen'; kd='art/armies/%s/vehicles/%s/'%(m.GUID,k_)   # VW Typ 82 by Kesenkai (Sketchfab, CC BY 4.0) on the bones of the game's own car: kub1.py, kub2.py
    ab=open(K_+'kubelwagen.abp','rb').read(); assert ab.count(b'\t"kubelwagen",')==1; f[kd+k_+'.abp']=ab.replace(b'\t"kubelwagen",',('\t"..\\\\..\\\\..\\\\%s\\\\vehicles\\\\%s\\\\%s",'%(m.GUID,k_,k_)).encode())
    for x in ('mua','muax','sua','rpb','rgo','rga'): f[kd+k_+'.'+x]=open(K_+'kubelwagen.'+x,'rb').read()
    for x in ('.rgm','_dif.rgt','_nrm.rgt'): f[kd+k_+x]=open(K_+k_+x,'rb').read()
    info={m.GUID+'.info':('hidden = false\r\nname = "%s"\r\ndescription = "Uniforms for COH2 V+ Mod. This item only holds the art; it does nothing without the mod. Kuebelwagen based on Volkswagen Typ-82 by Kesenkai (sketchfab.com), CC BY 4.0, simplified and adapted."\r\ndependencies = \r\n{\r\n}\r\n'%m.NAME).encode()}
    m.sga(sys.argv[1],f,info); print(sys.argv[1],os.path.getsize(sys.argv[1]),len(f))
