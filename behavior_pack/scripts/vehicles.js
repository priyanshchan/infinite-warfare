// Vehicles: light vehicles (the NATO HMMWV with its M2 .50 cal, the Red Fang technical with its PKM), main battle
// tanks (M1A2 Abrams, T-72B) and 8x8 APCs (30 mm autocannon; a mobile spawn point for their side).
//
// Every seat has a job: the driver drives; the gunner works the turret or the mounted gun (with nobody in the
// gunner's seat, the driver does it). Turrets traverse and elevate at their own speed towards where the gunner
// looks, and the guns fire where the barrel points. Hotbar slots 1-3 pick the weapon (tank: APFSDS, HE, coax;
// APC: 30 mm HE, 30 mm AP, coax), left click fires, right click with any item fires the smoke launchers. Ammunition
// is limited (an Ammo Box rearms nearby vehicles), the cannon reloads, machine guns heat up. Damaged vehicles smoke,
// badly damaged ones catch fire and burn down until repaired, and a destroyed one leaves a burning wreck.
import { EntityDamageCause, system, world } from "@minecraft/server";
import {
  add, cue, distance, enemyOf, id, isCreative, isSoldier, isVehicle, normalize, notify, NS, onUse, particle, particleWith, players,
  ready, safe, scale, shake, smokeClouds, sound, spread, teamOf, tell,
} from "./core.js";
import { explode, splash } from "./explosives.js";
import * as ballistics from "./ballistics.js";
import { clearSight, hunted, noise, smokeBetween } from "./stealth.js";
import { VEHICLE_MODELS } from "./vehicledata.js";

/** @typedef {"jeep" | "tank" | "apc"} Kind */
/** @typedef {"nato" | "redfang"} Side */
/** @typedef {[number, number, number]} P3 */

/**
 * A weapon on a vehicle.
 * @typedef {object} Weapon
 * @property {string} name
 * @property {string} ammo        its key in the vehicle's ammunition
 * @property {number} [rpm]       automatic fire (held trigger)
 * @property {boolean} [shell]    one round per click, then a reload
 * @property {string} [projectile] fired as this projectile entity (HE shells), else a simulated bullet
 * @property {number} [power]     projectile speed, blocks a tick
 * @property {number} [speed]     muzzle velocity, m/s
 * @property {number} [drag]
 * @property {number} [damage]
 * @property {number} [headshot]
 * @property {{light: number, apc: number, tank: number}} [vs]  damage to vehicles by armour class
 * @property {number} spread      degrees
 * @property {number} [heat]      heat a round (machine guns)
 * @property {string} sound
 * @property {number} noise       blocks it is heard over
 * @property {string} [casing]
 * @property {boolean} [coax]     fired from the coaxial mount
 * @property {"ap" | "he30" | "ap30"} [impact]
 */

/** @type {Record<string, Weapon>} */
export const WEAPONS = {
  m2: { name: "M2 .50 cal", ammo: "m2", rpm: 550, speed: 890, drag: 0.0006, damage: 17, headshot: 1.6, vs: { light: 6, apc: 2, tank: 0.3 },
    spread: 0.8, heat: 1.4, sound: "fire_barrett", noise: 96, casing: "big" },
  pkm: { name: "PKM", ammo: "pkm", rpm: 650, speed: 825, drag: 0.0008, damage: 7.5, headshot: 1.8, vs: { light: 2, apc: 0.5, tank: 0 },
    spread: 1.1, heat: 1.8, sound: "fire_pkm", noise: 64, casing: "steel" },
  coax_nato: { name: "M240 coax", ammo: "coax", rpm: 650, speed: 853, drag: 0.0008, damage: 7.5, headshot: 1.8, vs: { light: 1.5, apc: 0.4, tank: 0 },
    spread: 0.6, heat: 1.0, sound: "fire_m249", noise: 64, coax: true },
  coax_redfang: { name: "PKT coax", ammo: "coax", rpm: 700, speed: 855, drag: 0.0008, damage: 7.5, headshot: 1.8, vs: { light: 1.5, apc: 0.4, tank: 0 },
    spread: 0.6, heat: 1.0, sound: "fire_pkm", noise: 64, coax: true },
  apfsds: { name: "APFSDS", ammo: "ap", shell: true, speed: 1650, drag: 0.0001, damage: 220, headshot: 1, vs: { light: 400, apc: 320, tank: 140 },
    spread: 0.08, sound: "tank_fire", noise: 140, impact: "ap" },
  he: { name: "HE-FRAG", ammo: "he", shell: true, projectile: "tank_shell", power: 14, spread: 0.2, sound: "tank_fire", noise: 140 },
  ac_he: { name: "30mm HE", ammo: "ac_he", rpm: 200, speed: 970, drag: 0.0005, damage: 14, headshot: 1, vs: { light: 16, apc: 6, tank: 1 },
    spread: 0.35, sound: "autocannon", noise: 110, casing: "big", impact: "he30" },
  ac_ap: { name: "30mm AP", ammo: "ac_ap", rpm: 200, speed: 1100, drag: 0.0003, damage: 20, headshot: 1, vs: { light: 30, apc: 14, tank: 3 },
    spread: 0.3, sound: "autocannon", noise: 110, casing: "big", impact: "ap30" },
};

/**
 * @typedef {object} KindSpec
 * @property {"light" | "apc" | "tank"} armor
 * @property {string[]} roles      seat jobs, in seat order
 * @property {number} gunner       the gunner's seat
 * @property {number} traverse     turret / mount traverse, degrees a second
 * @property {number} elevate      elevation speed, degrees a second
 * @property {[number, number]} pitch  the gun's pitch limits (view pitch: negative is up)
 * @property {string} yawProp      the entity properties the model's gun bones follow
 * @property {string} pitchProp
 * @property {number} smoke        smoke launcher salvos
 * @property {Record<string, number>} capacity  rounds carried
 * @property {Record<Side, {name: string, weapons: string[], reload?: number}>} sides
 */

