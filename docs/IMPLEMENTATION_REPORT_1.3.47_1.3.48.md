# V+ 1.3.47 + 1.3.48 implementation report

Builds: `output/VanillaPlus.sga` (COH2 V+ Mod) and `output/VanillaPlus_Infantry.sga` (COH2 V+ Infantry Mod), made by the V+ build scripts
(`tools/build_vplus.py`, `tools/pack.py`), not by Relic's Mod Builder. Every changed file and field, with before and after values, is listed in
`docs/changes_1.3.47_1.3.48.csv`. Nothing here has been tested in game.

## Build and static checks (both builds)
| Check | COH2 V+ Mod | COH2 V+ Infantry Mod |
|---|---|---|
| Files in the pack | 4780 | 4691 |
| Missing references | 0 | 0 |
| Shared pbgids / action ids | 0 / 0 | 0 / 0 |
| Every file reloads (schema check) | 0 problems | 0 problems |
| Fields outside the allowed list (verify.py) | 0 failures | 0 failures |
| New texts (locale ids 1972-1995) | 24 present | 24 present |

## Part A (1.3.47)
| # | Change | Files | Before -> after | Switch |
|---|---|---|---|---|
| A1 | Infantry support gun has no doctrine lock | `sbps/.../le_ig_18_inf_support_gun_squad_mp` | squad_requirement_ext: Fire Superiority doctrine -> none. Other artillery keeps the lock. | `VPLUS_IG_NO_DOCTRINE` |
| A2 | Support gun direct fire sets up and aims like V+ | `weapon/.../le_ig_18_howitzer_75mm_he_direct_mp`, `_heat_direct_mp` | setup instant / 0 s -> 1 s; aim 0.125 s -> 1-2 s; turret turning base game -> V+. Auto-fire (behaviour, priority) kept from base game. | `VPLUS_IG_KS_SETUP` |
| A3 | Kriegspiel-style deaths for the 29 base-game vehicles | 29 vehicle ebps (list in the csv) | health_ext/criticals: base-game table (blow-up, abandon, out of control) -> the twin's table (burning wreck, repairable) | `VPLUS_VEHICLE_KS_DEATH` |
| A4 | AT guns and tank guns obey shot blocking again (smoke) | AT-gun AP/APCR shells, tank main-gun AP/APCR shells | behaviour/ignore_shot_blocking True -> False | `VPLUS_AT_IGNORE_BLOCK`, `VPLUS_TANK_IGNORE_BLOCK` (1 = old) |
| A5 | Camouflage on-unit effect removed (test) | `abilities/soviet/toggle_ability/vehicle_camo_summer_mp`, `_winter_mp` | animator_set_state ability_defensive_buff_state -> removed; bushes, camouflage_enable and detection unchanged | `VPLUS_CAMO_NO_BUFF_EFFECT` |

Notes:
- A3: the twin's crew bail-out works through the twin's own crew squads (recrewable_ext and a 5-man crew squad per vehicle). That system was not copied onto the 29: it would change crew, recrewing and squad make-up, which are vehicle stats outside this change. These 29 vehicles now get the burning, repairable wreck, but no crew bail-out: their old base-game table had the abandon critical, the twin's table does not, and the twin's bail-out lives in its crew-squad system. Not done; it needs its own change.
- A4 reverted in 1.3.49: ignore_shot_blocking is one switch for every obstacle (rubble, railings and anything else that blocks the pre-shot check); there is no smoke-only version, so it is back on.
- A5 limit: the camouflage data (camouflage_ext: detection_radius, revert times, attack_priority, first_strike_shots and so on) has no field for how a hidden unit is drawn. If hidden units still look see-through, that look comes from the game itself and cannot be changed from a tuning pack.

## Part B (1.3.48): base-game squads in the Squad Command Post
Each Kriegspiel rifle + MG section pair is replaced by a copy of the base-game squad (same loadout, soldiers, weapons and cost as the base game;
own pbgid and action ids). The copy keeps the requirement of the rifle section it replaces (doctrine and faction), so it shows up in the same cases.
The rifle section's slot is kept; the MG section's slot goes.

