// Bullets in flight. Every round the players fire is a simulated bullet: it leaves the muzzle at its cartridge's
// real velocity, slows with air drag, falls with gravity and is stepped once a game tick (1 block = 1 m, 20 ticks
// a second), with a ray along each step for walls, bodies and heads. Near shots land at once; long shots take
// their real time of flight and drop on the way, so far targets need leading and holding over.
import { EntityDamageCause, GameMode, system } from "@minecraft/server";
import {
  add, cue, distance, dot, isSoldier, isVehicle, length, notify, NS, particle, players, safe, sameTeam, scale, settings, sub,
} from "./core.js";
import { noteHit } from "./teams.js";

/** Gravity in blocks per tick per tick (9.81 m/s² at 20 ticks a second). */
export const GRAVITY = 9.81 / 400;
/** Ticks a bullet may fly (4 s; nothing is that far away in loaded chunks). */
const MAX_TICKS = 80;
/** Below this speed (blocks a tick) a bullet is spent. */
const SPENT = 1.5;
/** The speed of sound in blocks a tick: faster bullets crack as they pass. */
const SOUND_SPEED = 343 / 20;

/** How a bullet's drag changes with its speed (Mach number), after the standard G1 drag curve: about flat while
 * subsonic, rising steeply through the sound barrier and easing off again as the bullet goes faster. */
const DRAG_CURVE = [[0, 0.79], [0.7, 0.8], [0.9, 0.95], [1.0, 1.45], [1.1, 1.62], [1.2, 1.6], [1.5, 1.43], [2.0, 1.2],
  [2.5, 1.0], [3.0, 0.9], [4.0, 0.8]];

/** The drag at a Mach number, relative to Mach 2.5. @param {number} mach */
export function dragFactor(mach) {
  if (mach <= DRAG_CURVE[0][0]) return DRAG_CURVE[0][1];
  for (let i = 1; i < DRAG_CURVE.length; i++) {
    const [m1, c1] = DRAG_CURVE[i];
    if (mach <= m1) {
      const [m0, c0] = DRAG_CURVE[i - 1];
      return c0 + ((c1 - c0) * (mach - m0)) / (m1 - m0);
    }
  }
  return DRAG_CURVE[DRAG_CURVE.length - 1][1];
}

const SKIP_TYPES = [`${NS}:capture_flag`, `${NS}:corpse`, `${NS}:bullet`, `${NS}:sniper_bullet`, `${NS}:rocket`, `${NS}:tank_shell`,
  `${NS}:frag_grenade`, `${NS}:smoke_grenade`, `${NS}:flashbang`, `${NS}:molotov`, `${NS}:buckshot`, "minecraft:item", "minecraft:xp_orb", "minecraft:arrow"];

/**
 * @typedef {object} Shot
 * @property {number} speed      muzzle velocity, blocks a tick
 * @property {number} drag       fraction of speed lost per block flown (v = v0·e^(-drag·d))
 * @property {number} damage     at the muzzle; scales with the bullet's remaining speed
 * @property {number} headshot   damage multiplier
 * @property {string} weapon     name for the kill feed
 * @property {boolean} [tracer]  draw its path
 * @property {{light: number, apc: number, tank: number}} [vs]  flat damage to vehicles by armour class (heavy rounds)
 * @property {(dim: import("@minecraft/server").Dimension, at: import("@minecraft/server").Vector3, target: import("@minecraft/server").Entity | undefined) => void} [explode]
 *   what happens where it lands (explosive and armour-piercing rounds)
 */

/** A vehicle's armour class. @param {import("@minecraft/server").Entity} e @returns {"light" | "apc" | "tank"} */
const armourOf = (e) => (e.typeId === `${NS}:tank` ? "tank" : e.typeId === `${NS}:apc` ? "apc" : "light");

/**
 * @typedef {object} Bullet
 * @property {import("@minecraft/server").Entity} owner   the shooter (a player, or a vehicle its AI crew fires)
 * @property {import("@minecraft/server").Dimension} dim
 * @property {import("@minecraft/server").Vector3} pos
 * @property {import("@minecraft/server").Vector3} vel  blocks a tick
 * @property {number} v0
 * @property {number} age
 * @property {number} flown  blocks so far
 * @property {number} born   the tick it was fired (its first step was taken then)
 * @property {number} cd0    its drag factor at the muzzle (the shot's drag is given for the muzzle velocity)
 * @property {Shot} shot
 */

