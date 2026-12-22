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
import re, os, sys, shutil, json, csv, glob, copy, struct, collections, statistics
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
    src = glob.glob(os.path.join(SRC, 'data', 'ui', 'assets', 'textures', '*_i1.dds'))[0]; gfx = open(glob.glob(os.path.join(SRC, 'data', 'ui', 'bin', '*.gfx'))[0], 'rb').read()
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
    b = bytearray(open(src, 'rb').read()); W = struct.unpack_from('<I', b, 16)[0]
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
    for k, n in PAGE_ICONS.items():
        if k in ('special', 'standard') and not SPECIAL_VIEW: continue
        x1, y1, x2, y2 = sub[sym[n]]; whole.paste((0, 0, 0, 0), (x1, y1, x2, y2)); whole.paste(art(k), (x1, y1))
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
    print('engineers:', ', '.join(done), '+ OKW Sturmpioneers'); special_engineers_151()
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
    lines = txt.rstrip('\r\n').split('\r\n')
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
    soldier_models_151(); deaths_151(); barrage_reach_151(); guns_152(); gun_rolls_152(); flak_hits_152(); original_speed_152(); buttons_152(); bodies_152(); original_costs_152(); no_decals_152()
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