/** @type {Record<Kind, KindSpec>} */
export const KINDS = {
  jeep: {
    armor: "light", roles: ["Driver", "Passenger", "Gunner", "Passenger"], gunner: 2, traverse: 300, elevate: 90, pitch: [-40, 20],
    yawProp: "mg_yaw", pitchProp: "mg_pitch", smoke: 0, capacity: { m2: 400, pkm: 500 },
    sides: { nato: { name: "M1151 HMMWV", weapons: ["m2"] }, redfang: { name: "Technical", weapons: ["pkm"] } },
  },
  tank: {
    armor: "tank", roles: ["Driver", "Gunner"], gunner: 1, traverse: 40, elevate: 12, pitch: [-20, 9],
    yawProp: "turret", pitchProp: "pitch", smoke: 2, capacity: { ap: 22, he: 14, coax: 1500 },
    sides: {
      nato: { name: "M1A2 Abrams", weapons: ["apfsds", "he", "coax_nato"], reload: 120 },
      redfang: { name: "T-72B", weapons: ["apfsds", "he", "coax_redfang"], reload: 150 },
    },
  },
  apc: {
    armor: "apc", roles: ["Driver", "Gunner", "Passenger", "Passenger", "Passenger", "Passenger"], gunner: 1, traverse: 60, elevate: 30,
    pitch: [-45, 10], yawProp: "turret", pitchProp: "pitch", smoke: 2, capacity: { ac_he: 180, ac_ap: 90, coax: 1500 },
    sides: {
      nato: { name: "Stryker Dragoon", weapons: ["ac_he", "ac_ap", "coax_nato"] },
      redfang: { name: "BTR-82A", weapons: ["ac_he", "ac_ap", "coax_redfang"] },
    },
  },
};

/** Wreck models: kind and side -> the wreck's frontline:kind property. */
const WRECK = { jeep: { nato: 0, redfang: 1 }, tank: { nato: 2, redfang: 3 }, apc: { nato: 4, redfang: 5 } };
/** Seconds a salvo of smoke takes to come back. */
const SMOKE_RELOAD = 45 * 20;

const RAD = Math.PI / 180;

/** @param {import("@minecraft/server").Entity} v @returns {Kind | undefined} */
export function kindOf(v) {
  const k = v.typeId.replace(`${NS}:`, "");
  return k === "jeep" || k === "tank" || k === "apc" ? k : undefined;
}
/** @param {import("@minecraft/server").Entity} v @returns {Side} */
export const sideOf = (v) => (safe(() => v.getProperty(`${NS}:team`)) === 1 ? "redfang" : "nato");
/** @typedef {{pivot: P3, barrel: P3, muzzle: P3, coax?: P3}} GunSpec */
/** @typedef {{seats: P3[], exhaust: P3[], length: number, width: number, height: number, turret?: GunSpec, gun?: GunSpec}} ModelSpec */
/** A vehicle's model data (vehicledata.js). @param {import("@minecraft/server").Entity} v @returns {ModelSpec | undefined} */
const modelOf = (v) => {
  const k = kindOf(v);
  return k ? /** @type {ModelSpec | undefined} */ (/** @type {unknown} */ (VEHICLE_MODELS[k]?.[sideOf(v)])) : undefined;
};
/** The name of a vehicle as its side calls it. @param {import("@minecraft/server").Entity} v */
export function vehicleName(v) {
  const k = kindOf(v);
  return k ? KINDS[k].sides[sideOf(v)].name : "Vehicle";
}
/** @param {import("@minecraft/server").Entity} v */
const weaponsOf = (v) => {
  const k = kindOf(v);
  return k ? KINDS[k].sides[sideOf(v)].weapons : [];
};

/** @param {number} a */
const wrap = (a) => ((((a + 180) % 360) + 360) % 360) - 180;
/** @param {number} v @param {number} lo @param {number} hi */
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));

/** @param {import("@minecraft/server").Entity} vehicle @param {import("./core.js").Team} team */
export function paint(vehicle, team) {
  safe(() => vehicle.triggerEvent(`${NS}:paint_${team}`));
  safe(() => vehicle.addTag(`fl_team_${team}`));
}

/** @param {import("@minecraft/server").Entity} v @returns {import("@minecraft/server").Player[]} */
const ridersOf = (v) => /** @type {any} */ (safe(() => v.getComponent("minecraft:rideable")?.getRiders()) ?? []);

/** The player in the driver's seat, if any. @param {import("@minecraft/server").Entity} vehicle */
export function driverOf(vehicle) {
  return ridersOf(vehicle)[0];
}

/** @param {import("@minecraft/server").Player} player */
export function ridingOn(player) {
  return safe(() => player.getComponent("minecraft:riding")?.entityRidingOn);
}

/** Who works a vehicle's guns: the gunner, or the driver when nobody sits in the gunner's seat. @param {import("@minecraft/server").Entity} v */
export function operatorOf(v) {
  const k = kindOf(v);
  if (!k) return undefined;
  const r = ridersOf(v);
  return r[KINDS[k].gunner] ?? r[0];
}

/** The vehicle whose guns a player works, if any (his left click then fires them, not his own gun).
 * @param {import("@minecraft/server").Player} player */
export function crewWeapon(player) {
  const v = ridingOn(player);
  return v && isVehicle(v) && operatorOf(v) === player ? v : undefined;
}
/** Kept for older callers: the vehicle whose mounted gun a player mans. */
export const mannedGun = crewWeapon;

// ------------------------------------------------------------------ per-vehicle state

