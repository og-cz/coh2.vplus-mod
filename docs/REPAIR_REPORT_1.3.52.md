# V+ 1.3.52 — Critical repair and infantry production baseline

Status: built and checked by script. **Nothing here was tested in game: every gameplay item is UNVERIFIED until you play it.**

Checks passed (both builds): schema check 0 problems, verify.py 0 failures, every reference resolves (refchk: 0 missing), no shared pbgids or action ids.

## 1. Root cause of the empty Ostheer HQ slot
1.3.51 hid every squad listed in a Squad Command Post until the V+ list was opened. The USF post lists the Opel Blitz supply truck, so the Opel vanished from the Ostheer Field HQ too (slot 13 in your screenshot). Fixed: only infantry that exists only in that post is hidden now; anything another building also produces is never hidden.

## 2. Tech order (all 5 factions)
HQ → Tech 1 infantry → Tech 2 team weapons → Tech 3 light vehicles / light tanks → Tech 4 medium / heavy armour.

| Faction | Order now |
|---|---|
| Ostheer / OKW | Field HQ, Squad Command Post, Weapons Command Post, Light Armour (hintere Panzerwerk), Heavy Armour (schweres Kriegswerk) — already correct |
| Soviet | HQ, Barracks, Weapon Support Center, Motor Pool, Tank Depot (was Barracks, Motor Pool, Tank Depot, Support Center, HQ) |
| USF | Rifle Command, Company Weapons Pool, Armored Rifle Command, Armor Command (was Armored Rifle, Armor, Weapons Pool, Rifle) |
| British | HQ truck, Squad Command Post, Company Weapons Command Post, **new** Light Armor Command Post, Battalion Armor Command Post |

## 3. British changes
- Team weapons (Vickers, M2HB, 2-inch, 3-inch, 4.2-inch mortar) moved from the Squad Command Post to the Company Weapons Command Post.
- New Tech 3: Light Armor Command Post (a copy of the Battalion Armor Command Post model, with its own "only one" rule). It builds WC51, Universal Carrier, M3, M5, M15A1, Valentine Observation, AEC, Stuart. Sapper build menu: slot 14. Battalion Armor moves to 21, bunker to 31.
- Battalion Armor keeps the medium and heavy tanks.

## 4. Known exception
Ostheer Panzer IV Stubby and StuG III E stay in the Light Armour building: the Heavy Armour building has all 12 slots in use. Moving them needs a page or removing something; not done.

## 5. HQ logistics
| Faction | Truck in HQ |
|---|---|
| Ostheer | Opel Blitz (visible again) |
| OKW | sWS half-track, added to the Field HQ at slot 22, OKW only |
| Soviet | ZiS-6 (unchanged) |
| USF | Opel Blitz in Rifle Command (unchanged; Rifle Command is both HQ and Tech 1 for USF) |
| British | Opel Blitz in the HQ truck (unchanged) |

## 6. Squad Command Post lists
Default "Standard Infantry": base-game squads, one per distinct soldier look, base-game squad size, no commander or doctrine unlock, V+ weapons and values. Button at slot 34 (infantry icon, hotkey V) switches to "V+ Special Infantry" (the squads the post had in V+). Slot 33 stays free for the rally point. No page button (every list fits).

| Faction | Standard Infantry |
|---|---|
| Ostheer (8) | Grenadiers, Panzergrenadiers, Ostruppen, Sniper, Assault Grenadiers, Stormtroopers, Assault Officer, Jäger Officer |
| OKW (6) | Volksgrenadiers, Panzerfüsiliers, Obersoldaten, Fallschirmjäger, Jäger Light Infantry, Terror Officer |
| Soviet (10) | Conscripts, Penal Battalion, Shock Troops, Guards, Assault Guards, Airborne Guards, Sniper Team, Commissar, Partisan Riflemen, **Recon Section (new)** |
| USF (5) | Riflemen, Paratroopers, Pathfinders, Rangers, Cavalry Riflemen |
| British (5) | Infantry Section, Assault Section, Raid Section, Commandos, Sniper |

Left out because they look the same as one above: Urban Assault Panzergrenadiers, Tank Hunter Section, Infiltration Commandos, the other Partisan squads, Assault Engineers. Engineer/HQ squads stay in their HQ.

## 7. Looks restored
- Assault Grenadiers (standard list): base-game model `honour_guard\assault_grenadier_new`, skin assault_summer. The V+ copy used the grenadier look.
- Cavalry Riflemen (standard list): base-game model `rifleman`, skin cavalry_summer. The V+ copy used the rear-echelon look.

## 8. Hidden/unused models
- Used: Soviet `recon\recon` (complete model and animator, uses the shared Soviet gear) → new Recon Section, a conscript squad copy with this look. UNVERIFIED that every weapon shows correctly.
- Rejected: German tank_hunter (animator has only G43/Kar98, so its Panzerfaust and rifle grenade would be invisible); German lmg (MG42 tripod/MP40 only); ostruppen_winter, tank_hunter_winter, wehrmacht, german panzerfusilier/fallshirmjager (no animator); cinematic and campaign models; Soviet rifleman test models; USF tank crew.

## 9. Ostheer MG half-track
Cause: the half-track carries a 35 m placeholder weapon (`halftrack_250_dummy`) on a hardpoint that takes attack orders. In the base game the MG42 also reached 35 m, so it didn't matter; in V+ the MG reaches 105 m, but on an attack order the vehicle still closes to the placeholder's 35 m. Fix: on vehicles where another attack-order hardpoint has a longer real weapon (Sd.Kfz. 251, Universal Carrier, Sturmtiger), the placeholder no longer takes attack orders. MG range, damage and fire unchanged. The other 14 vehicles with the placeholder fire their real gun only automatically, so they were not changed. UNVERIFIED in game.

## 10. AI
Requirements that only hide a button don't stop the skirmish AI, so the AI can build every standard-list squad without a commander.

## 11. Preserved
All earlier V+ work (1.3.46 mobility, 1.3.47 IG, 1.3.49 smoke revert, 1.3.50 vehicle deaths, camo) is unchanged.

## Switches (set to 0 to turn off, then rebuild)
`VPLUS_TECH_ORDER`, `VPLUS_UK_LIGHT_ARMOR_POST`, `VPLUS_HQ_LOGISTICS`, `VPLUS_MG_DUMMY_FIX`, `VPLUS_T1_ROSTERS`.

## Rollback
- Previous build: tag `v1.3.51`, or original_backup/V+_1.3.51_baseline.
- Your approved build: original_backup/V+_1.3.46_baseline.

## To check in game
1. Ostheer HQ shows Opel (13) and nothing empty; OKW HQ shows the sWS (22).
2. Each Squad Command Post opens on Standard Infantry, button bottom-right switches lists, rally point still works.
3. British: Light Armor Command Post buildable after Company Weapons; team weapons in Company Weapons.
4. Soviet Recon Section and USF Cavalry show weapons correctly.
5. Ostheer 251: attack order at long range fires without driving close.
6. Send warnings.log if anything crashes.