| Post | Sections removed | Base-game squad in their place |
|---|---|---|
| German (Ostheer + OKW) | Eastern Legion rifle/MG | Ostruppen |
| | Heer Panzergrenadier rifle/MG | Panzergrenadiers |
| | Panzerfüsilier rifle/MG | Grenadiers (Ostheer only), Panzerfüsiliers (OKW only) |
| | Volksgrenadier rifle/MG | Volksgrenadiers |
| | SS Panzergrenadier rifle/MG | Obersoldaten |
| Soviet | Conscript, Guard, Airborne rifle/MG | Conscripts, Guards, Airborne Guards |
| USF | Rifle, Para, Cavalry rifle/MG | Riflemen, Paratroopers, Cavalry Riflemen |
| British | Rifle section rifle/MG | Infantry Section (Tommies) |

Kept unchanged: every AT section, the SS assault / SS stormtrooper sections, Soviet assault section, British para and Dragoon sections
(the base game has no British paratrooper squad), and every squad that was already a base-game squad.
AI: the skirmish AI economy file has no per-squad build rows (the list is empty in V+), so the AI chooses from whatever the post can build; no AI
file needed a change. Applied to both builds.

## Part C (1.3.48): Squad Command Post upgrade
One player upgrade per faction on its Squad Command Post. Cost = base-game Ostheer Battle Phase 2 (first tier unlock): **100 manpower, 40 fuel, 45 s**.
It unlocks one new squad in slot 34 of the same post; the squad is greyed out until the upgrade is bought.

| Faction | Upgrade | New squad (copy of) | Look | Weapon check |
|---|---|---|---|---|
| Ostheer | Heer Jäger Training | Jäger Grenadiers (Grenadiers) | `armies\german\soldiers\sniper\jeagar` + skin `jeagar_summer` | jeagar.abp lists Kar98, G43, MP40, StG44, rifle grenade, stick grenade, Panzerfaust |
| OKW | SS Assault Training | SS Obersoldaten (Obersoldaten) | same honour-guard body + skin `assault_summer` (the German candidate) | model unchanged, only the texture |
| Soviet | Guards Recon Training | Guards Recon Squad (Guards) | `armies\soviet\soldiers\recon\recon` (no unit used it) | recon.abp uses the shared Soviet gear set like every Soviet soldier |
| USF | Veteran Rifle Training | Veteran Riflemen (Riflemen) | rifleman + skin `cavalry_summer` | model unchanged, only the texture |
| British | Assault Section Training | Assault Infantry Section (Infantry Section) | tommy + skin `assault_summer` | model unchanged, only the texture |

`west_german\soldiers\honour_guard\assault_grenadier_new` + `assault_summer` (the earlier German candidate) is the same body and texture as the OKW
unit, so the Ostheer unit uses the Jäger smock instead, to give the two factions different looks.
The AI does not buy these upgrades (no AI row); they are for the player.
Switches: `VPLUS_POST_BASE_SQUADS`, `VPLUS_POST_ELITE_UPGRADE`.

## Gameplay testing
Not tested in game. To check: support gun available without the doctrine, setup and auto-fire; deaths of Panzer IV J, Panther G, Puma; AT guns
and tanks against a smoked tank; camouflage look; Squad Command Post lists for every faction and doctrine; buying the upgrade and building the new
squad; soldier look and weapons visible on the new squads (summer and winter maps); `warnings.log` after a match.

## Rollback
- Back to 1.3.46 in the game: copy `original_backup\V+_1.3.46_baseline\*.sga` into `Documents\My Games\Company of Heroes 2\mods\tuning\`.
- Back to 1.3.47 in the game: copy `original_backup\V+_1.3.47_baseline\*.sga` the same way.
- Source: `git checkout v1.3.46` (or `v1.3.47`).
- One change only: rebuild with its switch set to 0.

## 1.3.50 update: vehicle deaths (A3)
The 1.3.47 version gave the 29 base-game vehicles only the V+ twin's wreck table. Now their killing blow depends on the weapon class that kills them
(health_ext/criticals group at 0 health; classes: small_arms, flame, small_explosive, ballistic, big_explosive):

| Killed by | Burning wreck (repairable) | Brew-up explosion | Crew bails out | Out of control |
|---|---|---|---|---|
| AT / tank shells (ballistic) | 45% | 30% | 15% | 10% |
| Artillery, satchels, mines (big_explosive) | 39% | 52% | - | 9% |
| Small arms, flame, grenades | 64% | - | 21% | 14% |

The game picks the death by weapon class, not by how much damage the last hit did; a damage-size rule is not available in the data.