/**
 * @typedef {object} VState
 * @property {number} yaw       the turret / mount, degrees off the hull's heading
 * @property {number} pitch     the gun's pitch (view pitch: negative is up)
 * @property {number} until     the trigger is held until this tick
 * @property {number} acc       rounds owed to automatic fire
 * @property {number} heat      0-100
 * @property {boolean} hot      overheated
 * @property {number} loadedAt  the tick the cannon is loaded again
 * @property {Record<string, number>} ammo
 * @property {number} smoke     salvos ready
 * @property {number} smokeAt   the tick the next salvo is back
 * @property {import("@minecraft/server").Vector3 | undefined} last  where it was at the last effects tick
 * @property {number} speed     blocks a tick
 * @property {boolean} burning
 * @property {import("@minecraft/server").Entity | undefined} target  the AI crew's target
 * @property {number} aiWeapon  the weapon the AI crew has picked
 * @property {number} nextBurst the tick the AI crew may open fire again
 */

/** @type {Map<string, VState>} */
const states = new Map();
/** Vehicles in loaded chunks. @type {Map<string, import("@minecraft/server").Entity>} */
const known = new Map();

/** @param {import("@minecraft/server").Entity} v @returns {VState} */
function stateOf(v) {
  let st = states.get(v.id);
  if (st) return st;
  const k = kindOf(v) ?? "jeep";
  const spec = KINDS[k];
  /** @type {Record<string, number>} */
  let ammo = { ...spec.capacity };
  const saved = safe(() => v.getDynamicProperty("fl:ammo"));
  if (typeof saved === "string") {
    try {
      ammo = { ...ammo, ...JSON.parse(saved) };
    } catch {
      // keep full
    }
  }
  st = {
    yaw: Number(safe(() => v.getProperty(`${NS}:${spec.yawProp}`)) ?? 0) || 0,
    pitch: Number(safe(() => v.getProperty(`${NS}:${spec.pitchProp}`)) ?? 0) || 0,
    until: 0, acc: 0, heat: 0, hot: false, loadedAt: 0, ammo, smoke: spec.smoke, smokeAt: 0, last: undefined, speed: 0, burning: false,
    target: undefined, aiWeapon: 0, nextBurst: 0,
  };
  states.set(v.id, st);
  return st;
}

/** @param {import("@minecraft/server").Entity} v @param {VState} st */
function saveAmmo(v, st) {
  safe(() => v.setDynamicProperty("fl:ammo", JSON.stringify(st.ammo)));
}

// ------------------------------------------------------------------ geometry: points on the hull and the guns

/** The hull's left and forward directions for a heading. @param {number} yaw */
function axes(yaw) {
  const r = yaw * RAD;
  return { left: { x: Math.cos(r), y: 0, z: Math.sin(r) }, fwd: { x: -Math.sin(r), y: 0, z: Math.cos(r) } };
}

/** A point given in the vehicle's own frame (x left, y up, z forward, blocks) in the world.
 * @param {import("@minecraft/server").Entity} v @param {P3} p @param {number} [yaw] */
export function hullPoint(v, p, yaw) {
  const a = axes(yaw ?? v.getRotation().y);
  return add(v.location, add(add(scale(a.left, p[0]), { x: 0, y: p[1], z: 0 }), scale(a.fwd, p[2])));
}

/** Where the gun points: a unit vector. @param {import("@minecraft/server").Entity} v @param {VState} st */
export function barrelDirection(v, st) {
  const yaw = (v.getRotation().y + st.yaw) * RAD;
  const pitch = st.pitch * RAD;
  return { x: -Math.sin(yaw) * Math.cos(pitch), y: -Math.sin(pitch), z: Math.cos(yaw) * Math.cos(pitch) };
}

/** A point on the gun (given at rest in the vehicle's frame) where it is now, with the mount turned and the gun
 * elevated. @param {import("@minecraft/server").Entity} v @param {{pivot: P3, barrel: P3}} g @param {P3} p @param {VState} st */
export function gunPoint(v, g, p, st) {
  const pc = Math.cos(st.pitch * RAD);
  const ps = Math.sin(st.pitch * RAD);
  // about the trunnion: a positive pitch takes the muzzle down
  const rx = p[0] - g.barrel[0];
  const ry = p[1] - g.barrel[1];
  const rz = p[2] - g.barrel[2];
  const ey = ry * pc - rz * ps;
  const ez = rz * pc + ry * ps;
  // then about the ring's vertical axis
  const t = /** @type {P3} */ ([g.barrel[0] - g.pivot[0] + rx, g.barrel[1] + ey, g.barrel[2] - g.pivot[2] + ez]);
  const yaw = v.getRotation().y;
  const axis = hullPoint(v, [g.pivot[0], 0, g.pivot[2]], yaw);
  const a = axes(yaw + st.yaw);
  return add(axis, add(add(scale(a.left, t[0]), { x: 0, y: t[1], z: 0 }), scale(a.fwd, t[2])));
}

// ------------------------------------------------------------------ the turret follows the gunner

/** @param {import("@minecraft/server").Entity} v @param {VState} st @param {import("@minecraft/server").Player} op */
function aim(v, st, op) {
  steer(v, st, op.getRotation());
}

/** Turns the turret (or mount) and the gun towards a view direction, at their own speed.
 * @param {import("@minecraft/server").Entity} v @param {VState} st @param {{x: number, y: number}} look */
function steer(v, st, look) {
  const k = kindOf(v);
  if (!k) return;
  const spec = KINDS[k];
  const want = wrap(look.y - v.getRotation().y);
  const step = spec.traverse / 20;
  st.yaw = wrap(st.yaw + clamp(wrap(want - st.yaw), -step, step));
  const wantPitch = clamp(look.x, spec.pitch[0], spec.pitch[1]);
  st.pitch += clamp(wantPitch - st.pitch, -spec.elevate / 20, spec.elevate / 20);
  const yaw = Math.round(st.yaw * 2) / 2;
  const pitch = Math.round(st.pitch * 2) / 2;
  safe(() => {
    if (v.getProperty(`${NS}:${spec.yawProp}`) !== yaw) v.setProperty(`${NS}:${spec.yawProp}`, yaw);
    if (v.getProperty(`${NS}:${spec.pitchProp}`) !== pitch) v.setProperty(`${NS}:${spec.pitchProp}`, pitch);
  });
}

// ------------------------------------------------------------------ firing

