"""
Pack Vanilla+ into a CoH2 tuning-pack archive (SGA v7).

Template = the original Kriegspiel V5 archive (same drives/folders). Files from
modified/ replace their originals; files in modified/ that the template lacks are
added. Vanilla+ gets its own GUID so it never collides with Kriegspiel V5.

Run:  python tools/pack.py        ->  output/VanillaPlus.sga
"""
import os, sys, struct, zlib, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import sga7b, sga7w, rgd

OLD_GUID = '3f698c4a5048428d9fdb675aa488f596'
ID = json.load(open(os.path.join(HERE, 'vplus_identity.json')))
VARIANT = os.environ.get('VPLUS_VARIANT', '')
NEW_GUID = os.environ.get('VPLUS_GUID') or (ID['infantry_guid'] if VARIANT == 'infantry' else ID['guid']); assert len(NEW_GUID) == len(OLD_GUID)
TPL = os.path.join(ROOT, 'original_backup', 'Kriegspiel_V5_2162940169.sga')
MOD = os.path.join(ROOT, 'modified')
MOD_INF = os.path.join(ROOT, 'modified_infantry')   # files that differ in the Infantry build (written by build_vplus.py)
OUT = os.environ.get('VPLUS_OUT') or os.path.join(ROOT, 'output', 'VanillaPlus_Infantry.sga' if VARIANT == 'infantry' else 'VanillaPlus.sga')

DESCRIPTION = (
    "COH2 V+ Mod v%s - an ambitious overhaul for bigger, more aggressive warfare.\\n\\n"
    "- Real bullets: every round flies downrange and can hit whoever is behind the target\\n"
    "- Subtle infantry fire, heavy visible tracers for every machine gun (infantry and vehicles)\\n"
    "- Realistic engagement ranges and deadly shrapnel\\n"
    "- Aggressive AI that keeps attacking fortified lines, flanks, smokes MGs and calls artillery\\n"
    "- Performance pass for huge battles\\n\\n"
    "Coming: more units, more detailed soldiers and real historical tank variants.\\n\\n"
    "Credits: RebelSoldier (original realism overhaul), Italicstorm (Ironside weapon and vehicle models). Company of Heroes 2 (c) Relic Entertainment / SEGA."
) % ID['version']
if VARIANT == 'infantry':
    DESCRIPTION = (
        "COH2 V+ Infantry Mod v%s - the V+ infantry, support-weapon and transport changes only.\\n\\n"
        "Infantry, machine guns, mortars, infantry guns, howitzers, and every transport (trucks, halftracks, jeeps, carriers) "
        "come from V+. Tanks, armoured cars, tank destroyers, self-propelled guns and aircraft stay exactly as in vanilla.\\n\\n"
        "Credits: RebelSoldier (original realism overhaul), Italicstorm (Ironside weapon and vehicle models). Company of Heroes 2 (c) Relic Entertainment / SEGA."
    ) % ID['version']

import re
# Infantry variant: infantry, support weapons and transports only. Every combat vehicle (tanks, armoured cars, tank
# destroyers, SPGs, AA, aircraft) and its gun is left out of the archive, so the game uses the vanilla version.
KEEP_VEHICLES = ('opel_blitz_truck', 'opel_blitz_supply_squad', 'opel_blitz_squad', 'halftrack_sdkfz_251', 'halftrack_squad', 'halftrack_squads',
    'light_halftrack_250', 'sws_halftrack', 'sws_halftrack_squad', 'kubelwagen_type_82', 'kubelwagen_squad', 'dodge_wc51', 'dodge_wc51_squad',
    'm3_halftrack', 'm3_halftrack_squad', 'zis_6_transport', 'zis_6_transport_truck', 'universal_carrier', 'universal_carrier_squad_mp')
VEH = re.compile(r'^attrib/attrib/(?:ebps|sbps)/races/[^/]+/vehicles/([^/]+)/')
def drop_path(path):
    if VARIANT != 'infantry': return False
    m = VEH.match(path)
    if m and (re.match(r'attrib/attrib/sbps/races/(west_)?german/vehicles/at_gun_squad/', path) or os.path.basename(path).startswith(('vplus149_okw_', 'vplus150_okw_')) or os.path.basename(path) == 'howitzer_105mm_le_fh18_artillery_mp.rgd'): return False   # German guns are team weapons (Ostheer / OKW versions)
    if m: return m.group(1) not in KEEP_VEHICLES
    # (1.3.30) leIG 18 now built the same in both builds
    #     if '/le_ig_18_' in path and path.startswith(('attrib/attrib/sbps/', 'attrib/attrib/ebps/', 'attrib/attrib/weapon/')): return True   # Infantry build: the infantry support gun is the plain base-game one
    return '/tank_gun/' in path and path.startswith('attrib/attrib/weapon/')
