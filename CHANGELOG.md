# Changelog

## 1.10.0: scopes you look through

- **A new scope view:** aiming through a magnified optic now puts you behind the scope itself, seen from just behind its
  eyepiece as a 3D model.
  - You see the 16-sided rim, the tube running in to the lens, the reticle in the lens, and the turrets, the mount and the
    top of the gun around it.
  - The world shows through the lens and all around the scope, not over a black screen.
  - Prism sights have a squared housing with a light pipe. The PSO-1, the night-vision scope and the launcher sights have
    rubber eyecups.
- **New reticles:** a mil-scale tree with holdover lines and wind dots (8x marksman), a fine crosshair (16x), and a lit
  horseshoe and dot (1-8x LPVO). The PSO-1 attachment now shows the PSO-1 reticle.
- **Zoom fixed:**
  - The game will not let an add-on narrow the view past 30 degrees. The scopes asked for less than that, so 3x and stronger
    scopes did not zoom properly. They now zoom as far as the game allows.
  - The zoom works from your own Field of View setting (set it in the Field Radio).
  - **Deep zoom:** 3x and stronger scopes slow you while you look through them, which narrows the view further where the
    game lets movement change it. It can be turned off.
- **Rangefinder:** scopes of 4x and up show the range to what is under the crosshair.
- **Field Radio > Sights and scopes:** sight alignment, your Field of View, the scope view's size, and deep zoom.
- The scope views no longer show around players seen in third person.

## 1.9.2: every bullet counts

- **Rapid fire did almost no damage.** Anything just hurt is immune for about half a second, so most rounds of automatic
  fire were soaked up. A round that lands in that window now takes its damage off directly, and a killing round still
  counts as your kill. The same goes for the soldiers' bullets.
- If the game refuses a bullet's damage for the projectile cause, it is applied as an attack instead.
- **Shooting a soldier of your own side** now shows "Friendly" on the status bar (with friendly fire off, the round passes
  by him harmlessly), so it is clear why he takes no damage.

## 1.9.1: first-person fixes from play-testing

- **No more arm swing when firing.** Left click used to play Minecraft's punch swing, which threw the gun across the
  screen with every shot. The add-on now ships the game's own player client entity (1.26.60) with one added line: while
  a gun is in hand, the attack swing is held at rest (first and third person).
- **Aiming fixed.** The game applies held items' animated sideways (X) positions mirrored against the model, so the aim
  pose pushed the gun right instead of centring the sights. Every first-person animation is now mirrored to match.
- **Sight alignment** (Field Radio): three sliders move the gun left/right, up/down and closer/further while aiming, to
  line the sights up with the crosshair exactly on your screen. They are saved with you and apply to every gun.
- **Arms no longer swing through the view during reloads.** The arms now hang from the steady viewmodel instead of the
  gun. Each hand is moved to follow its grip or handguard as the gun cants and kicks, and only the glove turns with the
  gun, so the forearms always reach up from the bottom of the view.

## 1.9.0: more attachments, four new weapons, realistic shooting

- **Four new weapons:**
  - **KAC M110 SASS:** NATO's 7.62 marksman rifle. The NATO Marksman now carries it.
  - **FN FAL:** 7.62 battle rifle.
  - **PP-19 Bizon:** SMG with a 64-round helical magazine.
  - **Milkor M32 MGL:** six-shot 40 mm grenade launcher.
  - New 40x46mm grenade ammunition.
- **17 new attachments, each its own 3D model on every gun it fits:**
  - optics: Micro Red Dot (RMR), Kobra, PSO-1 4x, 1-8x LPVO
  - muzzles: Heavy Suppressor, PBS-1, Linear Compensator, Duckbill Choke
  - underbarrel: Ergonomic Grip, Half Grip, Grip-Pod, 40mm Underbarrel Grenade Launcher (a new GL fire mode)
  - side: PEQ-15, High-Lumen Light
  - stocks: Folding, Recoil-Pad
  - magazine: Coupled Magazines
