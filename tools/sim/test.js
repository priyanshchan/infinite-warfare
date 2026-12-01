// Plays the add-on's scripts in a simulated world and checks what happens.
// Usage: node tools/sim/test.js   (copies the scripts next to the stand-in modules in a temp folder and runs them)
import assert from "node:assert";
import { cpSync, mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const here = dirname(fileURLToPath(import.meta.url));
const root = join(here, "..", "..");
const dir = mkdtempSync(join(tmpdir(), "frontline-sim-"));
cpSync(join(root, "behavior_pack", "scripts"), join(dir, "scripts"), { recursive: true });
for (const [name, file] of [["server", "server.js"], ["server-ui", "server-ui.js"]]) {
  const pkg = join(dir, "node_modules", "@minecraft", name);
  mkdirSync(pkg, { recursive: true });
  cpSync(join(here, file), join(pkg, "index.js"));
  writeFileSync(join(pkg, "package.json"), JSON.stringify({ name: `@minecraft/${name}`, type: "module", main: "index.js" }));
}
writeFileSync(join(dir, "package.json"), JSON.stringify({ type: "module" }));

// Seeded randomness so every run is the same.
let seed = 7;
Math.random = () => {
  seed = (seed + 0x6d2b79f5) >>> 0;
  let t = seed;
  t = Math.imul(t ^ (t >>> 15), t | 1);
  t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
  return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
};

const mc = await import(pathToFileURL(join(dir, "node_modules", "@minecraft", "server", "index.js")).href);
const ui = await import(pathToFileURL(join(dir, "node_modules", "@minecraft", "server-ui", "index.js")).href);
const { world, system, advance, makePlayer, ItemStack, entities, explosions, getBlockType, kill } = mc;
const load = (m) => import(pathToFileURL(join(dir, "scripts", m)).href);
await load("main.js");
const core = await load("core.js");
const weapons = await load("weapons.js");
const battle = await load("battle.js");
const patrols = await load("patrols.js");
const vehicles = await load("vehicles.js");
const stealth = await load("stealth.js");
const econ = await load("economy.js");
const tactics = await load("tactics.js");
// grenades are tested on their own (a soldier lobbing one mid-test would upset the others)
const GRENADIERS = { ...tactics.GRENADIERS };
for (const k of Object.keys(tactics.GRENADIERS)) delete tactics.GRENADIERS[k];

// left click: a swing of the arm with the gun in hand; right click: using it
const shoot = (item) => world.afterEvents.playerSwingStart.fire({ player: alice, heldItemStack: item, swingSource: "Attack" });
const rightClick = (item) => world.afterEvents.itemUse.fire({ source: alice, itemStack: item });
let passed = 0;
const check = (cond, msg) => {
  assert.ok(cond, msg);
  passed++;
};

world.afterEvents.worldLoad.fire({});

// ---- joining: a radio, then the side chosen on the form
const alice = makePlayer("Alice");
ui.answers.push(0); // NATO
world.afterEvents.playerSpawn.fire({ player: alice, initialSpawn: true });
await advance(80);
check(alice.inventory.slots.some((s) => s?.typeId === "frontline:field_radio"), "a new player gets a Field Radio");
check(alice.hasTag("fl_team_nato"), "choosing NATO tags the player");
check(alice.nameTag.includes("[NATO]"), "the name tag shows the team");

// ---- guns: automatic fire, the magazine, a hit, a reload
const AR = "frontline:m4a1";
const rifle = new ItemStack(AR, 1);
alice.inventory.slots[0] = rifle;
alice.inventory.slots[1] = new ItemStack("frontline:ammo_556", 60);
const body = { x: 0, y: -0.07, z: 1 };
const bl = Math.hypot(body.x, body.y, body.z);
alice.view = { x: body.x / bl, y: body.y / bl, z: body.z / bl }; // aim at the chest
const foe = world.getDimension("minecraft:overworld").spawnEntity("frontline:redfang_fighter", { x: 0.5, y: 64, z: 10.5 });
await advance(25); // the gun is drawn first (TaCZ-style): no firing until it is up
const pitch0 = alice.rotation.x;
shoot(rifle);
await advance(10);
const afterBurst = weapons.magOf(alice, AR);
check(afterBurst >= 25 && afterBurst <= 27, "a press of the trigger fires a short automatic burst at the gun's rate");
check(foe.health.currentValue < 30 && foe.health.currentValue > 0, "the burst hits the enemy in front (body shots)");
check(alice.heard.includes("frontline.hitmarker"), "a hit plays the hit marker");
check(alice.anims.some((a) => a.n === "animation.frontline.player.aim_rifle"), "holding a rifle plays the aiming pose");
check(mc.particles.some((p) => p.effect === "frontline:tracer"), "bullets leave tracers");
for (const down of [true, false, true, false]) {
  alice.isSneaking = down;
  await advance(2);
}
await advance(60);
check(weapons.magOf(alice, AR) === 30, "double-tapping crouch reloads to a full magazine");
check(core.countItem(alice, "frontline:ammo_556") === 60 - (30 - afterBurst), "the reload takes the rounds from the reserve");
check(alice.bar.includes("Colt M4A1") && alice.bar.includes("5.56x45mm"), "the HUD shows the gun, its caliber and its ammo");
const acted = (v) => alice.propLog.some(([k, x]) => k === "frontline:act" && x === v);
check(alice.propLog.filter(([k]) => k === "frontline:shot").length >= 4, "each shot bumps the shot counter the gun's model plays the fire animation from");
check(acted(1), "taking the gun in hand plays its draw (frontline:act = 1)");
check(acted(2) || acted(3), "a reload plays the gun's reload animation (frontline:act = 2 tactical, 3 empty)");
check(alice.anims.some((a) => a.n === "animation.frontline.player.reload"), "others see the reload arm motion");

// recoil: firing kicks the view upwards (pitch goes negative), then it settles part of the way back
alice.rotation = { x: 0, y: 0 };
alice.view = { x: 0, y: 0.5, z: -0.866 }; // into the sky, away from everyone
shoot(rifle);
await advance(1);
check(alice.rotation.x < 0, "recoil kicks the view up");
await advance(5);
const kicked = alice.rotation.x; // the top of the burst's climb
await advance(30);
check(alice.rotation.x > kicked + 0.5 && alice.rotation.x < 0, "after the burst the view settles back part of the way");
for (const down of [true, false, true, false]) {
  alice.isSneaking = down;
  await advance(2);
}
await advance(60);

// a teammate in the line of fire is not shot
const buddy = world.getDimension("minecraft:overworld").spawnEntity("frontline:nato_rifleman", { x: 0.5, y: 64, z: 5.5 });
const foeBefore = foe.health.currentValue;
alice.view = { x: body.x / bl, y: body.y / bl, z: body.z / bl };
await advance(20);
shoot(rifle);
await advance(10);
check(buddy.health.currentValue === 30, "friendly soldiers are not hit");
check(foe.health.currentValue < foeBefore, "shots pass a teammate and hit the enemy behind");
if (foe.isValid) {
  shoot(rifle);
  await advance(10);
}

// kills and headshots
check(!foe.isValid, "the enemy goes down");
check(core.getNumber(alice, "fl:score") >= 100, "a kill scores 100");
check(alice.messages.some((m) => m.includes("Colt M4A1")), "the kill feed names the weapon");
buddy.remove();
const foe2 = world.getDimension("minecraft:overworld").spawnEntity("frontline:redfang_fighter", { x: 0.5, y: 64, z: 12.5 });
alice.view = { x: 0, y: 0, z: 1 };
await advance(10);
rightClick(rifle); // right click: aim down the sights, a much tighter spread
await advance(2);
check(alice.props.get("frontline:ads") === 1 && alice.fov !== undefined && alice.fov < 70, "right click raises the sights and zooms the view");
await advance(20);
shoot(rifle);
await advance(10);
rightClick(rifle);
await advance(2);
check(alice.props.get("frontline:ads") === 0 && alice.fov === undefined, "a second right click lowers them and restores the view");
check(!foe2.isValid, "one aimed burst to the head kills");
check(alice.messages.some((m) => m.includes("HEADSHOT")), "the kill feed marks the headshot");
for (const down of [true, false, true, false]) {
  alice.isSneaking = down;
  await advance(2);
}
await advance(60);

// ---- ballistics: bullets fly at their real speed, slow down and drop
const bal = await load("ballistics.js");
const eye0 = { x: 0.5, y: 200, z: 0.5 };
bal.launch(alice, eye0, { x: 0, y: 0, z: 1 }, { speed: 375 / 20, drag: 0.0024, damage: 5, headshot: 1.8, weapon: "test" });
await advance(10);
const shot = bal.snapshot().at(-1);
check(shot && shot.flown > 100 && shot.flown < 10 * 375 / 20, "a 9mm bullet flies about 18 blocks a tick, slowed by drag");
check(shot && shot.pos.y < eye0.y - 0.8, "and drops under gravity (about a block after half a second)");
const vz = shot ? shot.vel.z : 99;
await advance(10);
const later = bal.snapshot().at(-1);
check(later && later.vel.z < vz && later.vel.y < shot.vel.y, "it keeps slowing and falls ever faster");
// a 9mm round fired level from head height: how long it takes to cover 140 blocks and how far it has dropped
const head0 = { x: 40.5, y: 65.62, z: 0.5 };
bal.launch(alice, head0, { x: 0, y: 0, z: 1 }, { speed: 375 / 20, drag: 0.0024, damage: 5, headshot: 1.8, weapon: "test" });
let ticksTo140 = 0;
let at140;
for (let i = 0; i < 30 && !at140; i++) {
  await advance(1);
  ticksTo140++;
  at140 = bal.snapshot().find((b) => Math.abs(b.pos.x - 40.5) < 0.01 && b.pos.z - 0.5 >= 140);
}
check(at140 && ticksTo140 >= 7, "a pistol round takes the better part of half a second to fly 140 blocks");
check(at140 && at140.pos.y < head0.y - 0.6, "by then it has dropped below head height: hold over at long range");
const pistol = new ItemStack("frontline:glock17", 1);
alice.inventory.slots[0] = pistol;
alice.inventory.slots[3] = new ItemStack("frontline:ammo_9mm", 34);
alice.view = { x: 0, y: 0.3, z: -0.95 };
await advance(25);
shoot(pistol);
shoot(pistol);
await advance(1);
check(weapons.magOf(alice, "frontline:glock17") === 16, "a semi-automatic fires once per press, however fast you press");
alice.inventory.slots[0] = rifle;
await advance(30);

// ---- stoppages: a jam is cleared by double-tapping crouch, a malfunction strips and reloads
alice.inventory.slots[0] = rifle;
alice.selectedSlotIndex = 0;
weapons.GUNS[AR].jam = 1; // every round jams
await advance(20);
const beforeJam = weapons.magOf(alice, AR);
shoot(rifle);
await advance(10);
const kind = weapons.stoppage(alice, AR);
check(kind === "jam" || kind === "malfunction", "a round can jam the gun");
check(weapons.magOf(alice, AR) === beforeJam - 1, "a stoppage stops automatic fire after the round that jammed");
shoot(rifle);
await advance(10);
check(weapons.magOf(alice, AR) === beforeJam - 1, "a stopped gun does not fire");
check(alice.bar.includes("JAMMED") || alice.bar.includes("MALFUNCTION"), "the status bar says the gun is stopped");
weapons.GUNS[AR].jam = 0;
for (const down of [true, false, true, false]) {
  alice.isSneaking = down;
  await advance(2);
}
check(acted(kind === "jam" ? 5 : 6), "clearing plays the gun's clearing animation");
await advance(70);
check(!weapons.stoppage(alice, AR), "double-tapping crouch clears the stoppage");
check(weapons.magOf(alice, AR) === (kind === "jam" ? beforeJam - 2 : 30), "a jam loses the stuck round; a malfunction strips and reloads");
// the same seeded run gives the other kind of stoppage too
weapons.GUNS[AR].jam = 1;
let other;
for (let i = 0; i < 40 && !other; i++) {
  alice.inventory.slots[1] = new ItemStack("frontline:ammo_556", 60);
  if (weapons.magOf(alice, AR) <= 2) {
    weapons.startReload(alice, AR);
    await advance(60);
  }
  await advance(20);
  shoot(rifle);
  await advance(4);
  const k = weapons.stoppage(alice, AR);
  if (k && k !== kind) other = k;
  if (k) {
    for (const down of [true, false, true, false]) {
      alice.isSneaking = down;
      await advance(2);
    }
    await advance(70);
  }
}
weapons.GUNS[AR].jam = 0;
check(other !== undefined && !weapons.stoppage(alice, AR), "both kinds of stoppage happen and both clear");

// ---- attachments: the catalogue, fitting, their effects and their models on the gun
const att = await load("attachments.js");
const smith = await load("gunsmith.js");
check(att.allAttachments().length >= 30, "there are 30+ attachments");
check(att.slotsOf(AR).includes("optic") && att.slotsOf(AR).includes("muzzle") && att.slotsOf(AR).includes("underbarrel") && att.slotsOf(AR).includes("magazine"), "the M4A1 offers optic, muzzle, underbarrel and magazine slots");
check(att.fit(rifle, "magazine", "frontline:extended_mag"), "an attachment fits its slot");
check(!att.fit(rifle, "optic", "frontline:extended_mag"), "an attachment does not fit another slot");
check(!att.fit(rifle, "optic", "frontline:sniper_12x"), "a 12x sniper scope does not fit an M4A1");
check(weapons.magSize(alice, AR) === 45, "an extended magazine holds half as many rounds again");
att.fit(rifle, "magazine", undefined);
check(weapons.magSize(alice, AR) === 30, "removing it restores the magazine");
const m = att.modifiers((() => { const it = new ItemStack(AR, 1); att.fit(it, "underbarrel", "frontline:vertical_grip"); att.fit(it, "muzzle", "frontline:compensator"); return it; })());
check(m.vrec < 0.7 && m.hrec < 0.8, "a vertical grip and a compensator cut both kinds of recoil");
alice.inventory.slots[4] = new ItemStack("frontline:red_dot", 1);
check(smith.swapAttachment(alice, 0, "optic", "frontline:red_dot"), "the gunsmith fits a carried attachment");
check(!alice.inventory.slots[4] || alice.inventory.slots[4].amount === 0 || core.countItem(alice, "frontline:red_dot") === 0, "fitting it uses up the attachment item");
check(att.fitted(alice.inventory.slots[0]).optic === "frontline:red_dot", "the gun remembers what is fitted");
alice.selectedSlotIndex = 0;
await advance(3);
check(alice.props.get("frontline:a_optic") === att.attachment("frontline:red_dot").index, "holding it shows the red dot on the model (the optic slot property holds its index)");
smith.swapAttachment(alice, 0, "optic", undefined);
check(core.countItem(alice, "frontline:red_dot") === 1, "removing it gives the attachment back");
await advance(3);
check(alice.props.get("frontline:a_optic") === 0, "and hides it on the model");
// the laser sight paints a dot where you aim; the flashlight lights it; the night-vision scope sees in the dark
const rifle2 = alice.inventory.slots[0];
att.fit(rifle2, "side", "frontline:laser_light");
att.fit(rifle2, "optic", "frontline:night_vision_4x");
alice.inventory.slots[0] = rifle2;
alice.view = { x: body.x / bl, y: body.y / bl, z: body.z / bl };
mc.particles.length = 0;
rightClick(rifle2);
await advance(10);
check(mc.particles.some((p) => p.effect === "frontline:laser_dot"), "a laser puts a red dot where the gun points");
check(mc.placed.some((p) => p.type === "minecraft:light_block_13"), "a flashlight lights up where the gun points");
check(alice.effects.has("night_vision"), "aiming through the night-vision scope gives night vision");
check(alice.fov === 30, "aiming through a 4x scope zooms the view as far as the game allows (30 degrees)");
check(alice.effects.get("slowness")?.o?.amplifier === 1, "deep zoom: a 4x scope slows you a little, narrowing the view further");
check(/\[4x\] §3\d+ m/.test(weapons.ammoText(alice, rifle2.typeId)), "a 4x scope reads the range to what is under the crosshair");
rightClick(rifle2);
att.fit(rifle2, "side", undefined);
att.fit(rifle2, "optic", undefined);
alice.inventory.slots[0] = rifle2;
await advance(10);
check(!alice.effects.has("night_vision"), "night vision ends when you stop aiming");
check(!alice.effects.has("slowness"), "and the scope's slowness with it");
// your own field of view: the zoom works from it; the scope view's size; deep zoom off
weapons.setScopeSettings(alice, { fov: 90, size: 140, deep: false });
check(alice.props.get("frontline:sv") === 140, "the scope view's size reaches the model");
att.fit(rifle2, "optic", "frontline:prism_2x");
alice.inventory.slots[0] = rifle2;
await advance(10);
rightClick(rifle2);
await advance(10);
check(Math.abs(alice.fov - 53.13) < 0.05, "a 2x prism halves a 90 degree view (53 degrees)");
check(!alice.effects.has("slowness"), "a 2x prism never slows you");
rightClick(rifle2);
await advance(10);
att.fit(rifle2, "optic", "frontline:marksman_8x");
alice.inventory.slots[0] = rifle2;
await advance(10);
rightClick(rifle2);
await advance(10);
check(alice.fov === 30 && !alice.effects.has("slowness"), "with deep zoom off an 8x scope only narrows the view to 30 degrees");
rightClick(rifle2);
await advance(10);
weapons.setScopeSettings(alice, { fov: 60, size: 100, deep: true });
rightClick(rifle2);
await advance(10);
check(alice.effects.get("slowness")?.o?.amplifier === 3, "with deep zoom on an 8x scope slows you most");
rightClick(rifle2);
await advance(10);
check(!alice.effects.has("slowness"), "and lets you go when you lower it");
att.fit(rifle2, "optic", undefined);
alice.inventory.slots[0] = rifle2;
await advance(5);
check(mc.placed.at(-1).type === "minecraft:air", "the flashlight's light goes out when it is taken off");

// ---- the rocket launcher fires a rocket entity; a hit explodes
const launcher = new ItemStack("frontline:rpg7", 1);
alice.inventory.slots[0] = launcher;
await advance(30);
shoot(launcher);
await advance(2);
const rocket = entities.find((e) => e.typeId === "frontline:rocket");
check(rocket && rocket.projectile.owner === alice && rocket.projectile.shot, "the RPG-7 fires a rocket owned by the player");
world.afterEvents.projectileHitBlock.fire({ projectile: rocket, dimension: rocket.dimension, location: { x: 0, y: 64, z: 20 }, source: alice });
await advance(2);
check(explosions.length === 1 && explosions[0].o.breaksBlocks === false, "the rocket explodes without breaking blocks by default");

// ---- gear: medkit heals, ammo box refills, binoculars spot
alice.health.currentValue = 8;
const medkit = new ItemStack("frontline:medkit", 2);
alice.inventory.slots[2] = medkit;
alice.selectedSlotIndex = 2;
world.afterEvents.itemUse.fire({ source: alice, itemStack: medkit });
await advance(2);
check(alice.health.currentValue === 16, "a medkit heals 8");
check(alice.inventory.slots[2].amount === 1, "the medkit is used up");
alice.selectedSlotIndex = 0;

// ---- a tank: the turret traverses towards the gunner's view; hotbar 1-3 pick APFSDS, HE, coax; left click fires
const dim = world.getDimension("minecraft:overworld");
alice.location = { x: 20.5, y: 64, z: -4.5 };
const tank = dim.spawnEntity("frontline:tank", { x: 20.5, y: 64, z: 0.5 });
await advance(2);
check(tank.hasTag("fl_team_nato") && tank.props.get("frontline:team") !== 1, "a vehicle placed by a NATO player takes NATO colours");
tank.riders = [alice];
alice.ridingOn = tank;
alice.rotation = { x: 10, y: 45 };
tank.rotation = { x: 0, y: 0 };
await advance(4);
const t4 = tank.props.get("frontline:turret");
check(t4 > 0 && t4 < 45, "the turret traverses at its own speed, not in a snap");
await advance(30);
check(tank.props.get("frontline:turret") === 45, "and comes round to where the gunner looks");
check(tank.props.get("frontline:pitch") === 9, "the gun depresses only as far as it can");
check(vehicles.crewWeapon(alice) === tank, "alone in the tank, the driver works the guns");
await advance(44); // past the last notice holding the status bar
check(alice.bar.includes("APFSDS") && alice.bar.includes("READY"), "the gunner's status bar shows the weapons and the loaded cannon");
alice.rotation = { x: 4, y: 0 }; // a little down: a level shot from the gun's height would pass over a light vehicle
await advance(40);
alice.inventory.slots[0] = rifle;
alice.selectedSlotIndex = 0;
const magInTank = weapons.magOf(alice, AR);
const target = dim.spawnEntity("frontline:jeep", { x: 20.5, y: 64, z: 12.5 });
await advance(2);
target.removeTag("fl_team_nato");
target.addTag("fl_team_redfang");
target.props.set("frontline:team", 1);
mc.sounds.length = 0;
shoot(rifle);
await advance(2);
check(mc.sounds.some((x) => x.s === "frontline.tank_fire"), "left click fires the main gun");
check(weapons.magOf(alice, AR) === magInTank, "the gun in hand does not fire from the gunner's seat");
check(!target.isValid, "an APFSDS round destroys a light vehicle in one hit");
await advance(2);
const wreck = entities.find((e) => e.typeId === "frontline:wreck");
check(wreck && wreck.props.get("frontline:kind") === 1, "a destroyed vehicle leaves its burnt-out wreck");
check(JSON.parse(tank.getDynamicProperty("fl:ammo")).ap === 21, "the round came out of the tank's ammunition");
alice.selectedSlotIndex = 1;
mc.sounds.length = 0;
shoot(rifle);
await advance(2);
check(!entities.some((e) => e.typeId === "frontline:tank_shell" && e.projectile.owner === alice), "the cannon must reload between rounds");
await advance(125);
shoot(rifle);
await advance(2);
check(entities.some((e) => e.typeId === "frontline:tank_shell" && e.projectile.owner === alice), "hotbar slot 2 loads and fires HE");
alice.selectedSlotIndex = 2;
mc.sounds.length = 0;
shoot(rifle);
await advance(4);
check(mc.sounds.filter((x) => x.s === "frontline.fire_m249").length >= 2, "slot 3 fires the coaxial machine gun");
const clouds = core.smokeClouds.length;
world.afterEvents.itemUse.fire({ source: alice, itemStack: rifle });
await advance(2);
check(core.smokeClouds.length >= clouds + 4, "right click fires the smoke launchers");
const gunner = makePlayer("Gus");
tank.riders = [alice, gunner];
gunner.ridingOn = tank;
check(vehicles.operatorOf(tank) === gunner && !vehicles.crewWeapon(alice), "with a gunner aboard, he works the guns and the driver drives");
tank.health.currentValue = 80;
await advance(40);
check(mc.particles.some((x) => x.effect === "frontline:damage_fire") && tank.health.currentValue < 80, "a badly damaged vehicle catches fire and burns");
tank.riders = [];
alice.ridingOn = undefined;
gunner.ridingOn = undefined;
gunner.remove();
tank.remove();
wreck.remove();
alice.selectedSlotIndex = 0;

// ---- an APC: a mobile spawn point with a 30 mm autocannon
alice.location = { x: 30.5, y: 64, z: -4.5 };
const apc = dim.spawnEntity("frontline:apc", { x: 30.5, y: 64, z: 0.5 });
await advance(2);
check(vehicles.spawnVehicles("nato", dim.id).includes(apc), "a NATO APC with a free seat is a NATO spawn point");
vehicles.board(alice, apc);
check(apc.riders[0] === alice && alice.ridingOn === apc, "deploying on an APC puts you in a seat");
mc.sounds.length = 0;
shoot(rifle);
await advance(8);
check(mc.sounds.some((x) => x.s === "frontline.autocannon"), "the APC's gunner fires its 30 mm autocannon");
const left = JSON.parse(apc.getDynamicProperty("fl:ammo")).ac_he;
check(left < 180, "the autocannon uses its ammunition");
apc.riders = [];
alice.ridingOn = undefined;
const box = new ItemStack("frontline:ammo_box", 1);
alice.inventory.slots[3] = box;
alice.selectedSlotIndex = 3;
alice.location = { x: 30.5, y: 64, z: 3.5 };
world.afterEvents.itemUse.fire({ source: alice, itemStack: box });
await advance(2);
check(JSON.parse(apc.getDynamicProperty("fl:ammo")).ac_he > left, "an Ammo Box rearms vehicles nearby");
alice.selectedSlotIndex = 0;
alice.location = { x: 0.5, y: 64, z: 0.5 };
apc.remove();

// ---- conquest
alice.location = { x: 0.5, y: 64, z: 0.5 };
alice.rotation = { x: 0, y: 0 }; // facing south (+z)
ui.answers.length = 0;
battle.startBattle(alice, { flags: 3, tickets: 50, bots: 4, vehicles: true });
await advance(40);
let b = battle.current();
check(b && b.points.length === 3, "a battle lays out three flags");
check(b.points.every((p) => p.built), "every flag is built");
check(b.hq.nato.built && b.hq.redfang.built, "both headquarters are built");
check(getBlockType({ x: b.points[0].x, y: b.points[0].y, z: b.points[0].z }) === "frontline:flag_neutral", "flag bases start neutral");
check(dim.getEntities({ tags: ["fl_flag_A"] }).length === 1, "flag A has its flag");
check(dim.getEntities({ tags: ["fl_veh_nato"] }).length === 4, "NATO gets two light vehicles, an APC and a tank");
await advance(100);
check(dim.getEntities({ tags: ["fl_bot_nato"] }).length > 0 && dim.getEntities({ tags: ["fl_bot_redfang"] }).length > 0, "both sides send soldiers");

// capture flag A: stand on it alone
for (const e of dim.getEntities({ families: ["frontline_soldier"] })) e.remove();
const A = b.points[0];
alice.location = { x: A.x + 0.5, y: A.y + 1, z: A.z + 0.5 };
alice.health.currentValue = 20;
await advance(20 * 15);
b = battle.current();
check(b.points[0].owner === 1, "standing on a flag captures it for NATO");
check(getBlockType({ x: A.x, y: A.y, z: A.z }) === "frontline:flag_nato", "the flag base turns NATO blue");
check(dim.getEntities({ tags: ["fl_flag_A"] })[0].props.get("frontline:owner") === 1, "the flag flies NATO colours");
const ticketsBefore = b.tickets.redfang;
await advance(120);
check(battle.current().tickets.redfang < ticketsBefore, "holding more flags bleeds the enemy's tickets");

// a Red Fang soldier dying costs a ticket
const bot = dim.spawnEntity("frontline:redfang_fighter", { x: 0.5, y: 64, z: 90.5 });
bot.addTag("fl_battle");
const t0 = battle.current().tickets.redfang;
kill(bot, alice);
check(battle.current().tickets.redfang === t0 - 1, "a soldier's death costs its side a ticket");

// the deploy screen: class then spawn point
const deployPoints = battle.deployPoints("nato");
check(deployPoints.some((p) => p.label === "Flag A"), "a held flag is a deploy point");
const ui_ = await load("ui.js");
ui.answers.push(1, deployPoints.findIndex((p) => p.label === "Flag A")); // Engineer at flag A
await ui_.deploy(alice);
check(core.countItem(alice, "frontline:carl_gustaf") >= 1 && core.countItem(alice, "frontline:repair_tool") === 1, "the NATO Engineer kit is given (Carl Gustaf)");
check(alice.inventory.slots.some((it) => it?.typeId === "frontline:mp5" && att.fitted(it).optic === "frontline:reflex_sight"), "kit guns come with their attachments fitted");
check(alice.hasTag("fl_in_battle"), "deploying joins the battle");

// run the enemy out of tickets
battle.current().tickets.redfang = 1;
await advance(120);
check(!battle.current(), "the battle ends when a side runs out of tickets");
check(alice.titles.some((t) => t.t.includes("VICTORY")), "the winners see VICTORY");
await advance(220);
check(dim.getEntities({ tags: ["fl_battle"] }).length === 0, "the battle's soldiers, vehicles and flags are cleared away");
check(mc.commands.some((c) => c.startsWith("tickingarea remove fl_battle")), "the ticking area is removed");

// ---- TaCZ-style handling: sprinting lowers the gun (using it switches the fire mode), 3-round bursts
alice.inventory.slots[0] = rifle;
alice.inventory.slots[1] = new ItemStack("frontline:ammo_556", 60);
alice.selectedSlotIndex = 0;
alice.view = { x: 0, y: 0.5, z: -0.866 };
await advance(30);
weapons.startReload(alice, AR);
await advance(70);
const magBefore = weapons.magOf(alice, AR);
const modeSwitch = async () => {
  alice.isSneaking = true;
  rightClick(rifle);
  await advance(12);
  alice.isSneaking = false;
  await advance(12);
};
alice.isSprinting = true;
shoot(rifle);
await advance(6);
alice.isSprinting = false;
check(weapons.magOf(alice, AR) === magBefore, "a sprinting player cannot fire (the gun is lowered)");
await modeSwitch();
check(weapons.fireMode(alice, AR) === "burst" && weapons.magOf(alice, AR) === magBefore, "shift + right click switches the gun to burst");
shoot(rifle);
await advance(12);
check(weapons.magOf(alice, AR) === magBefore - 3, "burst fires exactly three rounds");
await modeSwitch();
shoot(rifle);
shoot(rifle);
await advance(12);
check(weapons.fireMode(alice, AR) === "semi" && weapons.magOf(alice, AR) === magBefore - 4, "semi fires one round per press");
await modeSwitch();
check(weapons.fireMode(alice, AR) === "auto", "and back to automatic");

// ---- C4: stick a charge, fire it with the detonator; a gun does not break blocks
const c4 = new ItemStack("frontline:c4", 2);
alice.inventory.slots[5] = c4;
alice.selectedSlotIndex = 5;
alice.view = { x: 0, y: -0.6, z: 0.8 };
const boomsBefore = explosions.length;
world.afterEvents.itemUse.fire({ source: alice, itemStack: c4 });
await advance(2);
check(entities.some((e) => e.typeId === "frontline:c4_charge" && e.dyn.get("fl:owner") === alice.id), "using C4 sticks a charge where you look");
const det = new ItemStack("frontline:detonator", 1);
alice.inventory.slots[6] = det;
alice.selectedSlotIndex = 6;
world.afterEvents.itemUse.fire({ source: alice, itemStack: det });
await advance(10);
check(explosions.length === boomsBefore + 1 && !entities.some((e) => e.typeId === "frontline:c4_charge"), "the detonator fires the charge");
alice.selectedSlotIndex = 0;
const brk = { itemStack: rifle, cancel: false };
world.beforeEvents.playerBreakBlock.fire(brk);
check(brk.cancel, "left clicking a block with a gun fires instead of breaking the block");

// ---- sound and casings: shots throw casings, reloads play their parts, far players hear a late, muffled report
mc.particles.length = 0;
mc.sounds.length = 0;
const bob = makePlayer("Bob");
bob.location = { x: 0.5, y: 64, z: 200.5 };
alice.inventory.slots[0] = rifle;
alice.selectedSlotIndex = 0;
alice.view = { x: 0, y: 0.5, z: -0.866 };
await advance(30);
shoot(rifle);
await advance(2);
check(mc.particles.some((p) => p.effect === "frontline:casing_brass" && p.vars && p.vars.vars["variable.eject"]), "each shot throws a spent brass casing out of the port");
check(mc.sounds.some((x) => x.s === "frontline.fire_m4a1"), "the M4A1 fires with its own report");
check(!bob.heard.includes("frontline.distant_rifle"), "the report has not yet reached a player 200 blocks away");
await advance(14);
check(bob.heard.includes("frontline.distant_rifle"), "and arrives about 12 ticks later, muffled (sound at 343 m/s)");
check(mc.sounds.some((x) => x.s === "frontline.casing"), "casings tinkle as they land");
bob.remove();
mc.sounds.length = 0;
weapons.startReload(alice, AR);
await advance(70);
check(mc.sounds.some((x) => x.s === "frontline.mag_out") && mc.sounds.some((x) => x.s === "frontline.mag_in"), "a reload plays the magazine coming out and going in, in step with the animation");

// ---- Red Fang: soldiers, the IED, the Molotov, the technical's machine gun
const teamsMod = await load("teams.js");
const picks = new Set(Array.from({ length: 300 }, () => teamsMod.pickSoldier("redfang")));
check(["frontline:redfang_gunner", "frontline:redfang_shotgunner", "frontline:redfang_demolition"].every((t) => picks.has(t)), "Red Fang sends machine gunners, shotgunners and demolitionists");
const iedItem = new ItemStack("frontline:ied", 2);
alice.inventory.slots[7] = iedItem;
alice.selectedSlotIndex = 7;
alice.view = { x: 0, y: -0.7, z: 0.7 };
world.afterEvents.itemUse.fire({ source: alice, itemStack: iedItem });
await advance(2);
const ied = entities.find((e) => e.typeId === "frontline:ied_charge");
check(ied, "using an IED plants it on the ground");
const booms = explosions.length;
const walker = dim.spawnEntity("frontline:redfang_fighter", { x: ied.location.x + 5, y: 64, z: ied.location.z });
await advance(70);
check(explosions.length === booms, "an IED does not go off with nobody near");
walker.location = { ...ied.location };
await advance(20);
check(explosions.length === booms + 1, "an armed IED blows when an enemy steps near it");
const molo = dim.spawnEntity("frontline:molotov", { x: 3.5, y: 64, z: 3.5 });
const burning = dim.spawnEntity("frontline:redfang_fighter", { x: 3.5, y: 64, z: 4.0 });
world.afterEvents.projectileHitBlock.fire({ projectile: molo, dimension: dim, location: { x: 3.5, y: 64, z: 3.5 }, source: alice });
await advance(12);
check(burning.onFire > 0, "a Molotov leaves burning fuel that sets anyone in it alight");
burning.remove();
const tech = dim.spawnEntity("frontline:jeep", { x: 30.5, y: 64, z: 0.5 });
await advance(2);
tech.props.set("frontline:team", 1);
const driver = makePlayer("Dan");
tech.riders = [driver, makePlayer("Pat"), alice];
alice.ridingOn = tech;
alice.selectedSlotIndex = 2;
alice.view = { x: 0, y: 0.2, z: 1 };
mc.sounds.length = 0;
world.afterEvents.playerSwingStart.fire({ player: alice, heldItemStack: undefined, swingSource: "Attack" });
await advance(4);
check(mc.sounds.filter((x) => x.s === "frontline.fire_pkm").length >= 2, "left click in a technical's back seat fires its mounted PKM");
await advance(44); // past any kill notice holding the status bar
check(alice.bar.includes("PKM"), "the gunner's status bar shows the gun and its heat");
tech.riders = [];
alice.ridingOn = undefined;
tech.remove();

// ---- stealth: soldiers must spot a player before their side targets him
const ballistics = await load("ballistics.js");
for (const e of [...entities]) if (/nato_|redfang_/.test(e.typeId)) e.remove();
alice.location = { x: 200.5, y: 64, z: 0.5 };
alice.view = { x: 0, y: 0, z: -1 };
alice.inventory.slots[alice.selectedSlotIndex] = undefined;
alice.isSneaking = false;
await advance(200); // whatever the Red Fang knew of her has gone stale
check(!alice.hasTag("fl_seen_redfang"), "a side forgets a player it has not seen for a while");
const sentry = dim.spawnEntity("frontline:redfang_fighter", { x: 200.5, y: 64, z: -19.5 });
sentry.view = { x: 0, y: 0, z: -1 }; // looking away from her
await advance(60);
check(!alice.hasTag("fl_seen_redfang") && stealth.awarenessOf(sentry, alice) === 0, "a soldier looking the other way does not notice a player");
check(stealth.stealthText(alice).includes("HIDDEN"), "the status bar says HIDDEN while enemies are near but unaware");
sentry.view = { x: 0, y: 0, z: 1 }; // turns round: she stands in the open in daylight, 20 blocks off
alice.seen.length = 0;
await advance(30);
check(stealth.awarenessOf(sentry, alice) > 10 && !alice.hasTag("fl_seen_redfang"), "spotting takes a moment: awareness builds up first");
check(alice.seen.some((x) => x.effect === "frontline:alert_suspicious"), "a suspicious soldier shows a yellow ? to the player it is noticing");
await advance(40);
check(alice.hasTag("fl_seen_redfang"), "a soldier that has seen a player long enough spots him and his side can target him");
check(alice.seen.some((x) => x.effect === "frontline:alert_spotted"), "the soldier shows a red ! when it spots the player");
check(stealth.stealthText(alice).includes("DETECTED"), "the status bar says DETECTED");
const mate = dim.spawnEntity("frontline:redfang_fighter", { x: 230.5, y: 64, z: -19.5 });
mate.view = { x: 1, y: 0, z: 0 };
sentry.view = { x: 0, y: 0, z: -1 };
await advance(200);
check(!alice.hasTag("fl_seen_redfang"), "out of sight for 8 seconds, the player is lost again");
// at night, crouched, the same soldier takes much longer
mc.env.light = 0;
mc.env.time = 18000;
alice.isSneaking = true;
sentry.view = { x: 0, y: 0, z: 1 };
for (const e of [mate]) e.remove();
await advance(60);
const nightAware = stealth.awarenessOf(sentry, alice);
check(nightAware > 0 && nightAware < 100 && !alice.hasTag("fl_seen_redfang"), "crouching in the dark slows spotting right down");
check(stealth.stealthText(alice).includes("SUSPICIOUS"), "the status bar says SUSPICIOUS while a soldier is noticing her");
mc.env.light = 15;
mc.env.time = 6000;
alice.isSneaking = false;
// a wall hides her completely
dim.fillBlocks(new mc.BlockVolume({ x: 196, y: 64, z: -10 }, { x: 205, y: 68, z: -10 }), "minecraft:stone");
sentry.view = { x: 0, y: 0, z: -1 };
await advance(200);
sentry.view = { x: 0, y: 0, z: 1 };
const behindWall = stealth.awarenessOf(sentry, alice);
await advance(60);
check(stealth.awarenessOf(sentry, alice) <= behindWall && !alice.hasTag("fl_seen_redfang"), "a soldier cannot see through a wall");
// gunfire is heard: a suppressed shot only close by, a loud one far around
sentry.view = { x: 0, y: 0, z: -1 };
await advance(200);
const looks = sentry.looked ?? 0;
stealth.noise(alice, alice.location, 10);
check(stealth.awarenessOf(sentry, alice) < 30, "a suppressed shot is not heard 20 blocks away");
stealth.noise(alice, alice.location, 56);
check(stealth.awarenessOf(sentry, alice) >= 45 && (sentry.looked ?? 0) > looks, "a loud shot is heard and the soldier turns to look");
dim.fillBlocks(new mc.BlockVolume({ x: 196, y: 64, z: -10 }, { x: 205, y: 68, z: -10 }), "minecraft:air");
sentry.remove();
await advance(200);
// a silent takedown from behind with the knife
const knife = new ItemStack("frontline:combat_knife", 1);
alice.inventory.slots[alice.selectedSlotIndex] = knife;
alice.isSneaking = true; // creeping up: walking up behind him, he would hear her
const guard = dim.spawnEntity("frontline:redfang_fighter", { x: 200.5, y: 64, z: -1.0 });
guard.view = { x: 0, y: 0, z: -1 }; // facing away from her
await advance(1);
const cashK = econ.money(alice);
check(stealth.canTakeDown(guard, alice), "an unaware soldier with his back turned can be taken down");
world.afterEvents.entityHitEntity.fire({ damagingEntity: alice, hitEntity: guard });
await advance(2);
check(!guard.isValid && econ.money(alice) >= cashK + 100, "the knife from behind kills him silently, with a takedown bonus");
const wary = dim.spawnEntity("frontline:redfang_fighter", { x: 200.5, y: 64, z: -1.0 });
wary.view = { x: 0, y: 0, z: 1 }; // facing her
await advance(1);
check(!stealth.canTakeDown(wary, alice), "a soldier facing you cannot be taken down");
alice.isSneaking = false;
world.afterEvents.entityHitEntity.fire({ damagingEntity: alice, hitEntity: wary });
await advance(2);
check(alice.hasTag("fl_seen_redfang"), "a failed knife attack gives you away");
wary.remove();
alice.inventory.slots[alice.selectedSlotIndex] = undefined;
// with stealth off, soldiers see everyone at once
core.updateSettings({ stealth: false });
await advance(8);
check(alice.hasTag("fl_seen_redfang"), "with stealth off, every enemy player is fair game");
core.updateSettings({ stealth: true });

// ---- combat tactics: pinned down by near misses, falling back, grenades
const pinned = dim.spawnEntity("frontline:redfang_fighter", { x: 200.5, y: 64, z: 15.5 });
pinned.view = { x: 0, y: 0, z: -1 };
await advance(1);
const eyeA = alice.getHeadLocation();
const past = { x: 1.6, y: 0, z: 15 };
const pl = Math.hypot(past.x, past.y, past.z);
for (let i = 0; i < 4; i++) {
  ballistics.launch(alice, eyeA, { x: past.x / pl, y: 0, z: past.z / pl }, { speed: 45, drag: 0.001, damage: 8, headshot: 2, weapon: "test" });
  await advance(1);
}
check(tactics.suppressionOf(pinned) >= 50 && pinned.effects.has("slowness"), "bullets cracking past a soldier pin him down (slower)");
check(stealth.awarenessOf(pinned, alice) >= 80, "a near miss puts the soldier on alert");
const wild = dim.spawnEntity("frontline:bullet", { x: 200.5, y: 65.5, z: 14.5 });
wild.projectile.owner = pinned;
wild.vel = { x: 0, y: 0, z: -4 };
await advance(3);
check(!wild.isValid || Math.abs(wild.vel.x) + Math.abs(wild.vel.y) > 0.001, "a pinned-down soldier's shots go wild or never leave cover");
pinned.health.currentValue = 8;
await advance(22);
check(pinned.events.includes("frontline:retreat") && pinned.effects.has("regeneration"), "a badly hurt soldier falls back and patches himself up");
await advance(170);
check(pinned.events.includes("frontline:regroup"), "and returns to the fight a while later");
pinned.remove();
Object.assign(tactics.GRENADIERS, GRENADIERS);
const thrower = dim.spawnEntity("frontline:redfang_fighter", { x: 200.5, y: 64, z: 16.5 });
dim.fillBlocks(new mc.BlockVolume({ x: 196, y: 64, z: 8 }, { x: 205, y: 68, z: 8 }), "minecraft:stone");
stealth.reveal(alice, "redfang", 400);
/** @type {any[]} */
const thrown = [];
world.afterEvents.entitySpawn.subscribe(({ entity }) => { if (entity.typeId === "frontline:frag_grenade") thrown.push(entity); });
await advance(240);
const nade = thrown.find((e) => e.projectile?.owner === thrower);
check(nade && nade.projectile.shot && nade.projectile.shot.z < 0, "a soldier lobs a grenade at a known enemy hiding behind cover");
dim.fillBlocks(new mc.BlockVolume({ x: 196, y: 64, z: 8 }, { x: 205, y: 68, z: 8 }), "minecraft:air");
thrower.remove();
for (const k of Object.keys(tactics.GRENADIERS)) delete tactics.GRENADIERS[k];
await advance(80);
alice.location = { x: 0.5, y: 64, z: 0.5 };

// ---- an AI crew fights on its own; a medic patches up the wounded
const aiTank = dim.spawnEntity("frontline:tank", { x: 60.5, y: 64, z: 0.5 });
await advance(2);
aiTank.removeTag("fl_team_nato");
vehicles.paint(aiTank, "redfang");
aiTank.rotation = { x: 0, y: 0 };
vehicles.crewWithAI(aiTank);
const shellsBefore = entities.filter((e) => e.typeId === "frontline:tank_shell").length;
const prey = dim.spawnEntity("frontline:nato_rifleman", { x: 60.5, y: 64, z: 24.5 });
mc.sounds.length = 0;
await advance(60);
check(aiTank.events.includes("frontline:ai_crew_redfang"), "an AI crew drives its tank on the flags its side does not hold");
check(entities.filter((e) => e.typeId === "frontline:tank_shell").length > shellsBefore || mc.sounds.some((x) => x.s === "frontline.tank_fire"),
  "its turret finds an enemy and fires on its own");
const hijacker = makePlayer("Hal");
hijacker.addTag("fl_team_nato");
aiTank.riders = [hijacker];
hijacker.ridingOn = aiTank;
await advance(2);
check(aiTank.riders.length === 0, "an enemy player cannot climb into an AI-crewed vehicle");
const friend = makePlayer("Fay");
friend.addTag("fl_team_redfang");
aiTank.riders = [friend];
friend.ridingOn = aiTank;
await advance(2);
check(!vehicles.hasAICrew(aiTank) && aiTank.events.includes("frontline:ai_crew_off"), "a player of its side takes over from the AI crew");
aiTank.riders = [];
friend.ridingOn = undefined;
for (const e of [aiTank, prey, hijacker, friend]) e.remove();
const medic = dim.spawnEntity("frontline:nato_medic", { x: 50.5, y: 64, z: 0.5 });
const wounded = dim.spawnEntity("frontline:nato_rifleman", { x: 52.5, y: 64, z: 0.5 });
wounded.health.currentValue = 10;
await advance(42);
check(wounded.health.currentValue > 10, "a combat medic patches up a wounded soldier of his side");
medic.remove();
wounded.remove();

// ---- money: funding on a timer, bounties for kills, the Armory
const shop = await load("shop.js");
check(econ.money(alice) >= 1000, "players start with money");
const cash0 = econ.money(alice);
const victim = dim.spawnEntity("frontline:redfang_fighter", { x: 5.5, y: 64, z: 5.5 });
await advance(2);
kill(victim, alice);
check(econ.money(alice) === cash0 + 150, "killing a Red Fang soldier pays a $150 bounty");
await advance(3);
check(entities.some((e) => e.typeId === "frontline:corpse"), "the fallen soldier's body falls in its place (a corpse with a death animation)");
const corpse = entities.find((e) => e.typeId === "frontline:corpse");
check(corpse.props.has("frontline:skin") && corpse.props.has("frontline:fall"), "the body wears the soldier's uniform and falls forward or backward");
const drops = entities.filter((e) => e.typeId === "minecraft:item" && e.stack).map((e) => e.stack);
check(drops.some((st) => st.typeId === "frontline:ak47"), "a soldier killed by a player drops the gun it carried");
check(drops.some((st) => st.typeId === "frontline:ammo_762x39" && st.amount > 0), "and ammunition for it");
await advance(1200 * 2 + 40);
check(econ.money(alice) === cash0 + 150 + econ.SALARY, "funding arrives every two minutes");
const before = econ.money(alice);
const m4count = core.countItem(alice, "frontline:m4a1");
check(shop.buy(alice, { item: "frontline:m4a1", name: "Colt M4A1", count: 1, price: 1600 }) === (before >= 1600), "the Armory sells guns when you can afford them");
if (before >= 1600) check(core.countItem(alice, "frontline:m4a1") === m4count + 1 && econ.money(alice) === before - 1600, "buying takes the money and gives the gun");
econ.addMoney(alice, -econ.money(alice));
check(!shop.buy(alice, { item: "frontline:tank_kit", name: "Tank", count: 1, price: 5000 }), "you cannot buy what you cannot afford");
// vanilla mobs are cleared away
const zombie = dim.spawnEntity("minecraft:zombie", { x: 3, y: 64, z: 3 });
await advance(2);
check(!zombie.isValid, "vanilla mobs are removed");

// ---- realism: attachments change recoil and spread, real dispersion and drag, the grenade launcher, AI bullets
for (const e of [...entities]) if (/nato_|redfang_/.test(e.typeId)) e.remove();
alice.location = { x: 300.5, y: 64, z: 0.5 };
alice.ridingOn = undefined;
const bare = new ItemStack("frontline:m4a1", 1);
const gripped = new ItemStack("frontline:m4a1", 1);
att.fit(gripped, "underbarrel", "frontline:vertical_grip");
att.fit(gripped, "muzzle", "frontline:muzzle_brake");
const sBare = weapons.gunStats("frontline:m4a1", att.modifiers(bare));
const sGrip = weapons.gunStats("frontline:m4a1", att.modifiers(gripped));
check(sGrip.vrec < sBare.vrec * 0.6, "a vertical grip and a muzzle brake cut the vertical recoil (the Gunsmith's figures)");
check(gripped.lore?.some((l) => l.includes("Vertical Grip")), "the gun's tooltip lists what is fitted to it");
/** Fires `n` single shots with an item and returns how far the view climbed. @param {any} item @param {number} n */
async function climbOf(item, n) {
  alice.inventory.slots[0] = item;
  alice.selectedSlotIndex = 0;
  alice.setDynamicProperty("fl:mode:frontline:m4a1", "semi");
  weapons.setMag(alice, "frontline:m4a1", 30);
  await advance(30);
  alice.rotation = { x: 0, y: 0 };
  let total = 0;
  for (let i = 0; i < n; i++) {
    const before = alice.rotation.x;
    shoot(item);
    await advance(1);
    total += before - alice.rotation.x;
    await advance(4);
  }
  return total;
}
const climbBare = await climbOf(bare, 8);
const climbGrip = await climbOf(gripped, 8);
check(climbGrip < climbBare * 0.75, "in play, the grip and brake make the gun kick noticeably less");
// aimed fire is tight and crouching tightens it; hip fire is wide; a laser tightens hip fire
const g416 = weapons.GUNS["frontline:m4a1"];
const stM = { bloom: 0 };
alice.isSneaking = false;
const hipBare = weapons.spreadOf(alice, g416, att.modifiers(bare), stM);
const lasered = new ItemStack("frontline:m4a1", 1);
att.fit(lasered, "side", "frontline:laser_sight");
check(weapons.spreadOf(alice, g416, att.modifiers(lasered), stM) < hipBare * 0.7, "a laser sight tightens hip fire");
weapons.setAds(alice, true);
const aimStand = weapons.spreadOf(alice, g416, att.modifiers(bare), stM);
alice.isSneaking = true;
const aimCrouch = weapons.spreadOf(alice, g416, att.modifiers(bare), stM);
alice.isSneaking = false;
weapons.setAds(alice, false);
check(aimStand < 0.4 && aimCrouch < aimStand && hipBare > 2, "aimed fire groups tightly (tighter crouched); hip fire is wide");
// shots group like real ones: most close to the aim point
let inner = 0;
for (let i = 0; i < 400; i++) {
  const d = weapons.scatter({ x: 0, y: 0, z: 1 }, 2);
  const deg = (Math.acos(Math.min(1, d.z)) * 180) / Math.PI;
  if (deg < 1) inner++;
}
check(inner > 140, "shots scatter in a bell curve, most near the aim point");
// drag rises through the sound barrier; a bullet's flight
check(ballistics.dragFactor(1.1) > ballistics.dragFactor(2.5) * 1.4 && ballistics.dragFactor(0.6) < ballistics.dragFactor(1.0),
  "air drag climbs steeply through the sound barrier");
const fl = ballistics.flight(910 / 20, 0.0012, 200);
check(fl.seconds > 0.2 && fl.seconds < 0.4 && fl.drop > 0.2 && fl.drop < 0.7, "a 5.56 bullet takes about a quarter second to 200 m and falls a few dozen cm");
// a game that will not turn the view: recoil moves the shots instead
const stubborn = makePlayer("Stu");
stubborn.addTag("fl_team_nato");
stubborn.location = { x: 310.5, y: 64, z: 0.5 };
stubborn.setRotation = () => {};
const m4s = new ItemStack("frontline:m4a1", 1);
stubborn.inventory.slots[0] = m4s;
stubborn.inventory.slots[1] = new ItemStack("frontline:ammo_556", 60);
stubborn.setDynamicProperty("fl:mode:frontline:m4a1", "semi");
await advance(30);
weapons.setAds(stubborn, true); // aimed, so the group is tight and the climb shows
const shotsUp = [];
for (let i = 0; i < 7; i++) {
  world.afterEvents.playerSwingStart.fire({ player: stubborn, heldItemStack: m4s, swingSource: "Attack" });
  await advance(1);
  const snap = ballistics.snapshot();
  if (snap.length) shotsUp.push(snap[snap.length - 1].vel.y);
  await advance(3);
}
check(shotsUp.length >= 5 && shotsUp[shotsUp.length - 1] > shotsUp[0] + 0.5, "if the view cannot be kicked, the shots themselves climb with recoil");
stubborn.remove();
// the underbarrel grenade launcher: the GL fire mode, loading, an arcing 40 mm round that arms after ~20 m
const ugl = new ItemStack("frontline:m4a1", 1);
att.fit(ugl, "underbarrel", "frontline:ugl_40mm");
alice.inventory.slots[0] = ugl;
alice.inventory.slots[5] = new ItemStack("frontline:ammo_40mm", 4);
alice.selectedSlotIndex = 0;
alice.setDynamicProperty("fl:mode:frontline:m4a1", "semi");
await advance(30);
alice.isSneaking = true;
rightClick(ugl);
alice.isSneaking = false;
await advance(10);
check(weapons.fireMode(alice, "frontline:m4a1") === "gl", "with a grenade launcher fitted, shift + right click reaches the GL fire mode");
shoot(ugl);
await advance(60);
check(weapons.uglLoaded(alice, "frontline:m4a1") && core.countItem(alice, "frontline:ammo_40mm") === 3, "left click loads a 40 mm grenade from your pouch");
alice.rotation = { x: -10, y: 0 };
alice.view = { x: 0, y: Math.sin(10 * Math.PI / 180), z: Math.cos(10 * Math.PI / 180) };
const gls = [];
world.afterEvents.entitySpawn.subscribe(({ entity }) => { if (entity.typeId === "frontline:grenade_40mm") gls.push(entity); });
shoot(ugl);
await advance(2);
check(gls.length === 1 && gls[0].projectile.owner === alice && gls[0].projectile.shot.y > 0, "and fires it in an arc");
check(weapons.grenadeRange(-10) > 40 && weapons.grenadeRange(-10) < weapons.grenadeRange(-30), "the status bar's range follows the launch angle");
const boomsGL = explosions.length;
world.afterEvents.projectileHitBlock.fire({ projectile: gls[0], dimension: dim, location: { x: 300.5, y: 64, z: 6 }, source: alice });
await advance(2);
check(explosions.length === boomsGL, "a 40 mm grenade that hits within its arming distance does not go off");
const armed = dim.spawnEntity("frontline:grenade_40mm", { x: 300.5, y: 65, z: 30 });
armed.projectile.owner = alice;
await advance(10);
world.afterEvents.projectileHitBlock.fire({ projectile: armed, dimension: dim, location: { x: 300.5, y: 64, z: 40 }, source: alice });
await advance(2);
check(explosions.length === boomsGL + 1, "past it, the grenade explodes");
// a PG-7V's motor speeds it up after launch
const pg = dim.spawnEntity("frontline:rocket", { x: 300.5, y: 66, z: 0.5 });
pg.vel = { x: 0, y: 0, z: 5.75 };
pg.addTag("fl_motor");
await advance(12);
check(pg.vel.z > 9, "an RPG-7 rocket's motor lights a few metres out and speeds it up");
pg.remove();
// AI soldiers' shots fly as simulated bullets, with their guns' real velocity and drop
const rif = dim.spawnEntity("frontline:redfang_fighter", { x: 320.5, y: 64, z: 0.5 });
await advance(1);
const flyingBefore = ballistics.inFlight();
const botRound = dim.spawnEntity("frontline:bullet", { x: 320.5, y: 65.6, z: 1.5 });
botRound.projectile.owner = rif;
botRound.vel = { x: 0, y: 0, z: 4.5 };
await advance(1);
check(!botRound.isValid && ballistics.inFlight() > flyingBefore, "a soldier's shot becomes a simulated bullet");
const flown = ballistics.snapshot().at(-1);
check(flown && Math.abs(Math.hypot(flown.vel.x, flown.vel.y, flown.vel.z) - 715 / 20) < 3, "flying at his AK's real muzzle velocity");
rif.remove();
alice.location = { x: 0.5, y: 64, z: 0.5 };
alice.rotation = { x: 0, y: 0 };
alice.view = { x: 0, y: 0, z: 1 };

// ---- every round counts: rapid fire is not soaked up by the target's hurt cooldown; friends are spared
for (const e of [...entities]) if (/nato_|redfang_/.test(e.typeId)) e.remove();
alice.location = { x: 400.5, y: 64, z: 0.5 };
alice.rotation = { x: 0, y: 0 };
alice.view = { x: 0, y: -0.07 / Math.hypot(0.07, 1), z: 1 / Math.hypot(0.07, 1) };
const burstGun = new ItemStack("frontline:m4a1", 1);
alice.inventory.slots[0] = burstGun;
alice.inventory.slots[1] = new ItemStack("frontline:ammo_556", 60);
alice.selectedSlotIndex = 0;
alice.setDynamicProperty("fl:mode:frontline:m4a1", "auto");
weapons.setMag(alice, "frontline:m4a1", 30);
const tough = dim.spawnEntity("frontline:redfang_fighter", { x: 400.5, y: 64, z: 8.5 });
tough.health = { ...tough.health, currentValue: 500, effectiveMax: 500 };
tough.view = { x: 0, y: 0, z: 1 };
await advance(30);
const toughBefore = tough.health.currentValue;
for (let i = 0; i < 8; i++) {
  shoot(burstGun);
  await advance(1);
}
await advance(4);
const shotsFired = 30 - weapons.magOf(alice, "frontline:m4a1");
const lost = toughBefore - tough.health.currentValue;
check(shotsFired >= 6 && lost > weapons.GUNS["frontline:m4a1"].damage * 0.8 * (shotsFired - 2),
  "a burst of automatic fire into one soldier counts every round, not one per half second");
tough.remove();
const ally = dim.spawnEntity("frontline:nato_rifleman", { x: 400.5, y: 64, z: 8.5 });
await advance(20);
const allyBefore = ally.health.currentValue;
alice.setDynamicProperty("fl:mode:frontline:m4a1", "semi");
shoot(burstGun);
await advance(3);
check(ally.health.currentValue === allyBefore && alice.bar.includes("Friendly"), "shooting a soldier of your own side does nothing and says so");
ally.remove();
alice.location = { x: 0.5, y: 64, z: 0.5 };
alice.view = { x: 0, y: 0, z: 1 };

// ---- the gun in hand holds the arm's attack swing at rest; each player's own sight alignment
alice.inventory.slots[0] = new ItemStack("frontline:m4a1", 1);
alice.selectedSlotIndex = 0;
await advance(110);
check(alice.props.get("frontline:armed") === 1, "with a gun in hand the player is marked armed (no attack swing when firing)");
alice.inventory.slots[0] = undefined;
await advance(110);
check(alice.props.get("frontline:armed") === 0, "and unmarked with an empty hand, so the swing comes back");
weapons.setSightOffset(alice, [6, -3, 50]);
check(alice.props.get("frontline:cal_x") === 6 && alice.props.get("frontline:cal_y") === -3 && alice.props.get("frontline:cal_z") === 40,
  "a player's sight alignment is saved and applied (and kept within range)");
check(JSON.stringify(weapons.sightOffset(alice)) === "[6,-3,40]", "and read back");
weapons.setSightOffset(alice, [0, 0, 0]);

// ---- patrols
const n = patrols.sendPatrol(alice);
check(n >= 2, "a patrol of two or more soldiers is sent");
check(alice.messages.some((m) => m.includes("patrol")), "the radio reports the patrol");

console.log(`sim: ${passed} checks passed`);
process.exit(0);