/** What a round does where it lands. @type {Record<string, (dim: import("@minecraft/server").Dimension, at: import("@minecraft/server").Vector3, target: import("@minecraft/server").Entity | undefined, owner: import("@minecraft/server").Entity) => void>} */
const IMPACTS = {
  ap: (dim, at) => {
    particle(dim, `${NS}:sparks`, at);
    particle(dim, `${NS}:impact_dust`, at);
    particle(dim, `${NS}:cannon_blast`, at);
    sound(dim, `${NS}.explosion`, at, 0.8, 1.5);
  },
  he30: (dim, at, _t, owner) => {
    splash(dim, at, 2.2, 9, owner);
    particle(dim, `${NS}:sparks`, at);
    particle(dim, `${NS}:impact_dust`, at);
    sound(dim, `${NS}.explosion`, at, 0.45, 1.7);
  },
  ap30: (dim, at) => {
    particle(dim, `${NS}:sparks`, at);
    particle(dim, `${NS}:impact_dust`, at);
  },
};

/** The weapon a gunner has picked: hotbar slot 1, 2, 3 (and beyond: the last); an AI crew's pick.
 * @param {import("@minecraft/server").Entity} v @param {import("@minecraft/server").Entity} op */
function selected(v, op) {
  const list = weaponsOf(v);
  const slot = op.typeId === "minecraft:player" ? safe(() => /** @type {import("@minecraft/server").Player} */ (op).selectedSlotIndex) ?? 0
    : stateOf(v).aiWeapon;
  const i = Math.min(Math.max(0, slot), list.length - 1);
  return { key: list[i], index: i, w: WEAPONS[list[i]] };
}

/** Fires one round of a weapon. `op` is the gunner, or the vehicle itself when its AI crew fires (less accurately).
 * @param {import("@minecraft/server").Entity} v @param {import("@minecraft/server").Entity} op @param {VState} st @param {Weapon} w */
function fireRound(v, op, st, w) {
  const model = modelOf(v);
  const g = model?.turret ?? model?.gun;
  if (!g) return false;
  const pl = op.typeId === "minecraft:player" ? /** @type {import("@minecraft/server").Player} */ (op) : undefined;
  if ((st.ammo[w.ammo] ?? 0) <= 0) {
    if (pl) {
      cue(pl, `${NS}.dry_fire`, 1, 0.7);
      notify(pl, `§cOut of ${w.name} ammunition §7- an Ammo Box rearms vehicles`, 30);
    }
    st.until = 0;
    return false;
  }
  st.ammo[w.ammo]--;
  const dim = v.dimension;
  const muzzle = gunPoint(v, g, w.coax ? (g.coax ?? g.muzzle) : g.muzzle, st);
  const dir = spread(barrelDirection(v, st), w.spread * (pl ? 1 : AI_SPREAD));
  const label = `${vehicleName(v)} ${w.name}`;
  if (w.projectile) {
    const shell = safe(() => dim.spawnEntity(id(w.projectile ?? ""), muzzle));
    const proj = shell ? safe(() => shell.getComponent("minecraft:projectile")) : undefined;
    if (proj) {
      proj.owner = op;
      safe(() => proj.shoot(scale(dir, w.power ?? 4)));
    }
  } else {
    const impact = w.impact ? IMPACTS[w.impact] : undefined;
    ballistics.launch(op, muzzle, dir, {
      speed: (w.speed ?? 800) / 20, drag: w.drag ?? 0.0008, damage: w.damage ?? 7, headshot: w.headshot ?? 1,
      weapon: label, tracer: true, vs: w.vs, explode: impact ? (d, at, t) => impact(d, at, t, op) : undefined,
    });
  }
  if (pl) noise(pl, muzzle, w.noise);
  if (w.shell) {
    particle(dim, `${NS}:cannon_flash`, muzzle);
    particle(dim, `${NS}:cannon_blast`, muzzle);
    sound(dim, `${NS}.${w.sound}`, muzzle, 1.6, 0.9 + Math.random() * 0.1);
    for (const r of ridersOf(v)) shake(r, r === pl ? 0.35 : 0.2, 0.35);
    // the blast kicks up dust round the hull
    for (const side of [-1, 1]) particle(dim, `${NS}:dust`, hullPoint(v, [side * 1.6, 0.2, 2.5]));
  } else {
    particle(dim, `${NS}:muzzle_flash`, muzzle);
    sound(dim, `${NS}.${w.sound}`, muzzle, 1.2, 0.95 + Math.random() * 0.1);
    if (w.casing) {
      const right = normalize({ x: -dir.z, y: 0, z: dir.x });
      particleWith(dim, `${NS}:casing_${w.casing}`, add(muzzle, scale(dir, -1.2)),
        { "variable.eject": normalize(add(right, { x: 0, y: 0.8, z: 0 })), "variable.speed": 3 });
    }
    if (pl) shake(pl, w.ammo === "m2" || w.ammo.startsWith("ac_") ? 0.06 : 0.03, 0.05);
  }
  return true;
}

/** Left click from the gunner. @param {import("@minecraft/server").Entity} v @param {import("@minecraft/server").Player} op */
function trigger(v, op) {
  const st = stateOf(v);
  const { w } = selected(v, op);
  if (!w) return;
  if (w.rpm) {
    if (system.currentTick > st.until) st.acc = 1200 / w.rpm; // a fresh pull of the trigger fires at once
    st.until = system.currentTick + 5;
    return;
  }
  if (!ready(op, "vshell", 6)) return;
  const k = kindOf(v);
  const now = system.currentTick;
  if (now < st.loadedAt) {
    cue(op, `${NS}.dry_fire`, 1, 0.6);
    notify(op, `§6Loading... §f${((st.loadedAt - now) / 20).toFixed(1)}s`, 20);
    return;
  }
  if (fireRound(v, op, st, w)) {
    st.loadedAt = now + (k ? KINDS[k].sides[sideOf(v)].reload ?? 120 : 120);
    saveAmmo(v, st);
    // the loader (or the autoloader) at work
    system.runTimeout(() => sound(v.dimension, `${NS}.bolt_back`, v.location, 1, 0.55), 30);
    system.runTimeout(() => {
      if (!safe(() => v.isValid)) return;
      sound(v.dimension, `${NS}.bolt_close`, v.location, 1.1, 0.5);
      const g = operatorOf(v);
      if (g) cue(g, `${NS}.bolt_close`, 0.8, 0.6);
    }, Math.max(1, st.loadedAt - now - 2));
  }
}

