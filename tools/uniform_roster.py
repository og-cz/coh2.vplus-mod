"""which look every man of a squad wears. A letter behind the number is his gear: a bread bag + canteen, b gas mask tin + shelter roll, c binoculars + map case,
d pack + spade, e MP 40 pouches + bread bag, f StG pouches + gas mask tin, g closer cut trousers, h knitted hood, m machine gunner's ammunition belts + hood, n no cap. l and a number: other trousers and boots (legs2.py)"""
import re
DRESS=[('vplus141_grenadier_squad_mp',('57h','63al1','177g','112bl2')),('vplus141_panzer_grenadier_squad_mp',('67el1','113el3','178b','55c')),('vplus141_assault_grenadier_squad_mp',('58g','111el4','63el1','65dl3','112el2')),('vplus141_stormtrooper_squad_mp',('60f','113fl3','114fl1','178d')),
 ('vplus141_urban_assault_panzer_grenadier_squad_mp',('67dl2','68el3','67a','114el1',102)),('vplus141_sniper_squad_mp',('113al4',)),('vplus141_ostruppen_squad_mp',('57h','65al2','65bl1','66a',57,'112gl3')),
 ('vplus141_ostruppen_squad_reserves_mp',('57h','65bl3','111a',57,'111al1','112gl2')),('vplus141_assault_officer_squad_luftwaffe_variant_mp',(51,'58c','64el2','112el1','66a')),('vplus141_officer_squad_mp',('48c',)),('field_officer_squad_mp',('166c',)),
 ('vplus141_assault_officer_squad_mp',(100,'63el2','111el1','112d','112bl3')),('vplus141_jaeger_officer_squad_mp',('60c','67al1','68bl3','114gl2','68d')),
 ('vplus141_volksgrenadier_squad_mp',('79g','108al5','109bl6','110dl2','69a')),('vplus141_obersoldaten_squad_mp',('62h','116al6','117b','42c')),('vplus141_panzerfusilier_squad_mp',('71al5','118b','119gl6','61h','32c')),('vplus141_fallschirmjager_squad_mp',('121al7','76bl7','121gl5','103h')),
 ('vplus141_jaeger_light_infantry_recon_squad_mp',('120bl7','70al6','62h','42c')),('vplus141_terror_officer_squad_mp',(97,158,159,160))]
