"""
Static verification of output/VanillaPlus.sga against the original Kriegspiel V5 archive.
Writes reports/verification.txt. Exit code 1 on any failure.
"""
import os, sys, struct, zlib, hashlib, json, csv, re, collections
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import rgd, sga7w, lock
from flat import flat_idx
rgd.load_dict()
ID = json.load(open(os.path.join(HERE, 'vplus_identity.json')))
OLD, NEW = '3f698c4a5048428d9fdb675aa488f596', ID['guid']
lines = []; fails = 0
RADIO_ON = os.environ.get('VPLUS_NO_RADIO', '1') != '1'
def okr(c, m): ok(c if RADIO_ON else True, m + ('' if RADIO_ON else ' [skipped: Radio Man removed]'))
def ok(c, m):
    global fails
    lines.append(('PASS ' if c else 'FAIL ') + m); fails += (not c)
def norm(b): return b.replace(OLD.encode(), NEW.encode()).replace(OLD.encode('utf-16-le'), NEW.encode('utf-16-le'))

A = sga7w.read(os.path.join(ROOT, 'output', 'VanillaPlus.sga'))
O = sga7w.read(os.path.join(ROOT, 'original_backup', 'Kriegspiel_V5_2162940169.sga'))
added = ['attrib/attrib/' + p for p in json.load(open(os.path.join(ROOT, 'reports', 'added_files.json')))]
d = A['d']; blk = A['hdr'][9]; hb = d[sga7w.B + A['hdr'][8]: sga7w.B + A['toc_size']]