/** @type {Bullet[]} */
const flying = [];
/** Owners already given a hit marker this tick. @type {Set<string>} */
const markedThisTick = new Set();
/** Players who heard a bullet crack this tick. @type {Set<string>} */
const crackedThisTick = new Set();

/** Called when a bullet passes close by a soldier it did not hit (suppression, alarm).
 * @type {Array<(soldier: import("@minecraft/server").Entity, shooter: import("@minecraft/server").Player, from: import("@minecraft/server").Vector3) => void>} */
export const nearMiss = [];
/** Soldiers already told about a near miss this tick. @type {Set<string>} */
const missedThisTick = new Set();

/** Soldiers a stretch of a bullet's path passes within 2.5 blocks of (but does not hit).
 * @param {Bullet} b @param {import("@minecraft/server").Vector3} dir @param {number} upTo @param {import("@minecraft/server").Entity | undefined} target */
function whizzPast(b, dir, upTo, target) {
  const mid = add(b.pos, scale(dir, upTo / 2));
  const near = safe(() => b.dim.getEntities({ location: mid, maxDistance: upTo / 2 + 2.5, families: ["frontline_soldier"] })) ?? [];
  for (const s of near) {
    if (s === target || missedThisTick.has(s.id) || (safe(() => b.owner.isValid) && sameTeam(b.owner, s))) continue;
    const head = safe(() => s.getHeadLocation());
    if (!head) continue;
    const t = dot(sub(head, b.pos), dir);
    if (t < 0 || t > upTo + 1) continue;
    if (distance(add(b.pos, scale(dir, t)), head) > 2.5) continue;
    missedThisTick.add(s.id);
    const origin = sub(b.pos, scale(dir, Math.min(b.flown, 30))); // roughly where it came from
    if (b.owner.typeId !== "minecraft:player") continue; // only players' shots alarm soldiers about a player
    const shooter = /** @type {import("@minecraft/server").Player} */ (b.owner);
    for (const fn of nearMiss) safe(() => fn(s, shooter, origin));
  }
}

/** How many bullets are in the air (for tests and the debug readout). */
export const inFlight = () => flying.length;
/** Where the bullets in the air are and how fast they go (for tests). */
export const snapshot = () => flying.map((b) => ({ pos: { ...b.pos }, vel: { ...b.vel }, age: b.age, flown: b.flown }));

/** The direction to launch a bullet so it crosses the line of sight again at `zero` blocks (the sights are zeroed
 * there): tilted up by the angle its drop over that distance needs. @param {import("@minecraft/server").Vector3} dir @param {number} speed @param {number} zero */
export function zeroed(dir, speed, zero) {
  const g = GRAVITY * settings().bulletDrop;
  if (g <= 0 || speed <= 0) return dir;
  const angle = (g * zero) / (2 * speed * speed);
  const flat = Math.hypot(dir.x, dir.z);
  if (flat < 1e-6) return dir;
  const pitch = Math.atan2(dir.y, flat) + angle;
  return { x: (dir.x / flat) * Math.cos(pitch), y: Math.sin(pitch), z: (dir.z / flat) * Math.cos(pitch) };
}

/** A bullet's flight out to `dist` blocks, fired level (for the Gunsmith's figures): how long it takes, how far it
 * has fallen below the line it was fired along, and how fast it still goes. @param {number} speed blocks a tick
 * @param {number} drag @param {number} dist */
export function flight(speed, drag, dist) {
  const g = GRAVITY * settings().bulletDrop;
  const cd0 = dragFactor(speed / SOUND_SPEED);
  let v = speed;
  let x = 0;
  let fall = 0;
  let vy = 0;
  let t = 0;
  while (x < dist && t < 400 && v > SPENT) {
    const step = Math.min(v, dist - x);
    const frac = step / v;
    x += step;
    fall += vy * frac;
    vy += g * frac;
    t += frac;
    v *= Math.exp(-((drag * dragFactor(v / SOUND_SPEED)) / cd0) * step);
  }
  return { seconds: t / 20, drop: fall, speed: v * 20 };
}

/** Fires a bullet from `origin` along `dir` (a unit vector). The first step is taken at once.
 * @param {import("@minecraft/server").Entity} owner @param {import("@minecraft/server").Vector3} origin
 * @param {import("@minecraft/server").Vector3} dir @param {Shot} shot */