OST_MG,OKW_MG,OST_GUN,OKW_GUN=('122m','111al1','112gl2'),('123m','108al5','109gl5'),('65al1','111gl3','64b','112gl2'),('75al6','109gl5','77b','108gl2')
# men who join a squad later (veteran leader, extra man): squad, soldier the game names there -> look
JOIN=[('vplus141_grenadier_squad_mp','grenadiers_veteran_leader_mp','64b'),('vplus141_assault_grenadier_squad_mp','assault_grenadiers_mp','66e'),('vplus161_white_tunics_squad_mp','assault_grenadiers_mp','94g'),('vplus141_panzerfusilier_squad_mp','panzerfusilier_mp','72a'),('vplus141_terror_officer_squad_mp','terror_officer_guard_mp','160')]
MP40_='assault_grenadiers_mp'; STG_='stormtroopers_mp'; LEAD_='vplus141_hp80_assault_officer_mp'; GUARD_='vplus141_hp80_assault_officer_grenadiers_bodyguard_mp'; KAR_='volksgrenadier_mp'
NEW=[('ss_officer','west_german','hq',32,'vplus141_officer_squad_mp','SS-Offizier','A single officer with a Luger pistol. Infantry near him fights better, so keep him behind the line. Fact: the SS used rank names of its own; a captain was a Hauptsturmführer.',((31,'officer_mp'),)),
 ('okw_field_officer','west_german','hq',12,'field_officer_squad_mp','Feldoffizier','Leads from the front and strengthens the troops around him. Fact: German officers were trained in Auftragstaktik: they were given the goal and chose the way themselves.',(('99c','field_officer_mp'),)),
 ('white_tunics','west_german','post',32,'vplus141_assault_grenadier_squad_mp','SS-Ehrenoffiziere','Two officers with an MP 40. Strong up close, but only two men, so use houses and flanks. Fact: the white tunic was a summer dress uniform for ceremonies, never meant for the front.',((20,MP40_),('94g',MP40_))),
 ('leather_coats','west_german','post',22,'vplus141_stormtrooper_squad_mp','SS-Sturmtrupp','An officer and three men with StG 44 assault rifles. Good at every range and can set traps. Fact: the StG 44 was the first assault rifle built in large numbers, about 425,000 of them.',(('71fl6',STG_),('72al5',STG_),('119g',STG_),(25,STG_))),
 ('sa_police','west_german','post',23,'vplus141_volksgrenadier_squad_mp','SA-Hilfspolizei','Six men with Kar 98k rifles. Cheap line infantry for holding ground, can be upgraded. Fact: the SA (Sturmabteilung) was the party militia founded in 1921. In 1933 its men were sworn in as auxiliary police and used against political opponents; in 1934 its leaders were murdered in the Night of the Long Knives.',((127,KAR_),('128nl8',KAR_),('1a',KAR_),('129nl8',KAR_),(161,KAR_),(5,KAR_))),
 ('knights_cross','west_german','post',24,'vplus141_stormtrooper_squad_mp','Ritterkreuzträger','Three veterans with StG 44 assault rifles. Very dangerous, but every loss hurts. Fact: the Knight\'s Cross was created on 1 September 1939 and awarded a little over 7,000 times.',((150,STG_),('151c',STG_),(152,STG_))),
 ('guard_command','west_german','post',31,'vplus141_assault_officer_squad_mp','SS-Wache','An officer and three guards with MP 40 submachine guns. Hold the Line: infantry nearby takes less damage for 2 minutes. Only one at a time. Fact: Hitler\'s guard regiment began in 1933 with about 120 men and grew into a panzer division, which was guilty of war crimes such as the Malmedy massacre.',((148,LEAD_),(145,GUARD_),(146,GUARD_),(147,GUARD_))),
 ('ss_command','west_german','post',33,'vplus141_assault_officer_squad_mp','SS-Kommandostab','An officer with an MP 40 and three guards with StG 44. Attack Order: infantry nearby shoots faster for 2 minutes. Only one at a time. Fact: the SS had 280 men in 1929 and over 800,000 in 1944. It ran the concentration camps, and the Nuremberg court declared it a criminal organisation.',(('153c',GUARD_),(154,'!STG'),(155,'!STG'),(156,'!STG'))),
 ('political_command','west_german','none',0,'vplus141_fallschirmjager_squad_mp','SS-Jagdkommando','Four raiders in camouflage with FG 42 rifles. Strong at every range, good for attacks from the side.',(('162c','fallschirmjager_mp'),(163,'fallschirmjager_mp'),(164,'fallschirmjager_mp'),(165,'fallschirmjager_mp'))),
 ('wehrmacht_command','german','post',33,'vplus141_assault_officer_squad_mp','Heeresgeneralstab','A general with three officers. Field Orders: infantry nearby aims better and reloads faster for 2 minutes. Only one at a time. Fact: from 1942 the army\'s general staff ran only the Eastern Front; all other fronts were led by Hitler\'s own staff, the OKW.',((50,LEAD_),(48,GUARD_),('49c',GUARD_),(101,GUARD_)))]
# men on and in light vehicles and in gun pits (no bags, so that nothing sticks through the seat)
SEATS={'german':('63','111'),'west_german':('69','108')}
# own portrait of every squad: squad -> look, head, hair
PORTRAIT={'ss_officer':(31,'11','blond'),'okw_field_officer':('99c','10','gold'),'white_tunics':(20,'07','light'),'leather_coats':(25,'11','brown'),'sa_police':(127,'07','gold'),'knights_cross':(150,'09','blond'),'guard_command':(148,'12','blond'),'ss_command':('153c','13','blond'),'political_command':('162c','01','blond'),'wehrmacht_command':(50,'13','dark'),
 'vplus141_grenadier_squad_mp':('63al1','01','blond'),'vplus141_panzer_grenadier_squad_mp':('55c','09','gold'),'vplus141_assault_grenadier_squad_mp':('58g','11','light'),'vplus141_stormtrooper_squad_mp':('60f','13','blond'),'vplus141_urban_assault_panzer_grenadier_squad_mp':(102,'10','brown'),'vplus141_sniper_squad_mp':('113al4','12','blond'),'vplus141_ostruppen_squad_mp':('65al2','07','gold'),
 'vplus141_ostruppen_squad_reserves_mp':('57h','11','brown'),'vplus141_assault_officer_squad_luftwaffe_variant_mp':(51,'10','gold'),'vplus141_officer_squad_mp':('48c','01','blond'),'field_officer_squad_mp':('166c','10','blond'),'vplus141_assault_officer_squad_mp':(100,'12','brown'),'vplus141_jaeger_officer_squad_mp':('114gl2','13','light'),
 'vplus141_volksgrenadier_squad_mp':('79g','09','blond'),'vplus141_obersoldaten_squad_mp':('42c','01','light'),'vplus141_panzerfusilier_squad_mp':('32c','12','gold'),'vplus141_fallschirmjager_squad_mp':('121al7','13','blond'),'vplus141_jaeger_light_infantry_recon_squad_mp':('120bl7','10','light'),'vplus141_terror_officer_squad_mp':(97,'10','blond')}
