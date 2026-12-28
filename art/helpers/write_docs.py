import sys,re; sys.path[:0]=['/work/asset','/work']
import skin185 as S
R='/work/coh2.vplus-mod/'
# colour chart with a real u-umlaut
import PIL.Image as I,PIL.ImageDraw as W,PIL.ImageFont as T,glob
im=I.open(R+'docs/images/colours.png'); d=W.Draw(im); fn=[p for p in glob.glob('/usr/share/fonts/**/*.ttf',recursive=True) if re.search('DejaVuSans.ttf|LiberationSans-Regular|NotoSans-Regular',p)][0]
d.rectangle((14,146,215,170),fill=(32,33,35)); d.text((16,147),'Kübelwagen gray',(230,230,230),T.truetype(fn,17)); im.save(R+'docs/images/colours.png')
NM={'tiger':'Tiger','panther_ausf_g':'Panther','king_tiger_sdkfz_182':'King Tiger','jagdtiger':'Jagdtiger','sturmtiger':'Sturmtiger','hetzer':'Hetzer','jagdpanzer_iv_sdkfz_162':'Jagdpanzer IV','stug_iii':'StuG III','panzer_iv_sdkfz_ausf_i':'Panzer IV','ostwind_flak_panzer':'Ostwind','brummbar':'Brummbär','elefant':'Elefant','panzer_ii_luchs_sdkfz_123':'Luchs','puma_sdkfz_234':'Puma','sdkfz_222':'Sd.Kfz. 222','sdkfz_250':'Sd.Kfz. 250','halftrack':'Half-track with canvas','halftrack_sdkfz_251':'Sd.Kfz. 251','halftrack_sdkfz_251_flak':'Sd.Kfz. 251/17 Flak','halftrack_sdkfz_251_infrared':'Sd.Kfz. 251/20 infrared','panzerwerfer':'Panzerwerfer 42','opel_blitz':'Opel Blitz','sws_halftrack':'sWS','goliath':'Goliath','kubelwagen':'Kübelwagen',
'pak40':'Pak 40','pak43':'Pak 43','lefh18':'leFH 18','grw34':'GrW 34 mortar','pak36':'Pak 36','m120':'12 cm mortar','grw36':'5 cm mortar','leig18':'leIG 18','rak43':'Raketenwerfer 43','flak38':'Flak 38','pak38':'Pak 38','sfh18':'sFH 18','88':'8.8 cm Flak','mg08':'MG 08'}
C={'kub':'Kübelwagen gray','medium':'medium gray','wgrey':'dark gray','faded':'light gray','cool15':'light cool gray','coold':'dark cool gray','dg':'dunkelgelb','dusty':'dusty yellow','earth':'earth yellow','ochre':'ochre','beige':'beige'}; L={'fresh':1,'used':2,'worn':3,'w4':4,'w5':5}; CM={'olive':'olive green','brown':'red-brown'}
rows=[]
for n,(a,b,c,x,y) in S.T.items(): rows.append('| %s | %s | %d | %s%s | %d |'%(NM[n],C[a],L[x],C[b],' + '+' and '.join(CM[z] for z in c)+' camouflage' if c else '',L[y]))
PAINT='| Vehicle or gun | OKW colour | Cond. | Ostheer colour | Cond. |\n|---|---|---|---|---|\n'+'\n'.join(rows)
RD=open('/tmp/doc/README.src').read(); DC=open('/tmp/doc/DOCS.src').read().replace('@@PAINT@@',PAINT); CH=open('/tmp/doc/CHANGES.src').read()
open(R+'README.md','w').write(RD); open(R+'DOCS.md','w').write(DC)
old=open('/tmp/doc/CHANGELOG.pc').read(); i=old.index('## 1.5.1'); assert not old[:i].strip(); open(R+'CHANGELOG.md','w').write(CH.rstrip()+'\n\n'+old[i:])
for f in('README.md','DOCS.md','CHANGELOG.md'):
    t=open(R+f).read(); print(f,len(t.split()),'words; kriegspiel in new part:',len(re.findall('(?i)kriegspiel',t if f!='CHANGELOG.md' else CH)))
    import os
    for p in re.findall(r'\]\(((?!http|#)[^)]+)\)|src="([^"h][^"]+)"',t):
        q=(p[0] or p[1]).split('#')[0]
        if q and not os.path.exists(R+q): print('  missing',q)