export function launch(owner, origin, dir, shot) {
  /** @type {Bullet} */
  const b = { owner, dim: owner.dimension, pos: { ...origin }, vel: scale(dir, shot.speed), v0: shot.speed, age: 0, flown: 0,
    born: system.currentTick, cd0: dragFactor(shot.speed / SOUND_SPEED), shot };
  if (step(b)) flying.push(b);
}

/** Whether a stretch of a bullet's path passes through a target's head. @param {import("@minecraft/server").Vector3} from @param {import("@minecraft/server").Vector3} dir @param {number} upTo @param {import("@minecraft/server").Entity} target */
function throughHead(from, dir, upTo, target) {
  if (!(target.typeId === "minecraft:player" || isSoldier(target) || target.matches({ families: ["zombie"] }) || target.matches({ families: ["skeleton"] }))) return false;
  const head = safe(() => target.getHeadLocation());
  if (!head) return false;
  const t = Math.max(0, Math.min(upTo + 0.6, dot(sub(head, from), dir)));
  return distance(add(from, scale(dir, t)), head) < 0.36;
}

/** Players told they are shooting at a friend: until when. @type {Map<string, number>} */
const friendlyWarned = new Map();

/**
 * Hurts what a bullet hit, and makes sure the hit counts. The game makes anything that was just hurt immune for about
 * half a second, so most rounds of automatic fire would be soaked up; a round that lands in that window takes its
 * damage off directly instead (or, if it is the killing round, gets through as a heavier hit so the kill is still
 * the shooter's). Returns whether the target was hurt.
 * @param {import("@minecraft/server").Entity} t @param {number} dmg @param {import("@minecraft/server").Entity} owner
 * @param {import("@minecraft/server").EntityDamageCause} cause
 */
export function hurt(t, dmg, owner, cause = EntityDamageCause.projectile) {
  const hp = safe(() => t.getComponent("minecraft:health"));
  const before = hp ? hp.currentValue : undefined;
  let ok = safe(() => t.applyDamage(dmg, { cause, damagingEntity: owner })) ?? false;
  if (!ok && cause === EntityDamageCause.projectile) {
    ok = safe(() => t.applyDamage(dmg, { cause: EntityDamageCause.entityAttack, damagingEntity: owner })) ?? false;
  }
  if (ok || !hp || before === undefined || before <= 0) return ok;
  if (t.typeId === "minecraft:player" && !survivalLike(t)) return false; // creative and spectators cannot be hurt
  if (dmg >= before) return safe(() => t.applyDamage(before + 200, { cause, damagingEntity: owner })) ?? false;
  safe(() => hp.setCurrentValue(before - dmg));
  return true;
}

/** @param {import("@minecraft/server").Entity} p */
const survivalLike = (p) => {
  const mode = safe(() => /** @type {import("@minecraft/server").Player} */ (p).getGameMode());
  return mode !== GameMode.Creative && mode !== GameMode.Spectator;
};

/** Moves a bullet one tick: hits along the way, then drag and gravity. Returns false when it is done.
 * @param {Bullet} b */
