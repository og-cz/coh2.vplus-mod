<img src="workshop/logo.jpg" alt="COH2 V+ Mod" width="420">

### Latest Release <a href="https://github.com/og-cz/coh2.vplus-mod/releases/latest"><img src="https://img.shields.io/github/v/release/og-cz/coh2.vplus-mod?style=for-the-badge&color=green" align="top"></a>
[![Downloads](https://img.shields.io/github/downloads/og-cz/coh2.vplus-mod/total?label=Downloads&color=6b5b3a)](https://github.com/og-cz/coh2.vplus-mod/releases) [![Game](https://img.shields.io/badge/Company%20of%20Heroes%202-Tuning%20Pack-8b0000)](#installation) [![Platform](https://img.shields.io/badge/Platform-Windows-0078D6)](#installation) [![Factions](https://img.shields.io/badge/Factions-All%205-556b2f)](#features) [![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)](#building-from-source) [![Steam Workshop](https://img.shields.io/badge/Steam%20Workshop-Coming%20soon-1b2838?logo=steam&logoColor=white)](#installation)
----

A large-scale realism overhaul for Company of Heroes 2: real bullets, cover that saves lives, armour that matters and an enemy that attacks.

Version 1.5.1 · Skirmish and Custom Games · All 5 factions · Singleplayer and Multiplayer (tuning pack) · Two builds: **COH2 V+ Mod** and **COH2 V+ Infantry Mod**

<picture>![COH2 V+ Mod](workshop/preview_banner.jpg)</picture>
<sub>In-game screenshots coming soon.</sub>

---

## Table of contents

1. [About](#about)
2. [Screenshots](#screenshots)
3. [Features](#features)
4. [Roadmap](#roadmap)
5. [Installation](#installation)
6. [How to play](#how-to-play)
7. [Building from source](#building-from-source)
8. [Project structure](#project-structure)
9. [FAQ](#faq)
10. [Known limitations](#known-limitations)
11. [Changelog](#changelog)
12. [Credits](#credits)

---

## About

**COH2 V+ Mod** turns Company of Heroes 2 into a harder, more brutal and more realistic battlefield.
Rifle rounds are real projectiles, cover decides who lives, armour and penetration decide what a gun can kill,
and the AI keeps pushing instead of hiding behind its own defences.

It comes in two builds:

| Build | File | Contents |
|---|---|---|
| **COH2 V+ Mod** | `VanillaPlus.sga` | Everything: infantry, support weapons, vehicles and tanks |
| **COH2 V+ Infantry Mod** | `VanillaPlus_Infantry.sga` | Infantry, support weapons and transports only (no tanks or combat vehicles changed) |

---

## Screenshots

> Screenshots coming soon.

<!--
Put images in docs/screenshots/ and add them here, for example:
![Beach assault](docs/screenshots/beach_assault.jpg)
![MG nest](docs/screenshots/mg_nest.jpg)
-->

---

## Features

### Weapons and gunfire

| | |
|---|---|
| **Real rifle bullets** | Every rifle, carbine and SMG round physically flies downrange. A missed shot keeps going and can hit the soldier behind your target. |
| **Machine guns** | Every machine gun fires classic CoH2 hit-scan bursts with the classic look, so MG nests stop an assault in the open. |
| **Distance matters** | Infantry weapons and MGs fire faster up close (about 1.2x damage per second) and slower at long range (about 0.85x). |
| **Subtle infantry fire** | Rifles, carbines, SMGs and pistols fire low-key rounds without big glowing tracers. |
| **Visible autocannons** | Panzer II Luchs, Sd.Kfz. 222 and Ostwind shells are visible in flight and hit where they should. |
| **Deadly shrapnel** | Shells burst into fragments that kill. Cover and spacing matter. |
| **Criticals** | Weapon jams, crew and engine criticals and vehicle damage stay part of every fight. |

### Cover and suppression

| | |
|---|---|
| **Green cover saves lives** | Soldiers in green cover take reduced damage and no longer die to instant-kill rolls from small arms, so a squad in green cover takes about 3x more hits to kill. |
| **No pinning in cover** | Infantry in green or yellow cover cannot be pinned, from any weapon. They still take damage. |
| **Suppression -75%** | Infantry can fight back: MGs, vehicles and tanks suppress far less, but open ground is still dangerous. |
| **AT gun shields** | Crews behind a gun's steel shield are protected from the front like green cover. Flanks, explosives and heavy guns still kill them. |
| **Sandbags hold** | Rifles, SMGs and MGs do 5% damage to sandbags and wire. Grenades, explosives and cannons are unchanged. |

### Armour and anti-tank

| | |
|---|---|
| **One armour scale** | Every tank uses the same armour scale, so penetration works the same against all of them. |
| **Pak 40 (75 mm)** | Damage depends on the vehicle class: light vehicles fall fastest, heavy tanks take many hits. AT guns reach 144 m. |
| **Pak 43 (88 mm)** | The strongest gun against tanks. The Elefant carries the same gun and hits as hard. |
| **Flak** | M16, Ostwind, 251/17 and other flak guns shred infantry but do 2.5x less damage to light vehicles, and can aim down at nearby infantry. |
| **Ostwind** | Dangerous to half-tracks and armoured cars, hardly gets through medium tanks and not through heavy ones. |
| **Heavy tanks** | King Tiger, Command King Tiger, Jagdtiger and IS-2 are weak at the rear. The special armour-piercing shell (APCR, HVAP, APDS) gets through them more often than the normal one. |
| **Tank targeting** | Tank main guns prefer enemy vehicles over infantry, and can fire over low obstacles. |
| **Trucks** | The WC54 ambulance and OKW Opel take MG fire like the Ostheer Opel truck. |

### Support weapons

- Enemies aim at the crew, not the gun, so crewed weapons are not lost to stray fire.
- When a gun (AT gun, infantry support gun, field gun, mortar, launcher) is down to its last crewman, he abandons it and leaves the battlefield, as in the base game.
- Machine-gun teams keep fighting with one man, as in the base game.

### AI

- Attacks along several axes, flanks MG nests and keeps pushing after losses.
- Builds more infantry and fewer support weapons, so late games are not flooded with mortars, MGs and AT guns.
- Tanks pull back less often.
- The AI gets no unit bonuses. On higher difficulties it gets more manpower to keep reinforcing.

### Vehicles

- Vehicles have the original pack's speed, acceleration and turning. Vehicles the original does not have use the matching one.
- In the Infantry Mod the AI does not build tanks.

### Battlefield

- Infantry bodies and the blood under them stay on the battlefield.
- No scorch or crater decals from bullets and shells (better performance in big battles).
- Population cap 80 for every faction.

### Engagement ranges

| Weapon class | Range |
|---|---|
| Rifles, SMGs, LMGs, HMGs, tank guns | 105 |
| AT guns | 144 |
| Pak 43 | 156 |

---

## Roadmap

COH2 V+ Mod is a long-term project. Upcoming work:

- [ ] **New units** for every faction
- [ ] **More detailed soldiers**: better loadouts and squad compositions
- [ ] **Historically accurate elite infantry**
- [ ] **Real tank variants not in the base game**
- [ ] More special and rare vehicles
- [ ] Further AI work for very large battles

Ideas and feedback are welcome. Open an issue.

---

## Installation

### From the Steam Workshop
Subscribe on the Workshop page (link coming soon). Steam downloads it automatically.

### Manual install
1. Download `VanillaPlus.sga` (or `VanillaPlus_Infantry.sga`) from the [Releases](https://github.com/og-cz/coh2.vplus-mod/releases/latest) page.
2. Copy it to:
   ```
   Documents\My Games\Company of Heroes 2\mods\tuning\
   ```
   Or run **`install.bat`** from this folder.
3. Start Company of Heroes 2.

---

## How to play

1. **Play → Custom Game** (or Skirmish).
2. Add AI opponents. **Hard** or **Expert** is recommended.
3. **Game Options → Tuning Pack → COH2 V+ Mod** (or **COH2 V+ Infantry Mod**).
   *The mod list can take about 20 seconds to appear after the game starts.*
4. Start the match.

**Tips**
- Fight from green cover: it decides who lives.
- Flank AT guns; their shields protect the crew from the front.
- Spread your infantry out. Bullets that miss keep flying, and shrapnel kills.

---

## Building from source

**Requirements:** Windows, Company of Heroes 2, Python 3.9+ (no extra packages), and the base game's attribute data extracted to `vanilla/attribdata/attrib` (or set `VPLUS_VANILLA_ATTR` to its folder).

```bat
build.bat
```

| Step | Script | What it does |
|---|---|---|
| 1 | `tools/build_vplus.py` | Applies every change and writes `modified/` plus `reports/` |
| 2 | `tools/pack.py` | Packs everything into `output/VanillaPlus.sga` with the mod's own identity (`VPLUS_VARIANT=infantry` for the Infantry build) |
| 3 | `tools/verify.py` | Re-reads the pack and checks integrity, ids, references and that only intended values changed |
| 4 | `tools/audit.py` | Writes `reports/AUDIT.md` |

Then run `install.bat` to copy the result into the game.

Every gameplay change is a function in `tools/build_vplus.py` with its own on/off switch (environment variables such as `VPLUS_COVER_KILLS=0`); `CHANGELOG.md` lists them. Every changed value is logged in `reports/`.

---

## Project structure

```
coh2.vplus-mod/
├── build.bat / install.bat     one-click build and install
├── tools/                      build pipeline (Python)
│   ├── build_vplus.py          all gameplay changes
│   ├── pack.py                 SGA packer
│   ├── verify.py               static checks
│   ├── audit.py                all-faction audit
│   ├── rgd.py, flat.py         attribute file reader/writer
│   └── sga7*.py                archive reader/writer
├── reports/                    every changed value (CSV) + audit + verification log
├── workshop/                   Workshop banner + release checklist
├── docs/screenshots/           screenshots
├── CHANGELOG.md  MODIFICATION_LOG.md  TESTING_REPORT.md
└── (not in git) original_backup/ extracted_assets/ modified/ output/ vanilla/
```

---

## FAQ

**Does it work in multiplayer?** Yes, in custom games where everyone uses the tuning pack. It is not for automatch.

**Do I need any other mod?** No. COH2 V+ Mod is standalone.

**Bodies disappear.** The mod keeps bodies indefinitely. If they vanish anyway, raise Physics in CoH2's graphics settings; on Low the game removes ragdolls early.

**The mod doesn't show up in the list.** Wait about 20 seconds after the game starts, or restart the game. Check that the `.sga` is in `mods\tuning\`, not in `mods\tuning\subscriptions\`.

**Why don't my rifles show big tracers?** That's intentional. Infantry fire is subtle, while machine guns use the classic CoH2 tracer look.

---

## Known limitations

- There is no per-hit damage falloff by distance in the game engine, so distance changes fire rate instead.
- Blood on the ground would need new art, which a tuning pack cannot add.
- The AI's top-level strategy script is part of the base game. The mod tunes the data the AI uses, not the script itself.

See `TESTING_REPORT.md` for the test plan.

---

## Changelog

See [`CHANGELOG.md`](CHANGELOG.md). Current version: **1.5.1**.

---

## Credits

- **RebelSoldier**, for the original realism overhaul this mod is built on.
- **Company of Heroes 2** © Relic Entertainment / SEGA. This is a fan-made mod, not affiliated with Relic or SEGA.
