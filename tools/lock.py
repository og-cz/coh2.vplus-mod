"""Damage lock. Every machine gun, every infantry weapon, every other weapon and every soldier must stay exactly as recorded in damage_lock.json.
The vehicle cannons of GUNS_152 / BASE_GUNS_152 may only differ in: damage multiplier per vehicle class, the light_vehicle / class entries added at the end of the target table, hit rolls against vehicles.
Record: python3 lock.py record <attrib folder of the reference build>   Check: from verify.py"""
import sys, os, re, json, hashlib
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rgd, flat
SRC = open(os.path.join(HERE, 'build_vplus.py')).read()
_ns = {'re': re}; exec(SRC[SRC.index('CLASSES_152 = '):SRC.index('def _w_rel(n):')], _ns)
CLASSES = set(_ns['CLASSES_152']) | {'light_vehicle', 'puma'}
BASE = set(_ns['BASE_GUNS_152']); AUTO = {x for m, (c, o) in _ns['GUNS_152'].items() if c in _ns['AUTO_152'] for x in (m,) + o}
HE = lambda n: bool(_ns['HE_152'].match(n))
GUNS = set(_ns['GUNS_152']) | {x for c, o in _ns['GUNS_152'].values() for x in o} | BASE
VEH = {'heavy_vehicle'} | CLASSES
_IT = re.compile(r'^(/weapon_bag/0x919f2f95/[^/]+/)')
def core(f, name):
    """flattened file without ids and, for the cannons, without the parts that may change. Target-table entries are compared by unit type, not by position."""
    f = {k: v for k, v in f.items() if '0x3251a3ee' not in k and k != '/pbgid'}
    f = {k: v for k, v in f.items() if k not in ('/health_ext/delete_when_dead', '/health_ext/death_seconds')}   # bodies and blood on the ground (1.5.2)
    if name == 'michael_wittmann_mp': f.pop('/entity_blueprint_ext/animator', None)   # black tank uniform (1.5.2), look only
    f = {k: v for k, v in f.items() if not (k.startswith('/squad_ability_ext/abilities/ability') and 'hold_fire' in str(v))}   # the Hold Fire button (1.5.2) is not a combat value
    if name not in GUNS and not HE(name): return f
    if name in AUTO: f.pop('/weapon_bag/fx_munition_name', None)   # hit effect only
    ut = {k[:-len('unit_type')]: v for k, v in f.items() if k.startswith('/weapon_bag/0x919f2f95/') and k.endswith('/unit_type')}; out = {}; order = []
    drop = tuple(k[:k.index('/requirement_table/')] + '/' for k, v in f.items() if k.startswith('/weapon_bag/damage/on_penetrated_actions/') and '/required_unit_type' in k and k.endswith('/unit_type') and v in VEH) if name in GUNS else ()
    for k, v in f.items():
        m = _IT.match(k)
        if m and m.group(1) in ut:
            u, rest = ut[m.group(1)], k[len(m.group(1)):]
            if u in CLASSES:
                if name in BASE or u in ('light_vehicle', 'puma'): continue
                if rest == '0xef876010/damage_multiplier' and (name in GUNS or u in ('aef_wc51', 'm5_halftrack')): continue
                if rest == '0xef876010/penetration_multiplier' and name in GUNS and u == 'wg_jagdtiger': continue
                if rest == '0xef876010/penetration_multiplier' and name in AUTO and u != 'aef_wc51': continue
            elif rest == 'unit_type': order.append(u)
            k = 'TARGET[%s]/%s' % (u, rest)
            if k in out: k += '#again'
        elif drop and k.startswith(drop): continue
        elif '/on_penetrated_actions/' in k and k.endswith('/$REF'): continue
        out[k] = v
    out['order of the infantry and other entries'] = ' '.join(order)
    return out
def digest(f, name): return hashlib.md5(repr(sorted((re.sub('(?i)[0-9a-f]{32}:', '', k), re.sub('(?i)[0-9a-f]{32}', '', str(v))) for k, v in core(f, name).items())).encode()).hexdigest()[:12]
def scan(root):
    out = {}
    for top in ('weapon', 'ebps/races', 'sbps/races'):
        for r, d, fs in os.walk(os.path.join(root, top)):
            for x in fs:
                rel = os.path.relpath(os.path.join(r, x), root).replace('\\', '/')
                if not x.endswith('.rgd') or not (rel.startswith('weapon/') or '/soldiers/' in rel): continue
                out[rel] = digest(dict(flat.flat_idx(rgd.load(os.path.join(r, x))[1])), x[:-4])
    return out
def hp(root):
    """vehicle health and armour"""
    out = {}
    for r, d, fs in os.walk(os.path.join(root, 'ebps', 'races')):
        for x in fs:
            rel = os.path.relpath(os.path.join(r, x), root).replace('\\', '/')
            if '/vehicles/' in rel and x.endswith('.rgd'):
                f = dict(flat.flat_idx(rgd.load(os.path.join(r, x))[1])); out[rel] = [f.get('/health_ext/' + k) for k in ('hitpoints', 'armor', 'rear_armor')]
    return out
def of_flat(files):
    """same from already loaded files {path in the archive: flat dict}"""
    now, h = {}, {}
    for p, f in files.items():
        r = p.replace('attrib/attrib/', '', 1)
        if r.startswith('weapon/') or ('/soldiers/' in r and r.startswith(('ebps/races/', 'sbps/races/'))): now[r] = digest(f, os.path.basename(r)[:-4])
        if r.startswith('ebps/races/') and '/vehicles/' in r: h[r] = [f.get('/health_ext/' + k) for k in ('hitpoints', 'armor', 'rear_armor')]
    return now, h
def check(root=None, files=None):
    ref = json.load(open(os.path.join(HERE, 'damage_lock.json'))); now, h = of_flat(files) if files else (scan(root), hp(root))
    van = os.path.join(os.path.dirname(HERE), 'vanilla', 'attribdata', 'attrib')
    same = lambda r: r.startswith(('sbps/', 'ebps/')) and os.path.exists(os.path.join(van, r)) and digest(dict(flat.flat_idx(rgd.load(os.path.join(van, r))[1])), '') == now[r]   # base-game squad that only got a button
    bad = [r for r, v in ref['files'].items() if now.get(r) != v] + [r for r in now if not same(r) and r not in ref['files'] and os.path.basename(r)[:-4] not in BASE and not r.endswith('/vplus151_flak_fire_dotdamage_mp.rgd') and '/vplus153_' not in r]
    rear = {k + '.rgd': x for k, x in _ns['REAR_152'].items()}   # weak rear of the super heavy tanks
    return len(now), bad, [r for r, v in ref['health'].items() if h.get(r) != (v[:2] + [rear[os.path.basename(r)]] if os.path.basename(r) in rear else v)]
if __name__ == '__main__':
    if sys.argv[1] == 'record': json.dump({'files': scan(sys.argv[2]), 'health': hp(sys.argv[2])}, open(os.path.join(HERE, 'damage_lock.json'), 'w'), indent=0, sort_keys=True); print('recorded')
    else: print(check(sys.argv[2]))
