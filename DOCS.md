# COH2 V+ Mod: complete documentation

State of this file: **test build 1.8.39, 29 December 2026**. The released version is 1.5.1. Things marked *test build* are not released yet.

1. [Overview](#1-overview)
2. [Vehicle paint](#2-vehicle-paint)
3. [Uniforms and soldiers](#3-uniforms-and-soldiers)
4. [Units and buildings](#4-units-and-buildings)
5. [Combat and damage](#5-combat-and-damage)
6. [Gunfire look: traces and hit effects](#6-gunfire-look-traces-and-hit-effects)
7. [Movement and deaths](#7-movement-and-deaths)
8. [How the files work](#8-how-the-files-work)
9. [History](#9-history)
10. [Restore points](#10-restore-points)
11. [Rules of the project](#11-rules-of-the-project)
12. [What the game does not allow](#12-what-the-game-does-not-allow)
13. [Open work](#13-open-work)

---

## 1. Overview

V+ is a realism overhaul for all five armies. It is a **tuning pack** (the rules) plus **asset packs** (what you see).

| Part | File | State |
|---|---|---|
| Released mod | `VanillaPlus.sga` | 1.5.1 |
| Infantry build, no tank changes | `VanillaPlus_Infantry.sga` | 1.5.1 |
| Test build | `VPlus_Test.sga` | 1.8.39 |
| German uniforms | `VPlus_Uniforms.sga` | with the test build |
| Paint, movements, effects, Allied officers, guns | `VPlus_Allies.sga` | with the test build |
| New Tanks | `VPlus_Test_NewTanks.sga` + `VPlus_NewTanks.sga` | own test build |
| Wonder weapons | `VPlus_Test_Wunderwaffe.sga` + `VPlus_Wunderwaffe.sga` | own test build |

---

## 2. Vehicle paint

*Test build.* Ostheer and OKW share the same vehicles. Each one exists twice, so the colour tells the army. Shape, movement, wrecks and sounds are the game's own.

![Colour chart](docs/images/colours.png)

### OKW: six grays

| Colour | Code | Used on |
|---|---|---|
| Kübelwagen gray | `#393C3F` | Kübelwagen, trucks, Goliath |
| Dark gray | `#4D5154` | Tiger, MG 08 |
| Medium gray | `#5E676A` | Panzer IV, Jagdtiger, all half-tracks, Panzerwerfer, **all guns and team weapons** (since 1.8.37) |
| Light gray | `#838986` | Panther, King Tiger, Sturmtiger, Hetzer, Elefant, StuG III, Ostwind, Brummbär |
| Dark cool gray | `#465161` | Jagdpanzer IV |
| Light cool gray | `#7B8B9A` | 222, Puma, Luchs |

![OKW vehicles](docs/images/paint_okw.jpg)
![OKW guns](docs/images/guns_okw.jpg)

### Ostheer: dunkelgelb

| Colour | Code |
|---|---|
| Dunkelgelb | `#A99A6E` |
| Dusty yellow | `#B3A47E` |
| Earth yellow | `#89774F` |
| Ochre | `#816B45` |
| Beige | `#C2B795` |

Camouflage lies on top of the yellow: olive green on Panther and Jagdtiger, red-brown on Jagdpanzer IV, both on King Tiger and Hetzer.

![Ostheer vehicles](docs/images/paint_ost.jpg)
![Ostheer guns](docs/images/guns_ost.jpg)

The pictures are previews from our own viewer. The light of the map changes how a colour looks in the game: on a dark map every gray looks darker and a little purple. Jagdtiger and 251/17 are missing in the pictures because the viewer cannot draw them; in the game they are painted like the others.

### The five conditions

A condition says how used the paint looks. The base colour never changes. **Tracks and wheels look used on all five.**

| Condition | Name in the scripts | Look |
|---|---|---|
| **1** | `fresh` | nearly new paint, hardly any scratches |
| **2** | `used` | light scratches and a little dust |
| **3** | `worn` | clearly used: scratches, chipped edges, streaks. Standard of most vehicles until 1.8.37 |
| **4** | `w4` | condition 3 with more chips, dark specks and first rust runs. **All vehicles and guns since 1.8.39** |
| **5** | `w5` | the strongest: dirt clouds, rust runs, rubbed paint, many chips. Made stronger in 1.8.38. Used on all vehicles in 1.8.38 only, too dirty |

![OKW conditions](docs/images/conditions_okw.jpg)
![Ostheer conditions](docs/images/conditions_ost.jpg)

### Every vehicle and gun

| Vehicle or gun | OKW colour | Cond. | Ostheer colour | Cond. |
|---|---|---|---|---|
| Panzer IV | medium gray | 4 | dunkelgelb | 4 |
| Panther | light gray | 4 | earth yellow + olive green camouflage | 4 |
| Brummbär | light gray | 4 | dusty yellow | 4 |
| Sturmtiger | light gray | 4 | earth yellow | 4 |
| Jagdtiger | medium gray | 4 | ochre + olive green camouflage | 4 |
| Hetzer | light gray | 4 | dunkelgelb + olive green and red-brown camouflage | 4 |
| Elefant | light gray | 4 | dunkelgelb | 4 |
| StuG III | light gray | 4 | earth yellow | 4 |
| Ostwind | light gray | 4 | dunkelgelb | 4 |
| Luchs | light cool gray | 4 | dusty yellow | 4 |
| Jagdpanzer IV | dark cool gray | 4 | earth yellow + red-brown camouflage | 4 |
| Tiger | dark gray | 4 | dunkelgelb | 4 |
| King Tiger | light gray | 4 | dunkelgelb + olive green and red-brown camouflage | 4 |
| Sd.Kfz. 222 | light cool gray | 4 | dusty yellow | 4 |
| Puma | light cool gray | 4 | dunkelgelb | 4 |
| Sd.Kfz. 250 | medium gray | 4 | dunkelgelb | 4 |
| Half-track with canvas | medium gray | 4 | dunkelgelb | 4 |
| Sd.Kfz. 251 | medium gray | 4 | dunkelgelb | 4 |
| Sd.Kfz. 251/17 Flak | medium gray | 4 | dunkelgelb | 4 |
| Sd.Kfz. 251/20 infrared | medium gray | 4 | dusty yellow | 4 |
| Panzerwerfer 42 | medium gray | 4 | earth yellow | 4 |
| Opel Blitz | Kübelwagen gray | 4 | beige | 4 |
| sWS | Kübelwagen gray | 4 | beige | 4 |
| Goliath | Kübelwagen gray | 4 | dunkelgelb | 4 |
| Kübelwagen | Kübelwagen gray | 4 | Kübelwagen gray | 4 |
| Pak 40 | medium gray | 4 | dunkelgelb | 4 |
| Pak 43 | medium gray | 4 | dunkelgelb | 4 |
| leFH 18 | medium gray | 4 | dusty yellow | 4 |
| GrW 34 mortar | medium gray | 4 | earth yellow | 4 |
| Pak 36 | medium gray | 4 | dunkelgelb | 4 |
| 12 cm mortar | medium gray | 4 | dusty yellow | 4 |
| 5 cm mortar | medium gray | 4 | dunkelgelb | 4 |
| leIG 18 | medium gray | 4 | dusty yellow | 4 |
| Raketenwerfer 43 | medium gray | 4 | earth yellow | 4 |
| Flak 38 | medium gray | 4 | dunkelgelb | 4 |
| Pak 38 | medium gray | 4 | dunkelgelb | 4 |
| sFH 18 | medium gray | 4 | earth yellow | 4 |
| 8.8 cm Flak | medium gray | 4 | dunkelgelb | 4 |
| MG 08 | dark gray | 4 | earth yellow | 4 |

Soviet guns have their own greens: 4BO `#5E6746`, olive `#6D714F`, faded green `#818361`, dark green `#4D563C`.

**To change a colour or condition:** edit the table `T` and the lists `_C` (colour), `_W` and `_O` (condition of OKW and Ostheer) in `art/skin185.py`; how strong a condition is stands in `C` and `WX` in `art/paint186.py`, run `art/army184.py`, then pack.

### Markings

- Ostheer: white open cross, white numbers, white signs.
- OKW: thin black cross, blackletter plate numbers and "Deutschland", small varied signs.
- The markings have fixed colours. The player colour and the equipped decal do not change them.
- Movable anti-tank guns can carry leaves (Camouflage button).

---

## 3. Uniforms and soldiers

*Test build.* German uniforms are in `VPlus_Uniforms.sga`, Allied officers in `VPlus_Allies.sga`.

- **All Ostheer and OKW infantry, gun crews and light vehicle crews** wear V+ uniforms. The list of who wears what is `tools/uniform_roster.py`: each man has a number for his look and letters for his gear.
- **OKW** is mostly dark green with dark collars, some gray, black and brown. **Ostheer** is classic field gray and green, with a little camouflage on some men.
- **Tank crews** of both armies wear the black panzer uniform. Light vehicles are driven by the gun crews of their army.
- **The men of a squad differ:** bread bags, gas mask tins, binoculars, packs, rolled sleeves, other trousers and boots, field caps, hoods, helmets with chin strap, goggles. Every squad keeps one common style.
- **Machine gunners** wear a hood, a long coat and ammunition belts.
- **Heads:** real hair, mostly blond and light brown, some dark.
- **Allies:** Patton and MacArthur style generals and officers for the US, own officers for the British, field uniforms for the Soviet commissars. Normal Allied squads have one to three different men.

![OKW squads](docs/images/units_okw.jpg)
![Ostheer squads](docs/images/units_ost.jpg)
![Allied officers](docs/images/units_allied_officers.jpg)

Design sheets of 26 December; small details changed after that.

### Special squads

| Squad | Army | Men | Weapons | Special |
|---|---|---|---|---|
| Ritterkreuzträger | OKW | 3 | StG 44 | veterans, mostly kneel when idle |
| SS-Sturmtrupp | OKW | 4 | StG 44 | long leather coats |
| SS-Ehrenoffiziere | OKW | 2 | MP 40 | white tunics |
| SS-Wache | OKW | 4 | MP 40 | order: infantry nearby takes less damage |
| SS-Kommandostab | OKW | 4 | MP 40, StG 44 | order: infantry nearby shoots faster |
| SA-Hilfspolizei | OKW | 6 | Kar 98k | cheap line infantry |
| Terror Officer | OKW | 4 | mixed | officer squad |
| Heeresgeneralstab | Ostheer | 4 | mixed | order: infantry nearby aims better and reloads faster |

Orders last two minutes.

---

## 4. Units and buildings

The complete lists with prices are in [docs/TABLES.md](docs/TABLES.md).

| Phase | Building | What it gives |
|---|---|---|
| HQ | Field Headquarters | engineers, officers, trucks |
| Tech 1 | Squad Command Post | infantry, 11 units for every army |
| Tech 2 | Company Weapons Command Post | machine guns, mortars, anti-tank guns, support guns |
| Tech 3 | Platoon Support Command Post | light vehicles and light tanks |
| Tech 4 | Battalion Armor Command Post | medium and heavy tanks |

- No doctrines. Air support and heavy artillery are normal research in the Communications Tower.
- **Regular engineers** build the base and light obstacles. **Special engineers** (Assault Pioneers, Assault Engineers, Demolition Sappers) build all guns, bunkers and pits, with a second page when the menu is full.
- Population cap 80.
- Supply trucks can lock down on a point, unload and raise its income.
- The sWS half-track can always become any of its three headquarters.

### New since 1.5.1

| Kind | New |
|---|---|
| Tanks and vehicles | SU-100, SU-152, Black Prince, GAZ-67B, M3A1 scout car |
| Anti-tank and field guns | Pak 38, 8.8 cm Flak, sFH 18, ZiS-2, OB-25, movable 17-pounder, BS-3, M-30, BL 5.5-inch, M114, M2A1, M1 240 mm, M2 90 mm |
| Hand weapons | MP 34, MP 38, G33/40, MKb 42(H), FG 42, RPD, Johnson, Charlton and more |

The full list of imported models is `reports/ironside_assets.csv`.

![New guns and tanks](docs/images/new_guns_and_tanks.jpg)

### Buttons

| Button | Who | What it does |
|---|---|---|
| Prone | every armed infantry squad | 40% harder to hit, half the suppression, 25% better accuracy; half speed, slow turning |
| Camouflage | every movable team weapon | greenery around the gun, harder to notice, never see-through |
| Hold Fire | everything with a weapon | shoots only on order |
| Exit Vehicle | every ground vehicle | the crew gets out |
| Weapon choice | rifle squads | MP 40, StG 44 or scoped G43 |

---

## 5. Combat and damage

All numbers are in [docs/TABLES.md](docs/TABLES.md). This is how it fits together.

### Infantry

- A rifle bullet does **4 to 8** damage. Accuracy in the tables looks tiny because the bullet is a real object: it hits what stands in its way.
- A bullet that hits can also kill, wound or stun at once. That is why men die fast. Green cover protects against it.
- Range is 105 for all infantry weapons, machine guns and most tank guns.
- Suppression is 75% lower than before V+. Nobody in green or yellow cover can be pinned.

**Locked:** machine gun damage, infantry damage and infantry health must not change. `tools/lock.py` and `tools/damage_lock.json` check it.

### Guns against vehicles

Damage depends on the calibre of the gun and the class of the vehicle:

| Class | Vehicles |
|---|---|
| Soft | trucks, jeeps |
| Light armour | half-tracks, armoured cars |
| Light tanks | Luchs, Stuart, T-70 |
| Medium tanks | Panzer IV, Sherman, T-34, Cromwell |
| Heavy tanks | Tiger, Pershing |
| Heavy tanks | Panther, KV, Churchill |
| Super heavy | King Tiger, Jagdtiger, IS-2 |

Examples for one average hit: Pak 40 does 112 to a half-track, 77 to a medium tank, 70 to a Tiger. Pak 43 does 198, 123 and 129.

- The normal armour-piercing shell is best against light and medium tanks. The special shell (APCR, HVAP, APDS) gets through heavy tanks more often.
- King Tiger, Command King Tiger, Jagdtiger and IS-2 have a thin rear (120).
- Flak is strong against infantry and half-tracks and weak against tanks.
- A knocked-out vehicle is most often **abandoned**. Burning and exploding depend on the gun: small guns leave it standing, the biggest ones blow it up more often.

---

## 6. Gunfire look: traces and hit effects

*Test build.* This is only what you see. It never changes damage.

### Bullet traces

| Weapon | Width |
|---|---|
| Rifles, snipers | 0.136 (+10% in 1.8.39; the game's German rifle has 0.15) |
| SMGs, pistols, StG 44 | 0.124, as the rifles of 1.8.38 (was 0.089) |
| Anti-tank rifles | 0.179 (+25%) |
| All machine guns | 69% of the game's own (-10% in 1.8.38) |
| Soviet quad .50 | 0.39, as thick as the Soviet machine gun was in 1.8.37 |
| Autocannons, flak | no added trace, the firing smoke is enough |

**Two ways to draw a trace.** Guns with a real flying bullet: the game draws nothing, so V+ adds the trace to the gun's muzzle effect. It aims at the name in the weapon's `fx_action_target_name`; if gun model and weapon use different names, there is no trace (that was the StG 44 bug). Guns without a flying bullet: the game draws its own trace when the weapon names it in `fx_tracer_name` (that name was missing on the Luftwaffe officer's Luger and 142 other weapons). The asset pack replaces the game's trace files with thin ones.

### Hit effects

| Gun | Size now |
|---|---|
| Rifles, SMGs, pistols | about 0.36 |
| Machine guns | 0.41 (another 10% smaller in 1.8.39) |
| Flak and autocannons (222, Luchs, 251/17, Ostwind, Bofors, Flak 38) | on the ground 0.20, the glow, ring and flash 0.12. On armour the small shell hit instead of the big burst (since 1.8.39) |
| 37 and 45 mm | about half |
| 50 and 57 mm | 0.60 |
| 75 and 76 mm | 0.60 (-25%) |
| 85 mm and up | 0.90 (-10%) |
| High explosive, 75 and 76 mm | -15% |
| High explosive, 85 mm and up | unchanged, howitzers use the same effect |
| Bounces of shells | -20%, all guns share one effect |

Sizes are set in `art/impact37.py`, trace widths in `art/trace37.py`, names in `look_1838` and running in `run_1839` of `tools/build_vplus.py`.

---

## 7. Movement and deaths

*Test build.*

- **Every man is different:** own pace, own start, own way of stopping. Men no longer run on the same foot.
- **Calm and fight are two looks.** Calm men slow down and stand. Fighting men brake hard, crouch or kneel.
- **Every army holds its guns its own way.** Officers, elites, flamethrowers, rocket launchers, machine gunners and snipers have their own movements.
- **Volksgrenadiers are the test squad** for a feel like Company of Heroes 1. Front men run about 5 m ahead, the last man 4 m behind. Two leaders are 12% faster, the last man 10% slower. They move in short dashes during a fight.
- **Sprint and catch up (1.8.39, Volksgrenadiers):** each man has his own timetable of short sprints. It starts when he starts to move and ends when he stops, so it is the same in a fight and on a quiet march. One round takes 9 s and repeats 5 times. Function `run_1839` in `tools/build_vplus.py`.

| Man | Sprints in each round (start, length, speed) |
|---|---|
| 79g, the leader | 0 s, 2.6 s, +28% |
| 110dl2 | 3.4 s, 3.0 s, +30% |
| 108al5 | 2.2 s, 2.6 s, +32% and 6.4 s, 2.6 s, +40% |
| 69a | 2.6 s, 2.8 s, +34% and 7.0 s, 1.8 s, +25% |
| 109bl6, the last man | 3.0 s, 3.2 s, +42% and 7.2 s, 1.8 s, +35% |

  The men also start one after the other (acceleration 3.4 down to 2.3) and brake softer (3.6, was 5.0). Going into a crouch or kneel has its full length again (0.5 to 0.7 s, was 0.4). Their move order `vplus_volks_run` is the player's normal one without the part where a man waits in cover, and men who are behind may close up faster. The normal speed of each man is unchanged, but the sprints also work on retreat. To switch it off, remove `run_1839()` from the end of the build.

![Preview](docs/images/volks_run_preview.gif)

- **Deaths:** a standing man gets one of eight falls (front, back, left, right), a running man one of three. The falls by bullet direction of 1.8.37 and 1.8.38 are gone, because men froze in their last pose. Bodies stay on the ground. A small blood puff marks the killing bullet. The chance to die is the same as before.

All movements are the game's own, combined in new ways by `art/energy1835.py` and `art/energy1837.py`.

---

## 8. How the files work

### Folders

| Folder | Holds | On GitHub |
|---|---|---|
| `tools/` | `build_vplus.py` (every rule change, one function per topic with the version in its name), `pack.py`, `verify.py`, `schema_check.py`, `make_tables.py`, file readers | yes |
| `art/` | scripts for paint, uniforms, movements, traces and effects | yes |
| `art/helpers/` | packing the asset pack, building and checking the test build, installing | yes |
| `reports/` | every changed value, old and new | yes |
| `docs/` | tables and pictures | yes |
| `art_sources/` | painted uniform pictures and other sources of the art, in parts | PC only |
| `original_backup/`, `extracted_assets/`, `modified/`, `output/`, `vanilla/` | original pack, unpacked files, build results | PC only |

Files taken from the game or from other mods never go to GitHub.

### Which script makes what

| You want to change | Script |
|---|---|
| units, prices, weapons, buttons, texts | `tools/build_vplus.py` |
| who wears which uniform | `tools/uniform_roster.py` |
| uniform pictures and gear | `art/looks*.py`, `art/variants.py`, `art/gear2.py`, `art/headgear.py`, `art/mkasset3.py` |
| vehicle colour and condition | `art/skin185.py` (who gets what), `art/paint186.py` (how it is painted), `art/army184.py` (makes the files) |
| markings | `art/decals186.py`, `art/signs186.py`, `art/marks.py` |
| movements | `art/energy1835.py`, `art/energy1837.py`, `art/trees169.py` |
| bullet traces | `art/trace37.py` |
| hit effects and blood puff | `art/impact37.py`, `art/bfx.py` |
| how the Volksgrenadiers fight | `tools/vplus_aggressive_plan.squadai`, `tools/vplus_hold_plan.squadai`, function `men_1837` |

### Order of a test build

1. Change the script.
2. Tuning pack: `art/helpers/bldtest.sh` (build, checks, pack).
3. Asset pack, if art changed: the art script, then `art/helpers/pack1838.py`.
4. `art/helpers/df38.py` shows every value that differs from the last build. Only what was planned may be in the list.
5. Save the installed files as a restore point, then install.
6. `python tools/make_tables.py <unpacked pack> vanilla/attribdata/attrib` writes new tables. Update this file and the changelog.

The art scripts were written step by step in a Linux work folder and still name folders like `/tmp/...`. They show exactly how everything was made and can be reused, but the paths must be changed before they run on another computer, and they need files unpacked from the game.

### Checks

| Check | Finds |
|---|---|
| `tools/schema_check.py` | broken files |
| `tools/verify.py` | lost files, wrong values, double ids |
| `tools/lock.py` | changed machine gun or infantry damage |
| `art/helpers/refchk.py` | names that point to nothing |
| `warnings.log` in the game's folder | what the game itself did not like |

---

## 9. History

| When | Version | What happened |
|---|---|---|
| 17 Nov 2026 | 1.0.0 | First V+ build: gunfire look, AI, ranges, own name |
| Nov to 20 Dec | 1.1 to 1.3.46 | Ranges, cover, suppression, AI, gun shields, bodies. 1.3.45 and 1.3.46 were the approved builds |
| 21 Dec | 1.3.47 to 1.3.54 | Tech building tests. Several failed in the game and were taken back |
| 21 and 22 Dec | 1.4.1 to 1.4.9 | Base game infantry for all armies, fair start, speeds, vehicle deaths, OKW crews |
| 22 Dec | **1.5.1** | Four tech phases, no doctrines, gun damage by class, weak rear of heavy tanks. **Released** |
| 23 and 24 Dec | 1.5.2 to 1.6.0 | Black tank crews, jammed tanks fixed, first own uniforms |
| 25 and 26 Dec | 1.6.1 to 1.7.9 | All German infantry in new uniforms, new squads, orders, prone, Allied officers, two guns |
| 27 Dec | 1.8.0 to 1.8.4 | Ironside guns and tanks, camouflage, first gray and yellow paint |
| 28 Dec | 1.8.5 to 1.8.10 | Final colours, five conditions, new markings, engineer pages |
| 28 Dec | 1.8.20 to 1.8.32 | Own movement for every man, better eyesight |
| 28 Dec | 1.8.33 to 1.8.36 | Bullet traces, smaller hits, Volksgrenadier behaviour |
| 29 Dec | 1.8.37 | Deaths by direction, blood puff, exact hit sizes, medium gray guns |
| 29 Dec | 1.8.38 | Squads take turns running, traces on all hand guns, small flak hits, condition 5 on vehicles and 4 on guns |
| 29 Dec | **1.8.39** | Sprint and catch up without waiting, falls that play again, small flak hits on armour, condition 4 on everything |

Tried and dropped: ragdoll deaths, deaths by bullet direction, taking turns with waiting, Radio Man upgrade, hull down and lockdown on combat vehicles, separate uniform squads for each look, black guns for OKW, long sprint strides, double MP 40 and double StG 44.

Every change is in [CHANGELOG.md](CHANGELOG.md).

---

## 10. Restore points

On the PC in `Documents\My Games\Company of Heroes 2\_vplus_saves\`. Each folder holds the packs as they were **before** the change in its name.

| Folder | Go back to |
|---|---|
| `1.8.38 (29 Dec, before sprint and catch-up)` | the build before 1.8.39 |
| `1.8.37 (29 Dec, before taking turns, condition 5 and small flak)` | the build before 1.8.38 |
| `1.8.36 (29 Dec, before impacts, deaths and gray guns)` | the build before 1.8.37 |
| `1.8.34 (28 Dec, before smaller impacts and quicker legs)` | big hit effects, slower Volksgrenadiers |
| `1.8.32 (28 Dec, before the aggressive behaviour)` | normal squad behaviour |
| `1.8.30 (28 Dec, before the bullet trace)` | no traces on rifles |
| `1.8.20 (28 Dec, before own run for every man)` | old movements |
| `1.8.9` | paint finished, before new units |
| `1.8.5 (28 Dec, greys + Dunkelgelb)` | first paint set |

More steps in between are in the same folder. **To go back:** close the game, copy `VPlus_Test.sga` to `mods\tuning\` and the other `.sga` files to `mods\assets\`, start the game.

Older versions up to 1.4.7 are in `original_backup\` in this project's folder.

---

## 11. Rules of the project

1. Change only what was asked. A look change never touches damage.
2. Machine gun damage, infantry damage and infantry health are locked.
3. Save a restore point before every install.
4. Never overwrite another mod's file.
5. Ostheer and OKW share everything new, in their own colours.
6. Eleven infantry units for every army.
7. At most two guns per man, the second one by upgrade.
8. Never say something works before it was seen in the game.
9. Update README, DOCS and CHANGELOG with every build.

---

## 12. What the game does not allow

| Wanted | What happens |
|---|---|
| `.scar` files in a tuning pack | the pack is refused, so no camera zoom |
| `.action` files in a mod or asset pack | the whole pack is refused ("dependencies are missing") |
| hidden units that look normal | the game draws them see-through |
| damage that drops with distance | does not exist, rate of fire and accuracy are used |
| trace on a weapon with a flying bullet | the game does not draw it, so V+ adds it to the gun's muzzle effect |
| a new gun model without its `.rpb` file | the gun hangs in the air when its owner dies |

---

## 13. Open work

- Test 1.8.39 in the game: sprint and catch-up of the Volksgrenadiers, trace of StG 44, MP 40 and Luger, flak hits on armour, falls without freezing, condition 4.
- Then the running order for all other infantry. Crews whose gun fires a real bullet still have no trace.
- US, British and Soviet uniforms.
- Release as 1.5.2: Workshop asset packs first, Ironside as a required item with credit.