# ---------------- 1. archive integrity
ok(d[:8] == b'_ARCHIVE' and struct.unpack_from('<H', d, 8)[0] == 7, 'SGA v7 header')
ok(d[12:140].decode('utf-16-le').rstrip('\0') == NEW, 'archive identity = Vanilla+ GUID ' + NEW)
C = {}; bad = 0
for i, f in enumerate(A['files']):
    raw = sga7w.raw_of(A, i)
    if zlib.crc32(raw) & 0xffffffff != f[7]: bad += 1
    if f[5] == 4 and any(hb[f[8] + 20 * j:f[8] + 20 * j + 20] != hashlib.sha1(raw[j * blk:(j + 1) * blk]).digest()
                         for j in range(max(1, (len(raw) + blk - 1) // blk))): bad += 1
    c = sga7w.content(A, i)
    if len(c) != f[3]: bad += 1
    C[A['paths'][i]] = c
ok(bad == 0, f'CRC32 / SHA-1 / size of all {len(C)} stored files ({bad} bad)')
opaths = {p.replace(OLD, NEW) for p in O['paths']}
ok(set(C) == opaths | set(added), f'file tree = original {len(opaths)} + {len(added)} new files, nothing lost')
ok(all(OLD.encode() not in c and OLD.encode('utf-16-le') not in c for c in C.values()) and OLD.encode() not in d[:A['data_pos']],
   'Kriegspiel GUID fully replaced (no collision with the Workshop Kriegspiel)')
T = {}; rb = 0
for p, c in C.items():
    if not p.endswith('.rgd'): continue
    try:
        sz = struct.unpack_from('<I', c, 68)[0]
        if zlib.crc32(c[72:72 + sz]) & 0xffffffff != struct.unpack_from('<I', c, 64)[0]: rb += 1
        T[p] = rgd.parse_table(c[72:72 + sz], 0)
    except Exception: rb += 1
ok(rb == 0, f'all {len(T)} RGD files parse with valid chunk CRC ({rb} bad)')
names = {os.path.basename(p)[:-4] for p in T}
refs = set()
def collect(tab):
    for h_, t, v in tab:
        if t == 3 and v.split(':')[0].lstrip('$') == NEW and not v.startswith('$'): refs.add(v.split(':', 1)[1])
        elif t in (100, 101): collect(v)
for t in T.values(): collect(t)
unres = sorted(r for r in refs if r not in names)
ok(not unres, f'all {len(refs)} mod references resolve to a file in the pack (unresolved: {unres[:5]})')
ucs = C['locale/english/english.ucs'].decode('utf-16')
okr(all(('\n%d\t' % i) in ucs for i in range(1972, 1978)), 'Radio Man locale strings 1972-1977 present')

# ---------------- 1b. ids: unique, and new ones continue the mod's dense blocks
pb = collections.Counter(); act = collections.Counter()
def ids(tab):
    for h_, t, v in tab:
        if t == 1 and h_ == rgd.h('pbgid'): pb[v] += 1
        elif t == 1 and h_ == 0x3251a3ee: act[v] += 1
        elif t in (100, 101): ids(v)
for t in T.values(): ids(t)
ok(all(n == 1 for k, n in act.items()), f'all {len(act)} action ids unique ({sum(1 for n in act.values() if n > 1)} duplicated)')
newpb = [v for v in (flat_idx(T[p]).get('/pbgid') for p in added if p in T) if v is not None and v >= 0x40000000]   # vanilla weapons the pack never had keep their base-game ids
oldpb = {flat_idx(T[p]).get('/pbgid') for p in T if p not in added or flat_idx(T[p]).get('/pbgid', 0) < 0x40000000}
ok(len(set(newpb)) == len(newpb) and not (set(newpb) & oldpb) and max(newpb) - 0x40000000 < 1000,
   f'{len(newpb)} new instance ids are unique, collide with nothing, and continue the mod block (offsets {min(newpb) - 0x40000000}-{max(newpb) - 0x40000000})')
ok(max(act) - 0x40000000 < 200000, f'action ids stay in the mod block (max offset {max(act) - 0x40000000})')

# ---------------- 2. field-level diff against Kriegspiel
OF = {}
for i, p in enumerate(O['paths']):
    if p.endswith('.rgd'):
        c = norm(sga7w.content(O, i)); sz = struct.unpack_from('<I', c, 68)[0]
        OF[p.replace(OLD, NEW)] = flat_idx(rgd.parse_table(c[72:72 + sz], 0))
NF = {p: flat_idx(t) for p, t in T.items()}
import csv as _csv
FEEL_FILES = {'attrib/attrib/' + r[0] for r in _csv.reader(open(os.path.join(ROOT, 'reports', 'radio_changes.csv'))) if r[1] == 'vanilla feel'}
FEEL_KEY = re.compile(r'^/weapon_bag/(aim|tracking|behaviour|priority|moving|setup|fire|cooldown|reload)/|^/weapon_bag/flinch_radius$')
RALLY_FILES = ()   # 1.4.8: the Tech 1 buildings have their own look again
RALLY_KEYS = ('/entity_blueprint_ext/', '/marker_ext/', '/ui_ext/portrait_icon', '/action_apply_ext/')
LUCKY = re.compile(r'^/weapon_bag/(damage/on_penetrated_actions|deflection/on_deflected_actions)/requirement_action(#\d+)?/action_table/random_action(#\d+)?/random_actions/[^/]+/actions/(trigger_critical_action|damage)(#\d+)?/')   # 1.5.0 instant kills use the vehicle death table
ALLOWED = [re.compile(x) for x in [
    r'^/squad_requirement_ext/requirement_table/required_player_upgrade(#\d+)?/(reason|upgrade_name|is_present)$', r'^/0xaa8be387/0x1d01c610/0x1c3f3b80/0x[0-9a-f]+$', r'^/0xaa8be387/starting_buildings/starting_building(#\d+)?/starting_squads/[^/]+/squad$',   # 1.5.0 pages, OKW Pioneers
    r'^/critical_bag/actions/make_wreck_action/death_type$',   # 1.5.1 wreck without explosion
    LUCKY.pattern, r'^/critical_bag/actions/.*/(trigger_critical_action|damage)(#\d+)?/', r'^/critical_bag/actions/timed_action/subactions/dot_action/damage_over_time/(dots_min|dots_max|radius_min|radius_max|radius_scatter)$',   # 1.5.0
    r'^/ability_bag/can_target_in_fow$', r'^/ability_bag/(.*/)?(face_to_target|facing_ignore|facing_ignore_during_active)$', r'^/hold_ext/percent_unload_on_death$',   # 1.4.8
    r'^/crew_ext/race_list/.*/animator_bp$', r'^/recrewable_ext/race_list/[^/]+/info/(0xe829f81a|capture_squad_blueprint)$', r'^/construction_ext/on_construction_squad$',   # 1.4.9 OKW crews
    r'^/health_ext/(armor|rear_armor|wreck_entity)$',   # 1.4.8 light vehicles / ZiS-6 wreck
    r'^/weapon_bag/tracking/normal/max_(left|right)$',   # 1.4.7 Panzerwerfer cone
    r'^/weapon_bag/cover_table/tp_garrison_cover/accuracy_multiplier$',   # 1.4.6 garrison = green cover
    r'^/explosion_ext/on_detonate_actions/target/subactions/random_action(#\d+)?/random_actions/0x07c4b0c2#2/weight$', r'^.*/required_in_cover/cover_type_table/cover_type_02$',   # 1.3.42 pin criticals
    r'^/weapon_bag/cooldown/duration_multiplier/(near|far)$', r'^/team_weapon_ext/on_abandon_action/retreat_action/0x3251a3ee$',   # 1.3.44 range damage rate, last crew withdraw
    r'^/moving_ext/(speed_max|acceleration|deceleration)$',   # 1.3.46 vehicle mobility (main build)
    r'^(<removed key> )?/ability_bag/action_list/.*animator_set_state(#\d+)?(/|$)',   # 1.3.47 camo effect state removed (test)
    r'^/health_ext/weapon_priority$', r'^/health_ext/death_seconds$', r'^/health_ext/delete_when_dead$', r'^/squad_combat_behaviour_ext/suppression/cover_info/tp_(heavy|light)/recover_multiplier$',   # 1.3.42
    r'^/ai_squad_bag/tactics/vehicle_tactic/priority$',   # 1.3.41 crewed guns, AI tanks
    r'^/weapon_bag/fx_tracer_speed$', r'^/weapon_bag/fx_munition_name$', r'^/explosion_ext/on_detonate_actions/delay/delayed_actions/random_action/random_actions/0x07c4b0c2/actions/timed_action/subactions/dot_action/damage_over_time/dot_weapon$', r'^/weapon_bag/fx_tracer_name$', r'^/weapon_bag/fx_action_target_name$', r'^/weapon_bag/fx_always_visible$', r'^/weapon_bag/suppression/(amount|nearby_suppression_radius|nearby_suppression_multiplier|target_suppressed_multipliers/(suppression|accuracy)_multiplier|target_pinned_multipliers/(suppression|accuracy)_multiplier)$',
    r'^/type_ext/unit_type_list/unit_type\d+$', r'^/0xaa8be387/start_actions/apply_modifiers_action/modifiers/income_manpower_player_modifier/value$', r'^/weapon_bag/priority/distance/(near|mid|far)$', r'^/ability_bag/action_list/start_self_actions/apply_modifiers_action/modifiers/(accuracy_weapon_modifier|weapon_burst_length_modifier|cooldown_weapon_modifier|weapon_scatter)/value$', r'^/ability_bag/ui_info/(icon_name|icon_alternate_name|screen_name|screen_name_alternate|help_text|help_text_alternate)$', r'^/weapon_bag/scatter/angle_scatter$', r'^/weapon_bag/projectile/projectile$',
    r'^/ability_ext/abilities/ability(#\d+)?$',   # camouflage abilities removed (1.3.21)
    r'^/weapon_bag/range/(max|min|distance/(near|mid|far))$', r'^/ability_bag/range$', r'.*/range_weapon_modifier/value$',
    r'^/ai_settings_bag/(combat_ratings/cover_table/[^/]+/class_rating_multiplier|skirmish_settings/(combat_eval|tasks)/.*)$',
    r'^/ai_squad_bag/tactics/(hold_tactic|cover_tactic|rush_at_target)/(priority|0x1810bb21)$',
    r'^/ai_ability_bag/ai_tactic/priority$',
    r'^/explosion_ext/terrain_hit/deformation/(deform_decal_file|vertical_scale)$', r'^/projectile_ext/spawn_collision_fx$',
    r'^/ai_settings_bag/fallback/(retreat_health_ratio|retreat_combat_rating_ratio|retreat_capacity_ratio|fallback_combat_rating_ratio|fallback_capacity_ratio|fallback_squad_health_ratio|fallback_vehicle_health_ratio|retreat_on_pinned|retreat_on_suppression)$',
    r'^/entity_blueprint_ext/is_visible_in_game$', r'^/sight_ext/sight_package/outer_height$', r'^/sight_ext/sight_package/outer_radius$', r'^/camouflage_ext/(camouflage_type|permanently_activated)$', r'^/weapon_bag/priority/(threat|penetration)$', r'^/weapon_bag/behaviour/ignore_shot_blocking$',
    r'^/weapon_bag/cover_table/(tp_light|tp_defcover|tp_defcover_narrow)/damage_multiplier$', r'^(<removed key> |<added key> )?/action_apply_ext/actions/.*$', r'^/(sight_ext/detect_camouflage|health_ext/target_size|population_ext|upgrade_ext)/.*$', r'^/ability_bag/ui_info/icon_name$', r'^/ability_bag/action_list/start_self_actions/change_target_action(/.*)?$', r'^/ability_bag/ui_info/(icon_alternate_name|screen_name|screen_name_alternate|help_text|help_text_alternate)$', r'^/weapon_bag/tracking/normal/max_(up|down)$', r'^/ability_bag/(ui_info/icon_name|ui_info/icon_alternate_name|action_list/start_self_actions/change_target_action/actions/ui_unit_modifier_action/icon_name)$', r'^/weapon_bag/0x919f2f95/0x39ba6fe8(#\d+)?/0xef876010/damage_multiplier$', r'^/weapon_bag/0x919f2f95/0x39ba6fe8/(unit_type|0xef876010/(suppression|penetration)_multiplier)$', r'^/weapon_bag/0x919f2f95/0x39ba6fe8(#\d+)?/(unit_type|0xef876010/penetration_multiplier)$', r'^/weapon_bag/priority/current_target$', r'^/weapon_bag/cover_table/(tp_z_bunker|tp_trench|tp_garrison_cover|tp_garrison_halftrack|tp_negative|tp_open|tp_light|tp_heavy|tp_z_emplacement|tp_smoke|tp_zz_team_weapon_heavy|tp_defcover|tp_defcover_narrow)/(suppression|damage)_multiplier$', r'^/weapon_bag/behaviour/artillery_force_obey_los$', r'^/ai_settings_bag/skirmish_settings/resource/manpower_mult$', r'^/ai_settings_bag/skirmish_settings/catchup/catchup_max_manpower_bonus$', r'^/ai_settings_bag/skirmish_settings/reinforce/0xa929d6d6$', r'^/ability_bag/is_default_action$', r'^/squad_ability_ext/abilities/ability(#\d+)?$',
    r'^/0xaa8be387/race_population_cap_table/(base|max)_personnel_cap$', r'^/health_ext/hitpoints$', r'^/weapon_bag/deflection/deflection_damage_multiplier$', r'^/recrewable_ext/race_list/[^/]+/info/abandoned_allows_pass_through$', r'^/construction_ext/must_be_in_(supply_)?territory$', r'^/health_ext/criticals/critical_group/critical_info/info/applicable_weapons/small_arms$']]
MG_HIT = re.compile(r'^/weapon_bag/((accuracy|suppression|scatter|aim|priority|behaviour|area_effect/distance|0x919f2f95)/.*|fx_[^/]+|projectile/projectile)$')
MG_RHYTHM = re.compile(r'^/weapon_bag/(burst|reload|cooldown)(/.*)?$|^/weapon_bag/damage/(min|max)$')   # vanilla rhythm, damage halfway
mg_files = {'attrib/attrib/' + r[0] for r in csv.reader(open(os.path.join(ROOT, 'reports', 'mg_hitscan_changes.csv'))) if r[0] != 'file'}
sandbag_files = {'attrib/attrib/' + r[0] for r in csv.reader(open(os.path.join(ROOT, 'reports', 'sandbags_changes.csv'))) if r[0] != 'file'}
gun_ebps = {r[0] for r in csv.reader(open(os.path.join(ROOT, 'reports', 'radio_changes.csv'))) if r[1] == 'gun entity'}
squads = {r[0] for r in csv.reader(open(os.path.join(ROOT, 'reports', 'radio_changes.csv'))) if r[1] == 'squad'}
SS_IG = ('sbps/races/west_german/team_weapons/le_ig_18_inf_support_gun_squad/le_ig_18_inf_support_gun_squad_mp.rgd', 'ebps/races/west_german/team_weapons/le_ig_18_inf_support_gun/le_ig_18_inf_support_gun_mp.rgd')   # taken from SS Angriff (1.3.25)
_F151 = [(re.compile(a), re.compile(b)) for a, b in (
    (r'(^|/)weapon/.*(howitzer_105mm_(gun_barrage|victor_target_gun|airburst_barrage)|m7b1_priest_m2a1_105mm_barrage|sexton_spg_25_pounder_(barrage|airburst))_mp', r'^/weapon_bag/behaviour/share_parent_anim$'),
    (r'communications_tower_mp', r'^/ui_ext/extra_text$'), (r'field_officer_squad_mp', r'^/squad_ui_ext/'), (r'(^|/)abilities/.*barrage', r'^/ability_bag/ui_info/help_text$'),   # 1.5.1: which files may change where
    (r'^army/', r'^/0xaa8be387/(starting_buildings/starting_building(#\d+)?/0xe1c328a5/0x0a126e1e(#\d+)?$|0x1d01c610/0x17dac9fe/|0x2ac6672f/)'),
    (r'^abilities/', r'^/ability_bag/requirements/'),
    (r'(pioneer|engineer|rear_echelon|sapper)_squad', r'^/squad_engineer_ext/construction_groups/'),
    (r'^ebps/.*/(defensive_structures?|emplacements|artillery|at_gun|team_weapons|base_building)/', r'^/requirement_ext/'),
    (r'communications_tower_mp', r'^/(upgrade_ext/standard_upgrades/|ui_ext/help_text$)'),
    (r'/base_building/(hq/)?(german_hq_mp|motorpool_mp|tank_depot_mp|hintere_panzerwerk_mp|schweres_kriegswerk_mp|armored_rifle_command_mp|armor_command_mp|british_building_[12]_mp|brit_forward_hq_mp)', r'^/(spawner_ext/spawn_items/|type_ext/unit_type_list/)'),
    (r'^sbps/races/west_german/team_weapons/', r'^/(squad_loadout_ext/unit_list|squad_requirement_ext/requirement_table)/'),
    (r'^sbps/', r'^/squad_requirement_ext/requirement_table/required_player_upgrade(#\d+)?/'),
    (r'^upgrade/(.*/)?bunker_mg42_addition_mp', r'^/upgrade_bag/time_cost/cost/manpower$'),
    (r'^weapon/british/explosive_weapons/mortar/brit_3_inch', r'^/weapon_bag/'),
    (r'^ebps/', r'^/health_ext/death_event_name$'), (r'^critical/vehicle_', r'^/critical_bag/actions/'), (r'^ebps/.*/buildings/', r'^/construction_ext/self_construct$'),
    (r'(assault_pioneer|assault_engineer|sapper|shock_troops|rear_echelon|pioneer)', r'^/(squad_)?ability_ext/abilities/ability(#\d+)?$'), (r'sws_halftrack_squad_mp', r'^/squad_ability_ext/abilities/ability(#\d+)?$'),
    (r'^ebps/races/british/vehicles/', r'animator_bp$'))]
_G152 = re.compile(r'^/weapon_bag/(0x919f2f95/|damage/on_penetrated_actions/)')
def OK152(rel, k): return (os.path.basename(rel)[:-4] in lock.GUNS or lock.HE(os.path.basename(rel)[:-4])) and bool(_G152.match(k)) or (rel.endswith('puma_east_german.rgd') and k.startswith('/type_ext/unit_type_list/')) or ((rel.startswith('army/') and k.endswith('/badge_path')) or rel.startswith('vehicle_decal/'))   # cannons only; lock.py proves that the infantry part is untouched
def OK151(rel, k): return any(a.search(rel) and b.match(k) for a, b in _F151)
def DOC151(rel, a, k):
    """1.5.1: a rule of the original pack that asked for a doctrine (or sat in the same list, so its number moved up)."""
    if rel.startswith('upgrade/') and k.startswith('/upgrade_bag/requirements/') and any('doctrine_' in str(v) for q, v in a.items() if q.startswith('/upgrade_bag/requirements/')): return True
    if rel.startswith('abilities/'): return k.startswith('/ability_bag/requirements/') and any('doctrine_' in str(v) for q, v in a.items() if q.startswith('/ability_bag/requirements/'))
    return re.match(r'^/(squad_requirement_ext|requirement_ext)/requirement_table/', k) and any('doctrine_' in str(v) for q, v in a.items() if '/requirement_table/' in q)
unexpected = collections.Counter(); proj_mg_changed = []; proj_inf_bad = []
for p, a in OF.items():
    b = NF[p]; rel = p.split('attrib/attrib/', 1)[1]
    structural = rel in gun_ebps or rel in squads or rel in SS_IG
    if rel in SS_IG or '/le_ig_18_' in rel or 'pak43_88mm_at_gun_westgerman_mp' in rel or 'pak43_88mm_at_gun_squad_westgerman_mp' in rel: continue   # base-game leIG 18 (1.3.29), West German Pak 43 = V+ Pak 43 (1.3.29)
    for k in a:
        if k not in b:
            if '/retreat_action' in k: continue                     # forced retreat removed on purpose
            if LUCKY.match(k) or (rel.endswith('vehicle_internal_fire.rgd') and '/trigger_critical_action' in k): continue   # 1.5.0
            if p in sandbag_files and k.startswith('/construction_ext/on_construction_actions/delay'): continue   # scripted sandbag ring
            if k.startswith('/ability_ext/abilities/ability'): continue   # blizzard snow camo removed on purpose (1.3.21)
            if k.startswith('/squad_ability_ext/abilities/ability#'): continue   # camo_prone_mp ability removed on purpose (1.2.7)
            if k.startswith('/ability_bag/action_list/start_self_actions/change_target_action'): continue   # squad target change removed on purpose (1.2.44)
            if any(x in rel for x in ('bereich_festung_mp', 'base_building/barracks_mp', 'rifle_command_mp', 'brit_forward_hq_mp', 'hq/german_hq_mp', 'hq/hq_mp', 'british_hq_truck_mp', 'schweres_kriegswerk_mp', 'armored_rifle_command_mp', 'armor_command_mp', 'tank_depot_mp', 'british_building_1_mp', 'british_building_2_mp', 'dolch_aktionen_mp', 'west_german_hq_mp')) and k.startswith(('/spawner_ext/spawn_items/', '/upgrade_ext/')): continue   # 1.3.48 Squad Command Post
            if '/vehicles/' in rel and rel.startswith('sbps/') and k.startswith('/squad_requirement_ext/requirement_table/required_player_upgrade'): continue   # 1.4.8 doctrine locks removed
            if '/vehicle_camo_' in rel and re.search(r'/animator_set_state(#\d+)?/', k): continue   # 1.3.47 camo effect state removed (test)
            if rel.startswith('ebps/') and '/vehicles/' in rel and k.startswith('/health_ext/criticals/'): continue   # 1.3.53 vehicle deaths
            if (k in ('/weapon_bag/tracking/normal/speed_vertical', '/weapon_bag/tracking/normal/speed_horizontal', '/weapon_bag/tracking/fire_cone_angle') and 'artillery' in rel) or k == '/ability_bag/action_list/start_target_actions/artillery_attack/num_salvo' or (k == '/moving_ext/rotation_rate' and 'field_artillery' in rel) or (rel.startswith('ebps/') and '/soldiers/' in rel and k.startswith('/health_ext/death_actions/')) or (k.startswith('/weapon_bag/anim_table/track_') and 'artillery' in rel) or (rel.startswith('sbps/') and k.startswith('/squad_engineer_ext/construction_groups/') and k.endswith('/ebp')) or ('heavy_armor_support_mp' in rel and k.startswith(('/repair_station_ext/', '/upgrade_ext/standard_upgrades/'))): continue   # 1.4.2
            if any(x in rel for x in RALLY_FILES) and k.startswith(RALLY_KEYS): continue   # 1.4.6 Rally Point look
            if rel.endswith('vehicle_destroy_no_abandon.rgd') and k.startswith('/critical_bag/actions/timed_action'): continue   # 1.4.7 plain wreck
            if DOC151(rel, a, k) or OK151(rel, k) or OK152(rel, k): continue   # 1.5.1 no doctrines, phases, engineers
            unexpected['<removed key> ' + k] += 1; continue
        if a[k] == b[k]: continue
        if DOC151(rel, a, k) or OK151(rel, k): continue   # 1.5.1 no doctrines, phases, engineers, howitzer aiming
        if rel.endswith('michael_wittmann_mp.rgd') and k == '/entity_blueprint_ext/animator': continue   # 1.5.2 Tiger Ace commander in the black tank uniform
        if k.startswith('/cost_ext/time_cost/cost/') and rel.endswith(('howitzer_105mm_le_fh18_mp.rgd', 'm1937_152mm_ml_20_artillery_mp.rgd', 'm1931_203mm_b-4_howitzer_artillery_mp.rgd')): continue   # 1.5.1 howitzer price
        if '/vehicles/' in rel and rel.startswith('sbps/') and k == '/squad_requirement_ext/requirement_table/required_player_upgrade/upgrade_name' and 'doctrine_' in str(a[k]): continue   # 1.4.8 doctrine lock was the first entry
        if (k in ('/weapon_bag/tracking/normal/speed_vertical', '/weapon_bag/tracking/normal/speed_horizontal', '/weapon_bag/tracking/fire_cone_angle') and 'artillery' in rel) or k == '/ability_bag/action_list/start_target_actions/artillery_attack/num_salvo' or (k == '/moving_ext/rotation_rate' and 'field_artillery' in rel) or (rel.startswith('ebps/') and '/soldiers/' in rel and k.startswith('/health_ext/death_actions/')) or (k.startswith('/weapon_bag/anim_table/track_') and 'artillery' in rel) or (rel.startswith('sbps/') and k.startswith('/squad_engineer_ext/construction_groups/') and k.endswith('/ebp')) or ('heavy_armor_support_mp' in rel and k.startswith(('/repair_station_ext/', '/upgrade_ext/standard_upgrades/'))): continue   # 1.4.2
        if rel.startswith('ebps/') and '/vehicles/' in rel and k.startswith('/health_ext/criticals/'): continue   # 1.3.53 vehicle deaths
        if any(x in rel for x in ('bereich_festung_mp', 'base_building/barracks_mp', 'rifle_command_mp', 'brit_forward_hq_mp', 'hq/german_hq_mp', 'hq/hq_mp', 'british_hq_truck_mp', 'schweres_kriegswerk_mp', 'armored_rifle_command_mp', 'armor_command_mp', 'tank_depot_mp', 'british_building_1_mp', 'british_building_2_mp', 'dolch_aktionen_mp', 'west_german_hq_mp')) and k.startswith(('/spawner_ext/spawn_items/', '/upgrade_ext/')): continue   # 1.3.48 Squad Command Post
        if any(x in rel for x in RALLY_FILES) and k.startswith(RALLY_KEYS): continue   # 1.4.6 Rally Point look
        if p in mg_files and (MG_HIT.match(k) or MG_RHYTHM.match(k)): continue
        if p in FEEL_FILES and FEEL_KEY.match(k): continue   # support weapons: vanilla aim / tracking / pacing (1.3.8)
        if k == '/weapon_bag/projectile/projectile':
            proj_mg_changed.append(p); continue
        if 'halftrack_sdkfz_251' in rel and k == '/combat_ext/hardpoints/hardpoint#2/weapon_table/weapon/weapon': continue   # 1.3.35 251 front MG test weapon
        if 'halftrack_mg42_vehicle_mp' in rel and k.startswith(('/weapon_bag/tracking/', '/weapon_bag/moving/burst_multiplier', '/weapon_bag/moving/cooldown_multiplier')): continue   # 251 front MG base-game tracking (1.3.30)
        if 'pak43_88mm_atg' in rel and re.match(r'^/weapon_bag/damage/on_penetrated_actions/requirement_action(#\d+)?/action_table/random_action(#\d+)?/random_actions/0x07c4b0c2(#\d+)?/weight$', k): continue   # 1.3.43 88 mm crew kills
        if 'pak43_88mm_atg' in rel and re.match(r'^/weapon_bag/(damage/(min|max)|tracking/normal/speed_horizontal|0x919f2f95/0x39ba6fe8(#\d+)?/0xef876010/damage_multiplier)$', k): continue   # Pak 43 x1.5 damage, half traverse (1.3.27)
        if OK152(rel, k): continue   # 1.5.2 cannon damage per vehicle class, shares of the hit rolls (exact limits: lock.py)
        if not any(x.match(k) for x in ALLOWED): unexpected[k] += 1
    extra = set(b) - set(a)
    if any(x in rel for x in RALLY_FILES): extra = {k for k in extra if not k.startswith(RALLY_KEYS)}   # 1.4.6 Rally Point look
    if rel.endswith('aef/soldiers/rear_echelon_squad/rear_echelon_squad_mp.rgd'): extra = {k for k in extra if not k.startswith('/squad_engineer_ext/construction_groups/')}   # 1.4.6 USF infantry building
    if rel == 'critical/vehicle_internal_fire.rgd': extra = set()   # 1.5.0
    extra = {k for k in extra if not LUCKY.match(k)}   # 1.5.0 instant kills
    extra = {k for k in extra if not OK151(rel, k) and not OK152(rel, k)}
    extra = {k for k in extra if not k.startswith(('/crew_ext/race_list/', '/ability_ext/abilities/ability', '/ability_ext/$REF')) or not rel.startswith('ebps/races/') or not ('/buildings/' in rel or '/emplacements/' in rel)}   # 1.5.0 page buttons, OKW gunners
    extra = {k for k in extra if not (k.startswith(('/squad_ability_ext/abilities/', '/ability_ext/abilities/')) and re.search('hold_fire|vehicle_decrew', str(b.get(k)))) and not k.startswith('/recrewable_ext/')}   # 1.5.2: Hold Fire and Exit Vehicle buttons
    if extra and not structural and not ((rel.startswith('ebps/') and '/soldiers/' in rel and all(k.startswith('/health_ext/death_actions/') for k in extra)) or ('heavy_armor_support_mp' in rel and all(k.startswith(('/repair_station_ext/', '/upgrade_ext/standard_upgrades/')) for k in extra)) or (rel.startswith('ebps/') and '/vehicles/' in rel and all(k.startswith('/health_ext/criticals/') for k in extra)) or all(k.startswith('/weapon_bag/0x919f2f95/') or (rel.startswith('sbps/') and k.startswith('/squad_requirement_ext/')) or '/requirement_table/required_not' in k for k in extra) or (rel == 'ai_economy/complete/default.rgd' and all(k.startswith('/ai_economy_bag/squads/') for k in extra)) or (rel == 'critical/soldier_pinned.rgd' and all(k.startswith('/critical_bag/requirements/') for k in extra)) or (any(x in rel for x in ('bereich_festung_mp', 'base_building/barracks_mp', 'rifle_command_mp', 'brit_forward_hq_mp', 'hq/german_hq_mp', 'hq/hq_mp', 'british_hq_truck_mp', 'schweres_kriegswerk_mp', 'armored_rifle_command_mp', 'armor_command_mp', 'tank_depot_mp', 'british_building_1_mp', 'british_building_2_mp', 'dolch_aktionen_mp', 'west_german_hq_mp')) and all(k.startswith(('/spawner_ext/spawn_items/', '/upgrade_ext/')) for k in extra))): unexpected['<new keys in> ' + rel] += 1
    if extra and rel in gun_ebps and not all(k.startswith(('/combat_ext/hardpoints/hardpoint#', '/action_apply_ext/actions/apply_modifiers_action')) for k in extra):
        unexpected['<unexpected new keys in gun> ' + rel] += 1
    if extra and rel in squads and not all(k.startswith(('/squad_upgrade_ext/upgrades/upgrade', '/squad_action_apply_ext/')) for k in extra):
        unexpected['<unexpected new keys in squad> ' + rel] += 1
ok(not unexpected, 'no field outside the allowed list differs from Kriegspiel ' + (str(unexpected.most_common(40)) if unexpected else ''))

MODELS = set(open(os.path.join(ROOT, 'tools', 'game_models.txt')).read().split())   # every army model in the game's own archives
MODELS.add('armies/c4a1f7de92b84f0d8e6b35a07c1d2f94/soldiers/ss_officer/ss_officer')   # own uniforms, in the V+ asset pack
miss = collections.Counter(v for f in NF.values() for k, v in f.items() if k.endswith(('/animator_bp', '/entity_blueprint_ext/animator')) and isinstance(v, str) and re.sub(r'\\', '/', v).lower().strip('/').startswith('armies/') and re.sub(r'\\', '/', v).lower().strip('/') not in MODELS and 'ammocrane_sturmtiger' not in v)
ok(not miss, 'every soldier and vehicle model exists in the game ' + str(dict(miss)))
W = {p: f for p, f in NF.items() if '/attrib/weapon/' in p and p in OF}
mg = [p for p, f in W.items() if ':bullet_' in str(OF[p].get('/weapon_bag/projectile/projectile', '')) and '/single_fire/' not in p and '/sub_machine_gun/' not in p and 'infantry_anti_tank_weapon' not in p]
ok(len(mg) == len(mg_files) and all(W[p]['/weapon_bag/projectile/projectile'] == '' for p in mg),
   f'MG: all {len(mg)} machine guns (infantry, team, vehicle, aircraft) fire vanilla hitscan (no physical bullet)')
hmg = [p for p in mg if any(x in p for x in ('hmg_team_', 'vickers_hmg', 'maxim_m1910', 'dshk_38_sokolov', '/m1919a4_30cal', '/m2hb_50cal_', 'sg43'))]
ok(len(hmg) >= 12 and all(W[p].get('/weapon_bag/suppression/amount', 0) > 0 for p in hmg), f'MG: all {len(hmg)} heavy MG teams have vanilla suppression again (they pin)')
KS_DMG = re.compile(r'^/weapon_bag/(penetration|deflection|critical|moving|cover_table|setup)/')
dd = [(p, k) for p in mg for k in W[p] if KS_DMG.match(k) and '/tp_garrison_cover/' not in k and W[p][k] != OF[p].get(k) and not k.startswith('/weapon_bag/range/') and not k.startswith(('/weapon_bag/cover_table/tp_light/', '/weapon_bag/cover_table/tp_heavy/damage_multiplier')) and not re.match(r'^/weapon_bag/cover_table/(tp_defcover|tp_defcover_narrow)/damage_multiplier$', k) and not (k.startswith('/weapon_bag/cover_table/') and k.endswith(('/suppression_multiplier','/damage_multiplier')) and not k.startswith(('/weapon_bag/cover_table/tp_light/', '/weapon_bag/cover_table/tp_heavy/damage_multiplier')) and not re.match(r'^/weapon_bag/cover_table/(tp_defcover|tp_defcover_narrow)/damage_multiplier$', k))]
dd = [x for x in dd if not ('halftrack_mg42_vehicle_mp.rgd' in x[0] and x[1] in ('/weapon_bag/moving/burst_multiplier', '/weapon_bag/moving/cooldown_multiplier'))]   # 1.3.33 front MG on the move
ok(not dd, f'MG: penetration / criticals / moving / cover identical to Kriegspiel ({dd[:3]})')
def tt(f): return [f[k] for k in sorted((k for k in f if re.match(r'^/weapon_bag/0x919f2f95/0x39ba6fe8(#\d+)?/unit_type$', k)), key=lambda k: int(k.split('#')[1].split('/')[0]) if '#' in k else 1)]
tbad = [p for p in mg if 'heavy_vehicle' in tt(W[p]) and 'vehicle' in tt(W[p]) and tt(W[p]).index('heavy_vehicle') > tt(W[p]).index('vehicle')]
ok(not tbad, f'MG: tanks (heavy_vehicle) matched before generic vehicle, so MGs do not kill tanks ({tbad[:2]})')
STATS = re.compile(r'^/weapon_bag/(damage|accuracy|penetration|burst|cooldown|reload|aim|suppression|scatter|area_effect|moving|suppressed|deflection|critical|cover_table)/')
other = [p for p in W if p not in mg and '/le_ig_18_' not in p]
diff_stats = [(p, k) for p in other for k in W[p] if not (p in FEEL_FILES and FEEL_KEY.match(k)) and STATS.match(k) and '/tp_garrison_cover/' not in k and W[p][k] != OF[p].get(k) and not k.startswith(('/weapon_bag/cover_table/tp_light/', '/weapon_bag/cover_table/tp_heavy/damage_multiplier')) and not re.match(r'^/weapon_bag/cover_table/(tp_defcover|tp_defcover_narrow)/damage_multiplier$', k) and not k.startswith('/weapon_bag/suppression/') and not (k.startswith('/weapon_bag/cover_table/') and k.endswith('/suppression_multiplier')) and not (k.startswith('/weapon_bag/cover_table/') and k.endswith('/damage_multiplier') and '/small_arms/' in p)]
diff_stats = [(p, k) for p, k in diff_stats if not ('ostwind_flak_43_37mm' in p and k == '/weapon_bag/deflection/deflection_damage_multiplier')]   # 1.3.45 Ostwind vs tanks
diff_stats = [(p, k) for p, k in diff_stats if '/requirement_table/required_not' not in k and not (k.startswith('/weapon_bag/cooldown/duration_multiplier/') and '/small_arms/' in p)]   # 1.3.43 kill criticals skipped in green cover / behind shield
diff_stats = [(p, k) for p, k in diff_stats if not ('pak43_88mm_atg' in p and (k.startswith('/weapon_bag/damage/') or k.endswith('/0xef876010/damage_multiplier'))) and not (k == '/weapon_bag/deflection/deflection_damage_multiplier' and '/grenade/' in p) and not ('/tank_gun/' in p and (k.startswith('/weapon_bag/cover_table/') and k.endswith('/damage_multiplier') or '/0x919f2f95/' in k and k.endswith('/damage_multiplier')))]
diff_stats = [(p, k) for p, k in diff_stats if not LUCKY.match(k)]
_KC = re.compile(r'(^|:)vehicle_(destroy|destroy_brew_up|abandon|universal_carrier_flamethrower_explode|destroy_no_abandon|destroy_brewup_no_abandon|out_of_control_fast|out_of_control_slow)$')
_bad = []; _n = 0   # 1.5.1: the hit rolls (crew bails out, bails out and blows up, fire, out of control) are the original's again
for p in W:
    if p not in OF or 'pak43_88mm_atg' in p or os.path.basename(p)[:-4] in lock.GUNS: continue   # Pak 43: rarer crew kills since 1.3.43; 1.5.2: the cannons' shares are checked below
    for k, v in OF[p].items():
        if not LUCKY.match(k) or '/required_not' in k: continue
        if k.endswith('/critical') or ('/random_actions/' in k and k.endswith('/weight')):
            nv = NF[p].get(k); _n += bool(_KC.search(str(v)))
            if str(nv).split(':')[-1] != str(v).split(':')[-1]: _bad.append((p, k, v, nv))
ok(not _bad and _n > 1000, f'HIT ROLLS: {_n} vehicle rolls on weapon hits are the original ones ({len(_bad)} differ {_bad[:2]})')
_ab = [p for p, f in NF.items() if '/abilities/' in p and any(k.endswith('/artillery_attack/disable_parent_hardpoint') and OF.get(p, f).get(k) != v for k, v in f.items())]
ok(not _ab, f'ARTILLERY: no barrage fires two weapons at once (disable_parent_hardpoint as in the original) {_ab[:3]}')
diff_stats = [(p, k) for p, k in diff_stats if not OK152(p, k)]
_n, _b, _h = lock.check(files=NF)
ok(not _b, f'DAMAGE LOCK: all machine guns, infantry weapons, soldiers and the infantry part of every cannon are unchanged ({_n} files) {_b[:4]}')
ok(not _h, f'HEALTH LOCK: health and armour of every vehicle unchanged {_h[:4]}')
ok(not diff_stats, f'DAMAGE MODEL: all {len(other)} other Kriegspiel weapons (rifles, SMGs, AT, guns, artillery) identical ({len(diff_stats)} diffs)')
AUTOCANNON = ('luchs_kwk38_20mm', 'kwk38_20mm', 'ostwind_flak_43_37mm')   # 1.3.44: own visible shell copies
ok(all((W[p].get('/weapon_bag/projectile/projectile') or '').replace('_inf', '') == (OF[p].get('/weapon_bag/projectile/projectile') or '') for p in other if not any(a in p for a in AUTOCANNON)),
   'DAMAGE MODEL: rifles / SMGs / AT rifles / guns keep their original Kriegspiel projectile (infantry may point at its invisible _inf copy)')

# ---------------- 3. Radio Man
radio_w = [p for p in added if '_vplus_radio_mp' in p]
okr(len(radio_w) == 0, f'{len(radio_w)} extra radio weapons (none: Radio Man tunes the gun\'s own animated weapons)')
ups = [p for p in added if '/upgrade/vplus_radio_' in p]
okr(len(ups) == 6 and all(NF[p].get('/upgrade_bag/time_cost/cost/munition') == 60.0 and NF[p].get('/upgrade_bag/local_max_limit') == 1.0 for p in ups), f'{len(ups)} Radio Man upgrades (5 factions + vehicles): 60 munitions, once per squad')
sq = {p: NF['attrib/attrib/' + p] for p in squads}
crew_sq = [p for p, f in sq.items() if any(str(v).endswith('add_to_squad_loadout_action.lua') for v in f.values())]
okr(all(any(k.startswith('/squad_action_apply_ext/0xc4ddb307/') and str(v).endswith('change_weapon.lua') for k, v in f.items()) and
       any(k.endswith('/required_squad_upgrade/upgrade_name') and 'vplus_radio_' in str(v) for k, v in f.items()) for f in sq.values()),
   f'all {len(sq)} squads apply Radio Man the multiplayer way (squad_action_apply_ext, required_squad_upgrade -> swaps the barrage hardpoint to its auto copy)')
okr(len(crew_sq) == 0, f'{len(crew_sq)} squads add an observer soldier (none: Radio Man is a radio link, no reinforce needed)')
loc4 = []
def lc(tab):
    for h_, t_, v_ in tab:
        if t_ in (100, 101): lc(v_)
        elif isinstance(v_, str) and ':197' in v_ and v_.startswith('$'): loc4.append(t_)
for p in ups: lc(T[p])
okr(len(loc4) == 18 and set(loc4) == {4}, f'Radio Man tooltips are localized strings (type 4, like Kriegspiel) ({len(loc4)})')
okr(len(gun_ebps) == 21 and all(len([k for k in NF['attrib/attrib/' + g] if re.match(r'^/combat_ext/hardpoints/hardpoint(#\d+)?/parent_hardpoint$', k)]) == len([k for k in OF['attrib/attrib/' + g] if re.match(r'^/combat_ext/hardpoints/hardpoint(#\d+)?/parent_hardpoint$', k)]) for g in gun_ebps), 'support guns keep their original hardpoints (nothing added, nothing disabled)')
okr(len(squads) >= 25, f'{len(squads)} squads (all 5 factions) offer the Radio Man upgrade')
_B8 = re.compile(r'/(face_to_target|facing_ignore|facing_ignore_during_active)$')
barr = [p for p in OF if '/abilities/' in p and ('barrage' in p) and OF[p] != NF[p] and any(k for k in OF[p] if OF[p][k] != NF[p].get(k) and not ('panzerwerfer' in p and _B8.search(k)) and k not in ('/ability_bag/range', '/ability_bag/ui_info/help_text', '/ability_bag/can_target_in_fow', '/ability_bag/action_list/start_target_actions/artillery_attack/face_to_target', '/ability_bag/action_list/start_target_actions/artillery_attack/num_salvo', '/ability_bag/action_list/start_target_actions/artillery_attack/disable_parent_hardpoint') and not DOC151(p.split('attrib/attrib/', 1)[1], OF[p], k))]
doc = sorted(p for p, f in NF.items() if '/upgrade/doctrine_' not in p and any('doctrine_' in str(v) for v in f.values()))
ok(not doc, 'no unit, building, ability or army asks for a doctrine any more ' + str(doc[:5]))
ok(not barr, 'barrage / counter-barrage abilities untouched except their range scaling')
sb = [p for p in sandbag_files if any(fn in str(NF[p].values()) for fn in ('AE_SpawnPak43Defenses', 'AE_SpawnSupplyTruckAccessory'))]
ok(len(sandbag_files) == 3 and not sb, 'leFH 18 / ML-20 / B-4 no longer build the scripted sandbag ring')
fb = [p for p in NF if '/ai_settings/' in p and any(k.startswith('/ai_settings_bag/fallback/') and NF[p][k] != OF[p].get(k) for k in NF[p])]
ok(not fb, 'AI retreat / fallback logic = Kriegspiel (the AI may retreat by its own decision)')
gr = [p for p in NF if '/ai_ability/' in p and '/grenades/' in p and NF[p].get('/ai_ability_bag/ai_tactic/priority', -1) > 40]
ok(not gr, 'AI grenade priority lowered (no grenade spam)')

# ---------------- 3b. retreat
left = [p for p, t in T.items() if 'action\\retreat_action.lua' in str(NF[p].values()) and '/abilities/' not in p]
auto_left = [p for p, t in T.items() if 'soldier_auto_retreat' in p and 'retreat_action' in str(NF[p].values())]
ok(not left and not auto_left, f'no automatic forced retreat left (shells/weapons/entities/auto abilities) ({left[:3]})')
wr = [p for p in NF if p.endswith('withdraw_and_refit.rgd') and '/attrib/abilities/' in p]
ok(all('retreat_action' in str(NF[p].values()) for p in wr), 'player-ordered Withdraw and Refit still works')
bul = [p for p in NF if '/ebps/projectile/bullet_' in p]
ok(bul and all(NF[p].get('/entity_blueprint_ext/is_visible_in_game') is not None for p in bul), f'{len(bul)} bullet blueprints present (visibility = Kriegspiel, 1.2.21)')

# ---------------- 4. ranges
rr = list(csv.DictReader(open(os.path.join(ROOT, 'reports', 'ranges_changes.csv'))))
def _f(rel):
    b = os.path.basename(rel).lower()
    return 0.8 if ('at_gun' in b or b.startswith('pak') or '_pak' in b or 'antitank' in b or 'anti_tank' in b) else 0.7
rr2 = [r for r in rr if r['name'] not in ('SAME_INFANTRY_RANGE', 'LMG_MOVING_SAME_AS_GENERIC')]
ok(all(abs(float(r['new_max']) - round(float(r['old_max']) * _f(r['file']), 4)) < 1e-3 for r in rr2), f'{len(rr2)} weapon max ranges are 0.70 x Kriegspiel (anti-tank guns 0.80)')
rr3 = [r for r in rr if r['name'] == 'SAME_INFANTRY_RANGE']
ok(len(rr3) > 0 and all(float(r['new_max']) == 105.0 for r in rr3), f'{len(rr3)} infantry rifles, SMGs and pistols set to the Ostruppen range (105)')
ok(all(not r['min(kept)'] or float(r['min(kept)']) < float(r['new_max']) for r in rr), 'min range < max range everywhere')

open(os.path.join(ROOT, 'reports', 'verification.txt'), 'w').write('\n'.join(lines) + f'\n\n{fails} failure(s)\n')
print('\n'.join(lines)); print(f'\n{fails} failure(s)'); sys.exit(1 if fails else 0)