function step(b) {
  const len = length(b.vel);
  if (len < SPENT || b.age >= MAX_TICKS) return false;
  const dir = scale(b.vel, 1 / len);
  const dim = b.dim;
  const owner = b.owner;
  const block = safe(() => dim.getBlockFromRay(b.pos, dir, { maxDistance: len, includeLiquidBlocks: false, includePassableBlocks: false }));
  const wall = block ? distance(b.pos, add(block.block.location, block.faceLocation)) : len;
  const hits = safe(() => dim.getEntitiesFromRay(b.pos, dir, { maxDistance: wall, excludeTypes: SKIP_TYPES })) ?? [];
  const riding = safe(() => owner.getComponent("minecraft:riding")?.entityRidingOn);
  /** @type {import("@minecraft/server").Entity | undefined} */
  let target;
  let at = wall;
  /** a burnt-out wreck stops bullets like a wall */
  let wreck = false;
  for (const h of hits) {
    const e = h.entity;
    if (e === owner || (riding && e === riding) || !safe(() => e.isValid)) continue;
    if (e.typeId === `${NS}:wreck`) {
      wreck = true;
      at = h.distance;
      break;
    }
    if (!settings().friendlyFire && safe(() => owner.isValid) && sameTeam(owner, e)) {
      // a friend: the round passes by him (friendly fire is off); tell the shooter now and then
      if (owner.typeId === "minecraft:player" && (friendlyWarned.get(owner.id) ?? 0) < system.currentTick) {
        friendlyWarned.set(owner.id, system.currentTick + 60);
        notify(/** @type {import("@minecraft/server").Player} */ (owner), "§aFriendly §7- your side; friendly fire is off (Settings)", 30);
      }
      continue;
    }
    target = e;
    at = h.distance;
    break;
  }

  // the path drawn as a streak of tracer light (from 1.5 blocks out, so it does not cover the sights)
  if (b.shot.tracer !== false && settings().tracers) {
    const start = b.flown < 1.5 ? 1.5 - b.flown : 0;
    const gap = Math.max(1.4, at / 14);
    for (let d = start; d < at; d += gap) particle(dim, `${NS}:tracer`, add(b.pos, scale(dir, d)));
  }
  // a supersonic round cracks past anyone it misses closely
  if (len > SOUND_SPEED) {
    for (const p of players()) {
      if (p === owner || p.dimension.id !== dim.id || crackedThisTick.has(p.id)) continue;
      const head = safe(() => p.getHeadLocation());
      if (!head) continue;
      const t = dot(sub(head, b.pos), dir);
      if (t < 0 || t > at) continue;
      const miss = distance(add(b.pos, scale(dir, t)), head);
      if (miss < 3 && miss > 0.5) {
        crackedThisTick.add(p.id);
        cue(p, `${NS}.bullet_crack`, 0.7, 0.9 + Math.random() * 0.2);
      }
    }
  }

  if (nearMiss.length) whizzPast(b, dir, at, target);

  const end = add(b.pos, scale(dir, at));
  if (target) {
    const head = throughHead(b.pos, dir, at, target);
    const energy = Math.max(0.25, len / b.v0);
    let dmg = b.shot.damage * energy * (head ? b.shot.headshot : 1);
    if (safe(() => target.hasTag("fl_spotted"))) dmg *= 1.15;
    noteHit(target, b.shot.weapon, head);
    const t = target;
    if (b.shot.vs && isVehicle(t)) {
      // heavy rounds against armour: their own damage, past the vehicle's resistance to small arms
      const vs = b.shot.vs[armourOf(t)] * energy;
      if (vs > 0) hurt(t, vs, owner, EntityDamageCause.override);
    } else hurt(t, dmg, owner);
    particle(dim, isVehicle(t) ? `${NS}:sparks` : `${NS}:blood`, end);
    if (b.shot.explode) safe(() => b.shot.explode?.(dim, end, t));
    if (!markedThisTick.has(owner.id) && owner.typeId === "minecraft:player") {
      markedThisTick.add(owner.id);
      cue(/** @type {import("@minecraft/server").Player} */ (owner), `${NS}.hitmarker`, head ? 1 : 0.8, head ? 1.35 : 1 + Math.random() * 0.1);
    }
    return false;
  }
  if (wreck) {
    particle(dim, `${NS}:sparks`, end);
    if (b.shot.explode) safe(() => b.shot.explode?.(dim, end, undefined));
    return false;
  }
  if (block) {
    particle(dim, `${NS}:impact_dust`, end);
    if (b.shot.explode) safe(() => b.shot.explode?.(dim, end, undefined));
    return false;
  }

  // nothing in the way: fly on, slowed by the air and pulled down by gravity
  b.pos = end;
  b.flown += len;
  b.age++;
  // air drag, stronger as the bullet slows into the transonic zone
  const k = (b.shot.drag * dragFactor(len / SOUND_SPEED)) / b.cd0;
  const slowed = len * Math.exp(-k * len);
  b.vel = scale(dir, slowed);
  b.vel.y -= GRAVITY * settings().bulletDrop;
  if (b.pos.y < -70 || b.pos.y > 400) return false;
  if (!safe(() => dim.getBlock(b.pos))) return false; // flew out of the loaded world
  return true;
}

function tick() {
  markedThisTick.clear();
  crackedThisTick.clear();
  missedThisTick.clear();
  for (let i = flying.length - 1; i >= 0; i--) {
    const b = flying[i];
    if (b.born === system.currentTick) continue; // already stepped when fired
    if (!safe(() => step(b))) flying.splice(i, 1);
  }
}

export function init() {
  system.runInterval(tick, 1);
}
