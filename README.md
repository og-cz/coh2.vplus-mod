<img src="workshop/logo.jpg" alt="COH2 V+ Mod" width="420">

### Latest Release <a href="https://github.com/og-cz/coh2.vplus-mod/releases/latest"><img src="https://img.shields.io/github/v/release/og-cz/coh2.vplus-mod?style=for-the-badge&color=green" align="top"></a>
[![Downloads](https://img.shields.io/github/downloads/og-cz/coh2.vplus-mod/total?label=Downloads&color=6b5b3a)](https://github.com/og-cz/coh2.vplus-mod/releases) [![Game](https://img.shields.io/badge/Company%20of%20Heroes%202-Tuning%20Pack-8b0000)](#installation) [![Platform](https://img.shields.io/badge/Platform-Windows-0078D6)](#installation) [![Factions](https://img.shields.io/badge/Factions-All%205-556b2f)](#features) [![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](#building-from-source) [![Steam Workshop](https://img.shields.io/badge/Steam%20Workshop-Coming%20soon-1b2838?logo=steam&logoColor=white)](#installation)
----

A large-scale realism overhaul for Company of Heroes 2: real bullets, cover that saves lives, armour that matters, new uniforms, repainted vehicles and an enemy that attacks.

![OKW armour in the game](docs/images/game_okw_armor.jpg)

| | Version | Where |
|---|---|---|
| **Released** | 1.5.1 | [Releases](https://github.com/og-cz/coh2.vplus-mod/releases/latest) |
| **In development** | 1.8.47 test build | this repo. It becomes 1.5.2 when testing is done |

Skirmish and custom games, all 5 factions, singleplayer and multiplayer (tuning pack).

> **Everything in detail** (colours, conditions 1 to 5, uniforms, damage, history, restore points, how the files work): **[DOCS.md](DOCS.md)**
> **Every number** (damage, accuracy, prices, armour, unit lists): **[docs/TABLES.md](docs/TABLES.md)**
> **Every version**: **[CHANGELOG.md](CHANGELOG.md)**

---

## Table of contents

1. [What is in the released version](#what-is-in-the-released-version)
2. [What is new since 1.5.1](#what-is-new-since-151)
3. [Screenshots](#screenshots)
4. [How the squads run](#how-the-squads-run)
5. [New units and uniforms](#new-units-and-uniforms)
6. [New guns and tanks](#new-guns-and-tanks)
7. [Army colours](#army-colours)
8. [Wear: five conditions](#wear-five-conditions)
9. [Installation](#installation)
10. [How to play](#how-to-play)
11. [Building from source](#building-from-source)
12. [Project structure](#project-structure)
13. [FAQ](#faq)
14. [Known limits](#known-limits)
15. [Roadmap](#roadmap)
16. [Credits](#credits)

---

## What is in the released version

<a name="features"></a>

| | |
|---|---|
| **Real bullets** | Every rifle, carbine, SMG and pistol round flies through the world. A missed shot can hit the man behind your target. |
| **Machine guns stop attacks** | Machine guns fire classic CoH2 bursts and rule open ground. |
| **Distance matters** | Infantry weapons fire faster up close and slower at long range. |
| **Cover saves lives** | A squad in green cover takes about 3 times more hits. Infantry in cover cannot be pinned. |
| **Less suppression** | 75% less, so infantry can fight back. |
| **One armour scale** | Every tank uses the same scale. Damage depends on the gun and on the class of the vehicle. |
| **Knocked out, not blown up** | Most vehicles are abandoned and can be repaired and used again. Big guns explode more. |
| **Heavy tanks have a weak rear** | King Tiger, Jagdtiger and IS-2 can be beaten from behind. |
| **Four tech phases** | The same for all five armies: infantry, team weapons, light vehicles, tanks. No doctrines. |
| **Aggressive AI** | Attacks on several axes, flanks machine guns, builds fewer support weapons. No unit bonuses. |
| **Bodies and blood stay** | The battlefield remembers. |

## What is new since 1.5.1

These things are in the test build and still being tested.

| | |
|---|---|
| **Repainted vehicles** | Every German vehicle and gun in its own army colour: six grays for OKW, five yellows for Ostheer, with five conditions of wear. |
| **New uniforms** | All Ostheer and OKW infantry, gun crews and vehicle crews. The men of a squad are not copies of each other. Field uniforms for US, British and Soviet officers. |
| **New squads and orders** | Officer and elite squads for both German armies. Orders help infantry nearby for two minutes. |
| **New weapons and tanks** | SU-100, SU-152, Black Prince, Pak 38, 8.8 cm Flak, sFH 18, ZiS-2, OB-25, movable 17-pounder, big howitzers and many hand weapons. |
| **Every man moves on his own** | Own pace, own start and stop, a calm and a fighting look, own way of holding the gun for every army. |
| **Men who run ahead** | In every infantry squad of all five armies some men run ahead and others follow a little behind, with quick starts and stops. |
| **Real falls** | Men fall in many different ways, to the front, back or side, with a small blood puff. |
| **Clean gunfire look** | No bullet traces on rifles, SMGs and pistols, original traces on machine guns, smaller hit effects for shells. |
| **Prone and camouflage** | Prone for all armed infantry, camouflage for all movable team weapons. |
| **Special engineers** | A second engineer squad builds all guns, bunkers and pits. |

---

## Screenshots

Pictures from the game (28 Dec test builds, vehicles still in the first gray):

| | |
|---|---|
| ![Light vehicles](docs/images/game_light_vehicles.jpg) | ![Guns and crews](docs/images/game_guns_and_crews.jpg) |
| Puma, half-tracks and sWS | 8.8 cm Flak, guns and crews |

![Volksgrenadiers](docs/images/game_volksgrenadiers.jpg)
Volksgrenadiers on the move

---

## How the squads run

Every infantry squad of all five armies moves and fights the way the Volksgrenadiers do since 1.8.43. Crews and drivers have the same running, start and brake. A man with a machine gun, flamethrower or rocket launcher is 20% slower and comes a little late.

- Front men run ahead, the others follow a little behind, and every man has his own pace.
- They start quickly, brake hard, and crouch or kneel to aim in about 0.4 seconds.
- In a fight they move in short dashes from cover to cover.
- Officers run upright and calm with the gun low, at the pace of their squad, and stop standing.

---

## New units and uniforms

Every Ostheer and OKW squad has its own look, and the men of a squad are not copies of each other. New squads for OKW: Ritterkreuzträger, SS-Sturmtrupp, SS-Ehrenoffiziere, SS-Wache, SS-Kommandostab and SA-Hilfspolizei. New for Ostheer: Heeresgeneralstab.

**OKW**

![OKW squads](docs/images/units_okw.jpg)

**Ostheer**

![Ostheer squads](docs/images/units_ost.jpg)

**Officers of the US, British and Soviet armies**

![Allied officers](docs/images/units_allied_officers.jpg)

These are the design sheets of 26 December. Small details changed after that, and squads whose uniforms carry armbands are not shown here. What each squad can do is in [DOCS.md](DOCS.md#3-uniforms-and-soldiers).

---

## New guns and tanks

![New guns and tanks](docs/images/new_guns_and_tanks.jpg)

A part of the new equipment. The German guns come in yellow for Ostheer and in medium gray for OKW. Also new: SU-100, Black Prince, GAZ-67B, M3A1 scout car, a movable 17-pounder, the BL 5.5-inch and M114 howitzers, and many hand weapons. Models by Italicstorm (Ironside).

---

## Army colours

![Colour chart](docs/images/colours.png)

**OKW is gray**, because it is the newer, darker looking army in V+. **Ostheer is dunkelgelb** (dark yellow), some tanks with camouflage. Both armies share the same vehicles, so the colour tells you who you are looking at.

**OKW** (preview pictures of the current paint)

![OKW paint](docs/images/paint_okw.jpg)

**Ostheer**

![Ostheer paint](docs/images/paint_ost.jpg)

Which vehicle has which colour and condition is listed in [DOCS.md](DOCS.md#2-vehicle-paint).

---

## Wear: five conditions

The same paint, from nearly new to worn by months at the front. The colour stays the same, only the wear grows.

| Condition | Look |
|---|---|
| **1** Fresh | nearly new paint, hardly any scratches |
| **2** Used | light scratches and a little dust |
| **3** Worn | clear scratches, chipped edges, streaks |
| **4** Heavily worn | more chips, dark specks and first rust runs |
| **5** Front line | dirt clouds, rust runs, rubbed paint and many chips |

![OKW conditions](docs/images/conditions_okw.jpg)
![Ostheer conditions](docs/images/conditions_ost.jpg)

Conditions 3, 4 and 5 from close up:

![Conditions 3, 4 and 5](docs/images/wear_3_4_5.jpg)

In the current test build all vehicles and all guns are in condition **3**, with dirtier tracks and wheels.

---

## Installation

### From the Steam Workshop
Coming soon.

### Released version (1.5.1)
1. Download `VanillaPlus.sga` (or `VanillaPlus_Infantry.sga`, the build without tank changes) from the [Releases](https://github.com/og-cz/coh2.vplus-mod/releases/latest) page.
2. Copy it to `Documents\My Games\Company of Heroes 2\mods\tuning\` or run `install.bat`.
3. Start the game.

### Test build
The test build needs three files. The game loads the two asset packs by itself, you only pick the tuning pack.

| File | Folder | What it holds |
|---|---|---|
| `VPlus_Test.sga` | `mods\tuning\` | the rules: units, weapons, texts |
| `VPlus_Uniforms.sga` | `mods\assets\` | the German uniforms |
| `VPlus_Allies.sga` | `mods\assets\` | vehicle paint, movements, effects, Allied officers, new guns |

It also needs the Workshop model pack **Ironside (Edel vers)** by Italicstorm. If one of them is missing, the match cannot start ("one or more dependencies are missing").

---

## How to play

1. **Play → Custom Game** (or Skirmish) and add AI opponents. **Hard** or **Expert** is recommended.
2. **Game Options → Tuning Pack → COH2 V+ Mod**. The list can take about 20 seconds to appear.
3. Start the match.

- Fight from green cover. It decides who lives.
- Attack anti-tank guns from the side. Their shields protect the crew from the front.
- Spread your men out. Missed bullets keep flying.
- Hit King Tiger, Jagdtiger and IS-2 from behind.

---

## Building from source

**Needed:** Windows, Company of Heroes 2, Python 3.9 or newer, and the base game's attribute data in `vanilla/attribdata/attrib` (or `VPLUS_VANILLA_ATTR` set to its folder).

```bat
build.bat
```

| Step | Script | What it does |
|---|---|---|
| 1 | `tools/build_vplus.py` | applies every change, writes `modified/` and `reports/` |
| 2 | `tools/pack.py` | packs `output/VanillaPlus.sga` |
| 3 | `tools/verify.py` | reads the pack again and checks ids, references and values |
| 4 | `tools/audit.py` | writes `reports/AUDIT.md` |
| 5 | `tools/make_tables.py` | writes `docs/TABLES.md` from the finished pack |

The test build and the asset packs need more steps, see [DOCS.md](DOCS.md#8-how-the-files-work).

---

## Project structure

```
coh2.vplus-mod/
├── README.md              start here
├── DOCS.md                everything in detail
├── CHANGELOG.md           every version
├── docs/
│   ├── TABLES.md          all numbers, made by a script
│   └── images/            screenshots and previews
├── tools/                 build scripts of the tuning pack
├── art/                   scripts of the asset packs (paint, uniforms, movements, effects)
│   └── helpers/           packing, checking and installing
├── reports/               every changed value (CSV)
├── workshop/              Workshop banner and checklist
└── only on the PC, not on GitHub:
    original_backup/ extracted_assets/ modified/ output/ vanilla/ art_sources/
```

---

## FAQ

**Does it work in multiplayer?** Yes, in custom games where everyone has the same files. Not in automatch.

**The mod is not in the list.** Wait about 20 seconds or restart the game. Check that the `.sga` is in `mods\tuning\`, not in `subscriptions\`.

**"One or more dependencies are missing."** An asset pack or the Ironside model pack is not installed.

**I replaced a file and nothing changed.** Restart the game. It reads the packs only at the start.

**Bodies disappear.** Raise Physics in the graphics settings.

---

## Known limits

- The game has no damage loss by distance, so distance changes the rate of fire and accuracy instead.
- Tuning packs cannot change the AI's main script or the camera zoom.
- Asset packs cannot hold own `.action` files. Effect sizes are changed through the effect files themselves.
- The game draws every really hidden unit see-through. V+ uses greenery and different values instead.

---

## Roadmap

- [ ] Test the running of the Volksgrenadiers on all infantry and crews (in since 1.8.43)
- [ ] Release the test build as 1.5.2 and put the packs on the Workshop
- [ ] New tanks and wonder weapons (own test builds for now)
- [ ] Better uniforms for US, British and Soviet squads (they wear the original game uniforms again since 1.8.43)
- [ ] Weak points on vehicles

Ideas and feedback are welcome. Open an issue.

---

## Credits

- **RebelSoldier**, for the original realism overhaul this mod is built on.
- **Italicstorm**, for the models of Ironside (Edel vers), used with permission.
- **Kesenkai**, for the VW Typ 82 model (Sketchfab, CC BY 4.0).
- **Company of Heroes 2** © Relic Entertainment / SEGA. This is a fan-made mod, not affiliated with Relic or SEGA.