/** Automatic fire while the trigger is held. @param {import("@minecraft/server").Entity} v @param {import("@minecraft/server").Entity} op @param {VState} st */
function autoFire(v, op, st) {
  const { w } = selected(v, op);
  st.heat = Math.max(0, st.heat - 0.6);
  if (st.hot && st.heat < 30) st.hot = false;
  if (!w || !w.rpm || system.currentTick > st.until || st.hot) {
    st.acc = 0;
    return;
  }
  st.acc += 1;
  const interval = 1200 / w.rpm;
  let fired = false;
  while (st.acc >= interval && !st.hot) {
    st.acc -= interval;
    if (!fireRound(v, op, st, w)) break;
    fired = true;
    st.heat += w.heat ?? 0;
    if (st.heat >= 100) {
      st.hot = true;
      if (op.typeId === "minecraft:player") {
        cue(/** @type {import("@minecraft/server").Player} */ (op), `${NS}.dry_fire`, 1, 0.7);
        notify(/** @type {import("@minecraft/server").Player} */ (op), "§cGun overheated §7- let it cool", 40);
      }
    }
  }
  if (fired) saveAmmo(v, st);
}

/** Right click from the gunner: the smoke launchers. @param {import("@minecraft/server").Entity} v @param {import("@minecraft/server").Player} op */
function popSmoke(v, op) {
  const st = stateOf(v);
  const k = kindOf(v);
  if (!k || KINDS[k].smoke <= 0 || !ready(op, "vsmoke", 10)) return;
  if (st.smoke <= 0) {
    cue(op, `${NS}.dry_fire`, 1, 0.8);
    notify(op, `§7Smoke launchers reloading §f${Math.ceil((st.smokeAt - system.currentTick) / 20)}s`, 30);
    return;
  }
  st.smoke--;
  if (st.smoke < KINDS[k].smoke && st.smokeAt <= system.currentTick) st.smokeAt = system.currentTick + SMOKE_RELOAD;
  const dim = v.dimension;
  const heading = v.getRotation().y + st.yaw;
  for (const off of [-50, -18, 18, 50]) {
    const a = axes(heading + off);
    const at = add(v.location, add(scale(a.fwd, 7 + Math.random() * 2), { x: 0, y: 1.2, z: 0 }));
    smokeClouds.push({ dim, at, until: system.currentTick + 20 * 20 });
    particle(dim, `${NS}:smoke_screen`, at);
  }
  sound(dim, `${NS}.grenade_pin`, v.location, 1.2, 0.6);
  sound(dim, "random.fizz", v.location, 1, 0.5);
  notify(op, `§7Smoke out §8(${st.smoke} left)`, 30);
}

// ------------------------------------------------------------------ engine, dust, damage, wrecks

/** @param {import("@minecraft/server").Entity} v @param {VState} st @param {number} tick */
function effects(v, st, tick) {
  const dim = v.dimension;
  const model = modelOf(v);
  const k = kindOf(v);
  const loc = v.location;
  st.speed = st.last ? Math.hypot(loc.x - st.last.x, loc.z - st.last.z) / 4 : 0;
  st.last = { ...loc };
  const driver = driverOf(v);
  const yaw = v.getRotation().y;
  if (driver) {
    for (const p of model?.exhaust ?? []) particle(dim, `${NS}:exhaust`, hullPoint(v, p, yaw));
    if (tick % 16 === 0) {
      const base = k === "tank" ? 0.55 : k === "apc" ? 0.7 : 0.85;
      sound(dim, `${NS}.engine`, loc, k === "jeep" ? 0.6 : 0.9, base + Math.min(0.5, st.speed * 1.6));
    }
    if (st.speed > 0.08) {
      const half = (model?.width ?? 2) / 2;
      const back = -(model?.length ?? 4) / 2;
      for (const side of [-1, 1]) particle(dim, `${NS}:dust`, hullPoint(v, [side * half, 0.15, back], yaw));
    }
  }
  const hp = safe(() => v.getComponent("minecraft:health"));
  if (!hp) return;
  const ratio = hp.currentValue / Math.max(1, hp.effectiveMax);
  const engine = hullPoint(v, model?.exhaust?.[0] ?? [0, 1.4, -1.5], yaw);
  if (ratio < 0.5) particle(dim, `${NS}:damage_smoke`, engine);
  const wasBurning = st.burning;
  st.burning = ratio < 0.25;
  if (st.burning) {
    particle(dim, `${NS}:damage_fire`, engine);
    if (tick % 32 === 0) safe(() => v.applyDamage(2, { cause: EntityDamageCause.override }));
    if (!wasBurning) for (const r of ridersOf(v)) notify(r, "§c§lENGINE FIRE §r§7- bail out, or repair it", 60);
  }
}

/** Burning wrecks: id -> the entity and the tick it stops burning. @type {Map<string, {e: import("@minecraft/server").Entity, fire: number, smoke: number}>} */
const wrecks = new Map();

/** A destroyed vehicle: a fireball, ammunition cooking off and a burning wreck in its place.
 * @param {import("@minecraft/server").Entity} v @param {import("@minecraft/server").Entity | undefined} killer */
