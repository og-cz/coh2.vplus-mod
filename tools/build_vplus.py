"""
Vanilla+ (built on Kriegspiel V5) - deterministic build script.

Reads   extracted_assets/   untouched copy of the Kriegspiel V5 archive
Writes  modified/           every file Vanilla+ changes or adds (decompressed)
        reports/            old -> new value of every change + audit
Pack with tools/pack.py, check with tools/verify.py  (or just run build.bat)

Sections
  1. Gunfire presentation  - Kriegspiel physical bullets KEPT (damage model), visuals changed
  2. Weapon ranges x0.80
  3. AI (aggressive)       - unchanged from the first personal build
  4. Performance           - per-bullet / per-fragment terrain deformation off
  5. Radio Man upgrade     - optional per-unit upgrade for mortars, infantry guns, howitzers
"""
import re, os, sys, shutil, json, csv, glob, copy, struct, collections, statistics, zlib
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import rgd
rgd.load_dict()
H = rgd.h

SRC = os.path.join(ROOT, 'extracted_assets'); MOD = os.path.join(ROOT, 'modified'); REP = os.path.join(ROOT, 'reports')
ATTR = os.path.join(SRC, 'attrib', 'attrib')
G = '3f698c4a5048428d9fdb675aa488f596:'        # mod-local reference prefix (swapped for the Vanilla+ GUID at pack time)
RANGE_FACTOR = 0.70          # all weapons (was 0.80)
AT_GUN_RANGE_FACTOR = 0.80   # anti-tank guns keep 0.80 (you asked for this)
def is_at_gun(rel):
    b = os.path.basename(rel).lower()
    return 'at_gun' in b or b.startswith('pak') or '_pak' in b or 'antitank' in b or 'anti_tank' in b
def factor_for(rel): return AT_GUN_RANGE_FACTOR if is_at_gun(rel) else RANGE_FACTOR

# ------------------------------------------------------------- tunables
RADIO = {
    'rocket_cooldown': 3.0, 'salvo_pause': 14.0,
    'accuracy': 1.6, 'range': 1.15,       # Radio Man: the gun's own weapons hit 60% better and reach 15% farther
    'add_observer': False,               # True = add a real officer soldier (needs a reinforce to appear); False = the upgrade is only a radio link
    'munition_cost': 60.0,
    'build_time': 20.0,
    'sight_multiplier': 1.2,             # observer / radio spotting bonus for the unit
    'radio_hardpoint': 8,                # radio fire-mission weapon lives on hardpoint_08
    # target preference of the radio weapon (Kriegspiel default: threat 1, current_target 2, distance 3/2/1)
    'priority': {'threat': 40.0, 'current_target': 10.0, 'penetration': 2.0,
                 'distance': {'near': 1.0, 'mid': 1.0, 'far': 1.0}},
    # crewed guns: the upgrade adds one forward observer (officer model of the faction) to the squad
    'observer': {'aef': 'lieutenant_mp', 'british': 'forward_observation_officer_mp', 'german': 'officer_mp',
                 'soviet': 'soviet_officer_mp', 'west_german': 'field_officer_mp'},
    'upgrades': {
        'crew': {'name': 'vplus_radio_man_%s_mp', 'loc': (1972, 1973, 1974),
                 'screen_name': 'Radio Man',
                 'help_text': 'A field radio links the crew to the front. The gun fires on its own at enemies your army can see, '
                              'with +60% accuracy, +15% range and +20% sight. Manual barrages still work.',
                 'extra_text': 'Fires on its own. +60% accuracy. +15% range. +20% sight.'},
        'vehicle': {'name': 'vplus_radio_set_mp', 'loc': (1975, 1976, 1977),
                    'screen_name': 'Radio Man',
                    'help_text': 'A field radio links the crew to the front. The launcher fires on its own at enemies your army can see, '
                                 'one rocket at a time, with +60% accuracy, +15% range and +20% sight. Manual barrages still work.',
                    'extra_text': 'Fires on its own. +60% accuracy. +15% range. +20% sight.'},
    },
}
# volley on a target: (seconds of fire per volley, rounds per second) -> about 3 shells / 2 rockets, then reload
RADIO_RELOAD_OVERRIDE = {'walking_stuka_rockets_mp': 150.0}   # Stuka halftrack with a Radio Man: one salvo every 2.5 minutes
RADIO_VOLLEY = {'crew': (3.0, 1.0), 'vehicle': (2.0, 1.0)}
# ebps name -> (kind, hardpoint of the REAL weapon to copy (Kriegspiel hardpoint_01 is often a range-1 dummy), seconds per radio shot)
SUPPORT_GUNS = {   # seconds per radio shot ~ vanilla auto-fire cadence: steady fire support, not a spam barrage
    'm2_60mm_mortar_mp': ('crew', 2, 5.0), 'granatewerfer_36_50mm_mortar_mp': ('crew', 2, 5.0), 'rm38_50mm_mortar_mp': ('crew', 2, 5.0),
    'm1_81mm_mortar_mp': ('crew', 2, 6.0), 'granatewerfer_34_81mm_mortar_mp': ('crew', 2, 6.0), 'pm41_82mm_mortar_mp': ('crew', 2, 6.0),
    'm2_107mm_mortar_mp': ('crew', 2, 8.0), 'granatewerfer_42_120mm_mortar_mp': ('crew', 2, 8.0), 'hm-120_38_mortar_mp': ('crew', 2, 8.0),
    'm1_75mm_pack_howitzer_mp': ('crew', 2, 6.0), 'le_ig_18_inf_support_gun_mp': ('crew', 2, 6.0),
    'howitzer_105mm_le_fh18_mp': ('crew', 2, 8.0), 'm1937_152mm_ml_20_artillery_mp': ('crew', 3, 10.0),
    'm1931_203mm_b-4_howitzer_artillery_mp': ('crew', 2, 14.0), 'brit_land_mattress_launcher_mp': ('crew', 2, 6.0),
    'katyusha_bm-13n_mp': ('vehicle', 2, 6.0), 'panzerwerfer_sdkfz_4_1_mp': ('vehicle', 2, 6.0),
    't34_calliope_mp': ('vehicle', 2, 6.0), 'halftrack_sdkfz_251_wurfrahmen_40_mp': ('vehicle', 3, 6.0),
    'm7b1_priest_mp': ('vehicle', 2, 8.0), 'sexton_spg_mp': ('vehicle', 2, 8.0),
}
ARTILLERY_SANDBAG_FUNCS = ('AE_SpawnPak43Defenses', 'AE_SpawnSupplyTruckAccessory_1', 'AE_SpawnSupplyTruckAccessory_2')

# ------------------------------------------------------------- helpers
def child(tab, name):
    hs = H(name) if isinstance(name, str) else name
    for e in tab:
        if e[0] == hs: return e
    return None
def node(tab, *names):
    cur = None; t = tab
    for n in names:
        if t is None: return None
        cur = child(t, n)
        if cur is None: return None
        t = cur[2] if cur[1] in (100, 101) else None
    return cur
def walk(tab, fn, path=()):
    for e in tab:
        p = path + (rgd.name(e[0]),); fn(p, e)
        if e[1] in (100, 101): walk(e[2], fn, p)
def r4(x): return float(f'{x:.4f}')

changed = {}   # rel -> (orig_bytes, table)      rel is relative to attrib/attrib
added = {}     # rel -> (template_bytes, table)  new files
def load(rel):
    if rel in changed: return changed[rel][1]
    pth = os.path.join(ATTR, rel)
    if not os.path.exists(pth): pth = os.path.join(VANILLA_ATTR, rel)    # a vanilla weapon the pack never touched
    d, t = rgd.load(pth); changed[rel] = (d, t); return t
def rel_of(name, folder):
    hits = glob.glob(os.path.join(ATTR, folder, '**', name + '.rgd'), recursive=True)
    return os.path.relpath(hits[0], ATTR).replace('\\', '/') if hits else None
log = collections.defaultdict(list)

# pbgid / action-id allocators.
# Mod-created instances use a dense block starting at 0x40000000 (Kriegspiel: 1073741824..1073742515) and the
# action ids (0x3251a3ee) a block above it. New ids MUST continue those blocks: ids far outside them crash the
# game when it loads the tuning pack.
used_pbgid = set(); used_action = set()
def _collect(tab):
    for h_, t, v in tab:
        if t == 1 and h_ == H('pbgid'): used_pbgid.add(v)
        elif t == 1 and h_ == 0x3251a3ee: used_action.add(v)
        elif t in (100, 101): _collect(v)
_next_pbgid = [None]; _next_action = [None]
def new_id():            # instance pbgid
    if _next_pbgid[0] is None: _next_pbgid[0] = max(x for x in used_pbgid if x >= 0x40000000) + 1
    v = _next_pbgid[0]; _next_pbgid[0] += 1; return v
def new_action_id():     # action id (0x3251a3ee)
    if _next_action[0] is None: _next_action[0] = max(x for x in used_action if x >= 0x40000000) + 1
    v = _next_action[0]; _next_action[0] += 1; return v

# ======================================================= 1. GUNFIRE
def weapon_class(rel):
    r = rel.replace('\\', '/')
    if '/single_fire/' in r or '/sub_machine_gun/' in r: return 'infantry'
    if 'infantry_anti_tank_weapon' in r: return 'at_rifle'
    return 'machine_gun'

def disable_deformation(t, rel, why):
    ex = child(t, 'explosion_ext')
    dfm = node(ex[2], 'terrain_hit', 'deformation') if ex else None
    if not dfm: return
    df = child(dfm[2], 'deform_decal_file'); vs = child(dfm[2], 'vertical_scale')
    if df and df[2]: log['perf'].append([rel, 'explosion_ext/terrain_hit/deformation/deform_decal_file', df[2], '', why]); df[2] = ''
    if vs and vs[2]: log['perf'].append([rel, 'explosion_ext/terrain_hit/deformation/vertical_scale', vs[2], 0.0, why]); vs[2] = 0.0

# ---- machine guns: vanilla hitscan fire, Kriegspiel damage
BUILT_PACK_ATTR = ATTR
VANILLA_ATTR = os.environ.get('VPLUS_VANILLA_ATTR', os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'vanilla', 'attribdata', 'attrib'))
MG_VANILLA_MAP = {   # Kriegspiel-only MG weapons -> closest vanilla weapon for the hit model
    'aef_base_m2hb_50_cal_api_mp': 'aef_base_m2hb_50cal_mp', 'm1919a4_30cal_api_mp': 'm1919a4_30cal_mp',
    'm2hb_50cal_api_mp': 'm2hb_50cal_mp', 'rifleman_m2stinger_lmg_mp': 'riflemen_30cal_lmg_mp',
    'bunker_mg_42_api_mp': 'bunker_mg42_mp', 'hmg_team_mg_42_api_mp': 'hmg_team_mg42_mp',
    'stuka_mg_81_turret_mp': 'stuka_mg_17_strafe_mp', 'bunker_vickers_hmg_api_mp': 'bunker_vickers_hmg_mp',
    'vickers_hmg_api_mp': 'vickers_hmg_mp', 'aec_vickers_pintle_mp': 'tank_vickers_k_pintle_mount_mp',
    'churchill_vickers_pintle_mp': 'churchill_vickers_k_mount_mp',
    'commando_vickers_k_light_machine_gun_mp': 'infantry_vickers_k_machine_gun_mp',
    'tommy_lewis_light_machine_gun_mp': 'tommy_bren_light_machine_gun_mp',
    'bunker_starting_postion_dshk_api_mp': 'bunker_starting_position_dshk_mp', 'dshk_38_sokolov_api_mp': 'dshk_38_sokolov_mp',
    'il2_12mm_berezin_turret_mp': 'stuka_mg_17_strafe_mp', 'm5_halftrack_quad_50cal_m2hb_mp': 'm5_halftrack_quad_50_cal_m2hb_mp',
    'maxim_m1910_hmg_api_mp': 'maxim_m1910_hmg_mp', 'sg43_goryunov_hmg_mp': 'maxim_m1910_hmg_mp',
    'il2_7mm_shkas_machine_gun_mp': 'stuka_mg_17_strafe_mp',
}
# hit model and rhythm (burst, reload, cooldown) taken from vanilla: it fires in vanilla bursts and pins.
# Damage per hit is halfway between Kriegspiel and vanilla (MG_DAMAGE_MIX). Penetration, criticals, range,
# cover table, target table and moving stay Kriegspiel.
MG_ACCURACY = 0.35        # x vanilla hit chance (was 0.35: -20%) (Kriegspiel damage is ~2x vanilla, Kriegspiel infantry have 30 HP)
MG_HIT_SECTIONS = ('accuracy', 'suppression', 'scatter', 'aim', 'priority', 'behaviour')   # burst, reload, cooldown stay Kriegspiel (as in 1.2.1)
MG_DAMAGE_MIX = 0.0       # damage per hit: 0 = Kriegspiel (6-12), 1 = vanilla (16). 0.5 = halfway
MG_DAMAGE_SCALE = 1.0     # then -20% on top
MG_PRIORITY = {'distance/near': 120.0, 'distance/mid': 60.0, 'distance/far': 5.0}   # vanilla 60 / 25 / -10: nearest target wins
MG_RANGE_SHAPE = {'near': 1.0, 'mid': 0.85, 'far': 0.6}   # extra hit-chance factor by range: the farther, the harder to hit
def _graft(ks_tab, v_tab, rel, prefix, strings=False):
    """copy every vanilla leaf value onto the same key path in Kriegspiel (layout untouched; refs never copied)"""
    seen = collections.Counter()
    for vh, vt, vv in v_tab:
        seen[vh] += 1; n = 0; tgt = None
        for e in ks_tab:
            if e[0] == vh:
                n += 1
                if n == seen[vh]: tgt = e; break
        if tgt is None or tgt[1] != vt: continue
        name = prefix + '/' + rgd.name(vh)
        if vt in (100, 101): _graft(tgt[2], vv, rel, name, strings); continue
        if vt == 3 and (not strings or ':' in vv or vv.endswith('.lua') or rgd.name(vh) == '$REF'): continue
        if vt not in (0, 1, 2, 3) or tgt[2] == vv: continue
        log['mg_hitscan'].append([rel, name, tgt[2], vv]); tgt[2] = vv

def mg_hitscan(rel, t, wb):
    base = os.path.basename(rel)[:-4]; vname = MG_VANILLA_MAP.get(base, base)
    hits = glob.glob(os.path.join(VANILLA_ATTR, 'weapon', '**', vname + '.rgd'), recursive=True)
    if not hits: raise SystemExit('no vanilla reference for machine gun ' + rel)
    vwb = child(rgd.load(hits[0])[1], 'weapon_bag')[2]
    for sec in MG_HIT_SECTIONS:
        k, v = child(wb[2], sec), child(vwb, sec)
        if k and v: _graft(k[2], v[2], rel, '/weapon_bag/' + sec)
    k, v = node(wb[2], 'area_effect', 'distance'), node(vwb, 'area_effect', 'distance')   # no hidden splash on top of the hit
    if k and v: _graft(k[2], v[2], rel, '/weapon_bag/area_effect/distance')
    for vh, vt, vv in vwb:                                       # vanilla tracer / muzzle / impact look
        nm = rgd.name(vh)
        if nm.startswith('fx_') and vt in (0, 1, 2, 3):
            e = child(wb[2], vh)
            if e and e[1] == vt and e[2] != vv and not (vt == 3 and ':' in vv):
                log['mg_hitscan'].append([rel, '/weapon_bag/' + nm, e[2], vv]); e[2] = vv
    # Kriegspiel infantry have 30 HP (vanilla 80): vanilla hit chance x Kriegspiel damage shreds squads instantly.
    # Scale the hit chance so a burst pins first and kills over a few seconds, like a Kriegspiel MG nest.
    for k in ('near', 'mid', 'far'):
        e = node(wb[2], 'accuracy', k)
        if e and e[1] == 0: e[2] = r4(e[2] * MG_ACCURACY * MG_RANGE_SHAPE[k])
    for k in (('min', 'max') if (MG_DAMAGE_MIX or MG_DAMAGE_SCALE != 1.0) else ()):   # damage per hit = Kriegspiel's
        e, v = node(wb[2], 'damage', k), node(vwb, 'damage', k)
        if e and v and e[1] == 0 and v[1] == 0:
            old_ = e[2]; e[2] = r4((e[2] + (v[2] - e[2]) * MG_DAMAGE_MIX) * MG_DAMAGE_SCALE)
            log['mg_hitscan'].append([rel, '/weapon_bag/damage/' + k, old_, e[2], 'halfway to vanilla'])
    log['mg_hitscan'].append([rel, '/weapon_bag/accuracy', 'vanilla', 'vanilla x %g' % MG_ACCURACY])
    # target table: the game uses the FIRST matching unit type. Tanks are both 'vehicle' (damage 0.3) and 'heavy_vehicle'
    # (Kriegspiel: damage 0, penetration 0). With hit-scan every round reached the tank, so 'vehicle' killed them.
    # Put 'heavy_vehicle' first: tanks shrug off MG fire again, light vehicles still take damage.
    tt = child(wb[2], 0x919f2f95)
    if tt and tt[1] in (100, 101):
        ut = lambda e: (child(e[2], 'unit_type') or [0, 0, ''])[2] if e[1] in (100, 101) else ''
        hv = [e for e in tt[2] if ut(e) == 'heavy_vehicle']; vh = [i for i, e in enumerate(tt[2]) if ut(e) == 'vehicle']
        if hv and vh and tt[2].index(hv[0]) > vh[0]:
            ids_ = [e[0] for e in tt[2]]                 # keep the key sequence, swap the contents
            items = [e for e in tt[2] if e is not hv[0]]; items.insert(vh[0], hv[0])
            for e, h_ in zip(items, ids_): e[0] = h_
            tt[2][:] = items
            log['mg_hitscan'].append([rel, '/weapon_bag/target_table', 'vehicle before heavy_vehicle', 'heavy_vehicle first (tanks immune as in Kriegspiel)'])
    pr = node(wb[2], 'projectile', 'projectile')
    log['mg_hitscan'].append([rel, '/weapon_bag/projectile/projectile', pr[2], '']); pr[2] = ''
    log['gunfire'].append([rel, 'machine_gun', '', pr and 'bullet', '(hitscan, vanilla %s)' % vname, '', '', '', ''])

def gunfire(ref):
    inf_variant = {}                       # bullet name -> infantry variant name
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        t = load(rel); wb = child(t, 'weapon_bag')
        pr = node(wb[2], 'projectile', 'projectile')
        if not pr or ':bullet_' not in pr[2]: continue
        cls = weapon_class(rel)
        if cls == 'machine_gun':
            mg_hitscan(rel, t, wb); continue
        tr = child(wb[2], 'fx_tracer_name'); sp = child(wb[2], 'fx_tracer_speed'); mu = child(wb[2], 'fx_munition_name')
        v = ref.get(tr[2] if tr else '', {'fx_tracer_speed': 120.0, 'fx_munition_name': 'bullet'})
        bullet = pr[2].split(':', 1)[1]
        new_proj = pr[2]
        # every bullet blueprint now draws no shell model, so infantry keep their original bullet;
        # infantry vs machine-gun look comes from the vanilla tracer of each weapon (thin rifle / heavy MG)
        row = [rel, cls, tr[2] if tr else '', pr[2].split(':')[-1], new_proj.split(':')[-1],
               sp[2] if sp else '', v['fx_tracer_speed'], mu[2] if mu else '', v['fx_munition_name']]
        pr[2] = new_proj
        # tracer speed kept from Kriegspiel (1.2.21 revert)
        # munition FX kept from Kriegspiel (1.2.21 revert)
        log['gunfire'].append(row)
    # all original bullet blueprints: stay visible (machine-gun look), but no terrain crater per bullet
    for f in sorted(glob.glob(os.path.join(ATTR, 'ebps', 'projectile', 'bullet_*.rgd'))):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel)
        disable_deformation(t, rel, 'bullet impact (machine-gun projectile)')
        vis = node(t, 'entity_blueprint_ext', 'is_visible_in_game')
        # bullets stay visible: in this mod the tracer is drawn on the physical bullet, so hiding it removes the trace
        # visibility kept from Kriegspiel (1.2.21 revert)
    # infantry variants: identical flight/collision (same damage model) but no glowing shell model
    for bullet, var in []:
        src = 'ebps/projectile/%s.rgd' % bullet
        d, t = rgd.load(os.path.join(ATTR, src)); t = copy.deepcopy(load(src))
        child(t, 'pbgid')[2] = new_id()
        vis = node(t, 'entity_blueprint_ext', 'is_visible_in_game'); vis[2] = False
        added['ebps/projectile/%s.rgd' % var] = (d, t)
        log['gunfire_new_blueprints'].append(['ebps/projectile/%s.rgd' % var, 'copy of ' + src, 'is_visible_in_game=False'])

# ======================================================= 2. RANGES x0.80
RANGE_DIRS = ('small_arms', 'ballistic_weapon', 'explosive_weapons/mortar', 'explosive_weapons/light_artillery',
              'explosive_weapons/heavy_artillery', 'flame_throwers')
EXCLUDE_TOKENS = ('shrapnel', 'ricochet', 'fragment', '_dot', 'dotdamage', 'grenade', 'mine')
def in_scope(rel):
    p = rel.split('/')
    if p[0] != 'weapon' or len(p) < 3: return False
    if not any('/'.join(p[2:]).startswith(d) for d in RANGE_DIRS): return False
    return not any(tok in rel.lower() for tok in EXCLUDE_TOKENS)
def weapon_files(*parts):
    """Weapon files under weapon/**/<parts>: the pack's own plus vanilla ones the pack does not contain (units the pack never touched,
    such as Obersoldaten, still use those)."""
    seen = {}
    for root in (ATTR, VANILLA_ATTR):
        for f in glob.glob(os.path.join(root, 'weapon', '**', *parts), recursive=True):
            rel = os.path.relpath(f, root).replace('\\', '/')
            if rel not in seen: seen[rel] = os.path.join(root, rel)
    for rel in sorted(seen): yield seen[rel], rel
INFANTRY_RANGE = {'max': 105.0, 'near': 35.0, 'mid': 70.0, 'far': 105.0}   # Ostruppen Kar98k range, the standard for all infantry
def infantry_same_range():
    """Every infantry rifle, SMG and pistol (all factions and squads) gets the same range: the Ostruppen Kar98k values.
    Machine guns, snipers, AT guns and grenades keep their own ranges."""
    for f, rel in weapon_files('small_arms', '**', '*.rgd'):
        low = rel.lower()
        if ('machine_gun' in low and 'sub_machine_gun' not in low) or 'sniper' in low or 'scoped' in low or 'tank_gun' in low or 'snipe' in low or 'flare' in low or 'fake_' in low or 'dummy' in low: continue
        t = load(rel); wb = child(t, 'weapon_bag'); rg = child(wb[2], 'range')
        if not rg: continue
        mx = node(t, 'weapon_bag', 'range', 'max')
        if not mx: continue
        old = {'max': mx[2]}; cur = {'max': mx[2]}
        ents = {k: node(t, 'weapon_bag', 'range', 'distance', k) for k in ('near', 'mid', 'far')}
        for k, e in ents.items():
            if e: old[k] = e[2]
        mn = node(t, 'weapon_bag', 'range', 'min')
        log['ranges'].append([rel, 'SAME_INFANTRY_RANGE', mn[2] if mn else '', old['max'], INFANTRY_RANGE['max'],
                              old.get('near', ''), INFANTRY_RANGE['near'], old.get('mid', ''), INFANTRY_RANGE['mid'], old.get('far', ''), INFANTRY_RANGE['far']])
        mx[2] = INFANTRY_RANGE['max']
        for k, e in ents.items():
            if e: e[2] = INFANTRY_RANGE[k]


def ranges():
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        if not in_scope(rel): continue
        t = load(rel); wb = child(t, 'weapon_bag'); rg = child(wb[2], 'range')
        if not rg: continue
        mx = child(rg[2], 'max'); mn = child(rg[2], 'min')
        if not mx or mx[2] <= 1.0: continue
        if mn and mn[2] >= mx[2]: continue
        dist = child(rg[2], 'distance'); old = {'max': mx[2]}
        f_ = factor_for(rel); mx[2] = r4(mx[2] * f_)
        for k in ('near', 'mid', 'far'):
            e = child(dist[2], k) if dist else None
            if e: old[k] = e[2]
            if e and e[2] > 0: e[2] = r4(e[2] * f_)
        if mn and mn[2] >= mx[2]: mn[2] = r4(mn[2] * f_)
        g = lambda k: child(dist[2], k)[2] if dist and child(dist[2], k) else ''
        nm = node(wb[2], 'name')
        log['ranges'].append([rel, nm[2] if nm else '', mn[2] if mn else '', old['max'], mx[2],
                              old.get('near', ''), g('near'), old.get('mid', ''), g('mid'), old.get('far', ''), g('far')])
def barrage_abilities():
    for f in sorted(glob.glob(os.path.join(ATTR, 'abilities', '**', '*.rgd'), recursive=True)):
        if b'artillery_attack' not in open(f, 'rb').read(): continue
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        found = []; t = load(rel)
        walk(t, lambda p, e: found.append(1) if p[-1] == 'artillery_attack' else None)
        ab = child(t, 'ability_bag'); rg = child(ab[2], 'range') if ab else None
        if not found or not rg or rg[1] != 0 or rg[2] <= 0: continue
        old = rg[2]; rg[2] = r4(old * RANGE_FACTOR); log['ability_ranges'].append([rel, old, rg[2]])
def additive_range_modifiers():
    for f in sorted(glob.glob(os.path.join(ATTR, '**', '*.rgd'), recursive=True)):
        if b'range_weapon_modifier' not in open(f, 'rb').read(): continue
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel)
        def fn(p, e):
            if e[1] != 100: return
            ref = child(e[2], '$REF'); use = child(e[2], 'usage_type'); val = child(e[2], 'value')
            if ref and ref[2] == 'modifiers\\range_weapon_modifier.lua' and use and use[2] == 'addition' and val:
                old = val[2]; val[2] = r4(old * RANGE_FACTOR)
                log['ability_ranges'].append([rel + ' (additive range_weapon_modifier)', old, val[2]])
        walk(t, fn)

# ======================================================= 2b. NO FORCED RETREAT
def no_forced_retreat():
    """Kriegspiel forces squads to retreat (last man standing, shell shock from explosions).
    Only the player (or the AI's own decision) may order a retreat: every retreat_action is removed.
    The 'soldier_stressed' critical and suppression/pinning stay."""
    RA = 'action\\retreat_action.lua'
    for f in sorted(glob.glob(os.path.join(ATTR, '**', '*.rgd'), recursive=True)):
        if b'retreat_action' not in open(f, 'rb').read(): continue
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        if rel.startswith('abilities/'):
            d0, t0 = rgd.load(f); act = node(t0, 'ability_bag', 'activation')
            if not act or act[2] != 'always_on': continue      # player-ordered abilities (e.g. Withdraw and Refit) stay
        t = load(rel); n = [0]
        def strip(tab):
            for e in tab:
                if e[1] in (100, 101):
                    keep = []
                    for x in e[2]:
                        ref = child(x[2], '$REF') if x[1] in (100, 101) else None
                        if ref and ref[2] == RA: n[0] += 1
                        else: keep.append(x)
                    e[2][:] = keep
                    strip(e[2])
        strip(t)
        if n[0]: log['retreat'].append([rel, n[0], 'retreat_action removed'])

# ======================================================= 3. AI (kept from personal build)
COVER_RATING = {'tp_heavy': 7.5, 'tp_light': 3.75, 'tp_garrison_cover': 10.0, 'tp_trench': 15.0, 'tp_z_bunker': 12.5,
                'tp_z_emplacement': 3.75, 'tp_zz_team_weapon_heavy': 6.25, 'tp_garrison_halftrack': 6.25}
AI_SETTINGS = {('skirmish_settings', 'combat_eval', 'combat_eval_required_win_ratio_at_min_class_rating'): 0.70,
               ('skirmish_settings', 'combat_eval', 'combat_eval_required_win_ratio_at_max_class_rating'): 0.35,
               ('skirmish_settings', 'tasks', 'max_num_attack_objectives'): 4,
               ('skirmish_settings', 'tasks', 'max_num_capture_tasks'): 6}
TACTIC_TIME = 0x1810bb21
GRENADE_PRIORITY = {'anti_infantry': 20.0, 'anti_tank': 40.0, 'smoke': 35.0}   # Kriegspiel: 85 / 85 / 50 -> AI threw them constantly
def ai():
    for f in sorted(glob.glob(os.path.join(ATTR, 'ai_settings', '*.rgd'))):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel); bag = child(t, 'ai_settings_bag')[2]
        ct = node(bag, 'combat_ratings', 'cover_table')
        for cov, val in COVER_RATING.items():
            e = node(ct[2], cov, 'class_rating_multiplier')
            if e and e[2] != val: log['ai'].append([rel, 'cover_table/%s/class_rating_multiplier' % cov, e[2], val]); e[2] = val
        for path, val in AI_SETTINGS.items():   # AI fallback / retreat logic stays Kriegspiel (the AI may retreat)
            e = node(bag, *path)
            if e is None: continue
            val = type(e[2])(val)
            if e[2] != val: log['ai'].append([rel, '/'.join(path), e[2], val]); e[2] = val
    for f in sorted(glob.glob(os.path.join(ATTR, 'ai_squad', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel)
        tac = node(t, 'ai_squad_bag', 'tactics')
        if not tac: continue
        assault = any(s in rel.lower() for s in ('assault', 'stormtrooper', 'shock'))
        for name, (cap, tl_new) in {'hold_tactic': (40.0, 15.0), 'cover_tactic': (300.0, 25.0)}.items():
            e = child(tac[2], name)
            if not e: continue
            pr = child(e[2], 'priority'); tl = child(e[2], TACTIC_TIME)
            if pr and pr[2] > cap: log['ai'].append([rel, name + '/priority', pr[2], cap]); pr[2] = cap
            if tl and (tl[2] < 0 or tl[2] > tl_new): log['ai'].append([rel, name + '/time_limit', tl[2], tl_new]); tl[2] = tl_new
        if assault:
            pr = node(tac[2], 'rush_at_target', 'priority')
            if pr and 0 <= pr[2] < 300: log['ai'].append([rel, 'rush_at_target/priority', pr[2], 300.0]); pr[2] = 300.0
    for f in sorted(glob.glob(os.path.join(ATTR, 'ai_ability', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel)
        pr = node(t, 'ai_ability_bag', 'ai_tactic', 'priority'); at = node(t, 'ai_ability_bag', 'ai_tactic')
        if not pr or pr[2] < 0: continue
        filt = ''.join(str((child(at[2], k) or [0, 0, ''])[2]) for k in ('squad_target_filter', 'position_target_filter', 'entity_target_filter'))
        lr = rel.lower(); new = None
        if 'BestEnemyInfantryGrenade' in filt: new = GRENADE_PRIORITY['anti_infantry']          # frag grenades / rifle grenades
        elif ('/grenades/' in lr or '/accessory_weapons/' in lr) and 'FirstEnemyVehicle' in filt: new = GRENADE_PRIORITY['anti_tank']
        elif '/grenades/' in lr and 'CausingSuppression' in filt: new = GRENADE_PRIORITY['smoke']
        elif 'barrage' in lr or 'offmap' in lr: new = max(pr[2], 150.0)
        if new and new != pr[2]: log['ai'].append([rel, 'ai_tactic/priority', pr[2], new]); pr[2] = new

# ======================================================= 4. PERFORMANCE
SHRAPNEL = ('explosion_shrapnel_projectile_mp', 'explosion_wp_fragment_projectile_mp', 'explosion_ricochet_projectile_mp')
def at_gun_sight():
    """anti-tank guns see only 1.8 m below their own height (sight_package outer_height -1.8): a tank on a lower
    beach from a hill is outside the sight volume. Let anti-tank guns see and fire further down (outer_height -6)."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'ebps', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); b = os.path.basename(rel).lower()
        if not ('at_gun' in rel.lower() or b.startswith('pak')): continue
        t = load(rel); sp = node(t, 'sight_ext', 'sight_package')
        if sp is None: continue
        e = child(sp[2], 'outer_height') if isinstance(sp[2], list) else None
        if e and e[2] > -6.0:
            log['ai'].append([rel, 'sight_ext/sight_package/outer_height (anti-tank gun: see further down)', e[2], -6.0]); e[2] = -6.0
def tank_sight_covers_gun():
    """A tank can only fire at what is seen. Tank sight radius stayed at 75 while the main gun reaches 105, so a target
    between 75 and 105 was inside the yellow ring but unseen, and the tank drove closer before it shot. Raise the
    vehicle's own sight radius up to its main gun range (only that; damage and accuracy are untouched)."""
    guns = {}
    for f, rel in weapon_files('*.rgd'):
        if '/tank_gun/' in rel: guns[os.path.basename(rel)[:-4]] = rel
    for f, rel in races_files('ebps'):
        if '/vehicles/' not in rel: continue
        t = load(rel); sp = node(t, 'sight_ext', 'sight_package')
        if sp is None or not isinstance(sp[2], list): continue
        e = child(sp[2], 'outer_radius')
        if not e: continue
        names = []
        def grab(path, en):
            if path and path[-1] == 'weapon' and en[1] == 3 and isinstance(en[2], str) and en[2]: names.append(en[2].split(':')[-1])
        walk(t, grab)
        m = 0.0
        for g in names:
            if g in guns:
                r = node(load(guns[g]), 'weapon_bag', 'range', 'max')
                if r and isinstance(r[2], (int, float)) and r[2] <= 150.0: m = max(m, float(r[2]))
        if m > e[2]:
            log['ai'].append([rel, 'sight_ext/sight_package/outer_radius (tank sees as far as its gun reaches)', e[2], m]); e[2] = m
COVER_PLUS = os.environ.get('VPLUS_COVER_PLUS', '1') == '1'   # 1.3.25: set VPLUS_COVER_PLUS=0 to build without the extra cover protection
ARTILLERY_WORDS = ('mortar', 'howitzer', 'artillery', 'barrage', 'rocket', 'katyusha', 'wurfrahmen', 'nebelwerfer', 'calliope')
def cover_defense_plus():
    """Green (tp_light) and yellow (tp_defcover, tp_defcover_narrow) cover take less damage: x0.8333 (+20% protection) from
    direct fire, x0.8 (+25%) from mortars, howitzers and rockets. Multiplies the damage_multiplier already in the weapon's
    cover table. The game has no separate direct-hit value for cover, so a direct hit is reduced the same way."""
    if not COVER_PLUS: return
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); low = rel.lower()
        if '/campaign/' in low: continue
        t = load(rel)
        k = 0.8 if any(w in low for w in ARTILLERY_WORDS) else 1.0 / 1.2
        for ct in (('tp_heavy', 'tp_light') if COVER_FIX else ('tp_light', 'tp_defcover', 'tp_defcover_narrow')):
            e = node(t, 'weapon_bag', 'cover_table', ct, 'damage_multiplier')
            if e and e[1] == 0 and 0 < e[2] < 5:
                nv = r4(e[2] * k); log['ai'].append([rel, 'cover_table/%s/damage_multiplier (cover +%d%%)' % (ct, round((1 / k - 1) * 100)), e[2], nv]); e[2] = nv
SS_IG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'ss_angriff_ig')
SS_GUID = '77dcd565f5de4736bb20fc3413a56385'
SS_IG_NEW = ('ebps/races/west_german/soldiers/fallschirmjager/fallschirmjager_crew_mp.rgd', 'ebps/races/west_german/soldiers/fallschirmjager/fallschirmjager_crew_mp_flam.rgd',
             'ebps/races/west_german/soldiers/fallschirmjager/fallschirmjager_crew_mp_mg42.rgd', 'ebps/races/west_german/soldiers/fallschirmjager/fallschirmjager_crew_mp_pnzshrk.rgd',
             'ebps/races/german/soldiers/grenadiers/fallschirm_leader_mp.rgd', 'upgrade/german/items/emplacement_optics.rgd')
SS_IG_SQUAD = 'sbps/races/west_german/team_weapons/le_ig_18_inf_support_gun_squad/le_ig_18_inf_support_gun_squad_mp.rgd'
SS_IG_GUN = 'ebps/races/west_german/team_weapons/le_ig_18_inf_support_gun/le_ig_18_inf_support_gun_mp.rgd'
def ss_angriff_infantry_support_gun():
    """The infantry support gun squad of the SS Angriff mod: the crew (Fallschirmjaeger crew, an MG42 man, a Panzerschreck man, a
    leader), its abilities, trenches / sandbags, formation, and the gun entity's optics upgrade, smaller target size and detection.
    The gun's weapons, hardpoints, abilities, animation and shell impacts stay the V+ ones."""
    if not os.path.isdir(SS_IG_DIR): log['ai'].append([SS_IG_SQUAD, 'SS Angriff infantry support gun', '', 'skipped: tools/ss_angriff_ig missing']); return
    names = {}
    for root, tag in ((VANILLA_ATTR, 'base'), (ATTR, 'pack')):
        for r, d, fs in os.walk(root):
            for n in fs:
                if n.endswith('.rgd'): names[n[:-4]] = tag
    ss_new = {os.path.basename(r)[:-4] for r in SS_IG_NEW}
    def fix(tab):
        out = []
        for h_, t, v in tab:
            if t == 3 and isinstance(v, str) and v.startswith(SS_GUID + ':'):
                n = v.split(':', 1)[1]
                v = (G + n) if (names.get(n) == 'pack' or n in ss_new) else n
            elif t == 1 and h_ == 0x3251a3ee: v = new_action_id()
            elif t in (100, 101): v = fix(v)
            out.append((h_, t, v) if isinstance(h_, int) and not isinstance(tab[0], list) else [h_, t, v])
        return out
    def ssload(rel): return rgd.load(os.path.join(SS_IG_DIR, rel))
    def strip_camo(tab):
        for e in list(tab):
            if e[1] == 3 and isinstance(e[2], str) and 'camouflage' in e[2].lower() and e[0] != H('camouflage_type'): tab.remove(e)
            elif e[1] in (100, 101): strip_camo(e[2])
    # --- new files (crew soldiers, leader, optics upgrade)
    crew_hp = 30.0     # V+ soldier hitpoints (the SS Angriff crew has 80)
    for rel in SS_IG_NEW:
        d_, t_ = ssload(rel); t_ = fix(t_)
        child(t_, 'pbgid')[2] = new_id()
        if rel.startswith('ebps/'):
            hp = node(t_, 'health_ext', 'hitpoints')
            if hp and crew_hp: hp[2] = crew_hp
        added[rel] = (d_, t_)
        log['ai'].append([rel, 'new file from SS Angriff infantry support gun', '', 'added'])
    # --- squad: SS Angriff squad, V+ pbgid
    d_, st = ssload(SS_IG_SQUAD); st = fix(st)
    cur = load(SS_IG_SQUAD); pb = child(cur, 'pbgid')[2]; child(st, 'pbgid')[2] = pb
    cur[:] = st; log['ai'].append([SS_IG_SQUAD, 'squad replaced by SS Angriff version', '', 'crew, abilities, engineer menu, formation'])
    # --- gun entity: sections from SS Angriff, weapons / hardpoints / abilities stay V+
    d_, gt = ssload(SS_IG_GUN); gt = fix(gt); cur = load(SS_IG_GUN)
    def copy_sec(path, leaf=None):
        a = node(gt, *path); b = node(cur, *path)
        if a and b: b[:] = [b[0], b[1], copy.deepcopy(a[2])] if isinstance(b, list) else b
    for path in (('sight_ext', 'detect_camouflage'), ('health_ext', 'target_size'), ('population_ext', 'personnel_pop'), ('upgrade_ext', 'standard_upgrades'), ('action_apply_ext', 'actions')):
        a = node(gt, *path); b = node(cur, *path)
        if a is not None and b is not None:
            b[2] = copy.deepcopy(a[2]) if isinstance(b, list) else b[2]
            log['ai'].append([SS_IG_GUN, '/'.join(path) + ' (SS Angriff)', '', 'copied'])
PAK43_DIR = 'weapon/axis/ballistic_weapon/anti_tank_gun/'
PAK43_RANGE = float(os.environ.get('VPLUS_PAK43_RANGE', '1.3'))
def pak43_same_and_longer():
    """The Wehrmacht Pak 43 and the West German one are the same gun but used different data: the Wehrmacht gun uses the pack's
    shells, the West German one still used the base game AP shell (pak43_88mm_atg_ap_mp: 320 damage, range 80). That weapon file now
    takes everything from the pack's APCR shell (how it shoots, projectile, target table, aim), keeping its own id. Then all four Pak 43
    gun weapons get 30 percent more range, and the two gun entities see as far as they can shoot."""
    ap = PAK43_DIR + 'pak43_88mm_atg_ap_mp.rgd'; src = PAK43_DIR + 'pak43_88mm_atg_apcr_mp.rgd'
    t_ap = load(ap); pb = child(t_ap, 'pbgid')[2]
    new = copy.deepcopy(load(src)); child(new, 'pbgid')[2] = pb
    def renum(tab):
        for e in tab:
            if e[1] == 1 and e[0] == 0x3251a3ee: e[2] = new_action_id()
            elif e[1] in (100, 101): renum(e[2])
    renum(new)
    t_ap[:] = new
    log['ai'].append([ap, 'West German Pak 43 AP shell now identical to the pack APCR shell', '', 'pbgid kept'])
    longest = 0.0
    for n in ('pak43_88mm_atg_mp', 'pak43_88mm_atg_he_mp', 'pak43_88mm_atg_apcr_mp', 'pak43_88mm_atg_ap_mp'):
        t = load(PAK43_DIR + n + '.rgd')
        for path in (('weapon_bag', 'range', 'max'), ('weapon_bag', 'range', 'distance', 'near'), ('weapon_bag', 'range', 'distance', 'mid'), ('weapon_bag', 'range', 'distance', 'far')):
            e = node(t, *path)
            if e and isinstance(e[2], float) and e[2] > 0:
                old = e[2]; e[2] = r4(old * PAK43_RANGE)
                log['ai'].append([PAK43_DIR + n + '.rgd', '/'.join(path) + ' (Pak 43 range +30%)', old, e[2]])
                if path[-1] == 'max': longest = max(longest, e[2])
    for rel in ('ebps/races/german/team_weapons/at_gun/pak43_88mm_at_gun_mp.rgd', 'ebps/races/west_german/team_weapons/at_gun/pak43_88mm_at_gun_westgerman_mp.rgd'):
        t = load(rel); e = node(t, 'sight_ext', 'sight_package', 'outer_radius')
        if e and e[2] < longest:
            log['ai'].append([rel, 'sight_ext/sight_package/outer_radius (Pak 43 sees as far as it shoots)', e[2], longest]); e[2] = longest
def halftrack_front_mg_effects():
    """sdkfz 251 front MG shows no muzzle flash, the rear MG does. The front weapon used its own effect set (pintle_mg42_*), the rear
    the rear set. Give the front weapon the rear MG's tracer effect and speed (the only fx fields that differ between the two)."""
    d = 'weapon/axis/small_arms/machine_gun/light_machine_gun/'
    fr = load(d + 'halftrack_mg42_vehicle_mp.rgd'); rr = load(d + '_halftrack_mg42_vehicle_rear_mp.rgd')
    for k in ('fx_tracer_name', 'fx_tracer_speed'):
        a = node(fr, 'weapon_bag', k); b = node(rr, 'weapon_bag', k)
        if a and b and a[2] != b[2]:
            log['ai'].append([d + 'halftrack_mg42_vehicle_mp.rgd', 'weapon_bag/' + k + ' (front MG takes the rear effect)', a[2], b[2]]); a[2] = b[2]
def walk_find(tab, name_hint):
    out = []
    def rec(t):
        for e in t:
            if e[1] in (100, 101) and isinstance(e[2], list): rec(e[2])
            elif e[1] == 0 and e[0] == H(name_hint): out.append(e)
    rec(tab); return out
PAK43_HEAVY = os.environ.get('VPLUS_PAK43_HEAVY', '1') == '1'
def pak43_heavy_slow():
    """Pak 43: damage x1.5, traverse speed halved (slow to swing left / right)."""
    if not PAK43_HEAVY: return
    for n in ('pak43_88mm_atg_mp', 'pak43_88mm_atg_he_mp', 'pak43_88mm_atg_apcr_mp', 'pak43_88mm_atg_ap_mp'):
        rel = PAK43_DIR + n + '.rgd'; t = load(rel)
        for path, k in ((('weapon_bag', 'damage', 'min'), 1.5), (('weapon_bag', 'damage', 'max'), 1.5), (('weapon_bag', 'tracking', 'normal', 'speed_horizontal'), 0.5)):
            e = node(t, *path)
            if e and isinstance(e[2], float):
                old = e[2]; e[2] = r4(old * k); log['ai'].append([rel, '/'.join(path) + ' (Pak 43 x%s)' % k, old, e[2]])
        # one shot kills half-tracks and light trucks: 132+ damage x 3 is above a half-track's 288 hitpoints
        def tt(tab):
            for e_ in tab:
                if e_[1] in (100, 101) and isinstance(e_[2], list):
                    u = [x for x in e_[2] if x[1] == 3 and isinstance(x[2], str) and x[2] in ('m5_halftrack', 'aef_wc51')]
                    if u:
                        m = [x for x in walk_find(e_[2], 'damage_multiplier')]
                        for x in m:
                            log['ai'].append([rel, 'target table %s damage_multiplier (Pak 43 one-shots half-tracks)' % u[0][2], x[2], 3.0]); x[2] = 3.0
                    tt(e_[2])
        tt(t)
IG_BASE = os.environ.get('VPLUS_IG_BASE', '0') == '1'   # 1.3.32: V+ gun again (set 1 for the base-game gun)
def ig_base_game():
    """Infantry support gun (leIG 18) exactly as in the base game: squad, gun entity and every leIG 18 weapon file are the
    unmodified base-game files (crew, abilities, auto-fire, ranges, damage, shells)."""
    if not IG_BASE: return
    rels = ['sbps/races/west_german/team_weapons/le_ig_18_inf_support_gun_squad/le_ig_18_inf_support_gun_squad_mp.rgd',
            'ebps/races/west_german/team_weapons/le_ig_18_inf_support_gun/le_ig_18_inf_support_gun_mp.rgd']
    for f in glob.glob(os.path.join(VANILLA_ATTR, 'weapon', '**', 'le_ig_18_*_mp.rgd'), recursive=True):
        rels.append(os.path.relpath(f, VANILLA_ATTR).replace('\\', '/'))
    # V+ values kept on top of the base-game files: how the gun moves (moving_ext) and the V+ weapon ranges
    ent = rels[1]; vp_move = copy.deepcopy(node(load(ent), 'moving_ext'))
    LA = 'weapon/west_german/explosive_weapons/light_artillery/'
    RANGE_FROM = {'le_ig_18_howitzer_75mm_mp': LA + 'le_ig_18_howitzer_75mm_he_direct_mp.rgd',
                  'le_ig_18_howitzer_75mm_hollow_charge_barrage_mp': LA + 'le_ig_18_howitzer_75mm_hollow_charge_shot_mp.rgd'}
    vp_range = {}
    for rel in rels[2:]:
        b = os.path.basename(rel)[:-4]; src = RANGE_FROM.get(b, rel)
        if os.path.exists(os.path.join(ATTR, src)):
            r = node(load(src), 'weapon_bag', 'range')
            if r: vp_range[rel] = copy.deepcopy(r)
    for rel in rels:
        t = load(rel); t[:] = rgd.load(os.path.join(VANILLA_ATTR, rel))[1]
        log['ai'].append([rel, 'infantry support gun: base game file', '', 'restored'])
    m = node(load(ent), 'moving_ext')
    if m and vp_move: m[2] = vp_move[2]; log['ai'].append([ent, 'moving_ext (V+ movement: speed 2, slow turn and acceleration)', '', 'V+'])
    for rel, r in vp_range.items():
        cur = node(load(rel), 'weapon_bag', 'range')
        if not cur: continue
        keep_min = False   # old V+ gun: direct fire from 0 to 105
        mn_old = node(cur[2], 'min') if keep_min else None
        cur[2] = copy.deepcopy(r[2])
        if mn_old is not None: node(cur[2], 'min')[2] = mn_old[2]
        log['ai'].append([rel, 'weapon_bag/range (V+ range on base-game leIG 18 weapon)', '', node(cur[2], 'max')[2]])
    # base-game barrage abilities the gun uses: same target range as the old V+ barrage ability (210)
    vr = node(load(glob.glob(os.path.join(ATTR, 'abilities', '**', 'le_ig_18_barrage_wg_mp.rgd'), recursive=True)[0].split(ATTR + os.sep)[-1].replace('\\', '/')), 'ability_bag', 'range')
    for f in glob.glob(os.path.join(VANILLA_ATTR, 'abilities', '**', 'le_ig_18_*.rgd'), recursive=True):
        rel = os.path.relpath(f, VANILLA_ATTR).replace('\\', '/'); t = load(rel); r = node(t, 'ability_bag', 'range')
        if vr and r and isinstance(r[2], float) and 0 < r[2] < vr[2]:
            log['ai'].append([rel, 'ability_bag/range (old V+ leIG 18 barrage range)', r[2], vr[2]]); r[2] = vr[2]
def okw_pak43_like_vplus():
    """The West German 8.8 cm Pak 43 team is made the same as the V+ Pak 43 team: the gun entity is a copy of the V+ gun
    (weapons, shells, abilities, health, sight) and the squad a copy of the V+ squad. Each keeps its own id, the West German
    unlock requirement, and the entity keeps its own cost."""
    src_e = 'ebps/races/german/team_weapons/at_gun/pak43_88mm_at_gun_mp.rgd'; dst_e = 'ebps/races/west_german/team_weapons/at_gun/pak43_88mm_at_gun_westgerman_mp.rgd'
    src_s = 'sbps/races/german/vehicles/at_gun_squad/pak43_88mm_at_gun_squad_mp.rgd'; dst_s = 'sbps/races/west_german/vehicles/at_gun_squad/pak43_88mm_at_gun_squad_westgerman_mp.rgd'
    def renum(tab):
        for e in tab:
            if e[1] == 1 and e[0] == 0x3251a3ee: e[2] = new_action_id()
            elif e[1] in (100, 101): renum(e[2])
    def clone(src, dst, keep):
        d = load(dst); new = copy.deepcopy(load(src))
        kept = {e[0]: e for e in d if e[0] in [H(k) for k in keep]}
        new = [kept.get(e[0], e) for e in new]
        for e in new:
            if e[0] == H('pbgid'): e[2] = child(d, 'pbgid')[2]
        renum(new); d[:] = new
        log['ai'].append([dst, 'copy of ' + src + ' (West German Pak 43 = V+ Pak 43)', '', 'kept ' + ', '.join(keep)])
    clone(src_e, dst_e, ('cost_ext',))
    clone(src_s, dst_s, ('squad_requirement_ext',))
    lt = load(dst_s)
    def fixtype(tab):
        for e in tab:
            if e[1] == 3 and e[2] == 'pak43_88mm_at_gun_mp': e[2] = 'pak43_88mm_at_gun_westgerman_mp'
            elif e[1] in (100, 101): fixtype(e[2])
    fixtype(lt)
def halftrack_front_mg_tracking():
    """sdkfz 251 front MG: tracking (how fast and how far the gun model turns and tilts) back to the base game, where the
    front MG shows its muzzle flash. Damage, rate of fire, range and the bullet trace stay V+."""
    d = 'weapon/axis/small_arms/machine_gun/light_machine_gun/halftrack_mg42_vehicle_mp.rgd'
    t = load(d); base = rgd.load(os.path.join(VANILLA_ATTR, d))[1]
    a = node(t, 'weapon_bag', 'tracking'); b = node(base, 'weapon_bag', 'tracking')
    if a and b: a[2] = copy.deepcopy(b[2]); log['ai'].append([d, 'weapon_bag/tracking (base game: front MG muzzle flash)', 'V+', 'base game'])
    for k in ('burst_multiplier', 'cooldown_multiplier'):   # 1.3.33: fires on the move like when standing (base game 1.0)
        e = node(t, 'weapon_bag', 'moving', k)
        if e and e[2] != 1.0: log['ai'].append([d, 'weapon_bag/moving/' + k + ' (front MG fires on the move like standing)', e[2], 1.0]); e[2] = 1.0
IG_KS_SETUP = os.environ.get('VPLUS_IG_KS_SETUP', '1') == '1'   # 1.3.47: Kriegspiel setup, aim and turret turning kept
def ig_vplus_autofire():
    """The V+ infantry support gun keeps everything V+ (squad, gun, weapons, shells, animation, impacts, abilities, ranges),
    and its direct-fire shell takes only the auto-fire settings of the base-game gun's auto-fire weapon
    (le_ig_18_howitzer_75mm_mp): fire behaviour, line-of-sight rule, instant setup, target priority, aim time and turret
    turning, so it fires by itself at enemies in range like the base-game gun."""
    if IG_BASE: return
    LA = 'weapon/west_german/explosive_weapons/light_artillery/'
    base = rgd.load(os.path.join(VANILLA_ATTR, LA + 'le_ig_18_howitzer_75mm_mp.rgd'))[1]
    for n in ('le_ig_18_howitzer_75mm_he_direct_mp', 'le_ig_18_howitzer_75mm_heat_direct_mp'):
        rel = LA + n + '.rgd'
        if not os.path.exists(os.path.join(ATTR, rel)): continue
        t = load(rel)
        paths = (('weapon_bag', 'behaviour'), ('weapon_bag', 'priority')) if IG_KS_SETUP else \
                (('weapon_bag', 'behaviour'), ('weapon_bag', 'setup'), ('weapon_bag', 'priority'), ('weapon_bag', 'tracking'),
                 ('weapon_bag', 'aim', 'ready_aim_time'), ('weapon_bag', 'aim', 'aim_time_multiplier'))
        for path in paths:
            a = node(t, *path); b = node(base, *path)
            if a and b and a[2] != b[2]:
                a[2] = copy.deepcopy(b[2]); log['ai'].append([rel, '/'.join(path) + ' (base-game auto-fire)', 'V+', 'base game'])

# ---------------- 1.3.47 ----------------
IG_NO_DOCTRINE = os.environ.get('VPLUS_IG_NO_DOCTRINE', '1') == '1'
def ig_no_doctrine():
    """Infantry support gun (Company Weapons Command Post, Ostheer and OKW): the Fire Superiority doctrine lock is removed
    from the squad, so it can always be built. Other artillery keeps the lock."""
    if not IG_NO_DOCTRINE: return
    rel = 'sbps/races/west_german/team_weapons/le_ig_18_inf_support_gun_squad/le_ig_18_inf_support_gun_squad_mp.rgd'
    rt = node(load(rel), 'squad_requirement_ext', 'requirement_table')
    if not rt: return
    keep = []
    for e in rt[2]:
        if any(x[1] == 3 and isinstance(x[2], str) and x[2].endswith('doctrine_fire_superiority_mp') for x in (e[2] if e[1] in (100, 101) else [])):
            log['ai'].append([rel, 'squad_requirement_ext (Fire Superiority doctrine lock)', 'locked', 'removed']); continue
        keep.append(e)
    rt[2][:] = keep
VEH_KS_DEATH = os.environ.get('VPLUS_VEHICLE_KS_DEATH', '1') == '1'
KS_DEATH_TWIN = {   # base-game vehicle file -> Kriegspiel twin whose death table it takes
    'panzer_iv_sdkfz_ausf_j_mp': 'panzer_iv_sdkfz_161_mp', 'panzer_iv_sdkfz_ausf_j_ostheer_mp': 'panzer_iv_sdkfz_161_mp',
    'panzer_iv_commander_sdkfz_161_mp': 'panzer_iv_sdkfz_161_mp', 'panzer_iii_mp': 'stug_iii_e_sdkfz_141_1_mp',
    'stug_iii_e_sdkfz_141_1_commander_mp': 'stug_iii_e_sdkfz_141_1_mp', 'panther_sdkfz_171_ausf_g_mp': 'panther_sdkfz_171_mp',
    'panther_sdkfz_171_commander_mp': 'panther_sdkfz_171_mp', 'west_german_tiger_sdkfz_181_mp': 'tiger_sdkfz_181_mp',
    'ostwind_flak_panzer_west_german_mp': 'ostwind_flak_panzer_mp', 'puma_sdkfz_234_mp': 'armored_car_sdkfz_222_mp',
    'armored_car_sdkfz_221_mp': 'armored_car_sdkfz_222_mp', 'mechanized_250_halftrack_mp': 'infantry_250_halftrack_mp',
    'mechanized_250_halftrack_grenadier_mp': 'infantry_250_halftrack_mp', 'opel_blitz_supply_truck_west_german_mp': 'opel_blitz_supply_truck_mp',
    'kv-1_commander_mp': 'kv-1_mp', 'zis_6_supply_truck_mp': 'zis_6_transport_mp', 'us6_truck_mp': 'zis_6_transport_mp',
    'm4a3_76mm_commander_mp': 'm4a3_76mm_sherman_mp', 'm10_tank_destroyer_british_mp': 'm10_tank_destroyer_mp',
    'm3_halftrack_assault_mp': 'm3_halftrack_mp', 'm3_halftrack_mechanized_assault_mp': 'm3_halftrack_mp', 'm3_halftrack_resupply_mp': 'm3_halftrack_mp',
    'm5_halftrack_mp': 'm5_halftrack_usf_mp', 'm5_halftrack_assault_mp': 'm5_halftrack_usf_mp', 'm5_halftrack_british_mp': 'm5_halftrack_usf_mp',
    'm21_mortar_halftrack_mp': 'm21_halftrack_81mm_mortar_mp', 'm3a1_scout_car_mp': 'm20_utility_car_mp',
    'dodge_wc51_ambulance_mp': 'dodge_wc51_mp', 'universal_carrier_resupply_mp': 'universal_carrier_mp'}
# killing-blow outcomes (1.3.53): (critical, weight, weapon classes that can cause it). The game picks one of the entries that the
# killing weapon's class may cause, by weight. AP shells of every tank and AT gun are 'ballistic'; HE shells, artillery, satchels and
# mines are 'big_explosive'; grenades are 'small_explosive'.
LIGHT_W = ('small_arms', 'flame', 'small_explosive')
_ALLW = ('small_arms', 'flame', 'small_explosive', 'ballistic', 'big_explosive')
BOOM, BURN, STAY = G + 'vehicle_destroy_brewup_no_abandon', G + 'vehicle_destroy_no_abandon', 'vehicle_abandon'   # all three are the original's own criticals, unchanged
# What happens when a hit takes the last health, by kind of vehicle: (crew gone and the vehicle stays, burning wreck, ammunition explosion) for shells of
# cannons. The original always destroyed the vehicle at this point. What the gun does on every hit before that is in its own hit rolls (gun_rolls_152).
LAST_HIT = [('rocket', r'katyusha|panzerwerfer|wurfrahmen|calliope', (40, 15, 45)),            # full of rockets
            ('truck', r'kubelwagen|dodge|opel|truck|sws_|zis_6|us6', (75, 20, 5)),              # no shells on board
            ('spg', r'priest|sexton|m8a1_hmc|su_76|m21_|mortar_light', (50, 20, 30)),           # shells in an open top
            ('light', r'halftrack|half_track|scout_car|utility_car|armou?red_car|greyhound|puma|carrier', (70, 18, 12)),
            ('light_tank', r'luchs|panzer_ii_|stuart|t_70|t_60|valentine', (66, 17, 17)),
            ('super_heavy', r'king_tiger|jagdtiger|elefant|is-2|isu_152|sturmtiger', (58, 14, 28)),
            ('heavy', r'tiger|panther|churchill|kv-|pershing|jumbo', (60, 16, 24)),
            ('medium', r'.', (62, 18, 20))]
def _kind(n): return next((k, v) for k, r, v in LAST_HIT if re.search(r, n))
def _death_mix(rel, t):
    """By vehicle and by ammunition: shells as above, high explosive explodes more often, grenades and bullets hardly ever, flames burn it out."""
    kind, (stay, burn, boom) = _kind(os.path.basename(rel)); out = []
    rows = [('ballistic', stay, burn, boom), ('big_explosive', stay - 15, burn, boom + 15), ('small_explosive', 75, 20, 5), ('small_arms', 80, 20, 0),
            ('flame', 40, 60, 0) if kind != 'rocket' else ('flame', 30, 40, 30)]
    if not child(t, 'recrewable_ext'): rows = [(c, 0, a + b, d) for c, a, b, d in rows]   # nobody could ever take this one back: it is wrecked instead
    for c, a, b, d in rows:
        for crit, w in ((STAY, a), (BURN, b), (BOOM, d)):
            if w: out.append((crit, float(w), (c,)))
    return out
def _is_heavy(n): return any(x in n for x in HEAVY_TANK_NAMES + ('kv-', 'churchill'))
ALL_W = LIGHT_W + ('ballistic', 'big_explosive')
VEH_DEATH_ALL_VANILLA = os.environ.get('VPLUS_147', '1') == '1'   # 1.4.7: base-game vehicle files in use (ZiS-6 supply, US6) too
def vehicle_ks_deaths():
    """Every ground vehicle: only the killing blow (the critical group at 0 health) changes, and it depends on what killed the vehicle.
    Small arms, flame and grenades never cause an explosion; AT and tank-gun AP shots cause one 30% of the time; HE shells, artillery,
    satchels and mines 50%. Damage criticals above 0 health, armour, health, guns and speed are not touched. Aircraft not touched."""
    if not VEH_KS_DEATH: return
    rels = set(r for _, r in races_files('ebps') if '/vehicles/' in r) | set(r for r in set(vanilla_used_rels()) | set(changed)
              if r.startswith('ebps/') and '/vehicles/' in r and (os.path.basename(r)[:-4] in KS_DEATH_TWIN or VEH_DEATH_ALL_VANILLA))
    done = 0
    for rel in sorted(rels):
        if re.search(r'plane|aircraft|typhoon', rel) or 'mark_vehicle' in rel or 'goliath' in rel or 'glider' in rel: continue   # 1.5.0: every variant, old campaign copies too; the Goliath has no crew
        tabs = [load(rel)] + ([INFANTRY_OVERLAY[rel][1]] if rel in INFANTRY_OVERLAY else [])   # Infantry build's own copy too
        for ti, crit in enumerate(node(t, 'health_ext', 'criticals') for t in tabs):
          if not crit: continue
          mix = _death_mix(rel, tabs[ti]); first = None; again = []
          for g in crit[2]:
            mh = child(g[2], 'max_health_percentage'); ci = child(g[2], 'critical_info')
            if not mh or mh[2] != 0.0 or not ci or not ci[2]: continue
            old = [child(e[2], 'critical')[2] for e in ci[2]]
            if not (all(isinstance(o, str) and 'vehicle_destroy' in o for o in old) or (VEH_DEATH_ALL_VANILLA and any(isinstance(o, str) and 'vehicle_destroy' in o for o in old)
                    and all(isinstance(o, str) and re.search(r'vehicle_(destroy|light_destroy|out_of_control|abandon|flame)|flame', o) for o in old))): continue   # 1.4.7: base-game killing-blow groups too
            if first: again.append(g); continue   # 38 vehicles have two groups at 0 health: one roll is enough, a second one would turn abandoned vehicles into wrecks
            first = g; tpl = ci[2][0]; new = []
            for name, w, cls in mix:
                e = copy.deepcopy(tpl); child(e[2], 'critical')[2] = name; child(e[2], 'weight')[2] = w
                aw = child(e[2], 'applicable_weapons')
                for x in aw[2]:
                    if x[1] == 2: x[2] = False
                for c in cls:
                    x = next((x for x in aw[2] if x[0] == H(c)), None)
                    if x is None: aw[2].append([H(c), 2, True])
                    else: x[2] = True
                new.append(e)
            ci[2][:] = new; done += 1 - ti
            log['ai'].append([rel + (' (Infantry build)' if ti else ''), 'health_ext/criticals at 0 health (killing blow by weapon class)', ' / '.join(o.split(':')[-1] for o in old), 'by weapon class (1.3.53)'])
          for g in again: crit[2].remove(g)
    log['ai'].append(['', 'vehicle deaths: %d ground vehicles get the weapon-dependent killing blow' % done, '', ''])
CAMO_NO_BUFF = os.environ.get('VPLUS_CAMO_NO_BUFF_EFFECT', '1') == '1'
def camo_no_buff_effect():
    """TEST: the summer/winter vehicle camouflage abilities start an on-unit effect state (animator ability_defensive_buff_state).
    That one action is removed; the bushes, the hiding and every other part of the ability stay."""
    if not CAMO_NO_BUFF: return
    for n in ('vehicle_camo_summer_mp', 'vehicle_camo_winter_mp'):
        rel = 'abilities/soviet/toggle_ability/' + n + '.rgd'
        if not os.path.exists(os.path.join(ATTR, rel)): continue
        t = load(rel)
        def strip(tab):
            out = []
            for e in tab:
                if e[1] in (100, 101):
                    if any(x[1] == 3 and x[2] == 'ability_defensive_buff_state' for x in e[2] if x[0] == H('state_machine_name')):
                        log['ai'].append([rel, 'animator_set_state ability_defensive_buff_state (camo effect)', 'on', 'removed']); continue
                    strip(e[2])
                out.append(e)
            tab[:] = out
        strip(t)

# ---------------- 1.3.48: Squad Command Post ----------------
POST_BASE_SQUADS = os.environ.get('VPLUS_POST_BASE_SQUADS', '0') == '1'
POST_ELITE = os.environ.get('VPLUS_POST_ELITE_UPGRADE', '0') == '1'
NEW_TEXT = {}          # locale id -> text (pack locale)
_next_loc = [1972]
def _loc(text):
    text = re.sub(r'\s*Fact:.*\Z', '', text, flags=re.S)   # 1.6.9: descriptions only say what the unit does
    i = _next_loc[0]; _next_loc[0] += 1; NEW_TEXT[i] = text; return '$' + G + str(i)
POSTS = {'german': 'ebps/races/german/buildings/base_building/bereich_festung_mp.rgd',
         'soviet': 'ebps/races/soviet/buildings/base_building/barracks_mp.rgd',
         'aef': 'ebps/races/aef/buildings/base_building/rifle_command_mp.rgd',
         'british': 'ebps/races/british/buildings/defensive_structures/brit_forward_hq_mp.rgd'}
VS = 'sbps/races/'
# post, Kriegspiel sections that go (rifle section first: its slot and its requirement are kept), base-game squad(s) that come in
POST_SWAP = [
    ('german', ('ostruppen_squad_rifle_section_mp', 'ostruppen_squad_mg_section_mp'), [(VS + 'german/soldiers/ostruppen_squad/ostruppen_squad_mp.rgd', None)]),
    ('german', ('ger_panzergrenadier_squad_rifle_section_mp', 'ger_panzergrenadier_squad_mg_section_mp'), [(VS + 'german/soldiers/panzer_grenadier_squad/panzer_grenadier_squad_mp.rgd', None)]),
    ('german', ('panzerfusilier_rifle_section_mp', 'panzerfusilier_mg_section_mp'), [(VS + 'german/soldiers/grenadier_squad/grenadier_squad_mp.rgd', 'german'),
                                                                                    (VS + 'west_german/soldiers/panzerfusilier_squad/panzerfusilier_squad_mp.rgd', 'west_german')]),
    ('german', ('volksgrenadier_squad_rifle_section_mp', 'volksgrenadier_squad_mg_section_mp'), [(VS + 'west_german/soldiers/volksgrenadier_squad/volksgrenadier_squad_mp.rgd', None)]),
    ('german', ('ss_panzergrenadier_rifle_section_mp', 'ss_panzergrenadier_mg_section_mp'), [(VS + 'west_german/soldiers/obersoldaten/obersoldaten_squad_mp.rgd', None)]),
    ('soviet', ('sov_conscript_squad_rifle_section_mp', 'sov_conscript_squad_mg_section_mp'), [(VS + 'soviet/soldiers/conscript_squad/conscript_squad_mp.rgd', None)]),
    ('soviet', ('sov_guard_squad_rifle_section_mp', 'sov_guard_squad_mg_section_mp'), [(VS + 'soviet/soldiers/troops/guards_troops_mp.rgd', None)]),
    ('soviet', ('sov_airborne_rifle_section_mp', 'sov_airborne_mg_section_mp'), [(VS + 'soviet/soldiers/troops/guards_airbourne_mp.rgd', None)]),
    ('aef', ('aef_rifle_squad_rifle_section_mp', 'aef_rifle_squad_mg_section_mp'), [(VS + 'aef/soldiers/riflemen_squad/riflemen_squad_mp.rgd', None)]),
    ('aef', ('aef_para_squad_rifle_section_mp', 'aef_para_squad_mg_section_mp'), [(VS + 'aef/soldiers/paratrooper_squad/paratrooper_squad_mp.rgd', None)]),
    ('aef', ('aef_cavalry_rifle_section_mp', 'aef_cavalry_mg_section_mp'), [(VS + 'aef/soldiers/riflemen_squad/riflemen_cavalry_squad_mp.rgd', None)]),
    ('british', ('brit_rifle_squad_rifle_section_mp', 'brit_rifle_squad_mg_section_mp'), [(VS + 'british/soldiers/tommy_squad/tommy_squad_mp.rgd', None)]),
]
# Squad Command Post upgrade: race, post, base-game squad, soldier look (animator or None = keep), summer skin, unit name, upgrade name
ELITE = [
    ('german', 'german', VS + 'german/soldiers/grenadier_squad/grenadier_squad_mp.rgd', 'armies\\german\\soldiers\\sniper\\jeagar', 'jeagar_summer', 'Jäger Grenadiers', 'Heer Jäger Training'),
    ('west_german', 'german', VS + 'west_german/soldiers/obersoldaten/obersoldaten_squad_mp.rgd', None, 'assault_summer', 'SS Obersoldaten', 'SS Assault Training'),
    ('soviet', 'soviet', VS + 'soviet/soldiers/troops/guards_troops_mp.rgd', 'armies\\soviet\\soldiers\\recon\\recon', '', 'Guards Recon Squad', 'Guards Recon Training'),
    ('aef', 'aef', VS + 'aef/soldiers/riflemen_squad/riflemen_squad_mp.rgd', None, 'cavalry_summer', 'Veteran Riflemen', 'Veteran Rifle Training'),
    ('british', 'british', VS + 'british/soldiers/tommy_squad/tommy_squad_mp.rgd', None, 'assault_summer', 'Assault Infantry Section', 'Assault Section Training'),
]
ELITE_COST = {'manpower': 100.0, 'fuel': 40.0, 'munition': 0.0, 'time': 45.0}   # = base-game Ostheer Battle Phase 2 (first tier unlock)
_POST_PLAN = []    # (new_rel, src_rel, edits_fn)
def _renum(tab):
    for e in tab:
        if e[1] == 1 and e[0] == 0x3251a3ee: e[2] = new_action_id()
        elif e[1] in (100, 101): _renum(e[2])
def _src_rel(name):
    for root in (ATTR, VANILLA_ATTR):
        h = glob.glob(os.path.join(root, 'sbps', '**', name + '.rgd'), recursive=True)
        if h: return os.path.relpath(h[0], root).replace('\\', '/')
def _req_race(race):
    return [H('required_race'), 100, [[H('race'), 3, race], [H('$REF'), 3, 'requirements\\required_race.lua'], [H('reason'), 3, 'usage_and_display']]]
def _req_upg(name):
    return [H('required_player_upgrade'), 100, [[H('$REF'), 3, 'requirements\\required_player_upgrade.lua'], [H('max_completed'), 0, 100.0],
            [H('reason'), 3, 'usage_and_display'], [H('upgrade_name'), 3, G + name], [H('is_present'), 2, True], [H('min_completed'), 0, 1.0]]]
def _set_req(tab, reqs):
    sre = child(tab, 'squad_requirement_ext')
    new = [H('squad_requirement_ext'), 100, [[H('$REF'), 3, 'sbpextensions\\squad_requirement_ext.lua'], [H('requirement_table'), 101, reqs]]]
    if sre: sre[2] = new[2]
    else: tab.append(new)
def _copy_file(src_rel, new_rel, finalize):
    d_, base = rgd.load(os.path.join(ATTR if os.path.exists(os.path.join(ATTR, src_rel)) else VANILLA_ATTR, src_rel))
    t = copy.deepcopy(load(src_rel)) if finalize else copy.deepcopy(base)
    if new_rel in added:
        old = added[new_rel][1]; pb = child(old, 'pbgid')[2]
        acts = []
        def ga(tab):
            for e in tab:
                if e[1] == 1 and e[0] == 0x3251a3ee: acts.append(e[2])
                elif e[1] in (100, 101): ga(e[2])
        ga(old); it = iter(acts)
        def sa(tab):
            for e in tab:
                if e[1] == 1 and e[0] == 0x3251a3ee: e[2] = next(it, None) or new_action_id()
                elif e[1] in (100, 101): sa(e[2])
        sa(t)
    else:
        pb = new_id(); _renum(t)
    child(t, 'pbgid')[2] = pb
    added[new_rel] = (d_, t); return t
def _post_squads(finalize):
    if not POST_BASE_SQUADS: return
    for post, secs, bases in POST_SWAP:
        sec_rel = _src_rel(secs[0])
        sec_req = copy.deepcopy(node(load(sec_rel), 'squad_requirement_ext', 'requirement_table')[2])
        for src, race in bases:
            name = os.path.basename(src)[:-4]; new_name = 'vplus_post_' + name
            new_rel = os.path.dirname(src) + '/' + new_name + '.rgd'
            t = _copy_file(src, new_rel, finalize)
            reqs = copy.deepcopy(sec_req)
            if race:
                reqs = [e for e in reqs if rgd.name(e[0]) != 'required_race'] + [_req_race(race)]
            _set_req(t, reqs)
            if finalize: log['ai'].append([new_rel, 'copy of base-game ' + name + ' for the Squad Command Post (requirement of ' + secs[0] + (', race ' + race if race else '') + ')', '', 'added'])
        if not finalize: continue
        # Squad Command Post: the rifle-section slot gets the base-game squad(s), the MG section slot goes, AT sections stay
        pt = load(POSTS[post]); items = node(pt, 'spawner_ext', 'spawn_items')
        keep = []; done = False
        for e in items[2]:
            sq = child(e[2], 'squad')
            nm = sq[2].split(':')[-1] if sq and isinstance(sq[2], str) else ''
            if nm in secs:
                if nm == secs[0] and not done:
                    for src, race in bases:
                        ne = copy.deepcopy(e); child(ne[2], 'squad')[2] = G + 'vplus_post_' + os.path.basename(src)[:-4]; keep.append(ne)
                    done = True
                log['ai'].append([POSTS[post], 'spawn_items: ' + nm, nm, ' + '.join('vplus_post_' + os.path.basename(s)[:-4] for s, _ in bases) if nm == secs[0] else 'removed'])
                continue
            keep.append(e)
        items[2][:] = keep
def _elite(finalize):
    if not POST_ELITE: return
    for race, post, src, anim, skin, uname, gname in ELITE:
        base = os.path.basename(src)[:-4]
        # upgrade
        urel = 'upgrade/vplus/vplus_post_upgrade_%s_mp.rgd' % race
        u = _copy_file('upgrade/german/research/battle_phase_2_mp.rgd', urel, False)
        if finalize:
            ub = child(u, 'upgrade_bag')[2]
            ui = child(ub, 'ui_info')[2]
            txt = {'screen_name': gname, 'help_text': 'Unlocks the ' + uname + ' at the Squad Command Post.', 'extra_text': uname, 'brief_text': 'Unlocks the ' + uname + '.'}
            for e in ui:
                if rgd.name(e[0]) in txt: e[1] = 3; e[2] = _loc(txt[rgd.name(e[0])])
            tc = child(ub, 'time_cost')[2]; child(tc, 'time_seconds')[2] = ELITE_COST['time']
            c = child(tc, 'cost')[2]
            for k in ('manpower', 'fuel', 'munition'): child(c, k)[2] = ELITE_COST[k]
            child(ub, 'requirements')[2][:] = [_req_race(race)]
            child(ub, 'actions')[2][:] = []
            child(ub, 'ui_position')[2] = 2
            log['ai'].append([urel, 'new upgrade %s (%s): %d MP, %d fuel, %d s' % (gname, race, ELITE_COST['manpower'], ELITE_COST['fuel'], ELITE_COST['time']), '', 'added'])
        # soldier + squad
        st = load(src) if finalize else rgd.load(os.path.join(VANILLA_ATTR, src))[1]
        ty = None
        for e in node(st, 'squad_loadout_ext', 'unit_list')[2]:
            x = child(e[2], 'type') if e[1] in (100, 101) else None
            if x and x[2]: ty = x[2].split(':')[-1]; break
        erel = None
        for root in (ATTR, VANILLA_ATTR):
            h = glob.glob(os.path.join(root, 'ebps', '**', ty + '.rgd'), recursive=True)
            if h: erel = os.path.relpath(h[0], root).replace('\\', '/'); break
        new_e = 'vplus_elite_' + ty; new_erel = os.path.dirname(erel) + '/' + new_e + '.rgd'
        et = _copy_file(erel, new_erel, finalize)
        if anim:
            a = node(et, 'entity_blueprint_ext', 'animator'); a[2] = anim
        ui = child(et, 'ui_ext')
        sk = next((e for e in ui[2] if e[0] == 0xd1a71bee), None)
        if sk is None: sk = [0xd1a71bee, 3, '']; ui[2].append(sk)
        sk[2] = skin
        new_s = 'vplus_elite_' + base; new_srel = os.path.dirname(src) + '/' + new_s + '.rgd'
        t = _copy_file(src, new_srel, finalize)
        def swap(tab):
            for e in tab:
                if e[1] == 3 and isinstance(e[2], str) and e[2].split(':')[-1] == ty and rgd.name(e[0]) == 'type': e[2] = G + new_e
                elif e[1] in (100, 101): swap(e[2])
        swap(node(t, 'squad_loadout_ext')[2])
        _set_req(t, [_req_upg('vplus_post_upgrade_%s_mp' % race), _req_race(race)])
        if finalize:
            info = node(t, 'squad_ui_ext', 'race_list')
            def setname(tab):
                for e in tab:
                    if e[1] in (100, 101): setname(e[2])
                    elif rgd.name(e[0]) == 'screen_name': e[1] = 3; e[2] = _loc(uname)
            setname(info[2])
            log['ai'].append([new_erel, 'soldier look: animator %s, skin_summer %s (copy of %s)' % (anim or 'unchanged', skin or 'none', ty), '', 'added'])
            log['ai'].append([new_srel, 'new squad %s (copy of base-game %s, needs upgrade vplus_post_upgrade_%s_mp)' % (uname, base, race), '', 'added'])
            pt = load(POSTS[post]); ue = node(pt, 'upgrade_ext')
            su = child(ue[2], 'standard_upgrades')
            if not su: su = [H('standard_upgrades'), 101, []]; ue[2].append(su)
            su[2].append([H('upgrade'), 3, G + 'vplus_post_upgrade_%s_mp' % race])
            items = node(pt, 'spawner_ext', 'spawn_items')
            ne = copy.deepcopy(items[2][0]); child(ne[2], 'squad')[2] = G + new_s; child(ne[2], 'ui_position')[2] = 34
            items[2].append(ne)
            log['ai'].append([POSTS[post], 'upgrade_ext + spawn_items: %s upgrade and %s (slot 34)' % (gname, uname), '', 'added'])
def post_seed():
    """1.3.48 first step: base-game squad copies are registered so the files they use are pulled into the pack and get every V+ change."""
    _post_squads(False); _elite(False); v141_seed(); command_king_tiger_seed()
def post_finalize():
    """1.3.48 last step: Squad Command Post sells the base-game squads instead of the Kriegspiel rifle/MG sections (AT sections and
    every other squad stay), and gets one paid upgrade per faction that unlocks one new squad with its own look."""
    _post_squads(True); _elite(True)

# ---------------- 1.3.54: artillery range x5, infantry support gun barrage range x1.5 ----------------
ARTY_RANGE = float(os.environ.get('VPLUS_ARTY_RANGE', '5'))
IG_RANGE = float(os.environ.get('VPLUS_IG_BARRAGE_RANGE', '1.5'))
ARTY_SKIP = re.compile(r'offmap|stuka_(250|50|plane)|il2|il_2|hawker|typhoon|p47|plane|crew_grenades|_direct|disabled|dummy|no_?fire|sturmtiger|officer_smoke|_dot_')
def artillery_ranges():
    """Artillery (howitzers, field guns firing barrages, rocket artillery, artillery SPGs): weapon max range and barrage-ability range x5.
    Infantry support gun: its barrage weapons and barrage abilities x1.5 (direct fire unchanged). Mortars, off-map strikes, aircraft and
    minimum ranges unchanged. Damage, scatter and reload unchanged."""
    for rel in all_used_weapons():
        if not re.search(r'/(heavy_artillery|light_artillery)/', rel): continue
        b = os.path.basename(rel)[:-4]
        ig = b.startswith('le_ig_18')
        if ARTY_SKIP.search(b) or (ig and '_direct' in b): continue
        f = IG_RANGE if ig else ARTY_RANGE
        if f == 1.0: continue
        mx = node(load(rel), 'weapon_bag', 'range', 'max')
        if not mx or mx[1] != 0 or mx[2] <= 15.0: continue
        old = mx[2]; mx[2] = r4(old * f); log['ai'].append([rel, 'weapon_bag/range/max (%s x%g)' % ('infantry support gun barrage' if ig else 'artillery', f), old, mx[2]])
    for rel0 in sorted(glob.glob(os.path.join(ATTR, 'abilities', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(rel0, ATTR).replace('\\', '/'); b = os.path.basename(rel)[:-4]
        ig = b.startswith('le_ig_18')
        if not (ig or '/artillery_barrage_ability/' in rel): continue
        f = IG_RANGE if ig else ARTY_RANGE
        if f == 1.0: continue
        rg = node(load(rel), 'ability_bag', 'range')
        if not rg or rg[1] != 0 or rg[2] <= 0: continue
        old = rg[2]; rg[2] = r4(old * f); log['ai'].append([rel, 'ability_bag/range (%s x%g)' % ('infantry support gun barrage' if ig else 'artillery barrage', f), old, rg[2]])

def _vanilla_copy(src_name, folder, new_name):
    h = glob.glob(os.path.join(VANILLA_ATTR, folder, '**', src_name + '.rgd'), recursive=True)
    if not h: return None, None
    src_rel = os.path.relpath(h[0], VANILLA_ATTR).replace('\\', '/')
    new_rel = os.path.dirname(src_rel) + '/' + new_name + '.rgd'
    if new_rel in added: return new_rel, added[new_rel][1]
    d_, t = rgd.load(h[0])
    child(t, 'pbgid')[2] = new_id(); _renum(t); added[new_rel] = (d_, t)
    return new_rel, t

# ---------------- 1.4.1: base-game infantry in Tech 1, officers and trucks in HQ ----------------
V141 = os.environ.get('VPLUS_141', '1') == '1'
V141_HP = float(os.environ.get('VPLUS_141_HP', '30'))   # the V+ soldier health; the copied base-game squads mix 30 and 80
GH = 'ebps/races/german/buildings/base_building/hq/german_hq_mp.rgd'
SH = 'ebps/races/soviet/buildings/base_building/hq/hq_mp.rgd'
BH = 'ebps/races/british/buildings/base_building/british_hq/british_hq_truck_mp.rgd'
# building -> [(race or None, [(slot, base-game squad, kind)])]; kind: 'inf' (80 health), 'truck', 'freetruck' (gets a manpower cost)
V141_PLAN = {
    POSTS['german']: [
        ('german', [(11, 'grenadier_squad_mp', 'inf'), (12, 'panzer_grenadier_squad_mp', 'inf'), (13, 'ostruppen_squad_mp', 'inf'),
                    (14, 'ostruppen_squad_reserves_mp', 'inf'), (21, 'sniper_squad_mp', 'inf'), (22, 'stormtrooper_squad_mp', 'inf'),
                    (23, 'assault_grenadier_squad_mp', 'inf'), (24, 'urban_assault_panzer_grenadier_squad_mp', 'inf'),
                    (31, 'assault_officer_squad_luftwaffe_variant_mp', 'inf')]),
        ('west_german', [(11, 'volksgrenadier_squad_mp', 'inf'), (12, 'panzerfusilier_squad_mp', 'inf'), (13, 'obersoldaten_squad_mp', 'inf'),
                         (14, 'fallschirmjager_squad_mp', 'inf'), (21, 'jaeger_light_infantry_recon_squad_mp', 'inf')])],
    POSTS['soviet']: [
        ('soviet', [(11, 'conscript_squad_mp', 'inf'), (12, 'penal_battalion_mp', 'inf'), (13, 'sniper_team_mp', 'inf'), (14, 'guards_troops_mp', 'inf'),
                    (21, 'guards_troops_assault_mp', 'inf'), (22, 'guards_airbourne_mp', 'inf'), (23, 'shock_troops_mp', 'inf'),
                    (24, 'partisans_lmg_mp', 'inf'), (31, 'partisans_rifle_mp', 'inf'), (32, 'partisans_panzerschreck_mp', 'inf'),
                    (34, 'm11_ania_sniper_squad', 'inf')])],
    POSTS['aef']: [
        ('aef', [(11, 'rear_echelon_squad_mp', 'inf'), (12, 'opel_blitz_supply_squad', 'keep'), (13, 'lieutenant_squad_mp', 'inf'),
                 (14, 'captain_squad_mp', 'inf'), (21, 'major_squad_mp', 'inf'), (22, 'riflemen_squad_mp', 'inf'), (23, 'paratrooper_squad_mp', 'inf'),
                 (24, 'ranger_squad_mp', 'inf'), (31, 'pathfinder_squad_mp', 'inf'), (32, 'riflemen_cavalry_squad_mp', 'inf'),
                 (34, 'dodge_wc51_squad_mp', 'truck'), (23, 'dodge_wc51_ambulance_squad_mp', 'truck'),   # 1.4.8: ambulance
                 # 1.4.8: more infantry for the Infantry Command (slots are set in rally_infantry_146)
                 (24, 'pathfinder_squad_recon_mp', 'inf'), (24, 'assault_engineer_squad_mp', 'inf'), (24, 'usf_medic_squad_mp', 'inf'),
                 (24, 'paratrooper_squad_support_mp', 'inf'), (24, 'vehicle_crew_squad_mp', 'inf'), (24, 'm20_assault_engy_antitank_squad_mp', 'inf')])],
    POSTS['british']: [
        ('british', [(11, 'tommy_squad_mp', 'inf'), (12, 'tommy_squad_assault_mp', 'inf'), (13, 'tommy_squad_tank_hunter_mp', 'inf'),
                     (14, 'tommy_squad_raid_mp', 'inf'), (21, 'commando_squad_mp', 'inf'), (33, 'sniper_british_squad_mp', 'inf'),
                     (34, 'infiltration_commando_squad_mp', 'inf')])],
    GH: [(None, [(22, 'sws_halftrack_squad_mp', 'truck'), (23, 'opel_blitz_squad_mp', 'truck'), (24, 'opel_blitz_squad', 'freetruck')]),
         ('german', [(31, 'officer_squad_mp', 'inf'), (32, 'assault_officer_squad_mp', 'inf'), (34, 'jaeger_officer_squad_mp', 'inf')]),
         ('west_german', [(31, 'terror_officer_squad_mp', 'inf')])],
    SH: [('soviet', [(22, 'commissar_commander_squad_mp', 'inf'), (23, 'm11_isakovich_squad', 'inf'), (24, 'zis_6_supply_truck_mp', 'truck'),
                     (31, 'us6_truck_squad', 'freetruck')])],
    BH: [('british', [(21, 'air_support_officer_squad_mp', 'inf'), (22, 'universal_carrier_resupply', 'truck'),
                      (23, 'm3_halftrack_squad__resupply_mp', 'truck')])],
}
V141_KEEP_IN_POST = {POSTS['british']: {'british_machine_gun_squad_mp', 'british_m2hb_squad_mp', 'brit_2_inch_mortar_team_mp',
                                        'brit_3_inch_mortar_team_mp', 'brit_4.2_inch_mortar_team_mp'},
                     POSTS['aef']: {'aef_hero_audiemurphy_mp'}}
V141_FREE_COST = 200.0   # manpower for trucks that cost nothing in the game files (campaign Opel Blitz)
V141_POSTS = os.environ.get('VPLUS_141_POSTS', '1') == '1'   # 0: Tech 1 buildings keep their 1.3.46 unit list (construction test)
def _v141_name(n): return 'vplus141_' + n
def v141_seed():
    """Registers the base-game squad copies first, so every file they use is pulled into the pack and gets the V+ changes."""
    if not V141: return
    for brel, groups in V141_PLAN.items():
        if not V141_POSTS and brel in POSTS.values(): continue
        for race, items in groups:
            for slot, n, kind in items:
                if kind == 'keep': continue
                r, t = _vanilla_copy(n, 'sbps', _v141_name(n))
                if r is None: raise SystemExit('1.4.1: base-game squad not found: ' + n)
def _v141_entity(base, edit, tag):
    """Copy of entity <base> (current V+ state) with edit() applied; one copy per base and tag."""
    src = None
    for root in (ATTR, VANILLA_ATTR):
        h = glob.glob(os.path.join(root, 'ebps', '**', base + '.rgd'), recursive=True)
        if h: src = os.path.relpath(h[0], root).replace('\\\\', '/'); break
    new_name = 'vplus141_%s_%s' % (tag, base)
    new_rel = os.path.dirname(src) + '/' + new_name + '.rgd'
    if new_rel not in added:
        t = _copy_file(src, new_rel, True); edit(t)
    return new_name
def v141_finalize():
    """Tech 1 (Squad Command Post) sells base-game infantry, one list per faction (OKW only OKW soldiers, Ostheer only Ostheer soldiers,
    by race requirement), with no commander or doctrine unlock. Every soldier of these squads has 80 health. The HQ gets the officers
    and every truck / transport of the faction (hidden campaign ones included). Building layout, tech and the other buildings unchanged."""
    if not V141: return
    for brel, groups in V141_PLAN.items():
        if not V141_POSTS and brel in POSTS.values(): continue
        bt = load(brel); items = node(bt, 'spawner_ext', 'spawn_items')
        tmpl = copy.deepcopy(items[2][0])
        if brel in POSTS.values():
            keep = V141_KEEP_IN_POST.get(brel, set())
            old = [e for e in items[2] if (child(e[2], 'squad')[2] or '').split(':')[-1] not in keep]
            items[2][:] = [e for e in items[2] if (child(e[2], 'squad')[2] or '').split(':')[-1] in keep]
            for e in old: log['ai'].append([brel, 'spawn_items: %s' % (child(e[2], 'squad')[2] or '').split(':')[-1], 'V+ squad', 'removed (1.4.1)'])
        for race, its in groups:
            for slot, n, kind in its:
                if kind == 'keep':
                    sq = n
                else:
                    rel, t = _vanilla_copy(n, 'sbps', _v141_name(n)); sq = G + _v141_name(n)
                    _set_req(t, [_req_race(race)] if race else [])
                    if kind in ('inf', 'freetruck'):
                        ul = node(t, 'squad_loadout_ext', 'unit_list')
                        for ue in ul[2]:
                            ty = child(ue[2], 'type') if ue[1] in (100, 101) else None
                            if not ty or not isinstance(ty[2], str) or not ty[2]: continue
                            base = ty[2].split(':')[-1]
                            et = load_any_ebps(base)
                            if kind == 'inf':
                                hp = node(et, 'health_ext', 'hitpoints')
                                if hp and hp[2] != V141_HP:
                                    def ed(x, b=base):
                                        node(x, 'health_ext', 'hitpoints')[2] = V141_HP
                                    ty[2] = G + _v141_entity(base, ed, 'hp80')
                                    log['ai'].append([rel, '%s health (1.4.1 same health for every soldier)' % base, hp[2], V141_HP])
                            else:
                                mp = node(et, 'cost_ext', 'time_cost', 'cost', 'manpower')
                                if mp and mp[2] == 0.0:
                                    def ed(x):
                                        node(x, 'cost_ext', 'time_cost', 'cost', 'manpower')[2] = V141_FREE_COST
                                    ty[2] = G + _v141_entity(base, ed, 'cost')
                                    log['ai'].append([rel, '%s manpower cost (free in the game files)' % base, 0.0, V141_FREE_COST])
                    log['ai'].append([rel, 'requirements: %s only, no commander / doctrine unlock' % (race or 'Ostheer and OKW'), '', 'set'])
                ne = copy.deepcopy(tmpl); child(ne[2], 'squad')[2] = sq; child(ne[2], 'ui_position')[2] = slot
                items[2].append(ne)
                log['ai'].append([brel, 'spawn_items: %s %s (slot %d)' % (n, '(%s)' % race if race else '', slot), '', 'added (1.4.1)'])
def load_any_ebps(base):
    for root in (ATTR, VANILLA_ATTR):
        h = glob.glob(os.path.join(root, 'ebps', '**', base + '.rgd'), recursive=True)
        if h: return load(os.path.relpath(h[0], root).replace('\\\\', '/'))
    raise SystemExit('1.4.1: entity not found: ' + base)

# ---------------- 1.4.2 ----------------
ARTY_BARREL = os.environ.get('VPLUS_ARTY_BARREL_RAISE', '1') == '1'
def arty_barrel_raise():
    """Artillery and infantry support gun barrage weapons fired as soon as the barrel was within 20 degrees of the target, and the
    barrel turned up at half the base-game speed, so the gun went straight from setup to firing with no visible elevation. The
    base-game fire cone and vertical turning speed come back, so the barrel lifts to the firing angle before each shot.
    Range, damage, reload and setup unchanged."""
    if not ARTY_BARREL: return
    for rel in all_used_weapons():
        if not re.search(r'/(heavy_artillery|light_artillery)/', rel): continue
        b = os.path.basename(rel)[:-4]
        if RESTORE and not b.startswith('le_ig_18'): continue   # artillery: the original values (see howitzers_restore)
        if ARTY_SKIP.search(b) or '_direct' in b: continue
        vf = os.path.join(VANILLA_ATTR, rel)
        if not os.path.exists(vf): continue
        vt = rgd.load(vf)[1]; t = load(rel)
        for path in (('weapon_bag', 'tracking', 'fire_cone_angle'), ('weapon_bag', 'tracking', 'normal', 'speed_vertical')):
            a = node(t, *path); v = node(vt, *path)
            if not (a and v): continue
            tighter = v[2] < a[2] if path[-1] == 'fire_cone_angle' else v[2] > a[2]   # only towards a visible lift
            if tighter:
                log['ai'].append([rel, '/'.join(path) + ' (barrel lifts before firing)', a[2], v[2]]); a[2] = v[2]
BG_MEDICS = os.environ.get('VPLUS_BG_HQ_MEDICS', '1') == '1'
def bg_hq_medics():
    """OKW Battlegroup Headquarters (heavy_armor_support_mp): the base-game medic upgrade (medic_healing_mp, 50 manpower 10 fuel)
    comes back. Once researched, medics come out of the building and heal wounded infantry near it (not in combat, not retreating),
    with the base-game medic station settings for each faction."""
    if not BG_MEDICS: return
    rel = 'ebps/races/west_german/buildings/base_building/heavy_armor_support_mp.rgd'
    t = load(rel); vt = rgd.load(os.path.join(VANILLA_ATTR, rel))[1]
    vrs = copy.deepcopy(child(vt, 'repair_station_ext')); _renum(vrs[2])
    rs = child(t, 'repair_station_ext')
    if rs: rs[2] = vrs[2]
    else: t.append(vrs)
    su = node(t, 'upgrade_ext', 'standard_upgrades')
    if not any(e[2] == 'medic_healing_mp' for e in su[2]):
        su[2].append([H('upgrade'), 3, 'medic_healing_mp'])
    log['ai'].append([rel, 'repair_station_ext (base-game medic station) + upgrade medic_healing_mp', 'none', 'added'])

# ---------------- 1.4.3 ----------------
# barrage weapon prefix -> the gun's own weapon, whose animation variables move the barrel
ARTY_ANIM_SRC = [('howitzer_105mm_', 'howitzer_105mm_gun_mp'), ('152mm_m-30_', '152mm_m-30_mp'), ('203mm_b-4_', '203mm_b-4_mp'),
                 ('m7b1_priest_', 'm7b1_priest_m2a1_105mm_mp'), ('sexton_spg_25_pounder_', 'sexton_spg_25_pounder_mp'),
                 ('pack_howitzer_75mm_', 'pack_howitzer_75mm_he_direct_mp'), ('panzerwerfer_', 'panzerwerfer_rockets_mp')]
ARTY_ANIM = os.environ.get('VPLUS_ARTY_BARREL_ANIM', '1') == '1'
def arty_barrel_anim():
    """Barrage weapons of the artillery pieces had no barrel animation variables (anim_table/track_vertical empty, also in the base
    game), so the barrel stayed level while the gun turned and jumped up in the firing animation. They get the variables of the gun's
    own weapon, so the barrel is lifted to the firing angle before the shot, at the gun's own lifting speed. Range, damage, reload,
    setup and the infantry support gun unchanged."""
    if not ARTY_ANIM or RESTORE: return
    found = {}
    for rel in all_used_weapons():
        found[os.path.basename(rel)[:-4]] = rel
    for rel in all_used_weapons():
        if not re.search(r'/(heavy_artillery|light_artillery)/', rel): continue
        b = os.path.basename(rel)[:-4]
        if ARTY_SKIP.search(b) or '_direct' in b or b.startswith('le_ig_18'): continue
        src = next((m for pre, m in ARTY_ANIM_SRC if b.startswith(pre)), None)
        if not src or src == b or src not in found: continue
        t = load(rel); st = load(found[src])
        for k in ('track_vertical', 'track_vertical_speed', 'track_horizontal', 'track_horizontal_speed'):
            a = node(t, 'weapon_bag', 'anim_table', k); v = node(st, 'weapon_bag', 'anim_table', k)
            if a and v and not a[2] and v[2]:
                log['ai'].append([rel, 'weapon_bag/anim_table/%s (barrel moves before the shot, from %s)' % (k, src), '', v[2]]); a[2] = v[2]
        a = node(t, 'weapon_bag', 'tracking', 'normal', 'speed_vertical'); v = node(st, 'weapon_bag', 'tracking', 'normal', 'speed_vertical')
        if a and v and a[2] < v[2] and v[2] < 1000:
            log['ai'].append([rel, 'weapon_bag/tracking/normal/speed_vertical (gun lifting speed, from %s)' % src, a[2], v[2]]); a[2] = v[2]
STURMPIO = os.environ.get('VPLUS_STURMPIONEERS', '1') == '1'
def sturmpioneers_both():
    """Sturmpioneers in the Field Headquarters for Ostheer and OKW (slot 21, where the V+ squad sat behind the Static War doctrine):
    a copy of the V+ Sturmpioneer squad with no doctrine or battle-phase lock."""
    if not STURMPIO: return
    hq = 'ebps/races/german/buildings/base_building/hq/german_hq_mp.rgd'
    src = _src_rel('assault_pioneer_squad_mp'); new_rel = os.path.dirname(src) + '/vplus_sturmpioneer_squad_mp.rgd'
    t = _copy_file(src, new_rel, True); _set_req(t, [])
    for e in node(load(hq), 'spawner_ext', 'spawn_items')[2]:
        sq = child(e[2], 'squad')
        if sq[2] and sq[2].split(':')[-1] == 'assault_pioneer_squad_mp':
            sq[2] = G + 'vplus_sturmpioneer_squad_mp'
            log['ai'].append([hq, 'spawn_items: Sturmpioneers for Ostheer and OKW (no doctrine lock)', 'assault_pioneer_squad_mp', 'vplus_sturmpioneer_squad_mp'])
WIRE_OLD = {'barbed_wire_fence_mp', 'barbed_wire_fence_cmd__construction__mp', 'barbed_wire_fence__construction__mp', 'aef_barbed_wire_fence__construction__mp',
            'british_barbed_wire_fence_cmd__construction__mp', 'barbed_wire_fence_volk__construction__mp'}
WIRE_NEW = 'reinforced_barbed_wire_fence_mp'
FORT_WIRE = os.environ.get('VPLUS_FORTIFIED_WIRE', '1') == '1'
def fortified_wire():
    """Every squad that builds barbed wire fences builds the fortified (reinforced) barbed wire fence instead. Wire fields unchanged."""
    if not FORT_WIRE: return
    rels = set(r for _, r in races_files('sbps')) | set(r for r in added if r.startswith('sbps/'))
    for rel in sorted(rels):
        t = added[rel][1] if rel in added else load(rel)
        cg = node(t, 'squad_engineer_ext', 'construction_groups')
        if not cg: continue
        def walk_(tab):
            for e in tab:
                if e[1] in (100, 101): walk_(e[2])
                elif rgd.name(e[0]) == 'ebp' and isinstance(e[2], str) and e[2].split(':')[-1] in WIRE_OLD:
                    log['ai'].append([rel, 'construction item (fortified barbed wire)', e[2].split(':')[-1], WIRE_NEW]); e[2] = WIRE_NEW
        walk_(cg[2])

# ---------------- 1.4.4 ----------------
ARTY_GUNS = ('german_field_artillery/howitzer_105mm_le_fh18_mp', 'german_field_artillery/okw_howitzer_105mm_le_fh18_mp',
             'soviet_field_artillery/m1937_152mm_ml_20_artillery_mp', 'soviet_field_artillery/m1931_203mm_b-4_howitzer_artillery_mp',
             'soviet_field_artillery/m1931_203mm_b-4_howitzer_artillery_commander_mp', 'field_artillery/m1_75mm_pack_howitzer_mp',
             'emplacements/brit_25_pounder_howitzer_mp', 'howitzer_25_pounder/brit_25_pounder_howitzer_temp_mp')
PAK43_TURN = (10.0, 2.5, 5.0)   # V+ Pak 43: carriage rotation, barrel traverse, barrel lift (degrees per second)
ARTY_HEAVY = os.environ.get('VPLUS_ARTY_HEAVY_TURN', '1') == '1'
def arty_heavy_turn():
    """Towed artillery (LeFH 18 Ostheer and OKW, ML-20, B-4, pack howitzer, 25-pounder) turns and lifts its barrel as slowly as the
    V+ Pak 43: carriage rotation at most 10, barrel traverse at most 2.5, barrel lift at most 5 degrees per second. Values that were
    already slower stay. Range, damage, reload, setup and the infantry support gun unchanged."""
    if not ARTY_HEAVY: return
    rot, hor, ver = PAK43_TURN
    for f, rel in races_files('ebps'):
        if not any(rel.endswith(g + '.rgd') for g in ARTY_GUNS): continue
        t = load(rel)
        r = node(t, 'moving_ext', 'rotation_rate')
        if r and r[1] == 0 and r[2] > rot: log['ai'].append([rel, 'moving_ext/rotation_rate (heavy like the Pak 43)', r[2], rot]); r[2] = rot
        hp = node(t, 'combat_ext', 'hardpoints'); ws = set()
        def wf(tab):
            for e in tab:
                if e[1] in (100, 101): wf(e[2])
                elif rgd.name(e[0]) == 'weapon' and isinstance(e[2], str) and e[2]: ws.add(e[2].split(':')[-1])
        if hp: wf(hp[2])
        for w in sorted(ws):
            if w.startswith('le_ig_18'): continue
            wrel = None
            for root in (ATTR, VANILLA_ATTR):
                h = glob.glob(os.path.join(root, 'weapon', '**', w + '.rgd'), recursive=True)
                if h: wrel = os.path.relpath(h[0], root).replace('\\', '/'); break
            if not wrel: continue
            wt = load(wrel)
            for k, v in (('speed_horizontal', hor), ('speed_vertical', ver)):
                e = node(wt, 'weapon_bag', 'tracking', 'normal', k)
                if e and e[1] == 0 and e[2] > v: log['ai'].append([wrel, 'weapon_bag/tracking/normal/%s (heavy like the Pak 43)' % k, e[2], v]); e[2] = v
ARTY_SALVO = int(os.environ.get('VPLUS_ARTY_SALVO', '11'))
ARTY_SALVO_ABIL = ('howitzer_105mm_', 'ml_20_152mm_', 'b4_203mm_', 'm7b1_priest_', 'sexton_spg_25_', 'pack_howitzer_')
def arty_salvo():
    """Artillery barrage abilities that fire fewer than 11 shells (the 3-shell precise / victor target barrages) fire 11.
    Barrages that already fire 12 or more, smoke, rockets, mortars and the infantry support gun unchanged."""
    if not ARTY_SALVO: return
    for f in sorted(glob.glob(os.path.join(ATTR, 'abilities', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); b = os.path.basename(rel)[:-4]
        if not b.startswith(ARTY_SALVO_ABIL) or 'smoke' in b: continue
        aa = node(load(rel), 'ability_bag', 'action_list', 'start_target_actions', 'artillery_attack')
        ns = child(aa[2], 'num_salvo') if aa else None
        if ns and ns[2] < ARTY_SALVO: log['ai'].append([rel, 'artillery_attack/num_salvo (barrage 11 shells)', ns[2], float(ARTY_SALVO)]); ns[2] = float(ARTY_SALVO)
KT_CMD = os.environ.get('VPLUS_COMMAND_KING_TIGER', '1') == '1'
def command_king_tiger_seed():
    """Command King Tiger (base-game squad) in the Tech 4 building (schweres Kriegswerk) for Ostheer and OKW, slot 34.
    Added at the start of the build so the tank gets every V+ tank change."""
    if not KT_CMD: return
    rel = 'ebps/races/german/buildings/base_building/schweres_kriegswerk_mp.rgd'
    items = node(load(rel), 'spawner_ext', 'spawn_items')
    if any((child(e[2], 'squad')[2] or '').endswith('command_king_tiger_squad_mp') for e in items[2]): return
    ne = copy.deepcopy(items[2][0]); child(ne[2], 'squad')[2] = 'command_king_tiger_squad_mp'; child(ne[2], 'ui_position')[2] = 34
    items[2].append(ne); log['ai'].append([rel, 'spawn_items: command_king_tiger_squad_mp (slot 34, Ostheer and OKW)', '', 'added'])
ALLIED_ZIS = os.environ.get('VPLUS_ALLIED_ZIS', '1') == '1'
ALLIED_ZIS_PLAN = [   # building, slot of the ZiS-6 supply truck (replaces the GMC 2.5 Ton), building + slot of the ZiS-6 4-Ton transport
    ('ebps/races/aef/buildings/base_building/rifle_command_mp.rgd', 'ebps/races/aef/buildings/base_building/armored_rifle_command_mp.rgd', 31),
    ('ebps/races/british/buildings/base_building/british_hq/british_hq_truck_mp.rgd', 'ebps/races/british/buildings/base_building/british_hq/british_hq_truck_mp.rgd', 24)]
def allied_zis_trucks():
    """USF and British built the GMC 2.5 Ton truck (the Opel Blitz supply truck with an Allied name), which is a German truck.
    It is replaced by the Soviet ZiS-6 supply truck in the same slot, and the Soviet ZiS-6 4-Ton transport truck is added
    (British HQ slot 24; USF base is full, so the USF one goes in the vehicle building, slot 31). Soviets already have both."""
    if not ALLIED_ZIS: return
    sup = 'vplus141_zis_6_supply_truck_mp'
    rel_s, t_s = _vanilla_copy('zis_6_supply_truck_mp', 'sbps', sup)
    _set_req(t_s, [])   # was Soviet-only; every building that lists it belongs to one faction
    log['ai'].append([rel_s, 'requirements: any faction (USF / British / Soviet buildings)', 'soviet', 'none'])
    for brel, trel, slot in ALLIED_ZIS_PLAN:
        items = node(load(brel), 'spawner_ext', 'spawn_items')
        hit = [e for e in items[2] if (child(e[2], 'squad')[2] or '').split(':')[-1] == 'opel_blitz_supply_squad']
        if not hit: raise SystemExit('allied ZiS: GMC truck not found in ' + brel)
        for e in hit:
            child(e[2], 'squad')[2] = G + sup
            log['ai'].append([brel, 'spawn_items: GMC 2.5 Ton truck', 'opel_blitz_supply_squad', 'ZiS-6 supply truck'])
        titems = node(load(trel), 'spawner_ext', 'spawn_items')
        if any(child(e[2], 'ui_position')[2] == slot for e in titems[2]): raise SystemExit('allied ZiS: slot %d taken in %s' % (slot, trel))
        ne = copy.deepcopy(titems[2][0]); child(ne[2], 'squad')[2] = 'zis_6_transport_truck_mp'; child(ne[2], 'ui_position')[2] = slot
        titems[2].append(ne); log['ai'].append([trel, 'spawn_items: ZiS-6 4-Ton truck (slot %d)' % slot, '', 'added'])
# ---------------- 1.4.6 ----------------
V146 = os.environ.get('VPLUS_146', '1') == '1'
def _ebps_rel(name):
    for root in (ATTR, VANILLA_ATTR):
        h = glob.glob(os.path.join(root, 'ebps', '**', name + '.rgd'), recursive=True)
        if h: return os.path.relpath(h[0], root).replace('\\', '/')
    raise SystemExit('1.4.6: entity not found: ' + name)
TRUCK_HP = 160.0
def trucks_146():
    """ZiS-6 supply truck: top speed = the ZiS-6 4-Ton truck's (7.7). ZiS-6 4-Ton truck: 25% slower. Both 160 health (the 4-Ton had 46).
    Acceleration and braking follow the speed change. Both builds."""
    if not V146: return
    tr = _ebps_rel('zis_6_transport_mp'); su = _ebps_rel('zis_6_supply_truck_mp')
    target = {su: node(load(tr), 'moving_ext', 'speed_max')[2], tr: node(load(tr), 'moving_ext', 'speed_max')[2] * 0.75}
    for rel, spd in target.items():
        for t in [load(rel)] + ([INFANTRY_OVERLAY[rel][1]] if rel in INFANTRY_OVERLAY else []):
            sp = node(t, 'moving_ext', 'speed_max'); f = spd / sp[2]
            for k in ('speed_max', 'acceleration', 'deceleration'):
                e = node(t, 'moving_ext', k)
                if e and e[1] == 0 and e[2] > 0: nv = r4(e[2] * f); log['ai'].append([rel, 'moving_ext/%s (1.4.6 truck speed)' % k, e[2], nv]); e[2] = nv
            hp = node(t, 'health_ext', 'hitpoints'); log['ai'].append([rel, 'health_ext/hitpoints (1.4.6)', hp[2], TRUCK_HP]); hp[2] = TRUCK_HP
GARRISON_CLEAR = re.compile(r'grenade|satchel|demolition|molotov|flame|incendiary|bundled|cocktail|explosive_charge')
def garrison_green():
    """Soldiers in a house: for every weapon, damage and accuracy against garrisoned soldiers are no worse than the same weapon
    against green cover, so a house is green cover on all sides. Flamethrowers, grenades, satchels and other house-clearing weapons
    (more than 1x against garrisons) keep their bonus. Suppression unchanged."""
    if not V146: return
    for rel in all_used_weapons():
        if '/flame_throwers/' in rel or GARRISON_CLEAR.search(os.path.basename(rel)): continue
        for t in [load(rel)] + ([INFANTRY_OVERLAY[rel][1]] if rel in INFANTRY_OVERLAY else []):
            gd = node(t, 'weapon_bag', 'cover_table', 'tp_garrison_cover', 'damage_multiplier')
            if not gd or gd[2] > 1.0: continue
            for m in ('damage_multiplier', 'accuracy_multiplier'):
                g = node(t, 'weapon_bag', 'cover_table', 'tp_garrison_cover', m); h = node(t, 'weapon_bag', 'cover_table', 'tp_heavy', m)
                if g and h and g[2] > h[2]:
                    log['ai'].append([rel, 'cover_table/tp_garrison_cover/%s (= green cover, 1.4.6)' % m, g[2], h[2]]); g[2] = h[2]
RALLY_REL = 'ebps/races/aef/buildings/defensive_structures/rally_point_mp.rgd'   # 1.4.7: the Rally Point engineers build (antenna mast with crates)
USF_INF = ('riflemen_squad_mp', 'paratrooper_squad_mp', 'ranger_squad_mp', 'pathfinder_squad_mp', 'riflemen_cavalry_squad_mp',
           'pathfinder_squad_recon_mp', 'assault_engineer_squad_mp', 'usf_medic_squad_mp', 'paratrooper_squad_support_mp', 'vehicle_crew_squad_mp', 'm20_assault_engy_antitank_squad_mp')
USF_INF_BLD = 'vplus_infantry_command_mp'
def _rally_look(t, rel):
    """Model, bones/markers and portrait of the base-game Rally Point; what the building does is unchanged."""
    rp = rgd.load(os.path.join(ATTR, RALLY_REL))[1]
    for ext in ('entity_blueprint_ext', 'marker_ext'):
        src = child(rp, ext); cur = child(t, ext)
        if src is None:   # the Rally Point model has no markers: drop the old building's (they point at its bones)
            if cur is not None: t.remove(cur)
            continue
        new = copy.deepcopy(src); _renum(new[2])
        if cur: cur[2] = new[2]
        else: t.append(new)
    ui = child(t, 'ui_ext'); rui = child(rp, 'ui_ext')
    for k in ('portrait_icon_summer', 'portrait_icon_winter'):
        a = child(ui[2], k); b = child(rui[2], k)
        if a and b: a[2] = b[2]
    acts = node(t, 'action_apply_ext', 'actions')
    if acts: acts[2][:] = [e for e in acts[2] if rgd.name(e[0]) != 'apply_deformation_action']   # old building's ground print
    log['ai'].append([rel, 'look: Rally Point model (usf_pathfinder_beacon), markers and portrait (1.4.7)', '', 'set'])
def _strip_spawn(rel, keep_fn):
    items = node(load(rel), 'spawner_ext', 'spawn_items'); out = []
    for e in items[2]:
        n = (child(e[2], 'squad')[2] or '').split(':')[-1]
        if keep_fn(n): out.append(e)
        else: log['ai'].append([rel, 'spawn_items: ' + n, n, 'removed (1.4.6)'])
    items[2][:] = out
def rally_infantry_146():
    """Fair start: no faction trains infantry from minute one.
    USF: new building (Rally Point look) built by Rear Echelons sells the USF infantry; the starting base keeps Rear Echelons, officers,
    trucks and the hero, and gets the ZiS-6 4-Ton truck back from the vehicle building. Soviet / British: Tech 1 infantry building gets
    the Rally Point look (same soldiers, cost, rules). Soviet HQ no longer sells Penal Battalion (it is in Soviet Tech 1)."""
    if not V146: return
    # 1.4.8: Tech 1 of every faction keeps its own building look; the antenna is the Rally Point only
    _strip_spawn(SH, lambda n: n != 'penal_battalion_mp')
    base = POSTS['aef']; new_rel = os.path.dirname(base) + '/' + USF_INF_BLD + '.rgd'
    t = _copy_file(base, new_rel, True)
    su = child(child(t, 'upgrade_ext')[2], 'standard_upgrades')
    if su: su[2][:] = []   # no battle-phase upgrades
    ab = child(t, 'ability_ext')
    if ab: t.remove(ab)
    sn = node(t, 'requirement_ext', 'requirement_table', 'required_not', 'requirement_table', 'required_structure', 'structure_name'); sn[2] = G + USF_INF_BLD
    ui = child(t, 'ui_ext')
    for k, txt in (('screen_name', 'Infantry Command'), ('help_text', 'Trains the US Forces infantry squads. One per player.')):
        e = child(ui[2], k); e[1] = 4 if e[1] not in (1, 4) else e[1]; e[2] = _loc(txt)
    child(ui[2], 'hotkey_name')[2] = 'I'
    items = node(t, 'spawner_ext', 'spawn_items')
    items[2][:] = [e for e in items[2] if (child(e[2], 'squad')[2] or '').split(':')[-1].replace('vplus141_', '') in USF_INF]
    for i, e in enumerate(items[2]): child(e[2], 'ui_position')[2] = (11, 12, 13, 14, 21, 22, 23, 24, 31, 32, 33)[i]
    log['ai'].append([new_rel, 'new USF infantry building (copy of the USF base, USF Tech 1 look, no battle-phase upgrades): ' + ', '.join(USF_INF), '', 'added (1.4.6)'])
    _strip_spawn(base, lambda n: n.replace('vplus141_', '') not in USF_INF)
    # ZiS-6 4-Ton truck back into the USF base (slot 22, free now)
    arc = 'ebps/races/aef/buildings/base_building/armored_rifle_command_mp.rgd'
    ai = node(load(arc), 'spawner_ext', 'spawn_items'); zs = [e for e in ai[2] if (child(e[2], 'squad')[2] or '').split(':')[-1] == 'zis_6_transport_truck_mp']
    if zs:
        ai[2][:] = [e for e in ai[2] if e not in zs]
        bi = node(load(base), 'spawner_ext', 'spawn_items'); ne = copy.deepcopy(zs[0]); child(ne[2], 'ui_position')[2] = 22; bi[2].append(ne)
        log['ai'].append([base, 'spawn_items: ZiS-6 4-Ton truck moved here from the vehicle building (slot 22)', '', 'moved (1.4.6)'])
    # Rear Echelons build it (pack squad and the base-game copy sold in the base, which also gets the pack's build menu)
    ks = 'sbps/races/aef/soldiers/rear_echelon_squad/rear_echelon_squad_mp.rgd'
    kt = load(ks); grp = node(kt, 'squad_engineer_ext', 'construction_groups')
    g0 = grp[2][0]; its = child(g0[2], 'construction_items')
    tmpl = next(e for e in its[2] if (child(e[2], 'ebp')[2] or '').split(':')[-1] == 'rifle_command_mp')
    ne = copy.deepcopy(tmpl); child(ne[2], 'ebp')[2] = G + USF_INF_BLD; its[2].append(ne)
    log['ai'].append([ks, 'construction: ' + USF_INF_BLD, '', 'added (1.4.6)'])
    vrel = next(r for r in added if r.endswith('/vplus141_rear_echelon_squad_mp.rgd'))
    vre = node(added[vrel][1], 'squad_engineer_ext', 'construction_groups')
    vre[2][:] = copy.deepcopy(grp[2])
    log['ai'].append([vrel, 'construction menu = pack Rear Echelons (tech buildings + infantry building)', '', 'set (1.4.6)'])
# ---------------- 1.4.7 ----------------
V147 = os.environ.get('VPLUS_147', '1') == '1'
SPEED_ALIGN = {   # Allied vehicle -> German vehicle of the same type (speed and acceleration copied)
    'zis_6_transport_mp': 'vplus141_cost_opel_blitz_truck', 'us6_truck': 'vplus141_cost_opel_blitz_truck',
    'zis_6_supply_truck_mp': 'sws_halftrack_mp',
    'dodge_wc51_mp': 'kubelwagen_type_82_mp', 'dodge_wc51_50cal_mp': 'kubelwagen_type_82_mp',
    'm20_utility_car_mp': 'armored_car_sdkfz_222_mp', 'm8_greyhound_mp': 'puma_sdkfz_234_mp', 'aec_armoured_car_mp': 'puma_sdkfz_234_mp',
    'universal_carrier_mp': 'infantry_250_halftrack_mp', 'universal_carrier_resupply_mp': 'infantry_250_halftrack_mp',
    'm3_halftrack_mp': 'halftrack_sdkfz_251_mp', 'm5_halftrack_usf_mp': 'halftrack_sdkfz_251_mp', 'm15a1_aa_halftrack_mp': 'halftrack_sdkfz_251_mp', 'm3_halftrack_resupply_mp': 'halftrack_sdkfz_251_mp',
    'm5a1_stuart_mp': 'panzer_ii_luchs_sdkfz_123_mp', 't_60_mp': 'panzer_ii_luchs_sdkfz_123_mp', 't_70m_mp': 'panzer_ii_luchs_sdkfz_123_mp',
    'm4a3_sherman_mp': 'panzer_iv_sdkfz_161_mp', 'm4a3_sherman_bulldozer_mp': 'panzer_iv_sdkfz_161_mp', 'm4a3_76mm_sherman_mp': 'panzer_iv_sdkfz_161_mp',
    't_34_76_mp': 'panzer_iv_sdkfz_161_mp', 't_34_85_mp': 'panzer_iv_sdkfz_161_mp', 'cromwell_mk4_75mm_mp': 'panzer_iv_sdkfz_161_mp',
    'centaur_aa_mk2_mp': 'panzer_iv_sdkfz_161_mp', 'sherman_firefly_m4a2_mp': 'panzer_iv_sdkfz_161_mp',
    'comet_mp': 'panther_sdkfz_171_mp', 'm4a3e8_sherman_easy_8_mp': 'panther_sdkfz_171_mp',
    'm10_tank_destroyer_mp': 'jagdpanzer_iv_sdkfz_162_mp', 'm36_tank_destroyer_mp': 'jagdpanzer_iv_sdkfz_162_mp', 'su_85_mp': 'jagdpanzer_iv_sdkfz_162_mp',
    'su_76m_mp': 'hetzer_mp',
    'kv-1_mp': 'tiger_sdkfz_181_mp', 'kv-2_mp': 'tiger_sdkfz_181_mp', 'kv-8_mp': 'tiger_sdkfz_181_mp', 'is-2_heavy_tank_mp': 'tiger_sdkfz_181_mp',
    'm26_pershing_mp': 'tiger_sdkfz_181_mp', 'm4a3e2_sherman_jumbo_mp': 'tiger_sdkfz_181_mp',
    'churchill_default_mp': 'tiger_sdkfz_181_mp', 'churchill_avre_mp': 'tiger_sdkfz_181_mp', 'churchill_crocodile_mp': 'tiger_sdkfz_181_mp',
    'isu_152_spg_mp': 'elefant_sdkfz_184_mp',
    'm7b1_priest_mp': 'brummbar_sturmpanzer_iv_sdkfz_166_mp', 'sexton_spg_mp': 'brummbar_sturmpanzer_iv_sdkfz_166_mp', 't34_calliope_mp': 'brummbar_sturmpanzer_iv_sdkfz_166_mp',
    'katyusha_bm-13n_mp': 'panzerwerfer_sdkfz_4_1_mp'}
LIGHT_TANK_HP = {'panzer_ii_luchs_sdkfz_123_mp': 147.0, 'm5a1_stuart_mp': 147.0, 't_70m_mp': 147.0}
LUCHS_SPEED, LUCHS_ACC = 5.6, 5.04
def _veh_tabs(name):
    """Main-build table(s) of a vehicle entity, plus the Infantry build's own copy."""
    for r, (_, t) in added.items():
        if os.path.basename(r)[:-4] == name: return r, [t]
    rel = _ebps_rel(name)
    return rel, [load(rel)] + ([INFANTRY_OVERLAY[rel][1]] if rel in INFANTRY_OVERLAY else [])
def _mv(t, k): return node(t, 'moving_ext', k)
def vehicles_147():
    """Luchs fixed (health 147 like Stuart and T-70, speed 5.6); every Allied vehicle takes the top speed, acceleration and braking
    of its German counterpart of the same type (SPEED_ALIGN)."""
    if not V147: return
    for n, hp in LIGHT_TANK_HP.items():
        rel, tabs = _veh_tabs(n)
        for t in tabs:
            e = node(t, 'health_ext', 'hitpoints'); log['ai'].append([rel, 'health_ext/hitpoints (light tank, 1.4.7)', e[2], hp]); e[2] = hp
    rel, tabs = _veh_tabs('panzer_ii_luchs_sdkfz_123_mp')
    for t in tabs:
        for k, v in (('speed_max', LUCHS_SPEED), ('acceleration', LUCHS_ACC)):
            e = _mv(t, k); log['ai'].append([rel, 'moving_ext/%s (Luchs fix, 1.4.7)' % k, e[2], v]); e[2] = v
    for a, gname in SPEED_ALIGN.items():
        grel, gt = _veh_tabs(gname); src = gt[0]
        try: rel, tabs = _veh_tabs(a)
        except SystemExit: log['ai'].append(['', 'speed align: %s not found' % a, '', '']); continue
        for t in tabs:
            for k in ('speed_max', 'acceleration', 'deceleration'):
                e = _mv(t, k); v = _mv(src, k)
                if e and v and e[1] == 0 and v[1] == 0 and e[2] != v[2]:
                    log['ai'].append([rel, 'moving_ext/%s = %s (1.4.7)' % (k, gname), e[2], v[2]]); e[2] = v[2]
PZW_WEAPONS = ('panzerwerfer_rockets_mp', 'panzerwerfer_rockets_nofire_mp', 'panzerwerfer_victor_target_rockets_mp', 'panzerwerfer_counter_barrage_rockets_mp', 'mg42_turret_mounted_panzerwerfer_mp')
def panzerwerfer_cone():
    """Panzerwerfer 42: rocket rack and MG turn at most 35 degrees left / right like the SdKfz 251 MG (they turned 360 and fired backwards)."""
    if not V147: return
    for n in PZW_WEAPONS:
        h = glob.glob(os.path.join(ATTR, 'weapon', '**', n + '.rgd'), recursive=True) or glob.glob(os.path.join(VANILLA_ATTR, 'weapon', '**', n + '.rgd'), recursive=True)
        if not h: log['ai'].append(['', 'panzerwerfer cone: %s not found' % n, '', '']); continue
        rel = os.path.relpath(h[0], ATTR if h[0].startswith(ATTR) else VANILLA_ATTR).replace('\\', '/'); t = load(rel)
        for k, v in (('max_left', -35.0), ('max_right', 35.0)):
            e = node(t, 'weapon_bag', 'tracking', 'normal', k)
            if e and e[2] != v: log['ai'].append([rel, 'tracking/normal/%s (251 MG cone, 1.4.7)' % k, e[2], v]); e[2] = v
WRECK_DEATH = os.environ.get('VPLUS_WRECK_DEATH', 'default')
def plain_wreck():
    """'Wreck' death no longer sets off the burning incendiary splash, so it does not look like an explosion. 'Explosion' keeps it."""
    if not V147 or not DEATHS_151: return   # 1.5.2: original wreck
    rel = 'critical/vehicle_destroy_no_abandon.rgd'
    h = glob.glob(os.path.join(ATTR, 'critical', '**', 'vehicle_destroy_no_abandon.rgd'), recursive=True)
    if not h: raise SystemExit('plain wreck: critical not found')
    rel = os.path.relpath(h[0], ATTR).replace('\\', '/'); acts = node(load(rel), 'critical_bag', 'actions')
    # 1.5.1: the explosion is part of the vehicle model's own 'default' death (every kill looked like one in the 1.5.0 test game). The base game's
    # vehicle_make_wreck leaves a wreck with no death effect at all: an empty death_type. 'Explosion' keeps brew_up.
    dt = child(node(acts[2], 'make_wreck_action')[2], 'death_type'); log['ai'].append([rel, 'wreck without the death explosion (1.5.1)', dt[2], WRECK_DEATH]); dt[2] = WRECK_DEATH
    # 1.5.0: one small fire on the wreck for 20 seconds. 1.5.1: the original's 3 to 4 fires are back, a burning wreck without the blast
    for e in ([] if RESTORE else acts[2]):
        if rgd.name(e[0]) != 'timed_action': continue
        dot = node(e[2], 'subactions', 'dot_action', 'damage_over_time')
        for k, v in (('dots_min', 1.0), ('dots_max', 1.0), ('radius_min', 1.0), ('radius_max', 1.0), ('radius_scatter', 0.5)):
            x = child(dot[2], k); log['ai'].append([rel, 'burning wreck %s (1.5.0)' % k, x[2], v]); x[2] = v
# ---------------- 1.4.8 ----------------
SPEED_148 = {  "m26_pershing_mp": 4.9,  "m4a3e2_sherman_jumbo_mp": 3.74,  "m5a1_stuart_mp": 5.85,  "m8a1_hmc_mp": 6.21,  "t34_calliope_mp": 5.67,  "m7b1_priest_mp": 5.67,  "m10_tank_destroyer_mp": 5.67,  "m36_tank_destroyer_mp": 5.67,  "m4a3_76mm_sherman_mp": 5.67,  "m4a3_sherman_bulldozer_mp": 5.67,  "m4a3_sherman_mp": 5.67,  "dodge_wc51_ambulance_mp": 5.95,  "dodge_wc51_50cal_mp": 11.0,  "dodge_wc51_mp": 11.0,  "m20_utility_car_mp": 11.0,  "m21_mortar_halftrack_mp": 8.69,  "m3_halftrack_assault_mp": 9.65,  "churchill_avre_mp": 3.74,  "churchill_crocodile_mp": 3.74,  "churchill_default_mp": 3.74,  "sexton_spg_mp": 5.67,  "comet_mp": 7.02,  "centaur_aa_mk2_mp": 5.8,  "cromwell_mk4_75mm_mp": 6.05,  "sherman_firefly_m4a2_mp": 4.72,  "m3_halftrack_resupply_mp": 8.69,  "universal_carrier_resupply_mp": 9.35,  "universal_carrier_mp": 9.35,  "is-2_heavy_tank_mp": 4.1,  "isu_152_spg_mp": 3.56,  "kv-1_mp": 3.74,  "kv-2_mp": 3.74,  "kv-8_mp": 3.74,  "t_70m_mp": 5.77,  "katyusha_bm-13n_mp": 8.69,  "su_76m_mp": 5.4,  "su_85_mp": 6.05,  "t_34_76_mp": 6.05,  "t_34_85_mp": 6.05,  "panzer_iv_sdkfz_ausf_j_mp": 5.26 }
_HT = ('halftrack_sdkfz_251_mp', 'halftrack_sdkfz_251_17_flak_mp', 'halftrack_sdkfz_251_20_ir_searchlight_mp', 'm3_halftrack_mp', 'm5_halftrack_usf_mp',
       'm15a1_aa_halftrack_mp', 'm21_mortar_halftrack_mp', 'm3_halftrack_assault_mp', 'm3_halftrack_resupply_mp')
_CAR = ('armored_car_sdkfz_222_mp', 'm20_utility_car_mp', 'puma_sdkfz_234_mp', 'puma_east_german', 'm8_greyhound_mp', 'aec_armoured_car_mp')
_SMALL = ('infantry_250_halftrack_mp', 'mortar_light_halftrack_250_7_mp', 'universal_carrier_mp', 'universal_carrier_resupply_mp')
_TRUCK = ('sws_halftrack_mp', 'opel_blitz_truck', 'vplus141_cost_opel_blitz_truck', 'opel_blitz_supply_truck_mp', 'opel_blitz_supply_truck_west_german_mp',
          'us6_truck', 'zis_6_supply_truck_mp', 'zis_6_transport_mp', 'dodge_wc51_ambulance_mp')
_JEEP = ('kubelwagen_type_82_mp', 'dodge_wc51_mp', 'dodge_wc51_50cal_mp')
HEALTH_148 = [   # class, health, lowest armour: the same number for the German and the Allied vehicle of a class (Panzer IV = 235)
    (_HT, 200.0, 100.0), (_CAR, 200.0, 100.0), (_SMALL, 160.0, 100.0), (_TRUCK, 160.0, 35.0), (_JEEP, 100.0, 35.0), (('katyusha_bm-13n_mp',), 144.0, 35.0)]
PASSENGERS_OUT = 0.75   # share of the soldiers riding in a vehicle who get out alive when it is destroyed (most were 0.5)
def _spawn_set(brel, plan):
    """plan: {squad name: slot, or None to take it off the list}; new names are added."""
    infantry_keep(brel); items = node(load(brel), 'spawner_ext', 'spawn_items'); tmpl = copy.deepcopy(items[2][0]); seen = set(); out = []
    for e in items[2]:
        n = (child(e[2], 'squad')[2] or '').split(':')[-1]
        if n in plan:
            seen.add(n)
            if plan[n] is None: log['ai'].append([brel, 'spawn_items: ' + n, 'listed', 'moved / removed (1.4.8)']); continue
            up = child(e[2], 'ui_position')
            if up[2] != plan[n]: log['ai'].append([brel, 'spawn_items: %s slot (1.4.8)' % n, up[2], plan[n]]); up[2] = plan[n]
        out.append(e)
    for n, slot in plan.items():
        if n in seen or slot is None: continue
        ne = copy.deepcopy(tmpl); child(ne[2], 'squad')[2] = (G if any(r.endswith('/' + n + '.rgd') for r in added) else '') + n
        child(ne[2], 'ui_position')[2] = slot; out.append(ne); log['ai'].append([brel, 'spawn_items: %s (slot %d)' % (n, slot), '', 'added (1.4.8)'])
    items[2][:] = out
def _unlock_doctrine(brel):
    for e in node(load(brel), 'spawner_ext', 'spawn_items')[2]:
        n = (child(e[2], 'squad')[2] or '').split(':')[-1]; rel = next((r for r in added if r.endswith('/' + n + '.rgd')), None) or _src_rel(n)
        if '/vehicles/' not in rel: continue
        t = added[rel][1] if rel in added else load(rel); rt = node(t, 'squad_requirement_ext', 'requirement_table')
        if not rt: continue
        for r in list(rt[2]):
            if r[1] in (100, 101) and any(x[1] == 3 and isinstance(x[2], str) and x[2].split(':')[-1].startswith('doctrine_') for x in r[2]):
                rt[2].remove(r); log['ai'].append([rel, 'squad_requirement_ext: commander doctrine lock (1.4.8)', 'locked', 'removed'])
def _race_lock(name, race):
    rel = _src_rel(name); t = load(rel); rt = node(t, 'squad_requirement_ext', 'requirement_table')
    rt[2].append(_req_race(race)); log['ai'].append([rel, 'required_race (shares its button with the other German army, 1.4.8)', '', race])
def update_148():
    BB = 'ebps/races/%s/buildings/base_building/%s.rgd'
    dep, b1, b2, t4 = BB % ('soviet', 'tank_depot_mp'), BB % ('british', 'british_building_1_mp'), BB % ('british', 'british_building_2_mp'), BB % ('german', 'schweres_kriegswerk_mp')
    pla, arm, mot = BB % ('aef', 'armored_rifle_command_mp'), BB % ('aef', 'armor_command_mp'), BB % ('soviet', 'motorpool_mp')
    # --- vehicle numbers
    for n, v in SPEED_148.items():
        rel, tabs = _veh_tabs(n)
        for t in tabs:
            old = _mv(t, 'speed_max')[2]; f = v / old
            for k in ('speed_max', 'acceleration', 'deceleration'):
                e = _mv(t, k)
                if e and e[1] == 0: nv = v if k == 'speed_max' else r4(e[2] * f); log['ai'].append([rel, 'moving_ext/%s (own class speed, 1.4.8)' % k, e[2], nv]); e[2] = nv
    for names, hp, ar in HEALTH_148:
        for n in names:
            rel, tabs = _veh_tabs(n)
            for t in tabs:
                e = node(t, 'health_ext', 'hitpoints')
                if e[2] != hp: log['ai'].append([rel, 'health_ext/hitpoints (same for both sides, 1.4.8)', e[2], hp]); e[2] = hp
                for k in ('armor', 'rear_armor'):
                    e = node(t, 'health_ext', k)
                    if e and e[1] == 0 and e[2] < ar: log['ai'].append([rel, 'health_ext/%s (V+ light vehicle armour, 1.4.8)' % k, e[2], ar]); e[2] = ar
    for n in _HT + _CAR + _SMALL:   # same target class, so guns treat both sides alike
        rel, tabs = _veh_tabs(n)
        for t in tabs:
            ul = node(t, 'type_ext', 'unit_type_list'); vals = [e[2] for e in ul[2] if e[1] == 3]
            if 'm5_halftrack' in vals or 'panzer_ii_luchs' in vals: continue
            slot = next((e for e in ul[2] if e[1] == 3 and e[2] == '' and rgd.name(e[0]).startswith('unit_type')), None)
            if slot is None: raise SystemExit('1.4.8: no free unit type slot: ' + n)
            slot[2] = 'm5_halftrack'; log['ai'].append([rel, 'type_ext/unit_type_list (V+ light armoured class, 1.4.8)', '', 'm5_halftrack'])
    for rel in sorted(set(r for _, r in races_files('ebps')) | set(changed) | set(added)):
        if not rel.startswith('ebps/') or '/vehicles/' not in rel: continue
        for t in ([added[rel][1]] if rel in added else [load(rel)] + ([INFANTRY_OVERLAY[rel][1]] if rel in INFANTRY_OVERLAY else [])):
            p, ns = node(t, 'hold_ext', 'percent_unload_on_death'), node(t, 'hold_ext', 'num_slots')
            if p and ns and ns[2] > 0 and 0 < p[2] != PASSENGERS_OUT: log['ai'].append([rel, 'hold_ext/percent_unload_on_death (1.4.8)', p[2], PASSENGERS_OUT]); p[2] = PASSENGERS_OUT
    rel, tabs = _veh_tabs('zis_6_supply_truck_mp')
    for t in tabs: e = node(t, 'health_ext', 'wreck_entity'); log['ai'].append([rel, 'health_ext/wreck_entity (ZiS-6 wreck, not the Opel, 1.4.8)', e[2], 'wrecked_katyusha_bm-13n']); e[2] = 'wrecked_katyusha_bm-13n'
    # --- Panzerwerfer: the launcher truck turns to the target before it fires (same settings as the Katyusha)
    for n in ('panzerwerfer_rocket_barrage_mp', 'panzerwerfer_rocket_victortarget_barrage_mp'):
        rel = next(os.path.relpath(h, r).replace('\\', '/') for r in (ATTR, VANILLA_ATTR) for h in glob.glob(os.path.join(r, 'abilities', '**', n + '.rgd'), recursive=True)); t = load(rel); hit = 0
        def w(tab):
            nonlocal hit
            for e in tab:
                if e[1] in (100, 101): w(e[2])
                elif rgd.name(e[0]) in ('face_to_target', 'facing_ignore', 'facing_ignore_during_active'):
                    v = rgd.name(e[0]) == 'face_to_target'; hit += 1; log['ai'].append([rel, rgd.name(e[0]) + ' (turns to the target first, 1.4.8)', e[2], v]); e[2] = v
        w(t)
        if hit < 3: raise SystemExit('1.4.8: Panzerwerfer facing fields not found')
    # --- M21 mortar half-track: own copies of the mortar weapons that aim 15 degrees left / right like in the base game (the foot mortar keeps its own)
    rel, tabs = _veh_tabs('m21_mortar_halftrack_mp'); names = set()
    def ww(tab, fn):
        for e in tab:
            if e[1] in (100, 101): ww(e[2], fn)
            elif rgd.name(e[0]) == 'weapon' and isinstance(e[2], str) and 'm1_81mm_mortar' in e[2]: fn(e)
    ww(tabs[0], lambda e: names.add(e[2].split(':')[-1]))
    for n in sorted(names):
        src = next(os.path.relpath(h, r).replace('\\', '/') for r in (ATTR, VANILLA_ATTR) for h in glob.glob(os.path.join(r, 'weapon', '**', n + '.rgd'), recursive=True))
        t = _copy_file(src, os.path.dirname(src) + '/vplus_m21_' + n + '.rgd', True)
        node(t, 'weapon_bag', 'tracking', 'normal', 'max_left')[2] = -15.0; node(t, 'weapon_bag', 'tracking', 'normal', 'max_right')[2] = 15.0
    def sw(e): e[2] = G + 'vplus_m21_' + e[2].split(':')[-1]
    for t in tabs: ww(t, sw)
    log['ai'].append([rel, 'mortar weapons: own copies with a 15 degree arc (1.4.8)', '360 degrees', 'set'])
    # --- new squads
    r, t = _vanilla_copy('m3_halftrack_squad_assault_mp', 'sbps', 'vplus148_m3_halftrack_assault_squad_mp'); _set_req(t, [])
    src = _src_rel('m4a3_sherman_squad_mp'); t = _copy_file(src, os.path.dirname(src) + '/vplus148_m4a3_sherman_dozer_squad_mp.rgd', True)
    acts = node(t, 'squad_action_apply_ext', 'actions')
    acts[2].append([H('upgrade_add'), 100, [[H('$REF'), 3, 'action\\upgrade_add.lua'], [0x3251a3ee, 1, new_action_id()], [H('apply_to_entities_in_squad'), 2, True],
                    [H('upgrade'), 3, G + 'sherman_dozer_blade_mp'], [H('trigger_publish_event'), 2, False]]])
    nm = _loc('M4A3 Sherman Medium Tank (Dozer Blade)')
    for rl in node(t, 'squad_ui_ext', 'race_list')[2]:
        e = node(rl[2], 'info', 'screen_name')
        if e: e[1] = 4; e[2] = nm
    # Soviet M4C: the V+ 76 mm Sherman (same tank model) with the Soviet names, crew voice and wreck
    us, so = _ebps_rel('m4a3_76mm_sherman_mp'), rgd.load(os.path.join(VANILLA_ATTR, _ebps_rel('sherman_soviet')))[1]
    et = _copy_file(us, 'ebps/races/soviet/vehicles/sherman_soviet/vplus148_sherman_m4c_mp.rgd', True)
    child(et, 'ui_ext')[2] = copy.deepcopy(child(so, 'ui_ext')[2]); node(et, 'health_ext', 'wreck_entity')[2] = node(so, 'health_ext', 'wreck_entity')[2]
    for e in node(et, 'type_ext', 'unit_type_list')[2]:
        if e[2] == 'aef_vehicle': e[2] = 'soviet_vehicles'
    r, t = _vanilla_copy('soviet_76mm_sherman_mp', 'sbps', 'vplus148_soviet_sherman_squad_mp')
    _set_req(t, [copy.deepcopy(e) for e in node(load(_src_rel('m4a3_76mm_sherman_squad_mp')), 'squad_requirement_ext', 'requirement_table')[2] if not any(x[1] == 3 and 'doctrine_' in str(x[2]) for x in e[2])])
    for ue in node(t, 'squad_loadout_ext', 'unit_list')[2]:
        ty = child(ue[2], 'type')
        if ty and ty[2] == 'sherman_soviet': ty[2] = G + 'vplus148_sherman_m4c_mp'
    log['ai'].append([r, 'M4C Sherman: V+ 76 mm Sherman stats and guns, Soviet names and wreck (1.4.8)', '', 'added'])
    # --- building lists (Infantry build keeps its own)
    _spawn_set(arm, {'t34_calliope_squad_mp': 32, 'vplus148_m4a3_sherman_dozer_squad_mp': 33})
    _spawn_set(pla, {'m21_mortar_halftrack_squad_mp': 31, 'vplus148_m3_halftrack_assault_squad_mp': 32})
    _spawn_set(dep, {'t-70m_mp': 32, 'vplus148_soviet_sherman_squad_mp': 33})
    _spawn_set(b1, {'aec_armoured_car_squad_mp': 32, 'm5a1_stuart_squad_mp': 33})
    _spawn_set(b2, {'aec_armoured_car_squad_mp': None, 'm5a1_stuart_squad_mp': None, 'sexton_spg_squad_mp': 12, 'm4a3_sherman_squad_mp': 13})
    infantry_keep(t4)   # German Tech 4: page 1 / page 2 since 1.5.0 (pages_150)
    for b in (arm, pla, dep, b1, b2, t4, mot): _unlock_doctrine(b)
def barrages_148():
    """Precision barrages could not be ordered into the fog of war (the base game allows it), so they never fired. Allowed again for every
    howitzer, artillery vehicle and mortar; the infantry support gun is not touched."""
    fog = 0
    for f in sorted(glob.glob(os.path.join(ATTR, 'abilities', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); b = os.path.basename(rel)[:-4]
        if 'barrage' not in b or b.startswith('le_ig_18'): continue
        vf = os.path.join(VANILLA_ATTR, rel)
        t = load(rel); e = node(t, 'ability_bag', 'can_target_in_fow')
        if not e or e[2] or not re.search(r'howitzer|priest|sexton|b4_203|ml_20|m-30|mortar', b): continue
        log['ai'].append([rel, 'ability_bag/can_target_in_fow (barrage into the fog, 1.4.8)', False, True]); e[2] = True; fog += 1
    log['ai'].append(['', 'barrages that work into the fog again: %d' % fog, '', ''])
    # walking / creeping barrages kept the old range circle when V+ cut gun ranges by 30 percent, so an order near the edge never fired
    for n, rng in (('pack_howitzer_75mm_walking_barrage_mp', 1750.0), ('m7b1_priest_105mm_creeping_barrage_mp', 2625.0), ('ml_20_152mm_walking_barrage_mp', 3500.0),
                   ('sexton_spg_25_pdr_artillery_creeping_barrage_mp', 2625.0), ('howitzer_105mm_walking_barrage_mp', 2625.0)):
        h = glob.glob(os.path.join(ATTR, 'abilities', '**', n + '.rgd'), recursive=True)[0]; rel = os.path.relpath(h, ATTR).replace('\\', '/')
        e = node(load(rel), 'ability_bag', 'range'); log['ai'].append([rel, 'ability_bag/range (= what the gun can reach, 1.4.8)', e[2], rng]); e[2] = rng
# ---------------- 1.4.9 ----------------
OKW_LOOK = {   # Ostheer soldier model -> OKW model (all soldiers share one skeleton file, only the animator differs)
    'armies\\german\\soldiers\\at_gun\\at_gun': 'armies\\west_german\\soldiers\\volksgrenadier\\volksgrenadier',
    'armies\\german\\soldiers\\hmg\\hmg': 'armies\\west_german\\soldiers\\volksgrenadier\\volksgrenadier',
    'armies\\german\\soldiers\\mortar\\mortar': 'armies\\west_german\\soldiers\\volksgrenadier\\volksgrenadier',
    'armies\\german\\soldiers\\vehicle_crew\\vehicle_crew': 'armies\\west_german\\soldiers\\vehicle_crew\\vehicle_crew'}
def _okw_entity(name):
    """Copy of a gun / vehicle crew soldier with the OKW model; every stat and weapon is the original's."""
    rel = _ebps_rel(name); new = 'vplus149_okw_' + name; nrel = os.path.dirname(rel) + '/' + new + '.rgd'
    if nrel not in added:
        t = _copy_file(rel, nrel, True); a = node(t, 'entity_blueprint_ext', 'animator')
        if a[2] not in OKW_LOOK: raise SystemExit('1.4.9: no OKW model for %s (%s)' % (name, a[2]))
        log['ai'].append([nrel, 'entity_blueprint_ext/animator (OKW look, 1.4.9)', a[2], OKW_LOOK[a[2]]]); a[2] = OKW_LOOK[a[2]]
    return new
def _okw_squad(name):
    """Copy of a squad whose crew soldiers use the OKW model."""
    rel = _src_rel(name); new = 'vplus149_okw_' + name; nrel = os.path.dirname(rel) + '/' + new + '.rgd'
    if nrel in added: return new
    t = _copy_file(rel, nrel, True); n = 0
    for ue in node(t, 'squad_loadout_ext', 'unit_list')[2]:
        ty = child(ue[2], 'type') if ue[1] in (100, 101) else None
        if ty and ty[2] and '_crew' in ty[2]: ty[2] = G + _okw_entity(ty[2].split(':')[-1]); n += 1
    if not n: raise SystemExit('1.4.9: no crew found in ' + name)
    return new
def _races(t, ext):
    """(race name, info table) of an extension's race_list."""
    rl = node(t, ext, 'race_list')
    for e in (rl[2] if rl else []):
        k = child(e[2], 'ext_key'); i = child(e[2], 'info')
        if k and i: yield k[2], i[2]
def german_crews_149():
    """OKW units have OKW soldiers, Ostheer units Ostheer soldiers. Team weapons: OKW gets its own copy of each squad with the OKW crew, on the
    same button (race requirement, as in Tech 1). Vehicles: the soldiers seen in / on a vehicle and the crew that bails out follow the owner."""
    pair = {}
    wp = 'ebps/races/german/buildings/base_building/dolch_aktionen_mp.rgd'; items = node(load(wp), 'spawner_ext', 'spawn_items')
    for e in list(items[2]):
        n = (child(e[2], 'squad')[2] or '').split(':')[-1]
        if not n: continue
        pair[n] = _okw_squad(n)
        ne = copy.deepcopy(e); child(ne[2], 'squad')[2] = G + pair[n]; items[2].append(ne)
        log['ai'].append([wp, 'spawn_items: %s for OKW (same button)' % n, '', pair[n]])
        for rel, tab, race in ((_src_rel(n), load(_src_rel(n)), 'german'), (None, next(added[r][1] for r in added if r.endswith('/' + pair[n] + '.rgd')), 'west_german')):
            rt = node(tab, 'squad_requirement_ext', 'requirement_table')
            if rt: rt[2].append(_req_race(race))
            else: _set_req(tab, [_req_race(race)])
    hq = _ebps_rel('west_german_hq_mp')
    for e in node(load(hq), 'spawner_ext', 'spawn_items')[2]:
        q = child(e[2], 'squad'); n = (q[2] or '').split(':')[-1]
        if n in pair: log['ai'].append([hq, 'spawn_items (OKW crew, 1.4.9)', q[2], pair[n]]); q[2] = G + pair[n]
    pair['pak43_88mm_at_gun_squad_westgerman_mp'] = _okw_squad('pak43_88mm_at_gun_squad_westgerman_mp')
    # the skirmish AI's economy list knows the squads by name: same entry for the OKW copy
    ae = 'ai_economy/complete/default.rgd'
    for t in [load(ae)] + ([INFANTRY_OVERLAY[ae][1]] if ae in INFANTRY_OVERLAY else []):
        sq = node(t, 'ai_economy_bag', 'squads')
        for e in list(sq[2]):
            for x in e[2]:
                if x[1] == 3 and x[2].split(':')[-1] in pair:
                    ne = copy.deepcopy(e)
                    for y in ne[2]:
                        if y[1] == 3 and y[2].split(':')[-1] in pair: y[2] = G + pair[y[2].split(':')[-1]]
                    sq[2].append(ne); break
    seats = bail = guns = 0
    for rel in sorted(set(r for _, r in races_files('ebps')) | set(changed) | set(added)):
        if not rel.startswith('ebps/') or 'vplus149_okw' in rel: continue
        for t in ([added[rel][1]] if rel in added else [load(rel)] + ([INFANTRY_OVERLAY[rel][1]] if rel in INFANTRY_OVERLAY else [])):
            if '/vehicles/' in rel:
                for race, info in _races(t, 'crew_ext'):
                    if race != 'west_german': continue
                    for r in (child(info, 'role_list') or [0, 0, []])[2]:
                        a = child(r[2], 'animator_bp')
                        if a and a[2] in OKW_LOOK: a[2] = OKW_LOOK[a[2]]; seats += 1
            for race, info in _races(t, 'recrewable_ext'):
                if race != 'west_german': continue
                for e in info:
                    if e[1] != 3 or not isinstance(e[2], str): continue
                    n = e[2].split(':')[-1]
                    if n in pair: e[2] = G + pair[n]; guns += 1
                    elif re.match(r'ger_(light_)?vehicle_crew_\d_man_mp$', n): e[2] = G + _okw_squad(n); bail += 1
            c = node(t, 'construction_ext', 'on_construction_squad')
            if c and isinstance(c[2], str) and c[2].split(':')[-1] == 'pak43_88mm_at_gun_squad_westgerman_mp': c[2] = G + pair['pak43_88mm_at_gun_squad_westgerman_mp']
    log['ai'].append(['', 'OKW crews: %d vehicle seats, %d bail-out crews, %d captured guns (1.4.9)' % (seats, bail, guns), '', 'OKW models'])
    print('OKW crews: seats %d, bail-out %d, guns %d' % (seats, bail, guns))
RAK = 'raketenwerfer43_88mm_wg_mp'
def raketenwerfer_149():
    """Raketenwerfer 43: only 20 percent of its damage counted against jeeps, half-tracks, armoured cars and light tanks (made for the old pack's
    tiny light-vehicle health). Full damage now (88 to 174 per hit). Medium and heavy tanks, range, reload and penetration unchanged."""
    h = glob.glob(os.path.join(ATTR, 'weapon', '**', RAK + '.rgd'), recursive=True)[0]; rel = os.path.relpath(h, ATTR).replace('\\', '/'); n = 0
    for ut, mt in tt_entries(load(rel)):
        if ut in ('aef_wc51', 'm5_halftrack', 'panzer_ii_luchs'):
            e = child(mt, 'damage_multiplier'); log['ai'].append([rel, 'target %s damage_multiplier (1.4.9)' % ut, e[2], 1.0]); e[2] = 1.0; n += 1
    if n != 3: raise SystemExit('1.4.9: Raketenwerfer target entries: %d' % n)
# ---------------- 1.5.0 ----------------
# A penetrating hit can also kill a vehicle on the spot (ammunition / fuel hit). Those kills were written into about 330 weapons one by one and
# never looked at the vehicle's own death table, so most of them were explosions. The chance stays; the outcome now comes from the death table.
KILL_CRIT = re.compile(r'(^|:)vehicle_(destroy|destroy_brew_up|abandon|universal_carrier_flamethrower_explode|destroy_no_abandon|destroy_brewup_no_abandon)$')
OOC_CRIT = re.compile(r'(^|:)vehicle_out_of_control_(fast|slow)$')
RESTORE = os.environ.get('VPLUS_RESTORE', '1') == '1'   # 1.5.1: original V5 behaviour back for hits on vehicles, artillery and engineer menus
def lucky_hits_150():
    if RESTORE: return   # the original's own rolls stay: crew bails out, crew bails out and the vehicle blows up seconds later, fire, out of control
    src = next(h for h in glob.glob(os.path.join(VANILLA_ATTR, 'weapon', '**', 'penal_ptrs_41_mp.rgd'), recursive=True))
    tpl = copy.deepcopy(node(rgd.load(src)[1], 'weapon_bag', 'damage', 'on_penetrated_actions', 'requirement_action', 'action_table', 'damage'))
    n = [0, 0, 0]
    def conv(tab, wtype):
        for i, e in enumerate(tab):
            if e[1] not in (100, 101): continue
            if rgd.name(e[0]) == 'trigger_critical_action':
                c = child(e[2], 'critical')
                if c and isinstance(c[2], str) and KILL_CRIT.search(c[2]):
                    d = copy.deepcopy(tpl)
                    for k, v in (('damage', 5000.0), ('percentage', False), ('cause_criticals', True), ('set', False), ('crit_weapon_type', wtype)): child(d[2], k)[2] = v
                    _renum(d[2]); tab[i] = d; n[0] += 1; continue
                if c and isinstance(c[2], str) and OOC_CRIT.search(c[2]): c[2] = '_no_critical'; n[1] += 1; continue
            conv(e[2], wtype)
    rels = all_used_weapons() + [r for r in added if r.startswith('weapon/')]
    for rel in rels:
        for t in ([added[rel][1]] if rel in added else [load(rel)] + ([INFANTRY_OVERLAY[rel][1]] if rel in INFANTRY_OVERLAY else [])):
            wb = child(t, 'weapon_bag'); wt = child(wb[2], 'weapon_type') if wb else None
            if not wt: continue
            before = sum(n)
            for sec, key in (('damage', 'on_penetrated_actions'), ('deflection', 'on_deflected_actions')):
                a = node(t, 'weapon_bag', sec, key)
                if not a: continue
                # aircraft keep their own crash rules
                for ra in a[2]:
                    if ra[1] in (100, 101):
                        ut = node(ra[2], 'requirement_table', 'required_unit_type', 'unit_type')
                        if ut and ut[2] == 'aircraft': continue
                        conv([ra] if rgd.name(ra[0]) == 'trigger_critical_action' else ra[2], wt[2])
            if sum(n) != before: n[2] += 1; log['ai'].append([rel, 'instant kill hits use the vehicle death table (1.5.0)', 'fixed explosion / wreck / bail-out', '%d entries' % (sum(n) - before)])
    fire = os.path.relpath(glob.glob(os.path.join(ATTR, 'critical', '**', 'vehicle_internal_fire.rgd'), recursive=True)[0], ATTR).replace('\\', '/')
    conv(node(load(fire), 'critical_bag', 'actions')[2], 'flame'); log['ai'].append([fire, 'burning vehicle: outcome from the death table (1.5.0)', '', 'set'])
    print('instant kills through the death table: %d entries, %d out-of-control removed, %d weapons' % tuple(n))
JEEP_150 = {'kubelwagen_type_82_mp': (9.5, 4.5, 5.8), 'dodge_wc51_mp': (9.8, 4.3, 5.4), 'dodge_wc51_50cal_mp': (9.8, 4.3, 5.4)}
FULL_SPEED = 'panzer_panther_tiger_ostwind_blitzkrieg_mp'
ORIGINAL_SPEED = True   # 1.5.2: every vehicle has the original pack's speed again, the Full Speed button too
SPEED_TWIN_152 = {   # vehicles the original pack does not have -> the original vehicle they match
    'dodge_wc51_ambulance_mp': 'dodge_wc51_mp', 'dodge_wc51_mp_pathfinders': 'dodge_wc51_mp', 'm3a1_scout_car_mp': 'dodge_wc51_mp', 'm10_tank_destroyer_british_mp': 'm10_tank_destroyer_mp',
    'm21_mortar_halftrack_mp': 'm3_halftrack_mp', 'm3_halftrack_assault_mp': 'm3_halftrack_mp', 'm3_halftrack_mechanized_assault_mp': 'm3_halftrack_mp', 'm3_halftrack_resupply_mp': 'm3_halftrack_mp',
    'm5_halftrack_british_mp': 'm5_halftrack_usf_mp', 'm5_halftrack_assault_mp': 'm5_halftrack_usf_mp', 'm5_halftrack_mp': 'm5_halftrack_usf_mp', 'm4a3_76mm_commander_mp': 'm4a3_76mm_sherman_mp', 'vplus148_sherman_m4c_mp': 'm4a3_76mm_sherman_mp',
    'universal_carrier_resupply_mp': 'universal_carrier_mp', 'mechanized_250_halftrack_mp': 'infantry_250_halftrack_mp', 'mechanized_250_halftrack_grenadier_mp': 'infantry_250_halftrack_mp', 'armored_car_sdkfz_221_mp': 'armored_car_sdkfz_222_mp',
    'opel_blitz_truck': 'opel_blitz_supply_truck_mp', 'vplus141_cost_opel_blitz_truck': 'opel_blitz_supply_truck_mp', 'opel_blitz_supply_truck_west_german_mp': 'opel_blitz_supply_truck_mp', 'us6_truck_mp': 'zis_6_transport_mp', 'zis_6_supply_truck_mp': 'zis_6_transport_mp',
    'panzer_iii_mp': 'panzer_iv_sdkfz_161_mp', 'panzer_iv_commander_sdkfz_161_mp': 'panzer_iv_sdkfz_161_mp', 'panzer_iv_sdkfz_ausf_j_ostheer_mp': 'panzer_iv_sdkfz_161_mp', 'panzer_iv_sdkfz_ausf_j_mp': 'panzer_iv_sdkfz_161_mp',
    'stug_iii_e_sdkfz_141_1_commander_mp': 'stug_iii_e_sdkfz_141_1_mp', 'kv-1_commander_mp': 'kv-1_mp', 'ostwind_flak_panzer_west_german_mp': 'ostwind_flak_panzer_mp', 'panther_sdkfz_171_commander_mp': 'panther_sdkfz_171_mp',
    'panther_sdkfz_171_ausf_g_mp': 'panther_sdkfz_171_mp', 'puma_sdkfz_234_mp': 'puma_east_german', 'west_german_tiger_sdkfz_181_mp': 'tiger_sdkfz_181_mp',
    'panzer_ii_luchs_sdkfz_123_mp': 't_70m_mp'}   # the original's Luchs drives 2.0 m/s, slower than any other vehicle and clearly a mistake: speed of the T-70
def original_speed_152():
    ks = ('speed_max', 'acceleration', 'deceleration', 'rotation_rate'); src = {}; n = [0, 0]
    for f in glob.glob(os.path.join(ATTR, 'ebps', 'races', '*', 'vehicles', '**', '*.rgd'), recursive=True):
        t = rgd.load(f)[1]
        if node(t, 'moving_ext', 'speed_max'): src[os.path.basename(f)[:-4]] = [(_mv(t, k) or [0, 0, None])[2] for k in ks]
    for name in sorted(set(src) | set(SPEED_TWIN_152)):
        tw = SPEED_TWIN_152.get(name); vals = src[tw or name]
        rel, tabs = _veh_tabs(name)
        for t in tabs:
            for k, v in zip(ks, vals):
                e = _mv(t, k)
                if e and v is not None and e[2] != v: log['ai'].append([rel, 'moving_ext/%s (%s, 1.5.2)' % (k, 'original speed' if not tw else 'original speed of ' + tw), e[2], v]); e[2] = v; n[0] += 1
        n[1] += 1
    print('original speeds: %d vehicles, %d values' % (n[1], n[0]))
def mobility_150():
    if ORIGINAL_SPEED: return
    """Kuebelwagen (one blueprint, sold in two buildings) and its Allied match: they sped up two to three times harder than any other vehicle.
    The Full Speed button multiplied every vehicle by 1.5, so light vehicles went 15 to 16 m/s, far over V+'s own 11 m/s limit: light
    vehicles get their own Full Speed (x1.15). Infantry Mod: Allied transports had the main mod's speeds, German ones the original's."""
    for n, vals in JEEP_150.items():
        rel, tabs = _veh_tabs(n)
        for k, v in zip(('speed_max', 'acceleration', 'deceleration'), vals):
            e = _mv(tabs[0], k); log['ai'].append([rel, 'moving_ext/%s (jeeps, 1.5.0)' % k, e[2], v]); e[2] = v
    src = os.path.relpath(glob.glob(os.path.join(ATTR, 'abilities', '**', FULL_SPEED + '.rgd'), recursive=True)[0], ATTR).replace('\\', '/')
    nrel = os.path.dirname(src) + '/vplus150_full_speed_light_mp.rgd'; t = _copy_file(src, nrel, True); hit = []
    def w(tab):
        for e in tab:
            if e[1] in (100, 101):
                if rgd.name(e[0]) == 'speed_maximum_modifier': v = child(e[2], 'value'); hit.append(v[2]); v[2] = 1.15
                w(e[2])
    w(t)
    if hit != [1.5]: raise SystemExit('1.5.0: Full Speed modifier %s' % hit)
    log['ai'].append([nrel, 'Full Speed for light vehicles', 1.5, 1.15]); c = 0
    for rel in sorted(set(r for _, r in races_files('ebps')) | set(changed) | set(added)):
        if not rel.startswith('ebps/') or '/vehicles/' not in rel: continue
        for t in ([added[rel][1]] if rel in added else [load(rel)]):
            sp, ab = _mv(t, 'speed_max'), node(t, 'ability_ext', 'abilities')
            if not sp or not ab or sp[2] < 8.0: continue
            for e in ab[2]:
                if e[1] == 3 and e[2].split(':')[-1] == FULL_SPEED: e[2] = G + 'vplus150_full_speed_light_mp'; c += 1; log['ai'].append([rel, 'Full Speed button (1.5.0)', 'x1.5', 'x1.15'])
    inf = 0
    for a, g in SPEED_ALIGN.items():
        try: rel, at = _veh_tabs(a); grel, gt = _veh_tabs(g)
        except SystemExit: continue
        if len(at) < 2 or len(gt) < 2: continue
        for k in ('speed_max', 'acceleration', 'deceleration'):
            m, i, gm, gi = _mv(at[0], k), _mv(at[1], k), _mv(gt[0], k), _mv(gt[1], k)
            v = r4(gi[2] * m[2] / gm[2])
            if i[2] != v: log['ai'].append([rel + ' (Infantry build)', 'moving_ext/%s (same standard as the German transports, 1.5.0)' % k, i[2], v]); i[2] = v; inf += 1
    print('mobility: full speed swapped on %d vehicles, %d Infantry Mod values' % (c, inf))
RACE_CREW = {'german': 'armies\\german\\soldiers\\vehicle_crew\\vehicle_crew', 'west_german': 'armies\\west_german\\soldiers\\vehicle_crew\\vehicle_crew',
             'soviet': 'armies\\soviet\\soldiers\\tank_crew_1\\tank_crew_1', 'aef': 'armies\\aef\\soldiers\\vehicle_crew\\vehicle_crew', 'british': 'armies\\british\\soldiers\\vehicle_crew\\vehicle_crew'}
PIO_LOOK = ('armies\\german\\soldiers\\pioneer\\pioneer', 'armies\\west_german\\soldiers\\assault_pioneer\\assault_pioneer')
def crews_150():
    """Every seat in every vehicle shows a soldier of the army that owns it. OKW gets its own Pioneers (OKW engineer look) and the guns they
    build come with OKW crews. Numbers, weapons and costs are the originals'."""
    seats = 0
    for rel in sorted(set(r for _, r in races_files('ebps')) | set(changed) | set(added)):
        if not rel.startswith('ebps/'): continue
        for t in ([added[rel][1]] if rel in added else [load(rel)] + ([INFANTRY_OVERLAY[rel][1]] if rel in INFANTRY_OVERLAY else [])):
            rl = node(t, 'crew_ext', 'race_list')
            if not rl: continue
            if '/vehicles/' in rel:
                for race, info in _races(t, 'crew_ext'):
                    if race not in RACE_CREW: continue
                    for r in (child(info, 'role_list') or [0, 0, []])[2]:
                        a = child(r[2], 'animator_bp')
                        if a and re.search(r'(vehicle_crew|officer|tank_crew_\d|at_gun)$', a[2]) and ('/%s/' % race) not in a[2].replace('\\', '/') and 'props' not in a[2]:
                            log['ai'].append([rel, 'crew_ext seat of %s (1.5.0)' % race, a[2], RACE_CREW[race]]); a[2] = RACE_CREW[race]; seats += 1
            elif '/german/' in rel or '/west_german/' in rel:
                ents = [e for e in rl[2] if child(e[2], 'ext_key')]
                if any(child(e[2], 'ext_key')[2] == 'west_german' for e in ents) or not ents: continue
                d = next((e for e in ents if not child(e[2], 'ext_key')[2]), None)
                if not d: continue
                ne = copy.deepcopy(d); k = child(ne[2], 'ext_key'); k[2] = 'west_german'; ch = 0
                for r in (child(child(ne[2], 'info')[2], 'role_list') or [0, 0, []])[2]:
                    a = child(r[2], 'animator_bp')
                    if a and a[2] in OKW_LOOK: a[2] = OKW_LOOK[a[2]]; ch += 1
                if ch: rl[2].append(ne); seats += ch; log['ai'].append([rel, 'crew_ext: OKW gunners for OKW (1.5.0)', '', 'added'])
    # bail-out crews that belonged to another army
    fix = {'german': 'ger_', 'west_german': 'ger_', 'british': 'brit_', 'soviet': 'sov_', 'aef': 'aef_'}; bails = 0
    for rel in sorted(set(r for _, r in races_files('ebps')) | set(changed) | set(added)):
        if not rel.startswith('ebps/') or '/vehicles/' not in rel: continue
        for t in ([added[rel][1]] if rel in added else [load(rel)] + ([INFANTRY_OVERLAY[rel][1]] if rel in INFANTRY_OVERLAY else [])):
            for race, info in _races(t, 'recrewable_ext'):
                if race not in fix: continue
                for e in info:
                    if e[1] != 3 or not isinstance(e[2], str): continue
                    m = re.match(r'(?:.*:)?(ger|sov|brit|aef)_((?:light_)?vehicle_crew_\d_man_mp)$', e[2])
                    if not m or m[1] + '_' == fix[race]: continue
                    n = fix[race] + m[2]
                    if _src_rel(n): log['ai'].append([rel, 'bail-out crew of %s (1.5.0)' % race, e[2], n]); e[2] = G + (_okw_squad(n) if race == 'west_german' else n); bails += 1
    # OKW Pioneers and the guns they build
    OKW_LOOK[PIO_LOOK[0]] = PIO_LOOK[1]
    ps = _src_rel('pioneer_squad_mp'); pr = os.path.dirname(ps) + '/vplus150_okw_pioneer_squad_mp.rgd'; pt = _copy_file(ps, pr, True)
    for ue in node(pt, 'squad_loadout_ext', 'unit_list')[2]:
        ty = child(ue[2], 'type')
        if ty and ty[2]: ty[2] = G + _okw_entity(ty[2].split(':')[-1])
    built = []
    for gr in node(pt, 'squad_engineer_ext', 'construction_groups')[2]:
        for it in child(gr[2], 'construction_items')[2]:
            eb = child(it[2], 'ebp'); n = (eb[2] or '').split(':')[-1]
            if n not in ('howitzer_105mm_le_fh18_mp', 'pak43_88mm_at_gun_mp', 'flak_emplacement'): continue
            er = _ebps_rel(n); nn = 'vplus150_okw_' + n; nr = os.path.dirname(er) + '/' + nn + '.rgd'; et = _copy_file(er, nr, True)
            cs = node(et, 'construction_ext', 'on_construction_squad'); sq = _okw_squad(cs[2].split(':')[-1]); st = next(added[r][1] for r in added if r.endswith('/' + sq + '.rgd'))
            for ue in node(st, 'squad_loadout_ext', 'unit_list')[2]:
                ty = child(ue[2], 'type')
                if ty and ty[2] and ty[2].split(':')[-1] == n: ty[2] = G + nn
            cs[2] = G + sq; eb[2] = G + nn; built.append(nn)
            for race, info in _races(et, 'recrewable_ext'):
                for e in info:
                    if e[1] == 3 and isinstance(e[2], str) and race == 'west_german' and rgd.name(e[0]) == 'capture_squad_blueprint': e[2] = G + sq
    if len(built) != 3: raise SystemExit('1.5.0: OKW Pioneer guns %s' % built)
    a = 'army/west_german.rgd'; a = next(r for r in (os.path.relpath(h, ATTR).replace('\\', '/') for h in glob.glob(os.path.join(ATTR, 'army', '**', 'west_german.rgd'), recursive=True))); c = [0]
    def w(tab):
        for e in tab:
            if e[1] in (100, 101): w(e[2])
            elif e[1] == 3 and e[2] == 'pioneer_squad_mp': e[2] = G + 'vplus150_okw_pioneer_squad_mp'; c[0] += 1
    w(load(a)); log['ai'].append([a, 'OKW starts with OKW Pioneers (1.5.0)', 'pioneer_squad_mp', '%d places' % c[0]])
    if c[0] < 1: raise SystemExit('1.5.0: OKW start squad not found')
    hq = GH; items = node(load(hq), 'spawner_ext', 'spawn_items')
    for e in list(items[2]):
        if (child(e[2], 'squad')[2] or '').split(':')[-1] == 'pioneer_squad_mp':
            ne = copy.deepcopy(e); child(ne[2], 'squad')[2] = G + 'vplus150_okw_pioneer_squad_mp'; items[2].append(ne)
    for tab, race in ((load(ps), 'german'), (pt, 'west_german')):
        rt = node(tab, 'squad_requirement_ext', 'requirement_table')
        if rt: rt[2].append(_req_race(race))
        else: _set_req(tab, [_req_race(race)])
    ae = 'ai_economy/complete/default.rgd'
    for t in [load(ae)] + ([INFANTRY_OVERLAY[ae][1]] if ae in INFANTRY_OVERLAY else []):
        sq = node(t, 'ai_economy_bag', 'squads')
        for e in list(sq[2]):
            b = child(e[2], 'blueprint')
            if b and b[2].split(':')[-1] == 'pioneer_squad_mp': ne = copy.deepcopy(e); child(ne[2], 'blueprint')[2] = G + 'vplus150_okw_pioneer_squad_mp'; sq[2].append(ne)
    print('crews: %d seats, %d bail-out crews, OKW Pioneers build %s' % (seats, bails, built))
# ---- pages and roster views
PAGE_ICONS = {'next': 'strela2upgradeicon', 'back': 'laawabilityicon', 'special': 'm17gasmask', 'standard': 'm79upgradeicon'}   # icons in the pack's own sheet that nothing uses; redrawn by icons_150
def _icon(k): return 'ModIcons_%s_%s' % (G[:-1], PAGE_ICONS[k])
def _flag(name):
    """A hidden, free player flag (copy of the pack's own radio_silence_active flag)."""
    src = next(os.path.relpath(h, ATTR).replace('\\', '/') for h in glob.glob(os.path.join(ATTR, 'upgrade', '**', 'radio_silence_active_mp.rgd'), recursive=True))
    n = 'vplus150_' + name; r = os.path.dirname(src) + '/' + n + '.rgd'
    if r not in added: _copy_file(src, r, True)
    return n
def _req_flag(flag, present, reason):
    return [H('required_player_upgrade'), 100, [[H('$REF'), 3, 'requirements\\required_player_upgrade.lua'], [H('max_completed'), 0, 100.0], [H('reason'), 3, reason],
            [H('upgrade_name'), 3, G + flag], [H('is_present'), 2, present], [H('min_completed'), 0, 1.0]]]
def _button(name, slot, icon, title, help_, reqs, flag, on, race=None):
    """A free button on a building that only sets or clears one flag. Base: the base game's own building button flak_aa_mode_mp; the flag switch is
    the base game's player_target_action + upgrade_add / upgrade_remove (storm_delete_me_mp)."""
    r, t = _vanilla_copy('flak_aa_mode_mp', 'abilities', 'vplus150_' + name)
    b = child(t, 'ability_bag')[2]
    for k, v in (('duration_time', 0.0), ('recharge_time', 0.0), ('ui_position', slot), ('has_speech_code', False), ('refundable', False)): 
        e = child(b, k)
        if e: e[2] = v
    ui = child(b, 'ui_info')[2]; txt = _loc(title); hlp = _loc(help_.replace(' Free, buys nothing.', '')); ext = _loc('Free. Buys nothing.')
    for k, v in (('icon_name', _icon(icon)), ('icon_alternate_name', ''), ('hotkey_name', '')):
        e = child(ui, k)
        if e: e[2] = v
    for k, v in (('screen_name', txt), ('help_text', hlp)):
        e = child(ui, k); e[1] = 4; e[2] = v
    for k in ('help_text_alternate', 'screen_name_alternate', 'extra_text', 'extra_text_alternate'):
        e = child(ui, k)
        if e: e[1] = 4; e[2] = hlp if k.startswith('help') else (txt if k.startswith('screen') else ext)
    rq = [_req_flag(f, p, 'usage_and_display') for f, p in reqs] + ([_req_race(race)] if race else [])
    child(b, 'requirements')[2] = rq
    st = rgd.load(next(iter(glob.glob(os.path.join(VANILLA_ATTR, 'abilities', '**', 'storm_delete_me_mp.rgd'), recursive=True))))[1]
    pta = copy.deepcopy(node(st, 'ability_bag', 'action_list', 'start_self_actions', 'player_target_action')); sub = child(pta[2], 'subactions')
    sub[2] = [e for e in sub[2] if rgd.name(e[0]) == ('upgrade_add' if on else 'upgrade_remove')]; child(sub[2][0][2], 'upgrade')[2] = G + flag
    al = child(b, 'action_list')[2]; child(al, 'start_self_actions')[2] = [pta]
    e = child(al, 'end_self_actions')
    if e: e[2] = []
    _renum(t); return G + 'vplus150_' + name
def _give_abilities(brel, names):
    t = added[brel][1] if brel in added else load(brel); ab = child(t, 'ability_ext')
    if not ab:
        ab = copy.deepcopy(child(rgd.load(os.path.join(VANILLA_ATTR, _ebps_rel('heavy_armor_support_mp')))[1], 'ability_ext')); child(ab[2], 'abilities')[2] = []; t.append(ab)
    for n in names: child(ab[2], 'abilities')[2].append([H('ability'), 3, n])
    log['ai'].append([brel, 'ability_ext: page / view buttons (1.5.0)', '', ', '.join(x.split(':')[-1] for x in names)])
SLOTS = (11, 12, 13, 14, 21, 22, 23, 24, 31, 32)
SPECIAL_150 = {   # V+ squads that filled Tech 1 up to 1.3.46, now the V+ Special Infantry view (no commander lock)
    'german': ('ger_panzergrenadier_squad_rifle_section_mp', 'ger_panzergrenadier_squad_mg_section_mp', 'ger_panzergrenadier_antitank_section_mp', 'ostruppen_squad_rifle_section_mp',
               'ostruppen_squad_mg_section_mp', 'ostruppen_antitank_section_mp', 'assault_grenadier_squad_mp', 'stormtrooper_squad_mp'),
    'west_german': ('volksgrenadier_squad_rifle_section_mp', 'volksgrenadier_squad_mg_section_mp', 'volksgrenadier_antitank_section_mp', 'panzerfusilier_rifle_section_mp', 'panzerfusilier_mg_section_mp',
                    'panzerfusilier_antitank_section_mp', 'ss_panzergrenadier_rifle_section_mp', 'ss_panzergrenadier_mg_section_mp', 'ss_panzergrenadier_antitank_section_mp',
                    'ss_assault_panzergrenadier_section_mp', 'ss_stormtrooper_section_mp'),
    'soviet': ('sov_conscript_squad_rifle_section_mp', 'sov_conscript_squad_mg_section_mp', 'sov_conscript_antitank_mp', 'sov_guard_squad_rifle_section_mp', 'sov_guard_squad_mg_section_mp',
               'sov_guard_antitank_section_mp', 'sov_airborne_rifle_section_mp', 'sov_airborne_mg_section_mp', 'sov_airborne_antitank_section_mp', 'sov_conscript_assault_section_mp', 'shock_troops_mp'),
    'british': ('brit_rifle_squad_rifle_section_mp', 'brit_rifle_squad_mg_section_mp', 'brit_rifle_squad_at_section_mp', 'brit_para_rifle_section_mp', 'brit_para_mg_section_mp', 'brit_paratrooper_antitank_mp',
                'dragoon_rifle_section_mp', 'dragoon_mg_section_mp', 'dragoon_at_section_mp', 'tommy_smg_squad_mp', 'commando_squad_mp'),
    'aef': ('aef_rifle_squad_rifle_section_mp', 'aef_rifle_squad_mg_section_mp', 'aef_rifleman_antitank_section_mp', 'aef_para_squad_rifle_section_mp', 'aef_para_squad_mg_section_mp',
            'aef_paratrooper_antitank_section_mp', 'aef_cavalry_rifle_section_mp', 'aef_cavalry_mg_section_mp', 'aef_cavalry_antitank_section_mp', 'ranger_squad_mp', 'ranger_shotgun_squad_mp'),
}
T4_PAGE1 = ('panzer_iv_stubby_squad_mp', 'stug_iii_e_squad_mp', 'panzer_iv_squad_mp', 'stug_iii_squad_mp', 'hetzer_squad_mp', 'jagdpanzer_tank_destroyer_squad_mp', 'ostwind_squad_mp', 'brummbar_squad_mp', 'panther_squad_mp', 'tiger_squad_mp')
T4_PAGE2 = ('king_tiger_squad_mp', 'elefant_tank_destroyer_squad_mp', 'jagdtiger_td_squad_mp', 'sturmtiger_squad_mp', 'command_king_tiger_squad_mp')
def _sq_tab(n):
    r = next((r for r in added if r.endswith('/' + n + '.rgd')), None)
    return (r, added[r][1]) if r else (_src_rel(n), load(_src_rel(n)))
def _add_req(tab, reqs):
    rt = node(tab, 'squad_requirement_ext', 'requirement_table')
    if rt: rt[2].extend(reqs)
    else: _set_req(tab, reqs)
def pages_150():
    """Page 1 / page 2 where a building has more units than buttons, and Standard / V+ Special Infantry views in Tech 1. The buttons are free and
    only switch a hidden flag; every unit button is shown for its own view and page only (requirement reason 'display', as the base game does
    for the M8 Greyhound), so what is already in production and what the AI may build is not touched."""
    if os.environ.get('VPLUS_PAGES', '1') != '1': return
    log_ = []
    bld = {'german': POSTS['german'], 'soviet': POSTS['soviet'], 'british': POSTS['british'], 'aef': os.path.dirname(POSTS['aef']) + '/' + USF_INF_BLD + '.rgd'}
    sold = collections.Counter()
    for rel in set(r for _, r in races_files('ebps')) | set(added):
        t = added[rel][1] if rel in added else (changed[rel][1] if rel in changed else None)
        if t is None: t = rgd.load(os.path.join(ATTR if os.path.exists(os.path.join(ATTR, rel)) else VANILLA_ATTR, rel))[1]
        it = node(t, 'spawner_ext', 'spawn_items')
        if it and '/buildings/' in rel and (os.path.exists(os.path.join(ATTR, rel)) or rel in added):
            for n in {(child(e[2], 'squad')[2] or '').split(':')[-1] for e in it[2]}: sold[n] += 1
    def own(n):
        """Squad name safe to put page rules on: the squad itself, or a copy when another building sells it too."""
        if sold[n] <= 1: return n, n
        r, _ = _sq_tab(n); nn = 'vplus150_pg_' + n; _copy_file(r, os.path.dirname(r) + '/' + nn + '.rgd', True); return n, nn
    ai0 = []
    for key, brel in bld.items():
        t = added[brel][1] if brel in added else load(brel); items = node(t, 'spawner_ext', 'spawn_items'); tmpl = copy.deepcopy(items[2][0]); out = []; btn = []
        view = _flag('view_' + key) if SPECIAL_VIEW else None
        for race in (('german', 'west_german') if key == 'german' else (key,)):
            rq_race = race if key == 'german' else None
            std = []
            for e in items[2]:
                n = (child(e[2], 'squad')[2] or '').split(':')[-1]
                if not n: continue
                _, st = _sq_tab(n); rt = node(st, 'squad_requirement_ext', 'requirement_table')
                rc = [child(x[2], 'race')[2] for x in (rt[2] if rt else []) if rgd.name(x[0]) == 'required_race']
                if key == 'german' and race not in rc: continue
                std.append((child(e[2], 'ui_position')[2], n))
            std = [n for _, n in sorted(std)]
            for kind, names in (('std', std),) + ((('spc', SPECIAL_150[race]),) if SPECIAL_VIEW else ()):
                paged = len(names) > 10; per = 9 if paged else 10; pg = _flag('page_%s_%s' % (kind, race)) if paged else None
                for i, n in enumerate(names):
                    if kind == 'std': _, nn = own(n); _, st = _sq_tab(nn)
                    else:
                        r0 = _src_rel(n); nn = 'vplus150_sp_' + n; st = _copy_file(r0, os.path.dirname(r0) + '/' + nn + '.rgd', True)
                        keep = [x for x in (node(st, 'squad_requirement_ext', 'requirement_table') or [0, 0, []])[2] if rgd.name(x[0]) == 'required_player_upgrade' and child(x[2], 'upgrade_name')[2].startswith('battle_phase_')]
                        _set_req(st, copy.deepcopy(keep) + ([_req_race(race)] if rq_race else [])); ai0.append(nn)
                    _add_req(st, ([_req_flag(view, kind == 'spc', 'display')] if view else []) + ([_req_flag(pg, i >= per, 'display')] if paged else []))
                    ne = copy.deepcopy(tmpl); child(ne[2], 'squad')[2] = (G if any(r.endswith('/' + nn + '.rgd') for r in added) or os.path.exists(os.path.join(ATTR, _src_rel(nn) or 'x')) and not glob.glob(os.path.join(VANILLA_ATTR, 'sbps', '**', nn + '.rgd'), recursive=True) else '') + nn
                    child(ne[2], 'ui_position')[2] = SLOTS[i % per if paged else i]; out.append(ne)
                if paged:
                    vr = [(view, kind == 'spc')] if view else []; what = 'Standard Infantry' if kind == 'std' else 'V+ Special Infantry'
                    btn.append(_button('next_%s_%s' % (kind, race), 32, 'next', 'Next Page (page 1 of 2)', '%s, page 1 of 2. Shows page 2. Free, buys nothing.' % what, vr + [(pg, False)], pg, True, rq_race))
                    btn.append(_button('back_%s_%s' % (kind, race), 32, 'back', 'Previous Page (page 2 of 2)', '%s, page 2 of 2. Goes back to page 1. Free, buys nothing.' % what, vr + [(pg, True)], pg, False, rq_race))
                log_.append('%s %s %d%s' % (race, kind, len(names), ' (2 pages)' if paged else ''))
        if view: btn.append(_button('view_special_' + key, 33, 'special', 'Show V+ Special Infantry', 'You are looking at: Standard Infantry. Switches this list to the V+ Special Infantry. Free, buys nothing.', [(view, False)], view, True))
        if view: btn.append(_button('view_standard_' + key, 33, 'standard', 'Show Standard Infantry', 'You are looking at: V+ Special Infantry. Switches this list back to the Standard Infantry. Free, buys nothing.', [(view, True)], view, False))
        items[2][:] = out
        if btn: _give_abilities(brel, btn)
    # German Tech 4
    t4 = 'ebps/races/german/buildings/base_building/schweres_kriegswerk_mp.rgd'; items = node(load(t4), 'spawner_ext', 'spawn_items'); pg = _flag('page_t4'); by = {(child(e[2], 'squad')[2] or '').split(':')[-1]: e for e in items[2]}
    if set(by) != set(T4_PAGE1 + T4_PAGE2): raise SystemExit('1.5.0: Tech 4 list changed: %s' % (set(by) ^ set(T4_PAGE1 + T4_PAGE2)))
    out = []
    for i, n in enumerate(T4_PAGE1 + T4_PAGE2):
        _, nn = own(n); _, st = _sq_tab(nn); two = n in T4_PAGE2; _add_req(st, [_req_flag(pg, two, 'display')])
        e = by[n]
        if nn != n: child(e[2], 'squad')[2] = G + nn
        child(e[2], 'ui_position')[2] = SLOTS[i - len(T4_PAGE1) if two else i]; out.append(e)
    items[2][:] = out
    _give_abilities(t4, [_button('next_t4', 33, 'next', 'Next Page (page 1 of 2)', 'Tanks, page 1 of 2. Shows page 2. Free, buys nothing.', [(pg, False)], pg, True),
                         _button('back_t4', 33, 'back', 'Previous Page (page 2 of 2)', 'Tanks, page 2 of 2. Goes back to page 1. Free, buys nothing.', [(pg, True)], pg, False)])
    # the AI keeps building the standard infantry only (preference 0, the same entry the Infantry Mod uses for tanks)
    ae = 'ai_economy/complete/default.rgd'
    for t in [load(ae)] + ([INFANTRY_OVERLAY[ae][1]] if ae in INFANTRY_OVERLAY else []):
        sq = node(t, 'ai_economy_bag', 'squads')
        for n in ai0: sq[2].append([H('squad_utility'), 100, [[H('per_unit_scale'), 0, 0.0], [H('blueprint'), 3, G + n], [H('utility_random_range_offset'), 0, -1.0], [H('utility'), 0, 0.0], [H('per_unit_scale_historical'), 0, 0.0]]])
    print('pages:', '; '.join(log_), '; Tech 4 %d (2 pages)' % len(T4_PAGE1 + T4_PAGE2))
def icons_150():
    """Draws the page and view icons over four icons of the pack's own icon sheet that nothing uses."""
    from PIL import Image, ImageDraw, ImageFont
    src = glob.glob(os.path.join(SRC, 'data', 'ui', 'assets', 'textures', '*_i1.dds'))[0]; art_src = os.path.join(MERGE, 'sheet_i1.dds') if UNIFORMS else src; gfx = open(glob.glob(os.path.join(SRC, 'data', 'ui', 'bin', '*.gfx'))[0] if not UNIFORMS else os.path.join(MERGE, 'sheet.gfx'), 'rb').read()
    o = 8 + (5 + 4 * (gfx[8] >> 3) + 7) // 8 + 4; sub = {}; sym = {}
    while o < len(gfx):
        h = struct.unpack_from('<H', gfx, o)[0]; o += 2; t, l = h >> 6, h & 63
        if l == 63: l = struct.unpack_from('<I', gfx, o)[0]; o += 4
        d = gfx[o:o + l]; o += l
        if t == 1008: c = struct.unpack('<HHHHHH', d); sub[c[0]] = c[2:]
        if t == 76:
            q = 2
            for _ in range(struct.unpack_from('<H', d, 0)[0]): c = struct.unpack_from('<H', d, q)[0]; e = d.index(b'\0', q + 2); sym[d[q + 2:e].decode().split('_')[-1]] = c; q = e + 1
        if t == 0: break
    b = bytearray(open(art_src, 'rb').read())
    if UNIFORMS:
        b, gfx = sheet_167(b, gfx, sub, sym); gp = os.path.join(MOD, 'data', 'ui', 'bin'); os.makedirs(gp, exist_ok=True); open(os.path.join(gp, os.path.basename(glob.glob(os.path.join(SRC, 'data', 'ui', 'bin', '*.gfx'))[0])), 'wb').write(gfx)
    W = struct.unpack_from('<I', b, 16)[0]
    def f(s):
        for n in ('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 'DejaVuSans-Bold.ttf', 'arialbd.ttf', 'arial.ttf'):
            try: return ImageFont.truetype(n, s)
            except OSError: pass
        return ImageFont.load_default(s)
    def art(k):
        S = 256; im = Image.new('RGBA', (S, S), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
        page = k in ('next', 'back'); d.rounded_rectangle((8, 8, S - 8, S - 8), 34, fill=(24, 58, 84, 255) if page else ((92, 66, 14, 255) if k == 'special' else (52, 62, 46, 255)), outline=(235, 235, 225, 255), width=8)
        w = (250, 250, 245, 255)
        if page:
            pts = [(60, 100), (138, 100), (138, 62), (206, 124), (138, 186), (138, 148), (60, 148)]
            if k == 'back': pts = [(S - x, y) for x, y in pts]
            d.polygon([(x, y - 22) for x, y in pts], fill=w); d.text((S / 2, 206), '1 / 2' if k == 'next' else '2 / 2', font=f(56), fill=w, anchor='mm')
        else:
            d.text((S / 2, 92), 'V+' if k == 'special' else 'STD', font=f(104 if k == 'special' else 84), fill=(255, 214, 92, 255) if k == 'special' else w, anchor='mm')
            for y, sgn in ((172, 1), (212, -1)):
                x0, x1 = (56, 200) if sgn > 0 else (200, 56); d.line((x0, y, x1 - sgn * 18, y), fill=w, width=13); d.polygon([(x1, y), (x1 - sgn * 32, y - 22), (x1 - sgn * 32, y + 22)], fill=w)
        return im.resize((64, 64), Image.LANCZOS)
    def dxt5(px):   # 16 rgba tuples -> 16 bytes
        al = [p[3] for p in px]; a0, a1 = max(al), min(al)
        if a0 == a1: ab = bytes([a0, a1]) + b'\0' * 6
        else:
            lv = [a0, a1] + [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)]; bits = 0
            for i, a in enumerate(al): bits |= min(range(8), key=lambda j: abs(lv[j] - a)) << (3 * i)
            ab = bytes([a0, a1]) + bits.to_bytes(6, 'little')
        vis = [p[:3] for p in px if p[3] > 8] or [p[:3] for p in px]
        hi = max(vis, key=lambda c: c[0] * 3 + c[1] * 6 + c[2]); lo = min(vis, key=lambda c: c[0] * 3 + c[1] * 6 + c[2])
        to = lambda c: (c[0] >> 3) << 11 | (c[1] >> 2) << 5 | c[2] >> 3; un = lambda v: ((v >> 11) * 255 // 31, (v >> 5 & 63) * 255 // 63, (v & 31) * 255 // 31)
        c0, c1 = to(hi), to(lo)
        if c0 < c1: c0, c1 = c1, c0
        A, B = un(c0), un(c1); pal = [A, B, tuple((2 * x + y) // 3 for x, y in zip(A, B)), tuple((x + 2 * y) // 3 for x, y in zip(A, B))]; bits = 0
        if c0 != c1:
            for i, p in enumerate(px): bits |= min(range(4), key=lambda j: sum((u - v) ** 2 for u, v in zip(pal[j], p[:3]))) << (2 * i)
        return ab + struct.pack('<HHI', c0, c1, bits)
    from PIL import Image as _I
    import io
    whole = _I.open(io.BytesIO(bytes(b))).convert('RGBA')
    jobs = []; k_size = lambda p, w, h: p.size == (w, h)
    for k, n in PAGE_ICONS.items():
        if k in ('special', 'standard') and not SPECIAL_VIEW: continue   # their places now hold Allied officer pictures
        jobs.append((n, art(k)))
    jobs += [(n, _I.open(f_).convert('RGBA')) for n, f_ in uniform_pictures()]
    for n, pic in jobs:
        x1, y1, x2, y2 = sub[sym[n]]; whole.paste((0, 0, 0, 0), (x1, y1, x2, y2)); whole.paste(pic if k_size(pic, x2 - x1, y2 - y1) else pic.resize((x2 - x1, y2 - y1)), (x1, y1))
        for by in range(y1 // 4, (y2 + 3) // 4):
            for bx in range(x1 // 4, (x2 + 3) // 4):
                px = [whole.getpixel((min(bx * 4 + i % 4, whole.width - 1), min(by * 4 + i // 4, whole.height - 1))) for i in range(16)]
                off = 128 + (by * ((W + 3) // 4) + bx) * 16; b[off:off + 16] = dxt5(px)
    out = os.path.join(MOD, 'data', 'ui', 'assets', 'textures', os.path.basename(src)); os.makedirs(os.path.dirname(out), exist_ok=True); open(out, 'wb').write(bytes(b))
# ---------------- 1.5.1: four tech phases, no doctrines, engineer defences, OKW soldiers ----------------
V151 = os.environ.get('VPLUS_151', '1') == '1'
SPECIAL_VIEW = os.environ.get('VPLUS_SPECIAL_VIEW', '0') == '1'   # the V+ / STD roster button belongs to 1.6.1
OKW_CAMO = 'armies\\west_german\\soldiers\\volksgrenadier\\volksgrenadier'   # the Volksgrenadier look for every OKW crew
BRIT_T3 = 'vplus151_brit_platoon_support_mp'
def _tab(rel): return added[rel][1] if rel in added else load(rel)
def _bld(name): return next((r for r in added if r.endswith('/' + name + '.rgd')), None) or _ebps_rel(name)
def _spawn_entry(rel, squad):
    return next((e for e in node(_tab(rel), 'spawner_ext', 'spawn_items')[2] if (child(e[2], 'squad')[2] or '').split(':')[-1] == squad), None)
def _spawn_move(src, dst, squad, slot, keep=True):
    """Moves a unit from one tech building to another (full version only, unless keep is off)."""
    if src not in added and keep: infantry_keep(src)
    if dst not in added and keep: infantry_keep(dst)
    e = _spawn_entry(src, squad)
    if e is None: raise SystemExit('1.5.1: %s is not sold in %s' % (squad, src))
    if src != dst:
        node(_tab(src), 'spawner_ext', 'spawn_items')[2].remove(e); node(_tab(dst), 'spawner_ext', 'spawn_items')[2].append(e)
    child(e[2], 'ui_position')[2] = slot
    log['ai'].append([dst, 'spawn_items: %s from %s (1.5.1 tech phase)' % (squad, os.path.basename(src)[:-4]), '', slot])
def _renumber_slots(rel, order):
    items = node(_tab(rel), 'spawner_ext', 'spawn_items'); have = {(child(e[2], 'squad')[2] or '').split(':')[-1]: e for e in items[2]}
    if set(have) - set(order) - {''}: raise SystemExit('1.5.1: %s also sells %s' % (rel, set(have) - set(order)))
    items[2][:] = [have[n] for n in order]
    for i, n in enumerate(order): child(have[n][2], 'ui_position')[2] = SLOTS[i] if i < len(SLOTS) else 33
ARTY_SHARE = ('howitzer_105mm_gun_barrage_mp', 'howitzer_105mm_victor_target_gun_mp', 'howitzer_105mm_airburst_barrage_mp', 'm7b1_priest_m2a1_105mm_barrage_mp',
              'sexton_spg_25_pounder_barrage_mp', 'sexton_spg_25_pounder_airburst_mp')
def howitzers_restore():
    """Artillery as in the original V5 pack: during a barrage the gun's own weapon is switched off (one shot at a time), the ML-20 and B-4 keep their
    1 m main weapon, turning and lifting speeds of the original (1.4.4 heavy turning kept). One repair: the barrage weapons of the leFH 18, Priest and
    Sexton had lost share_parent_anim. With it a barrage weapon moves the gun's own barrel: the base game has it on every one of these guns, and the
    original has it on the ML-20, B-4 and pack howitzer, which is why those looked right and the leFH 18 did not."""
    idx = {os.path.basename(r)[:-4]: r for r in all_used_weapons()}
    for w in ARTY_SHARE:
        e = node(load(idx[w]), 'weapon_bag', 'behaviour', 'share_parent_anim')
        log['ai'].append([idx[w], 'behaviour/share_parent_anim (the barrage lifts the gun barrel, 1.5.1)', e[2], True]); e[2] = True
    txt = _loc('Fires %d high explosive shells at a point target.' % ARTY_SALVO); n = 0
    for f in sorted(glob.glob(os.path.join(ATTR, 'abilities', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); b = os.path.basename(rel)[:-4]
        if not b.startswith(ARTY_ABIL_151 + ARTY_SALVO_ABIL): continue
        t = load(rel); aa = node(t, 'ability_bag', 'action_list', 'start_target_actions', 'artillery_attack')
        if not aa: continue
        if not child(aa[2], 'disable_parent_hardpoint')[2]: raise SystemExit('artillery: %s would fire two weapons at once' % b)
        h = node(t, 'ability_bag', 'ui_info', 'help_text')
        if child(aa[2], 'num_salvo')[2] == ARTY_SALVO and str(h[2]).endswith(':12'): h[2] = txt; n += 1
    print('artillery: original setup, %d barrage weapons follow the barrel, %d texts' % (len(ARTY_SHARE), n))
def artillery_151():
    """Howitzers aim like the base game again: the gun itself (parent weapon) stays on the target during a barrage, the barrage weapons carry no
    barrel animation of their own. With the old way (1.4.2) the leFH 18 went straight to cooldown without a shot; the ML-20 with this setup fired
    normally in the 22 Dec test game. Barrel lift 15 and traverse 5 degrees per second. Range, damage, shells and reload unchanged."""
    if RESTORE: return howitzers_restore()
    ab = wp = 0; par = {}
    idx = {os.path.basename(r)[:-4]: r for r in all_used_weapons()}
    for g_ in ARTY_151:
        rel = _ebps_rel(g_); t = load(rel); hp = node(t, 'combat_ext', 'hardpoints')[2]
        def ws(e):
            out = []
            def f(tab):
                for x in tab:
                    if x[1] in (100, 101): f(x[2])
                    elif rgd.name(x[0]) == 'weapon' and isinstance(x[2], str) and x[2]: out.append(x[2].split(':')[-1])
            f(e[2]); return out
        for e in hp:
            p = child(e[2], 'parent_hardpoint')
            if not p or p[2] < 1: continue
            for w in ws(e):
                if w not in idx: continue
                wt = load(idx[w])
                for k in ('track_vertical', 'track_vertical_speed', 'track_horizontal', 'track_horizontal_speed'):
                    a = node(wt, 'weapon_bag', 'anim_table', k)
                    if a and a[2]: a[2] = ''; wp += 1
                for q in ws(hp[int(p[2]) - 1]):
                    if q not in idx: continue
                    pt = load(idx[q]); lo, hi = node(pt, 'weapon_bag', 'range', 'min'), node(pt, 'weapon_bag', 'range', 'max')
                    if hi[2] <= 1.0:
                        lo[2] = node(wt, 'weapon_bag', 'range', 'min')[2]; hi[2] = node(wt, 'weapon_bag', 'range', 'max')[2]
                        log['ai'].append([idx[q], 'weapon_bag/range (the gun follows its own barrage, 1.5.1)', 1.0, hi[2]])
                    par[q] = hi[2]
                    for x in (wt, pt):
                        for k, v in (('speed_vertical', 15.0), ('speed_horizontal', 5.0)):
                            s = node(x, 'weapon_bag', 'tracking', 'normal', k)
                            if s and g_ not in ARTY_SELF and s[2] != v: s[2] = v
    for f in sorted(glob.glob(os.path.join(ATTR, 'abilities', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        if not os.path.basename(rel).startswith(ARTY_ABIL_151): continue
        d = node(load(rel), 'ability_bag', 'action_list', 'start_target_actions', 'artillery_attack', 'disable_parent_hardpoint')
        if d and d[2]: d[2] = False; ab += 1; log['ai'].append([rel, 'artillery_attack/disable_parent_hardpoint (1.5.1)', True, False])
    print('artillery: %d barrages, %d barrel links back to the base-game way, guns %s' % (ab, wp, sorted(par)))
ARTY_151 = ('howitzer_105mm_le_fh18_mp', 'okw_howitzer_105mm_le_fh18_mp', 'm1937_152mm_ml_20_artillery_mp', 'm1931_203mm_b-4_howitzer_artillery_mp', 'm7b1_priest_mp', 'sexton_spg_mp')
ARTY_SELF = ('m7b1_priest_mp', 'sexton_spg_mp')   # keep their own turning speeds
ARTY_ABIL_151 = ('howitzer_105mm_', 'ml_20_152mm_', 'b4_203mm_', 'm7b1_priest_105mm_', 'sexton_spg_25_')
def pack_howitzer_151():
    """75 mm pack howitzer: its main gun is a short-range direct-fire gun, so it cannot follow a barrage. The barrage weapons are back to the
    original V+ aiming (no added barrel animation, original turning speed and fire cone)."""
    for r in [x for x in all_used_weapons() if os.path.basename(x).startswith('pack_howitzer_75mm_') and '_direct' not in x]:
        h = os.path.join(ATTR, r)
        if not os.path.exists(h): continue
        o = rgd.load(h)[1]; t = load(r)
        for p in (('anim_table', 'track_vertical'), ('anim_table', 'track_vertical_speed'), ('anim_table', 'track_horizontal'), ('anim_table', 'track_horizontal_speed'),
                  ('tracking', 'fire_cone_angle'), ('tracking', 'normal', 'speed_vertical'), ('tracking', 'normal', 'speed_horizontal')):
            a, b = node(t, 'weapon_bag', *p), node(o, 'weapon_bag', *p)
            if a and b and a[2] != b[2]: log['ai'].append([r, '/'.join(p) + ' (original V+ value again, 1.5.1)', a[2], b[2]]); a[2] = b[2]
def phases_151():
    """HQ: starting units and trucks. Tech 1 infantry, Tech 2 team weapons, Tech 3 light vehicles and light tanks, Tech 4 medium and heavy tanks
    and self-propelled guns, the same for all five factions. The British get their missing fourth tech building."""
    P = 'ebps/races/%s/buildings/base_building/'
    g3, g4 = P % 'german' + 'hintere_panzerwerk_mp.rgd', P % 'german' + 'schweres_kriegswerk_mp.rgd'
    for n in ('panzer_iv_stubby_squad_mp', 'stug_iii_e_squad_mp'): _spawn_move(g3, g4, n, 33)
    s3, s4 = P % 'soviet' + 'motorpool_mp.rgd', P % 'soviet' + 'tank_depot_mp.rgd'
    _spawn_move(s4, s3, 't-70m_mp', 23); _spawn_move(s4, s4, 'vplus148_soviet_sherman_squad_mp', 32)
    a3, a4 = P % 'aef' + 'armored_rifle_command_mp.rgd', P % 'aef' + 'armor_command_mp.rgd'
    _spawn_move(a4, a3, 'm8a1_hmc_squad_mp', 24); _spawn_move(a3, a4, 'm7b1_priest_squad_mp', 21)
    # British: Tech 1 infantry, Tech 2 team weapons (old Company Weapons building), Tech 3 light vehicles (new building), Tech 4 tanks
    b1, b2, b4 = POSTS['british'], P % 'british' + 'british_building_1_mp.rgd', P % 'british' + 'british_building_2_mp.rgd'
    infantry_keep(b4)
    b3 = os.path.dirname(b2) + '/' + BRIT_T3 + '.rgd'; t = _copy_file(b2, b3, True)
    node(t, 'requirement_ext', 'requirement_table', 'required_not', 'requirement_table', 'required_structure', 'structure_name')[2] = G + BRIT_T3
    ui = child(t, 'ui_ext')
    for k, txt in (('screen_name', 'Platoon Support Command Post'), ('help_text', 'The Platoon Support CP orders in light armor and vehicles to assist the infantry.')):
        e = child(ui[2], k); e[1] = 4 if e[1] not in (1, 4) else e[1]; e[2] = _loc(txt)
    child(ui[2], 'hotkey_name')[2] = 'P'
    for e in node(t, 'type_ext', 'unit_type_list')[2]:
        if e[2] == 'barracks': e[2] = 'motor_pool_light'
        elif e[2] == 'brit_building_1_built': e[2] = ''
    c = node(t, 'cost_ext', 'time_cost', 'cost')
    for k, v in (('munition', 10.0), ('fuel', 10.0)):
        e = child(c[2], k)
        if e: e[2] = v
    light = ['dodge_wc51_50cal_squad_mp', 'universal_carrier_squad_mp', 'm3_halftrack_squad_mp', 'aef_halftrack_squad_mp', 'm15a1_aa_halftrack_squad_mp', 'aec_armoured_car_squad_mp', 'm5a1_stuart_squad_mp', 'valentine_observation_mp']
    team = ['british_machine_gun_squad_mp', 'british_m2hb_squad_mp', 'brit_2_inch_mortar_team_mp', 'brit_3_inch_mortar_team_mp', 'brit_4.2_inch_mortar_team_mp', 'brit_6_pounder_at_gun_squad_mp', 'z_battery_launcher_squad_mp', 'brit_75mm_pack_howitzer_mp', 'brit_land_mattress_launcher_squad_mp']
    i3 = node(t, 'spawner_ext', 'spawn_items'); i3[2][:] = [e for e in i3[2] if (child(e[2], 'squad')[2] or '').split(':')[-1] in light]
    _spawn_move(b4, b3, 'valentine_observation_mp', 33)
    i2 = node(load(b2), 'spawner_ext', 'spawn_items'); i2[2][:] = [e for e in i2[2] if (child(e[2], 'squad')[2] or '').split(':')[-1] not in light]
    for n in team[:5]: _spawn_move(b1, b2, n, 33, False)
    _renumber_slots(b3, light); _renumber_slots(b2, team)
    k4 = node(INFANTRY_OVERLAY[b4][1], 'spawner_ext', 'spawn_items'); k4[2][:] = [e for e in k4[2] if (child(e[2], 'squad')[2] or '').split(':')[-1] not in light]   # Infantry Mod: its tank building without the light vehicles
    for i, e in enumerate(k4[2]): child(e[2], 'ui_position')[2] = SLOTS[i]
    ty = node(load(b1), 'type_ext', 'unit_type_list')   # production tabs: Tech 1 first, then team weapons, light vehicles, tanks
    for r, old, new in ((b1, 'motor_pool_light', 'barracks'), (b2, 'barracks', 'armory'), (b4, 'armory', 'motor_pool_heavy')):
        for e in node(load(r), 'type_ext', 'unit_type_list')[2]:
            if e[2] == old: log['ai'].append([r, 'type_ext unit type (production tab, 1.5.1)', old, new]); e[2] = new
    ar = next(os.path.relpath(h, ATTR).replace('\\', '/') for h in glob.glob(os.path.join(ATTR, 'army', '**', 'british.rgd'), recursive=True)); at = load(ar)
    tabs = node(at, '0xaa8be387', '0x2ac6672f'); ger = node(load(ar.replace('british', 'german')), '0xaa8be387', '0x2ac6672f')
    if tabs and ger and len(tabs[2]) < len(ger[2]): tabs[2].append(copy.deepcopy(ger[2][-1])); log['ai'].append([ar, 'fifth production tab (1.5.1)', '', 'motor_pool_heavy'])
    lst = node(at, '0xaa8be387', '0x1d01c610', '0x17dac9fe')
    if lst: ne = copy.deepcopy(lst[2][0]); ne[2] = G + BRIT_T3; lst[2].append(ne)
    print('phases: British Tech 2 %d, Tech 3 %d; German Tech 3 %d' % (len(i2[2]), len(i3[2]), len(node(load(g3), 'spawner_ext', 'spawn_items')[2])))
RESEARCH = {   # new research -> (copied from, name, text, slot, races, cost)
    'air_german': ('doctrine_combined_arms_mp', 'Luftwaffe Support', 'Opens the Stuka strikes, reconnaissance, cluster bombs and the paratrooper drop of this tower.', 1, ('german', 'west_german'), dict(manpower=300.0, fuel=30.0)),
    'air_soviet': ('doctrine_combined_arms_mp', 'Red Air Force Support', 'Opens the IL-2 strikes, reconnaissance, cluster bombs and the paratrooper drop of this tower.', 1, ('soviet',), dict(manpower=300.0, fuel=30.0)),
    'air_aef': ('doctrine_combined_arms_mp', 'USAAF Support', 'Opens the P-47 strikes, reconnaissance, cluster bombs and the paratrooper drop of this tower.', 1, ('aef',), dict(manpower=300.0, fuel=30.0)),
    'air_british': ('doctrine_combined_arms_mp', 'RAF Support', 'Opens the Typhoon strikes, reconnaissance, cluster bombs and the paratrooper drop of this tower.', 1, ('british',), dict(manpower=300.0, fuel=30.0)),
    'guns_german': ('doctrine_fire_superiority_mp', 'Heavy Corps Artillery', 'The off-map barrages of this tower change to 150mm and 210mm guns.', 2, ('german', 'west_german'), dict(manpower=300.0, munition=60.0)),
    'guns_soviet': ('doctrine_fire_superiority_mp', 'High Command Artillery', 'The off-map barrages of this tower change to 152mm and 203mm guns.', 2, ('soviet',), dict(manpower=300.0, munition=60.0)),
    'guns_aef': ('doctrine_fire_superiority_mp', 'Divisional Artillery', 'The off-map barrages of this tower change to 155mm and 240mm guns.', 2, ('aef',), dict(manpower=300.0, munition=60.0)),
    'guns_british': ('doctrine_fire_superiority_mp', 'Royal Artillery', 'The off-map barrages of this tower change to 5.5-inch and 7.2-inch guns.', 2, ('british',), dict(manpower=300.0, munition=60.0)),
    'signals': ('doctrine_intelligence', 'Signals Intelligence', 'Command points come in 25% faster, enemy radio is decrypted and Radio Silence can be ordered.', 3, (), dict(manpower=250.0, fuel=20.0)),
    'logistics': ('doctrine_logistics_mp', 'Logistics', 'Better ammunition supply: soldiers, guns and vehicles fire faster but aim a little worse.', 4, (), dict(manpower=250.0, munition=30.0)),
    'specialization': ('doctrine_specialization_mp', 'Specialization', 'Better training: soldiers, guns and vehicles aim better and reload 10% faster, but fire shorter bursts.', 5, (), dict(manpower=250.0, munition=30.0)),
    'war_bonds': ('doctrine_war_bonds_mp', 'War Bonds', 'Munitions income +5%, fuel income +10%.', 6, (), dict(manpower=300.0))}
def _req_any(reqs, reason='usage_and_display'):
    return [H('required_any_in_list'), 100, [[H('$REF'), 3, 'requirements\\required_any_in_list.lua'], [H('reason'), 3, reason], [H('requirements'), 101, reqs]]]
def _req_race_r(race, reason='usage_and_display'): return [H('required_race'), 100, [[H('race'), 3, race], [H('$REF'), 3, 'requirements\\required_race.lua'], [H('reason'), 3, reason]]]
def _req_phase(n): return [H('required_player_upgrade'), 100, [[H('$REF'), 3, 'requirements\\required_player_upgrade.lua'], [H('max_completed'), 0, 100.0], [H('reason'), 3, 'usage'],
            [H('upgrade_name'), 3, 'battle_phase_%d_mp' % n], [H('is_present'), 2, True], [H('min_completed'), 0, 1.0]]]
def _req_structure(name, reason='usage', done=True):
    return [H('required_structure'), 100, [[H('required_structure_count'), 1, 1], [0x32b06ed6, 2, done], [H('$REF'), 3, 'requirements\\required_structure.lua'],
            [H('structure_name'), 3, name], [H('reason'), 3, reason], [H('check_team'), 2, False]]]
def doctrines_151():
    """No doctrine choice any more. Units and engineer buildings lose the doctrine lock (tech building and battle phase stay), the passive
    doctrines and the support powers become normal research in the Communications Tower. Nothing excludes anything else."""
    new = {}
    for k, (src, name, txt, slot, races, cost) in RESEARCH.items():
        sr = 'upgrade/%s.rgd' % src; nr = 'upgrade/vplus151_research_%s.rgd' % k; t = _copy_file(sr, nr, True); b = child(t, 'upgrade_bag')[2]; new[k] = G + 'vplus151_research_' + k
        ui = child(b, 'ui_info')[2]
        for f, v in (('screen_name', _loc(name)), ('help_text', _loc(txt)), ('extra_text', _loc('Research'))):
            e = child(ui, f)
            if e: e[1] = 4; e[2] = v
        child(b, 'ui_position')[2] = slot
        for f in ('local_max_limit', 'global_max_limit'):
            e = child(b, f)
            if e: e[2] = 1.0
        rq = child(b, 'requirements'); rl = [_req_race_r(r) for r in races]
        rq[2] = ([_req_any(rl)] if len(rl) > 1 else rl)
        tc = child(b, 'time_cost')
        ts = child(tc[2], 'time_seconds'); ts[2] = 30.0
        cc = child(tc[2], 'cost')
        for f, v in cost.items():
            e = child(cc[2], f)
            if e: e[2] = v
            else: cc[2].append([H(f), 0, v])
        if src in ('doctrine_combined_arms_mp', 'doctrine_fire_superiority_mp'): child(b, 'actions')[2] = []   # the old income bonus made the choice a must
        log['ai'].append([nr, 'research (1.5.1), from ' + src, '', name])
    race_of = lambda t: [x for x in ('german', 'soviet', 'aef', 'british') if x in t]
    MAP = {'doctrine_combined_arms_mp': 'air', 'doctrine_fire_superiority_mp': 'guns', 'doctrine_static_war_mp': 'air', 'doctrine_intelligence': 'signals', 'doctrine_logistics_mp': 'logistics', 'doctrine_specialization_mp': 'specialization'}
    st = collections.Counter(); used = set()
    def is_doc(e): 
        u = child(e[2], 'upgrade_name') if e[1] == 100 and rgd.name(e[0]) == 'required_player_upgrade' else None
        return u[2].split(':')[-1] if u and isinstance(u[2], str) and u[2].split(':')[-1].startswith('doctrine_') else None
    def races_in(tab, out):
        for e in tab:
            if e[1] in (100, 101): races_in(e[2], out)
            elif rgd.name(e[0]) == 'race' and isinstance(e[2], str) and e[2]: out.append(e[2])
        return out
    def drop(tab):   # unit / building: take the lock out
        n = 0
        for e in list(tab):
            if e[1] not in (100, 101): continue
            if is_doc(e): tab.remove(e); n += 1; continue
            k = rgd.name(e[0]); m = drop(e[2]); n += m
            if m and k.startswith('required_') and not any(rgd.name(x[0]).startswith('required_') for q in e[2] if q[1] in (100, 101) for x in q[2]): tab.remove(e)
        return n
    def swap(tab, races):   # support power: the matching research
        n = 0
        for i, e in enumerate(tab):
            if e[1] not in (100, 101): continue
            d = is_doc(e)
            if not d: n += swap(e[2], races); continue
            m = MAP.get(d)
            if m in ('air', 'guns'):
                rs = [r for r in ('german', 'soviet', 'aef', 'british') if r in races] or ['german', 'soviet', 'aef', 'british']
                es = []
                for r in rs: c = copy.deepcopy(e); child(c[2], 'upgrade_name')[2] = new['%s_%s' % (m, r)]; es.append(c); used.add(m)
                tab[i] = es[0] if len(es) == 1 else _req_any(es, child(e[2], 'reason')[2])
            elif m: child(e[2], 'upgrade_name')[2] = new[m]; used.add(m)
            else: tab[i] = None
            n += 1
        tab[:] = [x for x in tab if x is not None]; return n
    for f in sorted(glob.glob(os.path.join(ATTR, '**', '*.rgd'), recursive=True)) + sorted({os.path.join(ATTR, r) for r in list(added) + list(changed) if not os.path.exists(os.path.join(ATTR, r))}):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); top = rel.split('/')[0]
        if top not in ('sbps', 'ebps', 'abilities', 'upgrade') or os.path.basename(rel).startswith('doctrine_'): continue
        if rel not in added and rel not in changed and b'doctrine_' not in open(f, 'rb').read(): continue
        for t in [_tab(rel)] + ([INFANTRY_OVERLAY[rel][1]] if rel in INFANTRY_OVERLAY else []):
            root = {'sbps': ('squad_requirement_ext', 'requirement_table'), 'ebps': ('requirement_ext', 'requirement_table'), 'abilities': ('ability_bag', 'requirements'), 'upgrade': ('upgrade_bag', 'requirements')}[top]
            rt = node(t, *root)
            if not rt: continue
            n = swap(rt[2], races_in(rt[2], [])) if top == 'abilities' else drop(rt[2])
            if n: st[top] += 1; log['ai'].append([rel, 'doctrine lock (1.5.1)', 'doctrine', 'research' if top == 'abilities' else 'removed'])
    tw = _ebps_rel('communications_tower_mp')
    for t in [load(tw)] + ([INFANTRY_OVERLAY[tw][1]] if tw in INFANTRY_OVERLAY else []):
        su = node(t, 'upgrade_ext', 'standard_upgrades'); tm = su[2][0]; keep = [e for e in su[2] if not (e[2] or '').split(':')[-1].startswith('doctrine_')]
        su[2][:] = keep + [[tm[0], tm[1], v] for v in new.values()]
        for f, txt in (('help_text', 'Research, reconnaissance, air strikes and off-map artillery.'),):
            e = child(child(t, 'ui_ext')[2], f); e[1] = 4 if e[1] not in (1, 4) else e[1]; e[2] = _loc(txt)
    for h in glob.glob(os.path.join(ATTR, 'army', '**', '*.rgd'), recursive=True):
        rel = os.path.relpath(h, ATTR).replace('\\', '/'); r = os.path.basename(rel)[:-4].replace('west_', ''); order = ['air_' + r, 'guns_' + r, 'signals', 'logistics', 'specialization', 'war_bonds']; it = iter(order)
        def fix(tab):
            for e in tab:
                if e[1] in (100, 101): fix(e[2])
                elif e[1] == 3 and isinstance(e[2], str) and e[2].split(':')[-1].startswith('doctrine_'): e[2] = new[next(it)]
        fix(load(rel))
    # a battle phase where the doctrine was the only lock
    for n, p in (('m1_75mm_pack_howitzer_squad_mp', 2), ('brit_75mm_pack_howitzer_mp', 2), ('sdkfz_251_wurfrahmen_40_halftrack_squad_mp', 2), ('sapper_squad_demolition_mp', 2)):
        _add_req(load(_src_rel(n)), [_req_phase(p)]); log['ai'].append([_src_rel(n), 'battle phase instead of the doctrine (1.5.1)', '', p])
    print('doctrines removed:', dict(st), 'research:', len(new), 'used', sorted(used))
def okw_look_151():
    """OKW drivers, gunners and gun crews: Volksgrenadier model."""
    n = 0; volks = 'armies\\west_german\\soldiers\\volksgrenadier\\volksgrenadier'
    for rel in sorted(set(r for _, r in races_files('ebps')) | set(changed) | set(added)):
        if not rel.startswith('ebps/'): continue
        b = os.path.basename(rel)
        for t in ([added[rel][1]] if rel in added else [load(rel)] + ([INFANTRY_OVERLAY[rel][1]] if rel in INFANTRY_OVERLAY else [])):
            for race, info in _races(t, 'crew_ext'):
                if race != 'west_german': continue
                for r in (child(info, 'role_list') or [0, 0, []])[2]:
                    a = child(r[2], 'animator_bp')
                    if a and a[2] == volks: a[2] = OKW_CAMO; n += 1
            if '/soldiers/' in rel and ('crew' in b or b.startswith('vplus149_okw_')):
                a = node(t, 'entity_blueprint_ext', 'animator')
                if a and a[2] == volks: log['ai'].append([rel, 'animator (OKW crew look, 1.5.1)', a[2], OKW_CAMO]); a[2] = OKW_CAMO; n += 1
    print('OKW crew look: %d soldiers' % n)
def okw_blueprints_151():
    """Raketenwerfer, le.IG 18 and the other guns that are OKW units by origin: the unit itself has the OKW crew, Ostheer buys a copy with an Ostheer
    crew. Before, only a copy had the OKW crew, so a gun spawned or captured under its own name still showed Ostheer soldiers."""
    n = 0
    wp = 'ebps/races/german/buildings/base_building/dolch_aktionen_mp.rgd'
    for rel in [r for r in list(added) if os.path.basename(r).startswith('vplus149_okw_') and r.startswith('sbps/races/west_german/')]:
        name = os.path.basename(rel)[len('vplus149_okw_'):-4]; src = os.path.dirname(rel) + '/' + name + '.rgd'
        if _spawn_entry(wp, name) is None: continue
        a, b = node(load(src), 'squad_loadout_ext', 'unit_list'), node(added[rel][1], 'squad_loadout_ext', 'unit_list')
        a[2], b[2] = b[2], a[2]
        ra, rb = node(load(src), 'squad_requirement_ext', 'requirement_table'), node(added[rel][1], 'squad_requirement_ext', 'requirement_table')
        ra[2], rb[2] = rb[2], ra[2]; n += 1
        log['ai'].append([src, 'OKW crew on the OKW unit itself, Ostheer crew on the copy sold to Ostheer (1.5.1)', '', os.path.basename(rel)])
    print('OKW guns with their own crew: %d' % n)
def _defence(src, new, finalize=True, hp=None, cost=None, time=None, reqs=(), name=None, text=None):
    """Copy of an existing defence building with its own lock, price and health."""
    r = _ebps_rel(src); nr = os.path.dirname(r) + '/' + new + '.rgd'; t = _copy_file(r, nr, finalize)
    rq = child(t, 'requirement_ext')
    if not rq: raise SystemExit('1.5.1: %s has no requirement_ext' % src)
    child(rq[2], 'requirement_table')[2] = list(reqs)
    if hp: child(child(t, 'health_ext')[2], 'hitpoints')[2] = hp
    tc = node(t, 'cost_ext', 'time_cost')
    if time: child(tc[2], 'time_seconds')[2] = time
    for k, v in (cost or {}).items(): child(child(tc[2], 'cost')[2], k)[2] = v
    for k, v in (('screen_name', name), ('help_text', text)):
        if v: e = child(child(t, 'ui_ext')[2], k); e[1] = 4; e[2] = _loc(v)
    log['ai'].append([nr, 'engineer defence (1.5.1), from ' + src, '', new]); return nr, t
def _pit_squad(src_ent, ent, new):
    """The unit that a finished mortar pit becomes: the base game's own wrapper squad, pointing at the new pit."""
    r = 'sbps/races/british/team_weapons/mortar_team_3_inch/brit_3_inch_mortar_team_mp.rgd'
    d_, base = rgd.load(os.path.join(VANILLA_ATTR, r)); t = copy.deepcopy(base); _renum(t); child(t, 'pbgid')[2] = new_id()
    k = 0
    for ue in node(t, 'squad_loadout_ext', 'unit_list')[2]:
        ty = child(ue[2], 'type') if ue[1] in (100, 101) else None
        if ty and ty[2] == src_ent: ty[2] = G + ent; k += 1
    if k != 1: raise SystemExit('1.5.1: mortar pit squad')
    added[os.path.dirname(r) + '/' + new + '.rgd'] = (d_, t); return G + new
def _pit_clean(t):
    """The base game's pit also lists orders that need British commander regiments nobody has here: greyed buttons for ever. They are left out."""
    keep = ('brit_3_inch_mortar_emplacement_barrage_mp', 'brit_3_inch_mortar_emplacement_barrage_single_mp', 'brit_3_inch_mortar_emplacement_smoke_barrage_mp')
    ab = node(t, 'ability_ext', 'abilities'); ab[2][:] = [e for e in ab[2] if e[2] in keep]
    up = node(t, 'upgrade_ext', 'standard_upgrades'); up[2][:] = [e for e in up[2] if e[2] in ('ability_lock_out_mortar_emplacement_slot_1_default_loaded', 'mortar_pit_second_mortar')]
    if len(ab[2]) != 3 or len(up[2]) != 2: raise SystemExit('1.5.1: mortar pit buttons')
def pit_mortars_151():
    """The pit's two mortars get the shell of the V+ 81 mm mortar (damage 162-324, same burst size, same cover rules). Without this they would keep the
    base game's 80 damage. Barrage reach like the V+ mortars; own fire stays short (25-85 m, 6 s)."""
    d = 'weapon/british/explosive_weapons/mortar/'; src = load('weapon/axis/explosive_weapons/mortar/grw34_81mm_mortar_barrage_mp.rgd'); n = 0
    hi = node(src, 'weapon_bag', 'range', 'max')[2]
    for i in (1, 2):
        for k in ('auto_light_he_mp', 'barrage_light_he_mp'):
            r = d + 'brit_3_inch_mortar_%d_%s.rgd' % (i, k); b = child(load(r), 'weapon_bag')[2]; s_ = child(src, 'weapon_bag')[2]
            for part in ('damage', 'deflection', 'penetration', 'area_effect', 'cover_table'):
                a, o = child(b, part), child(s_, part)
                a[2] = copy.deepcopy(o[2]); _renum(a[2])
            if k.startswith('barrage'): node(load(r), 'weapon_bag', 'range', 'max')[2] = hi
            log['ai'].append([r, 'mortar pit: V+ 81mm shell (1.5.1)', 80.0, '162-324']); n += 1
    for a in ('brit_3_inch_mortar_emplacement_barrage_mp', 'brit_3_inch_mortar_emplacement_barrage_single_mp', 'brit_3_inch_mortar_emplacement_smoke_barrage_mp'):
        r = next(os.path.relpath(h, VANILLA_ATTR).replace('\\', '/') for h in glob.glob(os.path.join(VANILLA_ATTR, 'abilities', '**', a + '.rgd'), recursive=True))
        e = node(load(r), 'ability_bag', 'range'); log['ai'].append([r, 'range (V+ mortar reach, 1.5.1)', e[2], hi]); e[2] = hi
    for i in (1, 2): node(load(d + 'brit_3_inch_mortar_%d_barrage_smoke_mp.rgd' % i), 'weapon_bag', 'range', 'max')[2] = hi
    bm = next((added[r][1] for r in added if r.endswith('/mortar/vplus164_bunker_mortar_mp.rgd')), None)   # the mortar inside the concrete bunker: the same shell
    if bm:
        b = child(bm, 'weapon_bag')[2]; s_ = child(src, 'weapon_bag')[2]
        for part in ('damage', 'deflection', 'penetration', 'area_effect', 'cover_table'): a, o = child(b, part), child(s_, part); a[2] = copy.deepcopy(o[2]); _renum(a[2])
    print('mortar pit: %d weapons, barrage reach %g' % (n, hi))
def _menu(tab, items, menu='advanced'):
    """Sets the items of the build menu: [(slot, building), ...]. Existing buttons that are not listed keep their place unless the slot is taken."""
    gr = next(g_ for g_ in node(tab, 'squad_engineer_ext', 'construction_groups')[2] if child(g_[2], 'construction_menu')[2] == menu)
    its = child(gr[2], 'construction_items'); tm = its[2][0]; out = []
    for slot, b in items:
        e = copy.deepcopy(tm); child(e[2], 'ebp')[2] = (G + b) if (_bld(b) in added or not os.path.exists(os.path.join(VANILLA_ATTR, _bld(b)))) else b; child(e[2], 'ui_position')[2] = slot; out.append(e)
    its[2][:] = out
def engineers_151():
    """Every faction's engineers get their own set of defences. All come from buildings that already work in the base game or in V+; each needs a tech
    building, so the defences follow the four phases. Slot 12 of the German engineers changes to a bunker when Tech 1 stands."""
    T = {'german': ('bereich_festung_mp', 'dolch_aktionen_mp', 'hintere_panzerwerk_mp', 'schweres_kriegswerk_mp'), 'soviet': ('barracks_mp', 'weapon_support_center_mp', 'motorpool_mp', 'tank_depot_mp'),
         'aef': (G + USF_INF_BLD, 'company_weapons_pool_mp', 'armored_rifle_command_mp', 'armor_command_mp'), 'british': ('brit_forward_hq_mp', 'british_building_1_mp', G + BRIT_T3, 'british_building_2_mp')}
    st = lambda race, k: _req_structure(T[race][k - 1])
    # locks of the defences that were behind a doctrine
    for n, reqs in (('bunker_mp', [st('german', 1)]), ('pak_41_55mm_pit_mp', [st('german', 2)]), ('pak43_88mm_at_gun_mp', [_req_phase(3), st('german', 2)]), ('vplus150_okw_pak43_88mm_at_gun_mp', [_req_phase(3), st('german', 2)]),
                    ('howitzer_105mm_le_fh18_mp', [_req_phase(2), st('german', 2)]), ('vplus150_okw_howitzer_105mm_le_fh18_mp', [_req_phase(2), st('german', 2)]),
                    ('machine_gun_nest_mp', [st('soviet', 1)]), ('72-k-25mm_flak_emplacement_mp', [st('soviet', 2)]), ('m1937_152mm_ml_20_artillery_mp', [_req_phase(2), st('soviet', 2)]), ('m1931_203mm_b-4_howitzer_artillery_mp', [_req_phase(3), st('soviet', 2)]),
                    ('aef_mg_nest', [st('aef', 1)]), ('aef_bofors_40mm_autocannon_mp', [st('aef', 2)]),
                    ('british_bunker_starting_position_mp', [st('british', 1)]), ('brit_bofors_40mm_autocannon_mp', [st('british', 2)]), ('brit_17_pounder_pit_mp', [_req_phase(3), st('british', 2)])):
        r = _bld(n)
        for t in ([_tab(r)] + ([INFANTRY_OVERLAY[r][1]] if r in INFANTRY_OVERLAY else [])): child(child(t, 'requirement_ext')[2], 'requirement_table')[2] = copy.deepcopy(reqs)
        log['ai'].append([r, 'requirement: tech building / battle phase (1.5.1)', 'doctrine', '%d rules' % len(reqs)])
    after = st('german', 1)   # the special buildings have their own menu now, the Tech 1 button stays as in the original
    # Ostheer: concrete
    _defence('concrete_bunker_commander_mp', 'vplus151_ost_concrete_bunker_mp', hp=1400.0, reqs=[copy.deepcopy(after)], name='Concrete MG Bunker', text='Concrete bunker with an MG 42 gunner and room for two squads. The strongest and slowest Ostheer defence.')
    _defence('concrete_repair_bunker_commander_mp', 'vplus151_ost_repair_bunker_mp', hp=1400.0, reqs=[st('german', 3)], name='Concrete Repair Bunker', text='Concrete bunker with mechanics who repair vehicles nearby. Has no weapon.')
    # OKW: garrison bunker, mortar pit, flak
    _defence('bunker_westgerman_mp', 'vplus151_okw_bunker_mp', hp=700.0, cost=dict(manpower=100.0), reqs=[copy.deepcopy(after)], name='Field Bunker', text='Log bunker for one squad. An MG 42 can be added.')
    mr, mt = _defence('brit_3_inch_mortar_emplacement', 'vplus151_okw_mortar_pit_mp', hp=1000.0, reqs=[st('german', 2)], name='81mm Mortar Pit', text='Dug-in 81mm mortar with an OKW crew. Fires on its own and on order; a second mortar can be added.')
    for e in node(mt, 'crew_ext', 'race_list')[2]:
        for r in (child(child(e[2], 'info')[2], 'role_list') or [0, 0, []])[2]:
            a = child(r[2], 'animator_bp')
            if a: a[2] = OKW_CAMO
    _pit_clean(mt); node(mt, 'construction_ext', 'on_construction_squad')[2] = _pit_squad('brit_3_inch_mortar_emplacement', 'vplus151_okw_mortar_pit_mp', 'vplus151_okw_mortar_pit_squad_mp')
    fr, ft = _defence('flak_emplacement_mp', 'vplus151_okw_flak_emplacement_mp', reqs=[st('german', 2)])
    fs = next(added[r][1] for r in added if r.endswith('/vplus149_okw_flak_emplacement.rgd'))
    for ue in node(fs, 'squad_loadout_ext', 'unit_list')[2]:
        ty = child(ue[2], 'type') if ue[1] in (100, 101) else None
        if ty and ty[2] and ty[2].split(':')[-1] in ('vplus150_okw_flak_emplacement', 'flak_emplacement'): ty[2] = G + 'vplus151_okw_flak_emplacement_mp'
    node(ft, 'construction_ext', 'on_construction_squad')[2] = G + 'vplus149_okw_flak_emplacement'
    # Ostheer flak emplacement (the original Pioneers had it; 1.5.1 test builds had dropped it)
    ofr, oft = _defence('flak_emplacement_mp', 'vplus151_ost_flak_emplacement_mp', reqs=[st('german', 2)])
    osr = _src_rel('flak_emplacement'); osn = os.path.dirname(osr) + '/vplus151_ost_flak_emplacement.rgd'; ost_ = _copy_file(osr, osn, True); k = 0
    for ue in node(ost_, 'squad_loadout_ext', 'unit_list')[2]:
        ty = child(ue[2], 'type') if ue[1] in (100, 101) else None
        if ty and ty[2] and ty[2].split(':')[-1] in ('flak_emplacement', 'flak_emplacement_mp'): ty[2] = G + 'vplus151_ost_flak_emplacement_mp'; k += 1
    if k != 1: raise SystemExit('1.5.1: Ostheer flak emplacement squad (%d)' % k)
    node(oft, 'construction_ext', 'on_construction_squad')[2] = G + 'vplus151_ost_flak_emplacement'
    # Soviet, US, British
    _defence('repair_station_mp', 'vplus151_sov_repair_station_mp', hp=600.0, cost=dict(manpower=150.0, munition=45.0), reqs=[_req_structure('barracks_mp', 'usage_and_display'), st('soviet', 3)], name='Repair Station', text='Field workshop: four mechanics repair vehicles nearby. Has no weapon.')
    child(node(load(_bld('barracks_mp')), 'requirement_ext', 'requirement_table', 'required_not')[2], 'reason')[2] = 'usage_and_display'   # its button makes room once the Barracks stands
    _defence('dshk_38_commander_machine_gun_nest_mp', 'vplus151_sov_garrison_nest_mp', hp=700.0, cost=dict(manpower=100.0), reqs=[st('soviet', 1)], name='Garrison Nest', text='Sandbag nest for one squad. A DShK 38 heavy machine gun can be added.')
    _defence('fighting_position_mp', 'vplus151_usf_fighting_position_mp', cost=dict(manpower=100.0, munition=20.0), reqs=[st('aef', 1)], name='Fighting Position', text='Dug-in position for one squad.')
    br, bt = _defence('brit_3_inch_mortar_emplacement', 'vplus151_brit_mortar_pit_mp', hp=1000.0, reqs=[st('british', 2)], name='3-Inch Mortar Pit', text='Dug-in 3-inch mortar. Fires on its own and on order; a second mortar can be added.')
    _pit_clean(bt); node(bt, 'construction_ext', 'on_construction_squad')[2] = _pit_squad('brit_3_inch_mortar_emplacement', 'vplus151_brit_mortar_pit_mp', 'vplus151_brit_mortar_pit_squad_mp')
    mg = load('upgrade/' + next(os.path.basename(h) for h in glob.glob(os.path.join(ATTR, 'upgrade', '**', 'bunker_mg42_addition_mp.rgd'), recursive=True))) if os.path.exists(os.path.join(ATTR, 'upgrade', 'bunker_mg42_addition_mp.rgd')) else load(next(os.path.relpath(h, ATTR).replace('\\', '/') for h in glob.glob(os.path.join(ATTR, 'upgrade', '**', 'bunker_mg42_addition_mp.rgd'), recursive=True)))
    node(mg, 'upgrade_bag', 'time_cost', 'cost', 'manpower')[2] = 50.0   # only the OKW field bunker uses it
    # the howitzers cost nothing because the doctrine was their price; now they are paid like the other emplacements
    for n, m, a in (('howitzer_105mm_le_fh18_mp', 200.0, 60.0), ('vplus150_okw_howitzer_105mm_le_fh18_mp', 200.0, 60.0), ('m1937_152mm_ml_20_artillery_mp', 250.0, 75.0), ('m1931_203mm_b-4_howitzer_artillery_mp', 350.0, 100.0)):
        c = node(_tab(_bld(n)), 'cost_ext', 'time_cost', 'cost')
        for k, v in (('manpower', m), ('munition', a)): e = child(c[2], k); log['ai'].append([_bld(n), 'cost %s (1.5.1, was free behind the doctrine)' % k, e[2], v]); e[2] = v
    # the US HQ button only shows while the HQ is gone
    child(node(load(_bld('rifle_command_mp')), 'requirement_ext', 'requirement_table', 'required_not')[2], 'reason')[2] = 'usage_and_display'
    # build menus
    base = [(11, 'communications_tower_mp'), (12, 'bereich_festung_mp'), (13, 'dolch_aktionen_mp'), (14, 'hintere_panzerwerk_mp'), (21, 'schweres_kriegswerk_mp')]
    ost = base + [(22, 'bunker_mp'), (23, 'pak_41_55mm_pit_mp'), (24, 'pak43_88mm_at_gun_mp'), (31, 'vplus151_ost_flak_emplacement_mp'), (32, 'howitzer_105mm_le_fh18_mp'), (33, 'rally_point_mp')]
    okw = base + [(22, 'bunker_mp'), (23, 'pak_41_55mm_pit_mp'), (24, 'vplus150_okw_pak43_88mm_at_gun_mp'), (31, 'vplus151_okw_flak_emplacement_mp'), (32, 'vplus150_okw_howitzer_105mm_le_fh18_mp'), (33, 'rally_point_mp')]
    sov = [(11, 'communications_tower_mp'), (12, 'barracks_mp'), (13, 'weapon_support_center_mp'), (14, 'motorpool_mp'), (21, 'tank_depot_mp'), (22, 'machine_gun_nest_mp'), (23, '72-k-25mm_flak_emplacement_mp'), (24, 'm1937_152mm_ml_20_artillery_mp'), (31, 'm1931_203mm_b-4_howitzer_artillery_mp'), (32, 'rally_point_mp')]
    usf = [(11, 'communications_tower_mp'), (12, USF_INF_BLD), (13, 'company_weapons_pool_mp'), (14, 'armored_rifle_command_mp'), (21, 'armor_command_mp'), (22, 'aef_mg_nest'), (23, 'aef_bofors_40mm_autocannon_mp'), (24, 'rally_point_mp'), (33, 'rifle_command_mp')]
    ukf = [(11, 'communications_tower_mp'), (12, 'brit_forward_hq_mp'), (13, 'british_building_1_mp'), (14, BRIT_T3), (21, 'british_building_2_mp'), (22, 'british_bunker_starting_position_mp'), (23, 'brit_bofors_40mm_autocannon_mp'), (24, 'brit_17_pounder_pit_mp'), (33, 'rally_point_mp')]
    pio = _src_rel('pioneer_squad_mp'); done = []
    for name, items in (('pioneer_squad_mp', ost), ('vplus150_okw_pioneer_squad_mp', okw), ('combat_engineer_squad_mp', sov), ('rear_echelon_squad_mp', usf), ('vplus141_rear_echelon_squad_mp', usf), ('sapper_squad_mp', ukf)):
        r, t = _sq_tab(name); _menu(t, items); done.append(name); log['ai'].append([r, 'build menu (1.5.1)', '', ', '.join('%d %s' % x for x in items)])
    # Sturmpioneers: the OKW ones build the OKW defences too
    hq = 'ebps/races/german/buildings/base_building/hq/german_hq_mp.rgd'; r, t = _sq_tab('vplus_sturmpioneer_squad_mp')
    nr = os.path.dirname(r) + '/vplus151_okw_sturmpioneer_squad_mp.rgd'; d_ = added[r][0]; nt = copy.deepcopy(t); _renum(nt); child(nt, 'pbgid')[2] = new_id(); added[nr] = (d_, nt)
    _add_req(t, [_req_race('german')]); _add_req(nt, [_req_race('west_german')])
    items = node(load(hq), 'spawner_ext', 'spawn_items'); e = _spawn_entry(hq, 'vplus_sturmpioneer_squad_mp'); ne = copy.deepcopy(e); child(ne[2], 'squad')[2] = G + 'vplus151_okw_sturmpioneer_squad_mp'; items[2].append(ne)
    print('engineers:', ', '.join(done), '+ OKW Sturmpioneers'); special_engineers_151(); engineers_164(st, after)
# ---------------- 1.5.1 fixes after the 22 Dec test game ----------------
VOLKS = 'armies\\west_german\\soldiers\\volksgrenadier\\volksgrenadier'
MODEL_FIX = {   # soldier models that do not exist in the game: empty seats, blue 'missing model' cubes when the crew bails out
    'armies\\west_german\\soldiers\\vehicle_crew\\vehicle_crew': VOLKS,
    'armies\\soviet\\soldiers\\vehicle_crew\\vehicle_crew': 'armies\\soviet\\soldiers\\tank_crew_1\\tank_crew_1',
    'armies\\british\\soldiers\\_archetypes\\vehicle_crew\\vehicle_crew': 'armies\\british\\soldiers\\vehicle_crew\\vehicle_crew'}
def _all_tabs():
    for rel in sorted(set(changed) | set(added)):
        for t in ([added[rel][1]] if rel in added else [load(rel)] + ([INFANTRY_OVERLAY[rel][1]] if rel in INFANTRY_OVERLAY else [])): yield rel, t
def soldier_models_151():
    """Every OKW driver, gunner, gun crew and tank crew uses the Volksgrenadier model. 1.4.9 named an OKW 'vehicle_crew' model that the game does not
    have, so 131 vehicles had empty OKW seats and their crews bailed out as blue cubes."""
    for _, r in races_files('ebps'):   # files with a wrong model that nothing else has touched yet
        p = os.path.join(ATTR, r)
        if r not in changed and os.path.exists(p) and any(m.encode() in open(p, 'rb').read() for m in MODEL_FIX): load(r)
    n = 0
    def f(tab):
        nonlocal n
        for e in tab:
            if e[1] in (100, 101): f(e[2])
            elif e[1] == 3 and e[2] in MODEL_FIX: e[2] = MODEL_FIX[e[2]]; n += 1
    for rel, t in _all_tabs():
        if rel.startswith('ebps/'):
            k = n; f(t)
            if n != k: log['ai'].append([rel, 'soldier model that exists in the game (1.5.1)', 'missing model', n - k])
    print('soldier models repaired: %d' % n)
# ---------------- 1.5.2: cannon damage by vehicle class ----------------
# The original gives every cannon its own damage multiplier for 7 armour classes (unit types in the weapon's target table; the first match counts). V+ raised
# the health of the light vehicles, these multipliers stayed: a Panther did 37-75 damage to a half-track with 200 health. Only these multipliers change here.
# Damage, penetration, deflection, accuracy, range, health, armour, every infantry entry, every machine gun and every infantry weapon stay as they are.
CLASSES_152 = ('aef_wc51', 'm5_halftrack', 'panzer_ii_luchs', 'aef_m4a3_sherman', 'm26_pershing', 'kv_1', 'wg_jagdtiger')   # soft, light armour, light tank, medium, Tiger/Pershing, Panther/KV/Churchill, super heavy
MULT_152 = {   # 1.5.2b: the first values (up to 1.8) made two hits enough for a medium tank. Tanks are back at about the original's own damage or a little below it.
    #            soft  light l.tank med  Tiger Panther super
    'huge':                (1.00, 1.00, 0.60, 0.62, 0.65, 0.70, 0.70),   # Pak 43, 122, 128, 152 mm
    'big':                 (1.10, 1.10, 0.70, 0.80, 0.75, 0.80, 0.75),   # long 75, 17-pounder, 88, 90 mm
    'medium':              (1.00, 1.00, 0.65, 0.68, 0.62, 0.65, 0.60),   # 57 to 85 mm
    'light':               (0.95, 1.00, 0.85, 0.70, 0.70, 0.70, 0.70),   # 37, 45, 50 mm
    'taper28':             (1.90, 2.00, 1.50, 1.25, 1.20, 1.20, 1.20),   # Pak 41: small hard core, half the damage of a normal shell
    'taper55':             (1.40, 1.40, 1.00, 0.95, 0.90, 0.95, 0.90),
    'heat88':              (1.00, 1.00, 0.65, 0.65, 0.65, 0.70, 0.70),   # Raketenwerfer
    'heat105':             (0.90, 0.90, 0.60, 0.65, 0.60, 0.65, 0.60)}
# Autocannons and anti-aircraft guns, by calibre and by shell, not one value for all. dmg = damage multiplier for (soft, light armour, light tank); pen = penetration
# multiplier for (light armour, Puma, light tank if given). Light armour is 100 in front and behind, so 0.045 is 45% / 40% / 36% of the hits at short / middle / long range.
MULT_152['elefant'] = tuple(round(1.5 * x, 3) for x in MULT_152['huge'])   # the Elefant carries the Pak 43's gun, but its shell has 2/3 of the Pak 43's base damage: same result per hit as the Pak 43
AUTO_152 = {   #       explosive shell                                        armour-piercing shell (half the damage per round in the original)
    'auto20': (((1.20, 1.20, 1.00), (0.090, 0.025)), ((2.20, 2.20, 1.70), (0.110, 0.050))),   # 2 cm KwK/Flak 38, Polsten, TNSh; a 2 cm shell seldom gets through a Puma (test: at 0.045 one Flak 38 needed 170 s for a half-track, most rounds miss anyway)
    'auto25': (((1.10, 1.10, 1.00), (0.095, 0.035)), ((2.10, 2.10, 1.70), (0.120, 0.065))),   # 72-K
    'auto37': (((0.80, 0.85, 0.80), (0.090, 0.050)), ((1.65, 1.75, 1.00), (0.130, 0.080, 0.35, 0.04))),   # Ostwind, M15A1 (light tank and medium tank: a clip from behind burned out a Sherman and a Stuart in about 7 s each in the test)
    'auto40': (((0.85, 0.90, 0.80), (0.095, 0.060)), ((1.75, 1.80, 1.00), (0.140, 0.090, 0.45, 0.05)))}   # Bofors
HE_152 = re.compile(r'^(17_pounder_atg|aec_75mm|brit_6_pounder_at_gun|churchill_mk7_75mm|comet_17p_77mm|cromwell_75mm|elefant_88mm_gun|is2_d25t_122mm|jagdpanzer_iv_pak_42_75mm|jagdtiger_pak_44_128mm_gun|kv1_76mm|m10_m5_3inch_gun|m1_57mm_at_gun|m26_m3_90mm_gun|m36_m4_90mm_gun|m5_76mm_at_gun|m8_hmc_75mm|pak40_75mm|pak43_88mm_atg|panther_75mm|panzer_4_75mm|panzer_4_75mm_short|puma_50mm|sherman_firefly_76mm|sherman_m1_76mm_easy8|sherman_m1_76mm|sherman_m3_105mm|sherman_m3_75mm|stug_75mm|stug_75mm_short|su76_76mm_zis-3sh_gun|su85_d5t_85mm|t34_76mm|t34_85_zis-s-53_85mm_t34|tiger_kwk36_88mm|tiger_kwk43_88mm|valentine_75mm|zis3_76mm_m1942_at_gun)_he(_shell)?(_mp)?$')
HE_MULT_152 = (0.75, 0.60)   # explosive tank shells against soft and light armoured vehicles: were 1.0 (one shell, also a near miss within 2 m, killed every half-track)
KNOCKOUT_152 = {   # chance that one penetrating hit ends the vehicle at once whatever health is left (the original: 7 / 14 / 21 / 45 % on every tank), by vehicle
    #          light armour  l.tank medium Tiger  Panther super
    'light':  (0.040,        0.050, 0.050, 0.025, 0.025, 0.015),
    'medium': (0.060,        0.090, 0.080, 0.040, 0.040, 0.025),
    'big':    (0.090,        0.120, 0.100, 0.060, 0.060, 0.040),
    'huge':   (0.140,        0.180, 0.140, 0.080, 0.090, 0.060)}
GUNS_152 = {   # main shell -> category; the gun's other shells against armour change in the same proportion
    'pak43_88mm_atg_mp': ('huge', ('pak43_88mm_atg_apcr_mp', 'pak43_88mm_atg_ap_mp')), 'jagdtiger_pak_44_128mm_gun_mp': ('huge', ()), 'is2_d25t_122mm_mp': ('huge', ()), 'isu152_ml-20s_152mm_armor_piercing_mp': ('huge', ()),
    'panther_75mm_mp': ('big', ('panther_75mm_apcr_mp',)), 'jagdpanzer_iv_pak_42_75mm_mp': ('big', ('jagdpanzer_iv_pak_42_75mm_apcr_mp',)), '17_pounder_atg_mp': ('big', ('17_pounder_atg_apds_mp',)),
    'sherman_firefly_76mm_mp': ('big', ('sherman_firefly_76mm_apds_mp',)), 'comet_17p_77mm_hv_mp': ('big', ('comet_17p_77mm_apds_mp',)), 'tiger_kwk36_88mm_mp': ('big', ('tiger_kwk36_88mm_apcr_mp',)),
    'tiger_kwk43_88mm_mp': ('big', ('tiger_kwk43_88mm_apcr_mp',)), 'elefant_88mm_gun_mp': ('elefant', ('elefant_88mm_gun_apcr_mp',)), 'm26_m3_90mm_gun_mp': ('big', ('m26_m3_90mm_gun_apcr_mp',)), 'm36_m4_90mm_gun_mp': ('big', ('m36_m4_90mm_gun_apcr_mp',)),
    'panzer_4_75mm_mp': ('medium', ('panzer_4_75mm_apcr_mp',)), 'panzer_4_75mm_short_mp': ('medium', ('panzer_4_75mm_short_heat_mp',)), 'stug_75mm_ap_mp': ('medium', ('stug_75mm_apcr_mp',)), 'stug_75mm_short_ap_mp': ('medium', ('stug_75mm_short_heat_mp',)),
    '75mm_pak_40_mp': ('medium', ('pak40_75mm_apcr_mp', 'pak40_75mm_heat_mp')), 'm10_m5_3inch_gun_mp': ('medium', ('m10_m5_3inch_gun_apcr_mp',)), 'm5_76mm_at_gun_mp': ('medium', ('m5_76mm_at_gun_apcr_mp',)),
    'sherman_m1_76mm': ('medium', ('sherman_m1_76mm_hvap_mp',)), 'sherman_m1_76mm_easy8_mp': ('medium', ('sherman_m1_76mm_easy8_apcr_mp',)), 'sherman_m3_75mm_mp': ('medium', ('sherman_m3_75mm_apcr_mp',)),
    'cromwell_75mm_mp': ('medium', ('cromwell_75mm_apcr_mp',)), 'churchill_mk7_75mm_mp': ('medium', ('churchill_mk7_75mm_apcr_mp',)), 'valentine_75mm_mp': ('medium', ('valentine_75mm_apcr_mp',)), 'aec_75mm_ap_mp': ('medium', ('aec_75mm_apcr_mp',)),
    'kv1_76mm_ap_mp': ('medium', ('kv1_76mm_apcr_mp',)), 't34_76mm_mp': ('medium', ('t34_76mm_apcr_mp',)), 't34_85_zis-s-53_85mm_t34_mp': ('medium', ('t34_85zis-s-53_85mm_t34_apcr_mp',)), 'su85_d5t_85mm__mp': ('medium', ('su85_d5t_85mm_apcr_mp',)),
    'su76_76mm_zis-3sh_gun_mp': ('medium', ('su76_76mm_zis-3sh_gun_apcr_mp',)), 'zis3_76mm_m1942_at_gun_mp': ('medium', ('zis3_76mm_m1942_at_gun_apcr_mp',)), 'brit_6_pounder_at_gun_mp': ('medium', ('brit_6_pounder_at_gun_apcr_mp', 'brit_6_pounder_at_gun_apds_mp')),
    'm1_57mm_at_gun__mp': ('medium', ()), 'm8_hmc_75mm_heat_mp': ('medium', ()),
    'puma_50mm_mp': ('light', ('puma_50mm_apcr_mp',)), 'pak36_37mm_at_gun_mp': ('light', ('pak36_37mm_at_gun_apcr_mp', 'pak36_37mm_at_gun_heat_mp')), '53k_45mm_m1937_at_gun_mp': ('light', ('53k_45mm_m1937_at_gun_apcr_mp',)),
    't70_m1938_45mm_mp': ('light', ('t70_m1938_45mm_apcr_mp',)), 'kv-8_45mm_mp': ('light', ('kv-8_45mm_apcr_mp',)), 'm5a1_stuart_m6_37mm_mp': ('light', ()), 'm8_greyhound_m6_37mm_mp': ('light', ()),
    'pak41_28mm_apcnr_mp': ('taper28', ()), 'pak41_55mm_apcnr_mp': ('taper55', ()), 'raketenwerfer43_88mm_wg_mp': ('heat88', ()), 'leichtgeschutz_105mm_recoilless_rifle_heat_mp': ('heat105', ()), 'sherman_m3_105mm_heat_shell_mp': ('heat105', ()),
    'ostwind_flak_43_37mm_mp': ('auto37', ('ostwind_flak_43_37mm_api_mp',)), 'm15a1_halftrack_37mm_mp': ('auto37', ('m15a1_halftrack_37mm_api_mp',)), 'bofor_emplacement_40mm_autocannon': ('auto40', ('bofor_emplacement_40mm_api_autocannon_mp',)),
    'luchs_kwk38_20mm_mp': ('auto20', ('luchs_kwk38_20mm_api_mp',)), 'sdkfz_222_kwk38_20mm__mp': ('auto20', ('sdfkz_222_kwk38_20mm_api_mp',)), 'sdkfz_251_17_flak_20mm_flak38': ('auto20', ('sdkfz_251_17_flak_20mm_flak38_api_mp',)),
    'flak_emplacement_20mm': ('auto20', ('flak_emplacement_20mm_api_mp',)), '72-k_25mm_flak_emplacement_mp': ('auto25', ('72-k_25mm_flak_emplacement_api_mp',)), 't60_tnsh_20mm_flak_mp': ('auto20', ('t60_tnsh_20mm_api_mp',)),
    'centaur_aa_mk2_twin_polsten_20mm_mp': ('auto20', ('centaur_aa_mk2_twin_polsten_20mm_aa_mp', 'centaur_aa_mk2_twin_polsten_20mm_api_mp'))}
BASE_GUNS_152 = {   # base-game guns on V+ vehicles: base-game penetration (125-260) against V+ armour (1000) -> the same class table as the gun's V+ twin
    'panther_kwk42_75mm_mp': 'panther_75mm_mp', 'wg_panther_75mm_commander_mp': 'panther_75mm_mp', 'panzer_iv_kwk40_75mm_mp': 'panzer_4_75mm_mp', 'sdkfz_234_puma_kwk39_5cm_mp': 'puma_50mm_mp', 'panzer_iii_50mm_mp': 'puma_50mm_mp',
    'm10_m5_3inch_ap_gun_mp': 'm10_m5_3inch_gun_mp', 'sherman_76mm_gun': 'sherman_m1_76mm', 'sherman_76mm_hvap_gun': 'sherman_m1_76mm_hvap_mp', 't34_kv1_m1940_f-34_76mm__mp': 'kv1_76mm_ap_mp', 'hetzer_pak_39_75mm_mp': 'stug_75mm_ap_mp', 'pak40_75mm_wg_mp': '75mm_pak_40_mp'}
ROLL_152 = {   # every penetrating hit rolls; the total chance is the gun's own (2% to 11% per result, unchanged). Weights of: crew dead or out and the vehicle stays / destroyed (the crew jumps out first in 4 of 5) / brews up / explodes
    'light': (30, 9, 5, 3), 'auto': (30, 9, 5, 3), 'medium': (26, 10, 7, 5), 'big': (24, 10, 8, 7), 'huge': (22, 10, 8, 9)}
REAR_152 = {'king_tiger_sdkfz_182_mp': 120.0, 'jagdtiger_sdkfz_186_mp': 120.0, 'is-2_heavy_tank_mp': 120.0}   # were 443, 431, 567. The Command King Tiger is the same vehicle as the King Tiger
SUPER_PEN_152 = {0.5: 0.03, 0.75: 0.06, 1.0: 0.09}   # the guns that had 0 against these three, front and rear, by the gun's own value against medium tanks (75 mm / long 75 mm and 3 inch / 76, 85, 88, 90 mm and 17 pounder)
def _w_rel(n):
    for root in (ATTR, VANILLA_ATTR):
        h = glob.glob(os.path.join(root, 'weapon', '**', glob.escape(n) + '.rgd'), recursive=True)
        if h: return os.path.relpath(h[0], root).replace('\\', '/')
def guns_152():
    """See above. Also adds a 'light_vehicle' entry at the end of each table (8 light vehicles carry none of the class tags) and gives the base-game guns their V+ class table."""
    n = [0, 0, 0]; missing = []
    def apply(name, new, ratio_from=None):
        rel = _w_rel(name)
        if not rel: missing.append(name); return None
        t = load(rel); ent = {u: m for u, m in reversed(tt_entries(t))}; old = {}
        for c, v in zip(CLASSES_152, new):
            m = ent.get(c)
            if m is None: continue
            e = child(m, 'damage_multiplier'); old[c] = e[2]
            nv = v if ratio_from is None else (None if v is None else e[2] * v / ratio_from[c] if ratio_from.get(c) else None)
            if nv is None or abs(nv - e[2]) < 1e-6: continue
            nv = r4(nv); log['ai'].append([rel, 'target table/%s/damage_multiplier (1.5.2)' % c, e[2], nv]); e[2] = nv; n[0] += 1
        # untagged light vehicles count like half-tracks
        if 'm5_halftrack' in ent:
            lv = child(ent['m5_halftrack'], 'damage_multiplier')[2]; tt = node(t, 'weapon_bag', 0x919f2f95)
            if 'light_vehicle' in ent: e = child(ent['light_vehicle'], 'damage_multiplier'); e[2] = lv
            else:
                src = next(it for it in tt[2] if it[1] in (100, 101) and child(it[2], 'unit_type') and child(it[2], 'unit_type')[2] == 'm5_halftrack')
                c = copy.deepcopy(src); child(c[2], 'unit_type')[2] = 'light_vehicle'; tt[2].append(c); n[1] += 1
        return old
    def auto(name, cat, api):
        """calibre and shell; a 'puma' entry goes first because the first match counts"""
        rel = _w_rel(name)
        if not rel: missing.append(name); return
        t = load(rel); tt = node(t, 'weapon_bag', 0x919f2f95); (soft, light, ltank), (plight, ppuma, *ptank) = AUTO_152[cat][api]
        item = lambda u: next((it for it in tt[2] if it[1] in (100, 101) and child(it[2], 'unit_type') and child(it[2], 'unit_type')[2] == u), None)
        def put(it, d, pen=None):
            m = child(it[2], 0xef876010)[2]
            for k_, v in (('damage_multiplier', d), ('penetration_multiplier', pen)):
                if v is None: continue
                e = child(m, k_); u = child(it[2], 'unit_type')[2]
                if abs(e[2] - v) > 1e-6: log['ai'].append([rel, 'target table/%s/%s (1.5.2)' % (u, k_), e[2], v]); e[2] = r4(v); n[0] += 1
        if item('aef_wc51'): put(item('aef_wc51'), soft)
        if item('panzer_ii_luchs'): put(item('panzer_ii_luchs'), ltank, ptank[0] if ptank else None)
        for c_ in CLASSES_152[3:]:   # medium and heavy tanks: the explosive shell does nothing (as in the original), the armour-piercing one hardly gets through a medium tank
            if item(c_): put(item(c_), None, ptank[1] if c_ == 'aef_m4a3_sherman' and len(ptank) > 1 else 0.0)
        base = item('m5_halftrack'); put(base, light, plight)
        lv = item('light_vehicle')
        if lv: tt[2].remove(lv)
        lv = copy.deepcopy(base); child(lv[2], 'unit_type')[2] = 'light_vehicle'; tt[2].append(lv)
        pu = copy.deepcopy(base); child(pu[2], 'unit_type')[2] = 'puma'; tt[2].insert(0, pu); put(pu, light, ppuma); n[1] += 2
    for main_, (cat, others) in GUNS_152.items():
        if cat in AUTO_152:
            auto(main_, cat, 0)
            for o in others: auto(o, cat, 0 if o.endswith('_aa_mp') else 1)
            continue
        old = apply(main_, MULT_152[cat])
        if old is None: continue
        for o in others: apply(o, MULT_152[cat], ratio_from=old)
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', '*.rgd'), recursive=True)):   # explosive shells: only soft and light armoured vehicles
        nm_ = os.path.basename(f)[:-4]
        if HE_152.match(nm_): apply(nm_, HE_MULT_152 + (None,) * 5); n[2] += 1; HE_DONE_152.append(nm_)
    t = load(_ebps_rel('puma_east_german')); dup = [e for e in node(t, 'type_ext', 'unit_type_list')[2] if e[2] == '222_armored_car']   # the Ostheer Puma carried this type twice; the second becomes 'puma' like the OKW one
    if len(dup) != 2: raise SystemExit('1.5.2: puma_east_german types changed')
    dup[1][2] = 'puma'
    # two kinds of armour-piercing shell: the normal one is best against light and medium tanks, the special one (APCR, HVAP, APDS) is the answer to heavy tanks.
    # It got through more often but did half the damage, so it was never worth loading. Against heavy tanks it now does 90% of the normal shell's damage per hit
    for main_, (cat, others) in GUNS_152.items():
        rm = _w_rel(main_)
        if cat in AUTO_152 or not rm: continue
        tab_ = lambda rl: {child(it[2], 'unit_type')[2]: child(it[2], 0xef876010)[2] for it in reversed(node(load(rl), 'weapon_bag', 0x919f2f95)[2]) if it[1] in (100, 101) and child(it[2], 'unit_type')}
        avg = lambda rl: (node(load(rl), 'weapon_bag', 'damage', 'min')[2] + node(load(rl), 'weapon_bag', 'damage', 'max')[2]) / 2
        tm = tab_(rm)
        for w_ in others:
            rel = _w_rel(w_)
            if not rel or 'heat' in w_: continue
            to = tab_(rel)
            for c_ in ('m26_pershing', 'kv_1', 'wg_jagdtiger'):
                if c_ not in tm or c_ not in to: continue
                e_ = child(to[c_], 'damage_multiplier'); v = r4(0.9 * avg(rm) * child(tm[c_], 'damage_multiplier')[2] / avg(rel))
                if v > e_[2]: log['ai'].append([rel, 'target table/%s/damage_multiplier, special shell against heavy tanks (1.5.2)' % c_, e_[2], v]); e_[2] = v; n[0] += 1
            e_ = child(to['wg_jagdtiger'], 'penetration_multiplier') if 'wg_jagdtiger' in to else None; md = child(to['aef_m4a3_sherman'], 'penetration_multiplier')[2] if 'aef_m4a3_sherman' in to else 0
            v = 0.10 if md == 0.75 else 0.20 if md == 1.0 else 0.35 if md == 2.0 else 0.0
            if e_ and v > e_[2]: log['ai'].append([rel, 'target table/wg_jagdtiger/penetration_multiplier, special shell (1.5.2)', e_[2], v]); e_[2] = v; n[0] += 1
    # super heavy tanks had no weak side: nearly every gun was at 0 against them, also from behind. Now a thin rear and a small value: the front stays (nearly) closed, the rear is open
    for main_, (cat, others) in GUNS_152.items():
        if cat in AUTO_152: continue
        for w_ in (main_,) + others:
            rel = _w_rel(w_)
            if not rel: continue
            e = {child(it[2], 'unit_type')[2]: child(child(it[2], 0xef876010)[2], 'penetration_multiplier') for it in reversed(node(load(rel), 'weapon_bag', 0x919f2f95)[2]) if it[1] in (100, 101) and child(it[2], 'unit_type')}
            if 'wg_jagdtiger' not in e or 'aef_m4a3_sherman' not in e or e['wg_jagdtiger'][2] > 0: continue
            v = max([x for k_, x in SUPER_PEN_152.items() if k_ <= e['aef_m4a3_sherman'][2] + 1e-6] or [0.0])
            if v: log['ai'].append([rel, 'target table/wg_jagdtiger/penetration_multiplier (1.5.2)', 0.0, v]); e['wg_jagdtiger'][2] = r4(v); n[0] += 1
    for v_, x in REAR_152.items():
        rel = _ebps_rel(v_); a = node(load(rel), 'health_ext', 'rear_armor'); log['ai'].append([rel, 'rear armour (1.5.2)', a[2], x]); a[2] = x
    for name, twin in BASE_GUNS_152.items():
        rel, tr = _w_rel(name), _w_rel(twin)
        if not rel: missing.append(name); continue
        t, w = load(rel), load(tr); av = lambda x: (node(x, 'weapon_bag', 'damage', 'min')[2] + node(x, 'weapon_bag', 'damage', 'max')[2]) / 2; pn = lambda x: node(x, 'weapon_bag', 'penetration', 'near')[2]
        tt, src = node(t, 'weapon_bag', 0x919f2f95), node(w, 'weapon_bag', 0x919f2f95)
        have = {u for u, _ in tt_entries(t)}; dm, pm = av(w) / av(t), pn(w) / pn(t)
        for it in src[2]:
            if it[1] not in (100, 101) or not child(it[2], 'unit_type') or child(it[2], 'unit_type')[2] not in CLASSES_152 + ('light_vehicle',) or child(it[2], 'unit_type')[2] in have: continue
            c = copy.deepcopy(it); m = child(c[2], 0xef876010)[2]
            for k_, f in (('damage_multiplier', dm), ('penetration_multiplier', pm)): e = child(m, k_); e[2] = r4(e[2] * f)
            tt[2].append(c); n[2] += 1
        log['ai'].append([rel, 'class table of %s on this base-game gun, infantry part unchanged (1.5.2)' % twin, 'none', '']); BASE_DONE_152.append((name, twin))
    print('guns: %d class multipliers, %d light-vehicle entries, %d entries on base-game guns; not in the pack: %s' % (n[0], n[1], n[2], missing))
FIRE_152 = 'vplus151_flak_fire_dotdamage_mp'
def flak_hits_152():
    """1. Flak and autocannon hits get the base game's own hit effect (the original pack uses the tiny 'flak_dense_small' and the anti-tank rifle spark 'antitank_light', hardly visible).
    2. Every 40th (37/40 mm) or 80th (20/25 mm) armour-piercing round lights a small fire. That fire is the molotov's and set any tank ablaze from inside, without a penetration:
    these rounds now use a copy of it without the vehicle results. Infantry is hurt by it exactly as before."""
    n = [0, 0]
    for main_, (cat, others) in GUNS_152.items():
        if cat not in AUTO_152: continue
        for w in (main_,) + others:
            rel = _w_rel(w)
            if not rel: continue
            m = node(load(rel), 'weapon_bag', 'fx_munition_name'); big = cat in ('auto37', 'auto40')
            v = 'flak' if big else 'flak_dense' if w in ('sdkfz_251_17_flak_20mm_flak38', 'flak_emplacement_20mm', '72-k_25mm_flak_emplacement_mp', 'centaur_aa_mk2_twin_polsten_20mm_mp') else '20mmShell'
            if m[2] != v: log['ai'].append([rel, 'hit effect (1.5.2)', m[2], v]); m[2] = v; n[0] += 1
    src = _w_rel('molotov_cocktail_dotdamage_mp'); t = _copy_file(src, os.path.dirname(src) + '/' + FIRE_152 + '.rgd', True)
    def crits(tab):
        r = []
        for y in tab:
            if y[1] in (100, 101): r += crits(y[2])
            elif rgd.name(y[0]) == 'critical': r.append(str(y[2]).split(':')[-1])
        return r
    cut = 0
    for a in (node(t, 'weapon_bag', 'damage', 'on_penetrated_actions'), node(t, 'weapon_bag', 'deflection', 'on_deflected_actions')):
        for x in [x for x in (a[2] if a else []) if x[1] in (100, 101) and any(c.startswith('vehicle_') for c in crits([x]))]: a[2].remove(x); cut += 1
    if cut != 2 or any(c.startswith('vehicle_') for c in crits(t)): raise SystemExit('1.5.2: molotov fire changed (%d)' % cut)
    def swap(tab):
        k = 0
        for y in tab:
            if y[1] in (100, 101): k += swap(y[2])
            elif rgd.name(y[0]) == 'dot_weapon' and str(y[2]).endswith(':molotov_cocktail_dotdamage_mp'): y[2] = G + FIRE_152; k += 1
        return k
    for main_, (cat, others) in GUNS_152.items():
        if cat not in AUTO_152: continue
        for w in (main_,) + others:
            rel = _w_rel(w); pr = rel and node(load(rel), 'weapon_bag', 'projectile', 'projectile')
            if not pr or not str(pr[2]).startswith(G): continue
            h = 'ebps/projectile/' + pr[2].split(':')[-1] + '.rgd'
            if swap(added[h][1] if h in added else load(h)): log['ai'].append([h, 'fire of the armour-piercing flak round (1.5.2)', 'molotov_cocktail_dotdamage_mp', FIRE_152]); n[1] += 1
    print('flak: %d hit effects, %d armour-piercing rounds with the fire that spares vehicles' % tuple(n))
TEAM_HOLD_152 = 'british_mortar_hold_fire_mp'   # base game: the gun stops picking targets by itself, an ordered attack or barrage still works. V+'s mortar pits already use it
NOT_UNITS_152 = re.compile(r'plane|typhoon|il-?_?2|p47|stuka|ju52|glider|goliath|recon_hawker|test')
EXIT_TWIN_152 = {   # vehicle without its own crew list -> vehicle whose crew squads it uses, squad that comes back when it is manned again
    'puma_sdkfz_234_mp': ('puma_east_german', 'armored_car_sdkfz_234_squad_mp'), 'zis_6_supply_truck_mp': ('zis_6_transport_mp', G + 'vplus141_zis_6_supply_truck_mp'), 'universal_carrier_resupply_mp': ('universal_carrier_mp', G + 'vplus141_universal_carrier_resupply'),
    'm3_halftrack_resupply_mp': ('m3_halftrack_mp', G + 'vplus141_m3_halftrack_squad__resupply_mp'), 'opel_blitz_supply_truck_west_german_mp': ('opel_blitz_supply_truck_mp', G + 'vplus141_opel_blitz_squad_mp'), 'dodge_wc51_ambulance_mp': ('dodge_wc51_mp', G + 'vplus141_dodge_wc51_ambulance_squad_mp'),
    'opel_blitz_truck': ('opel_blitz_supply_truck_mp', 'opel_blitz_squad_mp'), 'panther_sdkfz_171_ausf_g_mp': ('panther_sdkfz_171_mp', None), 'panzer_iv_sdkfz_ausf_j_mp': ('panzer_iv_sdkfz_161_mp', None),
    'm21_mortar_halftrack_mp': ('m21_halftrack_81mm_mortar_mp', None), 'm3_halftrack_assault_mp': ('m3_halftrack_mp', G + 'vplus148_m3_halftrack_assault_squad_mp')}
def buttons_152():
    """Hold Fire on every squad, gun and vehicle with a weapon, Exit Vehicle on every ground vehicle. Only added where missing, on a free place of the command panel. Nothing existing is changed."""
    cnt = collections.Counter(); posc = {}
    def ab_file(name):
        for r_, (_, t) in added.items():
            if r_.startswith('abilities/') and os.path.basename(r_)[:-4] == name: return t
        for root in (ATTR, VANILLA_ATTR):
            h = glob.glob(os.path.join(root, 'abilities', '**', glob.escape(name) + '.rgd'), recursive=True)
            if h: return load(os.path.relpath(h[0], root).replace('\\', '/'))
    def pos(name):
        if name not in posc:
            t = ab_file(name); e = t and node(t, 'ability_bag', 'ui_position'); ic = t and node(t, 'ability_bag', 'ui_info', 'icon_name'); posc[name] = e[2] if e and ic and ic[2] else None
        return posc[name]
    made = {}
    def variant(name, slot):
        """the ability itself on its own place, or a copy that only differs in the place on the panel"""
        t = ab_file(name)
        if node(t, 'ability_bag', 'ui_position')[2] == slot: return (G if os.path.exists(os.path.join(ATTR, _ab_rel(name))) else '') + name
        new = 'vplus152_%s_%d' % (name, slot)
        if new not in made:
            src = _ab_rel(name); c = _copy_file(src, os.path.dirname(src) + '/' + new + '.rgd', True); node(c, 'ability_bag', 'ui_position')[2] = slot; made[new] = 1; posc[new] = slot; cnt['copies'] += 1
        return G + new
    def _ab_rel(name):
        for root in (ATTR, VANILLA_ATTR):
            h = glob.glob(os.path.join(root, 'abilities', '**', glob.escape(name) + '.rgd'), recursive=True)
            if h: return os.path.relpath(h[0], root).replace('\\', '/')
        raise SystemExit('1.5.2: ability not found: ' + name)
    names_of = lambda l: [str(e[2]).split(':')[-1] for e in l[2] if e[1] == 3 and rgd.name(e[0]) != '$REF' and e[2]] if l else []
    todo = sorted(set(r_ for _, r_ in races_files('sbps')) | {r_ for r_ in added if r_.startswith('sbps/races/')})
    ents = {}
    def ent(name):
        if name not in ents:
            try: rel, tabs = _veh_tabs(name)
            except SystemExit: rel, tabs = None, []
            ents[name] = (rel, tabs)
        return ents[name]
    seen_ent = set()
    built = set()   # squads some building, ability or upgrade of the pack can really produce, also untouched base-game ones
    def refs(tab):
        for y in tab:
            if y[1] in (100, 101): refs(y[2])
            elif y[1] == 3 and y[2] and rgd.name(y[0]) in ('squad', 'squad_blueprint', 'sbp', 'blueprint', 'type'): built.add(str(y[2]).split(':')[-1])
    for r_, (_, t_) in list(added.items()) + [(k_, (0, v_[1])) for k_, v_ in changed.items()]:
        if r_.startswith(('ebps/races/', 'abilities/', 'upgrade/')): refs(t_)
    in_pack = lambda r_: r_ in added or os.path.exists(os.path.join(ATTR, r_)) or (r_ in changed and (os.path.basename(r_)[:-4] in built or changed[r_][1] != rgd.load(os.path.join(VANILLA_ATTR, r_))[1]))
    for rel in todo:
        n_ = os.path.basename(rel)[:-4]; kind = rel.split('/')[3] if len(rel.split('/')) > 3 else ''
        if kind not in ('soldiers', 'team_weapons', 'vehicles') or NOT_UNITS_152.search(n_) or not in_pack(rel): continue
        t = added[rel][1] if rel in added else load(rel); ul = node(t, 'squad_loadout_ext', 'unit_list'); sab = node(t, 'squad_ability_ext', 'abilities')
        if not ul or not sab: continue
        es = [str(child(e[2], 'type')[2]).split(':')[-1] for e in ul[2] if e[1] in (100, 101) and child(e[2], 'type') and child(e[2], 'type')[2]]
        es = [e for e in dict.fromkeys(es) if ent(e)[1]]
        if not es: continue
        if not (rel in added or os.path.exists(os.path.join(ATTR, rel))) and '_mp' not in n_: continue   # campaign units
        if kind == 'vehicles' and not any('_mp' in e or e in ('puma_east_german', 'opel_blitz_truck') for e in es): continue
        eab = [x for e in es for x in names_of(node(ent(e)[1][0], 'ability_ext', 'abilities'))]; have = names_of(sab) + eab; used = {pos(x) for x in have if 'garrisoned_squad_facing' not in x}
        armed = False
        for e in es:
            hp = node(ent(e)[1][0], 'combat_ext', 'hardpoints')
            def w(tab):
                for y in tab:
                    if y[1] in (100, 101):
                        if w(y[2]): return True
                    elif rgd.name(y[0]) == 'weapon' and y[2]: return True
                return False
            armed = armed or bool(hp and w(hp[2]))
        is_veh = kind == 'vehicles' and len(es) == 1 and node(ent(es[0])[1][0], 'moving_ext', 'speed_max') and '/vehicles/' in (ent(es[0])[0] or '')
        free = lambda *order: next((q for q in order if q not in used), None)
        if armed and not any('hold_fire' in x for x in have):
            q = free(22, 21, 23, 24, 34, 33, 32, 31)
            if q is None: cnt['no place: ' + n_] += 1
            elif is_veh:
                if es[0] not in seen_ent:
                    for tb in ent(es[0])[1]: node(tb, 'ability_ext', 'abilities')[2].append([H('ability'), 3, variant('hold_fire_vehicle_mp', q)])
                    log['ai'].append([ent(es[0])[0], 'ability_ext/abilities (1.5.2)', '', 'hold fire']); cnt['hold fire, vehicles'] += 1
            else:
                gun = kind in ('team_weapons', 'vehicles') or 'mortar' in n_
                sab[2].append([H('ability'), 3, variant(TEAM_HOLD_152 if gun else 'hold_fire_toggle_150m_mp', q)]); log['ai'].append([rel, 'squad_ability_ext/abilities (1.5.2)', '', 'hold fire']); cnt['hold fire, ' + ('guns' if gun else 'infantry')] += 1
            if q: used.add(q)
        if is_veh and es[0] not in seen_ent and not any('decrew' in x for x in have) and not re.search(r'at_gun|howitzer|artillery|flak_emplac', n_):
            q = free(21, 34, 24, 23, 33, 32, 31, 22)
            erel, tabs = ent(es[0]); tw = EXIT_TWIN_152.get(es[0])
            if tw:
                src = node(_veh_tabs(tw[0])[1][0], 'recrewable_ext')
                old = node(tabs[0], 'recrewable_ext', 'race_list', 0x9e1607e9, 'info', 'capture_squad_blueprint')
                back = tw[1] or (old and old[2])
                for tb in tabs:
                    c = copy.deepcopy(src); _renum([c])
                    def setb(tab):
                        for y in tab:
                            if y[1] in (100, 101): setb(y[2])
                            elif rgd.name(y[0]) == 'capture_squad_blueprint' and back: y[2] = back
                    setb(c[2]); o = child(tb, 'recrewable_ext')
                    if o: o[2] = c[2]
                    else: tb.append(c)
                log['ai'].append([erel, 'recrewable_ext: crew squads of %s (1.5.2)' % tw[0], '', back])
            elif not node(tabs[0], 'recrewable_ext'): cnt['no crew list: ' + es[0]] += 1; continue
            if q is None: cnt['no place for exit: %s %s' % (n_, sorted(x for x in used if x))] += 1; seen_ent.add(es[0]); continue
            for tb in tabs: node(tb, 'ability_ext', 'abilities')[2].append([H('ability'), 3, variant('vehicle_decrew_generic_mp', q)])
            log['ai'].append([erel, 'ability_ext/abilities (1.5.2)', '', 'exit vehicle']); cnt['exit vehicle'] += 1
        if is_veh: seen_ent.add(es[0])
    print('buttons: ' + ', '.join('%s %d' % x for x in sorted(cnt.items())))
def bodies_152():
    """The bodies and the blood under them, as in the Workshop mod 'Dead Bodies Stay': that mod changes one field on every soldier, delete_when_dead = off, and keeps
    the base game's 30 seconds of dying. V+ had kept the bodies another way (dying for ever), so the game never reached the point where it lays the blood pool."""
    n = 0
    for rel in sorted(set(r_ for _, r_ in races_files('ebps')) | {r_ for r_ in added if r_.startswith('ebps/races/')}):
        if '/soldiers/' not in rel or not (rel in added or rel in changed or os.path.exists(os.path.join(ATTR, rel))): continue
        t = added[rel][1] if rel in added else load(rel); a, b = node(t, 'health_ext', 'delete_when_dead'), node(t, 'health_ext', 'death_seconds')
        if not a: continue
        if a[2]: a[2] = False; n += 1
        if b and b[2] != 30.0: log['ai'].append([rel, 'health_ext/delete_when_dead off, death_seconds (bodies and blood stay, 1.5.2)', b[2], 30.0]); b[2] = 30.0
    print('bodies and blood: %d soldiers' % n)
def original_costs_152():
    """Every unit costs what it costs in the original pack. Only the howitzers' own price (1.5.1) was different."""
    for n_, src in (('howitzer_105mm_le_fh18_mp', None), ('m1931_203mm_b-4_howitzer_artillery_mp', None), ('m1937_152mm_ml_20_artillery_mp', None), ('vplus150_okw_howitzer_105mm_le_fh18_mp', 'howitzer_105mm_le_fh18_mp')):
        rel, tabs = _veh_tabs(n_); o = rgd.load(os.path.join(ATTR, _ebps_rel(src or n_)))[1]
        for t in tabs:
            for k in ('manpower', 'munition', 'fuel'):
                e, v = node(t, 'cost_ext', 'time_cost', 'cost', k), node(o, 'cost_ext', 'time_cost', 'cost', k)
                if e and v and e[2] != v[2]: log['ai'].append([rel, 'cost_ext/time_cost/cost/%s (original price, 1.5.2)' % k, e[2], v[2]]); e[2] = v[2]
# ---------------- 1.5.2: black tank crews ----------------
BLACK = 'armies\\german\\soldiers\\vehicle_crew\\vehicle_crew'   # the Tiger crew: black Panzer jacket with pink piping
NOT_BLACK = (VOLKS, 'armies\\german\\soldiers\\officer\\officer')
TANKS_152 = {   # tanks, tank destroyers, assault guns and vehicles on a tank chassis. Half-tracks, armoured cars, trucks and jeeps keep their crews.
    'german': ('brummbar_sturmpanzer_iv_sdkfz_166_mp', 'elefant_sdkfz_184_mp', 'ostwind_flak_panzer_mp', 'panther_sdkfz_171_mp', 'panzer_iii_mp', 'panzer_iv_commander_sdkfz_161_mp', 'panzer_iv_sdkfz_161_mp',
               'panzer_iv_sdkfz_ausf1_mp', 'panzer_iv_sdkfz_ausf_j_ostheer_mp', 'stug_iii_e_sdkfz_141_1_commander_mp', 'stug_iii_e_sdkfz_141_1_mp', 'stug_iii_g_sdkfz_141_1_mp', 'tiger_ace_sdkfz_181_mp', 'tiger_sdkfz_181_mp',
               'hetzer_mp', 'jagdpanzer_iv_sdkfz_162_mp', 'jagdtiger_sdkfz_186_mp', 'king_tiger_sdkfz_182_mp', 'ostwind_flak_panzer_west_german_mp', 'panther_sdkfz_171_commander_mp', 'panther_sdkfz_171_ausf_g_mp',
               'panzer_ii_luchs_sdkfz_123_mp', 'panzer_iv_sdkfz_ausf_j_mp', 'sturmtiger_606_38cm_rw_61_mp', 'west_german_tiger_sdkfz_181_mp'),
    'allied': ('is-2_heavy_tank_mp', 'isu_152_spg_mp', 'kv-1_commander_mp', 'kv-1_mp', 'kv-2_mp', 'kv-8_mp', 'vplus148_sherman_m4c_mp', 'su_76m_mp', 'su_85_mp', 't_34_76_mp', 't_34_85_mp', 't_60_mp', 't_70m_mp',
               'm10_tank_destroyer_british_mp', 'm10_tank_destroyer_mp', 'm26_pershing_mp', 'm36_tank_destroyer_mp', 'm4a3_76mm_commander_mp', 'm4a3_76mm_sherman_mp', 'm4a3_sherman_bulldozer_mp', 'm4a3_sherman_mp',
               'm4a3e2_sherman_jumbo_mp', 'm4a3e8_sherman_easy_8_mp', 'm5a1_stuart_mp', 'm7b1_priest_mp', 'm8a1_hmc_mp', 't34_calliope_mp', 'centaur_aa_mk2_mp', 'churchill_avre_mp', 'churchill_crocodile_mp',
               'churchill_default_mp', 'comet_mp', 'cromwell_mk4_75mm_mp', 'sexton_spg_mp', 'sherman_firefly_m4a2_mp', 'valentine_observation_mp')}   # captured by Ostheer or OKW
def black_crews_152():
    """Every tank crewed by Ostheer or OKW shows the Tiger's crew: gunner, commander and the men who bail out. Only the look changes."""
    seats = bails = 0
    for grp, names in TANKS_152.items():
        for n in names:
            rel, tabs = _veh_tabs(n)
            for t in tabs:
                for race, info in _races(t, 'crew_ext'):
                    if race not in ('german', 'west_german') and not (race == '' and grp == 'german'): continue
                    for r_ in (child(info, 'role_list') or [0, 0, []])[2]:
                        a = child(r_[2], 'animator_bp')
                        if a and a[2] in NOT_BLACK: log['ai'].append([rel, 'crew_ext seat of %s: black tank uniform (1.5.2)' % (race or 'any army'), a[2], BLACK]); a[2] = BLACK; seats += 1
                for race, info in _races(t, 'recrewable_ext'):
                    if race != 'west_german': continue
                    for e in info:
                        if e[1] == 3 and isinstance(e[2], str) and re.search(r':vplus149_okw_ger_vehicle_crew_\d_man_mp$', e[2]):
                            v = e[2].replace('vplus149_okw_', ''); log['ai'].append([rel, 'bail-out crew of OKW: black tank uniform (1.5.2)', e[2], v]); e[2] = v; bails += 1
    rel = _ebps_rel('michael_wittmann_mp'); a = node(load(rel), 'entity_blueprint_ext', 'animator'); log['ai'].append([rel, 'Tiger Ace commander on foot: black tank uniform (1.5.2)', a[2], BLACK]); a[2] = BLACK
    print('black tank crews: %d seats, %d bail-out crews' % (seats, bails))
# ---------------- own uniforms (asset pack) ----------------
# A tuning pack may not hold textures or models. They are in a separate asset pack (tools/uniforms), the mod only names the model and lists the pack as a dependency.
UNIFORMS = os.environ.get('VPLUS_UNIFORMS', '0') == '1'   # off until the asset pack is on the Workshop: without it the soldier would be a blue box
UNIFORM_GUID = 'c4a1f7de92b84f0d8e6b35a07c1d2f94'
LUGER, KAR_R, KAR_V, KAR_E = 'p08_luger_pistol_mp', 'kar98k_rifle_regular_mp', 'kar98k_rifle_veteran_mp', 'kar98k_rifle_elite_mp'
MP_R, MP_V, MP_E, STG = 'mp40_smg_regular_mp', 'mp40_smg_veteran_mp', 'mp40_smg_elite_mp', 'stg44_elite_carbine_mp'
G43, G43_S, FG42 = 'g43_rifle_elite_mp', 'g43_rifle_scoped_mp', 'fallschirmjager_gewehr_42_mp'
MG42, MG34, SCHRECK, PZB = 'grenadier_mg42lmg_mp', 'obersoldaten_mg34_lmg_generic_mp', 'panzerschreck_atw_mp', 'panzerbusche_39_mp'
UPGRADE_153 = {MG42: 'grenadier_mg42_lmg_mp', MG34: 'waffen_mg34_lmg_mp', SCHRECK: 'panzershreck_mp', PZB: 'panzerbusche_39_mp'}   # these guns are upgrades in the pack: the upgrade's munitions come on top of the rifleman's price
PRICE_153 = {LUGER: 'officer_mp', KAR_R: 'volksgrenadier_mp', KAR_V: 'grenadiers_mp', KAR_E: 'ss_panzergrenadier_kar98k_mp', MP_R: 'volksgrenadier_mp40_mp', MP_V: 'panzer_grenadiers_mp', MP_E: 'ss_panzergrenadier_mp40_mp', STG: 'ss_stormtrooper_mp',
             G43: 'panzerfusilier_mp', G43_S: 'jaeger_light_infantry_recon', FG42: 'fallschirmjager_mp', MG42: 'grenadiers_mp', MG34: 'grenadiers_mp', SCHRECK: 'grenadiers_mp', PZB: 'grenadiers_mp'}   # the pack's own soldier with that weapon: his price is used
GUN_153 = {LUGER: 'Luger', KAR_R: 'Kar 98k', KAR_V: 'Kar 98k', KAR_E: 'Kar 98k', MP_R: 'MP 40', MP_V: 'MP 40', MP_E: 'MP 40', STG: 'StG 44',
           G43: 'G43', G43_S: 'G43 scoped', FG42: 'FG 42', MG42: 'MG 42', MG34: 'MG 34', SCHRECK: 'Panzerschreck', PZB: 'PzB 39'}
# army, page, icon, squad, name, text, men: (model folder, weapon, number), leader: '' / 'one' (one alive at a time) / 'solo' (one alive, inspires nearby squads)
# 1.6.0: the uniforms are the default. Standard squad -> (icon, one uniform per man). Everything else of the squad (weapons, health, prices, upgrades, name) stays its own.
# Not changed: Ostruppen (Soviet volunteers) and the sniper (camouflage smock)
DRESS_160 = {
    'vplus141_volksgrenadier_squad_mp': ('sa_men', ('sa_leader', 'sa_man', 'sa_man_b', 'sa_black', 'sa_allblack')),
    'vplus141_panzerfusilier_squad_mp': ('gray_men', ('gray_general', 'gray_officer', 'gray_man', 'gray_man_b', 'gray_officer_b')),
    'vplus141_obersoldaten_squad_mp': ('ss_officer', ('ss_white', 'ss_officer', 'ss_officer_b', 'ss_officer_c')),
    'vplus141_fallschirmjager_squad_mp': ('gray_coats', ('ss_coat', 'gray_coat', 'gray_coat_b', 'leather')),
    'vplus141_jaeger_light_infantry_recon_squad_mp': ('green_officer', ('green_officer', 'green_man', 'green_man_b', 'green_man_c')),
    'vplus141_grenadier_squad_mp': ('heer_men', ('heer_officer', 'heer_man', 'heer_man_b', 'heer_man_c')),
    'vplus141_panzer_grenadier_squad_mp': ('dark_men', ('dark_officer', 'dark_man', 'dark_man_b', 'dark_man')),
    'vplus141_stormtrooper_squad_mp': ('ss_guards', ('ss_officer_b', 'ss_guard', 'ss_guard_b', 'ss_guard')),
    'vplus141_assault_grenadier_squad_mp': ('heer_officer', ('heer_general', 'heer_man_b', 'heer_officer_b', 'heer_man_c', 'heer_man')),
    'vplus141_urban_assault_panzer_grenadier_squad_mp': ('dark_officer', ('dark_general', 'dark_man_b', 'dark_officer_b', 'dark_man', 'dark_man_b')),
    'vplus141_assault_officer_squad_luftwaffe_variant_mp': ('heer_coat', ('heer_coat', 'ss_guard', 'ss_guard_b', 'ss_guard', 'ss_guard_b'))}
PLAN_153 = {'west_german': (
    ('sa_men', 'sa_men', 'SA Sturmtrupp', 'Assault Troop. Cheap street fighters, send them first. Leader with a Luger and three men with Kar 98k rifles.', (('sa_leader', LUGER, 1), ('sa_man', KAR_R, 1), ('sa_man_b', KAR_R, 1), ('sa_allblack', KAR_R, 1)), ''),
    ('sa_storm', 'sa_storm', 'SA Stabswache', 'Staff Guard. Strong up close, weak in the open. Four men with MP 40 submachine guns.', (('sa_leader_b', MP_R, 1), ('sa_black', MP_R, 1), ('sa_black_b', MP_R, 1), ('sa_black_c', MP_R, 1)), ''),
    ('gray_men', 'gray_men', 'SS Streife', 'Patrol. Digs in and holds the line. One MG 42 and three Kar 98k rifles.', (('gray_officer', KAR_E, 1), ('gray_man', MG42, 1), ('gray_man_b', KAR_E, 1), ('gray_officer_b', KAR_E, 1)), ''),
    ('panzer', 'green_officer', 'Panzerknacker', 'Tank Cracker. Waits for armor, then strikes up close. Two Panzerschreck, only fired at vehicles, and two MP 40.', (('green_officer', MP_E, 1), ('green_man', SCHRECK, 1), ('green_man_b', SCHRECK, 1), ('green_man_c', MP_E, 1)), ''),
    ('coats', 'gray_coats', 'Mantelgruppe', 'Coat Group. Fast and steady fire from far away. A general with a Luger and four men with G43 rifles.', (('gray_general', LUGER, 1), ('gray_coat', G43, 1), ('gray_coat_b', G43, 1), ('leather', G43, 1), ('leather_b', G43, 1)), ''),
    ('knights', 'ss_officer', 'Ritterkreuz', "Knight's Cross. Decorated veterans, few and feared. Four SS men with StG 44 assault rifles. Only one at a time.", (('ss_white', STG, 1), ('ss_officer', STG, 1), ('ss_officer_b', STG, 1), ('ss_officer_c', STG, 1)), 'one'),
    ('okd', 'ss_general', 'Oberkommando Deutschland', 'Germany High Command. The generals of the SS, the SA and the Waffen-SS with two guards. Nearby squads fight better. Only one at a time.', (('ss_coat', LUGER, 1), ('sa_coat', LUGER, 1), ('green_coat', LUGER, 1), ('ss_guard', STG, 1), ('ss_guard_b', STG, 1)), 'solo')),
  'german': (
    ('heer_men', 'heer_men', 'Heer Veteranen', 'Army Veterans of the Eastern Front. Fast and steady fire. An officer with a Luger and four men with G43 rifles.', (('heer_officer', LUGER, 1), ('heer_man', G43, 1), ('heer_man_b', G43, 1), ('heer_man_c', G43, 1), ('heer_officer_b', G43, 1)), ''),
    ('stoss', 'dark_officer', 'Stosstrupp', 'Shock Troop. Smoke first, then storm the position. Four men with MP 40 submachine guns.', (('dark_officer', MP_V, 1), ('dark_man', MP_V, 1), ('dark_man_b', MP_V, 1), ('dark_officer_b', MP_V, 1)), ''),
    ('okh', 'heer_coat', 'Oberkommando des Heeres', 'Army High Command. Three generals of the Wehrmacht with two black SS guards. Nearby squads fight better. Only one at a time.', (('heer_coat', LUGER, 1), ('heer_general', LUGER, 1), ('dark_general', LUGER, 1), ('ss_guard', STG, 1), ('ss_guard_b', STG, 1)), 'solo'))}
# both German armies get the whole list in the same order; Ostheer has its own copy of each squad file (the game ties a squad to one army), the soldiers are the same
SQUADS_153 = tuple((race, 1, q[0] + end) + q[1:] for race, end in (('west_german', ''), ('german', '_ost')) for l in PLAN_153.values() for q in l)
SA_NO_ABILITY = ('hhl3_hand_heat_magnetic_bomb_mp', 'm24_smoke_grenade_ability_mp')   # stay with the SS and the army
GENERAL_EXTRA = 70.0   # manpower on top of an officer
# pictures of the pack's icon sheet that nothing uses, or only the old rifle / MG / anti-tank sections that no building, plane or ability can bring: redrawn with the uniforms (tools/uniform_icons)
ICONS_153 = ('m2107mmmortaricon', 'grw42120mmmortaricon', 'encumberedheavy', 'lewslmgupgradeicon', 'volksgrenadiericon', 'grw3650mmmortaricon', 'encumberedlight', 'm181mmmortaricon', 'firstaid', 'm260mmmortaricon',
             'fusilieraticon', 'sspanzergrenadieraticon', 'ostruppenlmgicon', 'grenadierlmgicon', 'cavalryaticon', 'volksgrenadierlmgicon', 'conscriptaticon', 'dragoonaticon', 'panzergrenadieraticon', 'fusilierlmgicon', 'riflemanlmgicon', 'auto5upgradeicon', 'm67fragicon',
             'conscriptlmgicon', 'guardaticon', 'guardlmgicon', 'tommyaticon', 'tommylmgicon')
PORTRAITS_153 = {'west_german': ('ssportraitsummer', 'okw'), 'german': ('rozashanina', 'heer')}   # both free: the first is the old SS sections' only, the second was never used
PICS_153 = {k: ICONS_153[i] for i, k in enumerate(dict.fromkeys(q[0] for q in DRESS_160.values()))}
def uniform_pictures():
    """sheet picture -> file to draw into it"""
    d = os.path.join(HERE, 'uniform_icons')
    return [(n, os.path.join(d, 'u' + k + '.png')) for k, n in PICS_161.items()] + [(n, os.path.join(d, 'p_' + k + '.png')) for k, n in PORT_OF_167.items()] + [(n, os.path.join(d, 's_' + k + '.png')) for k, n in SIGNS_161.items()] + [(n, os.path.join(d, 'g_' + k + '.png')) for k, n in GUN_ICONS_179.items()] if UNIFORMS else []
def _upgrade_munition(t):
    f = []
    def walk(tab):
        for y in tab:
            if y[1] in (100, 101): walk(y[2])
            elif rgd.name(y[0]) == 'munition' and y[2]: f.append(y[2])
    walk(t); assert len(f) == 1, f; return f[0]
def dress_160():
    """The standard infantry of both German armies wears the uniforms of the asset pack: one copy of the squad's own soldier per uniform, only the model differs."""
    if not UNIFORMS: return
    made = {}; pic = 'ModIcons_%s_' % G[:-1]
    for q, (face, looks) in DRESS_160.items():
        _, st = _sq_tab(q); ul = node(st, 'squad_loadout_ext', 'unit_list'); men = []
        for e in ul[2]: men += [e] * int(round(child(e[2], 'num')[2]))
        assert len(men) == len(looks), (q, len(men)); new = []
        for e, look in zip(men, looks):
            src = child(e[2], 'type')[2]; base = str(src).split(':')[-1]; n = 'vplus160_%s_%s' % (look, base.replace('vplus141_', ''))
            if n not in made:
                er = next((r for r in added if r.endswith('/' + base + '.rgd')), None)
                if er: d_, t0 = added[er]; et = copy.deepcopy(t0); _renum(et); child(et, 'pbgid')[2] = new_id(); added[os.path.dirname(er) + '/' + n + '.rgd'] = (d_, et)   # V+'s own soldier of this build
                else: er = _ebps_rel(base); et = _copy_file(er, os.path.dirname(er) + '/' + n + '.rgd', True)
                a = node(et, 'entity_blueprint_ext', 'animator'); m = 'armies\\%s\\soldiers\\%s\\%s' % (UNIFORM_GUID, look, look); log['ai'].append([n, 'entity_blueprint_ext/animator (own uniform)', a[2], m]); a[2] = m; made[n] = base
            c = copy.deepcopy(e); child(c[2], 'type')[2] = G + n; child(c[2], 'num')[2] = 1.0
            same = next((x for x in new if child(x[2], 'type')[2] == G + n), None)
            if same: child(same[2], 'num')[2] += 1.0
            else: new.append(c)
        ul[2][:] = new
        for _, inf in _races(st, 'squad_ui_ext'):
            if child(inf, 'icon_name'): child(inf, 'icon_name')[2] = pic + PICS_153[face]
    print('uniforms as default: %d squads, %d soldiers' % (len(DRESS_160), len(made)))
def kubel_160():
    """The Kuebelwagen uses the model of the asset pack. Only the model, nothing of its values."""
    if not UNIFORMS: return
    old = 'armies\\west_german\\vehicles\\kubelwagen\\kubelwagen'; new = 'armies\\%s\\vehicles\\vplus_kubelwagen\\vplus_kubelwagen' % UNIFORM_GUID; n = []
    for p in sorted(glob.glob(os.path.join(ATTR, 'ebps', '**', '*kubel*.rgd'), recursive=True)):
        if not os.path.isfile(p) or 'wreck' in os.path.basename(p) or not p.endswith('_mp.rgd'): continue
        rel = os.path.relpath(p, ATTR); a = node(load(rel), 'entity_blueprint_ext', 'animator')
        if a and str(a[2]).lower() == old: log['ai'].append([rel, 'entity_blueprint_ext/animator (own model)', a[2], new]); a[2] = new; n.append(os.path.basename(p)[:-4])
    assert n; print('own Kuebelwagen model:', ', '.join(n))
def tanks_160():
    """Tanks that stopped fighting, all armies. No damage value is touched.
    1. A jammed turret and broken optics last 15 seconds as in the base game; the original kept them until the tank was repaired to full health.
    2. With high explosive loaded the gun refused every tank (the shell's rule names infantry, light vehicles and buildings only): vehicles are added.
    3. 75/76 mm shells could never get through the Panther class, but could through a King Tiger: a small chance (10%) from the front, more from behind."""
    n = [0, 0, 0]
    for c in ('vehicle_turret_disabled_temp', 'vehicle_optics_damaged'):
        g = glob.glob(os.path.join(ATTR, 'critical', '**', c + '.rgd'), recursive=True); assert len(g) == 1, g
        rel = os.path.relpath(g[0], ATTR); t = load(rel)
        def walk(tab):
            for y in tab:
                if y[1] in (100, 101):
                    if rgd.name(y[0]) == 'apply_modifiers_action':
                        d = child(y[2], 'duration'); log['ai'].append([rel, 'apply_modifiers_action/duration (1.6.0)', d[2], 15.0]); d[2] = 15.0; n[0] += 1
                    walk(y[2])
        walk(t)
    for p in sorted(glob.glob(os.path.join(ATTR, 'abilities', '**', '*.rgd'), recursive=True)):
        b = os.path.basename(p)[:-4]
        if not re.search(r'_(he|frag)_switch$', b): continue
        rel = os.path.relpath(p, ATTR); hit = []
        def lists(tab):
            for y in tab:
                if y[1] in (100, 101):
                    u = [x for x in y[2] if x[1] in (100, 101) and child(x[2], 'unit_type')]
                    if len(u) > 2 and {'infantry', 'building'} <= {child(x[2], 'unit_type')[2] for x in u}: hit.append((y, u))
                    lists(y[2])
        lists(load(rel)); assert len(hit) < 2, (b, len(hit))
        if not hit: continue   # no rule: this gun already shoots at everything
        y, u = hit[0]
        if any(child(x[2], 'unit_type')[2] == 'vehicle' for x in u): continue
        c = copy.deepcopy(u[0]); child(c[2], 'unit_type')[2] = 'vehicle'; y[2].append(c); n[1] += 1; log['ai'].append([rel, 'targets with HE loaded (1.6.0)', '', 'vehicle'])
    seen = []
    for m, (cat, others) in GUNS_152.items():
        if cat != 'medium': continue
        for w in (m,) + others:
            rel = _w_rel(w)
            if not rel: continue
            en = {u: x for u, x in reversed(tt_entries(load(rel)))}
            if 'kv_1' not in en or 'aef_m4a3_sherman' not in en: continue
            e = child(en['kv_1'], 'penetration_multiplier')
            if e[2] == 0 and child(en['aef_m4a3_sherman'], 'penetration_multiplier')[2] >= 0.5: log['ai'].append([rel, 'target table/kv_1/penetration_multiplier (1.6.0)', 0.0, 0.1]); e[2] = 0.1; n[2] += 1; seen.append(w)
    print('tanks 1.6.0: %d criticals timed, %d HE switches, %d guns against Panther:' % tuple(n), ', '.join(seen))
# ---------------- 1.6.1: final uniforms, new squads, weapon choices, commander orders (tools/uniform_roster.py) ----------------
import uniform_roster as RO
FACES_161 = ('63', '55', '58', '60', '140', '65', '51', '50', '48', '59', '100', '79', '42', '32', '85', '1', '18', '145', '23', '31', '99', '97', '20', '102', '114', '121', '120', '57')   # one picture per squad; 28 free places in the sheet
# small signs (flags over the squads and on the unit bar): one for each new squad and each kind of officer, in places of the sheet that no living squad uses (tools/uniform_icons/s_*.png)
SIGNS_161 = {'ss_officer': 'cavalryatsymbol', 'okw_field_officer': 'conscriptatsymbol', 'white_tunics': 'conscriptlmgsymbol', 'leather_coats': 'dragoonatsymbol', 'sa_police': 'dragoonlmgsymbol', 'knights_cross': 'fusilieratsymbol', 'guard_command': 'fusilierlmgsymbol',
             'ss_command': 'grenadierlmgsymbol', 'political_command': 'guardatsymbol', 'wehrmacht_command': 'guardlmgsymbol', 'assault_officer': 'ostruppenatsymbol', 'jaeger_officer': 'ostruppenlmgsymbol', 'field_officer': 'panzergrenadieratsymbol', 'reserves': 'riflemanatsymbol'}
SIGN_OF_161 = {'vplus141_assault_officer_squad_mp': 'assault_officer', 'vplus141_jaeger_officer_squad_mp': 'jaeger_officer', 'field_officer_squad_mp': 'field_officer', 'vplus141_ostruppen_squad_reserves_mp': 'reserves'}
PICS_161 = {f: ICONS_153[i] for i, f in enumerate(FACES_161)}; assert len(FACES_161) <= len(ICONS_153)
FACE_OF_161 = {'150': '18', '153': '23', '157': '140', '162': '140', '166': '59', '63': '63', '55': '55', '58': '58', '60': '60', '65': '65', '51': '51', '79': '79', '42': '42', '25': '85', '5': '1', '127': '1'}
WANTED_161 = []
def _type_list(st): return node(st, 'squad_loadout_ext', 'unit_list')[2]
STEP_161 = (1.0, .74, 1.3, .86, 1.15, .66)
SPEED_161 = (1.0, .95, 1.04, .98, 1.06, .93)
def _dressed(look, src, k=0, sergeant=False):
    """a copy of a soldier that differs only in the model and in how quickly he starts and stops (place k in the squad): men who reach
    full speed in the same instant move in step like robots; a few percent of top speed keeps them apart on longer runs."""
    base = str(src).split(':')[-1]; short = base.replace('vplus141_', '').replace('hp80_', ''); n = 'vplus161_%s_%s%s' % (look, short, ('_%d' % k if k else '') + ('s' if sergeant else ''))
    er = next((r for r in added if r.endswith('/' + base + '.rgd')), None); rel = os.path.dirname(er or _ebps_rel(base)) + '/' + n + '.rgd'
    if rel in added: return n, added[rel][1]
    if er: d_, t0 = added[er]; et = copy.deepcopy(t0); _renum(et); child(et, 'pbgid')[2] = new_id(); added[rel] = (d_, et)
    else: et = _copy_file(_ebps_rel(base), rel, True)
    a = node(et, 'entity_blueprint_ext', 'animator'); m, _ = RO.model(look, a[2]); p = 'armies\\%s\\soldiers\\%s\\%s' % (UNIFORM_GUID, m, m)
    WANTED_161.append((look, a[2])); log['ai'].append([n, 'entity_blueprint_ext/animator (own uniform)', a[2], p]); a[2] = p
    if sergeant:   # one officer per squad: the game's own 'sergeant' behaviour (hand signals). It has a single jog, so never for the whole squad
        r0, act = _vanilla_copy_action(); ac = node(et, 'action_apply_ext', 'actions')
        if ac: ac[2].append(act)
        else: NO_ACT_161.append(n)
    return n, et
NO_ACT_161 = []
def _vanilla_copy_action():
    r = _src_any('assault_officer_inspiration', 'abilities'); hit = []
    def walk(t):
        for y in t:
            if y[1] in (100, 101):
                if any(z[1] == 3 and z[2] == 'action\\animator_set_state.lua' for z in y[2]): hit.append(y)
                walk(y[2])
    walk(r); a = copy.deepcopy(hit[0])
    for k, v in (('state_machine_name', 'soldier_role'), ('do_action_state_name', 'sergeant'), ('undo_action_state_name', 'soldier')): child(a[2], k)[2] = v
    _renum([a]); return r, a
def _src_any(name, folder): return rgd.load(glob.glob(os.path.join(VANILLA_ATTR, folder, '**', name + '.rgd'), recursive=True)[0])[1]
def _fill(ul, tmpl, pairs):
    """squad list from (look, soldier) pairs; equal men are counted together"""
    out = []
    boss = next((k for k, (look, src) in enumerate(pairs) if RO.num(look) in RO.OFFICERS), None)
    for k, (look, src) in enumerate(pairs):
        n, _ = _dressed(look, src, k, k == boss and len(pairs) > 1); same = next((x for x in out if child(x[2], 'type')[2] == G + n), None)
        if same: child(same[2], 'num')[2] += 1.0; continue
        c = copy.deepcopy(tmpl); child(c[2], 'type')[2] = G + n; child(c[2], 'num')[2] = 1.0; out.append(c)
    return out
def _face(st, look, text=None, title=None, race=None, sign=None):
    pic = 'ModIcons_%s_' % G[:-1]; look = str(look) if look == 'none' else str(RO.num(look)); f = PICS_161.get(FACE_OF_161.get(look, look))
    if race:
        L = node(st, 'squad_ui_ext', 'race_list')[2]
        if not any(child(e[2], 'ext_key')[2] == race for e in L): child(L[0][2], 'ext_key')[2] = race
    for _, inf in _races(st, 'squad_ui_ext'):
        if f and child(inf, 'icon_name'): child(inf, 'icon_name')[2] = pic + f
        if sign:
            e = next(x for x in inf if x[0] == 0x5826a3fe); log['ai'].append(['squad sign', 'squad_ui_ext/symbol', e[2], pic + SIGNS_161[sign]]); e[2] = pic + SIGNS_161[sign]
        for k, v in (('screen_name', title), ('help_text', text)):
            if v:
                e = child(inf, k)
                if e: e[1] = 4; e[2] = v
                else: inf.append([H(k), 4, v])
        if race:
            for k in ('portrait_name_summer', 'portrait_name_winter'):
                if child(inf, k): child(inf, k)[2] = pic + PORTRAITS_153[race][0]
STG_170 = 'stormtroopers_mp'
def uniforms_161():
    if not UNIFORMS: return
    guard = 'vplus141_hp80_assault_officer_grenadiers_bodyguard_mp'; plain = {}
    for q, looks in RO.DRESS:   # remember the squads as they were: the new squads are copied from them
        plain[q] = copy.deepcopy(_sq_tab(q)[1])
    for q, looks in RO.DRESS:
        _, st = _sq_tab(q); ul = _type_list(st); men = []
        for e in ul: men += [child(e[2], 'type')[2]] * int(round(child(e[2], 'num')[2]))
        assert len(men) == len(looks), (q, len(men), looks)
        if q == 'vplus141_terror_officer_squad_mp': men = [men[0]] + [G + guard] * 3   # MP 40 for his three men: V+'s own officer guard with that gun
        ul[:] = _fill(ul, copy.deepcopy(ul[0]), list(zip(looks, men))); _face(st, RO.FACE.get(q, looks[0]) if q != 'vplus141_sniper_squad_mp' else 'none', sign=SIGN_OF_161.get(q))
    t = _dressed(97, 'vplus141_hp80_terror_officer_mp')[1]   # he always carries the StG 44 he already had, not the pistol
    wt = node(node(t, 'combat_ext', 'hardpoints')[2][0][2], 'weapon_table')[2]; keep = [x for x in wt if 'mp44' in str(child(x[2], 'weapon')[2])]; assert len(keep) == 1 and len(wt) == 2; wt[:] = keep
    # team weapons: gunner in a long coat and helmet, plain soldiers for the rest; crews of guns, mortars and howitzers
    CREW = {'mg42_crew_mp': RO.OST_MG, 'vplus149_okw_mg42_crew_mp': RO.OKW_MG}
    for c in ('atgun_crew_mp', 'atgun88_crew_mp', 'mortar_crew_mp', 'howitzer_crew_mp', 'flak_emplacement_crew'): CREW[c] = RO.OST_GUN; CREW['vplus149_okw_' + c] = RO.OKW_GUN
    teams = 0
    for _, rel in list(races_files('sbps')):
        if not re.search('sbps/races/(west_)?german/', rel): continue
        p = os.path.join(ATTR, rel)
        if rel not in added and not (os.path.exists(p) and any(c.encode() in open(p, 'rb').read() for c in CREW)): continue
        t = added[rel][1] if rel in added else load(rel); lo = node(t, 'squad_loadout_ext', 'unit_list')
        if not lo: continue
        for e in list(lo[2]):
            ty = child(e[2], 'type'); c = str(ty[2]).split(':')[-1] if ty else ''
            if c not in CREW: continue
            k = int(round(child(e[2], 'num')[2])); L = CREW[c]; i = lo[2].index(e); lo[2][i:i + 1] = _fill(lo[2], e, [(L[j % len(L)], ty[2]) for j in range(k)]); teams += 1
    for rel in [r for r in added if re.search('sbps/races/(west_)?german/', r)]:
        lo = node(added[rel][1], 'squad_loadout_ext', 'unit_list')
        for e in (list(lo[2]) if lo else []):
            ty = child(e[2], 'type'); c = str(ty[2]).split(':')[-1] if ty else ''
            if c in CREW: k = int(round(child(e[2], 'num')[2])); L = CREW[c]; i = lo[2].index(e); lo[2][i:i + 1] = _fill(lo[2], e, [(L[j % len(L)], ty[2]) for j in range(k)]); teams += 1
    # new squads: copies of V+ squads that already have the guns, only looks, names and number of men
    hq = GH; post = POSTS['german']; ups = {}
    orders = orders_161(); names = []
    for key, race, place, slot, srcq, title, text, men in RO.NEW:
        nn = 'vplus161_%s_squad_mp' % key; r0, _ = _sq_tab(srcq); src = plain[srcq]
        d_ = added[r0][0] if r0 in added else rgd.load(os.path.join(ATTR if os.path.exists(os.path.join(ATTR, r0)) else VANILLA_ATTR, r0))[0]
        nt = copy.deepcopy(src); _renum(nt); child(nt, 'pbgid')[2] = new_id(); added[os.path.dirname(r0) + '/' + nn + '.rgd'] = (d_, nt); names.append(nn)
        ul = _type_list(nt); have = [child(e[2], 'type')[2] for e in ul]; pairs = []
        for look, want in men:
            if want[0] == '!': pairs.append((look, STG_170)); continue   # a man of another V+ squad (StG 44)
            m = [h for h in have if str(h).split(':')[-1] == want or str(h).split(':')[-1] == 'vplus141_' + want or str(h).split(':')[-1] == 'vplus141_hp80_' + want]; assert len(m) == 1, (nn, want, have); pairs.append((look, m[0]))
        ul[:] = _fill(ul, copy.deepcopy(ul[0]), pairs)
        rt = node(nt, 'squad_requirement_ext', 'requirement_table'); keep = [x for x in (rt[2] if rt else []) if rgd.name(x[0]) != 'required_race']
        for x in keep:
            for y in x[2]:
                if y[1] == 3 and str(y[2]).split(':')[-1] == srcq: y[2] = G + nn
        if key.endswith('_command') and key != 'political_command': keep.append([H('required_squad'), 100, [[H('$REF'), 3, 'requirements\\required_squad.lua'], [H('max_squad_cap'), 0, 1.0], [H('squad_name'), 3, G + nn], [H('reason'), 3, 'usage']]])
        if rt: rt[2][:] = [_req_race(race)] + keep
        else: _set_req(nt, [_req_race(race)])
        _face(nt, RO.FACE.get(key, men[0][0]), _loc(text) if text else None, _loc(title) if title else None, race, key)
        if key in ('leather_coats', 'knights_cross', 'stormtroopers'):   # they already have the StG 44
            up = node(nt, 'squad_upgrade_ext', 'upgrades')[2]; m = len(up); up[:] = [x for x in up if str(x[2]).split(':')[-1] != 'stormtrooper_mp40_package_mp']; assert len(up) == m - 1
        if key in orders and key != 'political_command':
            ab = node(nt, 'squad_ability_ext', 'abilities')[2]; i = next(i for i, x in enumerate(ab) if x[2] == 'assault_officer_inspiration'); ab[i][2] = orders[key]; ab[:] = [x for x in ab if x[2] != 'assault_officer_inspiration_vet3']
        if place == 'none': continue   # only through the spawn mod, no place in a building
        b = hq if place == 'hq' else post
        for t in [load(b)] + ([INFANTRY_OVERLAY[b][1]] if b in INFANTRY_OVERLAY else []):
            items = node(t, 'spawner_ext', 'spawn_items')[2]; ne = copy.deepcopy(items[0]); child(ne[2], 'squad')[2] = G + nn; child(ne[2], 'ui_position')[2] = slot; items.append(ne)
    _add_req(_sq_tab('field_officer_squad_mp')[1], [_req_race('german')])
    b2 = _ebps_rel('dolch_aktionen_mp'); n2 = 0   # no Raketenwerfer in the weapons building
    for t in [added[b2][1] if b2 in added else load(b2)] + ([INFANTRY_OVERLAY[b2][1]] if b2 in INFANTRY_OVERLAY else []):
        it = node(t, 'spawner_ext', 'spawn_items')[2]; m = len(it); it[:] = [x for x in it if 'raketenwerfer43' not in str(child(x[2], 'squad')[2])]; n2 += m - len(it)
    assert n2 >= 2, n2
    ae = 'ai_economy/complete/default.rgd'   # the AI keeps building the squads it knows
    for t in [load(ae)] + ([INFANTRY_OVERLAY[ae][1]] if ae in INFANTRY_OVERLAY else []):
        sq = node(t, 'ai_economy_bag', 'squads')
        for n in names: sq[2].append([H('squad_utility'), 100, [[H('per_unit_scale'), 0, 0.0], [H('blueprint'), 3, G + n], [H('utility_random_range_offset'), 0, -1.0], [H('utility'), 0, 0.0], [H('per_unit_scale_historical'), 0, 0.0]]])
    choices_161()
    up = node(_sq_tab('vplus141_stormtrooper_squad_mp')[1], 'squad_upgrade_ext', 'upgrades')[2]; m = len(up); up[:] = [x for x in up if str(x[2]).split(':')[-1] != 'stormtrooper_mp40_package_mp']; assert len(up) == m - 1   # StG 44 already
    for q, old, look in RO.JOIN:   # men who join later (veteran leader ...) wear the new uniform too
        t = _sq_tab(q)[1]; hit = []
        def walk_(tab):
            for e in tab:
                if e[1] in (100, 101): walk_(e[2])
                elif e[1] == 3 and rgd.name(e[0]) == 'unit_type' and str(e[2]).split(':')[-1] == old: hit.append(e)
        walk_(t); assert hit, (q, old); src = 'vplus141_hp80_assault_officer_grenadiers_bodyguard_mp' if old == 'terror_officer_guard_mp' else old
        n = _dressed(look, src, 4)[0]
        for e in hit: log['ai'].append([q, 'unit_type (joins later)', e[2], G + n]); e[2] = G + n
    for a, rg_ in (('heavy_mortar_barrage_officer', 120.0), ('officer_smoke_artillery', 90.0), ('stuka_smoke_bomb_officer_mp', 90.0), ('stuka_aerial_superiority_strafing_run_officer_mp', 120.0), ('luftwaffe_officer_recon_mp', 120.0)):   # the officer calls it in from where he stands
        p = glob.glob(os.path.join(VANILLA_ATTR, 'abilities', '**', a + '.rgd'), recursive=True); assert len(p) == 1, a
        t = load(os.path.relpath(p[0], VANILLA_ATTR).replace('\\', '/')); e = node(t, 'ability_bag', 'range'); log['ai'].append([a, 'ability_bag/range', e[2], rg_]); e[2] = rg_
    merge_allies_167(); light_crews_167(); light_seats_170(); texts_167(); old_names_170(); crews_left_170(); allied_168(); prone_167(); infantry_speed_168(); fixes_169(); two_guns_173(); places_173(); walk_normal_186()
    json.dump(sorted(set(WANTED_161), key=str), open('/tmp/wanted.json', 'w'))
    print('uniforms 1.6.1: %d squads dressed, %d crews, %d new squads, %d soldiers' % (len(RO.DRESS), teams, len(names), len(set(WANTED_161))))
# ---------------- 1.6.7: own portraits, prone, political headquarters, crews of light vehicles, texts ----------------
PORT_PLACES_167 = ('ssportraitsummer', 'rozashanina', 'criticalvehicletrackdamage', 'ssstormtroopericon', 'teargasabilityicon', 'volksgrenadiersymbol', 'dragoonlmgicon', 'ostruppenaticon', 'riflemanaticon', 'riflemanlmgsymbol', 'sspanzergrenadieratsymbol', 'sspanzergrenadierlmgicon',
                   'sspanzergrenadierlmgsymbol', 'tommyatsymbol', 'tommylmgsymbol', 'volksgrenadieraticon', 'volksgrenadieratsymbol', 'volksgrenadierlmgsymbol', 'stuckabilityicon', 'pervitineffect', 'pervitinupgrade', 'concretebunker',
                   'cavalryicon', 'cavalrylmgicon', 'cavalrylmgsymbol', 'conscriptsmgicon', 'conscriptsmgsymbol', 'dragoonicon', 'dragoonsymbol')   # names in the picture sheet that no living unit uses
# taken by the Allied officers (merge_allies): m60item, m79itemicon, ptrditemicon, hmgsymbol, template, criticalvehicleexhaustdestroyed, criticalvehiclemaingundamaged, m79upgradeicon
PORT_OF_167 = dict(zip(RO.PORTRAIT, PORT_PLACES_167)) if UNIFORMS else {}; assert len(PORT_OF_167) == (len(RO.PORTRAIT) if UNIFORMS else 0)
def sheet_167(b, gfx, sub, sym):
    """a taller picture sheet: every portrait gets a new place of 152 x 190 below the old pictures, and the unused name points to it"""
    H0 = struct.unpack_from('<I', b, 12)[0]; W = struct.unpack_from('<I', b, 16)[0]; per = W // 156; rows = (len(PORT_OF_167) + 1 + per - 1) // per; H1 = H0 + rows * 192 + 4; H1 += -H1 % 4
    assert len(b) == 128 + W * H0; b += bytes(W * (H1 - H0)); struct.pack_into('<I', b, 12, H1)
    if struct.unpack_from('<I', b, 20)[0] == W * H0: struct.pack_into('<I', b, 20, W * H1)
    g = bytearray(gfx); ids = {}
    for i, n in enumerate(PORT_OF_167.values()): x, y = 4 + (i % per) * 156, H0 + 4 + (i // per) * 192; ids[sym[n]] = (x, y, x + 152, y + 190)
    i = len(ids); x, y = 4 + (i % per) * 156, H0 + 4 + (i // per) * 192; ids[sym[GUN_ICONS_179['luger_2']]] = (x, y, x + 64, y + 64)   # was a 36 x 36 place
    assert len(ids) == len(PORT_OF_167) + 1; o = 8 + (5 + 4 * (g[8] >> 3) + 7) // 8 + 4; n1 = n2 = 0
    while o < len(g):
        h = struct.unpack_from('<H', g, o)[0]; o += 2; t, l = h >> 6, h & 63
        if l == 63: l = struct.unpack_from('<I', g, o)[0]; o += 4
        if t == 1008:
            c = struct.unpack_from('<H', g, o)[0]
            if c in ids: struct.pack_into('<4H', g, o + 4, *ids[c]); sub[c] = ids[c]; n1 += 1
        if t == 1009: assert struct.unpack_from('<2H', g, o + 6) in ((W, H0), (H0, W)), struct.unpack_from('<2H', g, o + 6); struct.pack_into('<H', g, o + 8, H1); n2 += 1
        o += l
        if t == 0: break
    assert n1 == len(ids) and n2 == 1, (n1, n2)
    return b, bytes(g)
def _set_text(st, text=None, title=None, port=None):
    pic = 'ModIcons_%s_' % G[:-1]
    for _, inf in _races(st, 'squad_ui_ext'):
        for k, v in (('screen_name', title), ('help_text', text)):
            if v:
                e = child(inf, k)
                if e: e[1] = 4; e[2] = v
                else: inf.append([H(k), 4, v])
        if port:
            for k in ('portrait_name_summer', 'portrait_name_winter'):
                e = child(inf, k)
                if e: e[1] = 3; e[2] = pic + port
                else: inf.append([H(k), 3, pic + port])
TEXTS_167 = {   # what the unit is for, then one fact. Neutral and checkable; nothing about game values that could change
 'vplus141_grenadier_squad_mp': 'Main infantry of the Ostheer. Reliable at long range, best in cover. Fact: the German army renamed its infantrymen Grenadiere in October 1942, after an old Prussian title.',
 'vplus141_panzer_grenadier_squad_mp': 'Mobile elite infantry with G43 rifles, for fighting next to tanks. Fact: most Panzergrenadiere rode in trucks. In a usual panzer division only one of its four infantry battalions had armoured half-tracks.',
 'vplus141_assault_grenadier_squad_mp': 'Close-range infantry with submachine guns. Rush houses and flanks, stay out of open fields. Fact: about a million MP 40s were built, yet most German soldiers carried a bolt-action rifle until the end.',
 'vplus141_stormtrooper_squad_mp': 'Assault troops with StG 44 rifles for attacks behind the line. Fact: the name goes back to the Stosstrupps of 1915 to 1918, small groups that slipped past strongpoints instead of charging them.',
 'vplus141_urban_assault_panzer_grenadier_squad_mp': 'Panzergrenadiere trained to clear buildings. Fact: after Stalingrad both armies used small mixed assault groups in towns; the Germans called that fighting the Rattenkrieg, the war of the rats.',
 'vplus141_sniper_squad_mp': 'A single marksman who kills from far away. Keep him hidden and guarded. Fact: the most successful Wehrmacht sniper, Matthäus Hetzenauer, was credited with 345 kills.',
 'vplus141_ostruppen_squad_mp': 'Cheap troops for holding cover. Weak in the open. Fact: Ostruppen were men from the occupied Soviet lands, many of them prisoners of war. Some of them faced the Allies in Normandy on D-Day.',
 'vplus141_ostruppen_squad_reserves_mp': 'Reserves that fill gaps in the line quickly. Weak in the open. Fact: by 1943 several hundred thousand Soviet citizens served in German uniform, many of them only to escape the prison camps.',
 'vplus141_assault_officer_squad_luftwaffe_variant_mp': 'Air force officer with his men; calls in help from the air. Fact: from 1942 the Luftwaffe formed about twenty field divisions from its ground staff. They lacked training and lost heavily.',
 'vplus141_officer_squad_mp': 'An officer who strengthens the squads around him. Keep him close to the line but not in it. Fact: German officers led by Auftragstaktik: they were given the goal and chose the way themselves.',
 'field_officer_squad_mp': 'Commands the troops around him, who fight better near him. Fact: a German company was often led by a lieutenant from 1943 on, because so many captains had been lost.',
 'vplus141_assault_officer_squad_mp': 'An officer with four soldiers. His orders help all infantry nearby. Fact: officers near the front often hid their rank badges, because snipers looked for them first.',
 'vplus141_jaeger_officer_squad_mp': 'Command squad of the light infantry with flares, smoke and interrogation. Fact: Jäger divisions wore an oak leaf badge and were made for forests and hills where tanks could not go.',
 'vplus141_volksgrenadier_squad_mp': 'Main infantry of the Oberkommando West. Numerous and useful everywhere. Fact: the Volksgrenadier divisions were set up from autumn 1944 with fewer men but more automatic weapons, and fought in the Ardennes.',
 'vplus141_obersoldaten_squad_mp': 'Veterans for the late battle, strong at long range. Fact: Obersoldat was a real rank for an experienced private who was not chosen to lead others.',
 'vplus141_panzerfusilier_squad_mp': 'Flexible infantry that scouts and fights. Fact: from 1943 a Füsilier battalion replaced the reconnaissance battalion in most German infantry divisions.',
 'vplus141_fallschirmjager_squad_mp': 'Paratroopers for attacks where the enemy is weak. Fact: after the heavy losses on Crete in May 1941 they fought almost only as infantry on the ground.',
 'vplus141_jaeger_light_infantry_recon_squad_mp': 'Scouts who see far and question enemy wounded. Fact: Jäger means hunter; the first Jäger units of the 18th century were formed from foresters.',
 'vplus141_terror_officer_squad_mp': 'An officer who drives his men on with fear, with three guards. Fact: in early 1945 mobile courts-martial could sentence German soldiers to death on the spot.',
 'pioneer_squad_mp': 'Builds the base and light obstacles, repairs vehicles. Fact: in May 1940 pioneers took the first assault troops over the Meuse at Sedan in rubber boats.',
 'vplus150_okw_pioneer_squad_mp': 'Builds the base and light obstacles, repairs vehicles. Fact: German pioneers also cleared minefields, often by feeling for each mine with a bayonet.',
 # Western Allies and Soviets
 'vplus141_riflemen_squad_mp': 'Main infantry of the US Army. Strong at middle range and good at moving forward. Fact: the M1 Garand made the US Army the only one of the war whose standard rifle loaded itself.',
 'vplus141_rear_echelon_squad_mp': 'Builds the base and light obstacles, repairs vehicles. Fact: only a minority of US soldiers overseas fought in the front line; most kept supplies, roads and vehicles going.',
 'vplus141_assault_engineer_squad_mp': 'Engineers for close combat, demolition and heavy defences. Fact: engineers were among the first men on Omaha Beach, blowing gaps in the obstacles under fire.',
 'vplus141_paratrooper_squad_mp': 'Elite infantry from the air. Fact: about 13,000 American paratroopers jumped into Normandy in the night before D-Day.',
 'vplus141_paratrooper_squad_support_mp': 'Paratroopers with support weapons. Fact: in Normandy many of their heavy weapons came down in separate containers and were lost in the flooded fields.',
 'vplus141_pathfinder_squad_mp': 'Scouts who see far and mark targets. Fact: pathfinders jumped before the main force to mark the landing zones with lamps and radio beacons.',
 'vplus141_pathfinder_squad_recon_mp': 'Small scout team that finds the enemy early. Fact: pathfinders jumped before the main force to mark the landing zones with lamps and radio beacons.',
 'vplus141_ranger_squad_mp': 'Elite assault infantry. Fact: on D-Day the 2nd Ranger Battalion climbed the cliffs of Pointe du Hoc, about 30 metres high, with ropes and ladders.',
 'vplus141_riflemen_cavalry_squad_mp': 'Fast infantry for close fights next to vehicles. Fact: the US cavalry had given up its horses by then and scouted in jeeps, armoured cars and light tanks.',
 'vplus141_usf_medic_squad_mp': 'Heals wounded infantry nearby. Fact: thanks to blood plasma, sulfa drugs and penicillin, about 19 of 20 wounded Americans who reached a hospital survived.',
 'vplus141_tommy_squad_mp': 'Main infantry of the British. Hardest to beat in cover. Fact: a trained man could fire 15 aimed shots a minute with the Lee-Enfield rifle.',
 'vplus141_tommy_squad_assault_mp': 'Close-range infantry with submachine guns. Fact: a Sten gun cost only a few pounds and was made of fewer than fifty parts, many of them stamped from sheet metal.',
 'vplus141_tommy_squad_tank_hunter_mp': 'Infantry with weapons against tanks. Fact: the British PIAT threw its bomb with a heavy spring, so it left no smoke trail that gave the shooter away.',
 'vplus141_commando_squad_mp': 'Elite raiders for attacks behind the line. Fact: the Commandos were set up in 1940 to raid occupied Europe. Their green beret came in 1942.',
 'vplus141_infiltration_commando_squad_mp': 'Raiders who appear where the enemy does not expect them. Fact: in 1942 Commandos wrecked the great dry dock of Saint-Nazaire with an old destroyer full of explosives.',
 'vplus141_sniper_british_squad_mp': 'A single marksman who kills from far away. Fact: the British sniper wore the ghillie suit, first made by Scottish gamekeepers for hunting deer.',
 'sapper_squad_mp': 'Builds the base and light obstacles, repairs vehicles. Fact: British sappers put up thousands of Bailey bridges, built from parts that a few men could carry.',
 'vplus141_conscript_squad_mp': 'Cheap and numerous main infantry of the Red Army. Fact: more than 30 million people served in the Soviet armed forces during the war.',
 'vplus141_penal_battalion_mp': 'Desperate men for hard attacks. Fact: Order No. 227 of July 1942, "Not one step back", created the penal units. A man could get out by being wounded.',
 'vplus141_shock_troops_mp': 'Assault troops for close combat. Fact: Soviet assault engineers wore steel breastplates that could stop pistol and submachine gun bullets.',
 'vplus141_guards_troops_mp': 'Elite infantry with weapons against vehicles. Fact: the title "Guards" was given from September 1941 to units that had proved themselves, first after the battle of Yelnya.',
 'vplus141_guards_troops_assault_mp': 'Guards for close combat. Fact: the title "Guards" was given to units that had proved themselves, and brought higher pay.',
 'vplus141_guards_airbourne_mp': 'Paratroopers for attacks where the enemy is weak. Fact: the Soviet Union trained mass parachute jumps already in the 1930s, before any other country.',
 'vplus141_sniper_team_mp': 'Marksmen who kill from far away. Fact: about 2,000 women served as snipers in the Red Army.',
 'vplus141_partisans_rifle_mp': 'Fighters from behind the enemy line. Fact: in August 1943 Soviet partisans blew up tens of thousands of rails in one operation, the "War of the Rails".',
 'vplus141_partisans_lmg_mp': 'Partisans with light machine guns. Fact: partisans fought with whatever they captured, German weapons as well as Soviet ones.',
 'vplus141_partisans_panzerschreck_mp': 'Partisans with a captured Panzerschreck against vehicles. Fact: the Panzerschreck itself was developed from American bazookas captured in Tunisia.',
 'commissar_squad_mp': 'An officer who strengthens the squads around him. Fact: until October 1942 a political commissar had to countersign the orders of a Red Army commander.',
}
MERGE = os.path.join(HERE, 'merge_allies')
def merge_allies_167():
    """Allied officer looks and the USF 17-pounder pit, made in another chat directly in the test pack: every value that differs between its base and its
    version is carried over, everything else stays as it is here."""
    n = [0]; skip = {H('pbgid'), 0x3251a3ee}
    def keyed(t):
        c = collections.Counter(); o = {}
        for e in t: o[(e[0], c[e[0]])] = e; c[e[0]] += 1
        return o
    def go(b, t, m):
        B, T, M = keyed(b), keyed(t), keyed(m)
        assert not set(B) - set(T)
        for k, e in T.items():
            if e[0] in skip: continue
            if k not in B: x = copy.deepcopy(e); _renum([x]); m.append(x); n[0] += 1
            elif e[1] in (100, 101): go(B[k][2], e[2], M[k][2])
            elif e[1:] != B[k][1:]: M[k][1:] = copy.deepcopy(e[1:]); n[0] += 1
    for f in sorted(glob.glob(os.path.join(MERGE, 'theirs', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, os.path.join(MERGE, 'theirs')).replace('\\', '/'); d, t = rgd.load(f); bf = os.path.join(MERGE, 'base', rel)
        if not os.path.exists(bf): t = copy.deepcopy(t); _renum(t); child(t, 'pbgid')[2] = new_id(); added[rel] = (d, t); n[0] += 1; continue
        go(rgd.load(bf)[1], t, added[rel][1] if rel in added else load(rel))
    print('Allied officers and 17-pounder merged: %d changes' % n[0])
def _ours(rel):
    """in the pack already (a base-game file pulled in on top could bring ids that exist twice, which crashes the game)"""
    return rel in added or os.path.exists(os.path.join(ATTR, rel)) or (rel in changed and rgd.save(*changed[rel]) != changed[rel][0])
def infantry_speed_168():
    """Every soldier that came from the base game (officers, their guards, Obersoldaten, partisans, the new command squads) still had its speed of 3.0, while all
    infantry of the original mod, engineers included, has 0.75. They get exactly the engineer's movement values. Files of the original mod keep their own."""
    K = ('speed_max', 'acceleration', 'deceleration', 'rotation_rate', 'rotation_rate_stand', 'rotation_rate_crouch', 'rotation_rate_prone', 'on_ice_overturn_scale', 'on_ice_accel_decel_multiplier')
    ref = rgd.load(os.path.join(ATTR, _ebps_rel('pioneer_mp')))[1]; V = {k: node(ref, 'moving_ext', k) for k in K}; n = []
    rels = {os.path.relpath(f, ATTR).replace('\\', '/') for f in glob.glob(os.path.join(ATTR, 'ebps', 'races', '*', 'soldiers', '**', '*.rgd'), recursive=True)} | {x for x in list(changed) + list(added) if re.match('ebps/races/[^/]+/soldiers/', x)}
    for rel in sorted(rels):
        if not _ours(rel): continue
        t = added[rel][1] if rel in added else load(rel); e = node(t, 'moving_ext', 'speed_max')
        if not e or not (e[2] >= 2.9 or 0 < e[2] < .3 or re.search(r'/vplus161_(166|99)[a-z]?_[^/]*$', rel)) or not node(t, 'moving_ext', 'turn_plan') or node(t, 'moving_ext', 'turn_plan')[2] != 'human': continue
        for k, v in V.items():
            x = node(t, 'moving_ext', k)
            if x and v and x[1:] != v[1:]: log['ai'].append([rel, 'moving_ext/%s (as the engineers, 1.6.8)' % k, x[2], v[2]]); x[1:] = copy.deepcopy(v[1:])
        n.append(os.path.basename(rel)[:-4])
    print('infantry speed 1.6.8: %d soldiers now move like the engineers' % len(n))
ALLIED_168 = {   # squad -> title, text, icon, symbol
 'major_squad_mp': ('General', 'A four-star general with command of the battle: calls artillery and a scout plane, sets a retreat point and can stop retreating squads. Keep him behind the line. Fact: George S. Patton had his stars painted on his polished helmet and wore them on collar and shoulders too, so that every soldier knew him from afar.', None, 'tommysmgsymbol'),
 'captain_squad_mp': (None, 'Company commander with a pistol. Strengthens the men around him, speeds up buildings he supervises and can stop retreating squads. Fact: a captain wore two silver bars; soldiers called them "railroad tracks". In battle many officers covered the bars on the helmet, because snipers looked for them.', None, None),
 'lieutenant_squad_mp': (None, 'Platoon leader with a carbine, fighting among his riflemen. Can stop retreating squads. Fact: a first lieutenant wore one silver bar, a second lieutenant a gold one. Platoon leaders led from the front and had some of the highest losses of the war.', None, None),
 'commissar_commander_squad_mp': (None, None, 'sspanzergrenadiericon', None), 'commissar_squad_mp': (None, None, 'sspanzergrenadiericon', None)}
def allied_168():
    pic = 'ModIcons_%s_' % G[:-1]; n = 0
    for q, (title, text, icon, sym) in ALLIED_168.items():
        for name in (q, 'vplus141_' + q):
            try: rel, st = _sq_tab(name)[:2]
            except (SystemExit, StopIteration, IndexError, AssertionError, TypeError): continue
            if not _ours(rel): continue
            _set_text(st, text=text and _loc(text), title=title and _loc(title), port='ssstormtroopersymbol' if icon else None); n += 1
            for _, inf in _races(st, 'squad_ui_ext'):
                if icon: child(inf, 'icon_name')[2] = pic + icon
                if sym:
                    for e in inf:
                        if e[0] == 0x5826a3fe: e[2] = pic + sym
    print('Allied officers 1.6.8: %d squads' % n)
def texts_167():
    n = 0; no = []
    for q, text in TEXTS_167.items():
        if not _ours(_sq_tab(q)[0]): no.append(q); continue
        _set_text(_sq_tab(q)[1], text=_loc(text)); n += 1
    for q, place in PORT_OF_167.items():
        name = q if q.endswith('_mp') else 'vplus161_%s_squad_mp' % q; _set_text(_sq_tab(name)[1], port=place)
    print('texts 1.6.7: %d descriptions, %d portraits; not in the pack: %s' % (n, len(PORT_OF_167), no))
def light_crews_167():
    """drivers, gunners and passengers' crews of light vehicles, trucks and gun pits wear the V+ uniforms of their army. Tanks keep the black Tiger crew."""
    old = {VOLKS, 'armies\\german\\soldiers\\at_gun\\at_gun', 'armies\\german\\soldiers\\hmg\\hmg', 'armies\\german\\soldiers\\mortar\\mortar'}; n = 0; files = set()
    rels = {os.path.relpath(f, ATTR).replace('\\', '/') for f in glob.glob(os.path.join(ATTR, 'ebps', 'races', '*', '**', '*.rgd'), recursive=True)} | {r for r in changed if r.startswith('ebps/')} | {r for r in added if r.startswith('ebps/')}
    for rel in [r for r in sorted(rels) if _ours(r)]:
        for t in [added[rel][1] if rel in added else load(rel)] + ([INFANTRY_OVERLAY[rel][1]] if rel in INFANTRY_OVERLAY else []):
            for race, info in _races(t, 'crew_ext'):
                for i, r_ in enumerate((child(info, 'role_list') or [0, 0, []])[2]):
                    a = child(r_[2], 'animator_bp')
                    if not a or a[2] not in old: continue
                    own = race if race in RO.SEATS else ('west_german' if a[2] == VOLKS else 'german'); look = RO.SEATS[own][i % 2]; m, _ = RO.model(look, a[2]); p = 'armies\\%s\\soldiers\\%s\\%s' % (UNIFORM_GUID, m, m)
                    WANTED_161.append((look, a[2])); log['ai'].append([rel, 'crew_ext seat of %s: V+ uniform (1.6.7)' % (race or 'any army'), a[2], p]); a[2] = p; n += 1; files.add(rel)
    print('light crews 1.6.7: %d seats in %d vehicles and pits' % (n, len(files)))
def _ab_any(name):
    for root in (ATTR, VANILLA_ATTR):
        h = glob.glob(os.path.join(root, 'abilities', '**', glob.escape(name) + '.rgd'), recursive=True)
        if h: return os.path.relpath(h[0], root).replace('\\', '/')
    raise SystemExit('ability not found: ' + name)
def _slot_167(name, slot, key=None):
    """copy of an ability that differs only in its place on the panel (and its key)"""
    new = 'vplus167_%s_%d' % (name.replace('_mp', ''), slot); src = _ab_any(name); rel = os.path.dirname(src) + '/' + new + '.rgd'
    if rel not in added:
        c = _copy_file(src, rel, True); node(c, 'ability_bag', 'ui_position')[2] = slot
        if key: node(c, 'ability_bag', 'ui_info', 'hotkey_name')[2] = key
    return G + new
def political_167(nt, orders):
    """The political leadership works like a small headquarters: all officer orders, a steady bonus for infantry nearby, and squads can reinforce at Hitler while
    he stands still. Copied from the game: aura of the officer, reinforcement point of the ambulance."""
    ab = node(nt, 'squad_ability_ext', 'abilities')[2]; tmpl = next(x for x in ab if x[1] == 3 and x[2]); keep = [x for x in ab if rgd.name(x[0]) == '$REF' or str(x[2]) == 'blizzard_effect']
    new = [_slot_167('jaeger_interrogation', 21), 'assault_officer_draw_fire', _slot_167('hold_fire_toggle_150m_mp', 24, 'I'), 'officer_smoke_artillery', orders['political_command'], 'luftwaffe_officer_recon_mp', 'heavy_mortar_barrage_officer']
    ab[:] = keep + [[tmpl[0], 3, x] for x in new]
    t = _dressed(_POL_SRC[0]['src'][0][0], _POL_SRC[0]['src'][0][1], 0, True)[1]
    _, amb = rgd.load(os.path.join(VANILLA_ATTR, _ebps_rel('dodge_wc51_ambulance_mp'))) if os.path.exists(os.path.join(VANILLA_ATTR, _ebps_rel('dodge_wc51_ambulance_mp'))) else (0, load(_ebps_rel('dodge_wc51_ambulance_mp')))
    sp = copy.deepcopy(child(amb, 'spawner_ext')); assert sp and not child(t, 'spawner_ext'); node(sp[2], 'reinforce_radius')[2] = 25.0; it = node(sp[2], 'spawn_items')
    if it: it[2][:] = []
    _renum([sp]); t.append(sp)
    ac = node(t, 'action_apply_ext', 'actions'); assert ac; sign = copy.deepcopy(next(e for e in node(amb, 'action_apply_ext', 'actions')[2] if e[1] in (100, 101) and child(e[2], 'action_table')))
    aura = copy.deepcopy(next(e for e in node(load(_ebps_rel('officer_mp')), 'action_apply_ext', 'actions')[2] if rgd.name(e[0]) == 'add_aura'))
    for e in (sign, aura): _renum([e]); ac[2].append(e)
    log['ai'].append(['vplus161_political_command_squad_mp', 'reinforcement point 25 m, officer aura 25 m, 7 orders', '', 'added'])
_POL_SRC = [None]
def prone_167():
    """Prone for every armed infantry squad that has no such button. The game's own toggle (used by V+'s assault engineers) with milder numbers: 40% harder to hit,
    half the suppression, 25% better accuracy, tighter fire; half speed and slow turning. No weapon file and no damage value is touched."""
    src = _ab_any('body_armor_prone_toggle_mp'); made = {}
    L = dict(on=_loc('Prone'), off=_loc('Stand Up'), t1=_loc('The squad lies down: 40% harder to hit, half as easy to pin, 25% better accuracy and tighter fire. Moves at half speed. No effect in heavy cover, or while pinned.'), t2=_loc('The squad gets up and moves at full speed again.'))
    def variant(slot):
        if slot in made: return made[slot]
        n = 'vplus167_prone_%d_mp' % slot; t = _copy_file(src, os.path.dirname(src) + '/' + n + '.rgd', True); b = child(t, 'ability_bag')[2]; child(b, 'ui_position')[2] = slot; ui = child(b, 'ui_info')[2]
        for k, v in (('screen_name', L['on']), ('help_text', L['t1']), ('screen_name_alternate', L['off']), ('help_text_alternate', L['t2']), ('extra_text', L['t1'])): e = child(ui, k); e[1] = 4; e[2] = v
        child(ui, 'hotkey_name')[2] = 'Y'; at = node(b, 'action_list', 'start_self_actions', 'requirement_action', 'action_table')
        for k, v in (('screen_name', L['on']), ('help_text', L['t1'])): e = child(node(at[2], 'ui_unit_modifier_action')[2], k); e[1] = 4; e[2] = v
        ms = node(at[2], 'apply_modifiers_action', 'modifiers')[2]; f = lambda k: next(e for e in ms if e[1] in (100, 101) and rgd.name(e[0]) == k)
        child(f('received_accuracy_modifier')[2], 'value')[2] = 0.6; ms.remove(f('weapon_burst_length_modifier')); made[slot] = G + n; return made[slot]
    posc = {}
    def abt(name):
        for r_, (_, t) in added.items():
            if r_.startswith('abilities/') and os.path.basename(r_)[:-4] == name: return t
        try: return load(_ab_any(name))
        except SystemExit: return None
    def pos(name):
        if name not in posc: t = abt(name); e = t and node(t, 'ability_bag', 'ui_position'); ic = t and node(t, 'ability_bag', 'ui_info', 'icon_name'); posc[name] = e[2] if e and ic and ic[2] else None
        return posc[name]
    entc = {}
    def ent(n_):
        if n_ not in entc:
            r = next((r for r in added if r.startswith('ebps/') and r.endswith('/' + n_ + '.rgd')), None)
            if r: entc[n_] = added[r][1]
            else:
                try: entc[n_] = load(_ebps_rel(n_))
                except (SystemExit, StopIteration, AssertionError, IndexError, TypeError): entc[n_] = None
        return entc[n_]
    def weapon(t):
        return any(weapon(y[2]) if y[1] in (100, 101) else rgd.name(y[0]) == 'weapon' and bool(y[2]) for y in t)
    done = []; full = []; have_ = []
    todo = sorted({os.path.relpath(f, ATTR).replace('\\', '/') for f in glob.glob(os.path.join(ATTR, 'sbps', 'races', '*', 'soldiers', '**', '*.rgd'), recursive=True)} | {r for r in added if re.match('sbps/races/[^/]+/soldiers/', r)} | {r for r in changed if re.match('sbps/races/[^/]+/soldiers/.*_mp', r)})
    for rel in todo:
        n_ = os.path.basename(rel)[:-4]
        if NOT_UNITS_152.search(n_) or re.search(r'mortar|crew|medic|_at_gun|howitzer|heavy_machine_gun|hmg', n_): continue
        if not _ours(rel): continue
        t = added[rel][1] if rel in added else load(rel); ul = node(t, 'squad_loadout_ext', 'unit_list'); sab = node(t, 'squad_ability_ext', 'abilities')
        if not ul or not sab: continue
        es = [str(child(e[2], 'type')[2]).split(':')[-1] for e in ul[2] if e[1] in (100, 101) and child(e[2], 'type') and child(e[2], 'type')[2]]; es = [ent(x) for x in dict.fromkeys(es)]; es = [x for x in es if x]
        if not es or not any(node(x, 'combat_ext', 'hardpoints') and weapon(node(x, 'combat_ext', 'hardpoints')[2]) for x in es): continue
        have = [str(e[2]).split(':')[-1] for e in sab[2] if e[1] == 3 and rgd.name(e[0]) != '$REF' and e[2]] + [str(y[2]).split(':')[-1] for x in es for y in (node(x, 'ability_ext', 'abilities') or [0, 0, []])[2] if y[1] == 3 and y[2] and rgd.name(y[0]) != '$REF']
        old = next((e for e in sab[2] if e[1] == 3 and str(e[2]).split(':')[-1] == 'body_armor_prone_toggle_mp'), None)
        if old: old[2] = variant(23); done.append(n_); log['ai'].append([rel, 'squad_ability_ext/abilities (1.6.8)', 'body_armor_prone_toggle_mp', 'the new prone']); continue
        if any('prone' in x for x in have): have_.append(n_); continue   # snipers: their prone also hides them
        used = {pos(x) for x in have}; q = next((q for q in (23, 24, 32, 22, 21, 34, 33, 31) if q not in used), None)
        if q is None: full.append(n_); continue
        sab[2].append([H('ability'), 3, variant(q)]); done.append(n_); log['ai'].append([rel, 'squad_ability_ext/abilities (1.6.7)', '', 'prone, place %d' % q])
    old_prone_169(variant)
    print('prone 1.6.7: %d squads, already had one: %s, no free place: %s' % (len(done), have_, full))
# ---------------- 1.6.9 ----------------
CAMO_169 = re.compile(r'camouflage|_camo$|_camo_mp$|ambush_mp$')
def _squads_169():
    rels = {os.path.relpath(f, ATTR).replace('\\', '/') for f in glob.glob(os.path.join(ATTR, 'sbps', 'races', '**', '*.rgd'), recursive=True)} | {r for r in list(added) + list(changed) if r.startswith('sbps/races/')}
    for rel in sorted(rels):
        if _ours(rel): yield rel, os.path.basename(rel)[:-4], (added[rel][1] if rel in added else load(rel))
def old_prone_169(variant):
    """the original mod's own prone button (conscript_evasive_tactics_mp, key Z) goes from every squad of every army; the new one takes its place"""
    n = []
    for rel, name, t in _squads_169():
        ab = node(t, 'squad_ability_ext', 'abilities')
        if not ab: continue
        old = [e for e in ab[2] if e[1] == 3 and re.search(r'evasive_tactics', str(e[2]))]
        if not old: continue
        have = [e for e in ab[2] if e[1] == 3 and 'vplus167_prone' in str(e[2])]
        old[0][2] = variant(23); gone = [id(x) for x in old[1:] + have]; ab[2][:] = [e for e in ab[2] if id(e) not in gone]
        n.append(name); log['ai'].append([rel, 'squad_ability_ext/abilities (1.6.9)', 'conscript_evasive_tactics_mp', 'the new prone'])
    print('old prone button removed 1.6.9:', len(n), n)
def no_hiding_169():
    """The game itself draws every hidden man see-through, no model or material changes that. So only snipers hide; everybody else is always drawn normally."""
    n = []
    for rel, name, t in _squads_169():
        if 'sniper' in name or 'ania' in name or 'rozashanina' in name: continue
        ab = node(t, 'squad_ability_ext', 'abilities')
        if not ab: continue
        x = [e for e in ab[2] if e[1] == 3 and e[2] and rgd.name(e[0]) != '$REF' and CAMO_169.search(str(e[2]).split(':')[-1]) and 'hold_fire' not in str(e[2]) and 'vehicle_camo' not in str(e[2])]
        if not x: continue
        ab[2][:] = [e for e in ab[2] if id(e) not in {id(y) for y in x}]; n.append((name, [str(y[2]).split(':')[-1] for y in x])); log['ai'].append([rel, 'squad_ability_ext/abilities (1.6.9)', ', '.join(str(y[2]) for y in x), '(removed: no see-through men)'])
    print('no more see-through men 1.6.9: %d squads' % len(n)); [print('   ', *x) for x in n]
def one_page_169():
    """USF and Soviet Tech 1: eleven squads fit on one page (place 34 is the rally flag), so the page buttons go"""
    pl = SLOTS + (33,)
    for race in ('soviet', 'aef'):
        brel = POSTS['soviet'] if race == 'soviet' else os.path.dirname(POSTS['aef']) + '/' + USF_INF_BLD + '.rgd'; t = added[brel][1] if brel in added else load(brel)
        it = node(t, 'spawner_ext', 'spawn_items')[2]; own = []
        for e in it:
            q = (child(e[2], 'squad')[2] or '').split(':')[-1]
            if not q: continue
            rt = node(_sq_tab(q)[1], 'squad_requirement_ext', 'requirement_table'); r = [x for x in rt[2] if 'page_std_' + race in str(child(x[2], 'upgrade_name') and child(x[2], 'upgrade_name')[2])]
            if r: own.append(((child(r[0][2], 'is_present')[2]), child(e[2], 'ui_position')[2], e, q, rt, r[0]))
        own.sort(key=lambda x: (x[0], x[1])); assert len(own) == 11, (race, len(own))
        for k, (_, _, e, q, rt, r) in enumerate(own): child(e[2], 'ui_position')[2] = pl[k]; rt[2].remove(r)
        for ab in [child(t, 'ability_ext')[2]]:
            a = child(ab, 'abilities')[2]; m = len(a); a[:] = [x for x in a if not re.search('vplus150_(next|back)_std_' + race, str(x[2]))]; assert len(a) == m - 2, race
        print('one page 1.6.9:', race, [(pl[k], x[3]) for k, x in enumerate(own)])
def special_engineers_169():
    """the Soviet special engineers were locked until the second phase and carried the conscript's picture: now ready from the start like the German ones, with their own picture"""
    _, st = _sq_tab('assault_engineer_section_mp'); rt = node(st, 'squad_requirement_ext', 'requirement_table'); m = len(rt[2]); rt[2][:] = [x for x in rt[2] if 'battle_phase_2' not in str(child(x[2], 'upgrade_name') and child(x[2], 'upgrade_name')[2])]; assert len(rt[2]) == m - 1
    for _, inf in _races(st, 'squad_ui_ext'):
        child(inf, 'icon_name')[2] = 'Icons_units_unit_soviet_assault_infantry'
def searchlight_169():
    """the lamp's own switch (state 'light' of the model) is turned on when it is built; the game shows it by day and by night"""
    r = next(r for r in added if r.endswith('/vplus164_searchlight_mp.rgd')); t = added[r][1]; src = rgd.load(glob.glob(os.path.join(VANILLA_ATTR, 'ebps', '**', 'german_bunker.rgd'), recursive=True)[0])[1]; hit = []
    def f(x):
        for e in x:
            if e[1] in (100, 101):
                if rgd.name(e[0]) == 'animator_set_state': hit.append(e)
                f(e[2])
    f(src); a = copy.deepcopy(hit[0]); _renum([a])
    for k, v in (('state_machine_name', 'light'), ('do_action_state_name', 'on'), ('undo_action_state_name', 'off')): child(a[2], k)[2] = v
    node(t, 'construction_ext', 'on_construction_actions')[2].append(a)
SHELL_169 = {'shell_heavy', 'shell_medium', 'shell_heavy_offmap', 'shell_medium_offmap'}
def quiet_shells_169():
    """barrages without the light trail in the air. Only the picture of the flying shell is exchanged; damage, spread, impact, sound and flight are the same file as before."""
    use = collections.defaultdict(set)
    for R in (VANILLA_ATTR, ATTR):
        for f in glob.glob(os.path.join(R, 'weapon', '**', '*_mp.rgd'), recursive=True) + glob.glob(os.path.join(R, 'weapon', '**', '155mm_artillery.rgd'), recursive=True):
            b = node(rgd.load(f)[1], 'weapon_bag', 'projectile', 'projectile')
            if b and b[2]: use[str(b[2]).split(':')[-1]].add(os.path.basename(f)[:-4])
    n = []
    for p, w in sorted(use.items()):
        if not re.search(r'mortar|howitz|artillery|offmap|barrage|barage|grw|_ig_18|105|152|25_pounder|25lb', p + ' ' + ' '.join(w)) or re.search(r'isu|sherman|su76|17_pounder|flak|pepper|bofors|mine|dot|flame|incendiary', p + ' ' + ' '.join(w) if len(w) < 3 else p): continue
        rel = next((r for r in added if r.startswith('ebps/') and r.endswith('/' + p + '.rgd')), None)
        if not rel:
            h = [os.path.relpath(x, R).replace('\\', '/') for R in (ATTR, VANILLA_ATTR) for x in glob.glob(os.path.join(R, 'ebps', '**', p + '.rgd'), recursive=True)]
            if not h: continue
            rel = h[0]
        q = os.path.join(ATTR, rel); q = q if os.path.exists(q) else os.path.join(VANILLA_ATTR, rel); t0 = added[rel][1] if rel in added else rgd.load(q)[1]
        a = node(t0, 'entity_blueprint_ext', 'animator'); m = str(a[2]).split('\\')[-1] if a else ''
        if m not in SHELL_169: continue
        a = node(added[rel][1] if rel in added else load(rel), 'entity_blueprint_ext', 'animator'); v = 'armies\\%s\\soldiers\\x_%s\\x_%s' % (UNIFORM_GUID, m, m); log['ai'].append([rel, 'entity_blueprint_ext/animator (no light trail)', a[2], v]); a[2] = v; n.append(p)
    k = 0
    for f in glob.glob(os.path.join(VANILLA_ATTR, 'weapon', '**', '*straf*.rgd'), recursive=True):
        rel = os.path.relpath(f, VANILLA_ATTR).replace('\\', '/'); e = node(load(rel), 'weapon_bag', 'fx_tracer_name')
        if e and e[2]: log['ai'].append([rel, 'weapon_bag/fx_tracer_name (strafing run)', e[2], '']); e[2] = ''; k += 1
    print('barrages without light trail 1.6.9: %d shells, %d strafing guns' % (len(n), k))
def models_169():
    """model lists of the pack: all armies get the richer standing poses, the OKW pioneers get the MP 40 that their model list never had"""
    U = '..\\\\%s\\\\soldiers\\\\' % UNIFORM_GUID; d = os.path.join('data', 'art', 'armies')
    def put(rel, s): o = os.path.join(MOD, rel); os.makedirs(os.path.dirname(o), exist_ok=True); open(o, 'wb').write(s.encode('latin1'))
    for f, sw in (('completemotiontree', (('rifle', 'v_rifle_a'), ('sub_machine_guns', 'v_smg_a'))), ('newmotiontree', (('rifle_new', 'v_riflen_a'), ('sub_machine_guns', 'v_smg_a')))):
        rel = os.path.join(d, 'common', f + '.abp'); s = open(os.path.join(SRC, rel), 'rb').read().decode('latin1')
        for a, b in sw:
            x = '"weapons\\\\%s\\\\%s"' % (a, a); assert s.count(x) == 1, (f, a, s.count(x)); s = s.replace(x, '"%s%s\\\\%s"' % (U, b, b))
        put(rel, s)
    s = open(os.path.join(HERE, 'assault_pioneer.abp'), 'rb').read().decode('latin1'); x = '\t"..\\\\..\\\\weapons\\\\smg_mp44_default\\\\smg_mp44_default",'; assert s.count(x) == 1
    put(os.path.join(d, 'west_german', 'soldiers', 'assault_pioneer', 'assault_pioneer.abp'), s.replace(x, x + '\r\n\t"..\\\\..\\\\..\\\\german\\\\weapons\\\\smg_mp40\\\\smg_mp40",'))
def soviet_looks_169():
    """commissar and commissar general in field uniforms of their own (Allied uniform pack)"""
    U = 'armies\\7e3d90b4c15a4f86a2d85b0f9c61e7d3\\soldiers\\'; n = 0
    for e_, look in (('commissar_mp', 'v_su_commissar'), ('vplus141_hp80_commissar_officer_mp', 'v_su_general')):
        rel = next((r for r in added if r.startswith('ebps/') and r.endswith('/' + e_ + '.rgd')), None); t = added[rel][1] if rel else load(_ebps_rel(e_)); a = node(t, 'entity_blueprint_ext', 'animator'); assert 'v_su_commander' in a[2], (e_, a[2]); a[2] = U + look + '\\' + look; n += 1
    print('Soviet officers 1.6.9:', n)
# ---------------- 1.7.0: the squads under their old names (CheatCommands and other tools spawn those) and the crews ----------------
ALSO_170 = {'luftwaffe_officer_squad_tow': ('51', '58c', '112el1', '66a'), 'urban_assault_light_infantry': ('67al3', '102', '113el1', '68bl3')}
LIGHT_170 = re.compile(r'sdkfz_22[1-3]|sdkfz221|halftrack|sdkfz_25[01]|opel_blitz|panzerwerfer|puma_sdkfz_234|kubelwagen|sws_')
def old_names_170():
    """GRENADIER_SQUAD_MP and the like still showed the game's own men; only the squads of V+ (vplus141_...) wore the uniforms. Same looks, texts and pictures for both now; guns, health and prices of the old names stay as they were."""
    todo = {q[9:]: tuple(l) for q, l in RO.DRESS if q.startswith('vplus141_')}; todo.update(ALSO_170); done = []
    for q, looks in todo.items():
        try: rel, st = _sq_tab(q)
        except (SystemExit, IndexError, StopIteration, AssertionError, FileNotFoundError): print('   no squad', q); continue
        if not os.path.exists(os.path.join(ATTR, rel)): _renum(st)   # base-game file: action ids of its own
        ul = _type_list(st); men = []
        for e in ul: men += [child(e[2], 'type')[2]] * int(round(child(e[2], 'num')[2]))
        L = [looks[k % len(looks)] for k in range(len(men))]; ul[:] = _fill(ul, copy.deepcopy(ul[0]), list(zip(L, men))); done.append('%s %d' % (q, len(men)))
        for jq, old, look in RO.JOIN:
            if jq != 'vplus141_' + q: continue
            def w_(tab):
                for e in tab:
                    if e[1] in (100, 101): w_(e[2])
                    elif e[1] == 3 and rgd.name(e[0]) == 'unit_type' and str(e[2]).split(':')[-1] == old: e[2] = G + _dressed(look, 'vplus141_hp80_assault_officer_grenadiers_bodyguard_mp' if old == 'terror_officer_guard_mp' else old, 4)[0]
            w_(st)
        if q not in ALSO_170:
            a, b = child(st, 'squad_ui_ext'), child(_sq_tab('vplus141_' + q)[1], 'squad_ui_ext')
            if a and b: a[2][:] = copy.deepcopy(b[2]); _renum(a[2])
        log['ai'].append([rel, 'squad_loadout_ext/unit_list (1.7.0)', 'the game\'s own men', ', '.join(map(str, L))])
    print('old names dressed 1.7.0:', done)
def crews_left_170():
    """gun and light-vehicle crews that still showed the game's own men (Pak 43 and howitzer of OKW, small mortar, men who leave a light vehicle)"""
    K = {'atgun88_crew_mp', 'atgun_crew_mp', 'mortar_team_crew_mp', 'mortar_crew_mp', 'howitzer_crew_mp', 'okw_howitzer_crew_mp', 'ger_light_vehicle_crew_mp', 'vplus149_okw_ger_light_vehicle_crew_mp', 'mg42_crew_mp', 'flak_emplacement_crew'}; n = []
    more = ['okw_howitzer_105mm_le_fh18_artillery_mp', 'pak43_88mm_at_gun_squad_westgerman_mp', 'grw34_81mm_mortar_squad_mp'] + ['ger_light_vehicle_crew_%d_man_mp' % k for k in (1, 2, 3)]
    for q in more: _sq_tab(q)
    rels = {os.path.relpath(f, ATTR).replace('\\', '/') for f in glob.glob(os.path.join(ATTR, 'sbps', 'races', '*german', '**', '*.rgd'), recursive=True)} | {r for r in list(added) + list(changed) if re.match('sbps/races/(west_)?german/', r)}
    for rel in sorted(rels):
        if not (_ours(rel) or rel in changed or rel in added): continue
        nme = os.path.basename(rel)[:-4]; t = added[rel][1] if rel in added else (changed[rel][1] if rel in changed else None)
        if t is None:
            d = open(os.path.join(ATTR, rel), 'rb').read()
            if not any(k.encode() in d for k in K): continue
            t = load(rel)
        lo = node(t, 'squad_loadout_ext', 'unit_list')
        for e in (list(lo[2]) if lo else []):
            ty = child(e[2], 'type'); c = str(ty[2]).split(':')[-1] if ty else ''
            if c not in K: continue
            okw = 'west_german' in rel or 'okw' in nme or 'okw' in c; L = (RO.OKW_MG if okw else RO.OST_MG) if c == 'mg42_crew_mp' else ((RO.OKW_GUN if okw else RO.OST_GUN) if 'light_vehicle' not in c else (('69', '108', '77b') if okw else ('63', '111', '64b')))
            k = int(round(child(e[2], 'num')[2])); i = lo[2].index(e); lo[2][i:i + 1] = _fill(lo[2], e, [(L[j % len(L)], ty[2]) for j in range(k)]); n.append(nme)
    print('crews left 1.7.0:', n)
def light_seats_170():
    """light vehicles are always driven by the gun crews of their army, tanks always by the black panzer crew"""
    n = b = 0; files = set(); src = 'armies\\german\\soldiers\\vehicle_crew\\vehicle_crew'
    rels = {os.path.relpath(f, R).replace('\\', '/') for R in (ATTR, VANILLA_ATTR) for f in glob.glob(os.path.join(R, 'ebps', 'races', '*german', 'vehicles', '**', '*.rgd'), recursive=True)} | {r for r in added if re.match('ebps/races/(west_)?german/vehicles/', r)}
    for rel in sorted(rels):
        nme = os.path.basename(rel)[:-4]
        if not LIGHT_170.search(nme) or 'panzer_iv' in nme or not (_ours(rel) or not os.path.exists(os.path.join(ATTR, rel))): continue
        t0 = added[rel][1] if rel in added else None
        if t0 is None:
            f = os.path.join(ATTR, rel); f = f if os.path.exists(f) else os.path.join(VANILLA_ATTR, rel); d = open(f, 'rb').read()
            if rel not in changed and src.encode() not in d and b'ger_vehicle_crew' not in d: continue
        for t in [t0 if t0 is not None else load(rel)] + ([INFANTRY_OVERLAY[rel][1]] if rel in INFANTRY_OVERLAY else []):
            for race, info in _races(t, 'crew_ext'):
                if race not in ('german', 'west_german', ''): continue
                own = 'west_german' if race == 'west_german' or (race == '' and '/west_german/' in rel) else 'german'
                for i, r_ in enumerate((child(info, 'role_list') or [0, 0, []])[2]):
                    a = child(r_[2], 'animator_bp')
                    if not a or a[2] not in (src, VOLKS): continue
                    base = VOLKS if own == 'west_german' else 'armies\\german\\soldiers\\at_gun\\at_gun'; look = RO.SEATS[own][i % 2]; m, _ = RO.model(look, base); WANTED_161.append((look, base)); v = 'armies\\%s\\soldiers\\%s\\%s' % (UNIFORM_GUID, m, m); log['ai'].append([rel, 'crew_ext seat of %s: gun crew (1.7.0)' % (race or 'any army'), a[2], v]); a[2] = v; n += 1; files.add(nme)
            for race, info in _races(t, 'recrewable_ext'):
                if race not in ('german', 'west_german', ''): continue
                for e in info:
                    m = re.search(r'^(.*?)(vplus149_okw_)?ger_vehicle_crew_([123])_man_mp$', e[2]) if e[1] == 3 and isinstance(e[2], str) else None
                    if not m: continue
                    k = 'ger_light_vehicle_crew_%s_man_mp' % m.group(3); v = G + 'vplus149_okw_' + k if race == 'west_german' else k; log['ai'].append([rel, 'bail-out crew of a light vehicle: gun crew (1.7.0)', e[2], v]); e[2] = v; b += 1; files.add(nme)
    print('light vehicles 1.7.0: %d seats, %d bail-out crews' % (n, b), sorted(files))
def _gun_copy_173(src, new, vis, state, own):
    """a V+ gun with the same values; only the names of its picture and movements differ"""
    r = _w_rel(src); n = os.path.dirname(r) + '/' + new + '.rgd'
    if n not in added:
        t = _copy_file(r, n, True); a = node(t, 'weapon_bag', 'anim_table')[2]
        T = dict(visibility_name=vis, state_name=state, cooldown_time_name='', track_horizontal='', track_vertical='')
        if own: N = own if isinstance(own, str) else 'SubMachineGun'; T.update(cooldown_time_name=N + '_CoolDownTime', track_horizontal=N + '_Angle', track_vertical=N + '_Tilt')
        for k, v in T.items(): child(a, k)[2] = v
    return G + new
GUN_ICONS_179 = {'mp40_1': 'fallschirmjagerassaulticon', 'mp40_2': 'grw3650mmmortaricon', 'stg_1': 'm17gasmask', 'stg_2': 'm67fragabilityicon', 'luger_2': 'fallschirmjagerassaultsymbol'}   # places of the sheet nothing uses; one gun = one gun, two guns = two (asset/gunicons.py)
def gun_icon(k, n): return 'ModIcons_%s_%s' % (G[:-1], GUN_ICONS_179['%s_%d' % (k, n)])
def two_guns_173():
    """Two guns at the same time: the right hand keeps the soldier's own gun, the left one gets a Luger, MP 40 or StG 44 on a second weapon place. Some officers have it from
    the start, squads with MP 40, StG 44 or Luger can buy it (1 or 2 men, never more than two per squad). Way of the game itself: Shock Troops get their PPSh the same way.
    No existing weapon file changes; the second gun has the values of the first."""
    van = lambda f, n: rgd.load(glob.glob(os.path.join(VANILLA_ATTR, f, '**', n + '.rgd'), recursive=True)[0])[1]
    shock = next(e for e in node(van('ebps', 'shock_troops_mp'), 'action_apply_ext', 'actions')[2] if rgd.name(e[0]) == 'requirement_action'); addw, chg = child(node(shock[2], 'action_table')[2], 'add_weapon'), child(node(shock[2], 'action_table')[2], 'change_weapon')
    remw = child(node(shock[2], 'action_table')[2], 'remove_weapon'); donor = next(e for e in node(load(_ebps_rel('assault_officer_mp')), 'combat_ext', 'hardpoints')[2] if e[1] in (100, 101))
    luger = lambda: _gun_copy_173(LUGER, 'vplus172_left_luger_mp', 'Lugel_Visible', 'Pistol_Statl', False)
    rluger = lambda: _gun_copy_173(LUGER, 'vplus173_right_luger_mp', 'Lugar_Visible', 'SubMachineGun_State', True)
    M40, S44 = 'mp40_smg_veteran_mp', 'stg44_veteran_carbine_mp'
    X = 'SubMachineGux'   # 1.7.8: right gun of men with two guns: same values, movements of its own set
    r40 = lambda g: _gun_copy_173(g, 'vplus178_right_%s' % g, 'MP4Q_Visible', X + '_State', X)
    r44 = lambda g: _gun_copy_173(g, 'vplus178_right_%s' % g, 'MP4R_Visible', X + '_State', X)
    rlug = lambda: _gun_copy_173(LUGER, 'vplus178_right_luger_mp', 'Lugat_Visible', X + '_State', X)
    left40 = lambda g: _gun_copy_173(g, 'vplus173_left_%s' % g, 'MP4L_Visible', 'SubMachineGun_Statl', False)
    left44 = lambda g: _gun_copy_173(g, 'vplus173_left_%s' % g, 'MP4M_Visible', 'SubMachineGun_Statm', False)
    storm = next(e for e in next(e for e in child(van('sbps', 'stormtrooper_squad_mp'), 'squad_action_apply_ext')[2] if e[0] == 0xc4ddb307)[2] if rgd.name(e[0]) == 'requirement_action')
    ref = lambda n: G + n if glob.glob(os.path.join(ATTR, 'weapon', '**', n + '.rgd'), recursive=True) or any(r.endswith('/' + n + '.rgd') and r.startswith('weapon/') for r in added) else n
    ent = lambda n: next(t for r, (_, t) in added.items() if r.startswith('ebps/') and r.endswith('/' + n + '.rgd'))
    hps = lambda t: node(t, 'combat_ext', 'hardpoints')[2]
    def gun(t): x = [y for y in node(hps(t)[0][2], 'weapon_table')[2] if y[1] in (100, 101)]; assert x; return x[0]
    def place(t, w=None):
        """a further weapon place, empty or with a gun; returns its number"""
        h = copy.deepcopy(donor); _renum(h[2]); child(h[2], 'parent_hardpoint')[2] = 1.0; x = node(h[2], 'weapon_table')
        if w: child(next(y for y in x[2] if y[1] in (100, 101))[2], 'weapon')[2] = w
        else: x[2][:] = []
        hps(t).append(h); return float(sum(1 for y in hps(t) if y[1] in (100, 101)))
    def may_shoot(t, w):
        """the entity's own rule for what its gun may shoot at, also for the other gun"""
        ac = node(t, 'action_apply_ext', 'actions'); main = str(child(gun(t)[2], 'weapon')[2]).split(':')[-1]
        o = [e for e in (ac[2] if ac else []) if e[1] in (100, 101) and any(str(y[2]) == 'action\\override_weapon_target_prereq_action.lua' for y in e[2]) and any(y[1] == 3 and str(y[2]).split(':')[-1] == main for y in e[2])]
        for e in o:
            c = copy.deepcopy(e); _renum([c])
            for y in c[2]:
                if y[1] == 3 and str(y[2]).split(':')[-1] == main: y[2] = w
            ac[2].append(c)
        return len(o)
    def free_hand():
        """stands on the second weapon place while the left hand is empty; can never shoot"""
        r = _w_rel('mosin_nagant_rifle_conscript_dummy'); n = os.path.dirname(r) + '/vplus176_free_hand.rgd'
        if n not in added:
            t = _copy_file(r, n, True); b = child(t, 'weapon_bag')[2]; node(b, 'range')[2][:] = copy.deepcopy(node(load(_w_rel(M40)), 'weapon_bag', 'range')[2])   # 1.7.8: the reach of the real guns; with 0 the squad walked closer instead of shooting
            node(b, 'behaviour', 'enable_auto_target_search')[2] = False; child(b, 'name')[2] = 'V+ free hand'
            assert not child(child(b, 'anim_table')[2], 'visibility_name')[2] and not child(child(b, 'anim_table')[2], 'state_name')[2]
        return G + 'vplus176_free_hand'
    def also(t, i, w):
        """the game only changes to a gun that stands in the soldier's own list for that weapon place"""
        x = node([h for h in hps(t) if h[1] in (100, 101)][i][2], 'weapon_table')[2]; y = [z for z in x if z[1] in (100, 101)]
        if any(child(z[2], 'weapon')[2] == w for z in y): return
        c = copy.deepcopy(y[0]); child(c[2], 'weapon')[2] = w; x.append(c)
    done = {}
    for rel, (_, t) in sorted(added.items()):   # from the start
        m = re.match(r'ebps/.*/vplus161_([0-9]+[a-z]*)_[^/]*\.rgd$', rel)
        if not m or m.group(1) not in RO.DUAL0: continue
        k = m.group(1); gs = [str(child(y[2], 'weapon')[2]) for y in node(hps(t)[0][2], 'weapon_table')[2] if y[1] in (100, 101)]
        if k == '97' and len(gs) == 2:   # his StG 44 (both guns stood in the list, the game picked one)
            wt = node(hps(t)[0][2], 'weapon_table')[2]; wt[:] = [y for y in wt if not (y[1] in (100, 101) and 'luger' in str(child(y[2], 'weapon')[2]))]; gs = [g for g in gs if 'luger' not in g]
        if len(gs) != 1: raise SystemExit('%s %s' % (rel, gs))
        m4 = ref('assault_grenadier_mp40'); may_shoot(t, m4); child(gun(t)[2], 'weapon')[2] = m4; gs = [m4]   # 1.7.9: MP 40 in the right hand, Luger in the left
        w = gs[0].split(':')[-1]; new = luger() if RO.DUAL0[k] == 'luger' else left40(w); may_shoot(t, new)
        assert 'mp40' in w or 'mp44' in w or 'stg44' in w, (k, w)
        place(t, new); done.setdefault(k, w); log['ai'].append([rel, 'combat_ext/hardpoints (1.7.3)', w, 'second gun ' + new.split(':')[-1]])
    assert set(done) == set(RO.DUAL0), set(RO.DUAL0) - set(done)
    TXT = {'mp40': {'two': ('Two MP 40', '%s an MP 40 in each hand. Twice the fire up close.', gun_icon('mp40', 2), 50.0)}, 'stg': {'two': ('Two StG 44', '%s an StG 44 in each hand. Twice the fire.', gun_icon('stg', 2), 60.0)}, 'luger': {'two': ('Second Luger', '%s a Luger in each hand.', gun_icon('luger', 2), 15.0), 'mp40': ('MP 40 and Luger', '%s an MP 40 in the right hand and keeps the Luger in the left.', gun_icon('mp40', 1), 25.0), 'stg': ('StG 44 and Luger', '%s an StG 44 in the right hand and keeps the Luger in the left.', gun_icon('stg', 1), 30.0)}}
    TXT['cmd'] = {'two': TXT['mp40']['two'], 'luger': ('Luger in the left hand', '%s a Luger in the left hand next to his MP 40.', gun_icon('luger', 2), 15.0)}
    def carried(w):
        """1.8.7: one gun is carried with the movements of the rifle, two guns with those of the submachine gun: the game itself keeps these two apart. Same values"""
        return _gun_copy_173(w, 'vplus187_carried_%s' % w, 'Rifle_BAR_Visible', 'Rifle_State', 'Rifle')
    n = []
    for q, kind, men in RO.BUY:
        _, st = _sq_tab(q); ul = [str(child(e[2], 'type')[2]).split(':')[-1] for e in _type_list(st) for _ in range(int(child(e[2], 'num')[2]))]; key = q.replace('vplus141_', '').replace('vplus161_', '').replace('_squad', '').replace('_mp', '')
        names = {k: 'vplus173_%s_%s' % (key, k) for k in TXT[kind] if (q not in RO.ONLY40 or k == 'mp40') and (q not in RO.NOSTG or k != 'stg')}; ents = [ent(ul[i]) for i in men]; assert len({id(x) for x in ents}) == len(men)
        full = {str(child(gun(t)[2], 'weapon')[2]) for t in ents}; assert len(full) == 1, full; own = full.pop(); w = own.split(':')[-1]; assert {'mp40': 'mp40', 'cmd': 'mp40', 'stg': 'stg44', 'luger': 'luger'}[kind] in w, (q, w)
        hp = {place(t, free_hand()) for t in ents}; assert len(hp) == 1, (q, hp); HP = hp.pop()   # 1.8.45: officers with a flare pistol have it on the second place
        sx = child(st, 'squad_action_apply_ext')
        if not sx: sx = copy.deepcopy(child(van('sbps', 'stormtrooper_squad_mp'), 'squad_action_apply_ext')); [x[2].__setitem__(slice(None), []) for x in sx[2] if x[1] in (100, 101)]; st.append(sx)
        men_ = next(e for e in sx[2] if e[0] == 0xc4ddb307)[2]
        def swap(up, right, left):
            """way of the game itself (Stormtroopers' MP 40, Penals' SVT, Tommies' Bren): squad has the upgrade and the soldier's second place is still free -> he takes both guns"""
            r = copy.deepcopy(storm); node(r[2], 'requirement_table', 'required_squad_upgrade', 'upgrade_name')[2] = G + up; q_ = next(e for e in child(r[2], 'requirement_table')[2] if e[0] == 0x6fa6e22b)[2]; child(q_, 'weapon')[2] = free_hand(); child(q_, 'hardpoint_name')[2] = 'hardpoint_%02d' % HP
            T = child(r[2], 'action_table')[2]; i = next(i for i, e in enumerate(T) if rgd.name(e[0]) == 'change_weapon'); d = copy.deepcopy(T[i])
            for e, p, w_ in ((T[i], 1.0, right), (d, HP, left)): child(e[2], 'hardpoint')[2] = p; child(e[2], 'weapon')[2] = w_
            T.insert(i + 1, d); _renum([r]); men_.append(r)
        for k in names:
            if kind == 'luger': right = rluger() if k == 'two' else ref('assault_grenadier_mp40') if k == 'mp40' else ref(S44); left = luger()
            else: right = own; left = luger() if k == 'luger' else left44(w) if kind == 'stg' else left40(w)
            for t in ents: also(t, int(HP) - 1, left); may_shoot(t, left); also(t, 0, right); may_shoot(t, right)
            swap(names[k], right, left)
        if kind != 'luger':   # until then the gun is carried in both hands
            one = carried(w)
            for t in ents: also(t, 0, one); may_shoot(t, one); L0 = node([h for h in hps(t) if h[1] in (100, 101)][0][2], 'weapon_table')[2]; y = next(z for z in L0 if z[1] in (100, 101) and child(z[2], 'weapon')[2] == one); L0.remove(y); i0 = next(i for i, z in enumerate(L0) if z[1] in (100, 101)); L0.insert(i0, y); assert child(gun(t)[2], 'weapon')[2] == one
        slots = int(node(st, 'squad_item_slot_ext', 'num_slots')[2]) if node(st, 'squad_item_slot_ext', 'num_slots') else 0
        ue = child(st, 'squad_upgrade_ext')
        if not ue: ue = copy.deepcopy(child(_sq_tab('vplus141_grenadier_squad_mp')[1], 'squad_upgrade_ext')); child(ue[2], 'upgrades')[2][:] = []; st.append(ue)
        L = child(ue[2], 'upgrades')[2]; used = set()
        for x in L:
            if x[1] == 3 and x[2]:
                f = str(x[2]).split(':')[-1]; g = [y for rt in (ATTR, VANILLA_ATTR) for y in glob.glob(os.path.join(rt, 'upgrade', '**', f + '.rgd'), recursive=True)]; tt = next((z for r, (_, z) in added.items() if r.startswith('upgrade/') and r.endswith('/' + f + '.rgd')), None) or rgd.load(g[0])[1]; used.add(int(node(tt, 'upgrade_bag', 'ui_position')[2]))
        free = [i for i in (3, 4, 5, 6, 7, 2, 1) if i not in used]; who = 'One man gets' if len(men) == 1 else 'Two men get'
        if ents and kind in ('luger', 'cmd'): who = 'The leader gets' if kind == 'cmd' else 'He gets'
        for pos, (k, (title, text, icon, muni)) in zip(free, [z_ for z_ in TXT[kind].items() if z_[0] in names]):
            r, t = _vanilla_copy('stormtrooper_mp40_package_mp', 'upgrade', names[k]); b = child(t, 'upgrade_bag')[2]; ui = child(b, 'ui_info')[2]
            for kk, v in (('screen_name', title), ('help_text', text % who), ('extra_text', 'The special of this squad.')): e = child(ui, kk); e[1] = 4; e[2] = _loc(v)
            child(ui, 'icon_name')[2] = icon; child(ui, 'hotkey_name')[2] = ''; node(b, 'time_cost', 'cost', 'munition')[2] = muni if len(men) == 2 or kind == 'luger' or k == 'luger' else round(muni * .6 / 5) * 5.0; node(b, 'time_cost', 'time_seconds')[2] = 10.0; child(b, 'ui_position')[2] = pos
            rq = child(b, 'requirements'); tm = copy.deepcopy(next(x for x in rq[2] if rgd.name(x[0]) == 'required_squad_upgrade')); size = copy.deepcopy(node(b, 'actions', 'requirement_action', 'requirement_table', 'required_slot_item_size')); rq[2][:] = []
            for o in names:
                if o != k: x = copy.deepcopy(tm); child(x[2], 'upgrade_name')[2] = G + names[o]; rq[2].append(x)
            ac = child(b, 'actions')[2]
            if slots:   # the squad's slots are full after that, so nobody gets a third big gun into full hands
                ir, it = _vanilla_copy('stormtrooper_mp40_slot_item_dummy_mp', 'slot_item', 'vplus173_two_guns_%d' % slots); child(child(it, 'slot_item_bag')[2], 'slot_size')[2] = float(slots)
                size = copy.deepcopy(size); child(size[2], 'required_free_slot_size')[2] = float(slots); rq[2].append(copy.deepcopy(size)); ra = next(x for x in ac if rgd.name(x[0]) == 'requirement_action')
                node(ra[2], 'action_table', 'slot_item_add', 'slot_item')[2] = G + 'vplus173_two_guns_%d' % slots; node(ra[2], 'requirement_table', 'required_slot_item_size', 'required_free_slot_size')[2] = float(slots)
            else: ac[:] = []
            L.append([H('upgrade'), 3, G + names[k]])
        n.append((key, len(men), list(names)))
    _, st = _sq_tab('vplus161_white_tunics_squad_mp')
    u = node(st, 'squad_upgrade_ext', 'upgrades')[2]; m = len(u); u[:] = [x for x in u if str(x[2]).split(':')[-1] != 'assault_grenadier_veteran_squad_leader_mp']; assert len(u) == m - 1   # two men, no third one with two guns
    for rel, (_, t) in sorted(added.items()):   # a man with the same look in another squad, who never gets a second gun, carries his in both hands too
        if False and re.match(r'ebps/.*/vplus161_94g_[^/]*\.rgd$', rel) and 'vplus187_carried' not in str(child(gun(t)[2], 'weapon')[2]): w = child(gun(t)[2], 'weapon')[2].split(':')[-1]; assert 'mp40' in w, w; one = carried(w); may_shoot(t, one); child(gun(t)[2], 'weapon')[2] = one; print('    carried', rel)
    # 1.7.9: field officers change the Luger for one MP 40; Panzergrenadiers carry the G43
    for q in RO.SWAP:
        _, st = _sq_tab(q); t = ent(str(child(_type_list(st)[0][2], 'type')[2]).split(':')[-1]); own = child(gun(t)[2], 'weapon')[2]; assert 'luger' in own; new = ref(M40); also(t, 0, new); may_shoot(t, new); up = 'vplus179_%s_mp40' % q.replace('vplus161_', '').replace('_squad_mp', '')
        sx = child(st, 'squad_action_apply_ext')
        if not sx: sx = copy.deepcopy(child(van('sbps', 'stormtrooper_squad_mp'), 'squad_action_apply_ext')); [x[2].__setitem__(slice(None), []) for x in sx[2] if x[1] in (100, 101)]; st.append(sx)
        r = copy.deepcopy(storm); node(r[2], 'requirement_table', 'required_squad_upgrade', 'upgrade_name')[2] = G + up; q_ = next(e for e in child(r[2], 'requirement_table')[2] if e[0] == 0x6fa6e22b)[2]; child(q_, 'weapon')[2] = own; child(q_, 'hardpoint_name')[2] = 'hardpoint_01'
        c = child(node(r[2], 'action_table')[2], 'change_weapon'); child(c[2], 'hardpoint')[2] = 1.0; child(c[2], 'weapon')[2] = new; _renum([r]); next(e for e in sx[2] if e[0] == 0xc4ddb307)[2].append(r)
        _, u = _vanilla_copy('stormtrooper_mp40_package_mp', 'upgrade', up); b = child(u, 'upgrade_bag')[2]; ui = child(b, 'ui_info')[2]
        for kk, v in (('screen_name', 'MP 40'), ('help_text', 'He puts the Luger away and takes an MP 40.'), ('extra_text', 'The special of this squad.')): e = child(ui, kk); e[1] = 4; e[2] = _loc(v)
        child(ui, 'icon_name')[2] = gun_icon('mp40', 1); child(ui, 'hotkey_name')[2] = ''; node(b, 'time_cost', 'cost', 'munition')[2] = 20.0; node(b, 'time_cost', 'time_seconds')[2] = 10.0; child(b, 'ui_position')[2] = 3; child(b, 'requirements')[2][:] = []; child(b, 'actions')[2][:] = []
        ue = child(st, 'squad_upgrade_ext')
        if not ue: ue = copy.deepcopy(child(_sq_tab('vplus141_grenadier_squad_mp')[1], 'squad_upgrade_ext')); child(ue[2], 'upgrades')[2][:] = []; st.append(ue)
        child(ue[2], 'upgrades')[2].append([H('upgrade'), 3, G + up])
    g43 = ref('g43_rifle_veteran_mp'); pg = 0
    for e in _type_list(_sq_tab('vplus141_panzer_grenadier_squad_mp')[1]):
        t = ent(str(child(e[2], 'type')[2]).split(':')[-1]); x = [y for y in node(hps(t)[0][2], 'weapon_table')[2] if y[1] in (100, 101)]; assert len(x) == 1 and 'mp40' in str(child(x[0][2], 'weapon')[2]); may_shoot(t, g43); child(x[0][2], 'weapon')[2] = g43; pg += 1
    for q in ('vplus141_terror_officer_squad_mp', 'terror_officer_squad_mp'): _set_text(_sq_tab(q)[1], title=_loc('Terror Officer'))   # the game's own name is Sturm Offizier
    print('two guns 1.7.9: from the start', sorted(done), '; to buy', n, '; Panzergrenadiers with G43', pg)
def walk_like_engineers_178():
    """All rifle squads of all armies walk like the German engineers: staggered, men left and right, some in front and some behind, instead of one block. Crews of guns, mortars and machine guns keep their own order."""
    ref = child(_sq_tab('pioneer_squad_mp')[1], 'squad_formation_ext')[2]; n = 0
    keep = re.compile(r'(hmg|mg42|mg34|maxim|dshk|vickers|m1919|m2hb|mortar|howitzer|_gun|gun_|pak|flak|artillery|crew|team_weapon|sniper|nebel|werfer|puppchen|ig_18|pounder|zis)', re.I)
    for rel in sorted({os.path.relpath(p, ATTR).replace('\\', '/') for p in glob.glob(os.path.join(ATTR, 'sbps', 'races', '*', 'soldiers', '**', '*.rgd'), recursive=True)} | {x for x in list(changed) + list(added) if re.match('sbps/races/[^/]+/soldiers/', x)}):
        if keep.search(os.path.basename(rel)) and 'assault' not in rel: continue
        t = added[rel][1] if rel in added else load(rel); f = child(t, 'squad_formation_ext')
        if not f or not child(f[2], 'cover_formation_table') or str(node(f[2], 'cover_formation_table', 'tp_open')[2]).startswith(('hmg', 'mortar', 'at_gun')): continue
        for k in ('squad_distribution_table', 'cover_formation_table', 'combat_follower_cover_search_radius', 'move_dest_cover_search_radius'):
            a, b = child(f[2], k), child(ref, k)
            if a and b: a[1:] = copy.deepcopy(b[1:])
        if rel not in added and not os.path.exists(os.path.join(ATTR, rel)): _renum(t)   # a file of the base game that comes in new: its numbers must be free
        n += 1
    print('walk like the engineers 1.7.8: %d squads' % n)
def walk_normal_186():
    """1.8.6: every squad walks as before 1.7.8 again; the engineers, who always walked staggered, get the order of the Grenadiers"""
    ref = child(_sq_tab('grenadier_squad_mp')[1], 'squad_formation_ext')[2]; n = []
    for rel in sorted({os.path.relpath(p, ATTR).replace('\\', '/') for p in glob.glob(os.path.join(ATTR, 'sbps', 'races', '*', 'soldiers', '**', '*.rgd'), recursive=True)} | {x for x in list(changed) + list(added) if re.match('sbps/races/[^/]+/soldiers/', x)}):
        if not re.search(r'pioneer|engineer|sapper|echelon', os.path.basename(rel)): continue
        t = added[rel][1] if rel in added else load(rel); f = child(t, 'squad_formation_ext')
        if not f or not child(f[2], 'cover_formation_table') or str(node(f[2], 'cover_formation_table', 'tp_open')[2]) != 'staggered_column': continue
        for k in ('squad_distribution_table', 'cover_formation_table', 'combat_follower_cover_search_radius', 'move_dest_cover_search_radius'):
            a, b = child(f[2], k), child(ref, k)
            if a and b: a[1:] = copy.deepcopy(b[1:])
        if rel not in added and not os.path.exists(os.path.join(ATTR, rel)): _renum(t)
        n.append(os.path.basename(rel)[:-4])
    print('normal walk 1.8.6: engineers', n)
def menus_186():
    """1.8.6: every gun that is built belongs to the special engineers; what does not fit stands on a second page. The machine gun nests of 1.8.3 leave the menus"""
    log_ = []
    def group(t, menu): return next((g_ for g_ in node(t, 'squad_engineer_ext', 'construction_groups')[2] if child(g_[2], 'construction_menu')[2] == menu), None)
    def out(q, names):
        r, t = _sq_tab(q); its = child(group(t, 'advanced')[2], 'construction_items')[2]; k = [e for e in its if e[1] in (100, 101) and str(child(e[2], 'ebp')[2]).split(':')[-1] in names]; assert len(k) == len(names), (q, len(k)); its[:] = [e for e in its if e not in k]; log['ai'].append([r, 'build menu (1.8.6)', ', '.join(names), ''])
        return k
    for q, x in (('pioneer_squad_mp', ''), ('vplus150_okw_pioneer_squad_mp', 'okw_')): out(q, [a % x for a in ('vplus182_%sflak88_mp', 'vplus182_%ssfh18_mp', 'vplus183_%smg08_mp')])
    out('vplus141_rear_echelon_squad_mp', ['vplus183_m1917a1_mp'])
    m = next(x for r, (_, x) in added.items() if r == 'construction_menu/' + FORT_MENU + '.rgd'); mb = child(m, 'construction_menu_bag')
    for k, v in (('screen_name', 'Production Buildings 2'), ('help_text', 'Next page of the production buildings.')): e = child(mb[2], k); e[1] = 4; e[2] = _loc(v)
    child(mb[2], 'ui_position')[2] = 33; child(mb[2], 'icon_name')[2] = 'Icons_commands_icon_command_build_advanced'   # 23 is the prone button
    for q, x in (('vplus_sturmpioneer_squad_mp', ''), ('vplus151_okw_sturmpioneer_squad_mp', 'okw_'), ('assault_pioneer_squad_mp', 'okw_')):
        r, t = _sq_tab(q); gs = node(t, 'squad_engineer_ext', 'construction_groups'); assert group(t, G + FORT_MENU) is None; g_ = copy.deepcopy(group(t, 'advanced')); child(g_[2], 'construction_menu')[2] = G + FORT_MENU; its = child(g_[2], 'construction_items')[2]; tm = its[0]; its[:] = []
        for slot, b in ((11, 'vplus182_%sflak88_mp' % x), (12, 'vplus182_%ssfh18_mp' % x)): e = copy.deepcopy(tm); child(e[2], 'ebp')[2] = G + b; child(e[2], 'ui_position')[2] = slot; its.append(e)
        gs[2].append(g_); log['ai'].append([r, 'second build page (1.8.6)', '', 'Flak 88, sFH 18'])
    print('menus 1.8.6: heavy guns on the second page of the Assault Pioneers, machine gun nests removed')
def trucks_187():
    """1.8.7: the supply truck of the base game stands still on a point again and unloads (its own ability: fuel and munition income of the base game, boxes and barrels next to it); three squads fit in. The three headquarters an sWS turns into are grey"""
    van = lambda f, n: rgd.load(glob.glob(os.path.join(VANILLA_ATTR, f, '**', n + '.rgd'), recursive=True)[0])[1]; vt = van('ebps', 'opel_blitz_supply_truck_mp'); c = 0
    for n in ('opel_blitz_supply_truck_mp', 'vplus184_okw_opel_blitz_supply_truck_mp'):
        t = _own(_bld(n)); child(child(t, 'hold_ext')[2], 'num_squad_slots')[2] = 3.0
        for k in ('supply_ext', 'territory_ext'):
            if not child(t, k): x = copy.deepcopy(child(vt, k)); _renum(x[2]); t.append(x)
        ab = node(t, 'ability_ext', 'abilities')[2]
        for a in ('supply_truck_lockdown', 'opel_supply_territory_check'): e = copy.deepcopy(next(e for e in ab if e[1] == 3 and 'lua' not in str(e[2]))); e[2] = a; ab.append(e)
        ac = node(t, 'action_apply_ext', 'actions')[2]
        for e in node(vt, 'action_apply_ext', 'actions')[2]:
            if rgd.name(e[0]) == 'animator_set_state' and child(e[2], 'state_machine_name')[2] in ('set_random_supplies', 'supplies_loaded'): x = copy.deepcopy(e); _renum(x[2]); ac.append(x); c += 1
        log['ai'].append([_bld(n), 'supply truck lockdown of the base game, 3 squads (1.8.7)', '', ''])
    assert c == 4, c
    hq = {'heavy_armor_support_mp': 2, 'infantry_support_mp': 0, 'light_armor_support_mp': 0}; mod = lambda i: 'armies\\%s\\vehicles\\pb_hq%d_okw\\pb_hq%d_okw' % (ART_GUID, i, i); seen = {}
    for n in ('heavy_armor_support_mp', 'infantry_support_mp', 'light_armor_support_mp'):
        a = node(_own(_bld(n)), 'entity_blueprint_ext', 'animator'); i = int(str(a[2])[-1]); assert str(a[2]).endswith('base_building_0%d' % i); seen[a[2]] = a[2] = mod(i)
    for q in ('construct_infantry_barracks', 'construct_armored_infantry_command', 'construct_tank_command'):
        g = node(_own(_rel_any(q, 'abilities')), 'ability_bag', 'cursor_ghost_blueprint'); g[2] = seen.get(g[2], g[2])
    print('trucks 1.8.7: lockdown on 2 trucks, 3 painted headquarters', sorted(seen))
def pages_1810():
    """1.8.10: one building button for the special engineers of Ostheer and OKW again, with page 1 / page 2 like the tank factory: an arrow on the squad's card
    switches a hidden player flag, and every building shows on its own page only"""
    FM = G + FORT_MENU; pg = _flag('page_eng'); two = set(); one = set()
    for q in ('vplus_sturmpioneer_squad_mp', 'vplus151_okw_sturmpioneer_squad_mp', 'assault_pioneer_squad_mp'):
        r, t = _sq_tab(q); gs = node(t, 'squad_engineer_ext', 'construction_groups')[2]; g = {child(x[2], 'construction_menu')[2]: x for x in gs if isinstance(x[2], list)}
        its = child(g['advanced'][2], 'construction_items')[2]; more = child(g[FM][2], 'construction_items')[2]; nm = lambda e: child(e[2], 'ebp')[2].split(':')[-1]
        for e in its:
            if e[1] in (100, 101):
                if nm(e) == 'bunker_mp':   # other squads build it too: the engineers get one of their own, otherwise it would leave their menu as well
                    src = _bld('bunker_mp'); new = os.path.dirname(src) + '/vplus1810_bunker_mp.rgd'
                    if new not in added: _copy_182(src, new)
                    child(e[2], 'ebp')[2] = G + 'vplus1810_bunker_mp'
                one.add(nm(e))
        for e in more: two.add(nm(e)); its.append(e)
        gs.remove(g[FM]); ab = node(t, 'squad_ability_ext', 'abilities')[2]
        for n in (_page_next, _page_back): ab.append([H('ability'), 3, n(pg)])
        log['ai'].append([r, 'one building button with two pages (1.8.10)', '', 'page 2: ' + ', '.join(nm(e) for e in more)])
    assert len(two) == 4 and not one & two, (one, two)
    for n in sorted(one | two):
        t = _own(_rel_any(n, 'ebps')); q_ = _req_flag(pg, n in two, 'display'); e = child(t, 'requirement_ext'); rt = child(e[2], 'requirement_table')
        if rt: rt[2].append(q_)
        else: raise SystemExit('1.8.10: no requirement table: ' + n)
    print('pages 1.8.10: special engineers, page 1 %d, page 2 %d buildings' % (len(one), len(two)))
def _page_next(pg):
    if 'n' not in _eng_btn: _eng_btn['n'] = _button('next_eng', 33, 'next', 'Next Page (page 1 of 2)', 'Production Buildings, page 1 of 2. Shows page 2 in the building menu. Free, buys nothing.', [(pg, False)], pg, True)
    return _eng_btn['n']
def _page_back(pg):
    if 'b' not in _eng_btn: _eng_btn['b'] = _button('back_eng', 33, 'back', 'Previous Page (page 2 of 2)', 'Production Buildings, page 2 of 2. Goes back to page 1. Free, buys nothing.', [(pg, True)], pg, False)
    return _eng_btn['b']
_eng_btn = {}
# ---------------- 1.8.20: roster gaps, more looks inside the Allied squads, stances, firing arcs of vehicles ----------------
STANCES = {'k': 'k', 't': 't', 'n': 'n', 'l': 'l', 'm': 'm', 's': 's', 'a': 'a', 'r': 'r'}   # set of the rifle -> set of the submachine gun (made for the German soldiers in 1.6.9 / 1.7.8, trees169.py)
NEW_SETS_1821 = {('rifle', 'm'), ('rifle', 's'), ('smg', 'l'), ('smg', 'm'), ('smg', 's')}   # made in 1.8.21 (asset/newtrees.py), they live in the Allies pack
def _set_path(kind, x): return '%s/soldiers/v_%s_%s/v_%s_%s' % (ART_GUID if (kind, x) in NEW_SETS_1821 else UNIFORM_GUID, kind, x, kind, x)
def _stance(o, x, who, head=None):
    """the man's movement lists with another set of standing, kneeling and running poses; 'o' = officer with a pistol"""
    r = []; n = 0
    for p in o:
        b = p.lower(); q = re.fullmatch(r'common/(?:vplus18\d_)?(new|complete)motiontree\.abp', b)
        if q: r.append('common/vplus1820_%smotiontree_%s%s.abp' % (q.group(1), x, '_gu' if head else '')); n += 1
        elif x == 'o': k = b == 'common/weapons/pistol/pistol'; r.append(UNIFORM_GUID + '/soldiers/v_pistol_o/v_pistol_o' if k else p); n += k
        elif re.fullmatch(r'common/weapons/rifle(_new)?/rifle(_new)?', b) or re.search(r'/v_rifle(n?)_[aklnrt]/', b): r.append(_set_path('rifle', x)); n += 1
        elif b == 'common/weapons/sub_machine_guns/sub_machine_guns' or re.search(r'/v_smg_[aknrt]/', b): r.append(_set_path('smg', x)); n += 1
        else: r.append(p)
    if not n: raise SystemExit('1.8.20: no movement list found for %s: %s' % (who, o[:12]))
    return r
def volks_behaviour_1833():
    """Volksgrenadiers fight with the game's own Guards plan (dash to cover, two bounds, flank men wait and move up) in the game's own wide skirmish line. No combat value changes."""
    n = 0
    for f in glob.glob(os.path.join(MOD, 'attrib', 'attrib', 'sbps', '**', '*.rgd'), recursive=True):
        if os.path.basename(f)[:-4] not in ('vplus141_volksgrenadier_squad_mp', 'volksgrenadier_squad_mp'): continue
        d, t = rgd.load(f); rel = os.path.relpath(f, MOD); e = node(t, 'squad_combat_behaviour_ext', 'squad_ai_file'); assert e[2] == 'riflemen-infantry-plan', e[2]
        log['ai'].append([rel, 'squad_combat_behaviour_ext/squad_ai_file', e[2], 'vplus-aggressive-plan']); e[2] = 'vplus-aggressive-plan'
        e = node(t, 'squad_combat_behaviour_ext', 'squad_ai_retaliation_file'); log['ai'].append([rel, 'squad_combat_behaviour_ext/squad_ai_retaliation_file (while holding a place)', e[2], 'vplus-hold-plan']); e[2] = 'vplus-hold-plan'
        c = node(t, 'squad_formation_ext', 'cover_formation_table')
        for x in c[2]:
            if x[2] == 'new_standard_blob': x[2] = 'guard_skirmish_line'; n += 1
        open(f, 'wb').write(rgd.save(d, t))
    o = os.path.join(MOD, 'data', 'squadai'); os.makedirs(o, exist_ok=True); shutil.copyfile(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vplus_aggressive_plan.squadai'), os.path.join(o, 'vplus-aggressive-plan.squadai')); shutil.copyfile(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'vplus_hold_plan.squadai'), os.path.join(o, 'vplus-hold-plan.squadai'))
    print('volks behaviour: open ground places changed', n)
def _both(sub):
    """relative path -> file for every attribute file of the pack below sub, own files first"""
    o = {}
    for r in (SRC, MOD):
        for f in glob.glob(os.path.join(r, 'attrib', 'attrib', *sub.split('/'), '**', '*.rgd'), recursive=True): o[os.path.relpath(f, r).replace('\\', '/')] = f
    return o
def _keep35(rel, d, t): o = os.path.join(MOD, rel); os.makedirs(os.path.dirname(o), exist_ok=True); open(o, 'wb').write(rgd.save(d, t))
def look_1835():
    """1.8.35. (1) Smaller hit effects (the game's own smaller ones). (2) Carried machine guns show their trace again (thinned model copies).
    (3) Volksgrenadiers: quicker, leaders ahead, last man behind. Only what is seen and the walking speed of the Volksgrenadiers; damage, accuracy, range and suppression stay."""
    n = {'infantry': 0, 'mg': 0, 'auto': 0, 'lmg trace': 0}
    VT = {}
    for f in glob.glob(os.path.join(VANILLA_ATTR, 'weapon', '**', 'light_machine_gun', '*.rgd'), recursive=True):
        if os.path.getsize(f) < 72: continue
        t = rgd.load(f)[1]; a, b_ = node(t, 'weapon_bag', 'fx_tracer_name'), node(t, 'weapon_bag', 'fx_tracer_speed')
        if a and a[2]: VT[os.path.basename(f)[:-4]] = (a[2], b_[2])
    VT.update({'vplus183_mg30_mp': ('fx_lmg_mg34_tracer', 120.0), 'vplus183_mg15_mp': ('fx_lmg_mg34_tracer', 120.0), 'vplus183_zb30_mp': ('fx_lmg_bren_tracer', 120.0)})
    # the game does not load own hit effect files from a mod, so every weapon uses the next smaller hit effect of the game: pistol .4, smg .5, flak_dense_small .5 (rifle .6, sniper 1.5, hmg 1.0, 20 mm and flak 1.0)
    SETS = {'pistol': {'bullet', 'smg', 'sniper', 'hmg'}, 'smg': {'hmg', 'hmg_large', 'bullet'}, 'flak_dense_small': {'20mmshell', 'flak', 'flak_dense', 'antitank_light'}}
    for rel, f in sorted(_both('weapon').items()):
        if os.path.getsize(f) < 72: continue
        b = os.path.basename(rel)[:-4]; d, t = rgd.load(f); m = node(t, 'weapon_bag', 'fx_munition_name'); p = node(t, 'weapon_bag', 'projectile', 'projectile'); ch = 0
        if not m or not m[2] or '/shrapnel/' in rel: continue
        pr = str(p[2]).split(':')[-1] if p and p[2] else ''; at_rifle = bool(re.search(r'ptrs|ptrd|panzerbusche|boys|solothurn|model_35_atr', b))
        if pr.startswith(('flak_shell_', 'flak_37mm')) and not at_rifle: pre, w = 'flak_dense_small', 'auto'
        elif '/sub_machine_gun/' not in rel and ('/machine_gun/' in rel or (m[2] in ('hmg', 'hmg_large') and '/small_arms/' in rel)): pre, w = None, 'mg'   # 1.8.40: machine guns keep the hit effect they always had
        elif not at_rifle and ('/small_arms/' in rel and m[2].lower() in SETS['pistol'] and not re.search('mortar|smoke|flare|grenade', b)): pre, w = 'pistol', 'infantry'
        else: continue
        if pre and m[2].lower() in SETS[pre]: log['ai'].append([rel, 'weapon_bag/fx_munition_name (smaller hit effect, look only)', m[2], pre]); m[2] = pre; n[w] += 1; ch = 1
        e = node(t, 'weapon_bag', 'fx_tracer_name')
        if '/light_machine_gun/' in rel and e and not e[2] and not pr and b in VT:
            sp = node(t, 'weapon_bag', 'fx_tracer_speed'); log['ai'].append([rel, 'weapon_bag/fx_tracer_name (carried machine gun, thin trace)', '', VT[b][0]]); e[2] = VT[b][0]; sp[2] = VT[b][1]; n['lmg trace'] += 1; ch = 1
        if ch: _keep35(rel, d, t)
    V = {'79g': 1.1, '110dl2': 1.1, '108al5': 1.0, '69a': 1.0, '109bl6': .92}; done = []
    for rel, f in _both('ebps/races/west_german/soldiers').items():
        b = os.path.basename(rel)[:-4]; q = re.search(r'(?:vplus161|m95)_(79g|110dl2|108al5|69a|109bl6)_volksgrenadier_mp', b)
        if not q: continue
        d, t = rgd.load(f); e = node(t, 'moving_ext', 'speed_max')
        if not 1.0 < e[2] < 1.2: continue
        for k, v in (('speed_max', r4(.75 * 1.45 * 1.15 * V[q[1]])), ('acceleration', 2.4), ('deceleration', 3.9)):
            e = node(t, 'moving_ext', k); log['ai'].append([rel, 'moving_ext/%s (Volksgrenadiers, leaders ahead 1.8.35)' % k, e[2], v]); e[2] = v
        _keep35(rel, d, t); done.append(b)
    print('look 1.8.35:', n, '| Volksgrenadiers with own speed:', done)
def look_1837():
    """1.8.37, only what is seen. (1) The trace of every hand-held gun flies at the speed of the Kar98k's trace (the others were too fast to see). (2) Hit effects: machine guns, light guns up to 45 mm and medium guns
    use the effect names whose files the asset pack brings in exact sizes (asset/impact37.py). Bullets, shells and their real speed, damage, accuracy and range stay."""
    n = {'trace speed': 0, 'mg': 0, 'light gun': 0, 'medium gun': 0}
    LIGHT = re.compile(r'^(m5a1_stuart_m6_37mm|m8_greyhound_m6_37mm|kv-8_45mm|t70_m1938_45mm|pak36_37mm_at_gun|53k_45mm_m1937_at_gun)')
    for rel, f in sorted(_both('weapon').items()):
        if os.path.getsize(f) < 72: continue
        b = os.path.basename(rel)[:-4]; d, t = rgd.load(f); m = node(t, 'weapon_bag', 'fx_munition_name'); p = node(t, 'weapon_bag', 'projectile', 'projectile'); s = node(t, 'weapon_bag', 'fx_tracer_speed'); ch = 0
        pr = str(p[2]).split(':')[-1] if p and p[2] else ''
        if pr.startswith('bullet_') and s and s[2] > 120.0: log['ai'].append([rel, 'weapon_bag/fx_tracer_speed (trace slow enough to be seen, look only)', s[2], 120.0]); s[2] = 120.0; n['trace speed'] += 1; ch = 1
        new = None
        if m and m[2]:
            # machine guns keep the hit effect 'smg' of 1.8.36 again (1.8.38), its size is in the asset pack
            if m[2] == 'shell_medium' and ('/tank_gun/' in rel or '/anti_tank_gun/' in rel): new, w = ('antitank_light', 'light gun') if LIGHT.match(b) else ('shell_75mm', 'medium gun')
        if new: log['ai'].append([rel, 'weapon_bag/fx_munition_name (hit effect size, look only)', m[2], new]); m[2] = new; n[w] += 1; ch = 1
        if ch: _keep35(rel, d, t)
    print('look 1.8.37:', n)
def men_1837():
    """1.8.37. (1) How a killed man falls: the pack sent every man killed by a bullet into the few falls of a sniper's victim; now he falls the way he is hit, and one in three goes down as a ragdoll. Same kills, same chances.
    (2) a small blood puff from the bullet that takes him down. (3) Volksgrenadiers: own staggered formation (front men about 5 m ahead, last man 4 m behind, looser hold), quicker start and brake, shorter waits between the dashes."""
    fn = lambda *q: next(f for f in (os.path.join(r, 'attrib', 'attrib', *q) for r in (MOD, SRC)) if os.path.exists(f)); n = 0
    d0, t0 = rgd.load(next(f for r, f in _both('ebps/races/west_german/soldiers').items() if 'vplus161_79g_volksgrenadier_mp' in r)); tpl = next(e for e in node(t0, 'cover_ext', 'tp_open', 'actions')[2] if rgd.name(e[0]) == 'animator_set_action')
    for c, ragdoll in (('soldier_killed', 0), ('soldier_sniped', 0), ('make_casualty', None)):   # 1.8.38: no ragdoll any more, men froze in their last pose
        f = fn('critical', c + '.rgd'); rel = 'attrib/attrib/critical/' + c + '.rgd'; d, t = rgd.load(f); A = node(t, 'critical_bag', 'actions')
        if ragdoll is not None:
            e = node(t, 'critical_bag', 'actions', 'make_dead', 'death_reaction_table', 'death_reaction', 'death_reaction'); assert e[2] == 'sniped_death', e; pass   # 1.8.39: stays 'sniped_death': by 'normal' men froze in their last pose; the soldier models now have the 8 ordinary falls there
        if ragdoll: e = node(t, 'critical_bag', 'actions', 'make_dead', 'death_intensity'); log['ai'].append([rel, 'make_dead/death_intensity (falls as a ragdoll)', e[2], 'death_intensity_ragdoll']); e[2] = 'death_intensity_ragdoll'
        x = copy.deepcopy(tpl); child(x[2], 'action_name')[2] = 'single_player\\blood_squirt_rapid'; next(y for y in x[2] if y[0] == 0x3251a3ee)[2] = new_action_id(); A[2].append(x); log['ai'].append([rel, 'actions/animator_set_action (small blood puff)', '', child(x[2], 'action_name')[2]]); _keep35(rel, d, t); n += 1
    PL = {'squad_formations/guard_skirmish_line': 'squad_formations/vplus_volks_dash', 'formations/squad_guard_skirmish_line': 'formations/vplus_volks_squad', 'formations/element_guard_skirmish_core': 'formations/vplus_volks_core'}
    SP = {'vplus_volks_squad': {1: (0., 0.), 2: (.8, 5.), 3: (-4.4, -4.), 4: (4.2, 1.6)}, 'vplus_volks_core': {1: (0., 0.), 2: (-2.6, -2.4)}}
    for old, new in PL.items():
        d, t = rgd.load(os.path.join(VANILLA_ATTR, old + '.rgd')); child(t, 'pbgid')[2] = new_id(); b = new.split('/')[1]
        if b == 'vplus_volks_dash': node(t, 'squad_formation_bag', 'squad_formation')[2] = G + 'vplus_volks_squad'; node(t, 'squad_formation_bag', 'element_core_formation')[2] = G + 'vplus_volks_core'
        else:
            node(t, 'formation_bag', 'follower_move_slop')[2] = 2.5
            for i, (x, y) in SP[b].items(): node(t, 'formation_bag', 'spots', 'spot_%02d' % i, 'pos_x')[2] = x; node(t, 'formation_bag', 'spots', 'spot_%02d' % i, 'pos_y')[2] = y
        _keep35('attrib/attrib/' + new + '.rgd', d, t); log['ai'].append(['attrib/attrib/' + new + '.rgd', 'new formation for the Volksgrenadiers', old, new])
    k = 0
    for rel, f in _both('sbps').items():
        if os.path.basename(rel)[:-4] not in ('vplus141_volksgrenadier_squad_mp', 'volksgrenadier_squad_mp'): continue
        d, t = rgd.load(f)
        for x in node(t, 'squad_formation_ext', 'cover_formation_table')[2]:
            if x[2] == 'guard_skirmish_line': log['ai'].append([rel, 'cover_formation_table/' + str(rgd.name(x[0])), x[2], 'vplus_volks_dash']); x[2] = G + 'vplus_volks_dash'; k += 1
        _keep35(rel, d, t)
    V = {'79g': 1.12, '110dl2': 1.12, '108al5': 1.0, '69a': 1.0, '109bl6': .90}; m = 0
    for rel, f in _both('ebps/races/west_german/soldiers').items():
        q = re.search(r'(?:vplus161|m95)_(79g|110dl2|108al5|69a|109bl6)_volksgrenadier_mp', os.path.basename(rel)[:-4])
        if not q: continue
        d, t = rgd.load(f); e = node(t, 'moving_ext', 'deceleration')
        if abs(e[2] - 3.9) > .01: continue
        for key, v in (('speed_max', r4(.75 * 1.45 * 1.15 * V[q[1]])), ('acceleration', 3.2), ('deceleration', 5.0)): e = node(t, 'moving_ext', key); log['ai'].append([rel, 'moving_ext/%s (Volksgrenadiers 1.8.37)' % key, e[2], v]); e[2] = v
        _keep35(rel, d, t); m += 1
    assert n == 3 and k and m; print('men 1.8.37: falls', n, 'places', k, 'men', m)
def look_1838():
    """1.8.38, only what is seen. (1) StG 44, MKb 42 and M95 aim their trace at the name their gun model knows (they named the MP 40's or Kar98k's). (2) Hand guns without a flying bullet get the trace that the
    game draws itself back (the pack had taken the name out); the asset pack brings those traces in the thin widths. (3) The burning of flak hits shows no big fire any more. Damage, accuracy and range stay."""
    TR = {'1911_pistol_target': 'fx_1911_pistol_tracer', 'colt45_target': 'colt45_tracer', 'nagant_pistol_target': 'fx_nagant_pistol_tracer', 'luger_target': 'pistol_tracer', 'pistol_l_target': 'pistol_l_tracer', 'pistol_r_target': 'pistol_r_tracer',
          'fx_g34_sniperfire_target': 'fx_g34_sniperfire_tracer', 'garand_rifle_target': 'fx_garand_rifle_tracer', 'kar98_target': 'kar98_tracer', 'lee_enfield_target': 'fx_lee_enfield_tracer', 'm1_carbine_target': 'm1_carbine_tracer',
          'mosin_nagant_sniper_target': 'fx_mosin_nagant_sniper_tracer', 'nagant_rifle_target': 'fx_mosin_nagant_rifle_tracer', 'svt40_target': 'svt40_tracer', 'mp40_target': 'mp40_tracer', 'mp44_default_target': 'mp44_default_tracer',
          'mp44_infrared_target': 'mp44_infrared_tracer', 'smg_greasegun_target': 'smg_m3_greasegun_tracer', 'smg_ppsh41_target': 'smg_ppsh41_tracer', 'smg_sten_target': 'fx_sten_tracer', 'smg_thompson_target': 'smg_thompson_tracer',
          'lmg_bar_target': 'fx_lmg_1919a6_tracer', 'lmg_bren_target': 'fx_lmg_bren_tracer', 'lmg_dp28_target': 'lmg_dp28_tracer', 'lmg_vickers_target': 'lmg_vickers_tracer', 'rifle_bar_target': 'fx_bar_rifle_tracer', 'rifle_fg42_target': 'fx_fg42_rifle_tracer'}
    n = {'aim': 0, 'trace': 0, 'fire': 0}
    for rel, f in sorted(_both('weapon').items()):
        if os.path.getsize(f) < 72: continue
        b = os.path.basename(rel)[:-4]; d, t = rgd.load(f); ch = 0
        if b == 'vplus151_flak_fire_dotdamage_mp': m = node(t, 'weapon_bag', 'fx_munition_name'); log['ai'].append([rel, 'weapon_bag/fx_munition_name (no big fire on flak hits, look only)', m[2], '']); m[2] = ''; _keep35(rel, d, t); n['fire'] += 1; continue
        if '/small_arms/' not in rel or not re.search('/(single_fire|sub_machine_gun|light_machine_gun)/', rel): continue
        g = node(t, 'weapon_bag', 'fx_action_target_name'); c = node(t, 'weapon_bag', 'fx_tracer_name'); p = node(t, 'weapon_bag', 'projectile', 'projectile')
        if not g or not c or not g[2] or 'silence' in b or 'suppress' in b or 'flare' in b: continue
        w = None
        if g[2] == 'mp40_target' and re.search('stg44|mp44|mkb42', b): w = 'mp44_default_target'
        elif g[2] == 'kar98_target' and '_m95_' in b: w = 'nagant_rifle_target'
        elif g[2] == 'fx_nagant_pistol_tracer': w = 'nagant_pistol_target'
        if w: log['ai'].append([rel, 'weapon_bag/fx_action_target_name (trace aims at the right name, look only)', g[2], w]); g[2] = w; n['aim'] += 1; ch = 1
        if not (p and p[2]) and c[2] in ('', 'nagant_pistol_target') and g[2] in TR: log['ai'].append([rel, 'weapon_bag/fx_tracer_name (gun without flying bullet shows its trace, look only)', c[2], TR[g[2]]]); c[2] = TR[g[2]]; n['trace'] += 1; ch = 1
        if ch: _keep35(rel, d, t)
    print('look 1.8.38:', n); assert all(n.values())
def run_1839():
    """1.8.39: Volksgrenadiers sprint and catch up, always, in a fight and on a quiet march. (1) Move order of their own: the player's normal one without the part where one man goes slower and then waits 2-4 s in cover;
    whoever is behind may close up faster. (2) Every man has his own timetable of short sprints that starts when he starts to move and ends when he stops: 79g runs ahead, the others follow, then the next one takes the front.
    The basic speed of each man stays. (3) They start one after the other and brake softer."""
    d, t = rgd.load(os.path.join(VANILLA_ATTR, 'move_type', 'user_control_move_type.rgd')); child(t, 'pbgid')[2] = new_id(); rel = 'attrib/attrib/move_type/vplus_volks_run.rgd'
    for k, v in {'chance_to_leapfrog': 0.0, 'secs_to_hold_on_cover_spot_min': 0.0, 'secs_to_hold_on_cover_spot_max': 0.0, 'secs_to_hold_at_move_start_min': 0.0, 'secs_to_hold_at_move_start_max': 0.3, 'speed_cap_to_catchup': 6.0}.items():
        e = node(t, 'move_type_bag', k); assert e and type(e[2]) == type(v), (k, e); log['ai'].append([rel, 'move_type_bag/' + k, e[2], v]); e[2] = v
    def fresh(e):
        for x in e[2]:
            if x[1] == 1 and x[0] == 0x3251a3ee: x[2] = new_action_id()
            if isinstance(x[2], list): fresh(x)
    fresh([0, 100, t]); _keep35(rel, d, t)
    s = rgd.load(os.path.join(VANILLA_ATTR, 'sbps', 'races', 'aef', 'soldiers', 'ranger_squad', 'ranger_squad_mp.rgd'))[1]; tpl = next(e for e in node(s, 'squad_action_apply_ext', 'actions')[2] if e[0] == 0xdf65ff16); k = 0; DL = None
    for rel, f in _both('sbps').items():
        if os.path.basename(rel)[:-4] not in ('vplus141_volksgrenadier_squad_mp', 'volksgrenadier_squad_mp'): continue
        d, t = rgd.load(f); a = node(t, 'squad_action_apply_ext', 'actions'); assert a, rel
        for x in a[2]:
            y = node(x[2], 'action_table', 'delay') if isinstance(x[2], list) else None
            if y: DL = copy.deepcopy(y)
        e = copy.deepcopy(tpl); child(e[2], 'move_type')[2] = G + 'vplus_volks_run'; next(x for x in e[2] if x[0] == 0x3251a3ee)[2] = new_action_id(); a[2].append(e)
        log['ai'].append([rel, 'squad_action_apply_ext/actions/override_move_type_action', '', 'vplus_volks_run']); _keep35(rel, d, t); k += 1
    assert k and DL
    def walk(X):
        for x in X:
            yield x
            if isinstance(x[2], list): yield from walk(x[2])
    p = rgd.load(os.path.join(VANILLA_ATTR, 'ebps', 'races', 'west_german', 'vehicles', 'panther_sdkfz_171_ausf_g', 'panther_sdkfz_171_ausf_g_mp.rgd'))[1]
    SP = next(copy.deepcopy(x) for x in walk(child(p, 'action_apply_ext')[2]) if rgd.name(x[0]) == 'apply_modifiers_action' and node(x[2], 'modifiers', 'speed_maximum_modifier'))
    RQ = next(copy.deepcopy(x) for x in walk(s) if rgd.name(x[0]) == 'requirement_action' and node(x[2], 'requirement_table', 'required_not', 'requirement_table', 'required_in_state', 'not_moving'))
    assert node(RQ[2], 'requirement_table', 'required_not', 'requirement_table', 'required_in_state', 'not_moving')[2] is True and len(node(RQ[2], 'requirement_table')[2]) == 1
    # man: (start s, length s, factor) in a round of 9 s, how quick he starts
    PLAN = {'79g': ((0., 2.6, 1.28),), '110dl2': ((3.4, 3.0, 1.30), ), '108al5': ((2.2, 2.6, 1.32), (6.4, 2.6, 1.40)), '69a': ((2.6, 2.8, 1.34), (7.0, 1.8, 1.25)), '109bl6': ((3.0, 3.2, 1.42), (7.2, 1.8, 1.35))}
    ACC = {'79g': 3.4, '110dl2': 3.0, '108al5': 2.7, '69a': 2.5, '109bl6': 2.3}; m = 0
    def sprint(length, fac):
        e = copy.deepcopy(SP); child(e[2], 'duration')[2] = length; g = node(e[2], 'modifiers', 'speed_maximum_modifier'); assert child(g[2], 'application_type')[2] == 'apply_to_entity' and child(g[2], 'usage_type')[2] == 'multiplication'
        node(e[2], 'modifiers')[2] = [g]; child(g[2], 'value')[2] = fac; child(g[2], 'exclusive')[2] = True; child(g[2], 'modifier_id')[2] = 'vplus_sprint'; return e
    for rel, f in _both('ebps/races/west_german/soldiers').items():
        q = re.search(r'(?:vplus161|m95)_(79g|110dl2|108al5|69a|109bl6)_volksgrenadier_mp', os.path.basename(rel)[:-4])
        if not q: continue
        d, t = rgd.load(f); e = node(t, 'moving_ext', 'deceleration')
        if abs(e[2] - 5.0) > .01: continue
        for key, v in (('acceleration', ACC[q[1]]), ('deceleration', 3.6)): e = node(t, 'moving_ext', key); log['ai'].append([rel, 'moving_ext/%s (Volksgrenadiers 1.8.39)' % key, e[2], v]); e[2] = v
        r = copy.deepcopy(RQ); T = node(r[2], 'action_table'); T[2] = []
        for rnd in range(5):
            for st, ln, fac in PLAN[q[1]]:
                x = sprint(ln, fac); st += rnd * 9.
                if st > 0: y = copy.deepcopy(DL); child(y[2], 'delay')[2] = st; node(y[2], 'delayed_actions')[2] = [x]; x = y
                T[2].append(x); log['ai'].append([rel, 'action_apply_ext/while moving: sprint after %.1f s for %.1f s' % (st, ln), '', fac])
        fresh([0, 100, [r]]); node(t, 'action_apply_ext', 'actions')[2].append(r); _keep35(rel, d, t); m += 1
    print('run 1.8.39: squads', k, 'men', m); assert m == 6
CAPTAIN = b'\t"..\\\\..\\\\..\\\\aef\\\\soldiers\\\\captain\\\\captain",'
def look_1840():
    """1.8.40. (1) Every hand gun with a flying bullet names a trace: without a name the game never sets the point the trace flies to, so only the Kar98k of the Volksgrenadiers (named since 1.8.28) showed one. The name itself is
    of no action in the gun model, the trace is part of the muzzle action. (2) The US captain has the body of the game again (his own one could not be loaded: blue cube). The running is the one of 1.8.37 (run_1838 and run_1839 are not called)."""
    n = 0
    for rel, f in sorted(_both('weapon').items()):
        if os.path.getsize(f) < 72 or '/small_arms/' not in rel or not re.search('/(single_fire|sub_machine_gun|light_machine_gun)/', rel): continue
        d, t = rgd.load(f); p = node(t, 'weapon_bag', 'projectile', 'projectile'); c = node(t, 'weapon_bag', 'fx_tracer_name')
        if not (p and p[2] and str(p[2]).split(':')[-1].startswith('bullet_')) or not c or c[2] or 'silence' in rel or 'suppress' in rel: continue
        c[2] = 'vplus_tracer'; log['ai'].append([rel, 'weapon_bag/fx_tracer_name (its trace shows, look only)', '', 'vplus_tracer']); _keep35(rel, d, t); n += 1
    k = 0
    for f in glob.glob(os.path.join(MOD, 'data', 'art', 'armies', 'soviet', 'soldiers', 'at_gun', '*.abp')):
        b = open(f, 'rb').read()
        if b'v_us_captain' not in b: continue
        L = [x for x in b.split(b'\r\n') if not re.search(rb'v_us_captain|p_us_cap_field|p_us_shades', x)]; i = next(i for i, x in enumerate(L) if b'mine' in x); L[i + 1:i + 1] = [CAPTAIN]; open(f, 'wb').write(b'\r\n'.join(L)); k += 1
    print('look 1.8.40: traces named', n, 'captain lists', k); assert n > 60 and k
def look_1841():
    """1.8.41: SMGs and the StG 44 name the real trace action of their gun model, as in the original mod (there every gun with a flying bullet had one). The game plays that action for every bullet of a burst;
    the trace in the muzzle action (1.8.35) plays only once a burst. Names come from the models themselves: reports/trace_actions.json, target -> action."""
    T = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'trace_actions.json'))); n = {}; left = []
    for rel, f in sorted(_both('weapon').items()):
        if os.path.getsize(f) < 72 or '/small_arms/' not in rel or '/sub_machine_gun/' not in rel: continue
        d, t = rgd.load(f); c = node(t, 'weapon_bag', 'fx_tracer_name'); g = node(t, 'weapon_bag', 'fx_action_target_name')
        if not c or c[2] != 'vplus_tracer': continue
        if g[2] not in T: left.append((os.path.basename(rel)[:-4], g[2])); continue
        c[2] = T[g[2]]; log['ai'].append([rel, 'weapon_bag/fx_tracer_name (trace on every bullet of a burst, look only)', 'vplus_tracer', c[2]]); _keep35(rel, d, t); n[c[2]] = n.get(c[2], 0) + 1
    print('look 1.8.41: traces per bullet', n, 'left', left); assert n.get('mp44_default_tracer') and n.get('mp40_tracer')
def all_volks_1843():
    """1.8.43. (1) Every infantry squad of all five armies behaves like the Volksgrenadiers: their pace, start and brake, their places in the squad, their way to fight (dash, cover, hold). Crews and drivers have the pace and the movement,
    their squads keep the plan for their gun. (2) US, Soviet and British soldiers have the bodies of the game again instead of the imported ones; their guns stay. The special officers (lieutenant, major, commissars, air officer) stay.
    (3) StG 44 with flying bullets aim the trace at the name that the original mod used. No combat value changes."""
    K = {'speed': 0, 'squads': 0, 'plans': 0, 'bodies': 0, 'stg': 0}; sb = _both('sbps'); src = next(f for r, f in sb.items() if os.path.basename(r) == 'volksgrenadier_squad_mp.rgd'); vt = rgd.load(src)[1]
    TAB = node(vt, 'squad_formation_ext', 'cover_formation_table'); AI = [node(vt, 'squad_combat_behaviour_ext', z)[2] for z in ('squad_ai_file', 'squad_ai_retaliation_file')]; assert AI == ['vplus-aggressive-plan', 'vplus-hold-plan']
    PL = {'riflemen-infantry-plan', 'conscript-infantry-plan', 'paratrooper-infantry-plan', 'guards-infantry-plan', 'shock-infantry-plan', 'infantry-plan', 'engineer-attack-plan', 'combat-engineer-attack-plan', 'penal_infantry-plan'}
    V = (1.12, 1.0, .90, 1.12, 1.0, 1.0); pace = {}
    for rel, f in sorted(sb.items()):
        if os.path.getsize(f) < 72: continue
        d, t = rgd.load(f); a = node(t, 'squad_combat_behaviour_ext', 'squad_ai_file'); team = '/team_weapons/' in rel or not a or str(a[2]).lower() in ('weapon-team-plan', 'empty-plan'); ul = node(t, 'squad_loadout_ext', 'unit_list')
        n_t = {id(ul): len({str(child(e[2], 'type')[2]) for e in ul[2] if isinstance(e[2], list) and child(e[2], 'type')})} if ul and isinstance(ul[2], list) else {}
        for i, e in enumerate(ul[2] if ul and isinstance(ul[2], list) else []):
            y = child(e[2], 'type') if isinstance(e[2], list) else None
            if y and y[2]: b = re.split(r'[:/\\]', str(y[2]))[-1]; pace[b] = 1.12 if team or n_t.get(id(ul)) == 1 else pace.get(b, V[i % 6])   # 1.8.44: a squad of one kind of man (British, Soviets) and the crews run like the front man
        if '/soldiers/' not in rel or team or 'volksgrenadier_squad_mp' in rel: continue
        c = node(t, 'squad_formation_ext', 'cover_formation_table')
        if not c: continue
        c[2] = copy.deepcopy(TAB[2]); K['squads'] += 1
        for z in ('squad_distribution_table', 'support_weapons_to_flanks'):   # 1.8.44: one man ahead, as in the Volksgrenadier squad
            x = node(t, 'squad_formation_ext', z); y = node(vt, 'squad_formation_ext', z); assert x and y and x[1] == y[1], (rel, z); x[2] = copy.deepcopy(y[2])
        log['ai'].append([rel, 'squad_formation_ext/squad_distribution_table', '', 'as the Volksgrenadiers']); log['ai'].append([rel, 'squad_formation_ext/cover_formation_table', '', 'as the Volksgrenadiers'])
        if str(a[2]).lower() in PL:
            r = node(t, 'squad_combat_behaviour_ext', 'squad_ai_retaliation_file'); log['ai'].append([rel, 'squad_combat_behaviour_ext/squad_ai_file', a[2], AI[0]]); a[2] = AI[0]; K['plans'] += 1
            if r: r[2] = AI[1]
        _keep35(rel, d, t)
    IB = re.compile(r'/(us_(rifle|ranger|para|rear|engr|medic|crew)|br_(rifle|cdo|para|eng|medic)|sov_\w+)$'); FALL = {'us_rifle': 'rifleman_soldier_mp', 'us_ranger': 'ranger_mp', 'us_para': 'paratrooper_mp', 'us_rear': 'rear_echelon_troop_mp', 'us_engr': 'assault_engineer_mp', 'us_crew': 'vehicle_crew_troop_mp', 'us_medic': 'usf_medic_mp', 'br_rifle': 'tommy_mp', 'br_medic': 'tommy_mp',
          'br_cdo': 'commando_mp', 'br_para': 'commando_mp', 'br_eng': 'sapper_mp', 'sov_scout': 'conscript_soldier_mp', 'sov_rifle': 'conscript_soldier_mp', 'sov_front': 'conscript_soldier_mp', 'sov_guard': 'guard_troops_mp', 'sov_nkvd': 'guard_troops_mp', 'sov_shock': 'shock_troops_mp', 'sov_sapper': 'combat_engineer_mp', 'sov_penal': 'penal_battalion_troops_mp'}
    def paths_(an):
        s, dr = _men_text(an); P = []
        if s is None: MISS_183[:] = []; return None, None
        for l in s.replace('\r', '').split('\n'):
            m = re.match(r'\s*"([^"]+)"', l)
            if m and not l.strip().startswith('--'): P.append(os.path.normpath(os.path.join(dr, m.group(1).replace('\\\\', '/').replace('\\', '/'))).replace('\\', '/'))
        return P, s
    eb = {r: f for r, f in _both('ebps').items() if '/soldiers/' in r and os.path.getsize(f) > 72}; van = {}
    for f in glob.glob(os.path.join(VANILLA_ATTR, 'ebps', 'races', '*', 'soldiers', '**', '*.rgd'), recursive=True):
        if os.path.getsize(f) > 72: van[os.path.basename(f)[:-4]] = node(rgd.load(f)[1], 'entity_blueprint_ext', 'animator')
    made = {}; who = {}; none = []
    for rel, f in sorted(eb.items()):
        d, t = rgd.load(f); b = os.path.basename(rel)[:-4]; tp = node(t, 'moving_ext', 'turn_plan'); ch = 0
        if not tp or tp[2] != 'human': continue
        s = node(t, 'moving_ext', 'speed_max')
        if s and s[1] == 0 and .55 < s[2] < 1.0:
            q = r4(.75 * 1.45 * 1.15 * pace.get(b, 1.12)); 
            for key, v in (('speed_max', q), ('acceleration', 3.2), ('deceleration', 5.0)): e = node(t, 'moving_ext', key); log['ai'].append([rel, 'moving_ext/%s (as the Volksgrenadiers 1.8.43)' % key, e[2], v]); e[2] = v
            K['speed'] += 1; ch = 1
        an = node(t, 'entity_blueprint_ext', 'animator'); P, s_ = paths_(an[2]) if an and an[2] and 'armies' in an[2] else (None, None); hit = [p for p in P or [] if IB.search(p.lower())]
        if hit:
            mdl = hit[0].split('/')[-1].lower(); c = sorted((z for z in van if b.endswith(z) and van[z] and van[z][2]), key=len); base = c[-1] if c else FALL[mdl]; BP, _ = paths_(van[base][2]); assert BP, (b, base, van[base][2])
            add = [p for p in BP if p not in P and (('/soldiers/' in '/' + p and 'giblet' not in p) or 'commongear' in p.lower())]; assert any('/soldiers/' in '/' + p for p in add), (b, base, BP)
            i = P.index(hit[0]); Q = [p for p in P if p not in hit]; Q[i:i] = add; key = tuple(Q)
            if key not in made:
                made[key] = 'vplus1843_' + format(zlib.crc32(repr(key).encode()), '08x'); tail = s_[s_.index('simvis_attributes'):] if 'simvis_attributes' in s_ else ''; g_ = os.path.join(MOD, 'data', 'art', 'armies', 'soviet', 'soldiers', 'at_gun', made[key] + '.abp')
                open(g_, 'wb').write(('model =\r\n{\r\n' + ''.join('\t"..\\\\..\\\\..\\\\%s",\r\n' % p.replace('/', '\\\\') for p in Q) + '}\r\n' + tail).encode('latin1'))
            log['ai'].append([rel, 'entity_blueprint_ext/animator (body of the game again: %s)' % base, an[2], made[key]]); an[2] = 'armies\\soviet\\soldiers\\at_gun\\' + made[key]; K['bodies'] += 1; who[b] = (mdl, base, add); ch = 1
        if ch: _keep35(rel, d, t)
    for rel, f in _both('weapon').items():
        if '/small_arms/' not in rel or not re.search('stg44|mp44|mkb42', os.path.basename(rel)) or os.path.getsize(f) < 72: continue
        d, t = rgd.load(f); p = node(t, 'weapon_bag', 'projectile', 'projectile'); g = node(t, 'weapon_bag', 'fx_action_target_name')
        if p and p[2] and g and g[2] == 'mp44_default_target': g[2] = 'mp40_target'; _keep35(rel, d, t); K['stg'] += 1
    print('all as Volksgrenadiers 1.8.43:', K); [print('   body', b, w) for b, w in who.items()]; assert all(K.values())
def no_trace_1844():
    """1.8.44. (1) No bullet trace on rifles, SMGs, the StG 44 and pistols (look only: the bullets and all values stay; machine guns, tank guns and anti-tank rifles keep their trace). (2) The British general moves like the other officers."""
    n = 0
    for rel, f in sorted(_both('weapon').items()):
        if os.path.getsize(f) < 72 or not re.search('/small_arms/(single_fire|machine_gun/sub_machine_gun)/', rel) or 'churchill' in rel or 'flare' in rel: continue
        d, t = rgd.load(f); c = node(t, 'weapon_bag', 'fx_tracer_name')
        if c and c[2]: log['ai'].append([rel, 'weapon_bag/fx_tracer_name (no trace on hand guns, look only)', c[2], '']); c[2] = ''; _keep35(rel, d, t); n += 1
    s = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uk_general.abp'), encoding='latin1', newline='').read(); A = '"..\\\\..\\\\..\\\\%s\\\\soldiers\\\\%s\\\\%s"'; k = 0
    for a, m in (('common.{2}base.{2}basemotion.{2}basemotion', 'v_bkf'), ('c4a1\w+.{2}soldiers.{2}v_riflen_a.{2}v_riflen_a', 'v_rifle_f'), ('c4a1\w+.{2}soldiers.{2}v_smg_a.{2}v_smg_a', 'v_smg_f')):
        s, z = re.subn('"[^"\n]*' + a + '"', lambda _: A % (ART_GUID, m, m), s); k += z
    assert k == 3, k; open(os.path.join(MOD, 'data', 'art', 'armies', 'soviet', 'soldiers', 'at_gun', 'vplus1844_uk_general.abp'), 'w', encoding='latin1', newline='').write(s); g = 0
    for rel, f in _both('ebps').items():
        if not rel.endswith('/adrian_de_wiart_mp.rgd') or os.path.getsize(f) < 72: continue
        d, t = rgd.load(f); e = node(t, 'entity_blueprint_ext', 'animator'); log['ai'].append([rel, 'entity_blueprint_ext/animator (moves like the officers)', e[2], 'vplus1844_uk_general']); e[2] = 'armies\\soviet\\soldiers\\at_gun\\vplus1844_uk_general'; _keep35(rel, d, t); g += 1
    print('no trace 1.8.44: hand guns', n, 'general', g); assert n > 100 and g == 1
def fixes_1845():
    """1.8.45, after his test of 1.8.44. (1) One pace for all infantry: no hidden sprint, the same slowdown by ground as the Volksgrenadiers, commissar and field officer included. (2) A man who carries a machine gun, flamethrower or rocket launcher runs 20 % slower,
    so he comes a little late. (3) The computer player never retreats or falls back. (4) The hit of machine guns that infantry carries looks like the one of a rifle (.6), look only. (5) The game's own flamethrowers instead of the imported ones. (6) The squads of the cheat menu have the officers' upgrades too."""
    K = {'speed': 0, 'ground': 0, 'heavy': 0, 'ai': 0, 'hit': 0, 'flame': 0, 'base': []}; eb = _both('ebps'); sb = _both('sbps'); up = {os.path.basename(r)[:-4]: f for r, f in _both('upgrade').items()}; si = {os.path.basename(r)[:-4]: f for r, f in _both('slot_item').items()}
    sh = lambda v: str(v).split(':')[-1]; big = lambda f: os.path.getsize(f) >= 72; CREW = r'(?<!vehicle_)crew|(?<!vplus1820_)gunner'
    for rel, f in _both('abilities').items():
        if not rel.endswith('/soldier_auto_sprint_combat_mp.rgd'): continue
        d, t = rgd.load(f)
        for e in [x for x in _all45(t) if rgd.name(x[0]) == 'speed_maximum_modifier']: v = child(e[2], 'value'); assert v[2] == 1.5; log['ai'].append([rel, 'speed_maximum_modifier/value (no hidden sprint)', v[2], 1.0]); v[2] = 1.0; K['speed'] += 1
        _keep35(rel, d, t)
    vf = next(f for r, f in eb.items() if r.endswith('/vplus161_79g_volksgrenadier_mp.rgd')); VT = rgd.load(vf)[1]; vc = {e[0]: child(e[2], 'speed_multiplier')[2] for e in child(VT, 'cover_ext')[2] if e[1] in (100, 101) and child(e[2], 'speed_multiplier')}; assert len(vc) == 18, len(vc)
    HEAVY = {}
    for n, f in si.items():
        if not big(f): continue
        w = node(rgd.load(f)[1], 'slot_item_bag', 'weapon', 'weapon')
        if w and w[2] and re.search(r'lmg|_mg\d|lewis|bren|vickers|_bar_|dp-28|johnson|charlton|maxtok|rpd|flame|fmw|lifebuoy|flammen|schreck|bazooka|recoilless|piat|solothurn|fliegerfaust|boys|ptrs|zb30|mg42|mg34', w[2]) and not re.search('turret|pintle|universal|hetzer|ato-41|_vb_', w[2]): HEAVY[n] = w[2]
    UW = {}
    for n, f in up.items():
        if big(f):
            L = {sh(x[2]) for x in _all45(rgd.load(f)[1]) if rgd.name(x[0]) == 'slot_item' and x[2]} & set(HEAVY)
            if L: UW[n] = {HEAVY[x] for x in L}
    MAN = {}
    for rel, f in sb.items():
        if not big(f) or '/races/' not in rel: continue
        t = rgd.load(f)[1]; u = child(t, 'squad_upgrade_ext'); ws = set().union(*[UW.get(sh(x[2]), set()) for x in (_all45(u[2]) if u else []) if x[1] == 3 and x[2]] or [set()]) ; it = child(t, 'squad_item_slot_ext'); ws |= {HEAVY[sh(x[2])] for x in (_all45(it[2]) if it else []) if x[1] == 3 and sh(x[2]) in HEAVY}
        ul = node(t, 'squad_loadout_ext', 'unit_list')
        for e in (ul[2] if ul and isinstance(ul[2], list) else []):
            y = child(e[2], 'type') if isinstance(e[2], list) else None
            if y and y[2] and ws: MAN.setdefault(sh(y[2]), set()).update(ws)
    REQ = next(copy.deepcopy(x) for r, f in eb.items() if big(f) and r.endswith('/vplus1820_c_tommy_officer_guard_mp.rgd') for x in _all45(rgd.load(f)[1]) if x[0] == 0x6fa6e22b)
    RA = next(copy.deepcopy(x) for x in node(VT, 'action_apply_ext', 'actions')[2] if rgd.name(x[0]) == 'requirement_action'); SPM = next(copy.deepcopy(x) for x in _all45(VT) if rgd.name(x[0]) == 'speed_maximum_modifier'); ANY = next(copy.deepcopy(x) for x in _all45(next(rgd.load(f)[1] for r, f in _both('abilities').items() if r.endswith('/soldier_auto_sprint_combat_mp.rgd'))) if rgd.name(x[0]) == 'required_any_in_list')
    for rel, f in sorted(eb.items()):
        if '/soldiers/' not in rel or not big(f): continue
        d, t = rgd.load(f); b = os.path.basename(rel)[:-4]; tp = node(t, 'moving_ext', 'turn_plan'); s = node(t, 'moving_ext', 'speed_max')
        if not tp or tp[2] != 'human' or not s or s[1] != 0 or re.search(CREW + '|civilian|surrender|casualty|heavy_weapon', b): continue
        ch = 0
        if b in ('commissar_mp', 'field_officer_mp', 'vplus141_hp80_m11_ania_sniper', 'vplus141_hp80_m11_isakovich_recon') or 1.0 <= s[2] < 1.1:
            for key, v in (('speed_max', r4(.75 * 1.45 * 1.15 * 1.12)), ('acceleration', 3.2), ('deceleration', 5.0)): e = node(t, 'moving_ext', key); log['ai'].append([rel, 'moving_ext/%s (one pace for all)' % key, e[2], v]); e[2] = v
            K['speed'] += 1; ch = 1
        if s[2] > 1.6: continue      # men of the campaign
        co = child(t, 'cover_ext'); k = 0
        for e in co[2] if co else []:
            m = child(e[2], 'speed_multiplier') if e[1] in (100, 101) else None
            if m and e[0] in vc and m[1] == 0 and abs(m[2] - vc[e[0]]) > 1e-4: m[2] = vc[e[0]]; k = 1
        if k: log['ai'].append([rel, 'cover_ext/*/speed_multiplier (same ground as the Volksgrenadiers)', '', 'as vplus161_79g']); K['ground'] += 1; ch = 1
        ws = sorted(MAN.get(b, ())); own = [x[2] for x in _all45(child(t, 'combat_ext')[2]) if rgd.name(x[0]) == 'weapon' and x[1] == 3 and x[2]] if child(t, 'combat_ext') else []
        if own and re.search('lmg|vickers|flame', sh(own[0])) : ws = sorted(set(ws) | {own[0]})
        ac = node(t, 'action_apply_ext', 'actions')
        if ws and ac and isinstance(ac[2], list):
            a = copy.deepcopy(RA); at = child(a[2], 'action_table'); at[2][:] = [x for x in at[2] if x[1] not in (100, 101) or rgd.name(x[0]) == 'apply_modifiers_action']; ml = node(at[2], 'apply_modifiers_action', 'modifiers')[2]; ml[:] = [x for x in ml if x[1] not in (100, 101)]; q = copy.deepcopy(SPM); child(q[2], 'value')[2] = .8; ml.append(q)
            rt = child(a[2], 'requirement_table')[2]; rt[:] = [x for x in rt if x[1] not in (100, 101)]; A_ = copy.deepcopy(ANY); L = child(A_[2], 'requirements')[2]; L[:] = [x for x in L if x[1] not in (100, 101)]
            for w in ws: x = copy.deepcopy(REQ); child(x[2], 'weapon')[2] = w; child(x[2], 'hardpoint_name')[2] = ''; L.append(x)
            rt.append(A_); _renum([a]); ac[2].append(a); log['ai'].append([rel, 'action_apply_ext (20 % slower with a heavy weapon)', '', ' '.join(sh(w) for w in ws)]); K['heavy'] += 1; ch = 1
        if ch: _keep35(rel, d, t)
    for rel, f in _both('ai_settings').items():
        if not big(f): continue
        d, t = rgd.load(f); fb = node(t, 'ai_settings_bag', 'fallback'); c = 0
        for e in fb[2] if fb else []:
            if rgd.name(e[0]) in ('retreat_health_ratio', 'retreat_combat_rating_ratio', 'retreat_capacity_ratio', 'fallback_combat_rating_ratio', 'fallback_capacity_ratio', 'fallback_squad_health_ratio', 'fallback_vehicle_health_ratio') and e[2]: log['ai'].append([rel, 'fallback/' + rgd.name(e[0]) + ' (the computer never retreats)', e[2], 0.0]); e[2] = 0.0; c = 1
        if c: _keep35(rel, d, t); K['ai'] += 1
    CAR = {sh(w) for w in HEAVY.values()}
    for rel, f in eb.items():
        if '/soldiers/' in rel and big(f): x = child(rgd.load(f)[1], 'combat_ext'); CAR |= {sh(y[2]) for y in (_all45(x[2]) if x else []) if rgd.name(y[0]) == 'weapon' and y[1] == 3 and y[2]}
    for rel, f in _both('weapon').items():
        b = os.path.basename(rel)[:-4]
        if '/small_arms/' not in rel or '/light_machine_gun/' not in rel or not big(f) or re.search('hull|coaxial|coaxil|turret|pintle|halftrack|sdkfz|vehicle|kubel|scout_car|puma|luchs|jagdtiger|hetzer|sturmtiger|shkas', b): continue
        if b not in CAR and not re.search('lmg|light_machine|bren|vickers|lewis|^vplus18', b): print('   not a carried gun', b); continue
        d, t = rgd.load(f); m = node(t, 'weapon_bag', 'fx_munition_name')
        if m[2] in ('hmg', 'hmg_large'): log['ai'].append([rel, 'weapon_bag/fx_munition_name (hit looks like a rifle hit, look only)', m[2], 'bullet']); m[2] = 'bullet'; _keep35(rel, d, t); K['hit'] += 1
    wp = {os.path.basename(r)[:-4]: (r, f) for r, f in _both('weapon').items()}; US = {os.path.basename(r)[:-4]: (r, f) for r, f in _both('upgrade').items()}
    for new, old in (('vplus182_flammenwerfer_41_mp', 'pioneer_flamethrower_mp'), ('vplus183_fmw46_mp', 'pioneer_flamethrower_mp'), ('vplus182_lifebuoy_mp', 'assault_engineer_flamethrower')):
        r, f = wp[new]; d, t = rgd.load(f); node(t, 'weapon_bag', 'anim_table')[2][:] = copy.deepcopy(node(rgd.load(wp[old][1])[1], 'weapon_bag', 'anim_table')[2]); _keep35(r, d, t); log['ai'].append([r, "weapon_bag/anim_table (the game's own flamethrower)", '', old])
        r, f = US[new]; d, t = rgd.load(f); o = rgd.load(US[old][1])[1]
        for key in ('screen_name', 'help_text', 'extra_text', 'screen_name_short', 'icon_name'):
            e, g = node(t, 'upgrade_bag', 'ui_info', key), node(o, 'upgrade_bag', 'ui_info', key)
            if e and g: e[1], e[2] = g[1], g[2]
        _keep35(r, d, t); K['flame'] += 1
    for b in ('officer_squad_mp', 'assault_officer_squad_luftwaffe_variant_mp'):
        r0, f0 = next((r, f) for r, f in sb.items() if r.endswith('/' + b + '.rgd')); t1 = rgd.load(next(f for r, f in sb.items() if r.endswith('/vplus141_' + b + '.rgd')))[1]; d, t = rgd.load(f0); first = lambda x: sh(child(next(e for e in node(x, 'squad_loadout_ext', 'unit_list')[2] if isinstance(e[2], list))[2], 'type')[2]); assert first(t) == first(t1), b
        for x in ('squad_upgrade_ext', 'squad_action_apply_ext', 'squad_item_slot_ext'):
            n = copy.deepcopy(child(t1, x)); o = child(t, x)
            if not n: continue
            _renum([n]); 
            if o: o[2] = n[2]
            else: t.append(n)
        _keep35(r0, d, t); log['ai'].append([r0, 'squad_upgrade_ext (same upgrades as the squad in the building)', '', 'vplus141_' + b]); K['base'].append(b)
    print('1.8.45:', K); print('   heavy', sorted(sh(x) for x in HEAVY.values())); assert all(K.values())
def _all45(t):
    for e in t:
        yield e
        if e[1] in (100, 101) and isinstance(e[2], list): yield from _all45(e[2])
def run_1847():
    """1.8.47, Volksgrenadiers only: somebody drops back 2-4 steps and then sprints until he has caught up; who it is and when is left to chance. Every man but the front one draws lots several times during a run
    (random_action), waits a random time (delay with randomize, as in the conscripts' Oorah), runs slower for a moment and then faster than the rest. Never in a retreat; it ends when he stops. The timetables of 1.8.39
    were fixed and tried to make men overtake; here a man leaves his place backwards, which the game allows. Pace, formation and fight plan stay. The move order of the player lets a man behind close up faster."""
    def walk(X):
        for x in X:
            yield x
            if isinstance(x[2], list): yield from walk(x[2])
    vf = lambda *p: rgd.load(glob.glob(os.path.join(VANILLA_ATTR, *p), recursive=True)[0])[1]
    ran = vf('sbps', 'races', 'aef', 'soldiers', 'ranger_squad', 'ranger_squad_mp.rgd'); tpl = next(e for e in node(ran, 'squad_action_apply_ext', 'actions')[2] if e[0] == 0xdf65ff16)
    d, t = rgd.load(os.path.join(VANILLA_ATTR, 'move_type', 'user_control_move_type.rgd')); child(t, 'pbgid')[2] = new_id(); rel = 'attrib/attrib/move_type/vplus_volks_run.rgd'
    e = node(t, 'move_type_bag', 'speed_cap_to_catchup'); log['ai'].append([rel, 'move_type_bag/speed_cap_to_catchup', e[2], 7.0]); e[2] = 7.0
    def fresh(e):
        for x in e[2]:
            if x[1] == 1 and x[0] == 0x3251a3ee: x[2] = new_action_id()
            if isinstance(x[2], list): fresh(x)
        return e
    fresh([0, 100, t]); _keep35(rel, d, t); k = 0
    for rel, f in _both('sbps').items():
        if os.path.basename(rel)[:-4] not in ('vplus141_volksgrenadier_squad_mp', 'volksgrenadier_squad_mp'): continue
        d, t = rgd.load(f); a = node(t, 'squad_action_apply_ext', 'actions'); e = copy.deepcopy(tpl); child(e[2], 'move_type')[2] = G + 'vplus_volks_run'; next(x for x in e[2] if x[0] == 0x3251a3ee)[2] = new_action_id(); a[2].append(e)
        log['ai'].append([rel, 'squad_action_apply_ext/actions/override_move_type_action', '', 'vplus_volks_run']); _keep35(rel, d, t); k += 1
    p = vf('ebps', 'races', 'west_german', 'vehicles', 'panther_sdkfz_171_ausf_g', 'panther_sdkfz_171_ausf_g_mp.rgd')
    SP = next(copy.deepcopy(x) for x in walk(child(p, 'action_apply_ext')[2]) if rgd.name(x[0]) == 'apply_modifiers_action' and node(x[2], 'modifiers', 'speed_maximum_modifier'))
    MOV = next(copy.deepcopy(x) for x in walk(ran) if rgd.name(x[0]) == 'requirement_action' and node(x[2], 'requirement_table', 'required_not', 'requirement_table', 'required_in_state', 'not_moving'))
    q = vf('ebps', 'projectile', 'artillery_propaganda_airburst_projectile_mp.rgd'); RND = next(copy.deepcopy(x) for x in walk(q) if rgd.name(x[0]) == 'random_action'); alts = node(RND[2], 'random_actions')
    NONE = next(copy.deepcopy(x) for x in alts[2] if node(x[2], 'actions', 'no_action')); DL = next(copy.deepcopy(x) for x in walk(q) if rgd.name(x[0]) == 'delay' and isinstance(x[2], list))
    st = node(MOV[2], 'requirement_table', 'required_not', 'requirement_table', 'required_in_state', 'not_moving'); assert st[2] is True and len(node(MOV[2], 'requirement_table')[2]) == 1
    para = vf('sbps', 'races', '**', 'paratrooper_squad_mp.rgd'); RET = next(copy.deepcopy(x) for x in walk(para) if rgd.name(x[0]) == 'required_in_state' and isinstance(x[2], list) and [rgd.name(z[0]) for z in x[2] if z[2] is True] == ['not_retreating'] and child(x[2], 'in_combat_since')[2] < 0)
    node(MOV[2], 'requirement_table')[2].append(RET); print('  moving and not in a retreat:', [rgd.name(z[0]) for z in node(MOV[2], 'requirement_table')[2]], [(rgd.name(z[0]), z[2]) for z in MOV[2] if isinstance(z[2], bool)])
    def pace(length, fac, name):
        e = copy.deepcopy(SP); child(e[2], 'duration')[2] = length; g = node(e[2], 'modifiers', 'speed_maximum_modifier'); assert child(g[2], 'application_type')[2] == 'apply_to_entity' and child(g[2], 'usage_type')[2] == 'multiplication'
        node(e[2], 'modifiers')[2] = [g]; child(g[2], 'value')[2] = r4(fac); child(g[2], 'exclusive')[2] = True; child(g[2], 'modifier_id')[2] = name; return e
    def wait(lo, hi, acts):
        e = copy.deepcopy(DL); child(e[2], 'delay_min')[2] = float(lo); child(e[2], 'delay')[2] = float(hi); child(e[2], 'randomize')[2] = hi > lo; node(e[2], 'delayed_actions')[2] = acts; return e
    # round begins at (s), earliest and latest start in it, chance in %: the first soon after the start of a run, then one about every 8 s
    ROUNDS = tuple((.2 + 4.5 * z, 1.2 + 4.5 * z, 55 if not z else 48) for z in range(10)); LAG = .80; RUN = 1.85; m = 0   # 1.8.48: smaller, quicker, more often; all five men
    for rel, f in _both('ebps/races/west_german/soldiers').items():
        b = os.path.basename(rel)[:-4]; q = re.fullmatch(r'vplus(?:161|183_m95)_(79g|110dl2|108al5|69a|109bl6)_volksgrenadier_mp(?:_\d)?', b)
        if not q: continue
        d, t = rgd.load(f); v = node(t, 'moving_ext', 'speed_max')[2]; assert 1.0 < v < 1.5, (b, v); a = node(t, 'action_apply_ext', 'actions'); assert a, b; T = []
        for lo, hi, ch in ROUNDS:
            r = copy.deepcopy(RND); L = node(r[2], 'random_actions'); go = copy.deepcopy(NONE); no = copy.deepcopy(NONE); w = child(go[2], 'weight'); w[2] = type(w[2])(ch); child(no[2], 'weight')[2] = type(w[2])(100 - ch)
            node(go[2], 'actions')[2] = [wait(lo, hi, [pace(1.4, LAG / v, 'vplus_drop_back'), wait(1.4, 1.4, [pace(1.8, RUN / v, 'vplus_sprint')])])]; L[2] = [no, go]; T.append(r)
        log['ai'].append([rel, 'action_apply_ext/while running, not in a retreat: by chance slower for 1.4 s, then faster for 1.8 s', '', '%.2f, then %.2f (own pace %.2f)' % (LAG, RUN, v)])
        x = copy.deepcopy(MOV); node(x[2], 'action_table')[2] = T; a[2].append(fresh(x)); _keep35(rel, d, t); m += 1
    print('run 1.8.47: squads', k, 'men', m); assert k == 2 and m == 6
    # 1.8.48: places of their own: as wide as before, 4 m deep instead of 9, so that the man in front changes
    PL = {'squad_formations/vplus_volks_dash': 'vplus_volks_loose', 'formations/vplus_volks_squad': 'vplus_volks_loose_squad', 'formations/vplus_volks_core': 'vplus_volks_loose_core'}; got = 0
    for fo in ('squad_formations', 'formations'):
        for rel, f in list(_both(fo).items()):
            key = fo + '/' + os.path.basename(rel)[:-4]
            if key not in PL: continue
            d, t = rgd.load(f); child(t, 'pbgid')[2] = new_id(); new = os.path.dirname(rel) + '/' + PL[key] + '.rgd'
            if fo == 'squad_formations': node(t, 'squad_formation_bag', 'squad_formation')[2] = G + 'vplus_volks_loose_squad'; node(t, 'squad_formation_bag', 'element_core_formation')[2] = G + 'vplus_volks_loose_core'
            for sp, (x, y) in ({'spot_02': (2.0, 2.0), 'spot_03': (-4.4, -1.2), 'spot_04': (4.4, .7)} if key.endswith('_squad') else {'spot_02': (-1.6, -1.7)} if key.endswith('_core') else {}).items():
                for ax, v in (('pos_x', x), ('pos_y', y)): e = node(t, 'formation_bag', 'spots', sp, ax); log['ai'].append([new, 'spots/%s/%s' % (sp, ax), e[2], v]); e[2] = float(v)
            _keep35(new, d, t); got += 1
    assert got == 3, got
    for rel, f in _both('sbps').items():
        if os.path.basename(rel)[:-4] not in ('vplus141_volksgrenadier_squad_mp', 'volksgrenadier_squad_mp'): continue
        d, t = rgd.load(f); c = 0
        for x in node(t, 'squad_formation_ext', 'cover_formation_table')[2]:
            if x[2] == G + 'vplus_volks_dash': x[2] = G + 'vplus_volks_loose'; c += 1
        assert c; log['ai'].append([rel, 'squad_formation_ext/cover_formation_table', 'vplus_volks_dash', 'vplus_volks_loose']); _keep35(rel, d, t)
def hold_fire_1835():
    """Hold Fire of crewed guns changed the gun itself, and that stayed on the gun when its crew died: the next crew had a very short firing arc. Now the button only puts a mark on gun and crew;
    gun and crew change themselves while they carry the mark (the way the game's own camouflage button works), and the mark is taken off when the crew is gone."""
    def acts(t, ref, val=None): return [e for e in t if rgd.name(e[0]) == ref]
    def fresh(e):
        for x in e[2]:
            if x[1] == 1 and x[0] == 0x3251a3ee: x[2] = new_action_id()
            if isinstance(x[2], list): fresh(x)
        return e
    vf = lambda *p: glob.glob(os.path.join(VANILLA_ATTR, *p), recursive=True)[0]
    amb = rgd.load(vf('abilities', '**', 'm42_at_gun_ambush_tactics_mp.rgd'))[1]; add_ = acts(node(amb, 'ability_bag', 'action_list', 'start_self_actions')[2], 'upgrade_add')[0]; rem_ = acts(node(amb, 'ability_bag', 'action_list', 'end_self_actions')[2], 'upgrade_remove')[0]
    tpl = next(e for e in node(rgd.load(vf('ebps', 'races', 'aef', 'team_weapons', 'm2_60mm_mortar_mp.rgd'))[1], 'action_apply_ext', 'actions')[2] if rgd.name(e[0]) == 'requirement_action' and node(e[2], 'requirement_table', 'required_entity_upgrade'))
    upd, upt = rgd.load(vf('upgrade', '**', 'camouflage_net_activated_soviet.rgd')); AB = _both('abilities'); E = {os.path.basename(k)[:-4]: (k, f) for k, f in _both('ebps').items()}
    new = {}; mark = {}; ents = {}; sq = 0
    for old in ('hold_fire_toggle_150m_mp', 'british_mortar_hold_fire_mp'):
        k = [r for r in AB if r.endswith('/' + old + '.rgd')]
        if k: d, t = rgd.load(AB[k[0]]); rel = k[0]
        else: g = vf('abilities', '**', old + '.rgd'); d, t = rgd.load(g); rel = 'attrib/attrib/' + os.path.relpath(g, VANILLA_ATTR).replace('\\', '/')
        t = copy.deepcopy(t); u = 'vplus1835_gun_holds_fire_' + str(len(new) + 1); st = node(t, 'ability_bag', 'action_list', 'start_self_actions'); am = acts(st[2], 'apply_modifiers_action'); assert len(am) == 1, (old, len(am)); st[2].remove(am[0]); mark[u] = am[0]
        a = fresh(copy.deepcopy(add_)); child(a[2], 'upgrade')[2] = G + u; st[2].append(a); r = fresh(copy.deepcopy(rem_)); child(r[2], 'upgrade')[2] = G + u; node(t, 'ability_bag', 'action_list', 'end_self_actions')[2].append(r)
        fresh([0, 100, t]); child(t, 'pbgid')[2] = new_id(); nn = old[:-3] + '_gun_vplus1835'; _keep35(os.path.dirname(rel) + '/' + nn + '.rgd', d, t); new[old] = (nn, u)
        ut = copy.deepcopy(upt); child(ut, 'pbgid')[2] = new_id(); fresh([0, 100, ut]); node(ut, 'upgrade_bag', 'requirements', 'required_resource', 'resource', 'command')[2] = 0.0; _keep35('attrib/attrib/upgrade/soviet/commander/ability/%s.rgd' % u, upd, ut)
    for rel, f in _both('sbps').items():
        if '/team_weapons/' not in rel: continue
        d, t = rgd.load(f); ab = node(t, 'squad_ability_ext', 'abilities'); ul = node(t, 'squad_loadout_ext', 'unit_list')
        if not ab or not ul: continue
        if any(str(child(x[2], 'type')[2]).split(':')[-1] not in E for x in ul[2] if isinstance(x[2], list) and child(x[2], 'type') and child(x[2], 'type')[2]): print('hold fire stays as it is:', rel); continue
        us = []
        for e in ab[2]:
            o = str(e[2]).split(':')[-1] if e[1] == 3 else ''
            if o in new: log['ai'].append([rel, 'squad_ability_ext/abilities (Hold Fire that ends with the crew)', e[2], G + new[o][0]]); e[2] = G + new[o][0]; us.append(new[o][1])
        if not us: continue
        _keep35(rel, d, t); sq += 1
        for x in ul[2]:
            y = child(x[2], 'type') if isinstance(x[2], list) else None
            if y and y[2]: ents.setdefault(str(y[2]).split(':')[-1], set()).update(us)
    bad = []; k = 0; gone = 0
    for b, us in sorted(ents.items()):
        if b not in E: bad.append(b); continue
        rel, f = E[b]; f = os.path.join(MOD, rel) if os.path.exists(os.path.join(MOD, rel)) else f; d, t = rgd.load(f); ac = node(t, 'action_apply_ext', 'actions')
        if not ac: bad.append(b + ' (no actions)'); continue
        for u in sorted(us):
            e = copy.deepcopy(tpl); child(e[2], 'action_table')[2][:] = [copy.deepcopy(mark[u])]; rq = child(e[2], 'requirement_table'); rq[2][:] = [x for x in rq[2] if rgd.name(x[0]) == 'required_entity_upgrade']; child(rq[2][0][2], 'upgrade_name')[2] = G + u; ac[2].append(fresh(e))
            tw = node(t, 'team_weapon_ext')
            if tw:
                z = next((x for x in tw[2] if x[0] == 0xe76abbc5 and isinstance(x[2], list)), None); z2 = child(tw[2], 'on_abandon_action')
                for q in (z, z2):
                    if q: r = fresh(copy.deepcopy(rem_)); child(r[2], 'upgrade')[2] = G + u; child(r[2], 'apply_to_entities_in_squad')[2] = False; q[2].append(r); gone += 1
        log['ai'].append([rel, 'action_apply_ext/actions (holds fire while marked)', '', ', '.join(sorted(us))]); _keep35(rel, d, t); k += 1
    print('hold fire 1.8.35: %d gun squads, %d guns and crewmen, mark removed in %d places; left alone:' % (sq, k, gone), bad)
def eyes_1829():
    """1.8.29: soldiers saw only the half in front of them and from 1.8 m, so a small rise or a turned back made them blind and they did not shoot. All round and from the height of the original game; how far they see stays as it is"""
    n = 0; rels = {os.path.relpath(f, r).replace('\\', '/') for r in (MOD, SRC) for f in glob.glob(os.path.join(r, 'attrib', 'attrib', 'ebps', 'races', '*', 'soldiers', '**', '*.rgd'), recursive=True)}
    for rel in sorted(rels):
        f = os.path.join(MOD, rel); f = f if os.path.exists(f) else os.path.join(SRC, rel); d, t = rgd.load(f); sp = node(t, 'sight_ext', 'sight_package'); a = sp and isinstance(sp[2], list) and child(sp[2], 'cone_angle')
        if not a or a[2] != 180.0: continue
        for k, v in (('cone_angle', 360.0), ('cone_start_radius', 0.0), ('inner_height', 2.5), ('outer_height', -3.0)):
            e = child(sp[2], k)
            if e and e[2] != v: log['ai'].append([rel, 'sight_ext/sight_package/%s (sees all round, 1.8.29)' % k, e[2], v]); e[2] = v
        o = os.path.join(MOD, rel); os.makedirs(os.path.dirname(o), exist_ok=True); open(o, 'wb').write(rgd.save(d, t)); n += 1
    print('eyes 1.8.29:', n, 'soldiers')
def energy_1824():
    """1.8.27: the movements of the preview video: calm look and fight look, every army with its own way, officers, elite, special guns (asset/energy1824.py). Every man has his own pace, start and way of stopping; the top speed stays as it was. Formations, health, weapons and prices are not touched.
    Runs on the written files, after every other step"""
    SP = {'k': 1.01, 't': 1.04, 'm': 1.02, 's': 1.05, 'l': 1.02}; W_ = {'speed_max': 1.05, 'acceleration': 1.3, 'deceleration': 1.3}   # 1.8.27: own pace; OKW a little faster off the mark
    A = os.path.join(MOD, 'data', 'art', 'armies'); com = os.path.join(A, 'common'); ARM = {'german': 'g', 'west_german': 'w', 'soviet': 'v', 'aef': 'u', 'british': 'b'}
    HARD = re.compile(r'(^|_)(ss|sa)_|guard_command|leather|terror|political|okw'); LEAD = re.compile(r'(?:_48c|_31|_60c_jaeger)_?officer|_51_assault_officer|_100_assault_officer|_60c_jaeger_officer|_148_assault|_50_assault|_153c_|_162c_|_166c_|_99c_|_97_terror|commissar_officer|^commissar_mp|^soviet_officer_mp|^captain_mp|^lieutenant_mp|^major_mp|^air_support_officer_mp|forward_observation_officer')
    TOP = re.compile(r'knights_cross|guard_command|stormtrooper_squad'); squads = {}; foot = {}
    for f in {**{os.path.relpath(f, SRC): f for f in glob.glob(os.path.join(SRC, 'attrib/attrib/sbps/races/*/soldiers/**/*.rgd'), recursive=True)}, **{os.path.relpath(f, MOD): f for f in glob.glob(os.path.join(MOD, 'attrib/attrib/sbps/races/*/soldiers/**/*.rgd'), recursive=True)}}.values():
        ul = node(rgd.load(f)[1], 'squad_loadout_ext', 'unit_list')
        for e in (ul[2] if ul and isinstance(ul[2], list) else []):
            y = child(e[2], 'type') if isinstance(e[2], list) else None
            if y and y[2]:
                nm = re.split(r'[:/\\]', str(y[2]))[-1]; here = foot.setdefault(('n', f), [0, 0])
                if nm not in foot: foot[nm] = int(here[0] > here[1])
                here[foot[nm]] += 1   # neighbours in a squad do not step on the same foot
                squads.setdefault(re.split(r'[:/\\]', str(y[2]))[-1], set()).add(os.path.basename(f)[:-4])
    def way(rel, b, x):
        """army, one of two ways to fight (stands / kneels), role"""
        q = squads.get(b, set()); a = ARM.get(rel.replace('\\', '/').split('/races/')[1].split('/')[0], 'g')
        if a == 'g' and (HARD.search(b) or any(HARD.search(z) for z in q)): a = 'w'
        if a == 'w' and squads.get(b) and squads[b] <= {'vplus141_volksgrenadier_squad_mp', 'volksgrenadier_squad_mp'} and 'volksgrenadier' in b: volk.append(b)   # 1.8.28: the first unit with the new run
        a = 'k'   # 1.8.43: every soldier, crewman and driver moves like the Volksgrenadiers
        v = '12'[foot.get(b, x in 'knsl')]
        return a + v + ('f' if LEAD.search(b) else 'e' if any(TOP.search(z) for z in q) else '')
    def line(p, x):
        b = p.lower().replace('\\\\', '/').replace('\\', '/')
        while b.startswith('../'): b = b[3:]
        g = lambda n: '%s/soldiers/%s/%s' % (ART_GUID, n, n); a, v, ro = x[0], x[1], x[2:]
        if b.endswith('base/basemotion/basemotion'): return g('v_bkf' if ro == 'f' else 'v_b%s%s' % (a if a in 'wk' else '', v))
        if b.endswith('german/weapons/rifle_kar98/rifle_kar98'): return g('p_kar98_v')
        if b in GUN35: return g(GUN35[b])   # the same rifle, with the thin trace
        if re.search(r'/soldiers/v_smg_d/', '/' + b): return g('v_smg_df' if ro == 'f' else 'v_smg_d' + v)
        if re.search(r'/soldiers/v_riflen?_[a-z]+/', '/' + b) or b in ('common/weapons/rifle/rifle', 'weapons/rifle/rifle'): return g('v_rifle_f' if ro == 'f' else 'v_rifle_' + a + v)
        if re.search(r'/soldiers/v_smg_[a-z]+/', '/' + b) or b in ('common/weapons/sub_machine_guns/sub_machine_guns', 'weapons/sub_machine_guns/sub_machine_guns'): return g('v_smg_f' if ro == 'f' else 'v_smg_' + ('w' if a == 'k' else a) + v)   # 1.8.45: Ritterkreuztraeger and the guards too
        if ro == 'f' and re.search(r'(^|/)weapons/pistol/pistol$', b): return g('v_pistol_f')
        if b.endswith('/flame_fmw/flame_fmw') and 'soldiers' not in b: return 'german/weapons/flamethrower/flamethrower'   # 1.8.45: the game's own flamethrower again
        for z, n in (('weapons/bazooka/bazooka', 'v_baz'),):   # 1.8.45: flamethrower and light machine gun are carried as in the game itself
            if b in (z, 'common/' + z): return g(n)
        m = re.fullmatch(r'(?:common/)?(vplus18\d\d_\w+tree_\w+|vplus18\d_\w+tree|newmotiontree|completemotiontree)\.abp', b)
        if m: tree(m.group(1), x); return 'common/vplus1824_%s_%s.abp' % (m.group(1).replace('vplus1820_', '').replace('vplus183_', 'i3').replace('vplus182_', 'i2'), x)
        return None
    GUN35 = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'trace_guns.json')))   # 1.8.35: the same guns with the small trace
    volk = []; twos = []; ones = []; done = {}
    def tree(n, x):
        o = 'vplus1824_%s_%s.abp' % (n.replace('vplus1820_', '').replace('vplus183_', 'i3').replace('vplus182_', 'i2'), x)
        if o in done: return
        done[o] = 1; f = next(f for f in (os.path.join(com, n + '.abp'), os.path.join(SRC, 'data', 'art', 'armies', 'common', n + '.abp')) if os.path.exists(f)); L = open(f, 'rb').read().decode('latin1').split('\n'); hit = 0
        for i, l in enumerate(L):
            m = re.search(r'"([^"]+)"', l)
            if not m or l.strip().startswith('--'): continue
            q = line(m.group(1), x)
            if q: L[i] = l.replace(m.group(1), '..\\\\' + q.replace('/', '\\\\')); hit += 1
        assert hit >= 3, (n, hit); open(os.path.join(com, o), 'wb').write('\n'.join(L).encode('latin1'))
    rels = {os.path.relpath(f, r).replace('\\', '/') for r in (MOD, SRC) for f in glob.glob(os.path.join(r, 'attrib', 'attrib', 'ebps', 'races', '*', 'soldiers', '**', '*.rgd'), recursive=True) + glob.glob(os.path.join(r, 'attrib', 'attrib', 'ebps', 'races', '*', 'campaign', 'soldiers', 'vplus141_*.rgd'))}; new = {}; n = [0, 0, 0]; skip = {}; cnt = {}; roles = {}
    for rel in sorted(rels):
        f = os.path.join(MOD, rel); f = f if os.path.exists(f) else os.path.join(SRC, rel); d, t = rgd.load(f); an = node(t, 'entity_blueprint_ext', 'animator'); mv = node(t, 'moving_ext', 'turn_plan'); b = os.path.basename(rel)[:-4]
        if not an or not an[2] or 'armies' not in str(an[2]) or not mv or mv[2] != 'human': continue
        if re.search(r'surrender|casualty|civilian|heavy_weapon', b): skip['crew'] = skip.get('crew', 0) + 1; continue
        MISS_183[:] = []; s, dr = _men_text(an[2])
        if s is None: skip.setdefault('no list', []).append(b); MISS_183[:] = []; continue
        x = 'a'; P = []
        for l in s.replace('\r', '').split('\n'):
            m = re.match(r'\s*"([^"]+)"', l)
            if m and not l.strip().startswith('--'): P.append(os.path.normpath(os.path.join(dr, m.group(1).replace('\\\\', '/').replace('\\', '/'))).replace('\\', '/'))
        J = ' '.join(P).lower(); m = re.search(r'v_pistol_(o)/|vplus1820_\w+tree_([a-z])(?:_gu)?\.|v_rifle_([a-z])/', J)
        if m: x = next(g_ for g_ in m.groups() if g_)
        two = 'left_luger' in repr(t); smg_ = re.compile(r'/soldiers/v_smg_[a-z]+/|(^|/)weapons/sub_machine_guns/sub_machine_guns$', re.I)   # 1.8.27: only who can hold a Luger in the left hand uses the movements for two guns
        if two and not re.search(r'/v_smg_d/', J):
            hit_ = [i for i, p in enumerate(P) if smg_.search('/' + p)]; assert len(hit_) <= 1, (b, hit_); d2 = UNIFORM_GUID + '/soldiers/v_smg_d/v_smg_d'
            if hit_: P[hit_[0]] = d2
            else: P.insert(1, d2); print('  two-gun movements added on top of a tree:', b, P[:4])
            twos.append(b)
        if two and 'p_luger_l/' not in J: P.append(UNIFORM_GUID + '/soldiers/p_luger_l/p_luger_l')
        if 'vplus173_right_luger' in repr(t) and 'p_luger_r/' not in J: P.append(UNIFORM_GUID + '/soldiers/p_luger_r/p_luger_r')   # 1.8.45
        if not two and re.search(r'/v_smg_d/', J): P = ['common/weapons/sub_machine_guns/sub_machine_guns' if re.search(r'/v_smg_d/', p) else p for p in P if not re.search(r'/p_(mp40|stg)_f/', p)]; ones.append(b)
        w = way(rel, b, x); cnt[w[0] + w[2:]] = cnt.get(w[0] + w[2:], 0) + 1; roles.setdefault(w[2:], []).append(b); q = [(line(p, w) or p) for p in P]
        if q == P: skip.setdefault('nothing to change', []).append(b); continue
        key = (an[2].lower(), w, two)
        if key not in new:
            new[key] = 'vplus1824_' + format(zlib.crc32(repr(key).encode()), '08x'); g_ = os.path.join(A, 'soviet', 'soldiers', 'at_gun', new[key] + '.abp'); os.makedirs(os.path.dirname(g_), exist_ok=True); assert not os.path.exists(g_)
            tail = s[s.index('simvis_attributes'):] if 'simvis_attributes' in s else ''
            open(g_, 'wb').write(('model =\r\n{\r\n' + ''.join('\t"..\\\\..\\\\..\\\\%s",\r\n' % p.replace('/', '\\\\') for p in q) + '}\r\n' + tail).encode('latin1'))
        an[2] = 'armies\\soviet\\soldiers\\at_gun\\' + new[key]; n[0] += 1
        for k, T_ in (('speed_max', SP), ('acceleration', {}), ('deceleration', {})):
            e = node(t, 'moving_ext', k); v = r4(e[2] * T_.get(x, 1) * (W_[k] if w[0] == 'w' else {'speed_max': 1.45, 'acceleration': 1.25, 'deceleration': 1.5}[k] if b in volk else 1)) if e and e[1] == 0 and e[2] > 0 else None
            if v and v != e[2]: log['ai'].append([rel, 'moving_ext/%s (own pace, 1.8.27)' % k, e[2], v]); e[2] = v; n[1] += 1
        o = os.path.join(MOD, rel); os.makedirs(os.path.dirname(o), exist_ok=True); open(o, 'wb').write(rgd.save(d, t))
    rel = _w_rel('kar98k_rifle_regular_mp'); rel = rel if rel.startswith('attrib') else 'attrib/attrib/' + rel; f = os.path.join(MOD, rel); d, t = rgd.load(f); e = node(t, 'weapon_bag', 'fx_tracer_name'); assert e[2] == '', e[2]; e[2] = 'vplus_tracer'; e = node(t, 'weapon_bag', 'fx_tracer_speed'); assert e[2] == 850.0; e[2] = 120.0; open(f, 'wb').write(rgd.save(d, t)); log['ai'].append([rel, 'weapon_bag/fx_tracer_name (thin trace, only the Volksgrenadiers have the rifle that shows it)', '', 'vplus_tracer'])
    print('Volksgrenadiers:', volk)
    print('one gun again:', ones, '| Luger and MP 40 new:', twos); print('ways:', cnt, 'officers:', roles.get('f'), 'elite:', roles.get('e')); print('energy 1.8.28: %d soldiers, %d model lists, %d movement lists, %d pace values; left alone:' % (n[0], len(new), len(done), n[1]), {k: v if isinstance(v, int) else (len(v), v[:12]) for k, v in skip.items()})
def stance_trees_1820():
    d = os.path.join(MOD, 'data', 'art', 'armies', 'common'); esc = lambda p: '..\\\\' + p.replace('/', '\\\\')
    for f in ('newmotiontree', 'completemotiontree'):
        L = open(os.path.join(d, 'vplus183_' + f + '.abp'), 'rb').read().decode('latin1').split('\n')
        for x in list(STANCES) + ['o']:
            for head in ('', '_gu'):
                c = [0, 0, 0, 0]; out = []
                for l in L:
                    if not l.strip().startswith('--'):
                        m = re.search(r'"([^"]+)"', l); q = m.group(1) if m else ''
                        if x != 'o' and re.search(r'v_riflen?_a$', q): l = l.replace(q, esc(_set_path('rifle', x))); c[0] += 1
                        elif x != 'o' and q.endswith('v_smg_a'): l = l.replace(q, esc(_set_path('smg', x))); c[1] += 1
                        elif x == 'o' and q.endswith('pistol\\\\pistol') and q.startswith('weapons'): l = l.replace(q, esc(UNIFORM_GUID + '/soldiers/v_pistol_o/v_pistol_o')); c[2] += 1
                        elif head and q.endswith('basehead'): l = l.replace(q, esc(IRON_GUID + '/gu_bhead/gu_bhead')); c[3] += 1
                    out.append(l)
                assert (c[:2] == [1, 1] or x == 'o') and (not head or c[3] == 1), (f, x, head, c)
                open(os.path.join(d, 'vplus1820_%s_%s%s.abp' % (f, x, head)), 'wb').write('\n'.join(out).encode('latin1'))
def _squad_card(st, iron_squad):
    q = _iron(iron_squad, 'sbps'); s = {rgd.name(e[0]) if e[0] != 0x5826a3fe else 'sign': e[2] for e in next(iter(_races(q, 'squad_ui_ext')))[1]}
    ic, po, si = (_card_name(s.get(k)) for k in ('icon_name', 'portrait_name_summer', 'sign'))
    for _, inf in _races(st, 'squad_ui_ext'):
        if ic: _put(inf, 'icon_name', ic)
        if po: _put(inf, 'portrait_name_summer', po); _put(inf, 'portrait_name_winter', po)
        if si: _put(inf, 0x5826a3fe, si)
    return ic, po, si
def roster_1820(split, hand, men, edel, race_is, R_):
    nm = lambda e: child(e[2], 'type')[2].split(':')[-1]; num = lambda e: int(child(e[2], 'num')[2])
    def only(st, keep, ups=()):
        """a new squad keeps only the buttons that fit its job"""
        ab = node(st, 'squad_ability_ext', 'abilities')[2]; ab[:] = [e for e in ab if e[1] != 3 or str(e[2]).split(':')[-1] in keep]
        for u in [child(st, 'squad_upgrade_ext')]:
            L = child(u[2], 'upgrades') if u else None
            if L and isinstance(L[2], list): L[2][:] = [e for e in L[2] if e[1] != 3 or str(e[2]).split(':')[-1] in ups]
        return [str(e[2]).split(':')[-1] for e in ab]
    def sight(t, v):
        e = child(node(t, 'sight_ext', 'sight_package')[2], 'outer_radius'); e[2] = float(v)
    # ---- 1. three real gaps ----
    t, s = _unit('vplus141_conscript_squad_mp', 'vplus1820_scouts_squad_mp', 'conscript_soldier_mp', 'vplus1820_scout_mp', 'Scouts', 'Reconnaissance squad of four. Sees farther than other infantry and finds vehicles early. Three men carry the PPS-43, one a rifle with a scope. Weak against vehicles.', [(G + 'vplus1820_scout_marksman_mp', 1)])
    mos = 'mosin_rifle_regular_mp'; r = _bld('vplus1820_scout_mp'); m2 = _copy_182(r, os.path.dirname(r) + '/vplus1820_scout_marksman_mp.rgd', True)
    if not any(x.endswith('/vplus183_pps43_mp.rgd') and x.startswith('weapon/') for x in added): raise SystemExit('1.8.20: PPS-43 missing')
    pu = _gun_weapon(mos, 'vplus1820_mosin_pu_mp', _tab(_rel_any('mosin_rifle_sniper_mp', 'weapon')), (8.0, 16.0))
    assert _swap(child(t, 'combat_ext')[2], {mos: G + 'vplus183_pps43_mp'}) >= 1 and _swap(child(m2, 'combat_ext')[2], {mos: pu}) >= 1
    for n, x, sty in (('vplus1820_scout_mp', t, 'l'), ('vplus1820_scout_marksman_mp', m2, 'k')):
        j = _man(_bld(n)); j.update(copy.deepcopy(MEN_183[_bld('conscript_soldier_mp')])); j['mesh'] = 'sov_scout'; j['add'] = [a for a in j['add'] if a != 'launcher_piat'] + ['smg_pps43']; sight(x, 100)
    _cost(t, manpower=60, munition=0); _cost(m2, manpower=70, munition=0); k = only(s, ('blizzard_effect', 'vplus167_prone_23_mp', 'fieldcraft_trip_flare_mp', 'conscript_tank_detection_mp')); card = _squad_card(s, 'dzerzhinsky_division_commandos_mp'); R_.append(('sov_scout', 'Scouts (Soviet)', 'new unit')); print('    new: Scouts', k, card)
    t, s = _unit('vplus141_usf_medic_squad_mp', 'vplus1820_brit_medic_squad_mp', 'usf_medic_mp', 'vplus1820_brit_medic_mp', 'Medic Section', 'Three medics who heal the soldiers around them. They carry only pistols, so keep them behind the line.', [(G + 'vplus1820_brit_medic_2_mp', 1)]); race_is(s, 'british')
    r = _bld('vplus1820_brit_medic_mp'); _copy_182(r, os.path.dirname(r) + '/vplus1820_brit_medic_2_mp.rgd', True)
    for n, sty in (('vplus1820_brit_medic_mp', None), ('vplus1820_brit_medic_2_mp', 'k')): j = _man(_bld(n)); j['mesh'] = 'br_medic'
    print('    new: Medic Section', _squad_card(s, 'brit_medic_squad_mp')); R_.append(('br_medic', 'Medic Section (British)', 'new unit')); _spawn_183('brit_forward_hq_mp', 'vplus1820_brit_medic_squad_mp', 24)
    t, s = _unit('vplus141_tommy_squad_mp', 'vplus1820_gun_section_squad_mp', 'tommy_mp', 'vplus1820_gunner_mp', 'Gun Section', 'Four men with one Vickers K light machine gun from the start. Strong against infantry when it stays in one place. No answer to tanks.')
    ul = [e for e in _type_list(s) if e[1] in (100, 101)]; g = next(e for e in ul if nm(e) == 'vplus1820_gunner_mp'); child(g[2], 'num')[2] = 1.0; l = next(e for e in ul if 'look_tommy' in nm(e)); child(l[2], 'num')[2] = float(4 - sum(num(e) for e in ul if e is not l)); assert sum(num(e) for e in ul) == 4
    vk = hand('grenadier_mg42lmg_moving_mp', 'vplus1820_vickers_k_mp', 'lmg_vickers_k_mp'); assert _swap(child(t, 'combat_ext')[2], {'lee_enfield_regular_mp': vk}) >= 1; j = _man(_bld('vplus1820_gunner_mp')); j.update(copy.deepcopy(MEN_183.get(_bld('tommy_mp'), dict(swap={}, add=[], mesh=None)))); j['mesh'] = 'br_rifle'; j['style'] = None
    _cost(t, manpower=110); print('    new: Gun Section', only(s, ('blizzard_effect', 'tommy_mills_bomb_mp', 'tommy_cover_combat_bonus', 'vplus167_prone_24_mp')), _squad_card(s, 'rifle_section_mp')); R_.append(('br_rifle', 'Gun Section (British)', 'new unit')); _spawn_183('brit_forward_hq_mp', 'vplus1820_gun_section_squad_mp', 31)
    # Soviet barracks: eleven units on one page; the scouts take the place of the woman sniper
    b = _bld('barracks_mp'); infantry_keep(b) if b not in added else None; items = node(_tab(b), 'spawner_ext', 'spawn_items'); n0 = len(items[2]); items[2][:] = [e for e in items[2] if e[1] not in (100, 101) or 'm11_ania' not in str(child(e[2], 'squad')[2])]; assert len(items[2]) == n0 - 1; _spawn_183('barracks_mp', 'vplus1820_scouts_squad_mp', 33)
    # British: eleven too
    def card5(st, q): print('    new:', _squad_card(st, q))
    t, s = _unit('vplus141_commando_squad_mp', 'vplus1821_airborne_squad_mp', 'commando_mp', 'vplus1821_airborne_mp', 'Airborne Section', 'Five paratroopers. Three carry the Sten Mk V for close fights, two the almost silent De Lisle carbine. They throw Gammon bombs and smoke. Good for quick attacks.', [(G + 'vplus1821_airborne_silent_mp', 2)])
    r = _bld('vplus1821_airborne_mp'); t2 = _copy_182(r, os.path.dirname(r) + '/vplus1821_airborne_silent_mp.rgd', True); g = next(e for e in men('vplus1821_airborne_squad_mp') if nm(e) == 'vplus1821_airborne_mp'); child(g[2], 'num')[2] = 3.0
    dl = hand('lee_enfield_regular_mp', 'vplus1821_delisle_mp', 'rifle_bolt_de_lisle_mp'); assert any(x.endswith('/vplus183_sten5_mp.rgd') for x in added) and _swap(child(t, 'combat_ext')[2], {'sten_suppressed_elite_mp': G + 'vplus183_sten5_mp'}) >= 1 and _swap(child(t2, 'combat_ext')[2], {'sten_suppressed_elite_mp': dl}) >= 1
    j0 = copy.deepcopy(MEN_183.get(_bld('commando_mp'), dict(swap={}, add=[], mesh=None)))
    for n, x, w, sw in (('vplus1821_airborne_mp', t, 'sten', ['smg_sten5']), ('vplus1821_airborne_silent_mp', t2, 'carbine', ['rifle_carbine', 'rifle_delisle'])): j = _man(_bld(n)); j.update(copy.deepcopy(j0)); j['mesh'] = 'br_para'; j['swap'][w] = sw; _cost(x, manpower=65, munition=0)
    only(s, ('blizzard_effect', 'tommy_gammon_bomb_medium_mp', 'cover_smoke_grenades', 'vplus167_prone_24_mp')); card5(s, '1st_airborne_squad_mp'); R_.append(('br_para', 'Airborne Section (British)', 'new unit')); _spawn_183('brit_forward_hq_mp', 'vplus1821_airborne_squad_mp', 32)
    t, s = _unit('vplus141_tommy_squad_mp', 'vplus1821_gurkha_squad_mp', 'tommy_mp', 'vplus1821_gurkha_mp', 'Gurkha Section', 'Five Gurkhas from Nepal. Three carry Thompson guns, two carry rifles. Strongest when they get close to the enemy. Weak against vehicles.', [(G + 'vplus1821_gurkha_rifle_mp', 2)])
    r = _bld('vplus1821_gurkha_mp'); t2 = _copy_182(r, os.path.dirname(r) + '/vplus1821_gurkha_rifle_mp.rgd', True); g = next(e for e in men('vplus1821_gurkha_squad_mp') if nm(e) == 'vplus1821_gurkha_mp'); child(g[2], 'num')[2] = 3.0
    assert any(x.endswith('/vplus183_m1928_mp.rgd') for x in added) and _swap(child(t, 'combat_ext')[2], {'lee_enfield_regular_mp': G + 'vplus183_m1928_mp'}) >= 1; j0 = copy.deepcopy(MEN_183.get(_bld('tommy_mp'), dict(swap={}, add=[], mesh=None))); ig = _iron('gurkha_mp')
    for n, x, sw in (('vplus1821_gurkha_mp', t, {'thompson': ['smg_m1928d']}), ('vplus1821_gurkha_rifle_mp', t2, {})): j = _man(_bld(n)); j.update(copy.deepcopy(j0)); j['mesh'] = 'br_rifle'; j['head'] = 'gu_bhead'; j['swap'].update(sw); _cost(x, manpower=60); assert edel(x, ig) >= 2, n
    only(s, ('blizzard_effect', 'tommy_mills_bomb_mp', 'tommy_cover_combat_bonus', 'vplus167_prone_24_mp')); card5(s, 'gurkha_squad_mp'); R_.append(('gu_bhead', 'Gurkha Section (British)', 'new unit')); _spawn_183('brit_forward_hq_mp', 'vplus1821_gurkha_squad_mp', 33)
    # ---- 2. one more look inside the Allied squads ----
    def look(squad, man, tag, mesh, ie=None):
        n = 'vplus1820_%s_%s' % (tag, re.sub(r'^vplus\d+_(hp80_)?', '', man)); t = split(squad, man, 1, n); j = _man(_bld(n)); j['mesh'] = mesh; ac = node(t, 'action_apply_ext', 'actions')
        if ac: ac[2][:] = [e for e in ac[2] if not (rgd.name(e[0]) == 'animator_set_state' and str((child(e[2], 'state_machine_name') or [0, 0, ''])[2]).startswith('edel'))]
        k = edel(t, _iron(ie)) if ie else 0; R_.append((mesh, '%s: 1 man (third look)' % squad, 'soldier look')); return k
    P = 'vplus141_%s_squad_mp'
    for a in ((P % 'conscript', 'conscript_soldier_mp', 'c', 'sov_rifle'), ('vplus141_penal_battalion_mp', 'penal_battalion_troops_mp', 'c', 'sov_rifle'), ('vplus141_guards_troops_mp', 'guard_troops_mp', 'ldr', 'sov_guard', 'guard_troops_leader_mp'), ('vplus141_guards_troops_assault_mp', 'vplus141_hp80_guard_troops_assault_mp', 'ldr', 'sov_guard', 'guard_troops_leader_mp'),
              ('vplus141_guards_airbourne_mp', 'vplus141_hp80_guard_troops_airbourne_mp', 'c', 'sov_scout'), (P % 'commissar_commander', 'vplus141_hp80_commissar_guard_troops_mp', 'ldr', 'sov_guard', 'guard_troops_leader_mp'),
              (P % 'riflemen', 'rifleman_soldier_mp', 'sgt', 'us_rifle', 'rifleman_soldier_3rd_sergeant_mp'), (P % 'paratrooper', 'paratrooper_mp', 'sgt', 'us_para', 'paratrooper_leader_mp'), ('vplus141_paratrooper_squad_support_mp', 'paratrooper_mp', 'sgt82', 'us_para', 'paratrooper_leader_82nd_mp'), (P % 'ranger', 'ranger_mp', 'sgt', 'us_ranger', 'ranger_leader_mp'),
              (P % 'riflemen_cavalry', 'rifleman_cavalry_soldier_mp', 'c', 'us_rifle', 'rifleman_soldier_3rd_mp'), (P % 'assault_engineer', 'assault_engineer_mp', 'sgt', 'us_engr', 'assault_engineer_leader_mp'), (P % 'rear_echelon', 'rear_echelon_troop_mp', 'sgt', 'us_rear', 'sergeant_rear_echelon_mp'),
              (P % 'lieutenant', 'vplus141_hp80_rifleman_soldier_lieutenant_mp', 'c', 'us_rifle', 'rifleman_soldier_3rd_mp'), (P % 'lieutenant', 'vplus141_hp80_rifleman_soldier_lieutenant_mp', 'vet', 'us_ranger', 'sergeant_vet_mp'), (P % 'major', 'vplus141_hp80_rear_echelon_radioman_mp', 'c', 'us_rear', 'default_major_bodyguard_leader_mp'),
              ('vplus141_tommy_squad_assault_mp', 'vplus141_hp80_tommy_assault_mp', 'c', 'br_rifle', 'british_hmg_team_crew_leader_mp'), (P % 'commando', 'commando_mp', 'sgt', 'br_cdo', 'commando_hmg_team_crew_leader_mp'), (P % 'air_support_officer', 'vplus141_hp80_tommy_officer_guard_mp', 'c', 'br_rifle', 'british_6lb_at_gun_crew_mp')): look(*a)
    # ---- 3. every man of a squad gets a set of his own: standing, kneeling, walking and running. Assault and elite troops start alert, scouts kneel and watch; officers and long coats never kneel ----
    LINE, ELITE, RECON, WORK, STIFF = 'aktnmsl', 'tlsnmka', 'lkntmsa', 'akmnstl', 'atmsnkl'
    KIND = {}; [KIND.setdefault(q, ELITE) for q in ('vplus141_guards_troops_mp', 'vplus141_guards_troops_assault_mp', 'vplus141_guards_airbourne_mp', 'vplus141_shock_troops_mp', P % 'commissar_commander', P % 'paratrooper', 'vplus141_paratrooper_squad_support_mp', P % 'ranger', 'vplus141_tommy_squad_assault_mp', 'vplus141_tommy_squad_raid_mp', P % 'commando', P % 'infiltration_commando', P % 'air_support_officer', 'vplus1821_airborne_squad_mp', 'vplus1821_gurkha_squad_mp')]
    [KIND.setdefault(q, RECON) for q in (P % 'pathfinder', 'vplus141_pathfinder_squad_recon_mp', 'vplus1820_scouts_squad_mp')]; [KIND.setdefault(q, WORK) for q in ('combat_engineer_squad_mp', 'assault_engineer_section_mp', P % 'assault_engineer', P % 'usf_medic', P % 'rear_echelon', 'sapper_squad_mp', 'sapper_squad_demolition_mp', 'vplus1820_brit_medic_squad_mp', 'pioneer_squad_mp', 'vplus150_okw_pioneer_squad_mp', 'vplus_sturmpioneer_squad_mp', 'vplus151_okw_sturmpioneer_squad_mp', 'assault_pioneer_squad_mp')]
    squads = []
    for bn in ('barracks_mp', 'vplus_infantry_command_mp', 'brit_forward_hq_mp', 'bereich_festung_mp', 'hq_mp', 'rifle_command_mp', 'british_hq_truck_mp', 'german_hq_mp'):
        for e in node(_tab(_bld(bn)), 'spawner_ext', 'spawn_items')[2]:
            q = str(child(e[2], 'squad')[2] or '').split(':')[-1] if e[1] in (100, 101) and child(e[2], 'squad') else ''
            if q and q not in squads and not re.search('truck|supply|transport|dodge|goliath|halftrack|opel|resupply|sws|tiger|wittmann', q): squads.append(q)
    done = {}; skip = ('captain_mp', 'major_mp', 'air_support_officer_mp', 'commissar_mp', 'vplus141_hp80_commissar_officer_mp', 'forward_observation_officer_mp'); made = same = 0; rep = []
    def now(n):
        """the set a man has today (German soldiers got theirs in 1.6.9 / 1.7.8)"""
        a = node(_tab(_bld(n)), 'entity_blueprint_ext', 'animator')[2]; tx = _men_text(a)[0]
        if tx is None: MISS_183.pop(); return None
        m = re.search(r'v_riflen?_([a-z])\\\\', tx) or re.search(r'v_smg_([a-z])\\\\', tx)
        return m.group(1) if m else 'a' if re.search(r'(?i)motiontree\.abp|weapons\\\\(rifle|rifle_new|sub_machine_guns)\\\\', tx) else None
    for q in squads:
        r, st_ = _sq_tab(q); L = [e for e in _type_list(st_) if e[1] in (100, 101) and child(e[2], 'type')]
        if sum(num(e) for e in L) < 2: continue
        _own(r); used = set(); left = []
        for e in men(q):   # first the men who can keep what they have
            n = nm(e)
            if n in skip: continue
            x = done.get(n) or (now(n) if 'vplus1' in n and re.search(r'_\d+[a-z0-9]*_', n) else None)
            if n not in done and not x: x = next(y for y in KIND.get(q, LINE) if y not in used) if now(n) else None
            if x is None: rep.append((q, n)); continue
            if x in used and n not in done:
                ring = STIFF if re.search(r'_\d+[a-z0-9]*_', n) and (RO.num(re.search(r'_(\d+[a-z0-9]*)_', n).group(1)) in RO.OFFICERS or RO.num(re.search(r'_(\d+[a-z0-9]*)_', n).group(1)) in RO.COATS) else KIND.get(q, LINE); ring = 'lnk' + ring if 'knights_cross' in q else ring; x = next(y for y in ring if y not in used)
            if n not in done: done[n] = x
            k = num(e)
            if x not in used: used.add(x); k -= 1
            left += [n] * k
        for n in left:   # the others become copies with a set of their own
            m_ = re.search(r'_(\d+[a-z0-9]*)_', n); ring = STIFF if m_ and (RO.num(m_.group(1)) in RO.OFFICERS or RO.num(m_.group(1)) in RO.COATS) else KIND.get(q, LINE); ring = 'lnk' + ring if 'knights_cross' in q else ring; x = next((y for y in ring if y not in used), None)
            if x is None: rep.append((q, n, 'more men than sets')); continue
            nn = 'vplus1821_%s_%s' % (x, re.sub(r'^vplus\d+_', '', n)); old = next((z for z in added if z.endswith('/' + nn + '.rgd')), None)
            if old:
                ul = _type_list(_own(_sq_tab(q)[0])); e = next(e for e in ul if e[1] in (100, 101) and nm(e) == n)
                if num(e) == 1: child(e[2], 'type')[2] = G + nn
                else: child(e[2], 'num')[2] -= 1.0; c = copy.deepcopy(e); child(c[2], 'type')[2] = G + nn; child(c[2], 'num')[2] = 1.0; ul.insert(ul.index(e) + 1, c)
                same += 1
            else: split(q, n, 1, nn); made += 1
            done[nn] = x; used.add(x)
    for n, x in done.items():
        if x != now(n): _man(_bld(n))['style'] = x
    print('sets 1.8.21: %d squads, %d men, %d new copies, %d used again; without a set:' % (len(squads), len(done), made, same), rep)
    # ---- 4. officers ----
    for n in ('captain_mp', 'major_mp', 'commissar_mp', 'vplus141_hp80_commissar_officer_mp', 'forward_observation_officer_mp'): _man(_bld(n))['style'] = 'o'
    j = _man(_bld('forward_observation_officer_mp')); j['mesh'] = 'br_officer'; edel(_own(_bld('forward_observation_officer_mp')), _iron('guard_lieutenant_mp'))
    t = _own(_bld('air_support_officer_mp')); ac = node(t, 'action_apply_ext', 'actions'); ac and ac[2].append(_vanilla_copy_action()[1])
    print('roster 1.8.21 done')
ARC_1820 = ('brummbar_150mm_mp', 'sturmtiger_rw_61', 'm7b1_priest_m2a1_105mm_dummy_mp', 'sexton_dummy_mp', 'sexton_spg_25_pounder_mp', 'panzerwerfer_rockets_nofire_mp', 'vplus_m21_m1_81mm_mortar_mp', 'kubelwagen_mg34_pintle_mp')
def arcs_1820():
    """vehicles whose gun cannot turn all the way round show how far it can fire, like the StuG and the Jagdpanzer already do. Only the drawing: limits, aim and damage stay"""
    o = []
    for n in ARC_1820:
        if n == 'sturmtiger_rw_61':
            c = {os.path.basename(f)[:-4] for root in (ATTR, VANILLA_ATTR) for f in glob.glob(os.path.join(root, 'weapon', '**', 'sturmtiger_rw_61_380mm_rocket_launcher*.rgd'), recursive=True)}; L = sorted(c); assert L
        else: L = [n]
        for x in L:
            r = _rel_any(x, 'weapon'); b = child(_own(r), 'weapon_bag')[2]; e = child(b, 'ui_setfacing'); a, z = (node(_own(r), 'weapon_bag', 'tracking', 'normal', k)[2] for k in ('max_left', 'max_right')); assert z - a < 359, x
            if e: e[1] = 3; e[2] = 'weapon_default'
            else: b.append([H('ui_setfacing'), 3, 'weapon_default'])
            o.append(x); log['ai'].append([r, 'ui_setfacing (firing arc shown, 1.8.20)', '', 'weapon_default'])
    print('arcs 1.8.20:', o)
def zoom_1810():
    """1.8.10, a try: tuning packs may hold the scripts of the computer players; they also ask for more camera zoom. Needs a computer player in the match"""
    z = open(os.path.join(HERE, 'ironside', 'ai', 'zoom.txt'), 'rb').read().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n'); d = os.path.join(MOD, 'data', 'ai', 'personality'); os.makedirs(d, exist_ok=True)
    for n in ('default', 'default_skirmish'): open(os.path.join(d, n + '.ai'), 'wb').write(b'import("skirmish.ai")\r\n\r\nfunction InitializeAIPersonality()\r\n\t\r\nend\r\n\r\nInitializeSkirmishAI()\r\nInitializeAIPersonality()\r\n' + z)
    print('zoom 1.8.10: written')
def zoom_187():
    """NOT USED: the game refuses a tuning pack that holds a .scar file (28 Dec: "specialaefunctions.scar not permitted"). The game's own script file for ability effects with one line more at its end (the camera may go twice as far out). If the game takes its own file first, nothing changes"""
    b = open(os.path.join(HERE, 'ironside', 'specialaefunctions.scar'), 'rb').read(); assert b.count(b'function AE_SpawnSupplyTruckSandbags') == 1
    b += b'\r\n\r\nlocal function VPlus_Zoom()\r\n\tCamera_SetTuningValue(TV_DistMax, 76)\r\nend\r\n\r\nScar_AddInit(VPlus_Zoom)\r\n'
    o = os.path.join(MOD, 'data', 'scar', 'prototype', 'specialaefunctions.scar'); os.makedirs(os.path.dirname(o), exist_ok=True); open(o, 'wb').write(b); print('zoom 1.8.7: script written')
def places_173():
    """place 34 of a building lies under the rally flag: the Ostheer light infantry officer moves from the headquarters to the free place 32 of the infantry building"""
    hq, post = GH, POSTS['german']; c = 0
    for t in [load(hq)] + ([INFANTRY_OVERLAY[hq][1]] if hq in INFANTRY_OVERLAY else []):
        it = node(t, 'spawner_ext', 'spawn_items')[2]; x = [e for e in it if str(child(e[2], 'squad') and child(e[2], 'squad')[2]).split(':')[-1] == 'vplus141_jaeger_officer_squad_mp']
        if not x: continue
        it[:] = [e for e in it if id(e) not in {id(y) for y in x}]; c += len(x)
    assert c
    for t in [load(post)] + ([INFANTRY_OVERLAY[post][1]] if post in INFANTRY_OVERLAY else []):
        it = node(t, 'spawner_ext', 'spawn_items')[2]; ne = copy.deepcopy(it[0]); child(ne[2], 'squad')[2] = G + 'vplus141_jaeger_officer_squad_mp'; child(ne[2], 'ui_position')[2] = 32; it.append(ne)
    _, st = _sq_tab('vplus141_jaeger_officer_squad_mp'); rt = node(st, 'squad_requirement_ext', 'requirement_table')
    if not rt or not any(rgd.name(x[0]) == 'required_race' for x in rt[2]): _add_req(st, [_req_race('german')])
    r = _ebps_rel('rifle_command_mp'); k = 0   # the same for the USF: the Dodge WC51 was under the flag
    for t in [added[r][1] if r in added else load(r)] + ([INFANTRY_OVERLAY[r][1]] if r in INFANTRY_OVERLAY else []):
        it = [e for e in node(t, 'spawner_ext', 'spawn_items')[2] if e[1] in (100, 101) and child(e[2], 'ui_position')]; used = {child(e[2], 'ui_position')[2] for e in it if child(e[2], 'squad') and child(e[2], 'squad')[2]}
        for e in it:
            if child(e[2], 'ui_position')[2] == 34 and 'dodge_wc51_squad' in str(child(e[2], 'squad')[2]): assert 24 not in used; child(e[2], 'ui_position')[2] = 24; k += 1
    assert k
    print('places 1.7.3: jaeger officer in the infantry building,', c)
def marks_176():
    """vehicles take the list of models that has the game's own vehicle and, as one part more, its signs with fixed colours"""
    if not UNIFORMS: return
    A = {'german': 'ost', 'west_german': 'okw', 'aef': 'usf', 'soviet': 'sov', 'british': 'uk'}; no = ('ju_52_cargo_aircraft', 'p47_thunderbolt', 'hawker_typhoon', 'horsa_glider', 'il2m_sturmovik_aircraft'); W = {}; n = 0
    for rel in sorted({os.path.relpath(p, ATTR).replace('\\', '/') for p in glob.glob(os.path.join(ATTR, 'ebps', 'races', '**', '*.rgd'), recursive=True) if b'vehicles' in open(p, 'rb').read()} | {r for r in list(added) + list(changed) if r.startswith('ebps/races/')}):
        t = added[rel][1] if rel in added else load(rel); e = node(t, 'entity_blueprint_ext', 'animator'); m = e and re.match(r'(armies\\(\w+)\\vehicles\\([^\\]+))\\\3$', str(e[2]).replace('/', '\\').lower())
        if not m or m.group(3) in no: continue
        a = 'uk' if 'british' in os.path.basename(rel) and '/aef/' in rel and 'west' not in rel else A[rel.split('/')[2]]; k = 'vm_%s_%s' % (m.group(3).replace('-', '_'), a); W[k] = [m.group(2) + '/vehicles/' + m.group(3) + '/' + m.group(3), a]
        v = 'armies\\%s\\vehicles\\%s\\%s' % (UNIFORM_GUID, k, k); log['ai'].append([rel, 'animator (1.7.6)', e[2], v]); e[2] = v; n += 1
    json.dump(W, open('/tmp/wanted_marks.json', 'w')); print('signs with fixed colours 1.7.6: %d vehicles, %d models' % (n, len(W)))
# ---------------- 1.8.1 ----------------
TEAM_GUN_181 = re.compile(r'emplac|minichallenge|17_pounder|bofors|mortar_pit|flak_emplacment|halftrack')   # fixed guns and vehicles stay as they are
def camouflage_team_weapons_181():
    """A Camouflage button on every movable team weapon. The game draws a really hidden unit see-through, so 'camouflage_enable' is not used: the crew puts
    greenery of the base game around the gun and gets the use of it by other values. No weapon file, damage, suppression or MG accuracy is touched."""
    src = _ab_any('body_armor_prone_toggle_mp'); made = {}
    hull = rgd.load(os.path.join(VANILLA_ATTR, 'abilities/soviet/toggle_ability/kv1_hulldown_mp.rgd'))[1]; found = {}
    def look(tab):
        for e in tab:
            if e[1] in (100, 101): found.setdefault(rgd.name(e[0]), e); look(e[2])
    look(hull)
    radio = rgd.load(os.path.join(VANILLA_ATTR, 'abilities/west_german/modal_ability/commander_ability/radio_silence.rgd'))[1]; look(radio)
    look(rgd.load(os.path.join(VANILLA_ATTR, 'sbps/races/aef/team_weapons/m1_57mm_at_gun_squad/m1_57mm_at_gun_squad_mp.rgd'))[1])
    plants = {}
    for new, old in (('vplus181_fern', 'plants/fern_s_01_summer'), ('vplus181_branches', 'bushes/bush_s_01')):
        d_ = 'ebps/environment/art_nature/' + os.path.dirname(old) + '/'; t = _copy_file('ebps/environment/art_nature/' + old + '.rgd', d_ + new + '.rgd', True)
        for k in ('hit_object_ext', 'crushee_ext', 'obj_cover_ext', 'impass_ext', 'burn_ext', 'vaultable_ext'):   # no cover, stops no shot, blocks nobody
            e = child(t, k)
            if e: t.remove(e)
        child(node(t, 'entity_blueprint_ext')[2], 'always_revealed_in_fow')[2] = False; h = node(t, 'health_ext')[2]; child(h, 'is_invincible')[2] = True; child(h, 'delete_when_dead')[2] = True; plants[new] = G + new
    L = dict(on=_loc('Camouflage'), off=_loc('Remove Camouflage'),
             at=_loc('The crew covers the gun with branches after 5 seconds without moving: 35% harder to hit, enemies aim at other targets first, hidden on the enemy minimap, and the first shot is 35% more accurate. Moving ends it until the gun stands still again. No effect inside buildings.'),
             t=_loc('The crew covers the weapon with branches after 5 seconds without moving: 35% harder to hit, enemies aim at other targets first, and hidden on the enemy minimap. Moving ends it until the weapon stands still again. No effect inside buildings.'), x=_loc('The crew takes the branches away.'))
    val = lambda e, k, v: child(e[2], k).__setitem__(2, v)
    def variant(slot, at):
        if (slot, at) in made: return made[slot, at]
        n = 'vplus181_camouflage_%s%d_mp' % ('at_' if at else '', slot); t = _copy_file(src, os.path.dirname(src) + '/' + n + '.rgd', True); b = child(t, 'ability_bag')[2]; child(b, 'ui_position')[2] = slot; ui = child(b, 'ui_info')[2]; tip = L['at' if at else 't']
        for k, v in (('screen_name', L['on']), ('help_text', tip), ('screen_name_alternate', L['off']), ('help_text_alternate', L['x']), ('extra_text', tip)): e = child(ui, k); e[1] = 4; e[2] = v
        child(ui, 'hotkey_name')[2] = 'Y'; child(ui, 'icon_name')[2] = 'Icons_abilities_ability_soviet_at_ambush_tactics_on'; child(ui, 'icon_alternate_name')[2] = 'Icons_abilities_ability_soviet_at_ambush_tactics_off'
        req = node(b, 'action_list', 'start_self_actions', 'requirement_action'); acts = child(req[2], 'action_table'); mod = child(acts[2], 'apply_modifiers_action'); sign = child(acts[2], 'ui_unit_modifier_action')
        for k, v in (('screen_name', L['on']), ('help_text', tip)): e = child(sign[2], k); e[1] = 4; e[2] = v
        child(sign[2], 'icon_name')[2] = 'Icons_abilities_ability_soviet_at_ambush_tactics_on'
        ms = child(mod[2], 'modifiers'); f = lambda k: next(e for e in ms[2] if e[1] in (100, 101) and rgd.name(e[0]) == k)
        hit = f('received_accuracy_modifier'); val(hit, 'value', 0.65); aim = copy.deepcopy(f('accuracy_weapon_modifier')); val(aim, 'value', 1.35)
        last = copy.deepcopy(found['target_priority_squad_modifier']); val(last, 'value', -20.0); mm = copy.deepcopy(found['squad_invisible_on_mini_map_enabled']); val(mm, 'value', 1.0)
        ms[2][:] = [e for e in ms[2] if e[1] not in (100, 101)] + [hit, last, mm]
        # requirements: not moving, not in a building; the aim bonus also only while not in combat
        rt = child(req[2], 'requirement_table'); no = child(rt[2], 'required_not'); st = copy.deepcopy(next(e for e in node(no[2], 'requirement_table', 'required_any_in_list', 'requirements')[2] if rgd.name(e[0]) == 'required_in_state'))
        def state(**kw):
            s_ = copy.deepcopy(st)
            for k in ('suppressed', 'pinned'): val(s_, k, False)
            for k, v in kw.items(): val(s_, k, v)
            return s_
        def isnot(s_): x = copy.deepcopy(no); child(x[2], 'requirement_table')[2][:] = [s_]; return x
        calm = copy.deepcopy(req); child(calm[2], 'requirement_table')[2][:] = [isnot(state(in_combat_since=6.0))]
        cm = copy.deepcopy(mod); child(cm[2], 'modifiers')[2][:] = [aim]; child(calm[2], 'action_table')[2][:] = [cm]
        rt[2][:] = [state(not_moving=True), isnot(state(garrisoned=True))]
        if slot == 23: w_ = isnot(state(garrisoned=True)); val(w_, 'reason', 'usage_and_display'); child(b, 'requirements')[2].append(w_)
        put = []
        for pl, x, z in (('vplus181_fern', 0.7, 0.8), ('vplus181_branches', -0.8, 0.6)):
            sp = copy.deepcopy(found['spawn_entity']); val(sp, 'entity_blueprint', plants[pl]); o = child(sp[2], 'offset')
            for k, v in (('x', x), ('y', 0.0), ('z', z)): val(o, k, v)
            put.append(sp)
        around = copy.deepcopy(found['change_target_action']); val(around, 'change_target_type', 'entities'); child(around[2], 'actions')[2][:] = put
        wait = copy.deepcopy(found['delay']); val(wait, 'delay', 5.0); val(wait, 'delay_min', 0.0); child(wait[2], 'delayed_actions')[2][:] = [sign, mod, around] + ([calm] if at else [])
        acts[2][:] = [wait]; made[slot, at] = G + n; return made[slot, at]
    posc = {}
    def pos(name):
        if name not in posc:
            t = next((t for r_, (_, t) in added.items() if r_.startswith('abilities/') and os.path.basename(r_)[:-4] == name), None)
            if t is None:
                try: t = load(_ab_any(name))
                except SystemExit: t = None
            e = t and node(t, 'ability_bag', 'ui_position'); ic = t and node(t, 'ability_bag', 'ui_info', 'icon_name'); posc[name] = e[2] if e and ic and ic[2] else None
        return posc[name]
    def ent(n_):
        r = next((r for r in added if r.startswith('ebps/') and r.endswith('/' + n_ + '.rgd')), None)
        if r: return added[r][1]
        try: return load(_ebps_rel(n_))
        except (SystemExit, StopIteration, AssertionError, IndexError, TypeError): return None
    ids = lambda ab: [str(y[2]).split(':')[-1] for y in (ab or [0, 0, []])[2] if y[1] == 3 and y[2] and rgd.name(y[0]) != '$REF']
    done = []; full = []
    for rel, name, t in _squads_169():
        if not child(t, 'squad_team_weapon_ext') or TEAM_GUN_181.search(rel) or NOT_UNITS_152.search(name): continue
        ab = node(t, 'squad_ability_ext', 'abilities'); ul = node(t, 'squad_loadout_ext', 'unit_list')
        if not ab: full.append(name + ' (no list)'); continue
        ab[2][:] = [e for e in ab[2] if not (e[1] == 3 and str(e[2]).split(':')[-1] == 'at_gun_ambush_tactics')]   # the old one only had its half speed left
        es = [ent(x) for x in dict.fromkeys(str(child(e[2], 'type')[2]).split(':')[-1] for e in (ul[2] if ul else []) if e[1] in (100, 101) and child(e[2], 'type') and child(e[2], 'type')[2])]
        used = {pos(x) for x in ids(ab) + [y for x in es if x for y in ids(node(x, 'ability_ext', 'abilities'))]}
        q = next((q for q in (32, 34, 33, 31, 24, 23, 21, 22) if q not in used), None)
        if q is None and 'garrisoned_squad_facing_unset' in ids(ab): q = 23   # that button is only drawn inside buildings, this one only outside
        if q is None: full.append(name); continue
        at = bool(re.search(r'at_gun|raketen|recoilless|pak\d', name)); ab[2].append([H('ability'), 3, variant(q, at)]); done.append(name); log['ai'].append([rel, 'squad_ability_ext/abilities (1.8.1)', '', 'camouflage, place %d%s' % (q, ', aim bonus' if at else '')])
    print('camouflage 1.8.1: %d team weapons, no free place: %s' % (len(done), full)); print('   ', ' '.join(done))
# ---------------- 1.8.2: guns, vehicles and hand weapons with the models of Ironside (Edel) by Italicstorm ----------------
IRON_GUID = '7af1b8de406c4148acf2d83ba9781ffa'   # his model pack (Workshop 3861249410): linked as a dependency, no file of it is copied
IRON = os.environ.get('VPLUS_IRONSIDE', '/home/claude/iron/tun/attrib/attrib')   # read only for the measures that belong to his models (seats, muzzle, footprint)
IRON_RECORD = []; IRON_LATER = []   # model lists are written after the output folder has been made new
def _iron(name, folder='ebps'): return rgd.load(glob.glob(os.path.join(IRON, folder, '**', name + '.rgd'), recursive=True)[0])[1]
def _copy_182(src, new, _=True):
    """copy of a file as it stands now, also of a file that only V+ has"""
    if src in added: d_, t = added[src][0], copy.deepcopy(added[src][1]); _renum(t); child(t, 'pbgid')[2] = new_id(); added[new] = (d_, t); return t
    return _copy_file(src, new, True)
def _own(rel):
    """a file to change in place; a base-game file that was not in the pack gets action numbers of its own"""
    if rel in added: return added[rel][1]
    new = not _ours(rel); t = load(rel)
    if new: _renum(t)
    return t
def _rel_any(name, folder):
    r = next((r for r in added if r.startswith(folder + '/') and r.endswith('/' + name + '.rgd')), None)
    if r: return r
    for root in (ATTR, VANILLA_ATTR):
        h = glob.glob(os.path.join(root, folder, '**', glob.escape(name) + '.rgd'), recursive=True)
        if h: return os.path.relpath(h[0], root).replace('\\', '/')
    raise SystemExit('1.8.2: not found: %s/%s' % (folder, name))
def _swap(tab, m):
    """renames references: {old name without prefix: new name with prefix}"""
    n = 0
    for e in tab:
        if e[1] in (100, 101): n += _swap(e[2], m)
        elif e[1] == 3 and isinstance(e[2], str) and e[2].split(':')[-1] in m: e[2] = m[e[2].split(':')[-1]]; n += 1
    return n
def _put_abp(*a): IRON_LATER.append(lambda: _put_abp_now(*a))
def _put_abp_now(rel, lines, width=None):
    s = 'model =\r\n{\r\n' + ''.join('\t"%s",\r\n' % x.replace('\\', '\\\\') for x in lines) + '}\r\n'
    if width:
        w, l, wheels, travel = width
        s += '\r\nsimvis_attributes =\r\n{\r\n' + ''.join('\t%s = %s,\r\n' % kv for kv in (('vehicle_physics', 1), ('vehicle_width', w), ('vehicle_length', l), ('vehicle_nr_wheels', wheels), ('vehicle_spring_constant', 0.4), ('vehicle_damper_constant', 0.2),
             ('vehicle_wheel_travel', travel), ('vehicle_acceleration_factor', 0.1), ('vehicle_gravity', 1), ('vehicle_render_offset', 0), ('vehicle_debug_render', 0), ('vehicle_smoothness', 3), ('vehicle_render_offsetX', 0), ('vehicle_render_offsetY', 0), ('vehicle_render_offsetZ', 0))) + '}\r\n'
    o = os.path.join(MOD, 'data', 'art', 'armies', rel); os.makedirs(os.path.dirname(o), exist_ok=True); open(o, 'wb').write(s.encode('latin1'))
def _iron_model(name, extra=(), width=None):
    """own model list for one of his guns or vehicles; returns the animator name"""
    U = '..\\..\\..\\%s\\' % IRON_GUID; _put_abp('soviet/soldiers/at_gun/vplus182_%s.abp' % name, [U + name + '\\' + name] + [(U + x + '\\' + x) if '\\' not in x else x for x in extra], width)
    return 'armies\\soviet\\soldiers\\at_gun\\vplus182_' + name
def _iron_trees():
    """copies of the two shared motion lists for the crews and men who use his weapons; the shared ones stay as they are"""
    d = os.path.join('data', 'art', 'armies', 'common'); U = '..\\\\%s\\\\' % IRON_GUID
    M = (('weapons\\\\heavy_machine_guns_sync\\\\heavy_machine_guns_sync', ('ed_hmg_sync_rig', 'ed_hmg_carried')), ('weapons\\\\mortar_sync\\\\mortar_sync', ('ed_mortar_sync_rig', 'ed_mortar_carried')), ('..\\\\soviet\\\\weapons\\\\mortar_82mm_pm41_sync\\\\mortar_82mm_pm41_sync', ('sov_pm41_carried',)),
         ('..\\\\aef\\\\weapons\\\\rifle_m1918a2_browning\\\\rifle_m1918a2_browning', ('lmg_rpd',)), ('..\\\\german\\\\weapons\\\\flamethrower\\\\flamethrower', ('flame_fmw',)), ('..\\\\soviet\\\\weapons\\\\flamethrower_roks3\\\\flamethrower_roks3', ('flame_lifebuoy',)))
    for f in ('newmotiontree', 'completemotiontree'):
        s = open(os.path.join(MOD, d, f + '.abp'), 'rb').read().decode('latin1')
        for a, b in M: x = '"%s"' % a; assert s.count(x) == 1, (f, a, s.count(x)); s = s.replace(x, ',\r\n\t'.join('"%s%s\\\\%s"' % (U, k, k) for k in b))
        open(os.path.join(MOD, d, 'vplus182_' + f + '.abp'), 'wb').write(s.encode('latin1'))
def _iron_men(rel, new, swap=()): IRON_LATER.append(lambda: _iron_men_now(rel, new, swap)); return 'armies\\' + os.path.dirname(rel).replace('/', '\\') + '\\' + new
def _iron_men_now(rel, new, swap):
    """the soldier's own model list with the motion list from above; only model lists change, not the man"""
    f = os.path.join(MOD, 'data', 'art', 'armies', rel + '.abp'); f = f if os.path.exists(f) else os.path.join(SRC, 'data', 'art', 'armies', rel + '.abp')
    s = open(f, 'rb').read().decode('latin1'); k = 0
    for t in ('newmotiontree', 'completemotiontree'): s, n = re.subn(r'(?i)(\\\\)' + t + r'\.abp', lambda m: m.group(1) + 'vplus182_' + t + '.abp', s); k += n
    assert k == 1, (rel, k)
    for a, b in swap: assert s.count(a) == 1, (rel, a, s.count(a)); s = s.replace(a, b)
    o = os.path.join(MOD, 'data', 'art', 'armies', os.path.dirname(rel), new + '.abp'); os.makedirs(os.path.dirname(o), exist_ok=True); open(o, 'wb').write(s.encode('latin1'))
    return 'armies\\' + os.path.dirname(rel).replace('/', '\\') + '\\' + new
def _look(t, anim): node(t, 'entity_blueprint_ext', 'animator')[2] = anim
def _anim_of(w, src):
    a, b = node(w, 'weapon_bag', 'anim_table'), node(src, 'weapon_bag', 'anim_table'); a[2] = copy.deepcopy(b[2])
def _gun_weapon(src, new, anim=None, damage=None, edit=None):
    """copy of a V+ weapon that moves his model; everything else stays the V+ weapon"""
    r = _rel_any(src, 'weapon'); w = _copy_182(r, os.path.dirname(r) + '/' + new + '.rgd', True); b = child(w, 'weapon_bag')[2]
    if anim is not None: _anim_of(w, anim)
    if damage: d = child(b, 'damage')[2]; child(d, 'min')[2], child(d, 'max')[2] = damage
    if edit: edit(b)
    return G + new
def _shells(ent, weapons):
    """weapons: {old: new}. The buttons that change the shell name their weapons, so the copy gets buttons of its own."""
    m = dict(weapons); ab = node(ent, 'ability_ext', 'abilities'); _swap(child(ent, 'combat_ext')[2], m); k = 0
    for e in ab[2]:
        if e[1] != 3 or not str(e[2]).endswith('_switch'): continue
        n = e[2].split(':')[-1]; r = _rel_any(n, 'abilities'); t = _copy_182(r, os.path.dirname(r) + '/%s_%s.rgd' % ('_'.join(list(weapons.values())[0].split(':')[-1].split('_')[:2]), n), True)
        q = _swap(t, m); assert q, n; e[2] = G + os.path.basename(next(x for x in added if added[x][1] is t))[:-4]; k += 1
    return k
def _seats(ent, iron, keep_attach=False):
    """places of the crew, muzzle and footprint belong to the model, so they come with it"""
    a, b = child(ent, 'team_weapon_ext'), child(iron, 'team_weapon_ext')
    if a and b:
        for k in ('role_list', 'role_state_name', 'attach_state_name', 'sync_target_name', 'weapon_usage_state_name', 'ownership_state_name', 'team_weapon_type'):
            x, y = child(a[2], k), child(b[2], k)
            if x and y: x[1] = y[1]; x[2] = copy.deepcopy(y[2]); _renum(x[2]) if isinstance(x[2], list) else None
            elif y: a[2].append(copy.deepcopy(y))
    for k in ('marker_ext', 'impass_ext', 'hit_object_ext', 'obj_cover_ext'):
        x, y = child(ent, k), child(iron, k)
        if x and y and (k != 'marker_ext' or len((child(y[2], 'Markers') or [0, 0, []])[2]) > 3): x[1] = y[1]; x[2] = copy.deepcopy(y[2]); _renum(x[2])   # two of his mortars list no places: those of V+ stay (same seats)
def _captured_as(ent, squad):
    n = 0
    for _, inf in _races(ent, 'recrewable_ext'):
        e = child(inf, 'capture_squad_blueprint')
        if e: e[1] = 3; e[2] = squad; n += 1
    return n
def _cost(ent, seconds=None, **kw):
    c = node(ent, 'cost_ext', 'time_cost')
    if seconds: child(c[2], 'time_seconds')[2] = float(seconds)
    for k, v in kw.items(): child(child(c[2], 'cost')[2], k)[2] = float(v)
def _unit(sq_src, sq_new, ent_src, ent_new, title, text, crew=None):
    """copy of a V+ unit: squad and entity. crew: replaces the men (list of (name, number) taken from V+ squads)."""
    er = _bld(ent_src); ent = _copy_182(er, os.path.dirname(er) + '/' + ent_new + '.rgd', True)
    sr, st0 = _sq_tab(sq_src); st = _copy_182(sr, os.path.dirname(sr) + '/' + sq_new + '.rgd', True); ul = _type_list(st); gun = [e for e in ul if e[1] in (100, 101) and child(e[2], 'type')[2].split(':')[-1] == ent_src]
    assert len(gun) == 1, (sq_src, ent_src, len(gun)); child(gun[0][2], 'type')[2] = G + ent_new
    if crew:
        man = copy.deepcopy(next(e for e in ul if e is not gun[0] and e[1] in (100, 101))); out = []
        for n, k in crew:
            e = copy.deepcopy(man); child(e[2], 'type')[2] = n; child(e[2], 'num')[2] = float(k); out.append(e)
        i0 = next(i for i, e in enumerate(ul) if e is gun[0]); ul[:] = [e for e in ul if e[1] not in (100, 101)] + ([gun[0]] + out if i0 == 0 else out + [gun[0]])
    T, X = _loc(title), _loc(text); _set_text(st, X, T); u = child(ent, 'ui_ext')
    for k, v in (('screen_name', T), ('help_text', X)):
        e = child(u[2], k)
        if e: e[1] = 4; e[2] = v
    c = child(ent, 'construction_ext')
    if c and child(c[2], 'on_construction_squad') and child(c[2], 'on_construction_squad')[2]: child(c[2], 'on_construction_squad')[2] = G + sq_new
    if not _captured_as(ent, G + sq_new): print('   1.8.2: nobody can recrew', ent_new)
    log['ai'].append([sr, 'new unit (1.8.2), Ironside model', sq_src, sq_new]); return ent, st
def _menu_add(squad, slot, ent, menu='advanced'):
    r, t = _sq_tab(squad); gr = next(g_ for g_ in node(t, 'squad_engineer_ext', 'construction_groups')[2] if child(g_[2], 'construction_menu')[2] == menu); its = child(gr[2], 'construction_items')[2]
    used = {int(child(e[2], 'ui_position')[2]) for e in its if e[1] in (100, 101)}; assert slot not in used, (squad, slot, used)
    e = copy.deepcopy(next(e for e in its if e[1] in (100, 101))); child(e[2], 'ebp')[2] = G + ent; child(e[2], 'ui_position')[2] = slot; its.append(e); log['ai'].append([r, 'build menu (1.8.2)', '', '%d %s' % (slot, ent)])
def _crew_seats(ent, iron):
    """visible crew of a vehicle: the seats of his model with the V+ men of each army"""
    old = {race: inf for race, inf in _races(ent, 'crew_ext')}; x = child(ent, 'crew_ext'); men = {}
    for race, inf in old.items(): men[race] = [(child(r[2], 'animator_bp')[2], (child(r[2], 'animator_bp_female') or [0, 0, ''])[2]) for r in child(inf, 'role_list')[2] if r[1] in (100, 101)]
    nx = copy.deepcopy(child(iron, 'crew_ext')); _renum(nx[2]); x[1] = nx[1]; x[2] = nx[2]; n = 0
    for race, inf in _races(ent, 'crew_ext'):
        L = men.get(race) or men.get('west_german' if race == 'german' else 'german' if race == 'west_german' else '') or next(iter(men.values())); i = 0
        for r in (child(inf, 'role_list') or [0, 0, []])[2]:
            if r[1] not in (100, 101): continue
            a, f = L[i % len(L)]; i += 1; child(r[2], 'animator_bp')[2] = a; y = child(r[2], 'animator_bp_female'); n += 1
            if y: y[2] = a
    return n
def ironside_182():
    iw = lambda n: _iron(n, 'weapon'); st = lambda b: _req_structure(b); R_ = IRON_RECORD; IRON_LATER.append(_iron_trees)
    def reqs(ent, L): child(child(ent, 'requirement_ext')[2], 'requirement_table')[2] = list(L)
    # ---- 1. new look for units that V+ has (values stay) ----
    both = lambda n: [_own(r) for r in dict.fromkeys([x for x in list(added) + [os.path.relpath(h, ATTR).replace('\\', '/') for h in glob.glob(os.path.join(ATTR, 'ebps', '**', n + '.rgd'), recursive=True)] + list(changed) if x.startswith('ebps/') and x.endswith('/' + n + '.rgd') and _ours(x)])]   # the pack has these under two folders
    am = _iron_model('sov_pm41', ['sov_pm41_rig'])
    for t in both('pm41_82mm_mortar_mp'): _look(t, am); _seats(t, _iron('pm41_82mm_mortar_mp'))
    R_.append(('sov_pm41', '82 mm PM-41 mortar', 'look'))
    t2 = _copy_182(_bld('m2_60mm_mortar_mp'), 'ebps/races/british/team_weapons/vplus182_2_inch_mortar_mp.rgd', True)
    am = _iron_model('us_m2_60mm', ['ed_mortar_rig'])
    for t in both('m2_60mm_mortar_mp'): _look(t, am); _seats(t, _iron('m2_60mm_mortar_mp'))
    w = _own(_rel_any('m2_60mm_mortar_mp', 'weapon')); node(w, 'weapon_bag', 'anim_table', 'visibility_name')[2] = 'm2_60mm_visible'; R_.append(('us_m2_60mm', '60 mm M2 mortar', 'look'))
    _look(t2, _iron_model('br_2in', ['ed_mortar_rig'])); _seats(t2, _iron('2_inch_mortar_new_mp')); w2 = _gun_weapon('m2_60mm_mortar_mp', 'vplus182_2_inch_mortar_mp', iw('2_inch_mortar_new_mp')); _swap(child(t2, 'combat_ext')[2], {'m2_60mm_mortar_mp': w2}); R_.append(('br_2in', '2-inch mortar', 'look'))
    r, s = _sq_tab('brit_2_inch_mortar_team_mp'); assert _swap(_type_list(s), {'m2_60mm_mortar_mp': G + 'vplus182_2_inch_mortar_mp'}) == 1; _captured_as(t2, G + 'brit_2_inch_mortar_team_mp')
    mr = _bld('british_machine_gun_mp'); t = _copy_182(mr, 'ebps/races/aef/team_weapons/vplus182_m1919a4_hmg_mp.rgd', True); _look(t, _iron_model('us_m1919a4', ['us_browning_hmg_rig'])); _seats(t, _iron('m1919a4_hmg_mp'))
    ia = iw('lmg_m1919a4_crew_mp'); m = {'vickers_hmg_mp': _gun_weapon('vickers_hmg_mp', 'vplus182_m1919a4_mp', ia), 'vickers_hmg_api_mp': _gun_weapon('vickers_hmg_api_mp', 'vplus182_m1919a4_api_mp', ia)}; assert _swap(child(t, 'combat_ext')[2], m) == 2
    r, s = _sq_tab('m1919a4_hmg_squad_mp'); assert _swap(_type_list(s), {'british_machine_gun_mp': G + 'vplus182_m1919a4_hmg_mp'}) == 1; _captured_as(t, (G if r in added or r in changed and not os.path.exists(os.path.join(VANILLA_ATTR, r)) else '') + 'm1919a4_hmg_squad_mp'); R_.append(('us_m1919a4', 'M1919A4 machine gun', 'look'))
    # crews that carry and serve them
    for man, rel, new, sw in (('mortar_weapon_crew_mp', 'soviet/soldiers/mortar/mortar', 'vplus182_mortar', [('"..\\\\..\\\\weapons\\\\mortar_82mm_pm41_sync\\\\mortar_82mm_pm41_sync",', '')]), ('mortar_team_weapon_crew_mp', 'aef/soldiers/mortar_crew/mortar_crew', 'vplus182_mortar_crew', ()), ('m1919a4_team_weapon_crew_mp', 'aef/soldiers/mg_crew/mg_crew', 'vplus182_mg_crew', ())):
        _look(_own(_bld(man)), _iron_men(rel, new, sw))
    tr = _bld('tommy_mp'); t = _copy_182(tr, os.path.dirname(tr) + '/vplus182_2_inch_crew_mp.rgd', True); _look(t, _iron_men('british/soldiers/tommy/tommy', 'vplus182_tommy')); assert _swap(_type_list(_sq_tab('brit_2_inch_mortar_team_mp')[1]), {'tommy_mp': G + 'vplus182_2_inch_crew_mp'}) >= 1
    # ---- 2. GMC truck for the US and British armies ----
    cm = _iron_model('us_cckw', ['..\\..\\..\\common\\vehicles\\driver\\driver'], (2.5, 5.95, 3, 0.34)); ic = _iron('cckw_transport_mp')
    for sq, sn, en, nn, ti, tx in (('zis_6_transport_truck_mp', 'vplus182_gmc_transport_squad_mp', 'zis_6_transport_mp', 'vplus182_gmc_transport_mp', 'GMC Transport Truck', 'Unarmed 2.5-ton truck. Carries infantry quickly between sectors.'), ('vplus141_zis_6_supply_truck_mp', 'vplus182_gmc_supply_squad_mp', 'zis_6_supply_truck_mp', 'vplus182_gmc_supply_mp', 'GMC Supply Truck', 'Unarmed 2.5-ton truck that supplies the units around it.')):
        t, s = _unit(sq, sn, en, nn, ti, tx); _look(t, cm)
        for k in ('marker_ext', 'hit_object_ext'):
            x, y = child(t, k), child(ic, k)
            if x and y: x[1] = y[1]; x[2] = copy.deepcopy(y[2]); _renum(x[2])
        for b in ('rifle_command_mp', 'british_hq_truck_mp'):
            e = _spawn_entry(_bld(b), sq); assert e, (b, sq); child(e[2], 'squad')[2] = G + sn; log['ai'].append([_bld(b), 'spawn_items (1.8.2)', sq, sn])
    R_.append(('us_cckw', 'GMC CCKW truck (US, British)', 'look'))
    # ---- 3. new heavy guns, built by the engineers like the ML-20 and the Pak 43 ----
    T = dict(sov='weapon_support_center_mp', aef='company_weapons_pool_mp', brit='british_building_1_mp', ger='dolch_aktionen_mp')
    HOW = (('us_155mm_m114', 'm1_155mm_howitzer_mp', 'vplus182_m114', 'M114 155mm Howitzer', 'Heavy field howitzer with a crew of four. Fires long-range barrages on order. It cannot be moved once built.', 'howitzer_team_weapon_crew_mp', 'aef', 'vplus141_assault_engineer_squad_mp', 24),
           ('br_55in_mk3', 'bl_5_inch_mk_3_artillery_mp', 'vplus182_bl_55', 'BL 5.5-Inch Medium Gun', 'Heavy field gun with a crew of four. Fires long-range barrages on order. It cannot be moved once built.', 'british_25lb_howitzer_gun_crew_mp', 'brit', 'sapper_squad_demolition_mp', 23))
    for mdl, ie, n, ti, tx, man, arm, eng, slot in HOW:
        t, s = _unit('m1937_152mm_ml_20_artillery_mp', n + '_squad_mp', 'm1937_152mm_ml_20_artillery_mp', n + '_mp', ti, tx, [(man, 4)]); _look(t, _iron_model(mdl, (), (3.6, 5.0, 3, 0.22))); _seats(t, _iron(ie)); reqs(t, [_req_phase(2), st(T[arm])]); _menu_add(eng, slot, n + '_mp'); R_.append((mdl, ti, 'new unit'))
    for pre, sq, eng in (('', 'howitzer_105mm_le_fh18_artillery_mp', 'pioneer_squad_mp'), ('vplus150_okw_', 'vplus149_okw_howitzer_105mm_le_fh18_artillery_mp', 'vplus150_okw_pioneer_squad_mp')):
        n = 'vplus182_%ssfh18' % ('okw_' if pre else ''); t, s = _unit(sq, n + '_squad_mp', pre + 'howitzer_105mm_le_fh18_mp', n + '_mp', 'sFH 18 150mm Howitzer', 'Heavy field howitzer with a crew of four. Fires long-range barrages on order. It cannot be moved once built.')
        ml = _tab(_bld('m1937_152mm_ml_20_artillery_mp'))   # weapons and barrages of the V+ 152 mm class
        for k in ('combat_ext', 'ability_ext'): x, y = child(t, k), child(ml, k); x[1] = y[1]; x[2] = copy.deepcopy(y[2]); _renum(x[2])
        _cost(t, 240); _look(t, _iron_model('de_sfh18', (), (3.6, 5.2, 3, 0.22))); _seats(t, _iron('schwere_150mm_sfh_18_artillery_ss_mp')); _menu_add(eng, 24, n + '_mp')
    R_.append(('de_sfh18', 'sFH 18 (Ostheer, OKW)', 'new unit'))
    pk = ('pak43_88mm_atg_mp', 'pak43_88mm_atg_he_mp', 'pak43_88mm_atg_apcr_mp')
    # BS-3: the Pak 43 of V+ with 100 mm damage (V+ anti-tank rule: calibre 1x-2x, the 88 mm Pak 43 1.5x)
    t, s = _unit('pak43_88mm_at_gun_squad_mp', 'vplus182_bs3_squad_mp', 'pak43_88mm_at_gun_mp', 'vplus182_bs3_mp', 'BS-3 100mm Anti-Tank Gun', 'Heavy anti-tank gun with a crew of four. Reaches very far and gets through every tank. It cannot be moved once built.', [('howitzer_crew_soviet_mp', 4)])
    a = iw('bs3_100mm_atg_mp'); m = {pk[0]: _gun_weapon(pk[0], 'vplus182_bs3_ap_mp', a, (150.0, 300.0)), pk[1]: _gun_weapon(pk[1], 'vplus182_bs3_he_mp', a), pk[2]: _gun_weapon(pk[2], 'vplus182_bs3_apcr_mp', a)}; _shells(t, m)
    _look(t, _iron_model('sov_bs3', (), (2.3, 4.2, 3, 0.22))); _seats(t, _iron('m1944_100mm_bs-3_at_gun_mp')); reqs(t, [_req_phase(3), st(T['sov'])]); _cost(t, munition=100); _menu_add('assault_engineer_section_mp', 31, 'vplus182_bs3_mp'); R_.append(('sov_bs3', 'BS-3 100mm', 'new unit'))
    # Flak 88: all-round fire, the 88 mm L/56 of the Tiger, Pak 43 range
    fw = iw('flak_36_88mm_atg'); tg = load(_rel_any('tiger_kwk36_88mm_mp', 'weapon')); dm = node(tg, 'weapon_bag', 'damage'); dm = (child(dm[2], 'min')[2], child(dm[2], 'max')[2])
    def turn(b):
        x, y = child(b, 'tracking'), node(fw, 'weapon_bag', 'tracking'); x[2] = copy.deepcopy(y[2]); _renum(x[2]); child(child(x[2], 'normal')[2], 'max_down')[2] = -10.0
    def quick(b): turn(b); d = child(child(b, 'reload')[2], 'duration')[2]; child(d, 'min')[2] = 7.0; child(d, 'max')[2] = 8.0
    m = {pk[0]: _gun_weapon(pk[0], 'vplus182_flak88_ap_mp', fw, dm, quick), pk[1]: _gun_weapon(pk[1], 'vplus182_flak88_he_mp', fw, None, quick), pk[2]: _gun_weapon(pk[2], 'vplus182_flak88_apcr_mp', fw, None, quick)}; fa = _iron_model('flak_88').replace('soviet', 'soviet')
    for pre, sq, eng in (('', 'pak43_88mm_at_gun_squad_mp', 'pioneer_squad_mp'), ('vplus150_okw_', 'vplus149_okw_pak43_88mm_at_gun_squad_mp', 'vplus150_okw_pioneer_squad_mp')):
        n = 'vplus182_%sflak88' % ('okw_' if pre else ''); t, s = _unit(sq, n + '_squad_mp', pre + 'pak43_88mm_at_gun_mp', n + '_mp', 'Flak 36 88mm', 'The 88 on its cross mount. Turns all the way round and fires faster than the Pak 43, but its shell does less damage. It cannot be moved once built.')
        _shells(t, m); _look(t, fa); _seats(t, _iron('flak_88_gun')); mv = child(t, 'moving_ext'); t.remove(mv); _menu_add(eng, 23, n + '_mp')
        for x in node(t, 'combat_ext', 'hardpoints')[2]:
            for wt in (child(x[2], 'weapon_table')[2] if x[1] in (100, 101) else []):
                if wt[1] in (100, 101): o = child(wt[2], 'origin')[2]; [child(o, k).__setitem__(2, v) for k, v in (('x', 0.0), ('y', 1.6)) if child(o, k)]
    R_.append(('flak_88', 'Flak 36 88mm (Ostheer, OKW)', 'new unit'))
    # ---- 4. 17-pounder that can be moved, next to the pit ----
    t, s = _unit('brit_6_pounder_at_gun_squad_mp', 'vplus182_17_pounder_squad_mp', 'brit_6_pounder_at_gun_mp', 'vplus182_17_pounder_mp', '17-Pounder Anti-Tank Gun', 'Heavy anti-tank gun that its crew can push. Slower than the 6-pounder, but it hits much harder.', [('british_6lb_at_gun_crew_mp', 4)])
    a = iw('brit_17_pounder_at_gun_mobile'); six = _tab(_rel_any('brit_6_pounder_at_gun_mp', 'weapon'))
    def towed(b):
        for k in ('tracking', 'range'): x, y = child(b, k), node(six, 'weapon_bag', k); x[2] = copy.deepcopy(y[2]); _renum(x[2])
    P17 = [('17_pounder_atg_mp', 'vplus182_17pdr_ap_mp'), ('17_pounder_atg_he_mp', 'vplus182_17pdr_he_mp'), ('17_pounder_atg_apds_mp', 'vplus182_17pdr_apds_mp')]; m = {o: _gun_weapon(o, n, a, None, towed) for o, n in P17}
    _swap(child(t, 'combat_ext')[2], {'brit_6_pounder_at_gun_mp': m[P17[0][0]], 'brit_6_pounder_at_gun_he_mp': m[P17[1][0]], 'brit_6_pounder_at_gun_apcr_mp': m[P17[2][0]]})
    ab = node(t, 'ability_ext', 'abilities'); pit = [e[2] for e in node(_tab(_bld('brit_17_pounder_gun_mp')), 'ability_ext', 'abilities')[2] if str(e[2]).endswith('_switch')]; assert len(pit) == 2, pit
    tm = next(e for e in ab[2] if str(e[2]).endswith('_switch')); ab[2][:] = [e for e in ab[2] if not str(e[2]).endswith('_switch')] + [[tm[0], 3, p] for p in pit]; _shells(t, m)
    _look(t, _iron_model('br_17_pdr', (), (2.2, 4.4, 3, 0.22))); _seats(t, _iron('brit_17_pounder_at_gun_mp')); child(child(t, 'moving_ext')[2], 'speed_max')[2] = 1.5; _cost(t, 30, munition=75); _add_req(s, [_req_phase(3)]); _spawn_set(_bld('british_building_1_mp'), {'vplus182_17_pounder_squad_mp': 32}); R_.append(('br_17_pdr', '17-Pounder (movable)', 'new unit'))
    # ---- 5. SU-100 and Black Prince ----
    spot = ['..\\..\\..\\common\\vehicles\\turret_spotter\\turret_spotter', '..\\..\\..\\common\\props\\binoculars\\binoculars']
    t, s = _unit('su-85_mp', 'vplus182_su100_squad_mp', 'su_85_mp', 'vplus182_su100_mp', 'SU-100 Tank Destroyer', 'Turretless tank destroyer with the 100mm gun. Hits harder than the SU-85 but reloads slower and costs more.')
    a = iw('su100_d10s_100mm_mp')
    def slow(b): d = child(child(b, 'reload')[2], 'duration')[2]; child(d, 'min')[2] = 9.0; child(d, 'max')[2] = 10.0
    S85 = [('su85_d5t_85mm__mp', 'ap', (100.0, 200.0)), ('su85_d5t_85mm_he_mp', 'he', None), ('su85_d5t_85mm_apcr_mp', 'apcr', None)]; _shells(t, {o: _gun_weapon(o, 'vplus182_su100_%s_mp' % k, a, d, slow) for o, k, d in S85})
    _look(t, _iron_model('sov_su100', spot, (3.2, 3.6, 3, 0.28))); _crew_seats(t, _iron('su_100_mp')); _cost(t, 60, manpower=450, munition=100, fuel=120); _spawn_set(_bld('tank_depot_mp'), {'vplus182_su100_squad_mp': 33}); R_.append(('sov_su100', 'SU-100', 'new unit'))
    ib = next(rgd.load(f)[1] for f in glob.glob(os.path.join(IRON, 'ebps', '**', 'hawker_typhoon_250kg_bomb.rgd'), recursive=True))
    t, s = _unit('churchill_default_squad_mp', 'vplus182_black_prince_squad_mp', 'churchill_default_mp', 'vplus182_black_prince_mp', 'Black Prince Infantry Tank', 'A widened Churchill with the 17-pounder. Very strong armour and a tank-killing gun, but the slowest tank of the army.')
    fly = {'mp': 'sherman_firefly_76mm_mp', 'he_mp': 'sherman_firefly_76mm_he_mp', 'apcr_mp': 'sherman_firefly_76mm_apds_mp'}
    def as17(k):
        y = child(_tab(_rel_any(fly[k], 'weapon')), 'weapon_bag')[2]
        def f(b):
            for p in ('damage', 'penetration', 'deflection', 'area_effect', 'reload'):
                x, z = child(b, p), child(y, p)
                if x and z: x[2] = copy.deepcopy(z[2]); _renum(x[2])
        return f
    m = {'churchill_mk7_75mm_' + k: _gun_weapon('churchill_mk7_75mm_' + k, 'vplus182_bprince_' + k, None, None, as17(k)) for k in fly}
    ab = node(t, 'ability_ext', 'abilities'); ab[2][:] = [e for e in ab[2] if not str(e[2]).endswith('churchill_wp_switch')]   # the 17-pounder had no phosphorus shell
    wt = child(next(x for x in node(t, 'combat_ext', 'hardpoints')[2] if x[1] in (100, 101))[2], 'weapon_table')[2]; wt[:] = [e for e in wt if e[1] not in (100, 101) or 'wp_mp' not in str(child(e[2], 'weapon')[2])]; _shells(t, m)
    _look(t, _iron_model('br_blackprince', spot, (3.6, 5.0, 4, 0.2))); _crew_seats(t, ib); sp = child(child(t, 'moving_ext')[2], 'speed_max'); sp[2] = round(sp[2] * 0.85, 3); _cost(t, 130, manpower=700, fuel=230); _spawn_set(_bld('british_building_2_mp'), {'vplus182_black_prince_squad_mp': 11}); R_.append(('br_blackprince', 'Black Prince', 'new unit'))
    # ---- 6. hand weapons: values of the V+ weapon they are copied from ----
    def hand(src, new, **kw):
        def f(b):
            a = child(b, 'anim_table')[2]
            for k, v in kw.items(): e = child(a, k) or child(b, k); e[1] = 3; e[2] = v
        return _gun_weapon(src, new, None, None, f)
    def item(src, new, w, upg, icon=None):
        r = _rel_any(src, 'slot_item'); t = _copy_182(r, os.path.dirname(r) + '/' + new + '.rgd', True); b = child(t, 'slot_item_bag')[2]; old = child(child(b, 'weapon')[2], 'weapon')[2].split(':')[-1]; _swap(b, {old: w})
        od = child(b, 'on_drop_actions'); L = [e for e in od[2] if rgd.name(e[0]) == 'upgrade_remove']; child(L[0][2], 'upgrade')[2] = G + upg; od[2][:] = [e for e in od[2] if e not in L[1:]]; return G + new
    def upgrade(src, new, it, title, text, pos, cost):
        r = _rel_any(src, 'upgrade'); t = _copy_182(r, os.path.dirname(r) + '/' + new + '.rgd', True); b = child(t, 'upgrade_bag')[2]; ui = child(b, 'ui_info')[2]; T, X = _loc(title), _loc(text)
        for k, v in (('screen_name', T), ('help_text', X), ('extra_text', X)): e = child(ui, k); e[1] = 4; e[2] = v
        e = child(ui, 'screen_name_short')
        if e and e[2]: e[1] = 4; e[2] = T
        acts = child(b, 'actions')[2]; child(next(e for e in acts if rgd.name(e[0]) == 'slot_item_add')[2], 'slot_item')[2] = it; child(b, 'ui_position')[2] = pos; child(node(b, 'time_cost', 'cost')[2], 'munition')[2] = float(cost); return t
    base_not = copy.deepcopy(node(_tab(_rel_any('bar_package_mp', 'upgrade')), 'upgrade_bag', 'requirements', 'required_not'))
    def forbid(t, names):
        """one special weapon per squad"""
        L = child(child(t, 'upgrade_bag')[2], 'requirements'); no = child(L[2], 'required_not')
        if not no or not child(no[2], 'requirement_table') or not all(rgd.name(e[0]) == 'required_squad_upgrade' for e in child(no[2], 'requirement_table')[2]): no = copy.deepcopy(base_not); child(no[2], 'requirement_table')[2][:] = []; L[2].append(no)
        for n in names: e = copy.deepcopy(child(base_not[2], 'requirement_table')[2][0]); child(e[2], 'upgrade_name')[2] = n; child(no[2], 'requirement_table')[2].append(e)
    def give(squads, new, rivals):
        for q in squads:
            r, s = _sq_tab(q); u = node(s, 'squad_upgrade_ext', 'upgrades')
            if not u: raise SystemExit('1.8.2: no upgrade list: ' + q)
            have = [e[2] for e in u[2] if e[1] == 3]; u[2].append([H('upgrade'), 3, G + new]); log['ai'].append([r, 'upgrades (1.8.2)', '', new])
        ref = [e for e in dict.fromkeys(e2[2] for q in squads for e2 in node(_sq_tab(q)[1], 'squad_upgrade_ext', 'upgrades')[2] if e2[1] == 3) if e.split(':')[-1] in rivals]
        forbid(_tab(_rel_any(new, 'upgrade')), ref)
        for n in rivals: forbid(_own(_rel_any(n, 'upgrade')), [G + new])
        print('   ', new, squads, 'not together with', ref)
    w = hand('pioneer_flamethrower_mp', 'vplus182_flammenwerfer_41_mp', variety_name='flame_fmw41'); it = item('pioneer_flamethrower_mp', 'vplus182_flammenwerfer_41_mp', w, 'vplus182_flammenwerfer_41_mp')
    t = upgrade('pioneer_flamethrower_mp', 'vplus182_flammenwerfer_41_mp', it, 'Flammenwerfer 41', 'One man of the squad gets the Flammenwerfer 41. It burns infantry in cover and in buildings at short range.', 1, 20)
    give(['pioneer_squad_mp', 'vplus150_okw_pioneer_squad_mp'], 'vplus182_flammenwerfer_41_mp', ['minesweeper_upgrade_mp']); R_.append(('flame_fmw', 'Flammenwerfer 41 (Pioneers, both German armies)', 'hand weapon'))
    w = hand('guard_troop_dp-28_light_machine_gun_mp', 'vplus182_rpd_mp', variety_name='lmg_rpd', visibility_name='rifle_bar_visible', state_name='rifle_State', fx_action_target_name='rifle_bar_target'); it = item('dp-28_light_machine_gun_package_mp', 'vplus182_rpd_mp', w, 'vplus182_rpd_mp')
    t = upgrade('guard_dp-28_lmg_package_mp', 'vplus182_rpd_mp', it, 'RPD Light Machine Gun', 'One man of the squad gets an RPD instead of a DP-28. Same strength, other gun.', 3, 15); _swap(t, {'guard_troop_dp-28_light_machine_gun_mp': w})
    give(['guards_troops_mp', 'vplus141_guards_troops_mp'], 'vplus182_rpd_mp', ['guard_dp-28_lmg_package_mp', 'guard_dp-28_lmg_package_1_mp', 'guard_ptrs_package_1_mp', 'guard_ptrs_package_2_mp']); R_.append(('lmg_rpd', 'RPD (Guards), M1941 Johnson (Rangers)', 'hand weapon'))
    w = hand('riflemen_bar_30_06_light_machine_gun_mp', 'vplus182_johnson_mp', variety_name='lmg_johnson', fx_action_target_name='rifle_fg42_target'); it = item('riflemen_m1918_bar_mp', 'vplus182_johnson_mp', w, 'vplus182_johnson_mp')
    t = upgrade('bar_package_mp', 'vplus182_johnson_mp', it, 'M1941 Johnson Light Machine Gun', 'One Ranger gets the M1941 Johnson. It works like the BAR.', 4, 10); no = child(node(t, 'upgrade_bag', 'requirements')[2], 'required_not'); child(no[2], 'requirement_table')[2][:] = []
    give(['ranger_squad_mp', 'vplus141_ranger_squad_mp'], 'vplus182_johnson_mp', ['assault_engineer_flamethrower', 'thompson_retrofit_upgrade_mp'])
    w = hand('assault_engineer_flamethrower', 'vplus182_lifebuoy_mp', variety_name='flame_lifebuoy', visibility_name='flamethrower_roks3_visible'); it = item('assault_engineer_flamethrower', 'vplus182_lifebuoy_mp', w, 'vplus182_lifebuoy_mp')
    t = upgrade('sapper_flamethrower', 'vplus182_lifebuoy_mp', it, 'Lifebuoy Flamethrower', 'One man of the squad gets the No. 2 Lifebuoy flamethrower. It burns infantry in cover and in buildings at short range.', 1, 20); assert _swap(child(_sq_tab('sapper_squad_demolition_mp')[1], 'squad_upgrade_ext')[2], {'sapper_flamethrower': G + 'vplus182_lifebuoy_mp'}) == 1
    R_.append(('flame_lifebuoy', 'Lifebuoy flamethrower (British engineers)', 'hand weapon'))
    X5 = '"..\\\\..\\\\..\\\\soviet\\\\weapons\\\\flamethrower_roks3\\\\flamethrower_roks3",'
    for man, rel, new in (('pioneer_mp', 'german/soldiers/pioneer/pioneer', 'vplus182_pioneer'), ('vplus149_okw_pioneer_mp', 'west_german/soldiers/assault_pioneer/assault_pioneer', 'vplus182_assault_pioneer'), ('guard_troops_mp', 'soviet/soldiers/elite_rifleman_cape/elite_rifleman_cape', 'vplus182_elite_rifleman_cape'),
                          ('ranger_mp', 'aef/soldiers/ranger/ranger', 'vplus182_ranger'), ('sapper_mp', 'british/soldiers/engineer/engineer', 'vplus182_engineer')): _look(_own(_bld(man)), _iron_men(rel, new))
    # MKb 42(H) for the three riflemen of the SS command squad
    w = hand('stg44_veteran_carbine_mp', 'vplus182_mkb42_mp', variety_name='smg_mkb42'); IR_ = '"..\\\\..\\\\..\\\\%s\\\\' % IRON_GUID
    for i, k in enumerate(('154', '155', '156')):
        man = 'vplus161_%s_stormtroopers_mp_%d' % (k, i + 1); man = man if any(x.endswith('/' + man + '.rgd') for x in added) else next(os.path.basename(x)[:-4] for x in added if x.startswith('ebps/') and 'vplus161_%s_' % k in x) if any('vplus161_%s_' % k in x for x in added) else sys.exit(str([x for x in added if '_154' in x])); t = _own(_bld(man)); assert _swap(child(t, 'combat_ext')[2], {'stg44_veteran_carbine_mp': w}) >= 1, man
        s = open(os.path.join(HERE, 'ironside', 'u%s_panzer_grena.abp' % k), 'rb').read().decode('latin1'); x = '"..\\\\..\\\\..\\\\west_german\\\\weapons\\\\smg_mp44_default\\\\smg_mp44_default"'; assert s.count(x) == 1
        s = s.replace(x, IR_ + 'smg_stg44n\\\\smg_stg44n",\r\n\t' + IR_ + 'smg_mkb42\\\\smg_mkb42"'); o = os.path.join(MOD, 'data', 'art', 'armies', 'west_german', 'soldiers', 'assault_pioneer', 'vplus182_u%s.abp' % k); os.path.exists(o); IRON_LATER.append(lambda o=o, s=s: open(o, 'wb').write(s.encode('latin1'))); _look(t, 'armies\\west_german\\soldiers\\assault_pioneer\\vplus182_u' + k)
    R_.append(('smg_mkb42', 'MKb 42(H) (SS command squad)', 'hand weapon'))
    open(os.path.join(REP, 'ironside_assets.csv'), 'w').write('model,used for,kind,source\n' + ''.join('%s,"%s",%s,"Ironside (Edel vers) by Italicstorm, Workshop model pack 3861249410"\n' % x for x in R_))
    print('Ironside 1.8.2: %d models linked' % len(R_))
# ---------------- 1.8.3: the rest of the Ironside guns, vehicles, hand weapons and soldiers; one plain colour per army ----------------
ART_GUID = '7e3d90b4c15a4f86a2d85b0f9c61e7d3'   # own asset pack: Ironside guns in the plain paint of each army (asset/colours183.py)
CARDS_183 = {}   # Ironside picture name -> new picture name in the V+ sheet
def _card_name(full):
    p = 'ModIcons_524771af0ec34a2d85e71b012920090b_'
    if not str(full).startswith(p): return full if str(full).startswith('Icons_') else None
    n = full[len(p):]; CARDS_183[n] = 'ir' + re.sub(r'[^a-z0-9]', '', n.lower()); return 'ModIcons_%s_%s' % (G[:-1], CARDS_183[n])
def _put(tab, key, v):
    k = key if isinstance(key, int) else H(key); e = next((x for x in tab if x[0] == k), None)
    if e: e[1] = 3; e[2] = v
    else: tab.append([k, 3, v])
def _cards(ent, st, iron, ent2=None):
    """unit card, button picture and sign of the Ironside unit, for the squad and for the gun or vehicle itself"""
    s = {rgd.name(e[0]) if e[0] != 0x5826a3fe else 'sign': e[2] for e in child(iron, 'ui_ext')[2]}; ic, po, si = (_card_name(s.get(k)) for k in ('icon_name', 'portrait_icon_summer', 'sign'))
    for t in (ent, ent2):
        if not t: continue
        u = child(t, 'ui_ext')[2]
        if ic: _put(u, 'icon_name', ic)
        if po: _put(u, 'portrait_icon_summer', po); _put(u, 'portrait_icon_winter', po)
        if si: _put(u, 0x5826a3fe, si)
    for _, inf in (_races(st, 'squad_ui_ext') if st else ()):
        if ic: _put(inf, 'icon_name', ic)
        if po: _put(inf, 'portrait_name_summer', po); _put(inf, 'portrait_name_winter', po)
        if si: _put(inf, 0x5826a3fe, si)
def _dxt5(b):
    import numpy as np
    h, w = struct.unpack_from('<2I', b, 12)
    if b[84:88] != b'DXT5': return np.frombuffer(b, np.uint8, w * h * 4, 128).reshape(h, w, 4)
    n = (w // 4) * (h // 4); a = np.frombuffer(b, np.uint8, n * 16, 128).reshape(n, 16); a0, a1 = a[:, 0].astype(float), a[:, 1].astype(float); bits = sum(a[:, 2 + i].astype(np.uint64) << np.uint64(8 * i) for i in range(6)); ai = np.stack([(bits >> np.uint64(3 * i)) & np.uint64(7) for i in range(16)], 1).astype(int); g_ = a0 > a1
    P = np.stack([a0, a1] + [np.where(g_, ((7 - i) * a0 + i * a1) / 7, ((5 - i) * a0 + i * a1) / 5 if i < 5 else (0 if i == 5 else 255)) for i in range(1, 7)], 1); A = P[np.arange(n)[:, None], ai]; a = a.astype(np.uint32)
    c0, c1 = a[:, 8] | a[:, 9] << 8, a[:, 10] | a[:, 11] << 8; f = lambda v: np.stack([(v & 31) * 255 / 31, (v >> 5 & 63) * 255 / 63, (v >> 11 & 31) * 255 / 31], -1); X, Y = f(c0), f(c1); pal = np.stack([X, Y, (2 * X + Y) / 3, (X + 2 * Y) / 3], 1); ix = a[:, 12] | a[:, 13] << 8 | a[:, 14] << 16 | a[:, 15] << 24; s = np.stack([ix >> (2 * t) & 3 for t in range(16)], 1)
    return np.concatenate([pal[np.arange(n)[:, None], s], A[..., None]], -1).reshape(h // 4, w // 4, 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(h, w, 4).clip(0, 255).astype(np.uint8)
def _dxt5_pack(im):
    import numpy as np
    h, w = im.shape[:2]; B = im.reshape(h // 4, 4, w // 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 4).astype(np.float32); n = len(B); C, A = B[..., :3], B[..., 3]; o = np.zeros((n, 16), np.uint8)
    hi, lo = A.max(1), A.min(1); o[:, 0], o[:, 1] = hi, lo; P = np.stack([hi, lo] + [((7 - i) * hi + i * lo) / 7 for i in range(1, 7)], 1); ix = np.abs(A[:, :, None] - P[:, None]).argmin(2); ix[hi == lo] = 0; bits = sum(ix[:, i].astype(np.uint64) << np.uint64(3 * i) for i in range(16))
    for i in range(6): o[:, 2 + i] = (bits >> np.uint64(8 * i)) & np.uint64(255)
    wt = (A > 8)[..., None].astype(np.float32) + 1e-3; m = (C * wt).sum(1) / wt.sum(1); X = (C - m[:, None]) * wt; cov = np.einsum('nij,nik->njk', X, X); v = np.ones((n, 3), np.float32)
    for _ in range(8): v = np.einsum('njk,nk->nj', cov, v); v /= np.linalg.norm(v, axis=1, keepdims=True) + 1e-9
    t = np.einsum('nij,nj->ni', X, v); a, b = m + v * t.max(1)[:, None], m + v * t.min(1)[:, None]; q = lambda c: (np.clip(np.round(c[:, 2] * 31 / 255), 0, 31).astype(int) << 11) | (np.clip(np.round(c[:, 1] * 63 / 255), 0, 63).astype(int) << 5) | np.clip(np.round(c[:, 0] * 31 / 255), 0, 31).astype(int)
    a, b = q(a), q(b); a, b = np.maximum(a, b), np.minimum(a, b); d = lambda c: np.stack([(c & 31) * 255 / 31, (c >> 5 & 63) * 255 / 63, (c >> 11 & 31) * 255 / 31], -1); pal = np.stack([d(a), d(b), (2 * d(a) + d(b)) / 3, (d(a) + 2 * d(b)) / 3], 1); ix = ((C[:, :, None] - pal[:, None]) ** 2).sum(-1).argmin(2); ix[a == b] = 0; bits = sum(ix[:, i].astype(np.uint64) << np.uint64(2 * i) for i in range(16))
    for i in range(2): o[:, 8 + i] = (a >> 8 * i) & 255; o[:, 10 + i] = (b >> 8 * i) & 255
    for i in range(4): o[:, 12 + i] = (bits >> np.uint64(8 * i)) & np.uint64(255)
    return o.tobytes()
def _own_model(name, extra=()):
    """model list for a repainted copy in the own asset pack"""
    _put_abp('soviet/soldiers/at_gun/vplus183_%s.abp' % name, ['..\\..\\..\\%s\\%s\\%s' % (ART_GUID, name, name)] + ['..\\..\\..\\%s\\%s\\%s' % (IRON_GUID, x, x) for x in extra]); return 'armies\\soviet\\soldiers\\at_gun\\vplus183_' + name
# ---- soldiers: every man whose model list changes gets one new list, written at the end ----
MEN_183 = {}   # entity file -> {'swap': {game weapon: [Ironside weapons]}, 'add': [...], 'mesh': Ironside soldier or None}
WPN = {'kar98': 'german/weapons/rifle_kar98', 'mp40': 'german/weapons/smg_mp40', 'mp44': 'west_german/weapons/smg_mp44_default', 'mg34': 'west_german/weapons/lmg_mg34', 'bren': 'british/weapons/bren_gun', 'vickers': 'british/weapons/lmg_vickers', 'pzb39': 'german/weapons/rifle_pzb39_at',
       'flamer': 'german/weapons/flamethrower', 'ptrs': 'soviet/weapons/rifle_ptrs41', 'm1919a6': 'aef/weapons/lmg_m1919a6', 'bazooka': 'aef/weapons/bazooka_m9', 'dp28': 'soviet/weapons/lmg_dp28', 'ppsh': 'soviet/weapons/smg_ppsh41', 'thompson': 'aef/weapons/smg_m1_thompson', 'carbine': 'aef/weapons/rifle_m1_carbine', 'sten': 'british/weapons/smg_mk2_sten', 'mosinpu': 'soviet/weapons/rifle_mosin_nagant_sniper', 'enfield': 'british/weapons/rifle_lee_enfield'}
TREE_183 = {'dp28': ['lmg_dp28n', 'lmg_lewis'], 'ptrs': ['old_ptrs41', 'rifle_ptrd'], 'pzb39': ['rifle_pzb39n'], 'mg34': ['old_mg34', 'lmg_mg30'], 'bren': ['lmg_bren', 'lmg_vb', 'lmg_zb30'], 'vickers': ['old_vickers', 'lmg_mg15'], 'm1919a6': ['lmg_maxtok'], 'bazooka': ['launcher_m9', 'launcher_m18']}
SOV_GEAR = ('rifle_mosin_nagant', 'rifle_svt40', 'smg_ppsh41', 'grenade_rgd', 'molotov_cocktail', 'grenade_rg42', 'grenade_rpg43', 'grenade_rpg6')   # the game's own sovietcommongear.abp
def _man(rel): return MEN_183.setdefault(rel, dict(swap={}, add=[], mesh=None))
def _men_text(anim):
    r = anim.split('armies\\', 1)[1].replace('\\', '/').lower() + '.abp'
    for f in (os.path.join(MOD, 'data', 'art', 'armies', r), os.path.join(HERE, 'ironside', 'men', r.replace('/', '__')), os.path.join(SRC, 'data', 'art', 'armies', r)):
        if os.path.exists(f): return open(f, 'rb').read().decode('latin1'), os.path.dirname(r)
    MISS_183.append(r); return None, None
MISS_183 = []
def _tree_183():
    d = os.path.join(MOD, 'data', 'art', 'armies', 'common')
    for f in ('newmotiontree', 'completemotiontree'):
        s = open(os.path.join(d, 'vplus182_' + f + '.abp'), 'rb').read().decode('latin1')
        for k, v in TREE_183.items():
            p = WPN[k]; a = '"..\\\\%s\\\\%s"' % (p.replace('/', '\\\\'), p.split('/')[-1])
            if s.count(a) != 1: assert k == 'ptrs' or f == 'completemotiontree', (f, k, s.count(a)); 
            s = s.replace(a, ',\r\n\t'.join('"..\\\\%s\\\\%s\\\\%s"' % (IRON_GUID, x, x) for x in v))
        open(os.path.join(d, 'vplus183_' + f + '.abp'), 'wb').write(s.encode('latin1'))
def _men_write(jobs):
    for anim, new, j in jobs:
        s, d = _men_text(anim)
        if s is None: continue
        L = []; mesh_done = False; own = anim.split('\\')[-1].lower()
        for l in s.replace('\r', '').split('\n'):
            m = re.match(r'\s*"([^"]+)"', l)
            if not m or l.strip().startswith('--'): continue
            p = os.path.normpath(os.path.join(d, m.group(1).replace('\\\\', '/'))).replace('\\', '/'); b = p.lower()
            for t in ('newmotiontree', 'completemotiontree'):
                if b in ('common/%s.abp' % t, 'common/vplus182_%s.abp' % t): p = 'common/vplus183_%s.abp' % t
            if b == 'soviet/sovietcommongear.abp' and 'ppsh' in j['swap']: L += ['soviet/weapons/%s/%s' % (x, x) for x in SOV_GEAR]; continue
            if j['mesh'] and ('/soldiers/' in b and not b.endswith('.abp') and '/parachute' not in b and not b.startswith('common/') and '/soldiers/v_rifle' not in b and '/soldiers/v_smg' not in b and '/soldiers/v_head' not in b and '/soldiers/v_pistol' not in b): 
                if not mesh_done: L.append('%s/%s/%s' % (IRON_GUID, j['mesh'], j['mesh'])); mesh_done = True
                continue
            L.append(p)
        assert not j['mesh'] or mesh_done, (anim, L); o = []
        for p in L:
            k = next((k for k in j['swap'] if p.lower() == '%s/%s' % (WPN[k], WPN[k].split('/')[-1])), None)
            o += ['%s/%s/%s' % (IRON_GUID, x, x) for x in j['swap'][k]] if k else [p]
        inline = {'%s/%s' % (WPN[k], WPN[k].split('/')[-1]) for k in j['swap']}; tree = any('vplus183_' in p for p in o)
        for k, v in j['swap'].items():   # weapon that the man's list did not have before: just add it, unless the shared motion list brings it
            if not any(p == '%s/%s/%s' % (IRON_GUID, v[0], v[0]) for p in o) and not (tree and k in TREE_183): o += ['%s/%s/%s' % (IRON_GUID, x, x) for x in v]
        o += ['%s/%s/%s' % (IRON_GUID, x, x) for x in j['add']]; seen = set(); o = [p for p in o if not (p.lower() in seen or seen.add(p.lower()))]
        if j.get('style'): o = _stance(o, j['style'], anim, j.get('head'))
        f = os.path.join(MOD, 'data', 'art', 'armies', 'soviet', 'soldiers', 'at_gun', new + '.abp'); open(f, 'wb').write(('model =\r\n{\r\n' + ''.join('\t"..\\\\..\\\\..\\\\%s",\r\n' % p.replace('/', '\\\\') for p in o) + '}\r\n').encode('latin1'))
    if MISS_183: raise SystemExit('1.8.3: model lists missing: %s' % sorted(set(MISS_183)))
def _spawn_183(bld, squad, slot):
    r = _bld(bld)
    if r in added: t = added[r][1]
    else: infantry_keep(r); t = load(r)
    items = node(t, 'spawner_ext', 'spawn_items'); assert not [e for e in items[2] if (child(e[2], 'squad')[2] or '').split(':')[-1] == squad]
    e = copy.deepcopy(items[2][0]); child(e[2], 'squad')[2] = G + squad; child(e[2], 'ui_position')[2] = slot; items[2].append(e); log['ai'].append([r, 'spawn_items (1.8.3)', '', '%d %s' % (slot, squad)])
def ironside_183():
    iw = lambda n: _iron(n, 'weapon'); st = _req_structure; R_ = IRON_RECORD
    def reqs(ent, L): child(child(ent, 'requirement_ext')[2], 'requirement_table')[2] = list(L)
    def race_is(s, race):
        rt = node(s, 'squad_requirement_ext', 'requirement_table')
        for e in (rt[2] if rt else []):
            if rgd.name(e[0]) == 'required_race': child(e[2], 'race')[2] = race
    T = dict(sov='weapon_support_center_mp', aef='company_weapons_pool_mp', ger='dolch_aktionen_mp')
    BOTH = (('', 'ge'), ('okw_', 'gr'))
    # ---- 1. plain paint for the guns of 1.8.2 ----
    for n, a in (('vplus182_flak88_mp', 'gelb_88'), ('vplus182_okw_flak88_mp', 'grau_88'), ('vplus182_sfh18_mp', 'ge_sfh18'), ('vplus182_okw_sfh18_mp', 'gr_sfh18')): _look(_tab(_bld(n)), _own_model(a))
    # ---- 2. unit cards of 1.8.2 ----
    for n, q, ie in (('vplus182_flak88_mp', 'vplus182_flak88_squad_mp', 'flak_88_gun'), ('vplus182_okw_flak88_mp', 'vplus182_okw_flak88_squad_mp', 'flak_88_gun'), ('vplus182_sfh18_mp', 'vplus182_sfh18_squad_mp', 'schwere_150mm_sfh_18_artillery_ss_mp'), ('vplus182_okw_sfh18_mp', 'vplus182_okw_sfh18_squad_mp', 'schwere_150mm_sfh_18_artillery_ss_mp'),
                     ('vplus182_bs3_mp', 'vplus182_bs3_squad_mp', 'm1944_100mm_bs-3_at_gun_mp'), ('vplus182_m114_mp', 'vplus182_m114_squad_mp', 'm1_155mm_howitzer_mp'), ('vplus182_bl_55_mp', 'vplus182_bl_55_squad_mp', 'bl_5_inch_mk_3_artillery_mp'), ('vplus182_17_pounder_mp', 'vplus182_17_pounder_squad_mp', 'brit_17_pounder_at_gun_mp'),
                     ('vplus182_su100_mp', 'vplus182_su100_squad_mp', 'su_100_mp'), ('vplus182_gmc_transport_mp', 'vplus182_gmc_transport_squad_mp', 'cckw_transport_mp'), ('vplus182_gmc_supply_mp', 'vplus182_gmc_supply_squad_mp', 'cckw_transport_mp')):
        _cards(_tab(_bld(n)), _sq_tab(q)[1], _iron(ie))
    bp = next(rgd.load(f)[1] for f in glob.glob(os.path.join(IRON, 'ebps', '**', 'hawker_typhoon_250kg_bomb.rgd'), recursive=True)); _cards(_tab(_bld('vplus182_black_prince_mp')), _sq_tab('vplus182_black_prince_squad_mp')[1], bp)
    # ---- 3. new guns the crew can push ----
    def scaled(lo, hi): return lambda k: {'ap': (lo, hi), 'he': (lo * 2, hi * 2), 'apcr': (lo / 2, hi / 2)}[k]
    a = iw('50mm_pak_38_mp'); d = scaled(50.0, 100.0); P40 = {'75mm_pak_40_mp': 'ap', 'pak40_75mm_he_mp': 'he', 'pak40_75mm_apcr_mp': 'apcr'}; m = {o: _gun_weapon(o, 'vplus183_pak38_%s_mp' % k, a, d(k)) for o, k in P40.items()}
    for (pre, col), sq in zip(BOTH, ('pak40_75mm_at_gun_squad_mp', 'vplus149_okw_pak40_75mm_at_gun_squad_mp')):
        n = 'vplus183_%spak38' % pre; t, s = _unit(sq, n + '_squad_mp', 'pak40_75mm_at_gun_mp', n + '_mp', 'Pak 38 50mm', 'Light anti-tank gun that its crew can push. Faster to aim and cheaper than the Pak 40, but weaker against heavy tanks.')
        ab = node(t, 'ability_ext', 'abilities'); ab[2][:] = [e for e in ab[2] if not str(e[2]).endswith('pak40_heat_switch')]
        for x in node(t, 'combat_ext', 'hardpoints')[2]:
            if x[1] in (100, 101): wt = child(x[2], 'weapon_table')[2]; wt[:] = [e for e in wt if e[1] not in (100, 101) or 'pak40_75mm_heat' not in str(child(e[2], 'weapon')[2])]
        _shells(t, m); _look(t, _own_model(col + '_pak38')); _seats(t, _iron('pak38_50mm_at_gun_wg_mp')); _cards(t, s, _iron('pak38_50mm_at_gun_wg_mp')); _cost(t, 25, munition=50); _spawn_183(T['ger'], n + '_squad_mp', 31)
    R_.append(('de_pak38', 'Pak 38 (Ostheer, OKW)', 'new unit'))
    t, s = _unit('m1942_zis-3_76mm_at_gun_squad_mp', 'vplus183_zis2_squad_mp', 'm1942_76mm_divisional_gun_zis-3_mp', 'vplus183_zis2_mp', 'ZiS-2 57mm', 'Long-barrelled anti-tank gun that its crew can push. Its small, fast shell is made for tanks and does little against infantry.')
    a = iw('zis2_57mm_m1943__at_gun_mp'); d = scaled(57.0, 114.0); m = {'zis3_76mm_m1942_at_gun_%smp' % ('' if k == 'ap' else k + '_'): _gun_weapon('zis3_76mm_m1942_at_gun_%smp' % ('' if k == 'ap' else k + '_'), 'vplus183_zis2_%s_mp' % k, a, d(k)) for k in ('ap', 'he', 'apcr')}
    _shells(t, m); _look(t, _own_model('vps_zis2')); _seats(t, _iron('m1943_57mm_divisional_gun_zis-2_mp')); _cards(t, s, _iron('m1943_57mm_divisional_gun_zis-2_mp')); _cost(t, 28, munition=57); _spawn_183(T['sov'], 'vplus183_zis2_squad_mp', 31); R_.append(('sov_zis2', 'ZiS-2', 'new unit'))
    t, s = _unit('m1942_zis-3_76mm_at_gun_squad_mp', 'vplus183_ob25_squad_mp', 'm1942_76mm_divisional_gun_zis-3_mp', 'vplus183_ob25_mp', 'OB-25 76mm Regimental Gun', 'Short, light field gun that its crew can push. High-explosive shells against infantry and guns; weak against tanks.')
    a = iw('ob25_76mm_m1943_field_gun_he_default_mp'); pk = _tab(_rel_any('pack_howitzer_75mm_he_direct_mp', 'weapon'))
    def short(b):   # range of the V+ pack howitzer
        x, y = child(b, 'range'), node(pk, 'weapon_bag', 'range'); x[2] = copy.deepcopy(y[2]); _renum(x[2])
    m = {'zis3_76mm_m1942_at_gun_%smp' % ('' if k == 'ap' else k + '_'): _gun_weapon('zis3_76mm_m1942_at_gun_%smp' % ('' if k == 'ap' else k + '_'), 'vplus183_ob25_%s_mp' % k, a, None, short) for k in ('ap', 'he', 'apcr')}
    _shells(t, m); _look(t, _iron_model('sov_ob25')); _seats(t, _iron('m1943_ob25_76mm_field_gun_mp')); _cards(t, s, _iron('m1943_ob25_76mm_field_gun_mp')); _cost(t, 25, munition=60); _spawn_183(T['sov'], 'vplus183_ob25_squad_mp', 32); R_.append(('sov_ob25', 'OB-25', 'new unit'))
    # the 76 mm M5 that the pack already has, now with its own model and for sale
    t = _own(_bld('m5_76mm_antitank_gun_mp')); s = _sq_tab('m5_76mm_at_gun_squad_mp')[1]; a = iw('m5_76mm_at_gun_mp'); M5 = {'m5_76mm_at_gun_%smp' % k: _gun_weapon('m5_76mm_at_gun_%smp' % k, 'vplus183_m5_76mm_%smp' % k, a) for k in ('', 'he_', 'apcr_')}
    _swap(child(t, 'combat_ext')[2], M5)
    ab = node(t, 'ability_ext', 'abilities')
    for e in ab[2]:
        if e[1] == 3 and re.search(r'76mm_(he_switch|apcr_mp)$', str(e[2])):
            q = e[2].split(':')[-1]; r = _rel_any(q, 'abilities'); c = _copy_182(r, os.path.dirname(r) + '/vplus183_m5_%s.rgd' % q, True); assert _swap(c, M5), q; e[2] = G + 'vplus183_m5_' + q
    _look(t, _iron_model('us_3in_m5')); _seats(t, _iron('m5_76mm_antitank_gun_mp')); r5, s = _sq_tab('m5_76mm_at_gun_squad_mp'); _cards(t, _own(r5), _iron('m5_76mm_antitank_gun_mp')); T5, X5 = _loc('M5 76mm Anti-Tank Gun'), _loc('Anti-tank gun that its crew can push. Hits harder and reaches farther than the 57mm gun.'); _set_text(_own(r5), X5, T5)
    ul = _type_list(_own(r5)); assert _swap(ul, {'rifleman_soldier_mp': 'howitzer_team_weapon_crew_mp'}) >= 1; _spawn_183(T['aef'], 'm5_76mm_at_gun_squad_mp', 24)
    e = _spawn_entry(_bld(T['aef']), 'm5_76mm_at_gun_squad_mp'); child(e[2], 'squad')[2] = (G if not glob.glob(os.path.join(VANILLA_ATTR, 'sbps', '**', 'm5_76mm_at_gun_squad_mp.rgd'), recursive=True) else '') + 'm5_76mm_at_gun_squad_mp'; R_.append(('us_3in_m5', 'M5 76mm gun', 'look'))
    # ---- 4. guns built by the engineers ----
    HE_ = {'152mm_m-30_disabled_mp': 'off', '152mm_m-30_mp': 'gun', '152mm_m-30_barrage_mp': 'barrage', '152mm_m-30_precision_mp': 'precision'}
    def barrel(t, names, tag, lo, hi):
        """own copies of the shells and of the barrage buttons that name them"""
        m = {o: _gun_weapon(o, 'vplus183_%s_%s_mp' % (tag, k), None, (lo, hi) if k != 'off' else None) for o, k in names.items()}; _swap(child(t, 'combat_ext')[2], m)
        for e in node(t, 'ability_ext', 'abilities')[2]:
            if e[1] != 3 or 'lua' in str(e[2]): continue
            q = e[2].split(':')[-1]; r = _rel_any(q, 'abilities'); x = copy.deepcopy(_tab(r))
            if not _swap(x, m): continue
            c = _copy_182(r, os.path.dirname(r) + '/vplus183_%s_%s.rgd' % (tag, q), True); _swap(c, m); e[2] = G + 'vplus183_%s_%s' % (tag, q)
    t, s = _unit('m1937_152mm_ml_20_artillery_mp', 'vplus183_m30_squad_mp', 'm1937_152mm_ml_20_artillery_mp', 'vplus183_m30_mp', 'M-30 122mm Howitzer', 'Field howitzer with a crew of four. Lighter shells than the ML-20, but it is cheaper to build. It cannot be moved once built.')
    barrel(t, HE_, 'm30', 244.0, 488.0); _look(t, _own_model('vps_m30')); _seats(t, _iron('m1938_122mm_m_30_artillery_mp')); _cards(t, s, _iron('m1938_122mm_m_30_artillery_mp')); _cost(t, 200); _menu_add('assault_engineer_section_mp', 32, 'vplus183_m30_mp'); R_.append(('sov_m30', 'M-30 122mm', 'new unit'))
    ENG = 'vplus141_assault_engineer_squad_mp'
    t, s = _unit('howitzer_105mm_le_fh18_artillery_mp', 'vplus183_m2a1_squad_mp', 'howitzer_105mm_le_fh18_mp', 'vplus183_m2a1_mp', 'M2A1 105mm Howitzer', 'Field howitzer with a crew of four. Fires long-range barrages on order. It cannot be moved once built.', [('howitzer_team_weapon_crew_mp', 4)])
    _look(t, _iron_model('us_105mm_m2a1')); _seats(t, _iron('brit_25_pounder_howitzer_temp_mp')); _cards(t, s, _iron('brit_25_pounder_howitzer_temp_mp')); reqs(t, [_req_phase(2), st(T['aef'])]); _menu_add(ENG, 31, 'vplus183_m2a1_mp'); R_.append(('us_105mm_m2a1', 'M2A1 105mm', 'new unit'))
    t, s = _unit('pak43_88mm_at_gun_squad_mp', 'vplus183_m2_90mm_squad_mp', 'pak43_88mm_at_gun_mp', 'vplus183_m2_90mm_mp', 'M2 90mm Gun', 'Heavy gun on a turning platform against tanks at long range. Turns all the way round. It cannot be moved once built.', [('howitzer_team_weapon_crew_mp', 4)])
    m = {o: _gun_weapon(n, 'vplus183_90mm_%s_mp' % k, None, dm) for o, n, k, dm in (('pak43_88mm_atg_mp', 'vplus182_flak88_ap_mp', 'ap', (90.0, 180.0)), ('pak43_88mm_atg_he_mp', 'vplus182_flak88_he_mp', 'he', (180.0, 360.0)), ('pak43_88mm_atg_apcr_mp', 'vplus182_flak88_apcr_mp', 'apcr', (45.0, 90.0)))}
    _shells(t, m); _look(t, _iron_model('us_90mm_m2')); _seats(t, _iron('brit_bofors_pit_test_mp')); _cards(t, s, _iron('brit_bofors_pit_test_mp')); t.remove(child(t, 'moving_ext')); reqs(t, [_req_phase(3), st(T['aef'])]); _menu_add(ENG, 32, 'vplus183_m2_90mm_mp'); R_.append(('us_90mm_m2', 'M2 90mm', 'new unit'))
    for x in node(t, 'combat_ext', 'hardpoints')[2]:
        for wt in (child(x[2], 'weapon_table')[2] if x[1] in (100, 101) else []):
            if wt[1] in (100, 101): o = child(wt[2], 'origin')[2]; [child(o, k).__setitem__(2, v) for k, v in (('x', 0.0), ('y', 1.8)) if child(o, k)]
    t, s = _unit('m1931_203mm_b-4_howitzer_artillery_mp', 'vplus183_m1_240mm_squad_mp', 'm1931_203mm_b-4_howitzer_artillery_mp', 'vplus183_m1_240mm_mp', 'M1 240mm Howitzer', 'The heaviest gun of the army, with a crew of six. A few huge shells at very long range. It cannot be moved once built.', [('howitzer_team_weapon_crew_mp', 6)])
    barrel(t, {'203mm_b-4_mp': 'gun', '203mm_b-4_barrage_mp': 'barrage', '203mm_b-4_commander_precise_mp': 'precise'}, 'm1240', 480.0, 960.0); _look(t, _iron_model('us_240mm_m1')); _seats(t, _iron('m1_75mm_pack_howitzer_new_team_mp')); _cards(t, s, _iron('m1_75mm_pack_howitzer_new_team_mp')); reqs(t, [_req_phase(3), st(T['aef'])]); _cost(t, 420); _menu_add(ENG, 33, 'vplus183_m1_240mm_mp'); R_.append(('us_240mm_m1', 'M1 240mm', 'new unit'))
    # machine guns on a fixed mount: V+ machine gun values, built like the other fixed guns
    site = _tab(_bld('pak43_88mm_at_gun_mp'))
    def nest(sq, src, n, title, text, wsrc, wanim, look, ie, eng, slot, bld_, menu):
        t, s = _unit(sq, n + '_squad_mp', src, n + '_mp', title, text); w = {o: _gun_weapon(o, 'vplus183_%s_%d_mp' % (wanim[1], i) if i else 'vplus183_%s_mp' % wanim[1], iw(wanim[0])) if not any(x.startswith('weapon/') and x.endswith('/vplus183_%s%s_mp.rgd' % (wanim[1], '_%d' % i if i else '')) for x in added) else G + ('vplus183_%s_%d_mp' % (wanim[1], i) if i else 'vplus183_%s_mp' % wanim[1]) for i, o in enumerate(wsrc)}
        assert _swap(child(t, 'combat_ext')[2], w) >= 1, n; _look(t, look); _seats(t, _iron(ie)); _cards(t, s, _iron(ie))
        for k in ('construction_ext', 'site_ext', 'requirement_ext', 'impass_ext'):
            if not child(t, k): x = copy.deepcopy(child(site, k)); _renum(x[2]); t.append(x)
        y = child(_iron(ie), 'impass_ext'); x = child(t, 'impass_ext')
        if y: x[1] = y[1]; x[2] = copy.deepcopy(y[2]); _renum(x[2])
        child(child(t, 'construction_ext')[2], 'on_construction_squad')[2] = G + n + '_squad_mp'; reqs(t, [st(bld_)]); child(child(t, 'moving_ext')[2], 'speed_max')[2] = 0.0; _cost(t, 40); _menu_add(eng, slot, n + '_mp', menu)
    for (pre, col), sq, eng in zip(BOTH, ('vplus149_okw_mg34_heavy_machine_gun_squad_mp', 'mg34_heavy_machine_gun_squad_mp'), ('pioneer_squad_mp', 'vplus150_okw_pioneer_squad_mp')):
        nest(sq, 'mg34_hmg_mp', 'vplus183_%smg08' % pre, 'MG 08 Nest', 'Old water-cooled machine gun on a fixed mount with a crew of three. Holds one place against infantry. It cannot be moved once built.', ('hmg_team_mg34_mp',), ('unused_bunker_vickers_303_hmg_mp', 'mg08'), _own_model(col + '_mg08', ['de_mg08_rig']), 'mg_08_machine_gun_mp', eng, 31, T['ger'], 'advanced')
    R_.append(('de_mg08', 'MG 08 nest (Ostheer, OKW)', 'new unit'))
    nest('m1919a4_hmg_squad_mp', 'vplus182_m1919a4_hmg_mp', 'vplus183_m1917a1', 'M1917A1 Machine Gun Nest', 'Water-cooled machine gun on a fixed mount with a crew of three. Holds one place against infantry. It cannot be moved once built.', ('vplus182_m1919a4_mp', 'vplus182_m1919a4_api_mp'), ('unused_bunker_starting_position_maxim_mp', 'm1917a1'), _iron_model('us_m1917a1', ['us_browning_hmg_rig']), 'm1917_30_machine_gun_mp', 'vplus141_rear_echelon_squad_mp', 23, T['aef'], 'advanced'); R_.append(('us_m1917a1', 'M1917A1 nest', 'new unit'))
    # ---- 5. vehicles ----
    spot = ['..\\..\\..\\common\\vehicles\\turret_spotter\\turret_spotter', '..\\..\\..\\common\\props\\binoculars\\binoculars']; drv = '..\\..\\..\\common\\vehicles\\driver\\driver'
    t, s = _unit('isu-152_mp', 'vplus183_su152_squad_mp', 'isu_152_spg_mp', 'vplus183_su152_mp', 'SU-152 Assault Gun', 'The 152mm gun on the KV chassis. Same gun as the ISU-152 in an older, cheaper hull.')
    _look(t, _iron_model('sov_su152', spot, (3.2, 4.2, 3, 0.25))); _crew_seats(t, _iron('su_152_spg_mp')); _cards(t, s, _iron('su_152_spg_mp')); _cost(t, 110, manpower=700, fuel=270); _spawn_183('tank_depot_mp', 'vplus183_su152_squad_mp', 34); R_.append(('sov_su152', 'SU-152', 'new unit'))
    dw = _tab(_bld('dodge_wc51_mp'))
    def light(t, iron, hp=None):
        for k in ('moving_ext', 'health_ext'): x, y = child(t, k), child(dw, k); x[1] = y[1]; x[2] = copy.deepcopy(y[2]); _renum(x[2])
        for k in ('marker_ext', 'hit_object_ext'):
            x, y = child(t, k), child(iron, k)
            if x and y: x[1] = y[1]; x[2] = copy.deepcopy(y[2]); _renum(x[2])
    t, s = _unit('zis_6_transport_truck_mp', 'vplus183_gaz67_squad_mp', 'zis_6_transport_mp', 'vplus183_gaz67_mp', 'GAZ-67B', 'Small unarmed car for one squad. Very fast, but any gun can stop it.'); ig = _iron('gaz_67_mp'); light(t, ig)
    x, y = child(t, 'hold_ext'), child(dw, 'hold_ext'); child(x[2], 'num_squad_slots')[2] = child(y[2], 'num_squad_slots')[2]; _look(t, _iron_model('sov_gaz67', [drv], (1.75, 2.9, 2, 0.15))); _crew_seats(t, ig); _cards(t, s, ig); _cost(t, 20, manpower=100, fuel=10); _spawn_183('motorpool_mp', 'vplus183_gaz67_squad_mp', 24); R_.append(('sov_gaz67', 'GAZ-67B', 'new unit'))
    t, s = _unit('vplus141_dodge_wc51_squad_mp', 'vplus183_m3a1_squad_mp', 'dodge_wc51_mp', 'vplus183_m3a1_mp', 'M3A1 Scout Car', 'Armoured scout car with a .50 cal machine gun. Carries one squad quickly to the line.'); im = _iron('opel_blitz_truck_ss'); race_is(s, 'british')
    w = _gun_weapon('m3_halftrack_m2hb_50cal_mp', 'vplus183_m3a1_50cal_mp', iw('hmg_m2hb_pintle_vehicle_m3a1')); assert _swap(child(t, 'combat_ext')[2], {'dodge_wc51_m1917_30cal_mp': w}) >= 1
    for k in ('marker_ext', 'hit_object_ext'): x, y = child(t, k), child(im, k); x[1] = y[1]; x[2] = copy.deepcopy(y[2]); _renum(x[2])
    child(child(t, 'health_ext')[2], 'hitpoints')[2] = 130.0; _look(t, _iron_model('br_m3a1', [drv, '..\\..\\..\\common\\vehicles\\crew\\pintle_aef_m2hb50cal\\pintle_aef_m2hb50cal', '..\\..\\..\\common\\vehicles\\crew\\pintle_m1919a4\\pintle_m1919a4_rear'], (3.5, 4.3, 2, 0.28))); _crew_seats(t, im); _cards(t, s, im); _cost(t, 25, manpower=120, fuel=25); _spawn_183('vplus151_brit_platoon_support_mp', 'vplus183_m3a1_squad_mp', 31); R_.append(('br_m3a1', 'M3A1 scout car (British)', 'new unit'))
    # Soviet tanks: ten on page 1, the two new tank destroyers on page 2
    b = _bld('tank_depot_mp'); items = node(_tab(b), 'spawner_ext', 'spawn_items'); pg = _flag('page_sov_tanks'); two = {'vplus182_su100_squad_mp': 11, 'vplus183_su152_squad_mp': 12}; one = [e for e in items[2] if e[1] in (100, 101) and (child(e[2], 'squad')[2] or '').split(':')[-1] not in two]
    assert len(one) == 10, len(one)
    for i, e in enumerate(sorted(one, key=lambda e: child(e[2], 'ui_position')[2])): child(e[2], 'ui_position')[2] = SLOTS[i]
    for e in items[2]:
        n = (child(e[2], 'squad')[2] or '').split(':')[-1]; r, q = _sq_tab(n); q = _own(r); _add_req(q, [_req_flag(pg, n in two, 'display')])
        if n in two: child(e[2], 'ui_position')[2] = two[n]
    _give_abilities(b, [_button('next_sov_tanks', 33, 'next', 'Next Page (page 1 of 2)', 'Tanks, page 1 of 2. Shows page 2. Free, buys nothing.', [(pg, False)], pg, True), _button('back_sov_tanks', 33, 'back', 'Previous Page (page 2 of 2)', 'Tanks, page 2 of 2. Goes back to page 1. Free, buys nothing.', [(pg, True)], pg, False)])
    # ---- 6. hand weapons ----
    def hand(src, new, iron):
        """values of the V+ weapon; only picture and movement names come from Ironside"""
        iw_ = lambda n: iw(n) if n else _tab(_rel_any(src, 'weapon'))
        s_ = node(iw_(iron), 'weapon_bag', 'anim_table')[2]
        def f(b):
            a = child(b, 'anim_table')[2]
            for k in ('variety_name', 'visibility_name', 'state_name', 'track_horizontal', 'track_vertical', 'cooldown_time_name'):
                e, x = child(a, k), child(s_, k); v = x[2] if x and x[1] == 3 else ''
                if k == 'variety_name' and not v: v = 'off'
                if e: e[1] = 3; e[2] = v
                elif v: a.append([H(k), 3, v])
            for k in ('fx_action_target_name', 'fx_munition_name'):
                e, x = child(b, k), child(child(iw_(iron), 'weapon_bag')[2], k)
                if k == 'fx_action_target_name' and e and x and x[2]: e[1] = 3; e[2] = x[2]
        return _gun_weapon(src, new, None, None, f)
    CL = {}
    def men(squad): return [e for e in _type_list(_own(_sq_tab(squad)[0])) if e[1] in (100, 101) and child(e[2], 'type')]
    def split(squad, man, k, new):
        """k men of this kind become a copy of him; squad size, health and price stay"""
        r = _bld(man); t = _copy_182(r, os.path.dirname(r) + '/' + new + '.rgd', True); ul = _type_list(_own(_sq_tab(squad)[0])); e = next(e for e in ul if e[1] in (100, 101) and child(e[2], 'type')[2].split(':')[-1] == man); n = int(child(e[2], 'num')[2]); assert n >= k, (squad, man, n)
        if n == k: child(e[2], 'type')[2] = G + new
        else: child(e[2], 'num')[2] = float(n - k); x = copy.deepcopy(e); child(x[2], 'type')[2] = G + new; child(x[2], 'num')[2] = float(k); ul.insert(ul.index(e) + 1, x)
        if r in MEN_183: MEN_183[_bld(new)] = copy.deepcopy(MEN_183[r])
        return t
    def start(squad, pick, k, src, tag, iron, swap=None, add=()):
        """k men carry the new gun from the start, as strong as the gun they had"""
        w = hand(src, 'vplus183_%s_mp' % tag, iron) if not any(x.endswith('/vplus183_%s_mp.rgd' % tag) and x.startswith('weapon/') for x in added) else G + 'vplus183_%s_mp' % tag; got = 0
        for man in [child(e[2], 'type')[2].split(':')[-1] for e in men(squad)]:
            if got == k or not re.search(pick, man): continue
            n = int(next(child(e[2], 'num')[2] for e in men(squad) if child(e[2], 'type')[2].split(':')[-1] == man)); c = min(n, k - got); nn = 'vplus183_%s_%s' % (tag, re.sub(r'^vplus\d+_', '', man)); t = split(squad, man, c, nn); assert _swap(child(t, 'combat_ext')[2], {src: w}) >= 1, (squad, man, src); got += c; CL.setdefault(squad, []).append((nn, c)); j = _man(_bld(nn)); j['swap'].update(swap or {}); j['add'] += list(add)
        assert got == k, (squad, tag, got); R_.append((iron or 'rifle_ross', '%s: %d men' % (squad, k), 'hand weapon')); return w
    start('vplus141_assault_grenadier_squad_mp', r'_(63el1|65dl3)_', 2, 'mp40_smg_veteran_mp', 'mp38', 'smg_mp38', {'mp40': ['smg_mp40n']})
    for q in ('pioneer_squad_mp', 'vplus150_okw_pioneer_squad_mp'): start(q, 'pioneer', 1, 'mp40_smg_crew_mp', 'mp3008', 'smg_mp_3008_mp', None, ['smg_mp3008'])
    start('vplus141_jaeger_officer_squad_mp', r'_(67al1|68bl3)_', 2, 'grenadier_kar_98k_rifle_mp', 'g3340', 'rifle_bolt_kar_g33_40_mp', {'kar98': ['rifle_g3340']})
    start('vplus161_guard_command_squad_mp', r'_147_', 1, 'assault_grenadier_mp40', 'zk383', 'smg_zk_383_mp', None, ['smg_zk383'])
    start('vplus141_assault_officer_squad_luftwaffe_variant_mp', r'_58c_', 1, 'assault_grenadier_mp40', 'mab38', 'smg_mab38', {'mp44': ['smg_mab38']})
    start('vplus141_guards_troops_assault_mp', 'guard', 2, 'penal_troops_svt_rifle_mp', 'sks45', 'rifle_semi_sks_45_mp', None, ['rifle_sks45'])
    start('vplus141_guards_airbourne_mp', 'guard', 1, 'penal_troops_svt_rifle_mp', 'avs36', 'rifle_semi_avs_36_mp', None, ['rifle_avs36'])
    start('vplus141_commissar_commander_squad_mp', 'guard_troops', 1, 'penal_troops_svt_rifle_mp', 'fedorov', 'rifle_semi_fedorov_avtomat_mp', None, ['rifle_fedorov'])
    start('vplus141_shock_troops_mp', 'shock', 2, 'ppsh_smg_veteran_mp', 'ppd40', 'smg_ppd_mp', {'ppsh': ['smg_ppd40']})
    start('assault_engineer_section_mp', 'shock', 1, 'ppsh_smg_veteran_mp', 'pps43', 'smg_pps-43_mp', None, ['smg_pps43'])
    start('vplus141_ranger_squad_mp', 'ranger', 2, 'm1_thompson_smg_veteran_mp', 'm1928', 'smg_m1928a1_thompson_drum_ext_mp', {'thompson': ['smg_m1928d']})
    start('vplus141_captain_squad_mp', 'rifleman_soldier_captain', 1, 'm1_garand_rifle_rifleman_mp', 'm1903', 'rifle_bolt_m1903_springfield_mp', {'kar98': ['rifle_m1903']})
    start('vplus141_paratrooper_squad_mp', 'paratrooper', 2, 'm1_carbine_veteran_mp', 'm2carbine', 'rifle_semi_m2_carbine_mp', {'carbine': ['rifle_carbine']})
    start('vplus141_tommy_squad_assault_mp', 'tommy', 2, 'tommy_9mm_sten_gun_mp', 'sten5', 'smg_sten_mk_v_mp', {'sten': ['smg_sten5']})
    start('vplus141_grenadier_squad_mp', r'_177g_', 1, 'kar98k_rifle_veteran_mp', 'k98t', 'rifle_bolt_kar_98k_trench_ext_mp', {'kar98': ['rifle_k98']})   # 1.8.7
    start('vplus141_obersoldaten_squad_mp', r'_117b_', 1, 'waffen_wlite_kar_98k_rifle_mp', 'k98t_elite', 'rifle_bolt_kar_98k_trench_ext_mp', {'kar98': ['rifle_k98']})
    start('vplus141_volksgrenadier_squad_mp', r'_109bl6_', 1, 'kar98k_rifle_regular_mp', 'm95', 'rifle_bolt_gewehr_m95_mp', None, ['rifle_m95'])
    start('vplus141_ostruppen_squad_mp', r'_66a_', 1, 'kar98k_rifle_regular_mp', 'carcano', 'rifle_bolt_gewehr_m95_mp', None, ['rifle_carcano'])
    start('vplus141_riflemen_squad_mp', 'rifleman_soldier', 1, 'm1_garand_rifle_regular_mp', 'm1903_regular', 'rifle_bolt_m1903_springfield_mp', {'kar98': ['rifle_m1903']})
    start('vplus141_tommy_squad_mp', 'tommy', 1, 'lee_enfield_regular_mp', 'ross', None, {'enfield': ['rifle_ross']})
    start('vplus141_infiltration_commando_squad_mp', 'commando', 1, 'sten_suppressed_elite_mp', 'ud42', 'smg_ud_m42_mp', {'thompson': ['smg_ud42']})
    # ---- 7. Ironside men join the Allied squads: about half of each squad, same guns, health and squad size ----
    def edel(t, iron, only=None):
        x, y = node(t, 'action_apply_ext', 'actions'), node(iron, 'action_apply_ext', 'actions'); k = 0
        for e in (y[2] if x and y else []):
            if rgd.name(e[0]) == 'animator_set_state' and str((child(e[2], 'state_machine_name') or [0, 0, ''])[2]).startswith('edel'): c = copy.deepcopy(e); _renum(c[2]); x[2].append(c); k += 1
        return k
    LOOK = (('vplus141_riflemen_squad_mp', 'us_rifle', 'rifleman_soldier_3rd_mp'), ('vplus141_captain_squad_mp', 'us_rifle', 'rifleman_soldier_3rd_mp'), ('vplus141_ranger_squad_mp', 'us_ranger', 'ranger_recon_mp'), ('vplus141_paratrooper_squad_support_mp', 'us_para', 'paratrooper_82nd_mp'), ('vplus141_paratrooper_squad_mp', 'us_para', 'paratrooper_mp'),
            ('vplus141_pathfinder_squad_mp', 'us_para', 'paratrooper_mp'), ('vplus141_pathfinder_squad_recon_mp', 'us_para', 'paratrooper_82nd_mp'), (ENG, 'us_engr', None), ('vplus141_riflemen_cavalry_squad_mp', 'us_ranger', 'sergeant_cav_mp'), ('vplus141_rear_echelon_squad_mp', 'us_rear', None), ('vplus141_usf_medic_squad_mp', 'us_medic', None),
            ('vplus141_vehicle_crew_squad_mp', 'us_crew', None), ('vplus141_m20_assault_engy_antitank_squad_mp', 'us_crew', 'mech_major_bodyguard_mp'), ('vplus141_conscript_squad_mp', 'sov_front', None), ('combat_engineer_squad_mp', 'sov_front', None), ('vplus141_penal_battalion_mp', 'sov_penal', None), ('vplus141_guards_troops_assault_mp', 'sov_guard', 'guard_troops_assault_mp'),
            ('vplus141_guards_troops_mp', 'sov_guard', 'guard_troops_mech_mp'), ('vplus141_guards_airbourne_mp', 'sov_guard', 'guard_airborne_troops_mp'), ('vplus141_shock_troops_mp', 'sov_shock', None), ('assault_engineer_section_mp', 'sov_sapper', None), ('vplus141_commissar_commander_squad_mp', 'sov_nkvd', None),
            ('vplus141_tommy_squad_mp', 'br_rifle', 'british_hmg_team_crew_mp'), ('vplus141_tommy_squad_tank_hunter_mp', 'br_rifle', 'british_6lb_at_gun_crew_mp'), ('sapper_squad_mp', 'br_eng', 'sapper_mp'), ('sapper_squad_demolition_mp', 'br_eng', 'royal_engineer_mp'), ('vplus141_commando_squad_mp', 'br_cdo', None), ('vplus141_infiltration_commando_squad_mp', 'br_cdo', 'commando_rifle_section_guard_mp'), ('vplus141_tommy_squad_raid_mp', 'br_rifle', 'british_hmg_team_crew_mp'))
    LONE = ('captain_mp', 'commissar_officer', 'medic_mp_x')   # the leaders keep their own look
    for q, mesh, ie in LOOK:
        ent = [(child(e[2], 'type')[2].split(':')[-1], int(child(e[2], 'num')[2])) for e in men(q)]; pool = [(m_, n) for m_, n in ent if not re.search(r'^captain_mp$|commissar_officer|commissar_medic|^lieutenant_mp$', m_)]; want = sum(n for _, n in pool) // 2; done = 0; iron = _iron(ie) if ie else None
        for nn, c in CL.get(q, []):
            if done + c > max(want, 1): continue
            _man(_bld(nn))['mesh'] = mesh; done += c; iron and edel(_tab(_bld(nn)), iron)
        for m_, n in sorted(pool, key=lambda x: -x[1]):
            if done >= want or m_ in [x for x, _ in CL.get(q, [])]: continue
            c = min(n, want - done); nn = 'vplus183_look_%s_%s' % (re.sub(r'^vplus141_|_squad|_mp$', '', q), re.sub(r'^vplus\d+_(hp80_)?', '', m_)); t = split(q, m_, c, nn); _man(_bld(nn))['mesh'] = mesh; done += c; iron and edel(t, iron)
        R_.append((mesh, '%s: %d men' % (q, done), 'soldier look')); print('    look', q, mesh, done, 'of', sum(n for _, n in ent))
    # ---- 8. one special weapon to buy per squad ----
    BASE = 'bar_package_mp'; base_not = copy.deepcopy(node(_tab(_rel_any(BASE, 'upgrade')), 'upgrade_bag', 'requirements', 'required_not'))
    def forbid(t, names):
        L = child(child(t, 'upgrade_bag')[2], 'requirements'); no = child(L[2], 'required_not')
        if not no or not child(no[2], 'requirement_table') or not all(rgd.name(e[0]) == 'required_squad_upgrade' for e in child(no[2], 'requirement_table')[2]): no = copy.deepcopy(base_not); child(no[2], 'requirement_table')[2][:] = []; L[2].append(no)
        for n in names: e = copy.deepcopy(child(base_not[2], 'requirement_table')[2][0]); child(e[2], 'upgrade_name')[2] = n; child(no[2], 'requirement_table')[2].append(e)
    def picture(iron_weapon, folder, fallback):
        """Ironside's own picture of the gun; a picture of two guns only where two men get one"""
        if iron_weapon in ('launcher_flammenwerfer_46_mp', 'auto_rifle_charlton_mp'): return fallback
        return next((c for c in map(_card_name, PIC_183.get((folder, iron_weapon), [])) if c), fallback)
    if not PIC_183:
        items_ = collections.defaultdict(list)
        for f in glob.glob(os.path.join(IRON, 'slot_item', '**', '*.rgd'), recursive=True):
            b = child(rgd.load(f)[1], 'slot_item_bag'); w = node(b[2], 'weapon', 'weapon') if b else None; ic = node(b[2], 'ui_info', 'icon_name') if b else None
            if w and w[2]: items_[os.path.basename(f)[:-4]].append(w[2].split(':')[-1]); PIC_183.setdefault(('slot_item', w[2].split(':')[-1]), []).append(ic[2] if ic else '')
        def deep(tab, o):
            for e in tab:
                if e[1] in (100, 101): deep(e[2], o)
                elif rgd.name(e[0]) == 'slot_item' and e[2]: o.append(e[2].split(':')[-1])
            return o
        for f in glob.glob(os.path.join(IRON, 'upgrade', '**', '*.rgd'), recursive=True):
            b = child(rgd.load(f)[1], 'upgrade_bag'); ac = child(b[2], 'actions') if b else None; ic = node(b[2], 'ui_info', 'icon_name') if b else None
            for i in (deep(ac[2], []) if ac and isinstance(ac[2], list) else []):
                for w in items_.get(i, []): PIC_183.setdefault(('upgrade', w), []).append(ic[2] if ic else '')
    def buy(squads, tag, iron, src, title, text, cost, swap, add=(), icon=None, count=1, off=()):
        w = hand(src, 'vplus183_%s_mp' % tag, iron); u = 'vplus183_%s_mp' % tag; pic = picture(iron, 'upgrade', icon); small = picture(iron, 'slot_item', SMALL_183.get(tag))
        r = _rel_any('riflemen_m1918_bar_mp', 'slot_item'); t = _copy_182(r, os.path.dirname(r) + '/' + u + '.rgd', True); b = child(t, 'slot_item_bag')[2]; _swap(b, {'riflemen_bar_30_06_light_machine_gun_mp': w}); od = child(b, 'on_drop_actions'); L = [e for e in od[2] if rgd.name(e[0]) == 'upgrade_remove']; child(L[0][2], 'upgrade')[2] = G + u; od[2][:] = [e for e in od[2] if e not in L[1:]]
        if small: _put(child(b, 'ui_info')[2], 'icon_name', small)
        T_, X_ = _loc(title), _loc(text); si = child(child(b, 'ui_info')[2], 'screen_name')
        if si: si[1] = 4; si[2] = T_
        r = _rel_any(BASE, 'upgrade'); t = _copy_182(r, os.path.dirname(r) + '/' + u + '.rgd', True); b = child(t, 'upgrade_bag')[2]; ui = child(b, 'ui_info')[2]
        for k, v in (('screen_name', T_), ('help_text', X_), ('extra_text', X_)): e = child(ui, k); e[1] = 4; e[2] = v
        e = child(ui, 'screen_name_short')
        if e and e[2]: e[1] = 4; e[2] = T_
        if pic: _put(ui, 'icon_name', pic)
        acts = child(b, 'actions')[2]; a = next(e for e in acts if rgd.name(e[0]) == 'slot_item_add'); child(a[2], 'slot_item')[2] = G + u
        for _ in range(count - 1): c = copy.deepcopy(a); _renum(c[2]); acts.insert(acts.index(a) + 1, c)
        child(node(b, 'time_cost', 'cost')[2], 'munition')[2] = float(cost); no = child(child(b, 'requirements')[2], 'required_not'); no and child(no[2], 'requirement_table')[2].__setitem__(slice(None), [])
        for q in squads:
            st_ = _own(_sq_tab(q)[0]); ue = child(st_, 'squad_upgrade_ext')
            if not ue: ue = copy.deepcopy(child(_sq_tab('vplus141_ranger_squad_mp')[1], 'squad_upgrade_ext')); child(ue[2], 'upgrades')[2] = [e for e in child(ue[2], 'upgrades')[2] if 'lua' in str(e[2])]; st_.append(ue)
            L = child(ue[2], 'upgrades')
            if L is None: ue[2].append([H('upgrades'), 101, []]); L = child(ue[2], 'upgrades')
            for o in off: L[2][:] = [e for e in L[2] if str(e[2]).split(':')[-1] != o]
            have = [e[2] for e in L[2] if e[1] == 3 and 'lua' not in str(e[2])]; pos = set(); riv = []
            for h in have:
                y = _tab(_rel_any(h.split(':')[-1], 'upgrade')); p = child(child(y, 'upgrade_bag')[2], 'ui_position'); p and pos.add(int(p[2]))
                if 'slot_item' in repr_names(child(child(y, 'upgrade_bag')[2], 'actions')): riv.append(h)
            p = child(b, 'ui_position'); free = next(i for i in range(1, 9) if i not in pos); p[2] = free if int(p[2]) in pos or q == squads[0] else p[2]
            L[2].append([H('upgrade'), 3, G + u]); forbid(t, riv); [forbid(_own(_rel_any(h.split(':')[-1], 'upgrade')), [G + u]) for h in riv]
            sl = node(st_, 'squad_item_slot_ext', 'num_slots'); assert sl and sl[2] >= 1, (q, sl)
            for e in men(q): j = _man(_bld(child(e[2], 'type')[2].split(':')[-1])); [j['swap'].setdefault(k, v) for k, v in swap.items()]; j['add'] += [x for x in add if x not in j['add']]
            log['ai'].append([_sq_tab(q)[0], 'upgrades (1.8.3)', '', u]); print('    buy', u, q, 'not with', [x.split(':')[-1] for x in riv], 'button', p[2])
        R_.append((iron, title + ': ' + ', '.join(squads), 'hand weapon'))
    def repr_names(e):
        o = set()
        def go(tab):
            for x in tab:
                o.add(rgd.name(x[0]))
                if x[1] in (100, 101): go(x[2])
        if e and isinstance(e[2], list): go(e[2])
        return o
    LMG = 'grenadier_mg42lmg_mp'; GL = 'rear_echelon_m17_rifle_grenade_commander_mp'
    buy(['vplus161_sa_police_squad_mp'], 'mp34', 'smg_mp34_mp', 'assault_grenadier_mp40', 'MP 34 Submachine Guns', 'Two men get an MP 34 for close fights. The others keep their rifles.', 25, {}, ['smg_mp34'], gun_icon('mp40', 2), 2)
    buy(['vplus141_volksgrenadier_squad_mp'], 'vg15', 'auto_rifle_vstg_mp', 'volksgrenadier_mp44_smg_mp', 'VG 1-5 Rifles', 'Two men get the VG 1-5 self-loading rifle, as strong as the StG 44.', 60, {'mp44': ['smg_stg44n', 'rifle_vg15']}, (), gun_icon('stg', 2), 2)
    buy(['vplus141_fallschirmjager_squad_mp'], 'fmw46', 'launcher_flammenwerfer_46_mp', 'pioneer_flamethrower_mp', 'Flammenwerfer 46', 'One man gets the small Flammenwerfer 46. It burns infantry in cover at short range.', 20, {'flamer': ['flame_fmw']}, (), 'Icons_upgrades_icon_upgrade_german_flamethrower')
    buy(['vplus141_grenadier_squad_mp'], 'grb39', 'launcher_granatebusche_39_mp', GL, 'Granatbüchse 39', 'One man gets the Granatbüchse 39, an old anti-tank rifle that now fires rifle grenades.', 40, {'pzb39': ['rifle_pzb39n']})
    buy(['vplus141_assault_officer_squad_luftwaffe_variant_mp'], 'mg15', 'lmg_mg15_mp', LMG, 'MG 15 Light Machine Gun', 'One man gets the MG 15, an aircraft machine gun used on the ground.', 15, {'vickers': ['old_vickers', 'lmg_mg15']}, (), 'Icons_upgrades_icon_upgrade_german_mg42')
    buy(['vplus141_ostruppen_squad_mp'], 'mg30', 'lmg_mg30_mp', LMG, 'MG 30 Light Machine Gun', 'One man gets the MG 30, a light machine gun with a side magazine.', 15, {'mg34': ['old_mg34', 'lmg_mg30']}, (), 'Icons_upgrades_icon_upgrade_german_mg42', off=('ostruppen_mg42_lmg_mp',))
    buy(['vplus141_ostruppen_squad_reserves_mp'], 'zb30', 'lmg_zb_vz_30_mp', LMG, 'ZB-30 Light Machine Gun', 'One man gets the captured Czech ZB-30.', 15, {'bren': ['lmg_bren', 'lmg_zb30']}, (), 'Icons_weapons_weapon_bren', off=('ostruppen_mg42_lmg_mp',))
    buy(['vplus141_penal_battalion_mp'], 'ptrd', 'rifle_anti_tank_ptrd_mp', 'penal_ptrs_41_mp', 'PTRD Anti-Tank Rifle', 'One man gets the single-shot PTRD against light vehicles.', 30, {'ptrs': ['old_ptrs41', 'rifle_ptrd']}, (), 'Icons_upgrades_icon_upgrade_soviet_ptrs_41')
    buy(['vplus141_partisans_rifle_mp'], 'maxtok', 'lmg_maxim_tokarev_mp', 'guard_troop_dp-28_light_machine_gun_mp', 'Maxim-Tokarev Light Machine Gun', 'One man gets the old Maxim-Tokarev light machine gun.', 15, {'m1919a6': ['lmg_maxtok']}, (), 'Icons_upgrades_icon_upgrade_soviet_dp28_lmg')
    buy(['vplus141_conscript_squad_mp'], 'rnm50', 'launcher_naiman_hand_mortar_mp', GL, 'RNM-50 Hand Mortar', 'One man gets the RNM-50, a short launcher that throws grenades farther than an arm can.', 40, {}, ['launcher_piat'], 'Icons_abilities_echelon_rifle_grenade')
    buy([ENG], 'm97', 'rifle_shotgun', 'browning_auto_5_buckshot_shotgun_mp', 'M97 Trench Guns', 'Two men get the M97 shotgun for rooms and trenches.', 25, {'carbine': ['rifle_carbine', 'rifle_trench97']}, (), None, 2)
    buy(['vplus141_paratrooper_squad_support_mp'], 'm18', 'launcher_m18_recoilless_mp', 'm18_recoilless_rifle_heat_mp', 'M18 57mm Recoilless Rifle', 'One man gets the M18 recoilless rifle against vehicles.', 30, {'bazooka': ['launcher_m9', 'launcher_m18']}, (), 'ModIcons_%s_m18recoillessrifleupgradeicon' % G[:-1])
    buy(['vplus141_lieutenant_squad_mp'], 'm1a1', 'launcher_m1a1_bazooka_mp', 'm9_bazooka_mp', 'M1A1 Bazooka', 'One man gets the M1A1 bazooka against vehicles.', 30, {'bazooka': ['launcher_m9', 'launcher_m18']}, (), 'Icons_upgrades_icon_upgrade_aef_m9_bazooka', off=('captain_bazooka_upgrade_mp',))
    buy(['vplus141_tommy_squad_mp'], 'charlton', 'auto_rifle_charlton_mp', 'riflemen_bar_30_06_light_machine_gun_mp', 'Charlton Automatic Rifle', 'One man gets the Charlton, a rifle rebuilt into a light machine gun.', 15, {}, (), 'Icons_upgrades_icon_upgrade_aef_m1918a2_browning')
    buy(['vplus141_tommy_squad_assault_mp'], 'lewis', 'lmg_lewis_gun_mp', 'tommy_lewis_light_machine_gun_mp', 'Lewis Gun', 'One man gets the Lewis light machine gun.', 15, {'dp28': ['lmg_dp28n', 'lmg_lewis']}, (), 'ModIcons_%s_lewislmgitemicon' % G[:-1])
    buy(['vplus141_commando_squad_mp'], 'bren', 'lmg_bren_mk1_mp', 'tommy_bren_light_machine_gun_mp', 'Bren Light Machine Gun', 'One man gets the Bren light machine gun.', 15, {'bren': ['lmg_bren', 'lmg_vb']}, (), 'Icons_weapons_weapon_bren')
    buy(['sapper_squad_mp'], 'vb', 'lmg_vickers_berthier_mp', 'tommy_bren_light_machine_gun_mp', 'Vickers-Berthier Light Machine Gun', 'One man gets the Vickers-Berthier light machine gun.', 15, {'bren': ['lmg_bren', 'lmg_vb']}, (), 'Icons_weapons_weapon_bren')
    roster_1820(split, hand, men, edel, race_is, R_)
    # ---- write the lists ----
    jobs = []
    for r, j in MEN_183.items():
        t = _own(r); an = node(t, 'entity_blueprint_ext', 'animator'); new = 'vplus183_m_' + re.sub(r'^vplus\d+_', '', os.path.basename(r)[:-4]).replace('-', '_'); jobs.append((an[2], new, j)); an[2] = 'armies\\soviet\\soldiers\\at_gun\\' + new
    IRON_LATER.extend([_tree_183, stance_trees_1820, lambda: _men_write(jobs), _cards_write])
    open(os.path.join(REP, 'ironside_assets.csv'), 'w').write('model,used for,kind,source\n' + ''.join('%s,"%s",%s,"Ironside (Edel vers) by Italicstorm, Workshop model pack 3861249410"\n' % x for x in R_)); print('Ironside 1.8.3: %d entries, %d soldiers with a new model list' % (len(R_), len(jobs)))
PIC_183 = {}
SMALL_183 = {'fmw46': 'Icons_weapons_weapon_flamethrower', 'charlton': 'Icons_weapons_weapon_bar', 'rnm50': 'Icons_weapons_weapon_rifle_grenadier', 'bren': 'Icons_weapons_weapon_bren'}
# ---------------- 1.8.4: own paint and own signs for each German army, leaves on the guns, pictures that show ----------------
def _cards_write():
    """The pictures go into a second sheet. Each new name also gets a class of its own in the script part of the file (abc_names.py): without it the game draws nothing (that was wrong in 1.8.3)."""
    import numpy as np, cv2, abc_names
    gp = glob.glob(os.path.join(MOD, 'data', 'ui', 'bin', '*.gfx'))[0]; g = open(gp, 'rb').read(); src = open(glob.glob(os.path.join(IRON, '..', '..', 'data', 'ui', 'bin', '*.gfx'))[0], 'rb').read(); tx = os.path.join(IRON, '..', '..', 'data', 'ui', 'assets', 'textures')
    def tags(b):
        o = 8 + (5 + 4 * (b[8] >> 3) + 7) // 8 + 4
        while o < len(b):
            s = o; h = struct.unpack_from('<H', b, o)[0]; o += 2; t, l = h >> 6, h & 63
            if l == 63: l = struct.unpack_from('<I', b, o)[0]; o += 4
            yield t, s, o, l; o += l
    sub, img, sym = {}, {}, {}
    for t, s, o, l in tags(src):
        if t == 1008: c = struct.unpack_from('<6H', src, o); sub[c[0]] = c[1:]
        elif t == 1009: img[struct.unpack_from('<H', src, o)[0]] = re.findall(rb'\w+_I\d+', src[o:o + l])[0].decode().lower()
        elif t == 76:
            q = o + 2
            for _ in range(struct.unpack_from('<H', src, o)[0]): c = struct.unpack_from('<H', src, q)[0]; e = src.index(b'\0', q + 2); sym[src[q + 2:e].decode('latin1').split('_', 2)[-1]] = c; q = e + 1
    files = {f.lower(): os.path.join(tx, f) for f in os.listdir(tx)}; cache = {}; pics = {}
    for n, new in CARDS_183.items():
        i, x0, y0, x1, y1 = sub[sym[n]]; f = img[i]
        if f not in cache: cache[f] = _dxt5(open(files[f + '.dds'], 'rb').read())
        pics[new] = cache[f][y0:y1, x0:x1].copy()
    for n, p in GUN_PICS_184.items(): i = cv2.imread(os.path.join(HERE, 'uniform_icons', p + '.png'), -1); pics[n] = i if i.shape[2] == 4 else np.dstack([i, np.full(i.shape[:2], 255, np.uint8)])
    W = 1024; x = y = row = 0; place = {}
    for n in sorted(pics, key=lambda n: (-pics[n].shape[0], n)):
        h, w = pics[n].shape[:2]; a, b_ = (w + 7) // 4 * 4, (h + 7) // 4 * 4
        if x + a > W: x = 0; y += row; row = 0
        place[n] = (x, y, x + w, y + h); x += a; row = max(row, b_)
    Hh = 256
    while Hh < y + row: Hh *= 2
    sheet = np.zeros((Hh, W, 4), np.uint8)
    for n, (x0, y0, x1, y1) in place.items(): sheet[y0:y1, x0:x1] = pics[n]
    guid = G[:-1]; T = list(tags(g)); old = open(glob.glob(os.path.join(MOD, 'data', 'ui', 'assets', 'textures', '*_i1.dds'))[0], 'rb').read(128); assert old[84:88] == b'DXT5'
    body = _dxt5_pack(sheet); hd = bytearray(old); struct.pack_into('<2I', hd, 12, Hh, W); struct.pack_into('<I', hd, 20, len(body)); open(os.path.join(MOD, 'data', 'ui', 'assets', 'textures', guid + '_i2.dds'), 'wb').write(bytes(hd) + body)
    ids = {struct.unpack_from('<H', g, o)[0] for t, s, o, l in T if t in (1008, 1009)}; im = max(ids) + 1; k = im + 1
    s9, o9, l9 = next((s, o, l) for t, s, o, l in T if t == 1009); b9 = bytearray(re.sub(rb'(?i)(_i)1(?!\d)', lambda m: m.group(1) + b'2', g[o9:o9 + l9])); struct.pack_into('<H', b9, 0, im); struct.pack_into('<2H', b9, 6, W, Hh)
    tag = lambda t, b: (struct.pack('<H', t << 6 | len(b)) if len(b) < 63 else struct.pack('<HI', t << 6 | 63, len(b))) + bytes(b)
    names = sorted(place); pre = 'ModIcons_%s_' % guid; subs = b''; add = b''
    for n in names: subs += tag(1008, struct.pack('<6H', k, im, *place[n])); add += struct.pack('<H', k) + (pre + n).encode() + b'\0'; k += 1
    s8, o8, l8 = next((s, o, l) for t, s, o, l in T if t == 82); s7, o7, l7 = next((s, o, l) for t, s, o, l in T if t == 76); assert o9 + l9 < s8 < s7
    abc = abc_names.add(g[o8:o8 + l8], (pre + 'm15wpabilityicon').encode(), [(pre + n).encode() for n in names]); root = g.rindex(b'\0\0ModIcons_', o7, o7 + l7) ; assert g[root - 1:root] == b'\0'
    t76 = struct.pack('<H', struct.unpack_from('<H', g, o7)[0] + len(names)) + g[o7 + 2:root] + add + g[root:o7 + l7]
    out = bytearray(g[:o9 + l9] + tag(1009, b9) + g[o9 + l9:s8] + subs + tag(82, abc) + g[o8 + l8:s7] + tag(76, t76) + g[o7 + l7:]); struct.pack_into('<I', out, 4, len(out)); open(gp, 'wb').write(out); print('pictures 1.8.4: %d in the second sheet %d x %d, each with its class' % (len(names), W, Hh))
GUN_PICS_184 = {'vpguns_' + k: 'g_' + k for k in GUN_ICONS_179}   # one gun, two guns: own names, so no unit picture is overdrawn any more
def gun_icon(k, n): return 'ModIcons_%s_vpguns_%s_%d' % (G[:-1], k, n)
_uniform_pictures_183 = uniform_pictures
def uniform_pictures(): return [(n, p) for n, p in _uniform_pictures_183() if not os.path.basename(p).startswith('g_')]   # 1.8.6: the gun pictures live in the second sheet; their old places belong to units (StG picture stood on the SS-Ehrenoffiziere)
LEAF_184 = {   # wheeled anti-tank guns that get leaves: squad -> model with the leaves (German guns have them in their own model)
    'm1_57mm_antitank_gun_mp': 'pc_m1_57', 'brit_6_pounder_at_gun_mp': 'pc_m1_57', 'm5_76mm_antitank_gun_mp': 'pc_m5', 'm1937_53-k_45mm_at_gun_mp': 'pg_sov45_sov', 'm1942_76mm_divisional_gun_zis-3_mp': 'pg_zis3_sov', 'vplus183_zis2_mp': 'pc_zis2', 'vplus183_ob25_mp': 'pc_ob25', 'vplus183_pak38_mp': 'pc_pak38_ost', 'vplus183_okw_pak38_mp': 'pc_pak38_okw',
    'pak36_37mm_at_gun_mp': None, 'pak41_28mm_at_gun_mp': None, 'pak40_75mm_at_gun_mp': None, 'pak40_75mm_at_gun_wg_mp': None, 'raketenwerfer43_88mm_puppchen_antitank_gun_mp': None, 'leichtgeschutz_recoilless_rifle_mp': None,
    # 1.8.5: field guns too, no mortars, machine guns, anti-aircraft guns or turrets
    'pak43_88mm_at_gun_mp': None, 'pak43_88mm_at_gun_westgerman_mp': None, 'vplus150_okw_pak43_88mm_at_gun_mp': None, 'le_ig_18_inf_support_gun_mp': None, 'howitzer_105mm_le_fh18_mp': None, 'okw_howitzer_105mm_le_fh18_mp': None, 'vplus150_okw_howitzer_105mm_le_fh18_mp': None,
    'm1937_152mm_ml_20_artillery_mp': 'pg_ml20_sov', 'm1931_203mm_b-4_howitzer_artillery_mp': 'pg_b4_sov', 'm1_75mm_pack_howitzer_mp': 'pc_pack75', 'vplus182_sfh18_mp': 'pc_sfh18_ost', 'vplus182_okw_sfh18_mp': 'pc_sfh18_okw', 'vplus183_m30_mp': 'pc_m30', 'vplus183_m2a1_mp': 'pc_m2a1',
    'vplus182_m114_mp': 'pc_m114', 'vplus182_bl_55_mp': 'pc_bl55', 'vplus182_bs3_mp': 'pc_bs3', 'vplus182_17_pounder_mp': 'pc_pdr17'}
GUN_184 = {'antitank_75mm_pak40': 'pak40', 'antitank_88mm_pak43': 'pak43', 'artillery_105mm_lefh18': 'lefh18', 'granatwerfer_34': 'grw34', 'west_german_granatwerfer_34': 'grw34', 'antitank_45mm_m1942': 'pak36', 'mortar_120mm_m1938': 'm120', 'm1_81mm_mortar': 'grw36', 'le_ig_18_inf_support_gun': 'leig18', 'raketenwerfer': 'rak43', 'flak_gun_emplacement': 'flak38'}
VEH_184 = 'tiger panther_ausf_g king_tiger_sdkfz_182 jagdtiger sturmtiger hetzer jagdpanzer_iv_sdkfz_162 stug_iii panzer_iv_sdkfz_ausf_i ostwind_flak_panzer brummbar elefant panzer_ii_luchs_sdkfz_123 puma_sdkfz_234 sdkfz_222 sdkfz_250 halftrack halftrack_sdkfz_251 halftrack_sdkfz_251_flak halftrack_sdkfz_251_infrared panzerwerfer opel_blitz sws_halftrack goliath kubelwagen'.split()
def armies_184():
    mod = lambda n: 'armies\\%s\\vehicles\\%s\\%s' % (ART_GUID, n, n); RACE = {'ost': 'german', 'okw': 'west_german'}; base = lambda v: str(v).split(':')[-1]
    # ---- 1. who gets which model: OKW grey, Ostheer dunkelgelb ----
    def look_of(t):
        a = node(t, 'entity_blueprint_ext', 'animator'); s = str(a[2]).replace('/', '\\').lower().split('\\')[-1] if a else ''
        m = re.match(r'vm_(\w+)_(ost|okw)$', s)
        if m and m.group(1) in VEH_184: return a, 'pv_' + m.group(1), m.group(2)
        return (a, 'pg_' + GUN_184[s], None) if s in GUN_184 else (a, None, None)
    rels = sorted({os.path.relpath(p, ATTR).replace('\\', '/') for r in ('german', 'west_german') for p in glob.glob(os.path.join(ATTR, 'ebps', 'races', r, '**', '*.rgd'), recursive=True)} | {r for r in list(added) + list(changed) if re.match(r'ebps/races/(west_)?german/', r)}); army = {}; n = [0, 0, 0, 0]
    for rel in rels:
        if '/soldiers/' in rel or rel not in added and not _ours(rel) and '_mp' not in rel: continue   # base-game files that the pack does not hold stay out
        t = added[rel][1] if rel in added else load(rel); a, k, ar = look_of(t)
        if not k: continue
        q = os.path.basename(rel)[:-4]; ar = ar or ('okw' if re.search(r'okw|_wg_|westgerman|west_german', q) or ('/west_german/' in rel and 'vplus151_ost' not in q) else 'ost'); army[q] = (k, ar, rel); v = mod('%s_%s' % (k, ar)); log['ai'].append([rel, 'animator (1.8.4)', a[2], v]); a[2] = v; n[0] += 1
    # ---- 2. squads that both armies buy: one version for each ----
    def other_ent(q, ar):
        """the same gun or vehicle with the paint of the other army; every value is the original's"""
        k, own, rel = army[q]; new = 'vplus184_%s_%s' % (ar, re.sub(r'^vplus\d+_', '', q)); nr = os.path.dirname(rel) + '/' + new + '.rgd'
        if nr not in added: t = _copy_182(rel, nr); node(t, 'entity_blueprint_ext', 'animator')[2] = mod('%s_%s' % (k, ar)); army[new] = (k, ar, nr); n[1] += 1
        return new
    def race_req(tab, ar):
        rt = node(tab, 'squad_requirement_ext', 'requirement_table')
        if rt and any(rgd.name(e[0]) == 'required_race' for e in rt[2]): return False
        rt[2].append(_req_race(RACE[ar])) if rt else _set_req(tab, [_req_race(RACE[ar])]); return True
    pair = {}; clean = lambda q: re.sub(r'^vplus\d+_(okw_|ost_)?', '', q)
    ents = lambda st: [child(e[2], 'type') for e in _type_list(st) if e[1] in (100, 101) and child(e[2], 'type') and child(e[2], 'type')[2]]
    def sides(st): return {next(k for k, v in RACE.items() if v == child(e[2], 'race')[2]) for e in (node(st, 'squad_requirement_ext', 'requirement_table') or [0, 0, []])[2] if e[1] in (100, 101) and rgd.name(e[0]) == 'required_race' and child(e[2], 'race')[2] in RACE.values()}
    for rel, name, st in list(_squads_169()):   # squads that belong to one army already: their gun gets the paint of that army
        if not re.match(r'sbps/races/(west_)?german/', rel): continue
        s = sides(st); ar = next(iter(s)) if len(s) == 1 else 'okw' if re.search(r'okw|_wg_|westgerman', name) else None
        if not ar: continue
        for e in ents(st):
            q = base(e[2])
            if q in army and army[q][1] != ar: st2 = _own(rel); [x.__setitem__(2, G + other_ent(q, ar)) for x in ents(st2) if base(x[2]) == q]; n[2] += 1
    HQ = {'west_german_hq_mp': 'okw'}   # 1.8.6: german_hq_mp is the headquarters of both armies, so both versions stand in it (before: OKW lost four buttons)
    for bld in ('german_hq_mp', 'west_german_hq_mp', 'dolch_aktionen_mp', 'hintere_panzerwerk_mp', 'schweres_kriegswerk_mp'):
        br = _bld(bld)
        if br not in added: infantry_keep(br)
        items = node(_tab(br) if br in added else load(br), 'spawner_ext', 'spawn_items')[2]
        for it in list(items):
            e = child(it[2], 'squad') if it[1] in (100, 101) else None
            if not e or not e[2]: continue
            q = base(e[2])
            if q == 'vplus141_opel_blitz_squad_mp': items.remove(it); n[3] += 1; continue   # the cargo truck for two squads leaves the game
            r, st = _sq_tab(q); mine = [base(x[2]) for x in ents(st) if base(x[2]) in army]
            if not mine or sides(st) and q not in pair: continue
            own = army[mine[0]][1]; oth = 'okw' if own == 'ost' else 'ost'
            if q not in pair:
                new = 'vplus184_%s_%s' % (oth, clean(q)); nr = os.path.dirname(r) + '/' + new + '.rgd'; t = _copy_182(r, nr); swap = {x: G + other_ent(x, oth) for x in mine}
                for x in ents(t):
                    if base(x[2]) in swap: x[2] = swap[base(x[2])]
                for x in mine: _swap(added[army[base(swap[x])][2]][1], {q: G + new})   # a crew that climbs in again
                race_req(t, oth); race_req(_own(r), own); pair[q] = (new, own)
            new, own = pair[q]
            if HQ.get(bld): e[2] = G + new if HQ[bld] != own else e[2]; continue
            x = copy.deepcopy(it); child(x[2], 'squad')[2] = G + new; items.append(x)
    ae = 'ai_economy/complete/default.rgd'   # the skirmish AI knows the squads by name
    for t in [load(ae)] + ([INFANTRY_OVERLAY[ae][1]] if ae in INFANTRY_OVERLAY else []):
        sq = node(t, 'ai_economy_bag', 'squads')
        for e in list(sq[2]):
            if e[1] in (100, 101) and any(x[1] == 3 and base(x[2]) in pair for x in e[2]):
                ne = copy.deepcopy(e)
                for y in ne[2]:
                    if y[1] == 3 and base(y[2]) in pair: y[2] = G + pair[base(y[2])][0]
                sq[2].append(ne)
    # ---- 3. leaves on the gun ----
    act = next(rgd.load(p)[1] for p in glob.glob(os.path.join(VANILLA_ATTR, 'abilities', '**', '*hunker_down*.rgd'), recursive=True) if b'animator_set_state' in open(p, 'rb').read()); hit = []
    def look(tab):
        for e in tab:
            if e[1] in (100, 101): hit.append(e) if rgd.name(e[0]) == 'animator_set_state' else look(e[2])
    look(act); leaf = copy.deepcopy(hit[0])
    for k, v in (('apply_to_leader_only', False), ('do_action_state_name', 'on'), ('undo_action_state_name', 'off'), ('state_machine_name', 'vplus_leaves'), ('retrigger', True)): child(leaf[2], k)[2] = v
    tip = _loc('The crew puts leaves on the gun. While it stands still for more than 5 seconds: 35% harder to hit, enemies aim at other targets first, hidden on the enemy minimap, and the first shot is 35% more accurate. No effect inside buildings.'); c = [0, 0, 0]; tip_f = _loc('The crew puts leaves on the gun. While it stands still for more than 5 seconds: 35% harder to hit, enemies aim at other targets first, and hidden on the enemy minimap. No effect inside buildings.'); tip_at = tip
    for rel, (_, t) in added.items():
        if not re.search(r'/vplus181_camouflage_(at_)?\d+_mp\.rgd$', rel): continue
        tip = tip_at if '_at_' in rel else tip_f
        b = child(t, 'ability_bag')[2]; ui = child(b, 'ui_info')[2]; child(ui, 'help_text')[2] = tip; child(ui, 'extra_text')[2] = tip; ss = node(b, 'action_list', 'start_self_actions'); x = copy.deepcopy(leaf); _renum([x]); ss[2].insert(0, x)
        def off(tab):
            for e in list(tab):
                if e[1] in (100, 101):
                    if rgd.name(e[0]) == 'change_target_action' and 'spawn_entity' in str([rgd.name(y[0]) for z in e[2] if z[1] in (100, 101) for y in z[2]]): tab.remove(e); c[0] += 1
                    else: off(e[2])
        off(ss[2])
    assert c[0] >= 1, c
    LE = set(LEAF_184) | {'vplus184_%s_%s' % (a_, q) for a_ in RACE for q0 in LEAF_184 for q in (q0, re.sub(r'^vplus\d+_', '', q0))}
    for q, m in LEAF_184.items():
        if m: r = _bld(q); node(_own(r), 'entity_blueprint_ext', 'animator')[2] = mod(m)
    node(_own(_bld('hm-120_38_mortar_mp')), 'entity_blueprint_ext', 'animator')[2] = mod('pg_m120_sov')
    for rel, name, st in list(_squads_169()):
        ab = node(st, 'squad_ability_ext', 'abilities'); old = [e for e in (ab[2] if ab else []) if e[1] == 3 and 'vplus181_camouflage_' in str(e[2])]
        if not old: continue
        if any(base(x[2]) in LE for x in ents(st)): c[1] += 1; continue
        ab = node(_own(rel), 'squad_ability_ext', 'abilities'); ab[2][:] = [e for e in ab[2] if 'vplus181_camouflage_' not in str(e[2])]; c[2] += 1
    # ---- 4. texts: the copies still had a line of the gun they were made from ----
    LINE = [(r'pak38|zis2|17_pounder|bs3|m2_90|flak88', 'Strong against tanks, weak against infantry.'), (r'ob25', 'Strong against infantry and guns.'), (r'mg08|m1917', 'Strong against infantry in the open.'), (r'm30|m2a1|240mm|sfh18|m114|bl_55', 'Long-range artillery. Needs sight of the target.'), (r'su100|su152|black_prince', 'Strong against tanks and buildings.'), (r'gaz67|gmc|m3a1', 'Fast transport. Keep it away from guns.')]; m = 0
    for rel, (_, t) in added.items():
        q = os.path.basename(rel)[:-4]
        if not re.match(r'sbps/.*/vplus18[23]_', rel): continue
        L_ = next((x for p, x in LINE if re.search(p, q)), None)
        if not L_: continue
        for _, inf in _races(t, 'squad_ui_ext'):
            ti = child(inf, 'screen_name')[2]
            for k, v in (('extra_text', _loc(L_)), ('brief_text', ti), ('screen_name_short', ti)):
                e = child(inf, k)
                if e: e[1] = 4; e[2] = v
        m += 1
    p = _sq_tab('vplus141_tommy_squad_mp')[1]; pn = child(next(_races(p, 'squad_ui_ext'))[1], 'portrait_name_summer')[2]; [_put(inf, k, pn) for _, inf in _races(_own(_sq_tab('tommy_smg_squad_mp')[0]), 'squad_ui_ext') for k in ('portrait_name_summer', 'portrait_name_winter')]
    for name, fold in (('c-element_mp', 'ebps'), ('opel_blitz_munitions_aura', 'aura'), ('ammunition_supply_mp', 'upgrade')):   # two pictures that were never in the sheet
        r = _rel_any(name, fold); hits = [0]
        def fix(tab):
            for e in tab:
                if e[1] in (100, 101): fix(e[2])
                elif e[1] == 3 and re.search(r'_(ammoreplenish|belgiangate)$', str(e[2])): e[2] = 'Icons_buildings_building_german_tank_traps' if 'belgian' in e[2] else 'Icons_commander_cmdr_british_resupply_halftrack'; hits[0] += 1
        fix(_own(r)); assert hits[0], name
    assert n[3] == 1; json.dump({'pairs': pair, 'army': {k: v[:2] for k, v in army.items()}}, open('/tmp/armies184.json', 'w'))
    print('1.8.4: %d models painted per army, %d second versions, %d squads with the other paint, %d shared units split, cargo truck out %d; leaves on %d guns, camouflage off %d others; texts %d' % (n[0], n[1], n[2], len(pair), n[3], c[1], c[2], m))
def no_see_through_173():
    """Nobody is drawn see-through any more: the game does that to every unit whose 'camouflage_enable' value is on. It is now off everywhere, snipers and gun crews too. Mines stay hidden."""
    n = 0; names = set()
    def f(tab):
        k = 0
        for e in tab:
            if e[1] in (100, 101):
                if any(y[1] == 3 and y[2] == 'modifiers\\camouflage_enable.lua' for y in e[2]):
                    v = child(e[2], 'value')
                    if v and v[2] > 0: v[2] = 0.0; k += 1
                k += f(e[2])
        return k
    rels = {os.path.relpath(p, r).replace('\\', '/') for r in (ATTR, VANILLA_ATTR) for d in ('sbps', 'ebps', 'abilities', 'upgrade', 'slot_item', 'critical', 'aura', 'commander') for p in glob.glob(os.path.join(r, d, '**', '*.rgd'), recursive=True) if b'camouflage_enable' in open(p, 'rb').read()} | set(added)
    for rel in sorted(rels):
        if 'mine' in os.path.basename(rel): continue
        own = rel in added or os.path.exists(os.path.join(ATTR, rel)); t = added[rel][1] if rel in added else load(rel); k = f(t)
        if k and not own: _renum(t)   # a file of the base game that the pack did not have: its action numbers could meet new ones of the pack
        if k: n += k; names.add(os.path.basename(rel)[:-4]); log['ai'].append([rel, 'camouflage_enable (1.7.3)', 1.0, 0.0])
    for r in INFANTRY_OVERLAY: n += f(INFANTRY_OVERLAY[r][1])
    print('no see-through men 1.7.3: %d places in %d files' % (n, len(names)))
def fixes_169(): soviet_looks_169(); no_hiding_169(); one_page_169(); special_engineers_169(); searchlight_169(); quiet_shells_169()
def orders_161():
    """Commander orders: copies of the assault officer's own order, two minutes long, each with its own effect on infantry nearby. No weapon file is touched."""
    van = lambda p: rgd.load(glob.glob(os.path.join(VANILLA_ATTR, 'aura', '**', p + '.rgd'), recursive=True)[0])[1]
    def mod(tab, ref):
        for y in tab:
            if y[1] in (100, 101):
                if any(z[1] == 3 and z[2] == 'modifiers\\' + ref + '.lua' for z in y[2]): return y
                r = mod(y[2], ref)
                if r: return r
    sup = mod(van('officer_suppression_resist_mp'), 'received_suppression_squad_modifier'); dmg = mod(van('command_tank_defensive'), 'received_damage_modifier'); assert sup and dmg
    E = {'political_command': ('Rally the Troops', 'For 2 minutes infantry near the leadership is harder to pin, aims better and reloads faster.', [('accuracy_weapon_modifier', 1.15), ('reload_weapon_modifier', .85), (sup, .7)]),
         'guard_command': ('Hold the Line', 'For 2 minutes infantry near the guards takes 15% less damage and is much harder to pin.', [(dmg, .85), (sup, .6)]),
         'ss_command': ('Attack Order', 'For 2 minutes infantry near the general shoots and reloads about a quarter faster. Damage per shot stays the same.', [('cooldown_weapon_modifier', .75), ('reload_weapon_modifier', .75)]),
         'wehrmacht_command': ('Field Orders', 'For 2 minutes infantry near the general hits more often and reloads faster.', [('accuracy_weapon_modifier', 1.2), ('reload_weapon_modifier', .8)])}
    out = {}
    for key, (title, text, ef) in E.items():
        r0 = 'aura/officer_inspire.rgd'; t0 = added[r0][1] if r0 in added else load(r0); d0 = added[r0][0] if r0 in added else rgd.load(os.path.join(ATTR if os.path.exists(os.path.join(ATTR, r0)) else VANILLA_ATTR, r0))[0]
        a = copy.deepcopy(t0); _renum(a); child(a, 'pbgid')[2] = new_id(); an = 'vplus161_%s_aura' % key; ac = node(a, 'aura_bag', 'actions')[2]
        am = [x for x in ac if x[1] in (100, 101) and child(x[2], 'modifiers')]; assert len(am) == 1; ms = child(am[0][2], 'modifiers')[2]; new = []
        for m, v in ef:
            m = copy.deepcopy(mod(ms, m) if isinstance(m, str) else m); child(m[2], 'value')[2] = v
            for k, z in (('exclusive', True), ('modifier_id', 'vplus161_' + key)):
                if child(m[2], k): child(m[2], k)[2] = z
            new.append(m)
        ms[:] = new; ac[:] = am; added['aura/' + an + '.rgd'] = (d0, a)
        r, t = _vanilla_copy('assault_officer_inspiration', 'abilities', 'vplus161_' + key + '_order'); b = child(t, 'ability_bag')[2]; child(b, 'duration_time')[2] = 120.0; child(b, 'recharge_time')[2] = 240.0; child(b, 'requirements')[2] = []
        ui = child(b, 'ui_info')[2]
        for k, v in (('screen_name', title), ('help_text', text), ('brief_text', text), ('extra_text', 'Lasts 2 minutes, ready again after 4.')): e = child(ui, k); e[1] = 4; e[2] = _loc(v)
        ta = node(b, 'action_list', 'start_self_actions', 'timed_action')[2]; child(ta, 'duration')[2] = 120.0; au = node(ta, 'subactions', 'add_aura', 'aura'); assert au[2].split(':')[-1] == 'officer_inspire'; au[2] = G + an
        out[key] = G + 'vplus161_' + key + '_order'
    return out
def choices_161():
    """Rifle squads choose one of three: MP 40, StG 44 or scoped G43. The guns are the ones V+ already uses; the choice fills the squad's weapon slots, so the others are closed."""
    def item(src, n, size, gun=None):
        r, t = _vanilla_copy(src, 'slot_item', n); b = child(t, 'slot_item_bag')[2]; child(b, 'slot_size')[2] = size
        w = node(b, 'weapon', 'weapon')
        if gun:   # written exactly as V+'s own recon soldier has it
            hp = node(load(_ebps_rel('jaeger_light_infantry_recon')), 'combat_ext', 'hardpoints')[2]; w[2] = next(child(x[2], 'weapon')[2] for h in hp for x in node(h[2], 'weapon_table')[2] if str(child(x[2], 'weapon')[2]).split(':')[-1] == gun)
        return G + n
    KIND = {'mp40': ('MP 40 Submachine Guns', 'The squad gets five MP 40. Strong up close, weak from far away.', gun_icon('mp40', 1), 45.0, 'volksgrenadier_mp40_item_mp', None, 5, 3),
            'stg44': ('StG 44 Assault Rifles', 'Two men get an StG 44.', gun_icon('stg', 1), 60.0, 'volksgrenadier_mp44_item_mp', None, 2, 4),
            'recon': ('Recon Rifles', 'Two men get a G43 with a scope. Good from far away.', 'Icons_upgrades_icon_upgrade_german_jaeger_infantry_package', 60.0, 'jaeger_light_recon_g43', 'g43_rifle_scoped_mp', 2, 5)}
    up = {}
    for k, (title, text, icon, muni, src, gun, cnt, pos) in KIND.items():
        rest = item(src, 'vplus161_%s_item' % k, 0.0, gun)
        for slots in (1, 2):
            lead = item(src, 'vplus161_%s_item_%d' % (k, slots), float(slots), gun); r, t = _vanilla_copy('volks_stg44_upgrade', 'upgrade', 'vplus161_%s_%d' % (k, slots)); b = child(t, 'upgrade_bag')[2]; ui = child(b, 'ui_info')[2]
            for kk, v in (('screen_name', title), ('help_text', text), ('extra_text', 'The special of this squad.')): e = child(ui, kk); e[1] = 4; e[2] = _loc(v)
            if icon: child(ui, 'icon_name')[2] = icon
            child(ui, 'hotkey_name')[2] = ''; ac = child(b, 'actions'); tm = ac[2][0]; ac[2][:] = []
            for j in range(cnt): x = copy.deepcopy(tm); child(x[2], 'slot_item')[2] = lead if j == 0 else rest; ac[2].append(x)
            _renum(ac[2]); node(b, 'time_cost', 'cost', 'munition')[2] = muni; child(b, 'ui_position')[2] = pos
            rq = child(b, 'requirements'); rq[2][:] = [x for x in rq[2] if rgd.name(x[0]) == 'required_slot_item_size']; assert len(rq[2]) == 1; child(rq[2][0][2], 'required_free_slot_size')[2] = float(slots); up[k, slots] = G + 'vplus161_%s_%d' % (k, slots)
    for q in ('vplus141_grenadier_squad_mp', 'vplus141_ostruppen_squad_mp', 'vplus141_ostruppen_squad_reserves_mp', 'vplus141_volksgrenadier_squad_mp', 'vplus141_obersoldaten_squad_mp', 'vplus141_jaeger_officer_squad_mp', 'vplus161_sa_police_squad_mp'):
        _, t = _sq_tab(q); n = int(node(t, 'squad_item_slot_ext', 'num_slots')[2]); ue = child(t, 'squad_upgrade_ext')
        if not ue: ue = copy.deepcopy(child(_sq_tab('vplus141_grenadier_squad_mp')[1], 'squad_upgrade_ext')); child(ue[2], 'upgrades')[2][:] = []; t.append(ue)
        L = child(ue[2], 'upgrades'); L[2][:] = [x for x in L[2] if str(x[2]).split(':')[-1] not in ('volks_stg44_upgrade', 'volks_cqc_upgrade')]   # waited for a truck upgrade that V+ does not have
        L[2].append([H('upgrade'), 3, up[RO.CHOICE[q], n]])   # 1.7.9: one package per squad
        log['ai'].append([q, 'squad_upgrade_ext (1.6.1)', '', RO.CHOICE[q]])
def ss_squad_153():
    """OKW: SS and SA squads, Ostheer: Heer squads, on their own page of the infantry building. Every soldier is a copy of the pack's Waffen-SS Stormtrooper (same
    health, armour and behaviour) with a weapon file the pack already has and the price of the pack's own soldier with that weapon. No weapon or damage value is touched."""
    if not UNIFORMS: return
    er = _ebps_rel('ss_stormtrooper_mp'); sr = _src_rel('ss_stormtrooper_section_mp'); made = {}
    aura = child(node(load(_ebps_rel('officer_mp')), 'action_apply_ext', 'actions')[2], 'add_aura'); assert child(aura[2], 'aura')[2].endswith(':officer_inspire')   # the pack's own officer aura
    def man(model, gun, general, solo):
        n = 'vplus153_%s_%s%s_mp' % (model, GUN_153[gun].replace(' ', '').lower(), '_solo' if solo else '_general' if general else '')
        if n in made: return n
        et = _copy_file(er, os.path.dirname(er) + '/' + n + '.rgd', True)
        a = node(et, 'entity_blueprint_ext', 'animator'); m = 'armies\\%s\\soldiers\\%s\\%s' % (UNIFORM_GUID, model, model); log['ai'].append([n, 'entity_blueprint_ext/animator (own uniform)', a[2], m]); a[2] = m
        hp = node(et, 'combat_ext', 'hardpoints')[2]; w = node(hp[0][2], 'weapon_table')[2]; assert len(hp) == 1 and len(w) == 1
        assert glob.glob(os.path.join(ATTR, 'weapon', '**', gun + '.rgd'), recursive=True), gun
        child(w[0][2], 'weapon')[2] = G + gun
        ov = [x for x in node(et, 'action_apply_ext', 'actions')[2] if x[1] == 100 and rgd.name(x[2][0][0]) and any(y[2] == 'action\\override_weapon_target_prereq_action.lua' for y in x[2])]; assert len(ov) == 1
        t_ = [y for y in ov[0][2] if y[2] == G + 'stg44_elite_carbine_mp']; assert len(t_) == 1; t_[0][2] = G + gun   # the setting for his own weapon, not the StG 44
        if gun in UPGRADE_153:   # these guns have their own rule for what they shoot at (Panzerschreck: vehicles only): the one of the pack's upgrade
            uf = glob.glob(os.path.join(ATTR, 'upgrade', '**', UPGRADE_153[gun] + '.rgd'), recursive=True); assert len(uf) == 1
            uo = [x for x in node(load(os.path.relpath(uf[0], ATTR)), 'upgrade_bag', 'actions')[2] if x[1] == 100 and any(y[2] == 'action\\override_weapon_target_prereq_action.lua' for y in x[2])]; assert len(uo) == 1 and any(str(y[2]).split(':')[-1] == gun for y in uo[0][2]), gun
            keep = [y for y in ov[0][2] if y[0] == 0x3251a3ee]; new = [y for y in copy.deepcopy(uo[0][2]) if y[0] != 0x3251a3ee]
            for y in new:
                if str(y[2]).split(':')[-1] == gun: y[2] = G + gun
            ov[0][2][:] = keep + new
        if gun == LUGER: child(node(w[0][2], 'heading')[2], 'z')[2] = 0.25   # as the pack's officer
        if solo:
            a_ = copy.deepcopy(aura)
            def ids(tb):
                for y in tb:
                    if y[1] == 1 and y[0] == 0x3251a3ee: y[2] = new_action_id()
                    elif y[1] in (100, 101): ids(y[2])
            ids(a_[2]); node(et, 'action_apply_ext', 'actions')[2].append(a_)
        dc = node(load(_ebps_rel(PRICE_153[gun])), 'cost_ext', 'time_cost', 'cost')[2]; ec = node(et, 'cost_ext', 'time_cost', 'cost')[2]
        more = 0.0
        if gun in UPGRADE_153:
            uc = glob.glob(os.path.join(ATTR, 'upgrade', '**', UPGRADE_153[gun] + '.rgd'), recursive=True); assert len(uc) == 1; more = _upgrade_munition(load(os.path.relpath(uc[0], ATTR)))
        for k in ('manpower', 'munition'): child(ec, k)[2] = child(dc, k)[2] + (more if k == 'munition' else 0.0) + (GENERAL_EXTRA if general and k == 'manpower' else 0.0)
        made[n] = [child(ec, k)[2] for k in ('manpower', 'munition')]; return n
    show = _flag('page_uniforms'); names = collections.defaultdict(list); costs = []
    for race, page, q, face, title, text, men, general in SQUADS_153:
        nn = 'vplus153_%s_squad_mp' % q; nt = _copy_file(sr, os.path.dirname(sr) + '/' + nn + '.rgd', True); names[race, page].append(nn)
        rt = node(nt, 'squad_requirement_ext', 'requirement_table')
        rt[2][:] = [_req_race(race), _req_flag(show, True, 'display')]
        if general:   # the base game's own rule of the USF Captain and Major
            rt[2].append([H('required_squad'), 100, [[H('$REF'), 3, 'requirements\\required_squad.lua'], [H('max_squad_cap'), 0, 1.0], [H('squad_name'), 3, G + nn], [H('reason'), 3, 'usage']]])
        ul = node(nt, 'squad_loadout_ext', 'unit_list'); tm = copy.deepcopy(ul[2][0]); ul[2][:] = []; mp = mu = 0
        for k, (model, gun, c) in enumerate(men):
            n = man(model, gun, general == 'solo' and k == 0, general == 'solo' and k == 0); e = copy.deepcopy(tm); child(e[2], 'type')[2] = G + n; child(e[2], 'num')[2] = float(c); ul[2].append(e); mp += c * made[n][0]; mu += c * made[n][1]
        if q.startswith('sa_'): ab = node(nt, 'squad_ability_ext', 'abilities'); ab[2][:] = [x for x in ab[2] if str(x[2]).split(':')[-1] not in SA_NO_ABILITY]
        up = node(nt, 'squad_upgrade_ext', 'upgrades'); assert [str(x[2]).split(':')[-1] for x in up[2]] == ['pioneer_flamethrower_mp']; up[2][:] = []   # no flamethrower for these uniforms
        for e in node(nt, 'squad_ui_ext', 'race_list')[2]: child(e[2], 'ext_key')[2] = race
        name, tx = _loc(title), _loc(text); pic = 'ModIcons_%s_' % G[:-1]
        for _, inf in _races(nt, 'squad_ui_ext'):
            for k, v in (('screen_name', name), ('help_text', tx)): e = child(inf, k); e[1] = 4; e[2] = v
            child(inf, 'icon_name')[2] = pic + PICS_153[face]
            for k in ('portrait_name_summer', 'portrait_name_winter'): child(inf, k)[2] = pic + PORTRAITS_153[race][0]
        costs.append('%s %d/%d' % (title, mp, mu))
    post = POSTS['german']; done = collections.defaultdict(set)
    for t in [load(post)] + ([INFANTRY_OVERLAY[post][1]] if post in INFANTRY_OVERLAY else []):
        items = node(t, 'spawner_ext', 'spawn_items')[2]; tmpl = copy.deepcopy(items[0])
        for e in items:   # the standard squads are shown while the uniform page is closed
            n = (child(e[2], 'squad')[2] or '').split(':')[-1]; _, st = _sq_tab(n); rq = node(st, 'squad_requirement_ext', 'requirement_table')
            rc = [child(x[2], 'race')[2] for x in (rq[2] if rq else []) if rgd.name(x[0]) == 'required_race']; assert len(rc) == 1, (n, rc)
            if n in done[rc[0]]: continue
            _add_req(st, [_req_flag(show, False, 'display')]); done[rc[0]].add(n)
        for (race, page), nl in names.items():
            for i, nn in enumerate(nl): ne = copy.deepcopy(tmpl); child(ne[2], 'squad')[2] = G + nn; child(ne[2], 'ui_position')[2] = SLOTS[i]; items.append(ne)
    assert len(done['west_german']) == 5 and len(done['german']) == 9, done
    btn = []
    for race, what in (('west_german', 'V+ squads'), ('german', 'V+ squads')):
        btn += [_button('uniforms_open_' + race, 33, 'special', 'Show ' + what, 'Opens the list of ' + what + '.', [(show, False)], show, True, race),
                _button('uniforms_close_' + race, 33, 'standard', 'Show standard infantry', 'Goes back to the standard infantry.', [(show, True)], show, False, race)]
    _give_abilities(post, btn)
    ae = 'ai_economy/complete/default.rgd'   # the AI keeps building the standard infantry
    for t in [load(ae)] + ([INFANTRY_OVERLAY[ae][1]] if ae in INFANTRY_OVERLAY else []):
        sq = node(t, 'ai_economy_bag', 'squads')
        for n in sum(names.values(), []): sq[2].append([H('squad_utility'), 100, [[H('per_unit_scale'), 0, 0.0], [H('blueprint'), 3, G + n], [H('utility_random_range_offset'), 0, -1.0], [H('utility'), 0, 0.0], [H('per_unit_scale_historical'), 0, 0.0]]])
    print('own uniforms: %d squads, %d soldiers (manpower/munitions):' % (len(SQUADS_153), len(made)), ', '.join(costs))
BASE_DONE_152 = []
HE_DONE_152 = []
def _rolls(t):
    """(unit type, random_actions table) of every on_penetrated roll of a weapon against vehicles."""
    a = node(t, 'weapon_bag', 'damage', 'on_penetrated_actions'); out = []
    for ra in (a[2] if a else []):
        if ra[1] not in (100, 101): continue
        ut = node(ra[2], 'requirement_table', 'required_unit_type', 'unit_type'); at = child(ra[2], 'action_table')
        if ut and ut[2] in ('heavy_vehicle', 'light_vehicle') and at:
            out += [(ut[2], child(x[2], 'random_actions')) for x in at[2] if x[1] in (100, 101) and rgd.name(x[0]) == 'random_action']
    return out
def gun_rolls_152():
    """Every penetrating hit of a cannon may knock the vehicle out by itself. The original gives 'crew abandons', 'destroyed', 'brews up' and 'explodes' the same chance
    (2% to 11% each, by calibre). The chance that something happens stays the gun's own; the share of each result now depends on the gun: small guns mostly
    leave an abandoned vehicle, the biggest ones explode it more often, abandoned stays the most likely."""
    cat = {}
    for m, (c, o) in GUNS_152.items():
        k = 'auto' if c.startswith('auto') else 'light' if c in ('light', 'taper28') else 'medium' if c in ('medium', 'taper55') else 'huge' if c in ('huge', 'elefant') else 'big'
        for x in (m,) + o: cat[x] = k
    done = 0; fixed = []
    row = {}   # the 'crew abandons' entry of another gun
    def crit_of(e):
        r = []
        def f(tab):
            for y in tab:
                if y[1] in (100, 101): f(y[2])
                elif rgd.name(y[0]) == 'critical': r.append(str(y[2]).split(':')[-1])
        f(e[2]); return r
    for name, k in sorted(cat.items()):
        rel = _w_rel(name)
        if not rel: continue
        A, D, B, E = ROLL_152[k]
        for ut, ra in _rolls(load(rel)):
            ent = [(e, child(e[2], 'weight'), crit_of(e)) for e in ra[2] if e[1] in (100, 101)]
            has = [c[0] for _, _, c in ent if c]
            if not ({'vehicle_abandon', 'vehicle_destroy'} & set(has)): continue
            if 'vehicle_abandon' not in has:   # ten guns of the original still have the base game's 'driver killed, rolls on' here, where its 70 other guns have 'crew abandons'
                old = next((e for e, _, c in ent if c and c[0] == 'vehicle_out_of_control_slow'), None)
                if old is None or 'vehicle_destroy' not in has: continue
                if not row:
                    for _, r2 in _rolls(load(_w_rel('m5_76mm_at_gun_mp'))):
                        for e in r2[2]:
                            if e[1] in (100, 101) and 'vehicle_abandon' in crit_of(e): row.setdefault(0, copy.deepcopy(e))
                new = copy.deepcopy(row[0]); child(new[2], 'weight')[2] = child(old[2], 'weight')[2]; _renum([new]); ra[2][ra[2].index(old)] = new; fixed.append(name)
                ent = [(e, child(e[2], 'weight'), crit_of(e)) for e in ra[2] if e[1] in (100, 101)]
            want = {'vehicle_abandon': A, 'vehicle_destroy': D, 'vehicle_destroy_brew_up': B, 'vehicle_universal_carrier_flamethrower_explode': E}
            res = [(w, c[0]) for _, w, c in ent if c and (c[0] in want or c[0] == 'vehicle_out_of_control_slow')]
            if sum(c in want for _, c in res) > 1: sh = [want.get(c, 0) for _, c in res]
            else: sh = [w[2] for w, _ in res]   # only 'crew abandons' (with 'driver killed, rolls on'): the original's own shares
            ids = {id(w) for w, _ in res}; rest = [w for _, w, c in ent if id(w) not in ids]; r0 = sum(w[2] for w in rest)
            def fill(target, chance):
                """write the weights for one chance into a copy (or the table itself)"""
                e2 = [child(e[2], 'weight') for e in target[2] if e[1] in (100, 101)]; it = iter(e2)
                for (e, w, c), x in zip(ent, e2):
                    x[2] = type(x[2])(round(10000 * chance * sh[[id(q) for q, _ in res].index(id(w))] / sum(sh))) if id(w) in ids else type(x[2])(round(10000 * (1 - chance) * w0[id(w)] / r0))
            w0 = {id(w): w[2] for w in rest}
            if k == 'auto':   # autocannons fire up to 9 rounds in 2 seconds: the original's 2 to 7% per round ended a tank within seconds
                if ut == 'heavy_vehicle': fill(ra, 0.01); done += 1
                elif len(res) > 1: fill(ra, sum(w[2] for w, _ in res) / sum(w[2] for _, w, _ in ent)); done += 1
                continue
            if ut == 'light_vehicle': fill(ra, KNOCKOUT_152[k][0]); done += 1; continue
            # tanks and armoured cars: one roll per class instead of one for everything with the 'heavy_vehicle' type
            t = load(rel); acts = node(t, 'weapon_bag', 'damage', 'on_penetrated_actions')
            host = next(x for x in acts[2] if x[1] in (100, 101) and child(x[2], 'action_table') and any(y[1] in (100, 101) and child(y[2], 'random_actions') is ra for y in child(x[2], 'action_table')[2]))
            table = child(host[2], 'action_table')[2]; roll = next(y for y in table if y[1] in (100, 101) and child(y[2], 'random_actions') is ra)
            for cl, chance in zip(CLASSES_152[1:], KNOCKOUT_152[k]):
                h = copy.deepcopy(host); q = copy.deepcopy(roll); child(h[2], 'action_table')[2] = [q]; fill(child(q[2], 'random_actions'), chance)
                rt = child(h[2], 'requirement_table')[2]; one = next(y for y in rt if rgd.name(y[0]) == 'required_unit_type')
                if cl == 'm5_halftrack':   # 222, Greyhound, Ostheer Puma: half-track class with the tank type. Half-tracks themselves have the 'light_vehicle' roll above
                    two = copy.deepcopy(one); rt.append(two); child(two[2], 'unit_type')[2] = cl
                else: child(one[2], 'unit_type')[2] = cl
                _renum([h]); acts[2].append(h); done += 1
            table.remove(roll)
        log['ai'].append([rel, 'chance per penetrating hit to end the vehicle at once, by vehicle class (1.5.2)', 'one chance for every tank', ' / '.join('%g%%' % (100 * x) for x in KNOCKOUT_152[k]) if k != 'auto' else '1% on tanks'])
    for name, twin in BASE_DONE_152:   # the base-game guns roll like their V+ twin (vehicles only)
        t, w = load(_w_rel(name)), load(_w_rel(twin)); a, src = node(t, 'weapon_bag', 'damage', 'on_penetrated_actions'), node(w, 'weapon_bag', 'damage', 'on_penetrated_actions')
        if not a or not src: continue
        for ra in src[2]:
            ut = node(ra[2], 'requirement_table', 'required_unit_type', 'unit_type') if ra[1] in (100, 101) else None
            if ut and ut[2] in ('heavy_vehicle', 'light_vehicle') + CLASSES_152: c = copy.deepcopy(ra); _renum([c]); a[2].append(c)
    print('gun hit rolls: %d; crew abandons added: %s' % (done, sorted(set(fixed))))
BLANK_BADGE = 'DATA:\\art\\armies\\common\\badges\\badge_blank_dif'   # the game's own empty badge picture
def badges_161():
    """whatever decal a player has equipped, the vehicles show their army's own signs"""
    if not UNIFORMS: return
    # 1.7.6: the game paints this sheet with the player's colour, stripes and signs alike. So it is empty now; the signs are parts of the vehicles with fixed colours (marks_176)
    N = ('german', 'west_german', 'aef', 'soviet', 'british'); P = lambda a: 'DATA:\\art\\armies\\common\\badges\\badge_blank_dif'; n = [0, 0, 0]
    def find_(tab, key, o):
        for e in tab:
            if e[1] in (100, 101): find_(e[2], key, o)
            elif rgd.name(e[0]) == key: o.append(e)
        return o
    for a in N:
        rel = 'army/%s.rgd' % a; h = find_(load(rel), 'badge_path', []); assert len(h) == 1, rel; log['ai'].append([rel, 'badge_path (1.7.4)', h[0][2], P(a)]); h[0][2] = P(a); n[0] += 1
    for f in sorted(glob.glob(os.path.join(VANILLA_ATTR, 'vehicle_decal', '*.rgd'))):
        rel = 'vehicle_decal/' + os.path.basename(f); t = load(rel); r = [e[2] for e in find_(t, 'race', [])]; h = find_(t, 'decal_name', []); assert len(h) == 1 and r, rel
        v = P(r[0]); log['ai'].append([rel, 'decal_name (1.7.4)', h[0][2], v]); h[0][2] = v; n[1 if len(r) == 1 else 2] += 1
    assert n == [5, 15, 4], n; print('no signs in player colour 1.7.6: %d armies, %d decals, %d shared decals' % tuple(n))
def no_decals_152():
    """Vehicle decals are one badge picture per player: the army's own (army/<army>.rgd, badge_path) or the decal the player equipped (vehicle_decal/*.rgd, decal_name).
    All of them point to the game's empty badge. Skins, camouflage, dirt and damage textures are other files and stay."""
    n = [0, 0]
    for f in sorted(glob.glob(os.path.join(ATTR, 'army', '*.rgd'))):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel); found = []
        def walk_(tab):
            for e in tab:
                if e[1] in (100, 101): walk_(e[2])
                elif rgd.name(e[0]) == 'badge_path': found.append(e)
        walk_(t)
        for e in found: log['ai'].append([rel, 'badge_path (no vehicle decals, 1.5.2)', e[2], BLANK_BADGE]); e[2] = BLANK_BADGE; n[0] += 1
    for f in sorted(glob.glob(os.path.join(VANILLA_ATTR, 'vehicle_decal', '*.rgd'))):
        rel = 'vehicle_decal/' + os.path.basename(f); t = load(rel); found = []
        def walk2(tab):
            for e in tab:
                if e[1] in (100, 101): walk2(e[2])
                elif rgd.name(e[0]) == 'decal_name': found.append(e)
        walk2(t)
        for e in found: log['ai'].append([rel, 'decal_name (no vehicle decals, 1.5.2)', e[2], BLANK_BADGE]); e[2] = BLANK_BADGE; n[1] += 1
    if n != [5, 19]: raise SystemExit('1.5.2: decals %s' % n)
    print('decals off: %d armies, %d decal items' % tuple(n))
def _act(ref, *fields):
    return [H(ref), 100, [[0x3251a3ee, 1, new_action_id()], [H('$REF'), 3, 'action\\%s.lua' % ref]] + [list(x) for x in fields]]
def _set_state(machine, state):
    return _act('animator_set_state', (H('state_machine_name'), 3, machine), (H('do_action_state_name'), 3, state), (H('undo_action_state_name'), 3, ''), (H('retrigger'), 2, False), (H('apply_to_leader_only'), 2, False))
DEATHS_151 = os.environ.get('VPLUS_DEATHS_151', '0') == '1'   # off since 1.5.2: the original's own death animation, wreck, fire and explosion are back
def deaths_151():
    """Wrecks without an explosion, for real. The blast, fire and sound are part of the vehicle MODEL: it plays them whenever it gets the event 'death',
    and the game sends that event for every death (health_ext/death_event_name). The death types of 1.4.x / 1.5.0 could not change that; on newer
    models 'default' even is the big explosion. Now the vehicles send 'fake_wreck' (the model's own wreck without a blast) and the killing blow decides:
    wreck = hatches open, wreck model, smoke and one small fire; explosion = the 'death' event, exactly the game's own explosion."""
    if not DEATHS_151: return
    n = 0
    for rel, t in _all_tabs():
        if not rel.startswith('ebps/'): continue
        cr = node(t, 'health_ext', 'criticals'); ev = node(t, 'health_ext', 'death_event_name')
        if not cr or not ev or str(ev[2]).lower() != 'death': continue
        names = []
        def f(tab):
            for e in tab:
                if e[1] in (100, 101): f(e[2])
                elif isinstance(e[2], str) and 'vehicle_destroy' in e[2]: names.append(e[2].split(':')[-1])
        f(cr[2])
        if not {'vehicle_destroy_no_abandon', 'vehicle_destroy_brewup_no_abandon'} & set(names): continue
        ev[2] = 'fake_wreck'; n += 1; log['ai'].append([rel, 'health_ext/death_event_name (no built-in explosion, 1.5.1)', 'death', 'fake_wreck'])
    def acts(c): 
        r = next(os.path.relpath(h, ATTR).replace('\\', '/') for h in glob.glob(os.path.join(ATTR, 'critical', '**', c + '.rgd'), recursive=True)); return r, node(load(r), 'critical_bag', 'actions')
    r, a = acts('vehicle_destroy_no_abandon'); child(node(a[2], 'make_wreck_action')[2], 'death_type')[2] = 'default'
    a[2][:0] = [_set_state('abandon_state', 'abandoned'), _set_state('damage_state', 'wreck')]; log['ai'].append([r, 'wreck: wreck model, smoke, no explosion (1.5.1)', '', ''])
    r, a = acts('vehicle_make_wreck'); a[2][:0] = [_set_state('damage_state', 'wreck')]
    for c in ('vehicle_destroy_brewup_no_abandon', 'vehicle_destroy_brew_up', 'vehicle_destroy', 'vehicle_universal_carrier_flamethrower_explode'):
        r, a = acts(c); k = 0
        def g(tab):
            nonlocal k
            for i, e in enumerate(list(tab)):
                if e[1] not in (100, 101): continue
                if rgd.name(e[0]) == 'make_wreck_action':
                    child(e[2], 'death_type')[2] = 'default'; tab.insert(tab.index(e), _act('animator_set_event', (H('event_name'), 3, 'death'))); k += 1
                else: g(e[2])
        g(a[2]); log['ai'].append([r, 'explosion: the model\'s own death event (1.5.1)', '', k])
        if not k: raise SystemExit('1.5.1: %s has no wreck action' % c)
    print('deaths: %d vehicles send fake_wreck, only the explosion entry sends death' % n)
SELF_BUILD = ('bereich_festung_mp', 'dolch_aktionen_mp', 'hintere_panzerwerk_mp', 'schweres_kriegswerk_mp', 'barracks_mp', 'weapon_support_center_mp', 'motorpool_mp', 'tank_depot_mp',
              'rifle_command_mp', 'company_weapons_pool_mp', 'armored_rifle_command_mp', 'armor_command_mp', 'brit_forward_hq_mp', 'british_building_1_mp', 'british_building_2_mp', 'communications_tower_mp')
TECH_SELF_BUILD = os.environ.get('VPLUS_TECH_SELF_BUILD', '0') == '1'
def tech_self_build_151():
    """Tech buildings hung at 100% (with CheatCommands' instant construction, which cuts the 15 seconds to 2.7). A building that only its engineers can
    finish hangs when they stop at that moment. The base game's OKW trucks and British buildings finish themselves (self_construct); now these do too."""
    if not TECH_SELF_BUILD: return   # as in the original: engineers have to stay and build
    k = 0
    for n in SELF_BUILD + (USF_INF_BLD, BRIT_T3):
        r = _bld(n)
        for t in [_tab(r)] + ([INFANTRY_OVERLAY[r][1]] if r in INFANTRY_OVERLAY else []):
            e = node(t, 'construction_ext', 'self_construct'); log['ai'].append([r, 'construction_ext/self_construct (1.5.1)', e[2], True]); e[2] = True; k += 1
    print('tech buildings that finish themselves: %d' % k)
def sws_151():
    """sWS half-track: all three headquarters can always be deployed (the third one waited for another to stand first), also by the plain sWS unit."""
    A = ('construct_infantry_barracks', 'construct_armored_infantry_command', 'construct_tank_command'); d = 'abilities/west_german/modal_ability/'
    for a in A:
        rq = node(load(d + a + '.rgd'), 'ability_bag', 'requirements')
        rq[2][:] = [e for e in rq[2] if rgd.name(e[0]) != 'required_any_in_list'] + [_req_race_r('west_german')]
        log['ai'].append([d + a + '.rgd', 'requirements: always for OKW, one of each (1.5.1)', '', ''])
    r = _src_rel('sws_halftrack_squad_mp')
    for t in [load(r)] + ([INFANTRY_OVERLAY[r][1]] if r in INFANTRY_OVERLAY else []):
        ab = node(t, 'squad_ability_ext', 'abilities'); tm = ab[2][0]; have = {str(e[2]).split(':')[-1] for e in ab[2]}
        for a in A:
            if a not in have: ab[2].append([tm[0], tm[1], a])
    log['ai'].append([r, 'deploys the three OKW headquarters (1.5.1)', '', ''])
FORT_MENU = 'vplus151_special_defences'
TECH_GER = ('bereich_festung_mp', 'dolch_aktionen_mp', 'hintere_panzerwerk_mp', 'schweres_kriegswerk_mp')
SPECIAL_ITEMS = {'ost': [(12, 'vplus151_ost_concrete_bunker_mp'), (13, 'vplus151_ost_repair_bunker_mp')], 'okw': [(12, 'vplus151_okw_bunker_mp'), (13, 'vplus151_okw_mortar_pit_mp')],
                 'usf': [(11, 'vplus151_usf_fighting_position_mp')], 'sov': [(12, 'vplus151_sov_repair_station_mp'), (33, 'vplus151_sov_garrison_nest_mp')], 'ukf': [(31, 'vplus151_brit_mortar_pit_mp')]}
def special_engineers_151():
    """The second engineer squad of every faction: the whole build menu of the regular engineers plus buildings only this squad has. Ostheer, OKW and USF
    get them in a third menu (own construction_menu file, the way 22 Workshop mods do it); the Soviet and British squads have no free button for a
    third menu, their extra buildings use the free places of the normal one. The demolition charge moves out of the way (it was on the menu button)."""
    bi = child(child(_tab(_bld('bunker_mp')), 'ui_ext')[2], 'icon_name')[2]
    mt = _copy_file('construction_menu/advanced.rgd', 'construction_menu/' + FORT_MENU + '.rgd', False); mb = child(mt, 'construction_menu_bag')
    for k, v in (('screen_name', 'Special Defences'), ('help_text', 'Buildings that only this squad can build.')): e = child(mb[2], k); e[1] = 4; e[2] = _loc(v)
    child(mb[2], 'icon_name')[2] = bi; child(mb[2], 'hotkey_name')[2] = 'N'; child(mb[2], 'ui_position')[2] = 23
    DEMO = next(os.path.relpath(h, ATTR).replace('\\', '/') for h in glob.glob(os.path.join(ATTR, 'abilities', '**', 'combat_engineer_timed_demo_mp.rgd'), recursive=True)) if glob.glob(os.path.join(ATTR, 'abilities', '**', 'combat_engineer_timed_demo_mp.rgd'), recursive=True) \
        else next(os.path.relpath(h, VANILLA_ATTR).replace('\\', '/') for h in glob.glob(os.path.join(VANILLA_ATTR, 'abilities', '**', 'combat_engineer_timed_demo_mp.rgd'), recursive=True))
    copies = {}
    for slot in (23, 33):
        nr = os.path.dirname(DEMO) + '/vplus151_timed_demo_%d_mp.rgd' % slot; t = _copy_file(DEMO, nr, True); node(t, 'ability_bag', 'ui_position')[2] = slot; copies[slot] = G + 'vplus151_timed_demo_%d_mp' % slot
    for name, src, items, slot in (('vplus151_okw_sturmpioneer_squad_mp', 'vplus150_okw_pioneer_squad_mp', 'okw', 33), ('assault_pioneer_squad_mp', 'vplus150_okw_pioneer_squad_mp', 'okw', 33), ('vplus_sturmpioneer_squad_mp', 'pioneer_squad_mp', 'ost', 33),
                                   ('assault_engineer_section_mp', 'combat_engineer_squad_mp', 'sov', 33), ('vplus141_assault_engineer_squad_mp', 'vplus141_rear_echelon_squad_mp', 'usf', 33), ('assault_engineer_squad_mp', 'rear_echelon_squad_mp', 'usf', 33), ('sapper_squad_demolition_mp', 'sapper_squad_mp', 'ukf', 23)):
        r, t = _sq_tab(name); gs, so = node(t, 'squad_engineer_ext', 'construction_groups'), node(_sq_tab(src)[1], 'squad_engineer_ext', 'construction_groups')
        gs[2][:] = copy.deepcopy(so[2]); k = 0
        ag = next(g_ for g_ in gs[2] if child(g_[2], 'construction_menu')[2] == 'advanced')
        if items in ('ost', 'okw'):   # Sturmpioneers: defences only; the four tech buildings stay with the Pioneers, as in the original
            its = child(ag[2], 'construction_items'); tmpl = its[2][0]; its[2][:] = [e for e in its[2] if child(e[2], 'ebp')[2].split(':')[-1] not in TECH_GER]
        elif items == 'usf': ag = copy.deepcopy(ag); child(ag[2], 'construction_menu')[2] = G + FORT_MENU; gs[2].append(ag); tmpl = child(ag[2], 'construction_items')[2][0]; child(ag[2], 'construction_items')[2][:] = []
        else: tmpl = child(ag[2], 'construction_items')[2][0]
        for slot_, b in SPECIAL_ITEMS[items]: e = copy.deepcopy(tmpl); child(e[2], 'ebp')[2] = G + b; child(e[2], 'ui_position')[2] = slot_; child(ag[2], 'construction_items')[2].append(e)
        tabs = [node(t, 'squad_ability_ext', 'abilities')]
        for ue in node(t, 'squad_loadout_ext', 'unit_list')[2]:
            ty = child(ue[2], 'type') if ue[1] in (100, 101) else None
            if ty and ty[2]: tabs.append((_bld(ty[2].split(':')[-1]), None))
        for x in tabs:
            if isinstance(x, tuple): x = node(_tab(x[0]), 'ability_ext', 'abilities')
            if not x: continue
            for e in x[2]:
                if items not in ('ost', 'okw') and str(e[2]).split(':')[-1] == 'combat_engineer_timed_demo_mp': e[2] = copies[slot]; k += 1
        log['ai'].append([r, 'special engineer: regular build menu + own buildings %s, demolition charge to slot %d (1.5.1)' % ([b for _, b in SPECIAL_ITEMS[items]], slot), '', k])
        print('  special engineer %-38s demo moved %d' % (name, k))
def engineers_164(st, after):
    """25 Dec: the regular engineers build the base (tech buildings, communications tower, rally point) and the light obstacles; every gun, bunker and
    emplacement belongs to the special engineers, who also get new ones: concrete mortar bunker, searchlight, mortar pits for all, Belgian gates and the
    second kind of sandbag wall."""
    # concrete bunker with a mortar inside: same building as the concrete MG bunker, V+'s own 81 mm shell, no new damage values
    wr = _w_rel('brit_3_inch_mortar_1_auto_light_he_mp'); wn = os.path.dirname(wr) + '/vplus164_bunker_mortar_mp.rgd'; w = _copy_file(wr, wn, True)
    for e in node(w, 'weapon_bag', 'anim_table')[2]:
        if e[1] == 3 and rgd.name(e[0]) != '$REF': e[2] = ''   # the bunker has no moving mortar to show
    ur = next(os.path.relpath(h, VANILLA_ATTR).replace('\\', '/') for h in glob.glob(os.path.join(VANILLA_ATTR, 'upgrade', '**', 'concrete_bunker_mg42_mp.rgd'), recursive=True))
    ut = _copy_file(ur, os.path.dirname(ur) + '/vplus164_bunker_mortar_mp.rgd', True); ac = node(ut, 'upgrade_bag', 'actions'); ac[2][:] = [e for e in ac[2] if rgd.name(e[0]) == '$REF' or child(e[2], 'weapon')]
    ch = [e for e in ac[2] if e[1] in (100, 101)]; assert len(ch) == 1; child(ch[0][2], 'weapon')[2] = G + 'vplus164_bunker_mortar_mp'
    mr, mt = _defence('concrete_bunker_commander_mp', 'vplus164_mortar_bunker_mp', hp=1400.0, reqs=[st('german', 2)], name='Concrete Mortar Bunker', text='Concrete bunker with an 81mm mortar. Fires on its own at infantry nearby (25 to 85 m). Room for two squads.')
    n = 0
    def walk(t):
        nonlocal n
        for e in t:
            if e[1] in (100, 101): walk(e[2])
            elif e[1] == 3 and rgd.name(e[0]) in ('weapon', 'upgrade') and e[2] in ('pillbox_mg42_mp', 'concrete_bunker_mg42_mp'): e[2] = G + 'vplus164_bunker_mortar_mp'; n += 1
    walk(mt); assert n == 2, n
    tb = node(mt, 'combat_ext', 'hardpoints')
    def lift(t):
        for e in t:
            if e[1] in (100, 101):
                wp = child(e[2], 'weapon')
                if wp and wp[1] == 3 and wp[2] == G + 'vplus164_bunker_mortar_mp': o = child(e[2], 'origin')[2]; child(o, 'y')[2] = 3.0; child(o, 'z')[2] = 0.0   # the shell leaves above the roof
                lift(e[2])
    lift(tb[2])
    # searchlight: long view in one direction
    sr, sl = _defence('partisan_camp_mp', 'vplus164_searchlight_mp', hp=250.0, time=45.0, reqs=[], name='Searchlight', text='Lights up a narrow strip far ahead (120 m), so guns and bunkers see the enemy early. Has no weapon.')
    _, lamp = rgd.load(os.path.join(VANILLA_ATTR, 'ebps/races/aef/buildings/base_building/temp_active_structure_searchlight.rgd'))
    node(sl, 'spawner_ext', 'spawn_items')[2][:] = []
    eb, lb = child(sl, 'entity_blueprint_ext')[2], child(lamp, 'entity_blueprint_ext')[2]; child(eb, 'animator')[2] = child(lb, 'animator')[2]
    for k in ('simbox', 'suaTimeStamp'):
        if child(eb, k) and child(lb, k): child(eb, k)[2] = copy.deepcopy(child(lb, k)[2])
    ca = node(sl, 'construction_ext', 'on_construction_actions'); ca[2][:] = [e for e in ca[2] if not (e[1] in (100, 101) and child(e[2], 'aura'))]
    ce = child(sl, 'construction_ext')[2]; child(ce, 'random_rotation')[2] = False; child(ce, 'can_set_facing')[2] = True
    sp = node(sl, 'sight_ext', 'sight_package')[2]; child(sp, 'cone_angle')[2] = 45.0; child(sp, 'inner_radius')[2] = 15.0; child(sp, 'outer_radius')[2] = 120.0
    ui = child(sl, 'ui_ext')[2]; child(ui, 'icon_name')[2] = 'Icons_upgrades_searchlight_on'
    for e in ui:
        if e[0] == 0x5826a3fe: e[2] = 'Icons_symbols_gunnest'
    x = child(ui, 'extra_text')
    if x: x[1], x[2] = 4, _loc('Searchlight')
    # mortar pits for the Soviets and the Americans
    for race, tag, crew, name in (('soviet', 'sov', 'armies\\soviet\\soldiers\\mortar\\mortar', '82mm Mortar Pit'), ('aef', 'usf', 'armies\\aef\\soldiers\\mortar_crew\\mortar_crew', '81mm Mortar Pit')):
        n_ = 'vplus164_%s_mortar_pit' % tag; r, t = _defence('brit_3_inch_mortar_emplacement', n_ + '_mp', hp=1000.0, reqs=[st(race, 2)], name=name, text='Dug-in mortar. Fires on its own and on order; a second mortar can be added.')
        for e in node(t, 'crew_ext', 'race_list')[2]:
            for q in (child(child(e[2], 'info')[2], 'role_list') or [0, 0, []])[2]:
                a = child(q[2], 'animator_bp')
                if a: a[2] = crew
        _pit_clean(t); node(t, 'construction_ext', 'on_construction_squad')[2] = _pit_squad('brit_3_inch_mortar_emplacement', n_ + '_mp', n_ + '_squad_mp')
    _defence('repair_station_mp', 'vplus164_west_repair_station_mp', hp=600.0, cost=dict(manpower=150.0, munition=45.0), reqs=[st('aef', 3)], name='Repair Station', text='Field workshop: four mechanics repair vehicles nearby. Has no weapon.')
    _defence('repair_station_mp', 'vplus164_brit_repair_station_mp', hp=600.0, cost=dict(manpower=150.0, munition=45.0), reqs=[st('british', 3)], name='Repair Station', text='Field workshop: four mechanics repair vehicles nearby. Has no weapon.')
    base = lambda *b: [(11, 'communications_tower_mp')] + list(zip((12, 13, 14, 21), b)); tech = base(*TECH_GER)
    REG = {'pioneer_squad_mp': tech + [(22, 'rally_point_mp')], 'vplus150_okw_pioneer_squad_mp': tech + [(22, 'rally_point_mp')],
           'combat_engineer_squad_mp': base('barracks_mp', 'weapon_support_center_mp', 'motorpool_mp', 'tank_depot_mp') + [(22, 'rally_point_mp')],
           'rear_echelon_squad_mp': base(USF_INF_BLD, 'company_weapons_pool_mp', 'armored_rifle_command_mp', 'armor_command_mp') + [(22, 'rally_point_mp'), (33, 'rifle_command_mp')],
           'sapper_squad_mp': base('brit_forward_hq_mp', 'british_building_1_mp', BRIT_T3, 'british_building_2_mp') + [(22, 'rally_point_mp')]}
    REG['vplus141_rear_echelon_squad_mp'] = REG['rear_echelon_squad_mp']
    ger = lambda pak, flak, how: [(11, 'vplus151_ost_concrete_bunker_mp'), (12, 'vplus164_mortar_bunker_mp'), (13, 'vplus151_ost_repair_bunker_mp'), (14, 'vplus164_searchlight_mp'), (21, 'vplus151_okw_bunker_mp'), (22, 'bunker_mp'), (23, 'pak_41_55mm_pit_mp'), (24, pak), (31, flak), (32, how)]
    usf = [(11, 'vplus151_usf_fighting_position_mp'), (12, 'vplus164_usf_mortar_pit_mp'), (13, 'vplus164_west_repair_station_mp'), (14, 'vplus164_searchlight_mp'), (21, 'aef_mg_nest'), (22, 'aef_bofors_40mm_autocannon_mp')]
    ost = ger('pak43_88mm_at_gun_mp', 'vplus151_ost_flak_emplacement_mp', 'howitzer_105mm_le_fh18_mp') + [(33, 'vplus164_ost_mortar_pit_mp')]
    okw = ger('vplus150_okw_pak43_88mm_at_gun_mp', 'vplus151_okw_flak_emplacement_mp', 'vplus150_okw_howitzer_105mm_le_fh18_mp') + [(33, 'vplus151_okw_mortar_pit_mp')]
    r, t = _defence('brit_3_inch_mortar_emplacement', 'vplus164_ost_mortar_pit_mp', hp=1000.0, reqs=[st('german', 2)], name='81mm Mortar Pit', text='Dug-in 81mm mortar. Fires on its own and on order; a second mortar can be added.')
    for e in node(t, 'crew_ext', 'race_list')[2]:
        for q in (child(child(e[2], 'info')[2], 'role_list') or [0, 0, []])[2]:
            a = child(q[2], 'animator_bp')
            if a: a[2] = 'armies\\german\\soldiers\\mortar\\mortar'
    _pit_clean(t); node(t, 'construction_ext', 'on_construction_squad')[2] = _pit_squad('brit_3_inch_mortar_emplacement', 'vplus164_ost_mortar_pit_mp', 'vplus164_ost_mortar_pit_squad_mp')
    SPC = {'vplus_sturmpioneer_squad_mp': ost, 'vplus151_okw_sturmpioneer_squad_mp': okw, 'assault_pioneer_squad_mp': okw,
           'assault_engineer_section_mp': [(11, 'vplus151_sov_garrison_nest_mp'), (12, 'vplus164_sov_mortar_pit_mp'), (13, 'vplus151_sov_repair_station_mp'), (14, 'vplus164_searchlight_mp'), (21, 'machine_gun_nest_mp'), (22, '72-k-25mm_flak_emplacement_mp'), (23, 'm1937_152mm_ml_20_artillery_mp'), (24, 'm1931_203mm_b-4_howitzer_artillery_mp')],
           'vplus141_assault_engineer_squad_mp': usf, 'assault_engineer_squad_mp': usf,
           'sapper_squad_demolition_mp': [(11, 'british_bunker_starting_position_mp'), (12, 'vplus151_brit_mortar_pit_mp'), (13, 'vplus164_brit_repair_station_mp'), (14, 'vplus164_searchlight_mp'), (21, 'brit_bofors_40mm_autocannon_mp'), (22, 'brit_17_pounder_pit_mp')]}
    for name, items in list(REG.items()) + list(SPC.items()):
        r, t = _sq_tab(name); _menu(t, items); log['ai'].append([r, 'build menu (25 Dec: guns and bunkers only for special engineers)', '', ', '.join('%d %s' % x for x in items)])
    for name in SPC:   # obstacles: Belgian gates instead of the small tank traps, the second kind of sandbag wall instead of the camp fire
        r, t = _sq_tab(name); gs = node(t, 'squad_engineer_ext', 'construction_groups'); gs[2][:] = [g_ for g_ in gs[2] if child(g_[2], 'construction_menu')[2] != G + FORT_MENU]
        its = child(next(g_ for g_ in gs[2] if child(g_[2], 'construction_menu')[2] == 'basic')[2], 'construction_items')[2]; k = 0; own = {str(child(e[2], 'ebp')[2]).split(':')[-1] for e in its}
        for e in its:
            b = child(e[2], 'ebp'); q = str(b[2]).split(':')[-1]; w2 = {'aef_tank_trap_mp': 'c-element_mp', 'soviet_tank_trap': 'c-element_mp', 'buildable_campfire_mp': 'aef_sandbags' if 'sand_bag_soviet_mp' in own else 'sand_bag_soviet_mp'}.get(q)
            if w2: b[2] = w2 if os.path.exists(os.path.join(VANILLA_ATTR, _bld(w2))) and _bld(w2) not in added else G + w2; k += 1
        assert k == 2, (name, k)
    print('engineers 25 Dec: %d regular (base only), %d special' % (len(REG), len(SPC)))
def texts_151():
    """Empty or wrong button texts seen in the test game."""
    src = _sq_tab('king_tiger_squad_mp')[1]; dst = _sq_tab('command_king_tiger_squad_mp')[1]; n = 0
    si = child(node(src, 'squad_ui_ext', 'race_list')[2][0][2], 'info')
    name = _loc("Command 'King Tiger' Heavy Tank")
    for e in node(dst, 'squad_ui_ext', 'race_list')[2]:
        inf = child(e[2], 'info')
        for k in ('screen_name', 'help_text', 'brief_text', 'extra_text'):
            a, o = child(inf[2], k), child(si[2], k)
            if a: a[1], a[2] = o[1], o[2]
            else: a = copy.deepcopy(o); inf[2].append(a)
            if k == 'screen_name': a[1], a[2] = 4, name; n += 1
    def put(squad, vals):
        for e in node(_sq_tab(squad)[1], 'squad_ui_ext', 'race_list')[2]:
            inf = child(e[2], 'info')
            for k, v in vals.items():
                a = child(inf[2], k)
                if a: a[1], a[2] = 4, v
                else: inf[2].append([H(k), 4, v])
    put('vplus141_opel_blitz_squad', {'screen_name': _loc('Opel Blitz Troop Truck'), 'help_text': _loc('Covered truck for infantry and crewed weapons.')})
    put('vplus141_opel_blitz_squad_mp', {'screen_name': _loc('Opel Blitz Supply Truck')})
    put('field_officer_squad_mp', {'help_text': _loc('Commands the troops around him.')})
    t = child(_tab(_bld('communications_tower_mp')), 'ui_ext'); e = child(t[2], 'extra_text'); e[1] = 4; e[2] = _loc('Research bought here is permanent.')
    log['ai'].append(['', 'button texts: Command King Tiger, Opel trucks, officer, Communications Tower (1.5.1)', 'empty / doctrine text', n])
def barrage_reach_151():
    """Every barrage button against the weapon it fires: a target the button accepts must be in reach of the weapon, or the order goes on cooldown and
    nothing is fired (Wurfrahmen incendiary rockets 350 against 1750, Firefly rockets 60 against 105, the 250 half-track's smoke 85 against 100). The weapon
    gets the reach of its button."""
    idx = {}
    for kind in ('weapon', 'abilities'):
        for root in (VANILLA_ATTR, ATTR):
            for h in glob.glob(os.path.join(root, kind, '**', '*.rgd'), recursive=True): idx[kind, os.path.basename(h)[:-4]] = os.path.relpath(h, root).replace('\\', '/')
        for r in added:
            if r.startswith(kind + '/'): idx[kind, os.path.basename(r)[:-4]] = r
    seen = set(); fixed = []; nm = lambda v: str(v).split(':')[-1]
    def names(tab, key, out):
        for e in tab:
            if e[1] in (100, 101): names(e[2], key, out)
            elif rgd.name(e[0]) == key and isinstance(e[2], str) and e[2]: out.append(nm(e[2]))
        return out
    def attacks(tab, out):
        for e in tab:
            if e[1] in (100, 101):
                if rgd.name(e[0]) == 'artillery_attack': out.append(e[2])
                attacks(e[2], out)
        return out
    squads = sorted({os.path.relpath(h, ATTR).replace('\\', '/') for h in glob.glob(os.path.join(ATTR, 'sbps', 'races', '**', '*.rgd'), recursive=True)} | {r for r in added if r.startswith('sbps/')})
    for r in squads:
        t = _tab(r); sab = [nm(e[2]) for e in (node(t, 'squad_ability_ext', 'abilities') or [0, 0, []])[2] if e[2]]
        for ue in (node(t, 'squad_loadout_ext', 'unit_list') or [0, 0, []])[2]:
            ty = child(ue[2], 'type') if ue[1] in (100, 101) else None
            if not ty or not ty[2] or ty[2] == 'default': continue
            er = _bld(nm(ty[2])) if any(x.endswith('/' + nm(ty[2]) + '.rgd') for x in added) or glob.glob(os.path.join(ATTR, 'ebps', '**', nm(ty[2]) + '.rgd'), recursive=True) else None
            if not er: continue
            et = _tab(er); hp = (node(et, 'combat_ext', 'hardpoints') or [0, 0, []])[2]
            for a in [nm(e[2]) for e in (node(et, 'ability_ext', 'abilities') or [0, 0, []])[2] if e[2]] + (sab if len(hp) > 1 else []):
                if (er, a) in seen or ('abilities', a) not in idx: continue
                seen.add((er, a)); at = _tab(idx['abilities', a]); rg = node(at, 'ability_bag', 'range')
                for x in attacks(at, []):
                    u = child(x, 'use_hardpoint'); n = int(u[2]) if u else 0
                    if not 1 <= n <= len(hp): continue
                    for w in names(hp[n - 1][2], 'weapon', []):
                        if ('weapon', w) not in idx: continue
                        mx = node(_tab(idx['weapon', w]), 'weapon_bag', 'range', 'max')
                        if rg and mx and mx[2] < rg[2] - 0.5:
                            log['ai'].append([idx['weapon', w], 'weapon_bag/range/max (reach of its button %s, 1.5.1)' % a, mx[2], rg[2]]); fixed.append('%s %g>%g' % (w, mx[2], rg[2])); mx[2] = rg[2]
    print('barrage reach: %d weapons (%s)' % (len(fixed), ', '.join(fixed)))
BLOOD = os.environ.get('VPLUS_BLOOD', '1') == '1'
BLOOD_SPLAT = 'NM_Stains\\wounded'   # the game's own wounded-soldier blood stain (casualty_ext/splat_filename)
def blood_on_death():
    """Half of the soldiers who die leave a blood stain on the ground: a 50/50 random death action that paints the game's own
    wounded-soldier blood splat under the body. No spray effect, no change to the terrain height."""
    if not BLOOD: return
    hmg = glob.glob(os.path.join(VANILLA_ATTR, 'upgrade', '**', 'hmg_dug_in.rgd'), recursive=True)[0]
    tpl = node(rgd.load(hmg)[1], 'upgrade_bag', 'actions', 'apply_deformation_action')
    tpl = copy.deepcopy(tpl)
    dd = child(tpl[2], 'deform_decal')
    for e in dd[2]:
        k = rgd.name(e[0])
        if k == 'splat_list':
            for en in e[2]:
                st = child(en[2], 'splat_texture')
                if st[2]: st[2] = BLOOD_SPLAT
        elif k == 'vertical_scale': e[2] = 0.0
        elif k == 'random_rotation': e[2] = True
    for e in tpl[2]:
        if rgd.name(e[0]) in ('scale_x', 'scale_y'): e[2] = 2.5
    part = glob.glob(os.path.join(VANILLA_ATTR, 'sbps', '**', 'm11_partisan_squad_kar98k_rifle.rgd'), recursive=True)[0]
    found = []
    def fr(tab):
        for e in tab:
            if e[1] in (100, 101):
                if rgd.name(e[0]) == 'random_action': found.append(e)
                fr(e[2])
    fr(rgd.load(part)[1]); rtpl = found[0]
    used = set(vanilla_used_rels()); n = 0
    for f, rel in races_files('ebps'):
        if '/soldiers/' not in rel or not rel.endswith('_mp.rgd'): continue
        if not (os.path.exists(os.path.join(ATTR, rel)) or rel in used or rel in changed): continue
        t = load(rel); he = child(t, 'health_ext')
        if not he or not child(t, 'casualty_ext'): continue
        da = child(he[2], 'death_actions')
        if da is None: da = [H('death_actions'), 101, []]; he[2].append(da)
        ra = copy.deepcopy(rtpl); entries = child(ra[2], 'random_actions')[2]
        child(entries[0][2], 'actions')[2][:] = [copy.deepcopy(tpl)]
        child(entries[1][2], 'actions')[2][:] = []
        _renum(ra[2]); da[2].append(ra); n += 1
    log['ai'].append(['', 'blood on the ground for half the soldier deaths: %d soldier types' % n, '', 'added'])
MG251_TEST = os.environ.get('VPLUS_251_MG_TEST', '0') == '1'   # test reverted in 1.3.36
def halftrack_251_front_mg_test():
    """TEST (1.3.35): the sdkfz 251s (Wehrmacht and West German) get their own front MG weapon,
    halftrack_mg42_vehicle_251_mp, which is the plain base-game front MG. Every other unit that shares the V+ front MG
    (the Dodge WC51 trucks) keeps it unchanged. Used to find whether a V+ weapon setting hides the front MG muzzle flash."""
    if not MG251_TEST: return
    d = 'weapon/axis/small_arms/machine_gun/light_machine_gun/'
    new_rel = d + 'halftrack_mg42_vehicle_251_mp.rgd'
    d_, t_ = rgd.load(os.path.join(VANILLA_ATTR, d + 'halftrack_mg42_vehicle_mp.rgd'))
    child(t_, 'pbgid')[2] = new_id()
    def renum(tab):
        for e in tab:
            if e[1] == 1 and e[0] == 0x3251a3ee: e[2] = new_action_id()
            elif e[1] in (100, 101): renum(e[2])
    renum(t_); added[new_rel] = (d_, t_)
    log['ai'].append([new_rel, 'new weapon: base-game front MG for the sdkfz 251 only (test)', '', 'added'])
    for rel in ('ebps/races/german/vehicles/halftrack_sdkfz_251/halftrack_sdkfz_251_mp.rgd',
                'ebps/races/west_german/vehicles/halftrack_sdkfz_251/halftrack_sdkfz_251_mp_2.rgd'):
        t = load(rel); n = [0]
        def sw(tab):
            for e in tab:
                if e[1] == 3 and isinstance(e[2], str) and e[2].split(':')[-1] == 'halftrack_mg42_vehicle_mp':
                    e[2] = G + 'halftrack_mg42_vehicle_251_mp'; n[0] += 1
                elif e[1] in (100, 101): sw(e[2])
        sw(t); log['ai'].append([rel, 'front MG weapon -> halftrack_mg42_vehicle_251_mp (test)', 'halftrack_mg42_vehicle_mp', n[0]])
AT_RANGE = float(os.environ.get('VPLUS_AT_RANGE', '1.2'))
def at_guns_range_plus():
    """1.3.37: every anti-tank gun team (all factions; the Pak 43 keeps its own +30 percent) shoots 20 percent further, and each
    gun sees as far as it shoots so it can fire at that range by itself. Only the AT gun weapons are changed (no other unit uses them)."""
    if AT_RANGE == 1.0: return
    ents = []
    for f in glob.glob(os.path.join(ATTR, 'ebps', 'races', '*', 'team_weapons', '**', '*_mp.rgd'), recursive=True) + \
             glob.glob(os.path.join(VANILLA_ATTR, 'ebps', 'races', '*', 'team_weapons', '**', '*_mp.rgd'), recursive=True):
        rel = os.path.relpath(f, ATTR if f.startswith(ATTR) else VANILLA_ATTR).replace('\\', '/')
        if 'pak43' in rel or rel in ents: continue
        t = load(rel); r = node(t, 'team_weapon_ext', 'role_state_name')
        if (r and r[2] == 'AntiTankGun_Role') or 'raketenwerfer43' in rel: ents.append(rel)
    done = set()
    for rel in sorted(ents):
        t = load(rel); names = []
        walk(t, lambda p_, e: names.append(e[2].split(':')[-1]) if p_[-1] == 'weapon' and e[1] == 3 and e[2] else None)
        longest = 0.0
        for n in names:
            hits = glob.glob(os.path.join(ATTR, 'weapon', '**', n + '.rgd'), recursive=True) or glob.glob(os.path.join(VANILLA_ATTR, 'weapon', '**', n + '.rgd'), recursive=True)
            if not hits: continue
            h = hits[0]; wrel = os.path.relpath(h, ATTR if h.startswith(ATTR) else VANILLA_ATTR).replace('\\', '/')
            wt = load(wrel); mx = node(wt, 'weapon_bag', 'range', 'max')
            if wrel not in done and mx and isinstance(mx[2], float) and mx[2] > 1.0:
                done.add(wrel)
                for path in (('max',), ('distance', 'near'), ('distance', 'mid'), ('distance', 'far')):
                    e = node(wt, 'weapon_bag', 'range', *path)
                    if e and isinstance(e[2], float) and e[2] > 0:
                        old = e[2]; e[2] = r4(old * AT_RANGE); log['ai'].append([wrel, 'weapon_bag/range/' + '/'.join(path) + ' (AT gun +20%)', old, e[2]])
            if mx: longest = max(longest, mx[2])
        sr = node(t, 'sight_ext', 'sight_package', 'outer_radius')
        if sr and sr[2] < longest:
            log['ai'].append([rel, 'sight_ext/sight_package/outer_radius (AT gun sees as far as it shoots)', sr[2], longest]); sr[2] = longest
SHIELD_PLUS = float(os.environ.get('VPLUS_SHIELD_PLUS', '1.2'))
def team_weapon_shield_plus():
    """1.3.38: the steel shield of team weapons (AT guns, MG teams, field guns; cover type tp_zz_team_weapon_heavy, which the game
    applies only from the front) protects the crew about 17 percent more against bullets: every small-arms weapon's damage
    multiplier against that cover is divided by 1.2. Shots from the back or sides ignore the shield as before."""
    if SHIELD_PLUS == 1.0: return
    for f in glob.glob(os.path.join(ATTR, 'weapon', '**', 'small_arms', '**', '*.rgd'), recursive=True) + \
             glob.glob(os.path.join(VANILLA_ATTR, 'weapon', '**', 'small_arms', '**', '*.rgd'), recursive=True):
        rel = os.path.relpath(f, ATTR if f.startswith(ATTR) else VANILLA_ATTR).replace('\\', '/')
        if '/campaign/' in rel or not rel.endswith('_mp.rgd'): continue
        if f.startswith(VANILLA_ATTR) and os.path.exists(os.path.join(ATTR, rel)): continue
        if b'tp_zz_team_weapon_heavy' not in open(f, 'rb').read() and rel not in changed: continue
        t = load(rel); e = node(t, 'weapon_bag', 'cover_table', 'tp_zz_team_weapon_heavy', 'damage_multiplier')
        if e and isinstance(e[2], float) and 0 < e[2] < 5:
            old = e[2]; e[2] = r4(old / SHIELD_PLUS); log['ai'].append([rel, 'cover_table/tp_zz_team_weapon_heavy/damage_multiplier (shield +17%)', old, e[2]])
# ---------------- 1.3.39: audited gameplay fixes (each has its own switch) ----------------
def tt_entries(t):
    """Target-table entries of a weapon: list of (unit_type, multiplier table) in table order."""
    out = []; tt = node(t, 'weapon_bag', 0x919f2f95)
    if not tt or tt[1] not in (100, 101): return out
    for item in tt[2]:
        if item[1] not in (100, 101): continue
        ut = child(item[2], 'unit_type'); mt = child(item[2], 0xef876010)
        if ut and mt and mt[1] in (100, 101): out.append((ut[2], mt[2]))
    return out
def weapon_rels_built():
    """Every weapon file in the built set: the pack's own plus base-game weapons already loaded or changed."""
    rels = {os.path.relpath(f, ATTR).replace('\\', '/') for f in glob.glob(os.path.join(ATTR, 'weapon', '**', '*.rgd'), recursive=True)}
    rels |= {r for r in changed if r.startswith('weapon/')}
    return sorted(r for r in rels if '/campaign/' not in r)
COVER_FIX = os.environ.get('VPLUS_COVER_FIX', '1') == '1'
COVER_GREEN, COVER_YELLOW = 0.5, 0.75
def cover_green_yellow_fix():
    """Cover types (from the game's tuning file): tp_heavy = GREEN (cover level 2), tp_light = YELLOW (level 1), tp_defcover =
    no cover shield (level 0). Earlier V+ functions put the green-cover protection on tp_light and tp_defcover by mistake, so green
    cover gave no damage protection against bullets and yellow protected more than green. For every bullet weapon (small arms,
    machine guns, snipers, light flak): green takes damage x0.5, yellow x0.75; tp_defcover / tp_defcover_narrow go back to the
    pack's own value. Hit-chance (accuracy) multipliers stay as they are."""
    if not COVER_FIX: return
    for rel in weapon_rels_built():
        low = rel.lower(); base = os.path.basename(low)
        bullet = '/small_arms/' in low or ('tank_gun' in low and any(x in base for x in FLAK_TOKENS))
        if not bullet: continue
        t = load(rel)
        src = os.path.join(ATTR, rel) if os.path.exists(os.path.join(ATTR, rel)) else os.path.join(VANILLA_ATTR, rel)
        st = rgd.load(src)[1]
        for ct, want in (('tp_heavy', COVER_GREEN), ('tp_light', COVER_YELLOW), ('tp_defcover', None), ('tp_defcover_narrow', None)):
            e = node(t, 'weapon_bag', 'cover_table', ct, 'damage_multiplier')
            if not e or e[1] != 0: continue
            if want is None:
                o = node(st, 'weapon_bag', 'cover_table', ct, 'damage_multiplier'); want = o[2] if o else e[2]
            if e[2] != want: log['ai'].append([rel, 'cover_table/%s/damage_multiplier (cover fix: green %s, yellow %s)' % (ct, COVER_GREEN, COVER_YELLOW), e[2], want]); e[2] = want
M16_FIX = os.environ.get('VPLUS_M16_FIX', '1') == '1'
M16_QUAD = 'weapon/soviet/small_arms/machine_gun/heavy_machine_gun/m5_halftrack_quad_50cal_m2hb_mp.rgd'
M16_VS_LIGHT = 0.35
def m16_quad_vs_light_vehicles():
    """M16 (USF M5 half-track with the quad .50 package): against light vehicles that match the target table's general 'vehicle'
    entry (Kubelwagen, SdKfz 250, Puma, scout cars, trucks) damage x0.5 -> x0.35. Its damage and accuracy against infantry are
    not changed; armoured half-tracks / the 222 already only take 25 percent penetrating hits from it."""
    if not M16_FIX or not os.path.exists(os.path.join(ATTR, M16_QUAD)): return
    t = load(M16_QUAD)
    for ut, mt in tt_entries(t):
        if ut == 'vehicle':
            e = child(mt, 'damage_multiplier')
            if e and e[2] > M16_VS_LIGHT: log['ai'].append([M16_QUAD, 'target vehicle damage_multiplier (M16 vs light vehicles)', e[2], M16_VS_LIGHT]); e[2] = M16_VS_LIGHT
def german_light_vehicle_health():
    """German light vehicles (Ostheer and OKW) that still had the pack's tiny health (Kubelwagen 20, 250 infantry/mortar 64,
    Opel Blitz 23, Wurfrahmen / Panzerwerfer 144) get the same rule V+ already uses for light vehicles: base-game hitpoints -10%.
    Health is only raised, never lowered."""
    if not M16_FIX: return
    for f in sorted(glob.glob(os.path.join(ATTR, 'ebps', 'races', '*german', 'vehicles', '**', '*_mp.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        vf = os.path.join(VANILLA_ATTR, rel)
        if not os.path.exists(vf): continue
        t = load(rel); tl = []
        walk(t, lambda p_, e: tl.append(e[2]) if e[1] == 3 and 'unit_type_list' in p_ else None)
        if 'light_vehicle' not in tl: continue
        hp = node(t, 'health_ext', 'hitpoints'); vhp = node(rgd.load(vf)[1], 'health_ext', 'hitpoints')
        if hp and vhp and hp[2] < round(vhp[2] * 0.9, 1):
            nv = round(vhp[2] * 0.9, 1); log['ai'].append([rel, 'health_ext/hitpoints (German light vehicle: base -10%)', hp[2], nv]); hp[2] = nv
FLAK_VS_M5 = 0.5
def flak_vs_m5_family():
    """Flak / AA guns (flak guns and emplacements, Ostwind, Bofors, 72-K, Centaur, M15A1 37 mm) against the pack's armoured light-vehicle class
    (target table 'm5_halftrack' entry: M16 and every M5 / M3 / 250 / 251 half-track, 222, M8, M20, Universal Carrier): damage x0.5,
    so these vehicles survive about twice as long under flak instead of dying in a few seconds. Aircraft and light-vehicle 20 mm
    cannons are not included."""
    if not M16_FIX: return
    for rel in weapon_rels_built():
        base = os.path.basename(rel).lower()
        if 'tank_gun' not in rel or not any(x in base for x in ('flak', 'bofor', '72-k', 'ostwind', 'centaur', 'm15a1_halftrack_37mm')) or any(x in base for x in ('stuka', 'typhoon', 'il2', 't60', 'luchs', '222')): continue
        t = load(rel)
        for ut, mt in tt_entries(t):
            if ut == 'm5_halftrack':
                e = child(mt, 'damage_multiplier')
                if e and e[1] == 0 and e[2] > 0:
                    nv = r4(e[2] * FLAK_VS_M5); log['ai'].append([rel, 'target m5_halftrack damage_multiplier (flak vs M5 family x0.5)', e[2], nv]); e[2] = nv
def elefant_one_shots_m16():
    """Elefant 88 mm (AP and APCR): one hit destroys an M5-family half-track (M16), like the Pak 43."""
    if not M16_FIX: return
    for n in ('elefant_88mm_gun_mp', 'elefant_88mm_gun_apcr_mp'):
        hits = glob.glob(os.path.join(ATTR, 'weapon', '**', n + '.rgd'), recursive=True)
        if not hits: continue
        rel = os.path.relpath(hits[0], ATTR).replace('\\', '/'); t = load(rel)
        dmin = node(t, 'weapon_bag', 'damage', 'min'); dmax = node(t, 'weapon_bag', 'damage', 'max')
        if not dmin or not dmin[2]: continue
        need = r4(330.0 / dmin[2])     # minimum roll x multiplier > 288 hitpoints
        for ut, mt in tt_entries(t):
            if ut == 'm5_halftrack':
                e = child(mt, 'damage_multiplier')
                if e and e[2] < need: log['ai'].append([rel, 'target m5_halftrack damage_multiplier (Elefant one-shots the M16)', e[2], need]); e[2] = need
MAINGUN_FIX = os.environ.get('VPLUS_MAINGUN_PRIORITY', '1') == '1'
MAINGUN_PRIORITY = {'threat': 20.0, 'penetration': 40.0, 'current_target': 3.0, 'distance/near': 1.0, 'distance/mid': 1.0, 'distance/far': 1.0}
def main_gun_vehicle_priority():
    """Tank and tank-destroyer main guns (armour-piercing / APCR shells) kept the pack's target weights (threat 2, penetration 1,
    distance 3/2/1), so a nearby infantry squad outscored an enemy tank. They get the base game's main-gun weights (threat 20,
    penetration 40 - favours targets the shell can pierce - distance flat). HE / smoke / howitzer / flak / autocannon weapons and
    every machine gun are not touched."""
    if not MAINGUN_FIX: return
    SKIP = ('_he', 'he_', 'smoke', '_wp', 'wp_', 'howitzer', 'flak', '20mm', '25mm', '37mm_flak', 'canister', 'mortar', 'rocket', 'mg', 'coax', 'hull', 'dummy', 'flame', 'barrage', 'shrapnel', 'frag', 'heat', 'demolition', 'm15a1', 'quad', 'brummbar', 'stuka', 'il2', 'typhoon', 'bofor', 'ramming', 'croc')
    for rel in weapon_rels_built():
        if '/tank_gun/' not in rel: continue
        base = os.path.basename(rel).lower()
        if any(x in base for x in SKIP): continue
        t = load(rel); pen = node(t, 'weapon_bag', 'penetration', 'near'); th = node(t, 'weapon_bag', 'priority', 'penetration')
        if not pen or not isinstance(pen[2], float) or pen[2] < 500 or not th or th[2] != 1.0: continue
        for k, v in MAINGUN_PRIORITY.items():
            e = node(t, 'weapon_bag', 'priority', *k.split('/'))
            if e and e[2] != v: log['ai'].append([rel, 'weapon_bag/priority/%s (main gun: vehicles first)' % k, e[2], v]); e[2] = v
AT_IGNORE_BLOCK = os.environ.get('VPLUS_AT_IGNORE_BLOCK', '1') == '1'   # 1.3.49: back on (1.3.47 smoke test reverted)
def at_guns_ignore_shot_blocking():
    """TEST: anti-tank gun teams (all factions, the AP/APCR shells of each gun) skip the engine's pre-shot blocking check
    (behaviour/ignore_shot_blocking). Their shells are real projectiles, so a low railing or rubble the shell clears no longer
    stops the gun firing, while a real wall still stops the shell when it hits it. VPLUS_AT_IGNORE_BLOCK=0 turns it off."""
    if not AT_IGNORE_BLOCK: return
    for rel in weapon_rels_built():
        if '/anti_tank_gun/' not in rel: continue
        base = os.path.basename(rel).lower()
        if any(x in base for x in ('_he', 'he_', 'smoke', 'frag', 'canister', 'critical')): continue
        t = load(rel); e = node(t, 'weapon_bag', 'behaviour', 'ignore_shot_blocking')
        if e and e[2] is False: log['ai'].append([rel, 'behaviour/ignore_shot_blocking (AT gun test)', False, True]); e[2] = True
# ---------------- 1.3.40: audited fixes, part 2 ----------------
TANK_SCALE = os.environ.get('VPLUS_TANK_SCALE', '1') == '1'
TANK_COUNTERPART = {   # base-game tank copies (base armour scale) -> the pack's counterpart (pack armour scale)
    'ebps/races/west_german/vehicles/panzer_iv_sdkfz_161/panzer_iv_sdkfz_ausf_j_mp.rgd': 'ebps/races/german/vehicles/panzer_iv_sdkfz_161/panzer_iv_sdkfz_161_mp.rgd',
    'ebps/races/german/vehicles/panzer_iv_sdkfz_161/panzer_iv_sdkfz_ausf_j_ostheer_mp.rgd': 'ebps/races/german/vehicles/panzer_iv_sdkfz_161/panzer_iv_sdkfz_161_mp.rgd',
    'ebps/races/german/vehicles/panzer_iv_sdkfz_161/panzer_iv_commander_sdkfz_161_mp.rgd': 'ebps/races/german/vehicles/panzer_iv_sdkfz_161/panzer_iv_sdkfz_161_mp.rgd',
    'ebps/races/german/vehicles/panzer_iii_sdkfz_161/panzer_iii_mp.rgd': 'ebps/races/german/vehicles/stug_iii_sdkfz_141_1/stug_iii_e_sdkfz_141_1_mp.rgd',
    'ebps/races/west_german/vehicles/panther_sdkfz_171_ausf_g/panther_sdkfz_171_ausf_g_mp.rgd': 'ebps/races/german/vehicles/panther_sdkfz_171/panther_sdkfz_171_mp.rgd',
    'ebps/races/west_german/vehicles/panther_sdkfz_171/panther_sdkfz_171_commander_mp.rgd': 'ebps/races/german/vehicles/panther_sdkfz_171/panther_sdkfz_171_mp.rgd',
    'ebps/races/west_german/vehicles/tiger_sdkfz_181/west_german_tiger_sdkfz_181_mp.rgd': 'ebps/races/german/vehicles/tiger_sdkfz_181/tiger_sdkfz_181_mp.rgd',
    'ebps/races/west_german/vehicles/ostwind_flak_panzer/ostwind_flak_panzer_west_german_mp.rgd': 'ebps/races/german/vehicles/ostwind_flak_panzer/ostwind_flak_panzer_mp.rgd',
    'ebps/races/soviet/vehicles/kv-1/kv-1_commander_mp.rgd': 'ebps/races/soviet/vehicles/kv-1/kv-1_mp.rgd',
    'ebps/races/aef/vehicles/m10_tank_destroyer/m10_tank_destroyer_british_mp.rgd': 'ebps/races/aef/vehicles/m10_tank_destroyer/m10_tank_destroyer_mp.rgd',
    'ebps/races/aef/vehicles/m4a3_sherman/m4a3_76mm_commander_mp.rgd': 'ebps/races/aef/vehicles/m4a3_sherman/m4a3_76mm_sherman_mp.rgd'}
def tank_armour_scale():
    """11 tanks were base-game copies: base armour scale (90-300) against the pack's penetration scale (1000-5000), and none of the
    pack's armour-class tags, so every pack weapon pierced them every time and no weapon's tank entry applied (Ostwind melted the
    OKW Panzer IV J). Each gets its pack counterpart's armour, rear armour and hitpoints, plus the counterpart's armour-class tags that
    weapon target tables use (added into empty type slots; faction tags kept)."""
    if not TANK_SCALE: return
    used = set()
    for rel in weapon_rels_built():
        for ut, _ in tt_entries(load(rel)): used.add(ut)
    for dst, src in TANK_COUNTERPART.items():
        if not os.path.exists(os.path.join(ATTR, src)): log['ai'].append([dst, 'tank scale', '', 'skipped: no counterpart ' + src]); continue
        t = load(dst); c = load(src)
        for k in ('armor', 'rear_armor', 'hitpoints'):
            a = node(t, 'health_ext', k); b = node(c, 'health_ext', k)
            if a and b and a[2] != b[2]: log['ai'].append([dst, 'health_ext/%s (pack scale from %s)' % (k, os.path.basename(src)), a[2], b[2]]); a[2] = b[2]
        tl = node(t, 'type_ext', 'unit_type_list'); cl = node(c, 'type_ext', 'unit_type_list')
        if not tl or not cl: continue
        have = {e[2] for e in tl[2] if e[1] == 3}
        want = [e[2] for e in cl[2] if e[1] == 3 and e[2] and e[2] in used and e[2] not in have]
        for tag in want:
            slot = next((e for e in tl[2] if e[1] == 3 and e[2] == ''), None)
            if slot is None: log['ai'].append([dst, 'type tag', tag, 'no empty slot']); continue
            slot[2] = tag; log['ai'].append([dst, 'type_ext/unit_type_list (pack armour-class tag)', '', tag])
def ostwind_vs_light_tanks():
    """Ostwind 37 mm (both shells) against light tanks (target entry 'panzer_ii_luchs': Luchs, Stuart, T-70): damage x0.5.
    Infantry, aircraft and light-vehicle damage unchanged."""
    if not TANK_SCALE: return
    for rel in weapon_rels_built():
        if 'ostwind_flak_43_37mm' not in rel: continue
        t = load(rel)
        for ut, mt in tt_entries(t):
            if ut == 'panzer_ii_luchs':
                e = child(mt, 'damage_multiplier')
                if e and e[1] == 0: nv = r4(e[2] * 0.5); log['ai'].append([rel, 'target panzer_ii_luchs damage_multiplier (Ostwind vs light tanks x0.5)', e[2], nv]); e[2] = nv
PIN_FIX = os.environ.get('VPLUS_PIN_FIX', '1') == '1'
def all_weapon_rels():
    """Built weapons plus every base-game multiplayer weapon (they are written into the pack only if changed)."""
    rels = set(weapon_rels_built())
    for f in glob.glob(os.path.join(VANILLA_ATTR, 'weapon', '**', '*_mp.rgd'), recursive=True):
        r = os.path.relpath(f, VANILLA_ATTR).replace('\\', '/')
        if '/campaign/' in r or r in rels: continue
        if has_action_ids(rgd.load(f)[1]): continue   # base weapon with its own action ids: copying it in would collide with pack ids
        rels.add(r)
    return sorted(rels)
def has_action_ids(tab):
    for h_, t_, v_ in tab:
        if t_ == 1 and h_ == 0x3251a3ee: return True
        if t_ in (100, 101) and has_action_ids(v_): return True
    return False
def vanilla_untouched_with_actions(rel):
    """A base-game file V+ has not modified: leave it out (the infantry V+ uses are already modified pack files)."""
    if os.path.exists(os.path.join(ATTR, rel)): return False
    if rel in changed and rgd.save(*changed[rel]) != changed[rel][0]: return False
    return True   # untouched base-game file: not written into the pack (avoids pbgid / action id clashes with pack copies)
def cover_pin_protection():
    """Suppression in cover, every direct-fire weapon (small arms, MGs, vehicle and tank guns, autocannons, grenades; mortars,
    howitzers, rockets and bombs excluded): GREEN cover (tp_heavy) suppression multiplier 0, so infantry in green cover cannot be
    pinned (damage still applies); YELLOW cover (tp_light) = 20 percent of the weapon's open-ground value, about 5x more fire to pin."""
    if not PIN_FIX: return
    for rel in all_weapon_rels():
        low = rel.lower()
        if any(w in low for w in ARTILLERY_WORDS) or '/bomb' in low or 'stuka' in low or 'il2' in low or 'typhoon' in low or 'p47' in low: continue
        if vanilla_untouched_with_actions(rel): continue
        src = os.path.join(ATTR, rel) if os.path.exists(os.path.join(ATTR, rel)) else os.path.join(VANILLA_ATTR, rel)
        if rel not in changed:
            st = rgd.load(src)[1]
            if has_action_ids(st): continue   # writing it would duplicate action ids (crash at load)
            g = node(st, 'weapon_bag', 'cover_table', 'tp_heavy', 'suppression_multiplier'); o = node(st, 'weapon_bag', 'cover_table', 'tp_open', 'suppression_multiplier'); y = node(st, 'weapon_bag', 'cover_table', 'tp_light', 'suppression_multiplier')
            if not (g and o and y) or (g[2] == 0 and abs(y[2] - 0.2 * o[2]) < 1e-6): continue
        t = load(rel)
        o = node(t, 'weapon_bag', 'cover_table', 'tp_open', 'suppression_multiplier')
        for ct in ('tp_heavy', 'tp_light'):
            e = node(t, 'weapon_bag', 'cover_table', ct, 'suppression_multiplier')
            if not e or e[1] != 0: continue
            want = 0.0 if ct == 'tp_heavy' else r4(0.2 * (o[2] if o else 1.0))
            if e[2] != want: log['ai'].append([rel, 'cover_table/%s/suppression_multiplier (%s)' % (ct, 'green: no pinning' if ct == 'tp_heavy' else 'yellow: 80% less'), e[2], want]); e[2] = want
SANDBAG_FIX = os.environ.get('VPLUS_SANDBAG_FIX', '1') == '1'
SANDBAG_SMALLARMS = 0.05
def sandbags_resist_small_arms():
    """Sandbags and barbed wire (unit type 'wire_sandbags') against small arms (rifles, SMGs, LMGs, MGs, pistols, snipers): damage
    x0.05, about 20x longer. A target-table entry is placed before the weapon's 'building' / 'tactical_structure' entries (first
    match wins), so houses and other buildings are unchanged. Grenades, explosives, cannons and artillery are not touched."""
    if not SANDBAG_FIX: return
    tpl = None
    for rel in weapon_rels_built():
        for ut, mt in tt_entries(load(rel)):
            if ut == 'building':
                tt = node(load(rel), 'weapon_bag', 0x919f2f95)
                tpl = next(copy.deepcopy(i) for i in tt[2] if i[1] in (100, 101) and child(i[2], 'unit_type') and child(i[2], 'unit_type')[2] == 'building'); break
        if tpl: break
    if tpl is None: log['ai'].append(['', 'sandbags', '', 'skipped: no template entry']); return
    child(tpl[2], 'unit_type')[2] = 'wire_sandbags'
    for e in child(tpl[2], 0xef876010)[2]:
        if e[1] == 0: e[2] = SANDBAG_SMALLARMS if e[0] == H('damage_multiplier') else 1.0
    for rel in all_weapon_rels():
        if '/small_arms/' not in rel or vanilla_untouched_with_actions(rel): continue
        src = os.path.join(ATTR, rel) if os.path.exists(os.path.join(ATTR, rel)) else os.path.join(VANILLA_ATTR, rel)
        if rel not in changed and node(rgd.load(src)[1], 'weapon_bag', 0x919f2f95) is None: continue
        t = load(rel); tt = node(t, 'weapon_bag', 0x919f2f95)
        if not tt or tt[1] not in (100, 101): continue
        if any(ut == 'wire_sandbags' for ut, _ in tt_entries(t)): continue
        idx = next((i for i, it in enumerate(tt[2]) if it[1] in (100, 101) and child(it[2], 'unit_type') and child(it[2], 'unit_type')[2] in ('building', 'tactical_structure', 'ambient_building')), len(tt[2]))
        tt[2].insert(idx, copy.deepcopy(tpl)); log['ai'].append([rel, 'target table wire_sandbags damage x%s (sandbags resist small arms)' % SANDBAG_SMALLARMS, '', 'added'])
TRUCK_FIX = os.environ.get('VPLUS_TRUCK_FIX', '1') == '1'
def trucks_like_opel():
    """WC54 ambulance (base-game file, armour 4 / 1.8) takes the Ostheer Opel truck's armour 35 / 35, so MG fire penetrates about 3
    times less often (comparable survivability; anti-tank weapons and explosives still pierce it). The OKW Opel truck becomes the
    same as the Ostheer Opel: armour 35 / 35 and the same hitpoints."""
    if not TRUCK_FIX: return
    ref = load('ebps/races/german/vehicles/opel_blitz_truck/opel_blitz_supply_truck_mp.rgd')
    for rel, keys in (('ebps/races/aef/vehicles/dodge_wc51/dodge_wc51_ambulance_mp.rgd', ('armor', 'rear_armor')),
                      ('ebps/races/west_german/vehicles/opel_blitz_truck/opel_blitz_supply_truck_west_german_mp.rgd', ('armor', 'rear_armor', 'hitpoints'))):
        if not (os.path.exists(os.path.join(ATTR, rel)) or os.path.exists(os.path.join(VANILLA_ATTR, rel))): log['ai'].append([rel, 'truck', '', 'skipped: not found']); continue
        t = load(rel)
        for k in keys:
            a = node(t, 'health_ext', k); b = node(ref, 'health_ext', k)
            if a and b and a[2] != b[2]: log['ai'].append([rel, 'health_ext/%s (like the Ostheer Opel truck)' % k, a[2], b[2]]); a[2] = b[2]
# ---------------- 1.3.41: support weapons, AI build mix, AI tanks ----------------
GUN_PRIORITY_FIX = os.environ.get('VPLUS_GUN_PRIORITY', '1') == '1'
def team_weapon_gun_priority():
    """Crewed guns (MGs, mortars, AT guns, field guns) are their own unit with health. In the pack most have target preference 0
    (health_ext/weapon_priority, officially 'extra bonus or penalty to weapons deciding to attack this target'), so enemies shoot
    the gun like a crewman and kill it (60-300 health); the squad is then only crew and reinforcing puts the gun back first. The
    base game uses -100 so enemies aim at the crew. Set -100 on every crewed gun that has 0; health unchanged."""
    if not GUN_PRIORITY_FIX: return
    for f in sorted(glob.glob(os.path.join(ATTR, 'ebps', 'races', '*', 'team_weapons', '**', '*_mp.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel)
        if child(t, 'team_weapon_ext') is None: continue
        wp = node(t, 'health_ext', 'weapon_priority')
        if wp and wp[1] == 0 and wp[2] == 0.0: log['ai'].append([rel, 'health_ext/weapon_priority (crewed gun: enemies aim at crew)', 0.0, -100.0]); wp[2] = -100.0
AI_TEAMWEAPON = os.environ.get('VPLUS_AI_TEAMWEAPON', '1') == '1'
AI_TW_UTILITY, AI_TW_PER_UNIT = 40.0, 0.15
def ai_fewer_team_weapons():
    """Skirmish AI (every difficulty) -> economy group 'default' -> ai_economy/complete/default. That file (inherited) has no
    per-squad rows, so every squad uses the default utility 100 / per-unit scale 0.3. Add a row for each multiplayer crewed-weapon
    squad (mortar, MG, AT gun, field gun, launcher) with utility 40 and per-unit scale 0.15, so the AI prefers infantry and builds
    fewer copies of the same support weapon. EXPERIMENT: the exact effect of these weights is not documented."""
    if not AI_TEAMWEAPON: return
    rel = 'ai_economy/complete/default.rgd'; t = load(rel)
    sq = node(t, 'ai_economy_bag', 'squads')
    if not sq or sq[1] != 101: log['ai'].append([rel, 'squads', '', 'skipped: no list']); return
    have = {child(e[2], 'blueprint')[2] for e in sq[2] if child(e[2], 'blueprint')}
    gun_ebps = set()
    for root in (ATTR, VANILLA_ATTR):
        for f in glob.glob(os.path.join(root, 'ebps', 'races', '*', 'team_weapons', '**', '*_mp.rgd'), recursive=True):
            if child(rgd.load(f)[1], 'team_weapon_ext') is not None: gun_ebps.add(os.path.basename(f)[:-4])
    sb = {}
    for root in (VANILLA_ATTR, ATTR):
        for f in glob.glob(os.path.join(root, 'sbps', 'races', '*', '**', '*_mp.rgd'), recursive=True): sb[os.path.relpath(f, root).replace('\\', '/')] = f
    for rel_s, f in sorted(sb.items()):
        if 'emplacement' in rel_s or 'bunker' in rel_s or '/campaign/' in rel_s: continue
        st = rgd.load(f)[1]; ul = node(st, 'squad_loadout_ext', 'unit_list')
        if not ul: continue
        types = [child(e[2], 'type')[2].split(':')[-1] for e in ul[2] if e[1] in (100, 101) and child(e[2], 'type')]
        if not any(x in gun_ebps for x in types): continue
        name = os.path.basename(rel_s)[:-4]
        ref = name if os.path.exists(os.path.join(VANILLA_ATTR, rel_s)) else OLD_GUID_KS + ':' + name
        if ref in have: continue
        sq[2].append([H('squad_utility'), 100, [[H('per_unit_scale'), 0, AI_TW_PER_UNIT], [H('blueprint'), 3, ref], [H('utility_random_range_offset'), 0, -1.0], [H('utility'), 0, AI_TW_UTILITY], [H('per_unit_scale_historical'), 0, -1.0]]])
        have.add(ref); log['ai'].append([rel, 'squads/squad_utility %s (utility 100 -> %s, per-unit 0.3 -> %s)' % (ref, AI_TW_UTILITY, AI_TW_PER_UNIT), '', 'added'])
OLD_GUID_KS = '3f698c4a5048428d9fdb675aa488f596'
AI_TANK_TACTIC = os.environ.get('VPLUS_AI_TANK_TACTIC', '1') == '1'
def ai_tanks_less_repositioning():
    """vehicle_tactic ('repositions a vehicle based squad so that it is in safer positions relative to its enemies') priority was
    raised 250 -> 1000 in the inherited AI files; with V+ AT guns outranging tanks the AI keeps pulling tanks back. Back to the base
    game's 250 in every vehicle AI file that has 1000."""
    if not AI_TANK_TACTIC: return
    for f in sorted(glob.glob(os.path.join(ATTR, 'ai_squad', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        if '/vehicles/' not in rel: continue
        t = load(rel); pr = node(t, 'ai_squad_bag', 'tactics', 'vehicle_tactic', 'priority')
        if pr and pr[1] == 0 and pr[2] > 250.0: log['ai'].append([rel, 'tactics/vehicle_tactic/priority (less pulling back)', pr[2], 250.0]); pr[2] = 250.0
# ---------------- 1.3.42: second pass (cover pinning, suppression, flak, Pak, corpses, LOS) ----------------
_VREF = None
_PACKIDS = []
def vanilla_safe(rel):
    """True if rel is a pack file, a base-game file already changed, or a base-game file whose ids clash with no pack file."""
    if os.path.exists(os.path.join(ATTR, rel)): return True
    if rel in changed and rgd.save(*changed[rel]) != changed[rel][0]: return True
    vanilla_used_rels(); pack_pb, pack_act = _PACKIDS
    pb, act = [], []; _ids(load(rel), pb, act)
    return not (any(x in pack_pb[rel.split('/')[0]] for x in pb) or any(x in pack_act for x in act))
def _strings(tab, out):
    for e in tab:
        if e[1] == 3 and e[2]: out.add(e[2])
        elif e[1] in (100, 101): _strings(e[2], out)
def _ids(tab, pb, act):
    for e in tab:
        if e[1] == 1 and e[0] == H('pbgid'): pb.append(e[2])
        elif e[1] == 1 and e[0] == 0x3251a3ee: act.append(e[2])
        elif e[1] in (100, 101): _ids(e[2], pb, act)
def vanilla_used_rels(folders=('weapon', 'ebps', 'sbps')):
    """Base-game files the built mod actually uses (referenced by name from a pack file, followed through base-game ebps/sbps) that
    the pack does not contain, and that can be added to the pack safely: their pbgid and action ids collide with no pack file."""
    global _VREF
    if _VREF is not None: return _VREF
    vidx = {}
    for fo in folders:
        for f in glob.glob(os.path.join(VANILLA_ATTR, fo, '**', '*_mp.rgd'), recursive=True):
            rel = os.path.relpath(f, VANILLA_ATTR).replace('\\', '/')
            if '/campaign/' in rel or os.path.exists(os.path.join(ATTR, rel)): continue
            vidx.setdefault(os.path.basename(rel)[:-4], rel)
    pack_pb = collections.defaultdict(set); pack_act = set(); todo = []
    for f in glob.glob(os.path.join(ATTR, '**', '*.rgd'), recursive=True):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = changed[rel][1] if rel in changed else rgd.load(f)[1]
        pb, act = [], []; _ids(t, pb, act)
        for x in pb: pack_pb[rel.split('/')[0]].add(x)
        pack_act.update(act)
        if rel.split('/')[0] in ('ebps', 'sbps', 'weapon', 'upgrade', 'abilities', 'army', 'slot_item'): todo.append(t)
    for rel, (orig, t) in list(changed.items()):   # base-game files earlier steps already changed (they are written too)
        if os.path.exists(os.path.join(ATTR, rel)) or rgd.save(orig, t) == orig: continue
        pb, act = [], []; _ids(t, pb, act)
        for x in pb: pack_pb[rel.split('/')[0]].add(x)
        pack_act.update(act); todo.append(t)
    for rel, (tpl, t) in added.items():
        pb, act = [], []; _ids(t, pb, act)
        for x in pb: pack_pb[rel.split('/')[0]].add(x)
        pack_act.update(act); todo.append(t)
    _PACKIDS[:] = [pack_pb, pack_act]
    found, seen = {}, set()
    while todo:
        names = set(); _strings(todo.pop(), names)
        for n in names:
            if ':' in n or n in seen or n not in vidx: continue
            seen.add(n); rel = vidx[n]
            if rel in changed and rgd.save(*changed[rel]) != changed[rel][0]: continue
            t = rgd.load(os.path.join(VANILLA_ATTR, rel))[1]
            pb, act = [], []; _ids(t, pb, act)
            if any(x in pack_pb[rel.split('/')[0]] for x in pb) or any(x in pack_act for x in act):
                log['ai'].append([rel, 'base-game file used by the mod', '', 'skipped: id clash with a pack file']); continue
            found[rel] = True; todo.append(t)
    _VREF = sorted(found); return _VREF
def all_used_weapons():
    return sorted(r for r in set(weapon_rels_built()) | {r for r in vanilla_used_rels() if r.startswith('weapon/')} if vanilla_safe(r))
PIN_FIX2 = os.environ.get('VPLUS_PIN_FIX2', '1') == '1'
COVER_RECOVER = 500.0
def cover_no_pinning():
    """Infantry in GREEN (tp_heavy) or YELLOW (tp_light) cover can't be pinned, from any weapon. 1.3.40 set green 0 / yellow 20 percent
    only on weapons already in the pack and skipped mortars and artillery; weapons the mod uses straight from the base game (the OKW
    assault pioneers' flamethrower among them) still pinned. Now: (1) every weapon the mod uses, base-game ones included and
    artillery included, has suppression x0 against green and yellow cover; (2) backup on every infantry squad: suppression drains
    500x faster while in green or yellow cover (the base game's garrison value), so suppression arriving any other way (splash
    from nearby hits) is cleared at once. Damage in cover is unchanged."""
    if not PIN_FIX2: return
    for rel in all_used_weapons():
        t = load(rel)
        for ct in ('tp_heavy', 'tp_light'):
            e = node(t, 'weapon_bag', 'cover_table', ct, 'suppression_multiplier')
            if e and e[1] == 0 and e[2] != 0.0: log['ai'].append([rel, 'cover_table/%s/suppression_multiplier (no pinning in cover)' % ct, e[2], 0.0]); e[2] = 0.0
    sq = [os.path.relpath(f, ATTR).replace('\\', '/') for f in glob.glob(os.path.join(ATTR, 'sbps', '**', '*_mp.rgd'), recursive=True)]
    sq += [r for r in vanilla_used_rels() if r.startswith('sbps/')]
    for rel in sorted(set(sq)):
        t = load(rel); cb = node(t, 'squad_combat_behaviour_ext', 'suppression', 'can_be_suppressed')
        if not cb or cb[2] is not True: continue
        for ct in ('tp_heavy', 'tp_light'):
            e = node(t, 'squad_combat_behaviour_ext', 'suppression', 'cover_info', ct, 'recover_multiplier')
            if e and e[1] == 0 and e[2] < COVER_RECOVER: log['ai'].append([rel, 'suppression/cover_info/%s/recover_multiplier (clears in cover)' % ct, e[2], COVER_RECOVER]); e[2] = COVER_RECOVER
SUPP_SCALE = float(os.environ.get('VPLUS_SUPPRESSION_SCALE', '0.25'))
def suppression_minus_75():
    """Core suppression -75 percent: every weapon's suppression/amount x0.25 (machine guns, vehicle MGs, tank guns, infantry
    weapons, explosives). Open-ground pinning still happens, it just takes about 4x more fire. Damage and accuracy untouched."""
    if SUPP_SCALE == 1.0: return
    for rel in all_used_weapons():
        t = load(rel); e = node(t, 'weapon_bag', 'suppression', 'amount')
        if e and e[1] == 0 and e[2] > 0: nv = e[2] * SUPP_SCALE; log['ai'].append([rel, 'suppression/amount (x%s)' % SUPP_SCALE, e[2], nv]); e[2] = nv
FLAK_FIX2 = os.environ.get('VPLUS_FLAK_FIX2', '1') == '1'
FLAK_WORDS = ('flak', 'bofor', '72-k', 'ostwind', 'centaur', 'm15a1', 'quad_50cal')
FLAK_AIRCRAFT = ('stuka', 'il2', 'typhoon', 't60', 'p47')
FLAK_LIGHT_TYPES = ('aef_wc51', 'm5_halftrack', 'light_vehicle', 'vehicle')
def flak_light_vehicles_and_depression():
    """Ground flak (M16 quad .50, Ostwind, 251/17, M15A1, Centaur, Bofors, 72-K, flak emplacements): (1) damage against light vehicles
    (target entries aef_wc51 / m5_halftrack / light_vehicle / generic vehicle: Kubelwagen, Puma, 222, half-tracks, M8, M20, trucks)
    divided by 2.5 (x0.4) from the current value; infantry, light-tank and tank entries unchanged. (2) The flak guns could only
    aim 10 degrees down (base game 90), so infantry close to or below a flak half-track were out of the gun's arc and it would not
    fire even when ordered. Down-angle raised to 30 degrees where it was less (M16 already 60)."""
    if not FLAK_FIX2: return
    for rel in all_used_weapons():
        b = os.path.basename(rel).lower()
        if not any(w in b for w in FLAK_WORDS) or any(w in b for w in FLAK_AIRCRAFT) or 'mg34' in b or 'dummy' in b: continue
        t = load(rel)
        for ut, mt in tt_entries(t):
            if ut in FLAK_LIGHT_TYPES:
                e = child(mt, 'damage_multiplier')
                if e and e[1] == 0: nv = r4(e[2] * 0.4); log['ai'].append([rel, 'target %s damage_multiplier (flak vs light vehicles /2.5)' % ut, e[2], nv]); e[2] = nv
        tt = node(t, 'weapon_bag', 0x919f2f95)
        if tt and tt[1] == 101 and not any(ut in ('light_vehicle', 'vehicle') for ut, _ in tt_entries(t)):
            src = next((i for i in tt[2] if i[1] in (100, 101) and child(i[2], 'unit_type') and child(i[2], 0xef876010)), None)
            if src is not None:   # Puma and other light vehicles matched no entry (full damage): add one at the end, x0.4
                ne = copy.deepcopy(src); child(ne[2], 'unit_type')[2] = 'light_vehicle'
                for x in child(ne[2], 0xef876010)[2]:
                    if x[1] == 0: x[2] = 0.4 if x[0] == H('damage_multiplier') else 1.0
                tt[2].append(ne); log['ai'].append([rel, 'target light_vehicle damage_multiplier (new entry, flak vs light vehicles /2.5)', '', 0.4])
        md = node(t, 'weapon_bag', 'tracking', 'normal', 'max_down')
        if md and md[1] == 0 and md[2] > -30.0: log['ai'].append([rel, 'tracking/normal/max_down (can aim at nearby infantry)', md[2], -30.0]); md[2] = -30.0
PAK_FIX = os.environ.get('VPLUS_PAK_FIX', '1') == '1'
def pak_hits():
    """Pak 40 (75 mm, '75mm_pak_40_mp') and Pak 43 (88 mm, 'pak43_88mm_atg_mp') target entries set so a shot count lands in the
    asked ranges (see CHANGELOG for the per-target numbers). Penetration and base damage unchanged."""
    if not PAK_FIX: return
    plan = {'75mm_pak_40_mp': {'aef_wc51': ('damage_multiplier', 1.0), 'm5_halftrack': ('damage_multiplier', 1.0)},
            'pak43_88mm_atg_mp': {'panzer_ii_luchs': ('damage_multiplier', 1.0), 'm26_pershing': ('damage_multiplier', 0.8), 'wg_jagdtiger': ('penetration_multiplier', 1.0)}}
    for rel in weapon_rels_built():
        b = os.path.basename(rel)[:-4]
        if b not in plan: continue
        t = load(rel)
        for ut, mt in tt_entries(t):
            if ut in plan[b]:
                k, v = plan[b][ut]; e = child(mt, k)
                if e and e[2] != v: log['ai'].append([rel, 'target %s %s (Pak hit counts)' % (ut, k), e[2], v]); e[2] = v
        if b == '75mm_pak_40_mp':   # Puma / US6 truck / other light vehicles had no entry (base damage): add one at the end
            tt = node(t, 'weapon_bag', 0x919f2f95)
            if not any(ut == 'light_vehicle' for ut, _ in tt_entries(t)):
                tpl = copy.deepcopy(next(i for i in tt[2] if i[1] in (100, 101) and child(i[2], 'unit_type') and child(i[2], 'unit_type')[2] == 'm5_halftrack'))
                child(tpl[2], 'unit_type')[2] = 'light_vehicle'; child(child(tpl[2], 0xef876010)[2], 'damage_multiplier')[2] = 1.45
                tt[2].append(tpl); log['ai'].append([rel, 'target light_vehicle damage_multiplier (new entry, Pak hit counts)', '', 1.45])
CORPSE_FIX = os.environ.get('VPLUS_CORPSES', '1') == '1'
def corpses_stay():
    """Infantry bodies stay: health_ext/death_seconds = -1 ('-1 means live forever', official field description) on every soldier
    the mod uses, all factions (pack soldiers had 300 s, base-game ones 30 s)."""
    if not CORPSE_FIX: return
    rels = [os.path.relpath(f, ATTR).replace('\\', '/') for f in glob.glob(os.path.join(ATTR, 'ebps', 'races', '*', 'soldiers', '**', '*_mp.rgd'), recursive=True)]
    rels += [r for r in vanilla_used_rels() if r.startswith('ebps/') and '/soldiers/' in r]
    for rel in sorted(set(rels)):
        t = load(rel); e = node(t, 'health_ext', 'death_seconds')
        if e and e[1] == 0 and e[2] != -1.0: log['ai'].append([rel, 'health_ext/death_seconds (bodies stay)', e[2], -1.0]); e[2] = -1.0
TANK_IGNORE_BLOCK = os.environ.get('VPLUS_TANK_IGNORE_BLOCK', '1') == '1'   # 1.3.49: back on (1.3.47 smoke test reverted)
def tank_guns_ignore_shot_blocking():
    """Same as the AT-gun test (1.3.39) for tank and tank-destroyer main guns (AP / APCR shells, same weapon selection as the
    main-gun priority fix): low obstacles the shell clears no longer stop the gun firing; the shell is a real projectile, so a real
    wall still stops it. Machine guns (instant hits) are not changed, so they can't shoot through walls."""
    if not TANK_IGNORE_BLOCK: return
    SKIP = ('_he', 'he_', 'smoke', '_wp', 'wp_', 'howitzer', 'flak', '20mm', '25mm', '37mm_flak', 'canister', 'mortar', 'rocket', 'mg', 'coax', 'hull', 'dummy', 'flame', 'barrage', 'shrapnel', 'frag', 'heat', 'demolition', 'm15a1', 'quad', 'brummbar', 'stuka', 'il2', 'typhoon', 'bofor', 'ramming', 'croc')
    for rel in weapon_rels_built():
        if '/tank_gun/' not in rel: continue
        b = os.path.basename(rel).lower()
        if any(x in b for x in SKIP): continue
        t = load(rel); pen = node(t, 'weapon_bag', 'penetration', 'near')
        if not pen or not isinstance(pen[2], float) or pen[2] < 500: continue
        e = node(t, 'weapon_bag', 'behaviour', 'ignore_shot_blocking')
        if e and e[2] is False: log['ai'].append([rel, 'behaviour/ignore_shot_blocking (tank main gun)', False, True]); e[2] = True
PIN_CRIT_FIX = os.environ.get('VPLUS_PIN_CRITICALS', '1') == '1'
PIN_CRIT_SCALE = float(os.environ.get('VPLUS_PIN_CRIT_SCALE', '0.25'))
def _find(tab, h):
    for e in tab:
        if e[0] == h: return e
        if e[1] in (100, 101):
            r = _find(e[2], h)
            if r: return r
def soldier_pin_criticals():
    """ROOT CAUSE of pinning in cover: the pack's infantry bullets are real projectiles, and when one lands, each enemy soldier within
    5 m rolls 1-in-30 for the critical 'soldier_suppressed' (prone, slower, worse aim) and, if already suppressed, 1-in-30 for
    'soldier_pinned' (can't move or shoot for 5 s). This runs outside the squad suppression system, so weapon cover multipliers
    never touched it; 'soldier_pinned' had no cover check at all (the OKW assault pioneers' StG44 bursts are a typical source).
    (1) 'soldier_pinned' can no longer apply to a soldier in green (tp_heavy) or yellow (tp_light) cover (requirement copied from
    the pack's own in-cover check). (2) 'soldier_suppressed' already skipped its prone/slow part in green cover; yellow added.
    (3) Both rolls on every projectile 4x rarer (-75 percent suppression)."""
    if not PIN_CRIT_FIX: return
    sup = load('critical/soldier_suppressed.rgd'); pin = load('critical/soldier_pinned.rgd')
    ct = _find(sup, H('cover_type_table'))
    if ct:
        e = child(ct[2], 'cover_type_02')
        if e and e[2] == '': log['ai'].append(['critical/soldier_suppressed.rgd', 'required_in_cover/cover_type_02 (yellow too)', '', 'tp_light']); e[2] = 'tp_light'
    rn = _find(sup, H('required_not')); reqs = node(pin, 'critical_bag', 'requirements')
    if rn and reqs and not any(_find(r[2], H('required_in_cover')) or child(r[2], 0x49d60fae)[2].endswith('required_not.lua') for r in reqs[2] if r[1] == 100 and child(r[2], 0x49d60fae)):
        ne = copy.deepcopy(rn); ne[0] = reqs[2][0][0]
        t2 = _find(ne[2], H('cover_type_table'))
        for x in t2[2]: x[2] = ''
        child(t2[2], 'cover_type_01')[2] = 'tp_heavy'; child(t2[2], 'cover_type_02')[2] = 'tp_light'
        reqs[2].append(ne); log['ai'].append(['critical/soldier_pinned.rgd', 'requirements: not in green / yellow cover', '', 'added'])
    if PIN_CRIT_SCALE == 1.0: return
    rels = {os.path.relpath(f, ATTR).replace('\\', '/') for f in glob.glob(os.path.join(ATTR, 'ebps', 'projectile', '*.rgd'))}
    rels |= {r for r in changed if r.startswith('ebps/projectile/')}
    for rel in sorted(rels):
        t = load(rel); n = 0
        def walk_ra(tab):
            nonlocal n
            for e in tab:
                if e[1] in (100, 101):
                    ra = child(e[2], 'random_actions') if e[1] == 100 else None
                    if ra and ra[1] in (100, 101):
                        crit = [i for i in ra[2] if i[1] == 100 and _find(i[2], H('critical')) and str(_find(i[2], H('critical'))[2]).split(':')[-1] in ('soldier_pinned', 'soldier_suppressed')]
                        noact = [i for i in ra[2] if i[1] == 100 and _find(i[2], H('no_action'))]
                        if len(crit) == 1 and len(noact) == 1:
                            wc = child(crit[0][2], 'weight'); wn = child(noact[0][2], 'weight')
                            if wc and wn:
                                new = int(round((wc[2] + wn[2]) / PIN_CRIT_SCALE - wc[2]))
                                if new != wn[2]: log['ai'].append([rel, 'random %s chance x%s (no_action weight)' % (str(_find(crit[0][2], H('critical'))[2]).split(':')[-1], PIN_CRIT_SCALE), wn[2], new]); wn[2] = new; n += 1
                    walk_ra(e[2])
        walk_ra(t)
# ---------------- 1.3.43: 88 mm crew kills, green cover and AT-gun shield ----------------
CREW88_FIX = os.environ.get('VPLUS_88_CREW', '1') == '1'
def pak43_crew_kills():
    """Pak 43 88 mm (every pak43 weapon file): each penetrating hit on a vehicle rolled four separate crew checks - loader, driver,
    gunner (1 in 8 killed, 2 in 8 injured each) and commander (1 in 6 killed) - so about 44 percent of penetrating hits killed a
    crewman. Kill chances cut to 1 in 32 (loader / driver / gunner) and 1 in 24 (commander), injuries unchanged: about 13 percent
    of penetrating hits kill a crewman. Damage, penetration and every other critical unchanged."""
    if not CREW88_FIX: return
    for rel in weapon_rels_built():
        if 'pak43' not in os.path.basename(rel): continue
        t = load(rel); pen = node(t, 'weapon_bag', 'damage', 'on_penetrated_actions')
        if not pen: continue
        def walk(tab):
            for e in tab:
                if e[1] not in (100, 101): continue
                ra = child(e[2], 'random_actions') if e[1] == 100 else None
                if ra and ra[1] in (100, 101):
                    items = [i for i in ra[2] if i[1] == 100]
                    crit = lambda i: str((_find(i[2], H('critical')) or [0, 0, ''])[2]).split(':')[-1]
                    kill = [i for i in items if crit(i).startswith('vehicle_kill_')]
                    inj = [i for i in items if crit(i).endswith('_injured')]
                    none = [i for i in items if crit(i) == '_no_critical']
                    if len(kill) == 1 and len(none) == 1:
                        wk, wn = child(kill[0][2], 'weight'), child(none[0][2], 'weight')
                        wi = child(inj[0][2], 'weight') if inj else None
                        old = wk[2] / float(wk[2] + wn[2] + (wi[2] if wi else 0))
                        if old > 0.05:
                            if wi: tot = 32; wi_new = int(round(wi[2] / float(wk[2] + wn[2] + wi[2]) * tot)); wn_new = tot - wk[2] - wi_new; wi[2] = wi_new
                            else: wn_new = 24 * wk[2] - wk[2]
                            log['ai'].append([rel, 'crew kill %s chance %.3f -> %.3f' % (crit(kill[0]), old, wk[2] / float(wk[2] + wn_new + (wi[2] if wi else 0))), wn[2], wn_new]); wn[2] = wn_new
                walk(e[2])
        walk(pen[2])
COVER_KILL_FIX = os.environ.get('VPLUS_COVER_KILLS', '1') == '1'
def cover_blocks_instant_kills():
    """ROOT CAUSE of green-cover infantry dying fast: every penetrating small-arms hit on a soldier rolls for instant-death criticals
    (soldier_killed / soldier_sniped / make_casualty: typically 5 in 20) that kill outright whatever the soldier's health, so the
    green-cover damage reduction never mattered. The roll is now skipped when the soldier is in GREEN cover (tp_heavy) or behind a
    weapon's steel SHIELD (tp_zz_team_weapon_heavy, which the game applies only from the front): those soldiers take ordinary
    reduced damage only. Small arms only; explosives, tank guns and artillery keep their kill rolls. Shield damage from small arms
    is also capped at the green-cover value (0.4167)."""
    if not COVER_KILL_FIX: return
    tpl = _find(load('critical/soldier_suppressed.rgd'), H('required_not'))
    if tpl is None: log['ai'].append(['', 'cover kills', '', 'skipped: no template']); return
    tpl = copy.deepcopy(tpl); ctab = _find(tpl[2], H('cover_type_table'))
    for x in ctab[2]: x[2] = ''
    child(ctab[2], 'cover_type_01')[2] = 'tp_heavy'; child(ctab[2], 'cover_type_02')[2] = 'tp_zz_team_weapon_heavy'
    KILLS = ('soldier_killed', 'soldier_sniped', 'make_casualty')
    for rel in all_used_weapons():
        if '/small_arms/' not in rel: continue
        t = load(rel); pen = node(t, 'weapon_bag', 'damage', 'on_penetrated_actions')
        if pen and pen[1] in (100, 101):
            for ra in pen[2]:
                if ra[1] != 100: continue
                rt = child(ra[2], 'requirement_table'); at = child(ra[2], 'action_table')
                if not rt or not at: continue
                ut = _find(rt[2], H('unit_type'))
                if not ut or ut[2] != 'infantry': continue
                names = set(); _strings(at[2], names)
                if not any(n.split(':')[-1].startswith(KILLS) for n in names): continue
                if _find(rt[2], H('required_in_cover')): continue
                rt[2].append(copy.deepcopy(tpl)); log['ai'].append([rel, 'infantry kill criticals skipped in green cover / behind shield', '', 'added'])
        e = node(t, 'weapon_bag', 'cover_table', 'tp_zz_team_weapon_heavy', 'damage_multiplier')
        if e and e[1] == 0 and e[2] > 0.4167: log['ai'].append([rel, 'cover_table/tp_zz_team_weapon_heavy/damage_multiplier (shield = green)', e[2], 0.4167]); e[2] = 0.4167
# ---------------- 1.3.44: autocannon projectiles, Ostwind vs light tanks, range DPS, last-crew withdraw ----------------
AUTOCANNON_FIX = os.environ.get('VPLUS_AUTOCANNON_FIX', '1') == '1'
AUTOCANNON_SPEED = float(os.environ.get('VPLUS_AUTOCANNON_SPEED', '250'))
AUTOCANNON_PLAN = {   # weapon -> (copy suffix, launcher marker or None to keep)
    'luchs_kwk38_20mm_mp': ('luchs', 'fx_muzzle_maingun'), 'luchs_kwk38_20mm_api_mp': ('luchs', 'fx_muzzle_maingun'),
    'sdkfz_222_kwk38_20mm__mp': ('222', None), 'sdfkz_222_kwk38_20mm_api_mp': ('222', None),
    'ostwind_flak_43_37mm_mp': ('ostwind', None), 'ostwind_flak_43_37mm_api_mp': ('ostwind', None)}
def autocannon_projectiles():
    """Panzer II Luchs, Sd.Kfz. 222 and Ostwind autocannons fire the pack's shared flak shells. (1) Those shells launch from the
    model marker 'Marker_Tank_Barrel_End', which the Luchs model does not have (its gun marker is 'fx_muzzle_maingun', the marker the
    base game's Luchs shell uses), so Luchs shells started from the wrong place: no visible shot and no damage. (2) The shells fly at
    900-1125 m/s, so even when they work they cross 100 m in about 0.1 s and are never seen; for these weapons the tracer effect is
    not drawn because they are projectile weapons. Each of the three vehicles gets its own copy of its shells: the Luchs copy uses
    the Luchs marker, and all copies fly at 250 m/s so the shot is visible. Damage, penetration, area effect and every hit effect
    are unchanged. The shared originals (251/17 and others) are not touched."""
    if not AUTOCANNON_FIX: return
    made = {}
    for rel in weapon_rels_built():
        b = os.path.basename(rel)[:-4]
        if b not in AUTOCANNON_PLAN: continue
        suf, marker = AUTOCANNON_PLAN[b]; t = load(rel); pr = node(t, 'weapon_bag', 'projectile', 'projectile')
        if not pr or not pr[2]: continue
        src = pr[2].split(':')[-1]; new = '%s_%s_mp' % (src[:-3] if src.endswith('_mp') else src, suf); nrel = 'ebps/projectile/%s.rgd' % new
        if nrel not in made:
            srel = 'ebps/projectile/%s.rgd' % src
            if not os.path.exists(os.path.join(ATTR, srel)): log['ai'].append([rel, 'autocannon projectile', src, 'skipped: source not in pack']); continue
            d0 = rgd.load(os.path.join(ATTR, srel))[0]; nt = copy.deepcopy(load(srel)); child(nt, 'pbgid')[2] = new_id()
            sp = node(nt, 'projectile_ext', 'speed'); old_sp = sp[2]; sp[2] = AUTOCANNON_SPEED
            lm = node(nt, 'projectile_ext', 'launcher_marker'); old_m = lm[2]
            if marker: lm[2] = marker
            added[nrel] = (d0, nt); made[nrel] = True
            log['ai'].append([nrel, 'new projectile (copy of %s): speed %s -> %s, launcher_marker %s -> %s' % (src, old_sp, AUTOCANNON_SPEED, old_m, lm[2]), '', 'added'])
        nv = OLD_GUID_KS + ':' + new
        if pr[2] != nv: log['ai'].append([rel, 'weapon_bag/projectile/projectile (own visible shell)', pr[2], nv]); pr[2] = nv
OSTWIND_LT_FIX = os.environ.get('VPLUS_OSTWIND_LIGHT_TANKS', '1') == '1'
def ostwind_api_vs_light_tanks():
    """Ostwind armour-piercing (API) shell against light tanks (target entry panzer_ii_luchs: Stuart, T-70, Luchs): penetration
    multiplier 0.25 -> 1.0, so the 37 mm AP shell goes through light-tank armour instead of 1 in 4 times. Damage multiplier (already
    halved in 1.3.40) unchanged; frag shell, light vehicles, medium tanks and infantry unchanged."""
    if not OSTWIND_LT_FIX: return
    for rel in weapon_rels_built():
        if os.path.basename(rel) != 'ostwind_flak_43_37mm_api_mp.rgd': continue
        t = load(rel)
        for ut, mt in tt_entries(t):
            if ut == 'panzer_ii_luchs':
                e = child(mt, 'penetration_multiplier')
                if e and e[2] < 1.0: log['ai'].append([rel, 'target panzer_ii_luchs penetration_multiplier (AP vs light tanks)', e[2], 1.0]); e[2] = 1.0
RANGE_DPS = os.environ.get('VPLUS_RANGE_DPS', '1') == '1'
RANGE_DPS_NEAR, RANGE_DPS_FAR = float(os.environ.get('VPLUS_CLOSE_DAMAGE', '1.5')), 0.85   # 1.3.54: close range 1.5 (was 1.2)
def range_damage_rate():
    """The engine has no per-hit damage falloff by target distance for direct fire (official weapon fields: area-effect damage is by
    distance from the impact point; accuracy, penetration, aim, burst, cooldown and reload have near/mid/far). The closest supported
    lever on effective damage is fire rate: infantry small arms and machine guns get cooldown x1/1.2 at close range (about 1.2x damage
    per second) and x1/0.85 at long range (about 0.85x), mid range unchanged. Damage per hit, accuracy, cover and suppression are not
    touched, so green cover keeps its full protection."""
    if not RANGE_DPS: return
    for rel in all_used_weapons():
        if '/small_arms/' not in rel or 'sniper' in os.path.basename(rel): continue
        t = load(rel)
        for k, f in (('near', 1.0 / RANGE_DPS_NEAR), ('far', 1.0 / RANGE_DPS_FAR)):
            e = node(t, 'weapon_bag', 'cooldown', 'duration_multiplier', k)
            if e and e[1] == 0 and e[2] > 0: nv = r4(e[2] * f); log['ai'].append([rel, 'cooldown/duration_multiplier/%s (range damage rate)' % k, e[2], nv]); e[2] = nv
LAST_CREW = os.environ.get('VPLUS_LAST_CREW_WITHDRAW', '1') == '1'
def last_crew_withdraw():
    """Crewed guns with two required crew roles (gunner + loader: AT guns, infantry support gun, field guns, mortars, launchers) are
    abandoned by the engine when only one crewman is left. In the base game the weapon's on_abandon_action then sends the crew to
    the map edge ('withdraw_to_edge' retreat) and they leave the battle; the pack removed that action from most guns, so the lone
    crewman stayed and could be reinforced back into a team. The base game's withdraw action is restored on every such gun that
    lacks it (copied from the base-game file of the same gun, or from the base-game Pak 40 for pack-only guns). Machine guns have
    one crew role (one man can fire them, as in the base game), so they are not affected."""
    if not LAST_CREW: return
    def find_retreat(t):
        oa = node(t, 'team_weapon_ext', 'on_abandon_action')
        if not oa: return None, None
        for e in oa[2]:
            if e[1] == 100 and child(e[2], 0x49d60fae) and child(e[2], 0x49d60fae)[2].endswith('retreat_action.lua'): return oa, e
        return oa, None
    gen = None
    gp = glob.glob(os.path.join(VANILLA_ATTR, 'ebps', '**', 'pak40_75mm_at_gun_mp.rgd'), recursive=True)
    if gp: gen = find_retreat(rgd.load(gp[0])[1])[1]
    rels = [os.path.relpath(f, ATTR).replace('\\', '/') for f in glob.glob(os.path.join(ATTR, 'ebps', 'races', '*', 'team_weapons', '**', '*_mp.rgd'), recursive=True)]
    rels += [r for r in vanilla_used_rels() if r.startswith('ebps/') and '/team_weapons/' in r]
    for rel in sorted(set(rels)):
        t = load(rel); rl = node(t, 'team_weapon_ext', 'role_list')
        if not rl: continue
        req = [r for r in rl[2] if r[1] == 100 and child(r[2], 'required') and child(r[2], 'required')[2] is True]
        if len(req) < 2: continue
        oa, have = find_retreat(t)
        if oa is None or have is not None: continue
        af = os.path.join(ATTR, rel); ks = find_retreat(rgd.load(af)[1])[1] if os.path.exists(af) else None   # the pack's own original (removed in 1.1.0)
        vf = os.path.join(VANILLA_ATTR, rel); tpl = ks or (find_retreat(rgd.load(vf)[1])[1] if os.path.exists(vf) else None) or gen
        if tpl is None: continue
        ne = copy.deepcopy(tpl)
        aid = child(ne[2], 0x3251a3ee)
        if aid and ks is None: aid[2] = new_action_id()
        oa[2].insert(0, ne); log['ai'].append([rel, 'team_weapon_ext/on_abandon_action: withdraw_to_edge (last crewman leaves)', '', 'added'])
# ---------------- 1.3.45: Ostwind against tanks ----------------
OSTWIND_TANK_FIX = os.environ.get('VPLUS_OSTWIND_TANKS', '1') == '1'
OSTWIND_TANK_PEN = {   # (weapon, target entry) -> penetration multiplier (was 0.0)
    ('ostwind_flak_43_37mm_mp', 'aef_m4a3_sherman'): 0.1, ('ostwind_flak_43_37mm_mp', 'm26_pershing'): 0.05,
    ('ostwind_flak_43_37mm_mp', 'kv_1'): 0.05, ('ostwind_flak_43_37mm_mp', 'wg_jagdtiger'): 0.05,
    ('ostwind_flak_43_37mm_api_mp', 'm26_pershing'): 0.1, ('ostwind_flak_43_37mm_api_mp', 'kv_1'): 0.1, ('ostwind_flak_43_37mm_api_mp', 'wg_jagdtiger'): 0.1}
OSTWIND_DEFLECT = 0.05
def ostwind_vs_tanks():
    """Ostwind 37 mm against tanks: the frag shell had penetration multiplier 0 against every tank class (medium and heavy) and the AP
    shell 0 against heavy tanks, so those hits could never penetrate; a non-penetrating hit did 1 percent damage (deflection damage
    multiplier 0.01), about 0.5 damage. Now: frag shell 0.1 against medium tanks and 0.05 against heavy tanks, AP shell 0.1 against
    heavy tanks (its 0.25 against medium tanks unchanged), and non-penetrating hits do 5 percent damage. Infantry, light-vehicle and
    light-tank entries unchanged. Only the two Ostwind weapon files (Ostheer and OKW Ostwind) are changed."""
    if not OSTWIND_TANK_FIX: return
    for rel in weapon_rels_built():
        b = os.path.basename(rel)[:-4]
        if b not in ('ostwind_flak_43_37mm_mp', 'ostwind_flak_43_37mm_api_mp'): continue
        t = load(rel)
        for ut, mt in tt_entries(t):
            v = OSTWIND_TANK_PEN.get((b, ut))
            if v is None: continue
            e = child(mt, 'penetration_multiplier')
            if e and e[2] < v: log['ai'].append([rel, 'target %s penetration_multiplier (Ostwind vs tanks)' % ut, e[2], v]); e[2] = v
        d = node(t, 'weapon_bag', 'deflection', 'deflection_damage_multiplier')
        if d and d[1] == 0 and d[2] < OSTWIND_DEFLECT: log['ai'].append([rel, 'deflection/deflection_damage_multiplier (Ostwind vs tanks)', d[2], OSTWIND_DEFLECT]); d[2] = OSTWIND_DEFLECT
# ---------------- 1.3.46: vehicle mobility (main build), Infantry build: AI builds no tanks ----------------
INFANTRY_OVERLAY = {}   # rel -> (template bytes, table) written to modified_infantry/ and used only by the Infantry build
def infantry_keep(rel):
    """Remember the current state of rel as the Infantry build's version (before a main-build-only change)."""
    if rel in INFANTRY_OVERLAY: return
    orig = changed[rel][0] if rel in changed else rgd.load(os.path.join(ATTR if os.path.exists(os.path.join(ATTR, rel)) else VANILLA_ATTR, rel))[0]
    INFANTRY_OVERLAY[rel] = (orig, copy.deepcopy(load(rel)))
VEH_SPEED = os.environ.get('VPLUS_VEHICLE_SPEED', '1') == '1'
VEH_LIGHT, VEH_LIGHT_TANK, VEH_TRACKED = 1.40, 1.40, 1.35
VEH_SPEED_CAP = 11.0   # m/s: the already-fast wheeled cars (M8, M20, AEC, 250) stop here instead of reaching 12-13
LIGHT_TANK_NAMES = ('m5a1_stuart', 't_70m', 't_60', 'panzer_ii_luchs')
# 1.4.6: heavy tanks that the boost made faster than in the base game keep their original pack speed (Command King Tiger uses king_tiger)
HEAVY_NO_BOOST = os.environ.get('VPLUS_HEAVY_NO_BOOST', '1') == '1'
HEAVY_TANK_NAMES = ('king_tiger', 'jagdtiger', 'tiger_sdkfz_181', 'tiger_ace', 'elefant', 'sturmtiger', 'm26_pershing', 'jumbo', 'isu_152', 'is-2', 'is_2')
def vehicle_mobility():
    """MAIN BUILD ONLY. Vehicles faster: top speed x1.45 for light vehicles, armoured cars, half-tracks and trucks, x1.40 for light
    tanks, x1.35 for medium and heavy tanks, tank destroyers, assault guns and SPGs. Acceleration and braking are scaled by the same
    factor, so every vehicle still takes the same time as before to reach top speed or stop (same sense of weight); turning rate is
    unchanged, so nothing handles twitchier. Aircraft, the Goliath and the 11 tanks that already run at base-game speed (the
    base-game copies given pack armour in 1.3.40) are not changed. The Infantry build keeps its transports as they were."""
    if not VEH_SPEED: return
    log['ai'].append(['', 'vehicle mobility: light x%s (cap %s m/s), light tanks x%s, tracked x%s' % (VEH_LIGHT, VEH_SPEED_CAP, VEH_LIGHT_TANK, VEH_TRACKED), '', ''])
    rels = [os.path.relpath(f, ATTR).replace('\\', '/') for f in glob.glob(os.path.join(ATTR, 'ebps', 'races', '*', 'vehicles', '**', '*_mp.rgd'), recursive=True)]
    rels += [r for r in vanilla_used_rels() if r.startswith('ebps/') and '/vehicles/' in r]
    rels += [r for r in list(changed) if r.startswith('ebps/races/') and '/vehicles/' in r and r.endswith('_mp.rgd') and vanilla_safe(r)]   # base-game vehicles earlier steps already changed (Puma and others)
    for rel in sorted(set(rels)):
        if rel in TANK_COUNTERPART or 'goliath' in rel: continue
        if HEAVY_NO_BOOST and any(n in os.path.basename(rel) for n in HEAVY_TANK_NAMES):
            log['ai'].append([rel, 'speed boost skipped (heavy tank, 1.4.6)', '', '']); continue
        t = load(rel); sp = node(t, 'moving_ext', 'speed_max'); rot = node(t, 'moving_ext', 'rotation_rate')
        if not sp or sp[1] != 0 or sp[2] <= 0 or (rot and rot[2] >= 1000): continue
        tl = node(t, 'type_ext', 'unit_type_list'); tags = {e[2] for e in tl[2] if e[1] == 3} if tl else set()
        b = os.path.basename(rel)
        if tags & {'light_vehicle', 'm5_halftrack', 'aef_wc51', 'halftrack'}: f = VEH_LIGHT
        elif any(n in b for n in LIGHT_TANK_NAMES): f = VEH_LIGHT_TANK
        else: f = VEH_TRACKED
        f = min(f, max(1.0, VEH_SPEED_CAP / sp[2]))
        if f <= 1.0: continue
        infantry_keep(rel)
        for k in ('speed_max', 'acceleration', 'deceleration'):
            e = node(t, 'moving_ext', k)
            if e and e[1] == 0 and e[2] > 0: nv = r4(e[2] * f); log['ai'].append([rel, 'moving_ext/%s (x%s, main build)' % (k, r4(f)), e[2], nv]); e[2] = nv
INF_NO_TANKS = os.environ.get('VPLUS_INFANTRY_AI_NO_TANKS', '1') == '1'
def infantry_ai_no_tanks():
    """INFANTRY BUILD ONLY. The skirmish AI (every difficulty -> economy group 'default' -> ai_economy/complete/default) gets build
    preference 0 for every tank, tank destroyer, assault gun and SPG squad (60 multiplayer squads, all factions; matched by their
    vehicle's armour class), so it builds infantry, support weapons and transports only. No ability in the game spawns these squads
    directly, so production is the only route. The player can still build them; the main build is unchanged."""
    if not INF_NO_TANKS: return
    rel = 'ai_economy/complete/default.rgd'
    if rel not in changed: load(rel)
    orig = changed[rel][0]; t = copy.deepcopy(load(rel))
    sq = node(t, 'ai_economy_bag', 'squads')
    if not sq or sq[1] != 101: log['ai'].append([rel, 'infantry no tanks', '', 'skipped: no list']); return
    have = {child(e[2], 'blueprint')[2] for e in sq[2] if child(e[2], 'blueprint')}
    TRACKED = ('medium_tank', 'heavy_tank')
    def etags(name):
        for root in (ATTR, VANILLA_ATTR):
            h = glob.glob(os.path.join(root, 'ebps', '**', name + '.rgd'), recursive=True)
            if h:
                et = rgd.load(h[0])[1]; tl = node(et, 'type_ext', 'unit_type_list'); mv = node(et, 'moving_ext', 'speed_max'); ro = node(et, 'moving_ext', 'rotation_rate')
                return ({e[2] for e in tl[2] if e[1] == 3} if tl else set()), mv is not None, (ro[2] if ro else 0)
        return set(), False, 0
    n = 0
    for f in sorted(glob.glob(os.path.join(VANILLA_ATTR, 'sbps', 'races', '*', '**', '*_mp.rgd'), recursive=True)):
        st = rgd.load(f)[1]; ul = node(st, 'squad_loadout_ext', 'unit_list')
        if not ul: continue
        for e in ul[2]:
            ty = child(e[2], 'type') if e[1] in (100, 101) else None
            if not ty or not ty[2]: continue
            tags, moves, rot = etags(ty[2].split(':')[-1])
            if moves and rot < 1000 and ('heavy_vehicle' in tags or tags & set(TRACKED)) and not tags & {'light_vehicle', 'm5_halftrack', 'aef_wc51', 'halftrack'}:
                name = os.path.basename(f)[:-4]
                if name not in have:
                    sq[2].append([H('squad_utility'), 100, [[H('per_unit_scale'), 0, 0.0], [H('blueprint'), 3, name], [H('utility_random_range_offset'), 0, -1.0], [H('utility'), 0, 0.0], [H('per_unit_scale_historical'), 0, 0.0]]])
                    have.add(name); n += 1; log['ai'].append([rel + ' (Infantry build)', 'squads/squad_utility %s utility 0 (AI builds no tanks)' % name, '', 'added'])
                break
    INFANTRY_OVERLAY[rel] = (orig, t)
def races_files(folder):
    """Files under <folder>/races/**: the pack's own plus vanilla ones the pack does not contain."""
    seen = {}
    for root in (ATTR, VANILLA_ATTR):
        for f in glob.glob(os.path.join(root, folder, 'races', '**', '*.rgd'), recursive=True):
            rel = os.path.relpath(f, root).replace('\\', '/')
            if rel not in seen: seen[rel] = f
    for rel in sorted(seen): yield seen[rel], rel

CAMO_EBPS_ABILITIES = ('blizzard_effect_deep_snow_camo',)   # snow camo that hides AT guns and crews in blizzards
def no_soldier_camouflage():
    """Only snipers hide. Every other unit (soldiers, crews, MG and AT gun teams, mortars, emplacements, vehicles) has no camouflage:
    an empty camouflage_type means no camouflage (the pack uses it on mines and spawners). Mines (tp_mine) are left alone."""
    for f, rel in races_files('ebps'):
        low = rel.lower()
        if 'sniper' in low or '/camouflage/' in low or '/campaign/' in low: continue
        raw = open(f, 'rb').read()
        if b'tp_global' not in raw and not any(a.encode() in raw for a in CAMO_EBPS_ABILITIES): continue
        t = load(rel); ce = node(t, 'camouflage_ext', 'camouflage_type')
        if ce and ce[2] == 'tp_global':
            log['ai'].append([rel, 'camouflage_ext/camouflage_type (no hiding when stopped)', ce[2], '']); ce[2] = ''
            pa = node(t, 'camouflage_ext', 'permanently_activated')
            if pa and pa[2] is True and 'mine' not in low:
                log['ai'].append([rel, 'camouflage_ext/permanently_activated (never hidden, always visible)', True, False]); pa[2] = False
        def strip(tab):
            for e in list(tab):
                if e[1] in (100, 101): strip(e[2])
                elif e[1] == 3 and isinstance(e[2], str) and e[2] in CAMO_EBPS_ABILITIES:
                    tab.remove(e); log['ai'].append([rel, 'ability ' + e[2], e[2], '(removed)'])
        strip(t)

CAMO_ABILITIES = ('camo_prone_mp', 'auto_camouflage_mp')   # prone camo, and auto-camo in cover (MG42 squad, AT gun squads, Raketen ...)

def remove_camo_prone():
    """Squads hide when prone or in cover (camo abilities). Only snipers keep them: remove the references from all other squads."""
    for f, rel in races_files('sbps'):
        if 'sniper' in rel.lower() or b'camo' not in open(f, 'rb').read(): continue
        t = load(rel)
        def strip(tab):
            for e in list(tab):
                if e[1] in (100, 101):
                    strip(e[2])
                elif e[1] == 3 and isinstance(e[2], str) and e[2].endswith(CAMO_ABILITIES):
                    tab.remove(e); log['ai'].append([rel, 'ability ' + e[2], e[2], '(removed)'])
        strip(t)

def add_bar_suppression():
    """BAR squads get the suppressing-fire toggle the MG squads have (bar_suppression_ability)."""
    src = None
    for f in glob.glob(os.path.join(ATTR, 'sbps', 'races', 'german', 'soldiers', 'mg42_heavy_machine_gun_squad', '*.rgd')):
        d_, t_ = rgd.load(f); src = t_
    if src is None: return
    entry = None
    def find(tab):
        nonlocal entry
        for e in tab:
            if e[1] in (100, 101): find(e[2])
            if e[1] == 3 and isinstance(e[2], str) and e[2].endswith('bar_suppression_ability') and entry is None: entry = copy.deepcopy(e)
    find(src)
    if entry is None: return
    for f in sorted(glob.glob(os.path.join(ATTR, 'sbps', 'races', 'aef', 'soldiers', '**', '*bar*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        if '/bar' not in rel.lower(): continue
        t = load(rel)
        ab = node(t, 'abilities')
        if ab is None or ab[1] != 100: continue
        ab[2].append(copy.deepcopy(entry)); log['ai'].append([rel, 'abilities', '', 'bar_suppression_ability added'])

def cover_and_manpower_and_at_los():
    """green cover (tp_light) takes 40% less damage; AI manpower x1.25 standard, x1.5 hard/hardest; anti-tank guns
    do not require line of sight (fire up and down)."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel)
        e = node(t, 'weapon_bag', 'cover_table', 'tp_light', 'damage_multiplier')
        if e and e[2] != 0.6: log['ai'].append([rel, 'cover_table/tp_light/damage_multiplier', e[2], 0.6]); e[2] = 0.6
        if is_at_gun(rel):
            e2 = node(t, 'weapon_bag', 'behaviour', 'artillery_force_obey_los')
            if e2 and e2[2]: log['ai'].append([rel, 'behaviour/artillery_force_obey_los', True, False]); e2[2] = False
    MANPOWER = {'easy': 10.0, 'standard': 12.5, 'hard': 12.5, 'hardest': 12.5}   # base 5.0: x2 easy, x2.5 standard / hard / expert (MG fights drained the AI)
    for f in sorted(glob.glob(os.path.join(ATTR, 'ai_settings', '*.rgd'))):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel)
        m = node(t, 'ai_settings_bag', 'skirmish_settings', 'resource', 'manpower_mult')
        if not m: continue
        for k, v in MANPOWER.items():
            if rel.endswith('_%s.rgd' % k) and m[2] != v: log['ai'].append([rel, 'manpower_mult', m[2], v]); m[2] = v

def defences_vanilla_territory():
    """Defences (bunkers, MG nests, AT guns, trenches) may be built anywhere the player can build. Vanilla does not
    require own territory; the source data does. Restore the vanilla values of must_be_in_territory and must_be_in_supply_territory."""
    VAN = VANILLA_ATTR
    keys = ('must_be_in_territory', 'must_be_in_supply_territory')
    for f in sorted(glob.glob(os.path.join(ATTR, 'ebps', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); low = rel.lower()
        if not any(x in low for x in ('defensive', 'emplacement', 'at_gun', 'bunker', 'trench', 'mg_nest', 'guardpost')): continue
        vf = os.path.join(VAN, rel)
        if not os.path.exists(vf): continue
        t = load(rel); _, vt = rgd.load(vf)
        for k in keys:
            e = node(t, 'construction_ext', k); v = node(vt, 'construction_ext', k)
            if e and v and e[2] != v[2]:
                log['ai'].append([rel, 'construction_ext/' + k, e[2], v[2]]); e[2] = v[2]


def vanilla_tracers():
    """The tracer LOOK of infantry small arms and anti-tank guns is the vanilla one: vanilla tracer speed and
    always-visible flag, looked up by the tracer name (the names already match vanilla). The bullet, its physics,
    damage, impact and smoke are untouched."""
    van = {}
    for x in glob.glob(os.path.join(VANILLA_ATTR, 'weapon', '**', '*.rgd'), recursive=True):
        _, vt = rgd.load(x)
        tn = node(vt, 'weapon_bag', 'fx_tracer_name')
        if tn and tn[2] and tn[2] not in van:
            sp = node(vt, 'weapon_bag', 'fx_tracer_speed'); av = node(vt, 'weapon_bag', 'fx_always_visible')
            van[tn[2]] = (sp[2] if sp else None, av[2] if av else None)
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); low = rel.lower()
        if not (is_at_gun(rel) or 'small_arms' in low or 'anti_tank' in low): continue
        t = load(rel)
        tn = node(t, 'weapon_bag', 'fx_tracer_name')
        if not (tn and tn[2] in van): continue
        sp_v, av_v = van[tn[2]]
        sp = node(t, 'weapon_bag', 'fx_tracer_speed')
        if sp and sp_v is not None and sp[2] != sp_v:
            log['ai'].append([rel, 'weapon_bag/fx_tracer_speed (vanilla tracer look)', sp[2], sp_v]); sp[2] = sp_v
        av = node(t, 'weapon_bag', 'fx_always_visible')
        if av and av_v is not None and av[2] != av_v:
            log['ai'].append([rel, 'weapon_bag/fx_always_visible (vanilla tracer look)', av[2], av_v]); av[2] = av_v


def expert_ai():
    """'Expert' AI (hardest files): faster reinforcements and a stronger catch-up manpower bonus, so the AI keeps units alive
    and rebuilds when it is losing. Manpower stays at the x1.5 value set in cover_and_manpower_and_at_los()."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'ai_settings', '*_hardest.rgd'))):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel)
        cb = node(t, 'ai_settings_bag', 'skirmish_settings', 'catchup', 'catchup_max_manpower_bonus')
        if cb and cb[2] != 2.5: log['ai'].append([rel, 'catchup/catchup_max_manpower_bonus', cb[2], 2.5]); cb[2] = 2.5
        rf = node(t, 'ai_settings_bag', 'skirmish_settings', 'reinforce', 0xa929d6d6)
        if rf and rf[2] != 5.0: log['ai'].append([rel, 'reinforce/0xa929d6d6 (reinforcement interval)', rf[2], 5.0]); rf[2] = 5.0


def mg_cease_default():
    """Suppressing-fire toggle on the machine guns starts in the 'cease' state (is_default_action True) so it shows as the default."""
    rel = 'abilities/aef/timed_ability/bar_suppression_ability.rgd'; t = load(rel)
    e = node(t, 'ability_bag', 'is_default_action')
    if e and not e[2]: log['ai'].append([rel, 'ability_bag/is_default_action', False, True]); e[2] = True


MG_SUPPRESSION_KEYS = (('suppression', 'amount'), ('suppression', 'nearby_suppression_radius'), ('suppression', 'nearby_suppression_multiplier'),
    ('suppression', 'target_suppressed_multipliers', 'suppression_multiplier'), ('suppression', 'target_suppressed_multipliers', 'accuracy_multiplier'),
    ('suppression', 'target_pinned_multipliers', 'suppression_multiplier'), ('suppression', 'target_pinned_multipliers', 'accuracy_multiplier'))
def mg_suppression():
    """Machine guns pin squads: the suppression values are vanilla (the source had amount 0, so nothing was pinned).
    Only suppression is copied. Damage, accuracy and range are not touched."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', 'machine_gun', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        if 'sub_machine_gun' in rel.lower(): continue
        vf = os.path.join(VANILLA_ATTR, rel)
        if not os.path.exists(vf): continue
        t = load(rel); _, vt = rgd.load(vf)
        for path in MG_SUPPRESSION_KEYS:
            e = node(t, 'weapon_bag', *path); v = node(vt, 'weapon_bag', *path)
            if e and v and e[2] != v[2]:
                log['ai'].append([rel, 'weapon_bag/' + '/'.join(path) + ' (MG pin)', e[2], v[2]]); e[2] = v[2]


COVER_SUPPRESSION_TYPES = ('tp_z_bunker', 'tp_trench', 'tp_garrison_cover', 'tp_garrison_halftrack', 'tp_negative', 'tp_open', 'tp_light', 'tp_heavy', 'tp_z_emplacement', 'tp_smoke', 'tp_zz_team_weapon_heavy', 'tp_defcover', 'tp_defcover_narrow')
def mg_cover_and_priority():
    """MG pin and command: cover suppression multipliers and priority/current_target are vanilla on machine guns.
    Source bunker/trench/garrison cover suppressed nothing or differed from vanilla; current_target priority was 2.0 vs vanilla 8.0.
    Damage, range and accuracy are not touched."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', 'machine_gun', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        if 'sub_machine_gun' in rel.lower(): continue
        vf = os.path.join(VANILLA_ATTR, rel)
        if not os.path.exists(vf): continue
        t = load(rel); _, vt = rgd.load(vf)
        paths = [('priority', 'current_target')]   # suppression stays Kriegspiel (1.2.36)
        # cover damage on MG fire: vanilla bunker/trench/garrison/halftrack reduce it; Kriegspiel has 1.0 everywhere.
        # tp_light (green) keeps the 0.6 set by cover_and_manpower_and_at_los.
        paths += [('cover_table', ct, 'damage_multiplier') for ct in COVER_SUPPRESSION_TYPES if ct not in ('tp_light', 'tp_defcover')]
        # yellow (medium) cover on MG fire: 0.5 damage (vanilla is 1.0 here, Kriegspiel 1.0)
        for path, val in ((('cover_table', 'tp_defcover', 'damage_multiplier'), 0.5), (('cover_table', 'tp_defcover_narrow', 'damage_multiplier'), 0.5)):
            e = node(t, 'weapon_bag', *path)
            if e and e[2] != val: log['ai'].append([rel, 'weapon_bag/' + '/'.join(path) + ' (MG yellow cover)', e[2], val]); e[2] = val
        for k_, v_ in MG_PRIORITY.items():     # closest target first
            e_ = node(t, 'weapon_bag', 'priority', *k_.split('/'))
            if e_ and e_[2] != v_: log['ai'].append([rel, 'weapon_bag/priority/%s (MG closest first)' % k_, e_[2], v_]); e_[2] = v_
        for path in paths:
            e = node(t, 'weapon_bag', *path); v = node(vt, 'weapon_bag', *path)
            if e and v and e[2] != v[2]:
                log['ai'].append([rel, 'weapon_bag/' + '/'.join(path) + ' (MG pin/command)', e[2], v[2]]); e[2] = v[2]


def soldier_hitpoints_vanilla():
    """Infantry health: Kriegspiel soldiers have 30 hitpoints, vanilla 80 (82 for 3 units). Set each soldier to its vanilla value."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'ebps', 'races', '**', 'soldiers', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        vf = os.path.join(VANILLA_ATTR, rel)
        if not os.path.exists(vf): continue
        t = load(rel); _, vt = rgd.load(vf)
        e = node(t, 'health_ext', 'hitpoints'); v = node(vt, 'health_ext', 'hitpoints')
        if e and v and e[2] != v[2]:
            log['ai'].append([rel, 'health_ext/hitpoints (infantry HP)', e[2], v[2]]); e[2] = v[2]


def small_arms_cover():
    """Cover vs all small arms (rifles, SMGs, MGs, snipers): green (light, house, bunker) 0.6, yellow 0.5, others vanilla.
    Kriegspiel had 1.0 everywhere, so enemy rifle and SMG fire ignored cover too."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', 'small_arms', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        vf = os.path.join(VANILLA_ATTR, rel)
        if not os.path.exists(vf): continue
        t = load(rel); _, vt = rgd.load(vf)
        for ct in COVER_SUPPRESSION_TYPES:
            if ct == 'tp_light': continue
            path = ('cover_table', ct, 'damage_multiplier')
            e = node(t, 'weapon_bag', *path); v = node(vt, 'weapon_bag', *path)
            if ct in ('tp_defcover', 'tp_defcover_narrow'): want = 0.5          # yellow (medium)
            elif ct in ('tp_garrison_cover', 'tp_z_bunker'): want = 0.6        # house and bunker are green cover
            else: want = v[2] if v else None                                   # vanilla for the rest
            if e and want is not None and e[2] != want:
                log['ai'].append([rel, 'weapon_bag/' + '/'.join(path) + ' (small arms cover)', e[2], want]); e[2] = want


def mg_target_infantry_first():
    """MG target table: the first entry becomes infantry with vanilla values (suppression 100, penetration 1.0).
    Kriegspiel's first entry was a truck (aef_wc51), so the MG fired at vehicles before infantry. Tank immunity entries stay in place."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', 'machine_gun', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        if 'sub_machine_gun' in rel.lower(): continue
        t = load(rel)
        ut = node(t, 'weapon_bag', 0x919f2f95, 0x39ba6fe8, 'unit_type')
        if not ut or ut[2] == 'infantry': continue
        log['ai'].append([rel, 'weapon_bag/target_table first unit_type (MG infantry first)', ut[2], 'infantry']); ut[2] = 'infantry'


def suppression_icon_vanilla():
    """Suppression button icon: the suppressing-fire icon (vanilla), not Kriegspiel's phosphorus-rounds icon. Hotkey unchanged."""
    rel = 'abilities/aef/timed_ability/bar_suppression_ability.rgd'; t = load(rel)
    icon = 'Icons_abilities_ability_aef_suppressing_fire'
    for path in (('ability_bag', 'ui_info', 'icon_name'), ('ability_bag', 'ui_info', 'icon_alternate_name'),
                 ('ability_bag', 'action_list', 'start_self_actions', 'change_target_action', 'actions', 'ui_unit_modifier_action', 'icon_name')):
        e = node(t, *path)
        if e and e[2] != icon:
            log['ai'].append([rel, '/'.join(path), e[2], icon]); e[2] = icon


def mg_suppression_minus_20():
    """Pin strength is 20% lower than the vanilla values set in 1.2.19 and 1.2.30. Only suppression values change:
    the base amount, the suppressed and pinned suppression multipliers, and the infantry target suppression (100 -> 80)."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', 'machine_gun', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        if 'sub_machine_gun' in rel.lower(): continue
        t = load(rel)
        paths = [('suppression', 'amount'), ('suppression', 'target_suppressed_multipliers', 'suppression_multiplier'),
                 ('suppression', 'target_pinned_multipliers', 'suppression_multiplier')]
        for path in paths:
            e = node(t, 'weapon_bag', *path)
            if e and e[1] == 0 and e[2] > 0:
                nv = e[2] * 0.8; log['ai'].append([rel, 'weapon_bag/' + '/'.join(path) + ' (pin -20%)', e[2], nv]); e[2] = nv
        e = node(t, 'weapon_bag', 0x919f2f95, 0x39ba6fe8, 0xef876010, 'suppression_multiplier')
        if e and e[1] == 1 and e[2] == 100.0:
            log['ai'].append([rel, 'target_table infantry/suppression_multiplier (pin -20%)', 100.0, 80.0]); e[2] = 80.0


LIGHT_VEHICLE_TYPES = ('vehicle', 'm5_halftrack', 'panzer_ii_luchs')
def light_vehicle_damage_plus_10():
    """Light vehicles take 10% more damage from every weapon. Done in each weapon's unit-type table for the light vehicle entries.
    Tanks (heavy_vehicle and the tank types) are not changed."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        t = load(rel)
        wb = child(t, 'weapon_bag')
        if not wb: continue
        tt = child(wb[2], 0x919f2f95)
        if not tt or tt[1] != 100: continue
        for item in tt[2]:
            if item[1] != 100: continue
            ut = child(item[2], 'unit_type')
            if not ut or ut[2] not in LIGHT_VEHICLE_TYPES: continue
            sub = child(item[2], 0xef876010)
            dm = child(sub[2], 'damage_multiplier') if sub and sub[1] == 100 else None
            if dm and dm[2]:
                nv = round(dm[2] * 1.1, 4)
                log['ai'].append([rel, 'target_table ' + ut[2] + '/damage_multiplier (light vehicle +10%)', dm[2], nv]); dm[2] = nv


def gun_elevation_free():
    """Anti-tank guns and small arms (MGs, rifles, infantry AT rifles) aim up and down freely within their cone.
    Kriegspiel limited elevation to -5 (down) and +22 (up). Now -60 and +60. Traverse (left and right) is unchanged. Tanks are not touched."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); low = rel.lower()
        if not (is_at_gun(rel) or 'small_arms' in low or 'anti_tank' in low): continue
        t = load(rel)
        for k, val in (('max_down', -60.0), ('max_up', 60.0)):
            e = node(t, 'weapon_bag', 'tracking', 'normal', k)
            if e and e[2] != val:
                log['ai'].append([rel, 'weapon_bag/tracking/normal/' + k + ' (elevation free)', e[2], val]); e[2] = val


def infantry_no_tracer():
    """Infantry rifles, SMGs and AT rifles: no tracer effect (the trace is the tracer effect, fx_tracer_name). Machine guns and guns keep theirs."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', 'small_arms', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); low = rel.lower()
        if 'machine_gun' in low or 'sub_machine_gun' in low and False: continue
        if 'machine_gun' in low: continue
        t = load(rel)
        tn = node(t, 'weapon_bag', 'fx_tracer_name')
        if tn and tn[2]:
            log['ai'].append([rel, 'weapon_bag/fx_tracer_name (infantry: no trace)', tn[2], '']); tn[2] = ''


def bar_suppression_icon_vanilla():
    """Cease / suppressing fire button: the vanilla suppressing-fire icon (Kriegspiel used the phosphorus-rounds icon)."""
    rel = 'abilities/aef/timed_ability/bar_suppression_ability.rgd'; t = load(rel)
    e = node(t, 'ability_bag', 'ui_info', 'icon_name')
    if e and e[2] != 'Icons_abilities_ability_aef_suppressing_fire':
        log['ai'].append([rel, 'ability_bag/ui_info/icon_name', e[2], 'Icons_abilities_ability_aef_suppressing_fire']); e[2] = 'Icons_abilities_ability_aef_suppressing_fire'


def mg_pin_shorter():
    """Pin lasts shorter: the pinned suppression multiplier is halved (no direct duration key was found in the weapon files)."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', 'machine_gun', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        if 'sub_machine_gun' in rel.lower(): continue
        t = load(rel)
        e = node(t, 'weapon_bag', 'suppression', 'target_pinned_multipliers', 'suppression_multiplier')
        if e and e[1] == 0 and e[2] > 0:
            nv = round(e[2] * 0.5, 4); log['ai'].append([rel, 'weapon_bag/suppression/target_pinned_multipliers/suppression_multiplier (pin shorter)', e[2], nv]); e[2] = nv


def infantry_vanilla_trace():
    """Infantry rifles, SMGs, pistols and AT rifles draw their trace the vanilla way: no projectile entity (hitscan, the vanilla
    way) so the weapon's fx tracer (name, speed, visibility) is what the player sees. Damage, accuracy, range, cover,
    suppression and every other number are untouched. Machine guns and guns keep their own."""
    van = {}
    for x in glob.glob(os.path.join(VANILLA_ATTR, 'weapon', '**', '*.rgd'), recursive=True):
        _, vt = rgd.load(x)
        tn = node(vt, 'weapon_bag', 'fx_tracer_name')
        if tn and tn[2] and tn[2] not in van:
            g = lambda k: (node(vt, 'weapon_bag', k) or [0, 0, None])[2]
            van[tn[2]] = (g('fx_tracer_speed'), g('fx_always_visible'), g('fx_munition_name'))
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', 'small_arms', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        if 'machine_gun' in rel.lower(): continue
        t = load(rel); wb = child(t, 'weapon_bag')
        pr = node(wb[2], 'projectile', 'projectile') if wb else None
        if not pr or ':bullet_' not in pr[2]: continue
        log['ai'].append([rel, 'weapon_bag/projectile/projectile (infantry vanilla trace)', pr[2], '']); pr[2] = ''
        tn = node(t, 'weapon_bag', 'fx_tracer_name')
        if tn and tn[2] in van:
            for k, v in zip(('fx_tracer_speed', 'fx_always_visible', 'fx_munition_name'), van[tn[2]]):
                e = node(t, 'weapon_bag', k)
                if e and v is not None and e[2] != v: log['ai'].append([rel, 'weapon_bag/%s (vanilla trace)' % k, e[2], v]); e[2] = v


INFANTRY_WEAPON_DIRS = ('single_fire', 'sub_machine_gun', 'light_machine_gun', 'infantry_anti_tank_weapon')   # rifles, pistols, shotguns, SMGs, carried LMGs, AT rifles. Team MGs (heavy_machine_gun) and vehicle weapons keep theirs
VEHICLE_WORDS = ('vehicle', 'pintle', 'coax', 'hull', 'turret', 'scout_car', 'kubelwagen', 'halftrack', 'sdkfz', 'luchs', 'puma', 'hetzer', 'panther', 'stug',
                 'tiger', 'jagd', 'brummbar', 'ostwind', 'panzer', 'sherman', 'pershing', 'stuart', 'greyhound', 'm20', 'churchill', 'cromwell', 'comet', 'aec',
                 't34', 't-70', 't-60', 'firefly', 'croc', 'avre', 'dodge', 'carrier', 'sws', 'wurfrahmen', 'goliath', 'sturmtiger', 'elefant', 'stuka', 'mounted')
INFANTRY_NAME_WORDS = ('panzerbusche', 'panzer_grenadier', 'panzergren', 'panzerfusilier', 'vehicle_crew', 'avre_crew')   # infantry weapons whose name contains a vehicle word
_VEH_WEAPONS = None
def vehicle_weapon_names():
    """Weapons that a vehicle blueprint mounts. The light_machine_gun folder holds both carried LMGs and vehicle MGs, so the folder alone
    cannot tell them apart."""
    global _VEH_WEAPONS
    if _VEH_WEAPONS is None:
        _VEH_WEAPONS = set()
        for f in glob.glob(os.path.join(ATTR, 'ebps', 'races', '*', 'vehicles', '**', '*.rgd'), recursive=True):
            try: tab = rgd.load(f)[1]
            except Exception: continue
            def walk(x):
                for e in x:
                    if e[1] == 3 and rgd.name(e[0]) == 'weapon' and e[2]: _VEH_WEAPONS.add(e[2].split(':')[-1])
                    elif e[1] in (100, 101): walk(e[2])
            walk(tab)
    return _VEH_WEAPONS
def infantry_weapon_files():
    veh = vehicle_weapon_names()
    for f, rel in weapon_files('*.rgd'):
        nm = os.path.basename(rel)[:-4]
        if nm in veh or (any(w in nm for w in VEHICLE_WORDS) and not any(w in nm for w in INFANTRY_NAME_WORDS)): continue
        if any('/' + d + '/' in rel for d in INFANTRY_WEAPON_DIRS): yield f, rel


def lmg_moving_variants_same_range():
    """Carried LMG '_moving' / '_moving_no_prone' weapons exist only in vanilla (range 35); the pack's generic LMG has the V+ range.
    A squad that fires on the move (Obersoldaten MG34, Grenadier MG42 ...) has to get close with them. They get the generic weapon's range."""
    for f, rel in weapon_files('light_machine_gun', '*.rgd'):
        nm = os.path.basename(rel)[:-4]
        if '_moving' not in nm: continue
        base = nm.split('_moving')[0]
        gen = [r for r in (rel.rsplit('/', 1)[0] + '/' + base + '_generic_mp.rgd', rel.rsplit('/', 1)[0] + '/' + base + '_mp.rgd', rel.rsplit('/', 1)[0] + '/' + base + '_moving_mp.rgd')
               if os.path.exists(os.path.join(BUILT_PACK_ATTR, r)) or r in changed]
        if not gen: continue
        g = load(gen[0]); t = load(rel)
        for k in ('max', 'min'):
            a_ = node(g, 'weapon_bag', 'range', k); b_ = node(t, 'weapon_bag', 'range', k)
            if a_ and b_ and a_[2] != b_[2]:
                if k == 'max': log['ranges'].append([rel, 'LMG_MOVING_SAME_AS_GENERIC', '', b_[2], a_[2], '', '', '', '', '', ''])
                b_[2] = a_[2]
        for k in ('near', 'mid', 'far'):
            a_ = node(g, 'weapon_bag', 'range', 'distance', k); b_ = node(t, 'weapon_bag', 'range', 'distance', k)
            if a_ and b_ and a_[2] != b_[2]: b_[2] = a_[2]


def infantry_no_trace():
    """Infantry (rifles, pistols, shotguns, SMGs, carried LMGs, AT rifles): no trace at all. The weapon plays no tracer effect and
    its bullet is not drawn. A bullet entity that a vehicle weapon or team MG still fires (as it is after the MG changes) is not
    hidden: the infantry weapon gets its own invisible copy of it (same flight, damage and impacts) and points at that.
    Team MGs, vehicle MGs and guns keep their trace."""
    inf_rels = {rel for f, rel in infantry_weapon_files()}
    def peek_proj(f, rel):
        t = changed[rel][1] if rel in changed else rgd.load(f)[1]
        pe = node(t, 'weapon_bag', 'projectile', 'projectile')
        return pe[2].split(':')[-1] if pe and pe[2] else ''
    others = set()                                  # bullets still fired by something that is not infantry
    for f, rel in weapon_files('*.rgd'):
        if rel in inf_rels: continue
        b_ = peek_proj(f, rel)
        if b_.startswith('bullet_'): others.add(b_)
    variants = {}
    def bullet_file(name):
        for root in (ATTR, VANILLA_ATTR):
            q = os.path.join(root, 'ebps', 'projectile', name + '.rgd')
            if os.path.exists(q): return q
    hidden = set()
    for f, rel in infantry_weapon_files():
        t = load(rel)
        tn = node(t, 'weapon_bag', 'fx_tracer_name')
        if tn and tn[2]:
            log['ai'].append([rel, 'weapon_bag/fx_tracer_name (infantry: no trace)', tn[2], '']); tn[2] = ''
        wb = child(t, 'weapon_bag'); pr = node(wb[2], 'projectile', 'projectile') if wb else None
        if not pr or ':bullet_' not in pr[2]: continue
        pre, name = pr[2].split(':', 1)
        bf = bullet_file(name)
        if not bf: continue
        if name in others:
            if name not in variants:
                var = name + '_inf'; d_, t_ = rgd.load(bf); t_ = copy.deepcopy(t_)
                child(t_, 'pbgid')[2] = new_id()
                vis = node(t_, 'entity_blueprint_ext', 'is_visible_in_game'); vis[2] = False
                added['ebps/projectile/%s.rgd' % var] = (d_, t_)
                log['gunfire_new_blueprints'].append(['ebps/projectile/%s.rgd' % var, 'copy of %s for infantry' % name, 'is_visible_in_game=False'])
                variants[name] = var
            pr[2] = pre + ':' + variants[name]
        elif name not in hidden:
            hidden.add(name)
            rel_b = 'ebps/projectile/%s.rgd' % name; bt = load(rel_b); vis = node(bt, 'entity_blueprint_ext', 'is_visible_in_game')
            if vis and vis[2]:
                log['gunfire_new_blueprints'].append([rel_b, 'infantry bullet', 'is_visible_in_game=False']); vis[2] = False


MG_SUPPRESS = {'accuracy': 0.5, 'burst': 1.5, 'cooldown': 0.5, 'scatter': 1.5}   # what the toggle used to apply when switched ON
def mg_suppression_is_default():
    """Suppressing fire is the MG's normal mode and the toggle switches to Targeted Fire.
    The ability used to apply (on): accuracy x0.5, burst x1.5, cooldown x0.5, scatter x1.5 on hardpoint 1. Now the MG weapons carry
    those values themselves and the ability applies the reciprocals, so ON = targeted (accurate, shorter bursts).
    Button text follows: default button 'Targeted Fire', active button 'Suppressing Fire' (names, help and icons swapped)."""
    rel = 'abilities/aef/timed_ability/bar_suppression_ability.rgd'; t = load(rel)
    am = node(t, 'ability_bag', 'action_list', 'start_self_actions', 'apply_modifiers_action', 'modifiers')
    inv = {'accuracy_weapon_modifier': MG_SUPPRESS['accuracy'], 'weapon_burst_length_modifier': MG_SUPPRESS['burst'],
           'cooldown_weapon_modifier': MG_SUPPRESS['cooldown'], 'weapon_scatter': MG_SUPPRESS['scatter']}
    for m in am[2]:
        v = child(m[2], 'value'); nm_ = rgd.name(m[0])
        if nm_ in inv and v and v[2] == inv[nm_]:
            log['ai'].append([rel, 'modifiers/%s/value (suppressing is the default, toggle = targeted)' % nm_, v[2], r4(1.0 / v[2])]); v[2] = r4(1.0 / v[2])
    done = set()
    for f in sorted(glob.glob(os.path.join(ATTR, 'sbps', '**', '*.rgd'), recursive=True)):
        if b'bar_suppression_ability' not in open(f, 'rb').read(): continue
        types = []
        walk(rgd.load(f)[1], lambda p, e: types.append(e[2].split(':')[-1]) if p[-1] == 'type' and e[1] == 3 and isinstance(e[2], str) else None)
        for ty in types:
            erel = rel_of(ty, 'ebps')
            if not erel: continue
            hl = node(load(erel), 'combat_ext', 'hardpoints')
            if not hl or not hl[2]: continue
            wt = child(hl[2][0][2], 'weapon_table')           # hardpoint 1: the one the ability targets
            for we in (wt[2] if wt else []):
                refs = [x[2] for x in we[2] if x[1] == 3 and x[2] and rgd.name(x[0]) == 'weapon'] if we[1] in (100, 101) else []
                for r in refs:
                    wrel = rel_of(r.split(':')[-1], 'weapon')
                    if not wrel or 'heavy_machine_gun' not in wrel or wrel in done: continue
                    done.add(wrel); wt_ = load(wrel)
                    for path, k in ((('accuracy', 'near'), 'accuracy'), (('accuracy', 'mid'), 'accuracy'), (('accuracy', 'far'), 'accuracy'),
                                    (('burst', 'duration', 'min'), 'burst'), (('burst', 'duration', 'max'), 'burst'),
                                    (('cooldown', 'duration', 'min'), 'cooldown'), (('cooldown', 'duration', 'max'), 'cooldown'),
                                    (('scatter', 'angle_scatter'), 'scatter')):
                        e = node(wt_, 'weapon_bag', *path)
                        if e and e[1] == 0:
                            old = e[2]; e[2] = r4(old * MG_SUPPRESS[k]); log['mg_hitscan'].append([wrel, '/weapon_bag/' + '/'.join(path) + ' (suppressing fire default)', old, e[2]])
    pairs = [('icon_name', 'icon_alternate_name'), ('screen_name', 'screen_name_alternate'), ('help_text', 'help_text_alternate')]
    for a, b in pairs:
        ea = node(t, 'ability_bag', 'ui_info', a); eb = node(t, 'ability_bag', 'ui_info', b)
        if ea and eb and ea[1] == eb[1]:
            log['ai'].append([rel, 'ability_bag/ui_info/%s <-> %s (default = Targeted Fire button)' % (a, b), ea[2], eb[2]]); ea[2], eb[2] = eb[2], ea[2]


def infantry_bullet_hidden():
    """Infantry rifles, SMGs and AT rifles: the bullet has no shell model (is_visible_in_game False), as in the repo's 1.2.1 build.
    The tracer name and speed stay vanilla. Machine guns keep theirs."""
    seen = set()
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', 'small_arms', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        if 'machine_gun' in rel.lower(): continue
        t = load(rel); wb = child(t, 'weapon_bag'); pr = node(wb[2], 'projectile', 'projectile') if wb else None
        if not pr or ':bullet_' not in pr[2]: continue
        name = pr[2].split(':', 1)[1]
        if name in seen: continue
        seen.add(name)
        brel = 'ebps/projectile/%s.rgd' % name
        if not os.path.exists(os.path.join(ATTR, brel)): continue
        bt = load(brel); vis = node(bt, 'entity_blueprint_ext', 'is_visible_in_game')
        if vis and vis[2]:
            log['gunfire_new_blueprints'].append([brel, 'infantry bullet', 'is_visible_in_game=False (subtle infantry fire, 1.2.1)']); vis[2] = False


def bar_suppression_swap_ui():
    """Button states: default shows 'Suppressing Fire' (yellow icon, longer burst); while it is on the button shows
    'Cease Suppressing Fire' (orange icon, shorter bursts). Kriegspiel had the two states the other way round, so the
    icon, name and help text of the default and alternate states are swapped."""
    rel = 'abilities/aef/timed_ability/bar_suppression_ability.rgd'; t = load(rel)
    pairs = [('icon_name', 'icon_alternate_name'), ('screen_name', 'screen_name_alternate'), ('help_text', 'help_text_alternate')]
    for a, b in pairs:
        ea = node(t, 'ability_bag', 'ui_info', a); eb = node(t, 'ability_bag', 'ui_info', b)
        if ea and eb and ea[1] == eb[1]:
            log['ai'].append([rel, 'ability_bag/ui_info/%s <-> %s (button states swapped)' % (a, b), ea[2], eb[2]])
            ea[2], eb[2] = eb[2], ea[2]


def mg_suppression_default_on():
    """Suppressing fire is the default on machine guns (is_default_action True), so the MG starts suppressing.
    Clicking the button ceases it. Note: a default action can hide the attack cursor (1.2.23 turned it off for that reason)."""
    rel = 'abilities/aef/timed_ability/bar_suppression_ability.rgd'; t = load(rel)
    e = node(t, 'ability_bag', 'is_default_action')
    if e and not e[2]: log['ai'].append([rel, 'ability_bag/is_default_action (suppressing fire default on)', False, True]); e[2] = True


def bar_suppression_movable_default_on():
    """Suppressing fire on by default on MGs, and the squad can still be ordered to move.
    The change_target_action (squad-wide target change) is removed from the ability; its accuracy, cooldown, burst and scatter modifiers stay."""
    rel = 'abilities/aef/timed_ability/bar_suppression_ability.rgd'; t = load(rel)
    e = node(t, 'is_default_action')
    e = node(t, 'ability_bag', 'is_default_action')
    if e and not e[2]: log['ai'].append([rel, 'ability_bag/is_default_action (suppressing fire default on)', False, True]); e[2] = True
    parent = node(t, 'ability_bag', 'action_list', 'start_self_actions')
    if parent and parent[1] in (100, 101):
        before = len(parent[2])
        parent[2][:] = [x for x in parent[2] if x[0] != H('change_target_action')]
        if len(parent[2]) != before: log['ai'].append([rel, 'ability_bag/action_list/start_self_actions/change_target_action (removed so MGs can move)', 'present', 'removed'])


def bar_suppression_text_kriegspiel():
    """Button text as Kriegspiel's own file: screen_name / help_text (default) are the original values, the alternate too.
    Default is off (is_default_action False), the MG keeps its normal orders. The target-change block stays as Kriegspiel's."""
    rel = 'abilities/aef/timed_ability/bar_suppression_ability.rgd'; t = load(rel)
    _, src = rgd.load(os.path.join(ATTR, rel))
    for name in ('screen_name', 'screen_name_alternate', 'help_text', 'help_text_alternate'):
        e = node(t, 'ability_bag', 'ui_info', name); se = node(src, 'ability_bag', 'ui_info', name)
        if e and se and e[2] != se[2]:
            log['ai'].append([rel, 'ability_bag/ui_info/' + name + ' (Kriegspiel text)', e[2], se[2]]); e[2] = se[2]
    e = node(t, 'ability_bag', 'is_default_action')
    if e and e[2]: log['ai'].append([rel, 'ability_bag/is_default_action', True, False]); e[2] = False
    parent = node(t, 'ability_bag', 'action_list', 'start_self_actions')
    spar = node(src, 'ability_bag', 'action_list', 'start_self_actions')
    if parent and spar and parent[1] in (100, 101) and len(parent[2]) != len(spar[2]):
        parent[2][:] = [copy.deepcopy(x) for x in spar[2]]
        log['ai'].append([rel, 'ability_bag/action_list/start_self_actions (Kriegspiel restored)', 'changed', 'original'])


def suppression_default_on():
    """Suppressing Fire is the default right-click action for the MG (is_default_action True). Test build 1.2.47."""
    rel = 'abilities/aef/timed_ability/bar_suppression_ability.rgd'
    t = load(rel)
    node(t, 'ability_bag', 'is_default_action')[2] = True
    log['ai'].append([rel, 'ability_bag/is_default_action', 'False', 'True (suppression default on)'])


def mg_squad_abilities_kriegspiel():
    """Team-weapon (MG) squads: restore Kriegspiel's squad_ability_ext list. The camo removal and suppression add had shifted
    the entries, so withdraw / hold fire / move slots pointed at the wrong abilities."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'sbps', '**', 'team_weapons', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        if 'machine_gun' not in rel.lower() and 'mg' not in os.path.basename(rel).lower(): continue
        if 'sub_machine_gun' in rel.lower(): continue
        if not os.path.exists(os.path.join(ATTR, rel)): continue
        t = load(rel); _, src = rgd.load(os.path.join(ATTR, rel))
        e = child(t, 'squad_ability_ext'); se = child(src, 'squad_ability_ext')
        if e and se and e[1] in (100, 101) and e[2] != se[2]:
            log['ai'].append([rel, 'squad_ability_ext (MG abilities restored to Kriegspiel order, camo removed)', 'shifted', 'original'])
            e[2] = copy.deepcopy(se[2])
            def strip_camo(tab):
                for x in list(tab):
                    if x[1] in (100, 101): strip_camo(x[2])
                    elif x[1] == 3 and isinstance(x[2], str) and x[2].endswith(CAMO_ABILITIES): tab.remove(x)
            strip_camo(e[2])


def flak_infantry_and_camo():
    """Flak guns (emplacement and halftrack/vehicle flak weapons) only had a vehicle target entry, so they never hit infantry.
    Add an infantry target entry (a copy of the vehicle entry, with the MG's infantry values) placed first in the target table.
    The flak emplacement building and crew are also made not hidden (camouflage_type empty), so the MG can see and target them."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', '*flak*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        t = load(rel)
        tbl = node(t, 'weapon_bag', 0x919f2f95)
        if not tbl or tbl[1] not in (100, 101) or not tbl[2]: continue
        first = tbl[2][0]
        if first[1] not in (100, 101): continue
        if child(first[2], 'unit_type') is None: continue
        if any(child(e[2], 'unit_type') and child(e[2], 'unit_type')[2] == 'infantry' for e in tbl[2] if e[1] in (100, 101)):
            continue
        new = (H('flak_infantry_target'), first[1], copy.deepcopy(first[2]))
        ut = child(new[2], 'unit_type'); ut[2] = 'infantry'
        sup = node(new[2], 0xef876010, 'suppression_multiplier')
        if sup: sup[2] = 100.0
        pen = node(new[2], 0xef876010, 'penetration_multiplier')
        if pen: pen[2] = 1.0
        tbl[2].insert(0, new)
        log['ai'].append([rel, 'weapon_bag/target_table infantry entry added first', 'none', 'infantry'])

    for f in sorted(glob.glob(os.path.join(ATTR, 'ebps', 'races', '**', '*flak*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); low = rel.lower()
        if 'emplacement' not in low and '/weapon_crew/' not in low and 'crew' not in low: continue
        t = load(rel); ce = node(t, 'camouflage_ext', 'camouflage_type')
        if ce and ce[2] == 'tp_global':
            log['ai'].append([rel, 'camouflage_ext/camouflage_type (flak not hidden)', ce[2], '']); ce[2] = ''
            pa = node(t, 'camouflage_ext', 'permanently_activated')
            if pa and pa[2] is True: pa[2] = False


POP_CAP = 80.0   # was 150 until 1.5.1
def pop_cap_125():
    """Population cap: the army files set base and max personnel cap to 50 (Kriegspiel). Vanilla is 100; set POP_CAP (150)."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'army', '*.rgd'))):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel)
        for k in ('base_personnel_cap', 'max_personnel_cap'):
            e = node(t, 0xaa8be387, 'race_population_cap_table', k)
            if e and e[2] != POP_CAP:
                log['ai'].append([rel, 'race_population_cap_table/' + k, e[2], POP_CAP]); e[2] = POP_CAP

def m5_halftrack_tougher():
    """M5 halftrack (light vehicle) dies fast to MG fire: vanilla hitpoints (320) and no small-arms criticals."""
    rel = 'ebps/races/aef/vehicles/m5_halftrack/m5_halftrack_usf_mp.rgd'; t = load(rel)
    hp = node(t, 'health_ext', 'hitpoints')
    if hp and hp[2] < 320: log['ai'].append([rel, 'health_ext/hitpoints', hp[2], 320.0]); hp[2] = 320.0   # vanilla 320
    sa = node(t, 'health_ext', 'criticals', 'critical_group', 'critical_info', 'info', 'applicable_weapons', 'small_arms')
    if sa and sa[2]: log['ai'].append([rel, 'criticals/applicable_weapons/small_arms', True, False]); sa[2] = False


def aa_halftrack_tougher():
    """M16 (M15A1 AA halftrack) dies to MG fire: same fix as the M5. Vanilla hitpoints (320), and no small-arms criticals in any group."""
    rel = 'ebps/races/aef/vehicles/m3_halftrack/m15a1_aa_halftrack_mp.rgd'
    if not os.path.exists(os.path.join(ATTR, rel)): return
    t = load(rel)
    hp = node(t, 'health_ext', 'hitpoints')
    if hp and hp[2] < 320: log['ai'].append([rel, 'health_ext/hitpoints', hp[2], 320.0]); hp[2] = 320.0
    def fix(p, e):
        if e[1] == 2 and e[2] and p and p[-1] == 'small_arms' and 'applicable_weapons' in p:
            log['ai'].append([rel, 'criticals/applicable_weapons/small_arms', True, False]); e[2] = False
    walk(t, fix)


LIGHT_MG_FOLDERS = ('m3_halftrack', 'm5_halftrack', 'halftrack_sdkfz_251', 'infantry_250_halftrack', 'mortar_light_halftrack_250_7', 'panzerwerfer_sdkfz_4_1', 'sws_halftrack')
LIGHT_CANNON_FOLDERS = ('armored_car_sdkfz_222', 'panzer_ii_luchs_sdkfz_123', 'm5a1_stuart')
def light_vehicles_vanilla():
    """Light vehicles (all factions): vanilla hitpoints (Kriegspiel had 44-156). MG/flak halftracks also lose small-arms criticals,
    so MG fire does not kill them outright. Cannon light vehicles keep their cannon damage and their criticals."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'ebps', 'races', '*', 'vehicles', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/')
        parts = rel.split('/')
        if len(parts) < 5: continue
        folder = parts[4]
        if folder in LIGHT_MG_FOLDERS: mg = True
        elif folder in LIGHT_CANNON_FOLDERS: mg = False
        else: continue
        vf = os.path.join(VANILLA_ATTR, rel)
        if not os.path.exists(vf): continue
        t = load(rel); _, vt = rgd.load(vf)
        hp = node(t, 'health_ext', 'hitpoints'); vhp = node(vt, 'health_ext', 'hitpoints')
        if hp and vhp and hp[2] != round(vhp[2] * 0.9, 1):
            # 10% less hitpoints than vanilla = about 11% faster damage taken (light vehicles only, not tanks)
            log['ai'].append([rel, 'health_ext/hitpoints (light vehicle -10%)', hp[2], round(vhp[2] * 0.9, 1)]); hp[2] = round(vhp[2] * 0.9, 1)
        if mg:
            def fix(p, e):
                if e[1] == 2 and e[2] and p and p[-1] == 'small_arms' and 'applicable_weapons' in p:
                    log['ai'].append([rel, 'criticals/applicable_weapons/small_arms', True, False]); e[2] = False
            walk(t, fix)


def perf():
    for f in sorted(glob.glob(os.path.join(ATTR, 'ebps', 'projectile', '*.rgd'))):
        b = os.path.basename(f)[:-4]
        if not (b in SHRAPNEL or b.startswith('shell_ricochet_')): continue
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel)
        disable_deformation(t, rel, 'shrapnel fragment')
        sc = node(t, 'projectile_ext', 'spawn_collision_fx')
        if sc and sc[2]: log['perf'].append([rel, 'projectile_ext/spawn_collision_fx', True, False, 'shrapnel fragment']); sc[2] = False

# ======================================================= 5. RADIO MAN
VANILLA_UPGRADE_TEMPLATE = os.path.join(HERE, 'templates', 'aef_tank_commander_mp.rgd')   # vanilla upgrade used as structure template

def modifier(tpl_mod_entry, ref, value, usage, target, application):
    m = copy.deepcopy(tpl_mod_entry)
    m[0] = H(ref.split('\\')[-1][:-4])
    child(m[2], '$REF')[2] = ref; child(m[2], 'value')[2] = float(value)
    child(m[2], 'usage_type')[2] = usage; child(m[2], 'target_type_name')[2] = target
    child(m[2], 'application_type')[2] = application; child(m[2], 'modifier_id')[2] = ''
    child(m[2], 'exclusive')[2] = False
    if ref.split('\\')[-1] in ('enable_weapon_modifier.lua', 'auto_target_enable_weapon_modifier.lua'):
        # these modifier types have no tooltip fields in the game's data layout - extra keys crash the loader
        m[2] = [e for e in m[2] if rgd.name(e[0]) not in ('positive_tooltip', 'negative_tooltip')]
    return m

def _tpl(name): return rgd.load(os.path.join(HERE, 'templates', name))

# ---- vanilla "feel" for support weapons: how the gun aims, turns, elevates, waits and picks its target comes from the vanilla
# weapon of the same name; range, scatter, projectile (bullet trace), damage, penetration and area effect stay Kriegspiel's.
FEEL_GROUPS = ('aim', 'tracking', 'behaviour', 'priority', 'moving', 'setup', 'fire')
FEEL_TIMING = ('cooldown', 'reload')           # not for rocket racks: their salvo spacing is Kriegspiel's
def _copy_leaves(vt, kt):
    kmap = {}
    for e in kt: kmap.setdefault(e[0], e)
    n = 0
    for e in vt:
        k = kmap.get(e[0])
        if k is None or k[1] != e[1]: continue
        if e[1] in (100, 101): n += _copy_leaves(e[2], k[2])
        elif e[1] in (0, 1, 2, 3) and k[2] != e[2]: k[2] = e[2]; n += 1
    return n
def vanilla_feel(wt, wname, rocket):
    hits = glob.glob(os.path.join(VANILLA_ATTR, 'weapon', '**', wname + '.rgd'), recursive=True)
    if not hits: return 0
    vb = node(rgd.load(hits[0])[1], 'weapon_bag'); kb = node(wt, 'weapon_bag')
    if not vb or not kb: return 0
    n = 0
    for g in FEEL_GROUPS + (() if rocket else FEEL_TIMING):
        a = child(vb[2], g); b = child(kb[2], g)
        if a and b and a[1] == 100 and b[1] == 100: n += _copy_leaves(a[2], b[2])
    a = child(vb[2], 'flinch_radius'); b = child(kb[2], 'flinch_radius')
    if a and b and a[2] != b[2]: b[2] = a[2]; n += 1
    return n

def radio_man():
    hp = RADIO['radio_hardpoint']; hpname = 'hardpoint_%02d' % hp
    tpl_d, tpl_t = _tpl('aef_tank_commander_mp.rgd')                     # vanilla upgrade (structure)
    tpl_apply = copy.deepcopy(node(tpl_t, 'upgrade_bag', 'actions')[2][1])          # apply_modifiers_action
    tpl_mod = copy.deepcopy(child(tpl_apply[2], 'modifiers')[2][1])                 # a modifier entry
    _, bak = _tpl('overwatch_bak_change_weapon.rgd')                      # working add_weapon / change_weapon actions (Eichenlaub)
    _ss = node(bak, 'ability_bag', 'action_list', 'start_self_actions')[2]
    tpl_add_weapon = copy.deepcopy(child(_ss, 'add_weapon')); tpl_change_weapon = copy.deepcopy(child(_ss, 'change_weapon'))
    _, med = _tpl('troop_support_medics_upg.rgd')                         # vanilla: add_to_squad_loadout_action
    tpl_loadout = copy.deepcopy(node(med, 'upgrade_bag', 'actions')[2][0])
    _, slot = _tpl('m2hb_turret_mounted_sherman_mp.rgd')                  # vanilla: change_target_action(entities)->apply_modifiers
    tpl_ct = copy.deepcopy([e for e in node(slot, 'slot_item_bag', 'on_add_actions')[2] if rgd.name(e[0]) == 'change_target_action'][0])

    def fire_mission_action():
        """squad upgrade -> every entity of the squad (the gun / the vehicle): enable hardpoint_08, +20% sight"""
        ct = copy.deepcopy(tpl_ct); child(ct[2], 0x3251a3ee)[2] = new_action_id()
        am = child(child(ct[2], 'actions')[2], 'apply_modifiers_action'); child(am[2], 0x3251a3ee)[2] = new_action_id()
        mods = []
        for n_ in hps:
            hn = 'hardpoint_%02d' % n_
            mods.append(modifier(tpl_mod, 'modifiers\\accuracy_weapon_modifier.lua', RADIO['accuracy'], 'multiplication', hn, 'apply_to_weapon'))
            mods.append(modifier(tpl_mod, 'modifiers\\range_weapon_modifier.lua', RADIO['range'], 'multiplication', hn, 'apply_to_weapon'))
        mods.append(modifier(tpl_mod, 'modifiers\\sight_radius_modifier.lua', RADIO['sight_multiplier'], 'multiplication', '', 'apply_to_entity'))
        child(am[2], 'modifiers')[2] = mods
        return ct

    # vanilla multiplayer pattern (grenadier_squad_mp, veteran squad leader): sbps squad_action_apply_ext
    #   actions      -> requirement_action(required_squad_upgrade X) -> add_to_squad_loadout_action      (squad level)
    #   0xc4ddb307   -> requirement_action(required_squad_upgrade X) -> apply_modifiers_action           (every entity)
    _, gren = _tpl('grenadier_squad_mp.rgd')
    g_sae = child(gren, 'squad_action_apply_ext')[2]
    tpl_req_sq = copy.deepcopy(child(child(g_sae, 'actions')[2], 'requirement_action'))
    tpl_req_en = copy.deepcopy(child(child(g_sae, 0xc4ddb307)[2], 'requirement_action'))
    tpl_sae_actions = [e for e in g_sae if rgd.name(e[0]) == 'actions'][0]
    tpl_sae_ent = [e for e in g_sae if e[0] == 0xc4ddb307][0]

    def squad_effects(t, rel, kind, faction, uname, hps):
        sae = child(t, 'squad_action_apply_ext')
        if sae is None: raise SystemExit('no squad_action_apply_ext in ' + rel)
        def req(tpl, actions):
            r = copy.deepcopy(tpl); child(r[2], 0x3251a3ee)[2] = new_action_id()
            node(r[2], 'requirement_table', 'required_squad_upgrade', 'upgrade_name')[2] = G + uname
            child(r[2], 'action_table')[2] = actions; return r
        def slot(tpl):
            e = child(sae[2], tpl[0])
            if e is None: e = [tpl[0], tpl[1], []]; sae[2].append(e)
            return e
        if kind == 'crew' and RADIO['add_observer']:
            lo = copy.deepcopy(tpl_loadout); child(lo[2], 0x3251a3ee)[2] = new_action_id()
            child(lo[2], 'unit_type')[2] = G + RADIO['observer'][faction]; child(lo[2], 'count')[2] = 1
            slot(tpl_sae_actions)[2].append(req(tpl_req_sq, [lo]))
        am = copy.deepcopy(tpl_apply); child(am[2], 0x3251a3ee)[2] = new_action_id()
        child(am[2], 'permanent')[2] = False; child(am[2], 'duration')[2] = 0.0
        mods = []; acts = []
        # Same pattern as Eichenlaub's mortar bunker overwatch (workshop 3262414588): add the auto copy of the gun's barrage weapon
        # to the SAME hardpoint, then switch to it. Same hardpoint = same gun animation, so it turns and lobs like a manual barrage.
        plan = hps
        if plan:
            aw = copy.deepcopy(tpl_add_weapon); child(aw[2], 0x3251a3ee)[2] = new_action_id(); child(aw[2], 'hardpoint')[2] = float(plan['hp'])
            wi = [k for k, e in enumerate(aw[2]) if rgd.name(e[0]) == 'weapon'][0]
            ent = copy.deepcopy(plan['entry']); ent[0] = aw[2][wi][0]; aw[2][wi] = ent
            child(ent[2], 'weapon')[2] = plan['ref']
            cw = copy.deepcopy(tpl_change_weapon); child(cw[2], 0x3251a3ee)[2] = new_action_id(); child(cw[2], 'hardpoint')[2] = float(plan['hp'])
            child(cw[2], 'weapon')[2] = plan['ref']
            acts = [aw, cw]
        mods.append(modifier(tpl_mod, 'modifiers\\sight_radius_modifier.lua', RADIO['sight_multiplier'], 'multiplication', '', 'apply_to_entity'))
        child(am[2], 'modifiers')[2] = mods
        slot(tpl_sae_ent)[2].append(req(tpl_req_en, acts + [am]))

    def make_upgrade(kind, faction=None):
        U = RADIO['upgrades'][kind]; name = U['name'] % faction if '%s' in U['name'] else U['name']
        rel = 'upgrade/%s.rgd' % name
        if rel in added: return name
        up = copy.deepcopy(tpl_t); bag = child(up, 'upgrade_bag')[2]
        child(up, 'pbgid')[2] = new_id()
        ui = child(bag, 'ui_info')[2]
        for k, lid in zip(('screen_name', 'help_text', 'extra_text'), U['loc']):
            e = child(ui, k); e[1] = 4; e[2] = '$' + G + str(lid)     # 4 = localized string (Kriegspiel uses the same)
        child(ui, 'icon_name')[2] = 'Icons_commander_cmdr_soviet_radio_intercept'
        child(ui, 'hotkey_name')[2] = 'R'
        child(bag, 'actions')[2] = []          # multiplayer: the upgrade is a flag, the squad applies the effects (see squad_effects)
        cost = node(bag, 'time_cost', 'cost')[2]
        for k in ('popcap', 'action', 'fuel', 'command', 'manpower'): child(cost, k)[2] = 0.0
        child(cost, 'munition')[2] = RADIO['munition_cost']
        node(bag, 'time_cost', 'time_seconds')[2] = RADIO['build_time']
        child(bag, 'requirements')[2] = []            # buyable anywhere, once per squad
        child(bag, 'local_max_limit')[2] = 1.0
        for k in ('code_1', 'code_2', 'code_3'):
            e = node(bag, 'speech_code_3', k)
            if e: e[2] = ''
        added[rel] = (tpl_d, up)
        log['radio'].append([rel, 'new upgrade', '%s: %g munitions, %g s, once per squad%s' % (kind, RADIO['munition_cost'], RADIO['build_time'],
                             ', adds 1x ' + RADIO['observer'][faction] if kind == 'crew' and RADIO['add_observer'] else '')])
        return name

    # ---- per gun / launcher: no extra weapon and no extra hardpoint. Radio Man tunes the gun's OWN weapons (hardpoint 1 =
    # the animated auto-fire weapon, and the barrage weapon), so the gun turns, aims and animates exactly as it does today.
    eligible = {}; gun_hps = {}
    for name, (kind, src_hp, shot_s) in SUPPORT_GUNS.items():
        rel = rel_of(name, 'ebps')
        if not rel: log['radio_skipped'].append([name, 'ebps not in mod']); continue
        eligible[name] = kind
        # walk the gun's hardpoints in order: [(weapon max range, weapon is auto, weapon min range)]
        gt = load(rel); hl = node(gt, 'combat_ext', 'hardpoints'); infos = []
        for hpe in (hl[2] if hl else []):
            wt = child(hpe[2], 'weapon_table'); best = None
            for we in (wt[2] if wt else []):
                refs = [x[2] for x in we[2] if x[1] == 3 and x[2] and rgd.name(x[0]) == 'weapon'] if we[1] in (100, 101) else []
                if not refs: continue
                wrel = rel_of(refs[0].split(':')[-1], 'weapon')
                if not wrel: continue
                wt_ = load(wrel)
                nfeel = 0 if ('/small_arms/' in wrel or '/tank_gun/' in wrel) else vanilla_feel(wt_, refs[0].split(':')[-1], kind != 'crew')
                if nfeel: log['radio'].append([wrel, 'vanilla feel', '%d aim / tracking / pacing values from vanilla %s (range, scatter, projectile, damage stay Kriegspiel)' % (nfeel, refs[0].split(':')[-1])])
                mx = node(wt_, 'weapon_bag', 'range', 'max'); mn = node(wt_, 'weapon_bag', 'range', 'min'); au = node(wt_, 'weapon_bag', 'behaviour', 'enable_auto_target_search')
                rec = (mx[2] if mx else 0.0, bool(au[2]) if au else False, mn[2] if mn else 0.0, refs[0].split(':')[-1], wrel, we)
                if best is None or rec[0] > best[0]: best = rec
            infos.append(best or (0.0, False, 0.0, '', None, None))
        picked = False; plan = None
        for n_, (mx_, au_, mn_, wn_, wrel_, we_) in enumerate(infos, 1):
            if mx_ <= 1.0 or picked: continue                       # dummy weapon
            # the barrage weapon: not auto, has a minimum range, not a smoke / flare / special shell
            if au_ or mn_ <= 1.0 or any(w in wn_ for w in ('flare', 'smoke', 'phosph', 'victor', 'precis', 'airburst', 'disabled', 'nofire', 'commander', 'heat', 'delay', 'dummy')): continue
            picked = True
            if n_ == 1 and kind == 'crew':
                log['radio_skipped'].append([rel, 'barrage weapon on hardpoint 1 (crew soldiers share it): auto fire not added']); continue
            newname = wn_ + '_vplus_auto'; newrel = os.path.dirname(wrel_) + '/' + newname + '.rgd'
            if newrel not in added:
                d0, _t0 = rgd.load(os.path.join(ATTR, wrel_)); nt = copy.deepcopy(load(wrel_))
                child(nt, 'pbgid')[2] = new_id()
                node(nt, 'weapon_bag', 'behaviour', 'enable_auto_target_search')[2] = True
                for path in (('accuracy', 'near'), ('accuracy', 'mid'), ('accuracy', 'far')):
                    e_ = node(nt, 'weapon_bag', *path)
                    if e_ and e_[1] == 0: e_[2] = r4(e_[2] * RADIO['accuracy'])
                e_ = node(nt, 'weapon_bag', 'range', 'max')
                if e_: e_[2] = r4(e_[2] * RADIO['range'])
                for k_ in ('near', 'mid', 'far'):
                    e_ = node(nt, 'weapon_bag', 'range', 'distance', k_)
                    if e_ and e_[1] == 0 and e_[2] > 0: e_[2] = r4(e_[2] * RADIO['range'])
                if kind != 'crew':      # rocket racks: a salvo, then a pause (instead of firing again straight away)
                    for k_ in ('min', 'max'):
                        e_ = node(nt, 'weapon_bag', 'reload', 'duration', k_)
                        if e_ and e_[2] < RADIO['salvo_pause']: e_[2] = float(RADIO['salvo_pause'])
                    if wn_ in RADIO_RELOAD_OVERRIDE:       # a weapon that is much too strong at the normal radio pace
                        for k_ in ('min', 'max'):
                            e_ = node(nt, 'weapon_bag', 'reload', 'duration', k_)
                            if e_: e_[2] = float(RADIO_RELOAD_OVERRIDE[wn_])
                added[newrel] = (d0, nt)
                log['radio'].append([newrel, 'new weapon', 'auto copy of %s: enable_auto_target_search, accuracy x%g, range x%g, vanilla pacing' % (wn_, RADIO['accuracy'], RADIO['range'])])
            plan = {'hp': n_, 'ref': G + newname, 'entry': we_}
        if plan is None: log['radio_skipped'].append([rel, 'no barrage weapon found']); eligible.pop(name, None); continue
        gun_hps[name] = plan
        log['radio'].append([rel, 'gun entity', '%s: Radio Man swaps hardpoint %d to the auto copy of its barrage weapon' % (kind, plan['hp'])])
    # ---- squads that own those guns get the upgrade button
    for f in sorted(glob.glob(os.path.join(ATTR, 'sbps', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); d0, t0 = rgd.load(f)
        types = []
        walk(t0, lambda p, e: types.append(e[2]) if p[-1] == 'type' and len(p) > 2 and p[-3] == 'unit_list' and e[1] == 3 else None)
        guns = [x.split(':')[-1] for x in types if x.split(':')[-1] in eligible]
        if not guns: continue
        kind = eligible[guns[0]]; faction = rel.split('/')[2]
        if kind == 'crew' and faction not in RADIO['observer']: log['radio_skipped'].append([rel, 'faction ' + faction]); continue
        t = load(rel); ups = node(t, 'squad_upgrade_ext', 'upgrades')
        if ups is None: log['radio_skipped'].append([rel, 'no squad_upgrade_ext']); continue
        uname = make_upgrade(kind, faction)
        entry = [H('upgrade'), 3, G + uname]
        if not any(e[2] == entry[2] for e in ups[2]): ups[2].append(entry)
        squad_effects(t, rel, kind, faction, uname, gun_hps[guns[0]])
        log['radio'].append([rel, 'squad', 'Radio Man button (%s, %s)' % (uname, guns[0])])

def no_artillery_sandbags():
    """Kriegspiel leFH 18 / ML-20 / B-4 run scar scripts on placement that build a ring of sandbags and props
    (also when the gun is spawned by cheat / spawner mods). Remove those scripted spawns: the gun is just a unit."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'ebps', '**', 'team_weapons', '**', '*.rgd'), recursive=True)):
        raw = open(f, 'rb').read()
        if not any(fn.encode() in raw for fn in ARTILLERY_SANDBAG_FUNCS): continue
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel)
        oca = node(t, 'construction_ext', 'on_construction_actions')
        if not oca: continue
        def calls(e):
            out = []; walk([e], lambda p, x: out.append(x[2]) if p[-1] == 'function_name' else None); return out
        keep = []
        for e in oca[2]:
            fns = calls(e) if e[1] in (100, 101) else []
            if fns and all(fn in ARTILLERY_SANDBAG_FUNCS for fn in fns):
                log['sandbags'].append([rel, 'construction_ext/on_construction_actions/' + rgd.name(e[0]), ' + '.join(fns)])
            else: keep.append(e)
        oca[2][:] = keep

def locale():
    p = os.path.join(SRC, 'locale', 'english', 'english.ucs')
    txt = open(p, 'rb').read().decode('utf-16')
    lines = [l.replace('Squad Command Posst', 'Squad Command Post') for l in txt.rstrip('\r\n').split('\r\n')]
    have = {l.split('\t', 1)[0] for l in lines}
    # suppression toggle: the second button state ("Cease Suppressing Fire") is renamed Targeted Fire
    for i, text in sorted(NEW_TEXT.items()):   # 1.3.48 texts
        if str(i) in have: raise SystemExit('locale id %d already used' % i)
        lines.append('%d\t%s' % (i, text))
    for U in (RADIO['upgrades'].values() if not NO_RADIO else []):
        for k, i in zip(('screen_name', 'help_text', 'extra_text'), U['loc']):
            if str(i) in have: raise SystemExit('locale id %d already used' % i)
            lines.append('%d\t%s' % (i, U[k]))
    out = os.path.join(MOD, 'locale', 'english', 'english.ucs'); os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, 'wb').write(('\r\n'.join(lines) + '\r\n').encode('utf-16'))   # utf-16 with BOM, CRLF like the original

# ======================================================= main

# ======================================================= 1.3.0 additions
def abandoned_pass_through():
    """Abandoned vehicles and guns no longer block movement: units and vehicles can drive and walk through them
    (a wreck in a choke point cannot lock a lane). They stay as cover and can still be repaired / recrewed."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'ebps', '**', '*.rgd'), recursive=True)):
        if b'recrewable_ext' not in open(f, 'rb').read(): continue
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel)
        rc = child(t, 'recrewable_ext')
        if not rc: continue
        def fn(p, e):
            if e[0] == H('abandoned_allows_pass_through') and e[1] == 2 and not e[2]:
                log['ai'].append([rel, 'recrewable_ext/abandoned_allows_pass_through', False, True]); e[2] = True
        walk(rc[2], fn)

GRENADE_DEFLECTION = 0.03    # Kriegspiel 0.01: a frag grenade did nothing to a tank
def grenades_scratch_tanks():
    """Hand and rifle frag grenades chip a little hitpoints off tanks (deflection damage 0.01 -> 0.03). Smoke, blinding and
    anti-tank grenades are unchanged."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', 'grenade', '**', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); low = rel.lower()
        if 'frag' not in low or any(x in low for x in ('smoke', 'blind', 'anti_tank', 'heat', 'at_')): continue
        t = load(rel); e = node(t, 'weapon_bag', 'deflection', 'deflection_damage_multiplier')
        if e and e[1] == 0 and e[2] < GRENADE_DEFLECTION:
            log['ai'].append([rel, 'weapon_bag/deflection/deflection_damage_multiplier (frag grenade vs tank)', e[2], GRENADE_DEFLECTION]); e[2] = GRENADE_DEFLECTION

BUILDING_HP = 1.4; TEAM_WEAPON_HP = 1.2
def structures_tougher():
    """Buildings, defences and emplacements +40% hitpoints; team weapons (guns, mortars, MG teams, also when abandoned) +20%."""
    for sub, mult in (('buildings', BUILDING_HP), ('emplacements', BUILDING_HP), ('team_weapons', TEAM_WEAPON_HP)):
        for f in sorted(glob.glob(os.path.join(ATTR, 'ebps', 'races', '*', sub, '**', '*.rgd'), recursive=True)):
            rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel)
            e = node(t, 'health_ext', 'hitpoints')
            if e and e[1] == 0 and e[2] > 1.0:
                old = e[2]; e[2] = r4(old * mult); log['ai'].append([rel, 'health_ext/hitpoints (x%g)' % mult, old, e[2]])

FLAK_TOKENS = ('flak', '20mm', '25mm', 'ns37', 'kwk38', 'tnsh', 'm15a1', 'stuka_37', 'quad_50')
FLAK_COVER = {'tp_light': 0.6, 'tp_garrison_cover': 0.6, 'tp_z_bunker': 0.6, 'tp_defcover': 0.5, 'tp_defcover_narrow': 0.5}
FLAK_LIGHT_VEHICLE = 0.7
def flak_cover_and_light_vehicles():
    """Light flak / autocannons ignored cover (damage x1.0 everywhere), so a halftrack or flak gun melted squads in green cover.
    They now follow the same cover rules as small arms. Against light vehicles they deal 30% less damage (a fast car is hard to hit,
    and not killed in two bursts)."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'weapon', '**', 'tank_gun', '*.rgd'), recursive=True)):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); low = os.path.basename(rel).lower()
        if not any(x in low for x in FLAK_TOKENS) or any(x in low for x in ('mortar', 'stuart', 'greyhound', 'canister', 'at_gun', 'pak')): continue
        t = load(rel)
        for ct, want in FLAK_COVER.items():
            e = node(t, 'weapon_bag', 'cover_table', ct, 'damage_multiplier')
            if e and e[2] > want: log['ai'].append([rel, 'cover_table/%s/damage_multiplier (flak)' % ct, e[2], want]); e[2] = want
        tt = node(t, 'weapon_bag', 0x919f2f95)
        if tt and tt[1] in (100, 101):
            for item in tt[2]:
                if item[1] not in (100, 101): continue
                sub = child(item[2], 0xef876010)
                pm = child(sub[2], 'penetration_multiplier') if sub and sub[1] == 100 else None
                dm = child(sub[2], 'damage_multiplier') if sub and sub[1] == 100 else None
                if pm and dm and 0.4 <= pm[2] <= 1.0 and dm[2] > 0:
                    old = dm[2]; dm[2] = r4(old * FLAK_LIGHT_VEHICLE)
                    log['ai'].append([rel, 'target_table %s/damage_multiplier (flak vs light vehicle)' % child(item[2], 'unit_type')[2], old, dm[2]])

def explosion_decals_off():
    """No scorch / crater decal textures from explosions (the terrain deformation itself is untouched)."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'ebps', '**', '*.rgd'), recursive=True)):
        if b'explosion_ext' not in open(f, 'rb').read(): continue
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel)
        ex = child(t, 'explosion_ext'); dfm = node(ex[2], 'terrain_hit', 'deformation') if ex else None
        df = child(dfm[2], 'deform_decal_file') if dfm else None
        if df and df[2]: log['ai'].append([rel, 'explosion_ext/terrain_hit/deformation/deform_decal_file (decals off)', df[2], '']); df[2] = ''

HUMAN_MANPOWER = 2.5
def human_manpower():
    """Kriegspiel's base manpower income is 0.10 per second (vanilla 0.625): players ran dry in long fights. x2.5 for every faction."""
    for f in sorted(glob.glob(os.path.join(ATTR, 'army', '*.rgd'))):
        rel = os.path.relpath(f, ATTR).replace('\\', '/'); t = load(rel)
        def fn(p, e):
            if p and p[-1] == 'income_manpower_player_modifier' and e[1] == 100:
                v = child(e[2], 'value')
                if v and v[1] == 0:
                    old = v[2]; v[2] = r4(old * HUMAN_MANPOWER)
                    log['ai'].append([rel, 'start_actions/income_manpower_player_modifier/value (human manpower x%g)' % HUMAN_MANPOWER, old, v[2]])
        walk(t, fn)

HULLDOWN_TRANSPORTS = ['german/vehicles/opel_blitz_truck/opel_blitz_supply_truck_mp', 'german/vehicles/halftrack_sdkfz_251/halftrack_sdkfz_251_mp',
    'german/vehicles/light_halftrack_250/infantry_250_halftrack_mp', 'west_german/vehicles/sws_halftrack/sws_halftrack_mp',
    'west_german/vehicles/halftrack_sdkfz_251/halftrack_sdkfz_251_wurfrahmen_40_mp', 'west_german/vehicles/kubelwagen_type_82/kubelwagen_type_82_mp',
    'aef/vehicles/dodge_wc51/dodge_wc51_mp', 'aef/vehicles/dodge_wc51/dodge_wc51_50cal_mp', 'aef/vehicles/m3_halftrack/m3_halftrack_mp',
    'soviet/vehicles/zis_6_transport/zis_6_transport_mp', 'british/vehicles/universal_carrier/universal_carrier_mp']
def transports_hull_down():
    """Trucks and transports get the 'hull_down' unit type, the tag the Hull Down ability targets (tanks have it already)."""
    for r in HULLDOWN_TRANSPORTS:
        rel = 'ebps/races/%s.rgd' % r
        if not os.path.exists(os.path.join(ATTR, rel)): log['radio_skipped'].append([rel, 'hull down: file missing']); continue
        t = load(rel); ul = node(t, 'type_ext', 'unit_type_list')
        if not ul: continue
        vals = [e[2] for e in ul[2] if e[1] == 3]
        if 'hull_down' in vals: continue
        slot = next((e for e in ul[2] if e[1] == 3 and e[2] == '' and rgd.name(e[0]).startswith('unit_type')), None)
        if slot is None: log['radio_skipped'].append([rel, 'hull down: no free unit_type slot']); continue
        slot[2] = 'hull_down'; log['ai'].append([rel, 'type_ext/unit_type_list/%s (hull down transport)' % rgd.name(slot[0]), '', 'hull_down'])

NO_RADIO = os.environ.get('VPLUS_NO_RADIO', '1') == '1'   # Radio Man removed in 1.3.25 (set VPLUS_NO_RADIO=0 to rebuild it)

def main():
    import shutil
    for f in glob.glob(os.path.join(ATTR, '**', '*.rgd'), recursive=True):
        try: _collect(rgd.load(f)[1])
        except Exception: pass
    ref = json.load(open(os.path.join(REP, 'vanilla_gunfire_reference.json')))
    post_seed(); gunfire(ref); ranges(); pak43_same_and_longer(); pak43_heavy_slow(); infantry_same_range(); barrage_abilities(); additive_range_modifiers(); no_forced_retreat(); ai(); perf(); no_artillery_sandbags(); at_gun_sight(); tank_sight_covers_gun(); no_soldier_camouflage(); remove_camo_prone(); add_bar_suppression(); cover_and_manpower_and_at_los(); pop_cap_125(); m5_halftrack_tougher(); aa_halftrack_tougher(); light_vehicles_vanilla(); defences_vanilla_territory(); expert_ai(); mg_cover_and_priority(); small_arms_cover(); mg_target_infantry_first();  gun_elevation_free(); infantry_no_trace(); lmg_moving_variants_same_range(); mg_pin_shorter(); bar_suppression_swap_ui(); bar_suppression_text_kriegspiel(); mg_squad_abilities_kriegspiel(); flak_infantry_and_camo(); light_vehicle_damage_plus_10()
    grenades_scratch_tanks(); structures_tougher(); flak_cover_and_light_vehicles(); explosion_decals_off(); human_manpower(); transports_hull_down(); ig_base_game(); ig_vplus_autofire(); okw_pak43_like_vplus(); at_guns_range_plus(); team_weapon_shield_plus(); cover_green_yellow_fix(); cover_defense_plus(); m16_quad_vs_light_vehicles(); german_light_vehicle_health(); flak_vs_m5_family(); elefant_one_shots_m16(); main_gun_vehicle_priority(); at_guns_ignore_shot_blocking(); tank_armour_scale(); ostwind_vs_light_tanks(); cover_pin_protection(); sandbags_resist_small_arms(); trucks_like_opel(); team_weapon_gun_priority(); ai_fewer_team_weapons(); ai_tanks_less_repositioning(); pak_hits(); flak_light_vehicles_and_depression(); tank_guns_ignore_shot_blocking(); suppression_minus_75(); cover_no_pinning(); soldier_pin_criticals(); pak43_crew_kills(); cover_blocks_instant_kills(); autocannon_projectiles(); ostwind_api_vs_light_tanks(); range_damage_rate(); last_crew_withdraw(); ostwind_vs_tanks(); vehicle_mobility(); infantry_ai_no_tanks(); corpses_stay(); ig_no_doctrine(); vehicle_ks_deaths(); camo_no_buff_effect(); artillery_ranges(); arty_barrel_raise(); bg_hq_medics(); post_finalize(); v141_finalize(); allied_zis_trucks(); rally_infantry_146(); trucks_146(); garrison_green(); vehicles_147(); panzerwerfer_cone(); plain_wreck(); update_148(); arty_barrel_anim(); sturmpioneers_both(); fortified_wire(); arty_heavy_turn(); arty_salvo(); barrages_148(); blood_on_death(); german_crews_149(); raketenwerfer_149(); lucky_hits_150(); mobility_150(); crews_150(); phases_151(); doctrines_151(); engineers_151(); pit_mortars_151(); okw_blueprints_151(); okw_look_151(); tech_self_build_151(); sws_151(); texts_151(); artillery_151(); pack_howitzer_151(); pages_150(); halftrack_251_front_mg_test()
    if not NO_RADIO: radio_man()
    soldier_models_151(); deaths_151(); barrage_reach_151(); guns_152(); gun_rolls_152(); flak_hits_152(); original_speed_152(); buttons_152(); bodies_152(); original_costs_152(); black_crews_152(); uniforms_161(); tanks_160(); badges_161(); marks_176(); camouflage_team_weapons_181(); ironside_182(); ironside_183(); armies_184(); menus_186(); pages_1810(); arcs_1820(); trucks_187(); IRON_LATER.append(zoom_1810); no_see_through_173()
    if os.path.isdir(MOD): shutil.rmtree(MOD)
    n_mod = n_add = 0
    def _order(tab, named=True):
        """The game finds the parts of a named table by order of their key number (every base-game file is sorted, lists are not). A part added at the
        end of a file is silently ignored: that hid the page buttons on the Soviet and USF Tech 1 and the British rifle squads' rules (1.5.0)."""
        if named: tab.sort(key=lambda e: e[0])
        for e in tab:
            if e[1] in (100, 101) and isinstance(e[2], list): _order(e[2], e[1] == 100)
        return tab
    for rel, (orig, tab) in changed.items():
        new = rgd.save(orig, _order(tab))
        if new != orig:
            out = os.path.join(MOD, 'attrib', 'attrib', rel); os.makedirs(os.path.dirname(out), exist_ok=True)
            open(out, 'wb').write(new); n_mod += 1
    # every action id in a new file must be unique game-wide (Kriegspiel has 0 duplicates)
    def renumber(tab):
        for e in tab:
            if e[0] == 0x3251a3ee and e[1] == 1: e[2] = new_action_id()
            elif e[1] in (100, 101): renumber(e[2])
    MODI = os.path.join(ROOT, 'modified_infantry'); shutil.rmtree(MODI, ignore_errors=True)
    for rel, (tpl, tab) in INFANTRY_OVERLAY.items():   # Infantry build's own versions (pack.py uses them when VPLUS_VARIANT=infantry)
        out = os.path.join(MODI, 'attrib', 'attrib', rel); os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, 'wb').write(rgd.save(tpl, _order(tab)))
    for rel in sorted(added): renumber(added[rel][1])
    for rel, (tpl, tab) in added.items():
        out = os.path.join(MOD, 'attrib', 'attrib', rel); os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, 'wb').write(rgd.save(tpl, _order(tab))); n_add += 1
    if not NO_RADIO or NEW_TEXT: locale()
    icons_150()
    if UNIFORMS: models_169(); [f() for f in IRON_LATER]; energy_1824(); eyes_1829(); volks_behaviour_1833(); look_1835(); look_1837(); men_1837(); look_1838(); look_1840(); all_volks_1843(); no_trace_1844(); fixes_1845(); run_1847(); hold_fire_1835()
    json.dump(sorted(set(added) | {r for r in changed if not os.path.exists(os.path.join(ATTR, r)) and os.path.exists(os.path.join(MOD, 'attrib', 'attrib', r))}), open(os.path.join(REP, 'added_files.json'), 'w'), indent=1)   # new files + vanilla weapons the pack never had
    hdr = {'gunfire': ['file', 'class', 'fx_tracer_name', 'old_projectile', 'new_projectile', 'old_tracer_speed', 'new_tracer_speed', 'old_munition', 'new_munition'],
           'gunfire_new_blueprints': ['file', 'source', 'change'],
           'ranges': ['file', 'name', 'min(kept)', 'old_max', 'new_max', 'old_near', 'new_near', 'old_mid', 'new_mid', 'old_far', 'new_far'],
           'ability_ranges': ['file', 'old', 'new'], 'ai': ['file', 'field', 'old', 'new'], 'perf': ['file', 'field', 'old', 'new', 'why'],
           'radio': ['file', 'what', 'detail'], 'radio_skipped': ['item', 'reason'], 'retreat': ['file', 'removed', 'what'],
           'mg_hitscan': ['file', 'field', 'kriegspiel', 'new (vanilla hit model)'], 'sandbags': ['file', 'removed', 'scripts']}
    for k, h in hdr.items():
        with open(os.path.join(REP, k + '_changes.csv'), 'w', newline='') as fo:
            w = csv.writer(fo); w.writerow(h); w.writerows(log[k])
    print('modified files:', n_mod, ' new files:', n_add, ' + locale')
    for k in hdr: print('  %-24s %d' % (k, len(log[k])))

if __name__ == '__main__':
    main()