# soldier model of the game -> files whose animations and guns are used
BASE={'german/soldiers/sniper/sniper':'german/soldiers/grenadier/grenadier','german/soldiers/mortar/mortar':'german/soldiers/hmg/hmg','german/soldiers/sniper/jeagar':'german/soldiers/grenadier/grenadier'}
FACE={'vplus141_panzer_grenadier_squad_mp':55,'vplus141_urban_assault_panzer_grenadier_squad_mp':102,'vplus141_obersoldaten_squad_mp':42,'vplus141_panzerfusilier_squad_mp':32,'vplus141_jaeger_light_infantry_recon_squad_mp':120,'vplus141_volksgrenadier_squad_mp':79,'vplus141_grenadier_squad_mp':63,'vplus141_fallschirmjager_squad_mp':121,'leather_coats':25,'sa_police':1,'political_command':162,'guard_command':145,'vplus141_jaeger_officer_squad_mp':114,'vplus141_ostruppen_squad_reserves_mp':57}   # picture of the squad
OFFICERS={5,14,16,18,20,23,25,26,31,32,42,48,49,50,51,55,59,94,95,150,151,152,153,157,158,161,162,163,164,165,166,97,99,100,101,102,104,105,140,141,142,143,144,148}   # caps: officers
BLOND={158,159,160,161,162,163,164,165,150,151,152,155,14,16,18,20,23,31,32,42,94,95,97,99,104,105,126,144,148}   # always blond; the others mostly
def num(look): return int(re.match(r'\d+',str(look)).group())
def gear(look): return re.match(r'\d+([a-km-n]?)',str(look)).group(1)
def legs(look):
    m=re.search(r'l(\d)$',str(look)); return int(m.group(1)) if m else 0
def model(look,animator):
    a=animator.replace('\\','/').lower().replace('armies/',''); a=BASE.get(a,a); return 'u%s_%s'%(look,a.split('/')[-1][:12]),a

def _idle():
    """how a man stands when nothing happens (trees169.py): a stands, easy and alert mixed; t alert with the gun ready; k, l, n kneels, three different sets.
    Neighbours in a squad always get different sets. Officers and men in long coats never kneel, except the Knight's Cross squad, which kneels most of the time."""
    crew={str(x) for l in (OST_MG,OKW_MG,OST_GUN,OKW_GUN) for x in l}; o={'158':'a','159':'t','160':'a','150':'k','151c':'l','152':'n'}
    for looks in [l for _,l in DRESS]+[tuple(m[0] for m in x[7]) for x in NEW]:
        last=None
        for k,l in enumerate(looks):
            l=str(l)
            if l in o: last=o[l]; continue
            stiff=num(l) in OFFICERS or num(l) in COATS; ring=('a','t') if stiff else ('a','k','t','a','n','t'); want=ring[k%len(ring)]
            if want==last: want=ring[(k+1)%len(ring)]
            o[l]='a' if l in crew else want; last=o[l]
    return o
COATS={158,166,154,57,61,62,84,85,98,99,100,101,102,103,122,123,145,146,147,148}
IDLE=_idle(); IDLE.update({'151c':'r','152':'r'})   # Knight's Cross squad: run with the gun held up, nobody else