function destroyed(v, killer) {
  const k = kindOf(v);
  const at = safe(() => v.location);
  const dim = safe(() => v.dimension);
  if (!k || !at || !dim) return;
  const side = sideOf(v);
  const st = states.get(v.id);
  const yaw = safe(() => v.getRotation().y) ?? 0;
  states.delete(v.id);
  known.delete(v.id);
  const src = killer?.typeId === "minecraft:player" ? killer : undefined;
  explode(dim, add(at, { x: 0, y: 1, z: 0 }), k === "tank" ? 4.5 : k === "apc" ? 4 : 3, src);
  if (k !== "jeep") {
    for (const [t, r] of [[12, 2.5], [27, 3]]) system.runTimeout(() => explode(dim, add(at, { x: Math.random() - 0.5, y: 1.5, z: Math.random() - 0.5 }), r), t);
  }
  const wreck = safe(() => dim.spawnEntity(id("wreck"), at));
  if (!wreck) return;
  safe(() => {
    wreck.setRotation({ x: 0, y: yaw });
    wreck.setProperty(`${NS}:kind`, WRECK[k][side]);
    wreck.setProperty(`${NS}:turret`, Math.round((st?.yaw ?? 0) + (Math.random() - 0.5) * 30));
    wreck.setProperty(`${NS}:pitch`, k === "jeep" ? 0 : 6);
  });
  const now = system.currentTick;
  wrecks.set(wreck.id, { e: wreck, fire: now + 30 * 20, smoke: now + 120 * 20 });
}

function wreckTick() {
  const now = system.currentTick;
  for (const [wid, w] of wrecks) {
    if (!safe(() => w.e.isValid) || now > w.smoke) {
      wrecks.delete(wid);
      continue;
    }
    const at = add(w.e.location, { x: 0, y: 1.2, z: 0 });
    if (now < w.fire) {
      particle(w.e.dimension, `${NS}:damage_fire`, at);
      particle(w.e.dimension, `${NS}:wreck_fire`, at);
      if (now % 40 === 0) sound(w.e.dimension, `${NS}.fire_burn`, at, 0.8, 0.9);
    } else particle(w.e.dimension, `${NS}:damage_smoke`, at);
  }
}

// ------------------------------------------------------------------ rearming, boarding, the status bar

/** An Ammo Box used near vehicles tops their ammunition up by a quarter. Returns how many it rearmed.
 * @param {import("@minecraft/server").Player} player @param {number} radius */
export function rearmNear(player, radius) {
  let n = 0;
  for (const v of safe(() => player.dimension.getEntities({ location: player.location, maxDistance: radius + 3, families: ["frontline_vehicle"] })) ?? []) {
    const k = kindOf(v);
    if (!k || (teamOf(v) && teamOf(v) !== teamOf(player))) continue;
    const st = stateOf(v);
    let topped = false;
    for (const [key, cap] of Object.entries(KINDS[k].capacity)) {
      const have = st.ammo[key] ?? 0;
      if (have < cap) {
        st.ammo[key] = Math.min(cap, have + Math.ceil(cap / 4));
        topped = true;
      }
    }
    if (topped) {
      saveAmmo(v, st);
      n++;
    }
  }
  return n;
}

/** APCs of a side with a seat free: mobile spawn points. @param {import("./core.js").Team} team @param {string} dimId */
export function spawnVehicles(team, dimId) {
  return [...known.values()].filter((v) => safe(() => v.isValid && v.dimension.id === dimId) && kindOf(v) === "apc"
    && teamOf(v) === team && ridersOf(v).length < KINDS.apc.roles.length);
}

/** Puts a player into a vehicle's next free seat. @param {import("@minecraft/server").Player} player @param {import("@minecraft/server").Entity} v */
export function board(player, v) {
  safe(() => player.teleport(add(v.location, { x: 0, y: 1, z: 0 }), { dimension: v.dimension }));
  return safe(() => v.getComponent("minecraft:rideable")?.addRider(player)) ?? false;
}

/** The status lines shown while in a vehicle. @param {import("@minecraft/server").Player} player */
export function vehicleText(player) {
  const v = ridingOn(player);
  const k = v ? kindOf(v) : undefined;
  if (!v || !k) return "";
  const spec = KINDS[k];
  const st = stateOf(v);
  const hp = safe(() => v.getComponent("minecraft:health"));
  const pct = hp ? Math.round((hp.currentValue / hp.effectiveMax) * 100) : 100;
  const col = pct > 60 ? "§a" : pct > 30 ? "§6" : "§c";
  const riders = ridersOf(v);
  const seat = riders.indexOf(player);
  const op = operatorOf(v) === player;
  const role = op && seat !== spec.gunner ? (seat === 0 ? "Driver + gunner" : "Gunner") : spec.roles[seat] ?? "Passenger";
  let line = `§f${vehicleName(v)} ${col}${pct}%§r §8| §7${Math.round(st.speed * 72)} km/h §8| §7${role}${st.burning ? " §8| §c§lFIRE§r" : ""}`;
  if (!op) return line;
  const sel = selected(v, player);
  const list = weaponsOf(v);
  const parts = list.map((key, i) => {
    const w = WEAPONS[key];
    return `${i === sel.index ? "§e§l" : "§8"}[${i + 1}] ${w.name} ${st.ammo[w.ammo] ?? 0}§r`;
  });
  let status = "";
  if (sel.w?.shell) {
    const left = st.loadedAt - system.currentTick;
    status = left > 0 ? `§6LOADING ${(left / 20).toFixed(1)}s` : "§aREADY";
  } else if (sel.w?.heat) {
    const bars = Math.round(st.heat / 10);
    status = st.hot ? "§cOVERHEATED" : `§8[${st.heat > 70 ? "§c" : "§6"}${"|".repeat(bars)}§8${"|".repeat(10 - bars)}]`;
  }
  const smoke = spec.smoke ? ` §8| §7Smoke ${st.smoke}` : "";
  return `${line}\n${parts.join(" ")} ${status}${smoke}`;
}

/** Who has been told how their seat works (vehicle|player|seat). @type {Set<string>} */
const briefed = new Set();

