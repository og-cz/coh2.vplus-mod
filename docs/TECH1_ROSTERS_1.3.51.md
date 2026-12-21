# V+ 1.3.51: Tech 1 (Squad Command Post) with two infantry rosters

Scope: only the Tech 1 infantry building of each faction (Ostheer and OKW share `bereich_festung_mp`; Soviet `barracks_mp`;
USF `rifle_command_mp`; British `brit_forward_hq_mp`). No other building, HQ, economy or balance system was changed.
The 1.3.48 squad swap and the paid upgrade are switched off (`VPLUS_POST_BASE_SQUADS=0`, `VPLUS_POST_ELITE_UPGRADE=0`).
Nothing here has been tested in game. Built with the V+ build scripts, not Relic's Mod Builder.

## How the two views work (tuning-pack data only)
A tuning pack cannot change the game's interface, so the views are made from existing data mechanics:
- Two free player flags: `vplus_t1_view_vplus` (V+ roster open) and `vplus_t1_page_2` (original roster page 2 open). They are never bought; only the buttons set them.
- Building buttons (toggle abilities copied from the OKW resource-switch button, `building_switch_munitions`), each switching one flag on and off
  with the game's `player_target_action` + `upgrade_add` / `upgrade_remove` actions (same pattern as the base-game commander abilities):
  - **V+ Infantry / Original Infantry** (ability slot 34, hotkey V), on every Tech 1 building. Off = original roster (the default), on = V+ roster.
  - **Next page (1/2) / Previous page (2/2)** (ability slot 33, hotkey N), only where a roster needs two pages (the Soviet original roster), and only while the original roster is open.
- Every production entry gets a display requirement on those flags, so only the entries of the open view and page are shown.
  These requirements are "display" only, so the AI (which never presses the buttons) can still build everything it could build before.
- The page buttons show "1/2" and "2/2" in their names, because a tuning pack cannot draw a separate page counter.
- Each button keeps its state, so the original roster stays on the page you left it on when you switch to the V+ roster and back.
- Button icons are existing game icons (`Icons_odds_reinforce`, the OKW retreat-point arrow, the rally-point icon); a pack cannot add new icons here.

## View A: original COH2 infantry (default)
Copies of the base-game squads (own pbgid and action ids), with the base-game soldiers, squad size, weapons, upgrades, abilities and reinforcement.
Commander and doctrine unlocks are removed, so commander infantry is recruitable directly; the commander abilities themselves are not touched.
The soldiers are the V+ soldier files where V+ has them, and otherwise base-game soldier files that the build pulls into the pack and runs through every V+ change
(gunfire, ranges, suppression, cover, corpses and so on); every weapon they use is in the pack with V+ values. The models and animations are the existing ones
those soldiers already use (same animation sets as the V+ units), so no unit uses a missing or different animation.

| Faction | Squads (size) |
|---|---|
| Ostheer | Grenadiers (4), Panzergrenadiers (4), Ostruppen (6), Pioneers (4), Sniper (1), Assault Grenadiers (5), Stormtroopers (4), Urban Assault Panzergrenadiers (5), Assault Officer (5), Jäger Officer (5) |
| OKW | Volksgrenadiers (5), Panzerfüsiliers (5), Obersoldaten (4), Sturmpioniere (4), Fallschirmjäger (4), Jäger Light Infantry (4), Feldwebel / terror officer (4) |
| Soviet, page 1 | Conscripts (6), Penal Battalion (6), Shock Troops (6), Guards (6), Assault Guards (6), Airborne Guards (6), Combat Engineers (4) |
| Soviet, page 2 | Sniper (1), Commissar (3), Partisan rifles (4), Partisan SMGs (4), Partisan LMG (4), Partisan AT rifles (4) |
| USF | Riflemen (5), Rear Echelon (4), Paratroopers (6), Pathfinders (4), Rangers (5), Cavalry Riflemen (5), Assault Engineers (5) |
| British | Infantry Section (4), Assault Section (5), Raid Section (5), Tank Hunter Section (5), Royal Engineers (4), Commandos (5), Infiltration Commandos (3), Sniper (1) |

Excluded, with the reason:
- Duplicates / variants of a listed squad: `grenadier_squad_mg42lmg_mp`, `ostruppen_squad_reserves_mp`, `assault_officer_squad_luftwaffe_variant_mp`,
  `riflemen_squad_veteran_mp`, `base_conscript_squad_mp`, `partisans_squad_mp`, `commando_squad_piat_mp`, `sapper_squad_demolition_mp`, `sapper_squad_recovery_mp`,
  `tommy_squad_flame_mp`, `tommy_squad_recon_mp`, `paratrooper_squad_support_mp`, `paratrooper_combat_group_squad_mp`, `assault_engineer_squad_5_man_mp`.
- Crews and team weapons (not infantry squads): vehicle crews, MG, mortar and gun teams.
- Officers that unlock tech or are a single man: USF Lieutenant, Captain, Major; `officer_squad_mp`, `field_officer_squad_mp`, `soviet_officer_squad_mp`,
  `commissar_commander_squad_mp`; British Forward Observation and Air Support officers.
- Medics (come with the aid station / ambulance): `usf_medic_squad_mp`, `brit_medic_squad_mp`.
- Test, hack, proxy and campaign squads: `hack_invisi_pioneer_squad_mp`, `proxy_*`, `tow_*`, `partisan_squad_*` (scenario partisans),
  `partisans_panzerschreck_mp` (needs the Theatre of War 1942 unlock), `m20_assault_engy_antitank_squad_mp`.

## View B: V+ infantry (unchanged)
Every squad the Squad Command Post had in 1.3.50 is still there, with its own requirements (doctrine, faction, battle phase) and its own slot.
The only addition is the display requirement "V+ roster open". No V+ squad or blueprint was removed.

## Build and static checks
| Check | COH2 V+ Mod | COH2 V+ Infantry Mod |
|---|---|---|
| Files | 4813 | 4724 |
| Missing references | 0 | 0 |
| Shared pbgids / action ids | 0 / 0 | 0 / 0 |
| Schema check | 0 problems | 0 problems |
| verify.py | 0 failures | 0 failures |

## Not verified (needs the game)
- That the building buttons show in the building's ability area at slots 34 / 33 and switch the lists (the toggle action and the display requirements are
  both used by the base game, but never together on a production building).
- That entries with an unmet display requirement are hidden rather than greyed out (the Ostheer/OKW shared post works this way with its faction requirement).
- Squads that normally arrive by parachute or glider (Paratroopers, Airborne Guards, Fallschirmjäger, Commandos) walk in from the base instead.
- The AI can now also build the original-roster squads (they need no commander any more).
- In-game testing of every squad's look, weapons, upgrades and reinforcement.

## Rollback
- In the game, back to 1.3.50: copy `original_backup\V+_1.3.50_baseline\*.sga` into the tuning folder. Your approved 1.3.46: `original_backup\V+_1.3.46_baseline\`.
- Only this feature off: rebuild with `VPLUS_T1_ROSTERS=0`.
- Source: git tags `v1.3.50`, `v1.3.46`.