# 1.7.1: small differences in build. Only men in officer breeches get stronger legs (the wide trousers stay as they are); never more than 16 percent, waist never more than 4.
def build(look):
    n=num(look)
    if legs(look) or n in COATS or n in (140,141,142,143): lg=1.
    else: lg={150:1.13,151:1.08,152:1.16,18:1.13,105:1.13}.get(n,(1.,1.06,1.11,1.15,1.03,1.09)[(n*7+len(str(look))*3)%6])
    return lg,(1.,1.03,.985,1.04,1.015)[(n*3+len(str(look)))%5]
# goggles on the helmet: a few men, never officers
GOGGLES={'113el3','65bl3','63el2','71al5','70al6','75al6'}
# other helmets of the game: strap = with chin strap, para = paratrooper, band / cover = cloth cover
HELM={'63al1':'strap','68b':'strap','178b':'strap','178d':'strap','65dl3':'strap','67a':'strap','65al2':'strap','112el1':'strap','68d':'strap','110dl2':'strap','69a':'strap','118b':'strap','72al5':'strap','117b':'strap','114fl1':'band','114el1':'band','114gl2':'band','120bl7':'cover','121al7':'para','76bl7':'para','121gl5':'para'}
PATCH={'97','99c','166c','113al4','55c','161'}   # eye patch
# two guns: who has them from the start, and squads that can buy them (squad, main gun, how many men). Never more than two men per squad
# 1.7.9: only one squad per army starts with two guns (MP 40 and Luger, its leader); everybody else starts with one gun and buys the second of the same kind
DUAL0={'97':'luger','100':'luger'}
BUY=[('vplus141_assault_grenadier_squad_mp','mp40',(0,1)),('vplus161_white_tunics_squad_mp','mp40',(0,1)),('vplus161_guard_command_squad_mp','mp40',(1,2)),('vplus161_ss_command_squad_mp','cmd',(0,)),('vplus141_stormtrooper_squad_mp','stg',(0,1)),('vplus161_leather_coats_squad_mp','stg',(0,1)),('vplus161_knights_cross_squad_mp','stg',(1,)),
 ('vplus141_officer_squad_mp','luger',(0,)),('vplus161_ss_officer_squad_mp','luger',(0,))]
SWAP=('field_officer_squad_mp','vplus161_okw_field_officer_squad_mp')   # Luger -> one MP 40
CHOICE={'vplus141_grenadier_squad_mp':'stg44','vplus141_ostruppen_squad_mp':'mp40','vplus141_ostruppen_squad_reserves_mp':'recon','vplus141_volksgrenadier_squad_mp':'stg44','vplus141_obersoldaten_squad_mp':'recon','vplus141_jaeger_officer_squad_mp':'recon','vplus161_sa_police_squad_mp':'mp40'}   # rifle squads: one weapon package each
_looks={**dict(DRESS),**{'vplus161_%s_squad_mp'%x[0]:tuple(m[0] for m in x[7]) for x in NEW}}
_BUY_OLD=BUY   # the looks stay as they were
DUAL=set(DUAL0)|{str(_looks[q][i]) for q,_,m in BUY for i in m}
SINGLE={'99c','166c','48c'}   # officers on their own: upright, one hand on the binoculars while they stand, walk and run (dual.officer)
ALWAYS=set(DUAL0)   # two guns from the start and never anything else
# 1.8.27: no MP 40 or StG 44 in both hands any more; who carries a Luger can put an MP 40 next to it
BUY=[x for x in BUY if x[1]=='luger']+[('field_officer_squad_mp','luger',(0,)),('vplus161_okw_field_officer_squad_mp','luger',(0,))]; SWAP=(); ONLY40=set()
# 1.8.45: every officer with a single Luger can buy a second Luger or an MP 40 next to it (the terror and the assault officer have MP 40 and Luger from the start)
NEW45=['vplus161_guard_command_squad_mp','vplus161_wehrmacht_command_squad_mp','vplus141_assault_officer_squad_luftwaffe_variant_mp']; BUY=BUY+[(q,'luger',(0,)) for q in NEW45]; NOSTG=set(NEW45)|{'field_officer_squad_mp','vplus161_okw_field_officer_squad_mp'}