/** @param {import("@minecraft/server").Entity} v */
function briefCrew(v) {
  const k = kindOf(v);
  if (!k) return;
  const riders = ridersOf(v);
  const op = operatorOf(v);
  riders.forEach((p, seat) => {
    const key = `${v.id}|${p.id}|${seat}|${op === p}`;
    if (briefed.has(key)) return;
    briefed.add(key);
    if (op === p) {
      const list = weaponsOf(v).map((w, i) => `${i + 1} ${WEAPONS[w].name}`).join(", ");
      const smoke = KINDS[k].smoke ? " Right click (any item) fires the smoke launchers." : "";
      tell(p, `§6[${vehicleName(v)}] §fYou work the guns: the ${k === "jeep" ? "mount" : "turret"} turns towards where you look. ` +
        `${list.includes(",") ? `Hotbar slot picks the weapon (${list}). ` : ""}Left click fires.${smoke}`);
    } else if (seat === 0) tell(p, `§6[${vehicleName(v)}] §fYou drive.${KINDS[k].gunner < KINDS[k].roles.length ? " A second player in the gunner's seat works the guns." : ""}`);
  });
  if (briefed.size > 400) briefed.clear();
}

// ------------------------------------------------------------------ AI crews

/** How far AI crews engage, by vehicle type (blocks). */
const AI_RANGE = { jeep: 40, tank: 72, apc: 56 };
/** AI gunners are less accurate than players, and load slower. */
const AI_SPREAD = 2.5;
const AI_RELOAD = 1.4;

/** Whether an AI crew mans a vehicle. @param {import("@minecraft/server").Entity} v */
export const hasAICrew = (v) => safe(() => v.hasTag("fl_ai_crew")) ?? false;

/** Puts an AI crew in a vehicle: it drives on the flags its side does not hold and fights whatever it meets.
 * @param {import("@minecraft/server").Entity} v */
export function crewWithAI(v) {
  const side = teamOf(v) ?? sideOf(v);
  safe(() => v.addTag("fl_ai_crew"));
  safe(() => v.triggerEvent(`${NS}:ai_crew_${side}`));
}

/** The AI crew climbs out: a player of its side takes the vehicle over. @param {import("@minecraft/server").Entity} v */
function dismissAI(v) {
  safe(() => v.removeTag("fl_ai_crew"));
  safe(() => v.triggerEvent(`${NS}:ai_crew_off`));
  const st = stateOf(v);
  st.target = undefined;
  st.until = 0;
}

/** What an AI crew shoots at: enemy armour first, then players its side has spotted (or that come close), then
 * soldiers; nearer is better, and it sticks with its current target. @param {import("@minecraft/server").Entity} v @param {VState} st */
function pickTarget(v, st) {
  const k = kindOf(v);
  const side = teamOf(v);
  const model = modelOf(v);
  const g = model?.turret ?? model?.gun;
  if (!k || !side || !g) return undefined;
  const enemy = enemyOf(side);
  const eye = hullPoint(v, [g.pivot[0], g.barrel[1], g.pivot[2]]);
  /** @type {import("@minecraft/server").Entity | undefined} */
  let best;
  let bestScore = -Infinity;
  for (const e of safe(() => v.dimension.getEntities({ location: v.location, maxDistance: AI_RANGE[k] })) ?? []) {
    if (teamOf(e) !== enemy || !safe(() => e.isValid)) continue;
    const isPlayer = e.typeId === "minecraft:player";
    if (!(isPlayer || isSoldier(e) || isVehicle(e))) continue;
    const d = distance(e.location, v.location);
    if (isPlayer && (isCreative(/** @type {import("@minecraft/server").Player} */ (e)) || (!hunted(e, side) && d > 20))) continue;
    const at = add(e.location, { x: 0, y: 1.1, z: 0 });
    if (clearSight(v.dimension, eye, at) <= 0 || smokeBetween(v.dimension, eye, at)) continue;
    const score = (isVehicle(e) ? 300 : isPlayer ? 150 : 100) - d * 2 + (e === st.target ? 40 : 0);
    if (score > bestScore) {
      bestScore = score;
      best = e;
    }
  }
  return best;
}

/** The right weapon for a target: armour-piercing for armour, HE or the machine gun for infantry.
 * @param {import("@minecraft/server").Entity} v @param {VState} st @param {import("@minecraft/server").Entity} t @param {number} d */
function aiWeapon(v, st, t, d) {
  const list = weaponsOf(v);
  const has = (/** @type {string} */ key) => list.includes(key) && (st.ammo[WEAPONS[key].ammo] ?? 0) > 0;
  const pick = (/** @type {string[]} */ keys) => {
    for (const key of keys) if (has(key)) return list.indexOf(key);
    return list.length - 1;
  };
  if (isVehicle(t)) return pick(["apfsds", "ac_ap", "ac_he", "m2", "pkm"]);
  if (d > 14) return pick(["he", "ac_he", "m2", "pkm", "coax_nato", "coax_redfang"]);
  return pick(["coax_nato", "coax_redfang", "ac_he", "m2", "pkm", "he"]);
}

/** An AI crew's turn: hand over to a player of its side who climbs in (and throw out an enemy), find a target,
 * bring the gun round onto it and fire when it bears. @param {import("@minecraft/server").Entity} v @param {VState} st @param {number} now */