- **Realistic shooting:**
  - Aimed fire groups by each gun's real mechanical accuracy (MOA) plus stance and handling, with a normal (bell-curve) scatter.
  - Recoil climbs over a burst and drifts to each gun's side.
  - If the game will not turn the view, recoil moves the shots instead.
  - Bullets follow a G1-style drag curve (transonic drag rise).
  - The AI's bullets are simulated like the players'.
  - Rockets, tank shells and grenades fall with real gravity. The RPG-7 has its rocket motor, and 40 mm grenades have an arming
    distance.
- **The Gunsmith shows the numbers:** recoil, the group at 100 m, hip spread, velocity, flight and drop to 200 m, noise, magazine and
  reload, and the exact change each attachment makes. Gun tooltips list what is fitted.

## 1.8.0: AI armour and more NATO soldiers

- **AI-crewed tanks and APCs:**
  - In battles each side keeps one in the field. It drives on the flags its side does not hold.
  - Its turret finds targets on its own, traverses onto them and picks the round: AP for armour, HE or machine guns for infantry.
  - It respects stealth: it only engages players its side has spotted, or ones within 20 blocks.
  - A player of its side can take it over; enemies are thrown out.
- **New NATO soldiers:**
  - Machine Gunner (M249)
  - Breacher (Remington 870, throws flashbangs at enemies in cover)
  - Combat Medic (HK416), who heals wounded soldiers and players of his side
  - NATO now sends six kinds of soldier, like the Red Fang.

## 1.7.0: stealth, smarter soldiers and reworked vehicles

- **Stealth:**
  - Soldiers must **spot** you before their side will shoot at you.
  - Awareness builds with distance, field of view, line of sight, light, stance (crouching, sprinting), tall grass, foliage, smoke,
    flashlights and recent gunfire.
  - A yellow **?** shows over a suspicious soldier and a red **!** when he spots you (shown to you only). The status bar reads
    HIDDEN / SUSPICIOUS / DETECTED.
  - A spotted player is known to the whole side, which loses him after 8 s unseen.
  - Gunfire and explosions are heard (suppressors cut the radius to a few blocks). Near misses, wounds and comrades falling in view put
    soldiers on alert.
  - **Silent knife takedowns** from behind on unaware soldiers.
  - A Settings toggle turns stealth off.
- **Combat AI:**
  - Near misses pin soldiers down: slower, with fewer and wilder shots.
  - Badly hurt soldiers fall back and recover.
  - Grenadiers lob frag grenades at known enemies in cover, with a GRENADE warning.
- **Vehicles, reworked with new detailed models:**
  - NATO: **M1151 HMMWV** with an M2 .50 cal, **M1A2 Abrams**, **Stryker Dragoon** APC.
  - Red Fang: **Technical** with a PKM, **T-72B**, **BTR-82A** APC.
  - New **8x8 APC** (6 seats, 30 mm autocannon) that doubles as a mobile spawn point.
- **Crew seats:**
  - A driver and a gunner. The gunner's turret or mount traverses at its real speed towards his view.
  - Hotbar slots pick the weapon: APFSDS / HE / coax on tanks, 30 mm HE / AP / coax on APCs.
  - Left click fires. The cannon reloads, and machine guns overheat.
  - Right click fires the smoke launchers.
- **Ammunition, armour and damage:**
  - Limited ammunition, rearmed with the Ammo Box.
  - Armour classes: heavy machine guns hurt light vehicles; AP rounds and rockets kill armour.
  - Damaged vehicles smoke, then burn until repaired. Destroyed ones cook off and leave a burning wreck that serves as cover.
- **On the move:** engine sound, exhaust and dust.
- **Status bar:** health, speed, seat, weapons and ammunition, loading time or heat, smoke.
- Headquarters now field two light vehicles, an APC and a tank. The Armory sells the APC kit ($3,500).