def local_path(path):
    if VARIANT == 'infantry':
        o = os.path.join(MOD_INF, *path.split('/'))
        if os.path.exists(o): return o
    return os.path.join(MOD, *path.split('/'))
def guid_swap(b):
    return (b.replace(OLD_GUID.encode(), NEW_GUID.encode())
             .replace(OLD_GUID.encode('utf-16-le'), NEW_GUID.encode('utf-16-le')))
def fix_rgd_crc(b):
    if b[:12] == b'Relic Chunky' and b[36:44] == b'DATAAEGD':
        sz = struct.unpack_from('<I', b, 68)[0]; b = bytearray(b)
        struct.pack_into('<I', b, 64, zlib.crc32(bytes(b[72:72 + sz])) & 0xffffffff); b = bytes(b)
    return b
def info_file(b):
    t = b.decode('latin1')
    s = t.index('name = "') + 8; e = t.index('"', s); t = t[:s] + (os.environ.get('VPLUS_NAME') or (ID['infantry_name'] if VARIANT == 'infantry' else ID['name'])) + t[e:]
    s = t.index('description = "') + 15; e = t.index('"\r\ndependencies'); t = t[:s] + DESCRIPTION + t[e:]
    if os.environ.get('VPLUS_UNIFORMS') == '1':   # own uniforms: the asset pack this build needs
        i = t.rindex('{'); assert t[i:].split() == ['{', '}']; x = os.environ.get('VPLUS_EXTRA_ASSET', ''); t = t[:i] + '{' + ('\r\n\t{ type = "AssetPack", id = "%s", published_file_id="" },' % x if x else '') + '\r\n\t{ type = "AssetPack", id = "7e3d90b4c15a4f86a2d85b0f9c61e7d3", published_file_id="" },\r\n\t{ type = "AssetPack", id = "c4a1f7de92b84f0d8e6b35a07c1d2f94", published_file_id="%s" },\r\n\t{ type = "AssetPack", id = "7af1b8de406c4148acf2d83ba9781ffa", published_file_id="3861249410" },\r\n}\r\n' % os.environ.get('VPLUS_UNIFORMS_WORKSHOP', '')
    return t.encode('latin1')

A = sga7w.read(TPL); tpl_paths = set(A['paths'])
rgd.load_dict()
VAN = os.environ.get('VPLUS_VANILLA_ATTR', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'vanilla', 'attribdata', 'attrib')) + '/'
_vid = [0x50000000]
def replace(path, i):
    drop = False
    if drop_path(path):   # vanilla copy, not removal: the pack's own buildings still point at these blueprints by name
        vf = VAN + path[len('attrib/attrib/'):]
        if not os.path.exists(vf): drop = False
        else: drop = True
    else: drop = False
    if drop:
        d0, t0 = rgd.load(vf)                      # vanilla action ids can equal ids used by the pack's own files: give this copy its own block
        def ren(tab):
            for e in tab:
                if e[0] == 0x3251a3ee and e[1] == 1: e[2] = _vid[0]; _vid[0] += 1
                elif e[1] in (100, 101): ren(e[2])
        ren(t0)
        if 'sniper' not in path.lower() and ('/ebps/' in path or '/sbps/' in path):      # only snipers hide: the vanilla copies lose camouflage too
            def nocamo(tab):
                for e in list(tab):
                    if e[1] in (100, 101):
                        if rgd.name(e[0]) == 'camouflage_ext':
                            for c in e[2]:
                                if rgd.name(c[0]) == 'camouflage_type' and c[2] == 'tp_global': c[2] = ''
                        nocamo(e[2])
                    elif e[1] == 3 and isinstance(e[2], str) and (e[2].endswith(('camo_prone_mp', 'auto_camouflage_mp')) or e[2] == 'blizzard_effect_deep_snow_camo'):
                        tab.remove(e)
            nocamo(t0)
        return fix_rgd_crc(rgd.save(d0, t0))
    local = local_path(path)
    data = open(local, 'rb').read() if os.path.exists(local) else sga7w.content(A, i)
    new = guid_swap(data)
    if path.startswith('info/') and path.endswith('.info'): new = info_file(new)
    if new == data and not os.path.exists(local): return None
    return fix_rgd_crc(new)
additions = {}
for r, ds, fs in os.walk(MOD):
    for f in fs:
        p = os.path.relpath(os.path.join(r, f), MOD).replace('\\', '/')
        if drop_path(p): continue
        if p not in tpl_paths: additions[p] = fix_rgd_crc(guid_swap(open(local_path(p), 'rb').read()))
os.makedirs(os.path.dirname(OUT), exist_ok=True)
sga7b.build(TPL, OUT, replace=replace, additions=additions, name_map=guid_swap, archive_name=NEW_GUID)
print('written', OUT, os.path.getsize(OUT), 'bytes;', len(additions), 'new files')