function aiCrew(v, st, now) {
  const riders = ridersOf(v);
  if (riders.length) {
    for (const p of riders) {
      if (teamOf(p) === teamOf(v)) {
        dismissAI(v);
        notify(p, `§aThe crew hands the ${vehicleName(v)} over to you`, 50);
        return;
      }
      safe(() => v.getComponent("minecraft:rideable")?.ejectRider(p));
      notify(p, "§cThe crew has the hatches locked", 40);
    }
    return;
  }
  if (now % 10 === 0 || (st.target && !safe(() => st.target?.isValid))) st.target = pickTarget(v, st);
  const t = st.target;
  const model = modelOf(v);
  const g = model?.turret ?? model?.gun;
  const k = kindOf(v);
  if (!t || !g || !k || !safe(() => t.isValid)) {
    st.until = 0;
    return;
  }
  const from = gunPoint(v, g, g.barrel, st);
  const at = add(t.location, { x: 0, y: isVehicle(t) ? 1.0 : 1.2, z: 0 });
  const dx = at.x - from.x;
  const dy = at.y - from.y;
  const dz = at.z - from.z;
  const flat = Math.hypot(dx, dz);
  const look = { y: (Math.atan2(-dx, dz) * 180) / Math.PI, x: (-Math.atan2(dy, flat) * 180) / Math.PI };
  steer(v, st, look);
  st.aiWeapon = aiWeapon(v, st, t, Math.hypot(flat, dy));
  const spec = KINDS[k];
  const yawErr = Math.abs(wrap(wrap(look.y - v.getRotation().y) - st.yaw));
  const pitchErr = Math.abs(clamp(look.x, spec.pitch[0], spec.pitch[1]) - st.pitch);
  if (yawErr > 2.5 || pitchErr > 3) return; // not on target yet
  const w = WEAPONS[weaponsOf(v)[st.aiWeapon]];
  if (!w) return;
  if (w.shell) {
    if (now >= st.loadedAt && fireRound(v, v, st, w)) {
      st.loadedAt = now + Math.round((spec.sides[sideOf(v)].reload ?? 120) * AI_RELOAD);
      saveAmmo(v, st);
    }
  } else if (now >= st.nextBurst) {
    if (now > st.until) st.acc = 1200 / (w.rpm ?? 600);
    st.until = now + (w.ammo.startsWith("ac_") ? 16 : 14);
    st.nextBurst = now + 40 + Math.floor(Math.random() * 30);
  }
}

// ------------------------------------------------------------------ setup

/** @param {import("@minecraft/server").Entity} e */
function track(e) {
  if (isVehicle(e)) known.set(e.id, e);
}

export function init() {
  // left click from the gunner fires the vehicle's weapon (holding it keeps automatic weapons firing)
  world.afterEvents.playerSwingStart.subscribe(({ player }) => {
    const v = crewWeapon(player);
    if (v) trigger(v, player);
  });

  // right click from the gunner: smoke launchers (with any item; nothing else happens with it)
  onUse((source, itemStack) => {
    const v = crewWeapon(source);
    if (v && itemStack.typeId !== id("repair_tool")) {
      popSmoke(v, source);
      return true;
    }
    if (itemStack.typeId === id("repair_tool")) {
      if (!ready(source, "repair", 10)) return true;
      const hit = safe(() => source.getEntitiesFromViewDirection({ maxDistance: 6 }))?.find((h) => isVehicle(h.entity));
      if (!hit) {
        notify(source, "§7Look at a vehicle to repair it");
        return true;
      }
      const hp = hit.entity.getComponent("minecraft:health");
      if (!hp) return true;
      if (hp.currentValue >= hp.effectiveMax) {
        notify(source, "§aFully repaired");
        return true;
      }
      hp.setCurrentValue(Math.min(hp.effectiveMax, hp.currentValue + Math.max(25, hp.effectiveMax * 0.08)));
      sound(source.dimension, `${NS}.repair`, hit.entity.location);
      particle(source.dimension, `${NS}:sparks`, add(hit.entity.location, { x: 0, y: 1, z: 0 }));
      notify(source, `§aRepairing §f${Math.round(hp.currentValue)}/${hp.effectiveMax}`);
      return true;
    }
    return false;
  });

  world.afterEvents.entitySpawn.subscribe(({ entity }) => {
    if (!isVehicle(entity)) return;
    track(entity);
    if (safe(() => entity.hasTag("fl_battle") || entity.hasTag("fl_team_nato") || entity.hasTag("fl_team_redfang"))) return;
    // a vehicle placed from a kit takes the colours of whoever placed it
    let best;
    let bestD = 9;
    for (const p of players()) {
      const d = safe(() => (p.dimension.id === entity.dimension.id ? Math.hypot(p.location.x - entity.location.x, p.location.z - entity.location.z) : 99)) ?? 99;
      if (d < bestD) {
        bestD = d;
        best = p;
      }
    }
    const team = best ? teamOf(best) : undefined;
    if (team) paint(entity, team);
  });
  world.afterEvents.entityLoad.subscribe(({ entity }) => track(entity));

  world.afterEvents.entityDie.subscribe(({ deadEntity, damageSource }) => {
    if (!isVehicle(deadEntity)) return;
    let killer = damageSource.damagingEntity;
    const owner = killer ? safe(() => killer?.getComponent("minecraft:projectile")?.owner) : undefined;
    if (owner) killer = owner;
    destroyed(deadEntity, killer);
  });

  system.runInterval(() => {
    for (const [vid, v] of known) {
      if (!safe(() => v.isValid)) {
        known.delete(vid);
        states.delete(vid);
        continue;
      }
      const st = stateOf(v);
      const op = operatorOf(v);
      if (hasAICrew(v)) {
        aiCrew(v, st, system.currentTick);
        autoFire(v, v, st);
      } else if (op) {
        aim(v, st, op);
        autoFire(v, op, st);
      } else st.until = 0;
      if (st.smoke < (KINDS[kindOf(v) ?? "jeep"].smoke) && st.smokeAt <= system.currentTick) {
        st.smoke++;
        if (st.smoke < KINDS[kindOf(v) ?? "jeep"].smoke) st.smokeAt = system.currentTick + SMOKE_RELOAD;
      }
      if (system.currentTick % 4 === 0) effects(v, st, system.currentTick);
      if (system.currentTick % 20 === 0) briefCrew(v);
    }
  }, 1);
  system.runInterval(wreckTick, 10);
  // vehicles already in the world when it loads (and any the spawn event missed)
  system.runInterval(() => {
    for (const p of players()) {
      for (const v of safe(() => p.dimension.getEntities({ location: p.location, maxDistance: 128, families: ["frontline_vehicle"] })) ?? []) track(v);
    }
  }, 40);
}