## 1.6.0: sound, casings and the Red Fang

- **Every gun has its own report**, three takes each picked at random, with the action cycling under it.
- **Distant gunfire:** players far off hear a muffled report, late by the speed of sound.
- **Mechanical sounds in step with the animations:**
  - magazine out and in
  - charging handle, slide, pump and bolt, shells loaded
  - top covers, rockets loaded
  - draw, aim, fire-mode switch
- **Spent casings:** every shot throws a spinning casing out of the port that falls, bounces and tinkles: brass, lacquered steel (AK
  rounds), red shotgun hulls or big .338/.50 brass. Bolt and pump guns eject when the action is worked.
- **Red Fang:**
  - three new soldiers: Machine Gunner (PKM, long bursts), Shotgunner (Saiga-12K, close range) and Demolitionist (throws Molotovs).
    Battles and patrols now send a mix of all six types.
  - Molotov Cocktail and IED (a hidden charge that blows when an enemy steps near). The Red Fang Assault carries two Molotovs, the
    Engineer two IEDs.
  - the technical's mounted PKM works: the first rider in the back mans it, it turns with their view, left click fires, and it
    overheats.

## 1.5.0: real scopes, new controls, more guns and gear

- **New controls:**
  - left click fires (hold for automatic fire), and left clicking a block no longer breaks it
  - right click raises the sights or looks through the scope
  - shift + right click switches fire mode
  - Uses script API 2.8.0's swing event.
- **Real zoom:** aiming sets the camera's field of view to the sight's magnification:
  - 1.15x iron sights, 1.25x red dots
  - 2x, 2.7x, 3x, 4x, 6x, 8x, 10x, 12x and 16x optics
- **Scope views:** magnified scopes show a black scope body, the tube ring and their own reticle over the zoomed world:
  - mil-dot, duplex, ACOG chevron with bullet-drop ladder, circle-dot, holographic ring, green night-vision duplex
  - PSO-1 chevrons and rangefinder, PGO-7 range scale
- **Five new guns:** AK-74M (5.45x39mm, a new cartridge), H&K HK416, KRISS Vector (1200 rpm), M24 SWS (bolt, 10x scope) and Saiga-12K
  (semi-auto 12 gauge, box magazine).
- **New gear:** M84 Flashbang (blinds and stuns anyone facing it with a clear line), C4 Charge and C4 Detonator. Assaults carry a
  flashbang, Engineers two C4 and a detonator.
- **Three new attachments:** 16x Long-Range Scope, Compact Suppressor, Skeleton Stock (36 in all).
- Flat-colour boxes in the model kit (no texture space), so the scope views cost nothing in the guns' textures.

## 1.4.0: TaCZ-style gunplay

- **First-person arms** on every gun: gloved hands and sleeves, the support hand on the handguard, pump or front grip.
- **Aim down sights** by crouching: the gun slides to your eye with the iron sights, factory scope or fitted optic on the crosshair
  (worked out per optic); blended in and out.
- **Sprint pose** (lowered and canted; no firing while sprinting), **breathing sway** and **walk bob**, damped while aiming.
- **New actions** with the hands doing the work:
  - draw on taking a gun in hand
  - tactical reload and empty reload (the support hand fetches the magazine and racks the charging handle or slide)
  - inspect (jump while crouched) and fire-mode switch
  - reworked fire, jam and malfunction animations
- **Fire modes:** AUTO, 3-round BURST and SEMI for automatics; switch by using the gun while sprinting.
- **Animations and attachments now use player properties** instead of item cooldowns, so they work reliably and other players see your
  reloads and attachments. The add-on now includes the game's player definition (with the properties added): it needs Minecraft
  1.26.30 or newer.
- Fixes from the content log: held models load (models/entity), no duplicate locators, 3x3 recipes, no empty animation or sound entries.

## 1.3.0: money, the Armory, fallen soldiers

- **Ten guns rebuilt in higher detail** (240 to 380 parts, the Desert Eagle 163 and the P90 209): MP5A3, UMP45, Desert Eagle, P90,
  SVD, SCAR-H, PKM, Barrett M82A1, Carl Gustaf and RPG-7. Clearer materials on the MP5 and UMP45, a real perforated sleeve, arrowhead
  brake and bipod on the Barrett, a slimmer RPG-7 with a true PG-7V, and attachment mounts moved to sit on the new rails.

- **Money:**
  - start with $1,000
  - funding every 2 minutes: $300 from the government (NATO) or the cell's backers (Red Fang); the interval is a setting
  - bounties: $150 a soldier (+$75 for a headshot), $300 a player, $500 a vehicle, $250 a flag capture, $1,000 a victory
  - the balance shows in the Field Radio and on the status bar
- **The Armory** (Field Radio): buy weapons, ammunition, attachments, equipment and vehicles.
- **Death animations:**
  - fallen soldiers crumple and fall backwards or forwards, lie a few seconds and sink into the ground
  - the body is a separate entity in the soldier's uniform; bullets pass through it
- **Soldiers drop their gear** when a player kills them: their gun (sometimes with attachments fitted), ammunition for it, and sometimes
  a spare attachment, medkit or ration.
- **No vanilla mobs by default:**
  - animals, monsters and villagers are removed as they spawn and load
  - kept: tamed pets, name-tagged mobs, armor stands and the ender dragon
  - "Vanilla mobs" in Settings brings them back

## 1.2.0: real guns, real ballistics, attachments

- **Five more guns** (seventeen in all): IWI Desert Eagle (.50 AE), FN P90 (5.7x28mm, its magazine on top), FN SCAR-H
  (7.62x51mm NATO), Barrett M82A1 (.50 BMG) and the PKM (7.62x54mmR), with four new cartridge items. Red Fang support
  soldiers now carry the PKM.
- **Detail pass on every gun**, now including the MP5A3, UMP45, SVD, Carl Gustaf and RPG-7.

- **Twelve real-world guns** replace the old seven, each firing its real cartridge:
  - pistols: Glock 17 (9x19mm), Colt M1911A1 (.45 ACP)
  - SMGs: H&K MP5A3 (9x19mm), H&K UMP45 (.45 ACP)
  - rifles: Colt M4A1 (5.56x45mm), AKM (7.62x39mm), FN M249 SAW (5.56x45mm)
  - Remington 870 (12 gauge), AI AWM (.338 Lapua Magnum), SVD Dragunov (7.62x54mmR)
  - launchers: Carl Gustaf M4 (84mm), RPG-7 (PG-7V)
- **Nine cartridge items** replace the old ammo: 9x19mm, .45 ACP, 5.56x45mm, 7.62x39mm, 7.62x54mmR, .338 Lapua Magnum, 12 gauge,
  84mm and PG-7V.
- **Far more detailed models:** every gun rebuilt from 110 to 380 parts, with round bars drawn as 12- and 16-sided sections. The
  details are real: rails with teeth, real slots, pins, screws, roll marks, feed lips with the top round, sights and scopes with glass.
  Soldiers carry lighter versions of the same guns.
- **33 attachments** with their own 3D models, fitted at the new **Gunsmith** (Field Radio) or by using the item:
  - optics: 10, from a reflex sight to a 12x sniper scope, including a 3x magnifier and a night-vision scope
  - muzzles: 7, including suppressors, a compensator, a brake, a flash hider and chokes
  - underbarrel: 5 grips and a bipod
  - side rail: lasers and flashlights
  - stocks and magazines: 3 stocks; extended, drum and quick-pull magazines, a shotgun tube and a 300-round box
  - They show on the gun in your hand, change its recoil, spread, velocity, noise, magazine and reload, and some add zoom, night
    vision, a laser dot or a flashlight that really lights the world. Craftable, and dropped by soldiers.
- **Real ballistics:** every round is a simulated bullet with its cartridge's muzzle velocity, air drag and gravity drop, stepped each
  tick. Sights are zeroed, damage falls off as the bullet slows, tracers show the arc and near misses crack past you.
- **Universal recoil and spread:**
  - the view kicks up and sideways with each shot and settles after
  - hip and aimed spread per gun, wider when moving, sprinting or jumping
  - bloom grows with sustained fire and recovers
- **Real fire modes:** hold for automatic fire at each gun's rate (600 to 800 rpm); semi-automatic, pump and bolt actions.
- New animations: the M1911's hammer, the AK's and SVD's carriers, the Carl Gustaf's venturi reload.
- New sounds: .45 pistol, AK, Dragunov, suppressed shot, attachment click, bullet crack.
- New settings: recoil moves the view, bullet drop (off/realistic/heavy), tracers.
- Class kits differ by side (NATO: M4A1, MP5, AWM, Carl Gustaf, Glock; Red Fang: AKM, UMP45, SVD, RPG-7, M1911), and kit guns come with
  attachments fitted.
- Old guns and ammunition from 1.1 are gone: worlds that had them lose those items.

## 1.1.0: the guns, rebuilt

- **Every weapon remodelled** at quarter-pixel detail: about 30% larger in third person, and larger and closer in first person.
  - The AR, SMG, LMG, shotgun, sniper rifle, pistol, rocket launcher, knife and grenades are all new.
  - So are the Red Fang rifle, marksman rifle and RPG the AI soldiers carry.
  - New detail: round barrels, chamfered receivers, rails with cross slots, M-LOK handguards, curved magazines, flip-up sights,
    glass in scopes and sights, bipods, and lighting painted from above.
- **Gun animations**, in first and third person:
  - firing: recoil, and bolt, slide or pump cycling
  - reloading: magazine out and in, then racking the gun; the shotgun loads shell by shell, the LMG swaps its box, the launcher loads a new rocket
  - jam clearing and malfunction clearing
  - other players see you reach for the magazine or rack the gun
- **Jams and malfunctions:** a small chance per round, cleared by double-tapping crouch. A jam costs one round. A malfunction strips the
  magazine, racks and reloads, and costs two rounds. Jams can be turned off in Settings.
- **Ready for attachments:**
  - every gun has optic, muzzle, underbarrel, side-rail, stock and magazine mounts, with its factory parts in separate bones
  - guns render through their own controller with a slot for showing and hiding parts
  - `scripts/attachments.js` stores fitted attachments on the gun and applies their effects
  - `docs/attachments.md` lists every mount
- Inventory icons rendered from the new models.

## 1.0.0

The first release: **Frontline: NATO vs Red Fang** (the repository first held plans for a zombie add-on; that was dropped for this).

- Conquest battles from the Field Radio: 3 to 5 capture flags with sandbag forts, headquarters for each side with vehicle pads,
  tickets, ticket bleed, flags that rise and fall as they are captured, a sidebar and a status bar.
- Six AI soldier types in two factions, with their own 3D gear and guns, that fight each other and push on the flags.
- Four classes (Assault, Engineer, Support, Recon) with deploy-anywhere-you-hold spawning and spawn beacons.
- Seven guns, a rocket launcher, frag and smoke grenades and a knife, all as 3D models in the hand. The guns have magazines, reloads,
  bursts, spread, headshots, tracers, muzzle flashes and recoil shake. Players holding a gun show an aiming pose to others.
- Drivable jeeps (4 seats) and tanks (turret follows the commander's view, main cannon), team paint, repairs and wrecks.
- Medkits, ammo boxes, binoculars (spotting), ammo crates, sandbags, barbed wire.
- Ranks on name tags, score, kills and deaths, a kill feed.
- AI patrols outside battles, reported by radio.
- 26 synthesised sounds, 13 particle effects, all art generated from code.
