// Combat tactics for the soldiers: pinned down by near misses (they slow, and shoot less and worse), falling back to
// recover when badly hurt, and grenades for enemies who hide behind cover.
import { system, world } from "@minecraft/server";
import {
  add, cue, distance, enemyOf, flatDistance, id, isCreative, isSoldier, normalize, notify, NS, particle, players, safe, scale,
  sound, spread, teamOf,
} from "./core.js";
import * as ballistics from "./ballistics.js";
import { alarm, clearSight, hunted } from "./stealth.js";

/** Soldiers that carry hand grenades, and which. */
export const GRENADIERS = {
  [id("nato_rifleman")]: "frag_grenade", [id("nato_gunner")]: "frag_grenade", [id("nato_breacher")]: "flashbang",
  [id("redfang_fighter")]: "frag_grenade", [id("redfang_shotgunner")]: "frag_grenade", [id("redfang_gunner")]: "frag_grenade",
};
/** Soldiers that patch up the wounded around them. */
export const MEDICS = new Set([id("nato_medic")]);
/** How far a medic reaches, how much he heals and how often. */
const MEDIC = { reach: 6, heal: 6, every: 60 };
/** The grenade's gravity in blocks a tick a tick (its projectile definition). */
const GRENADE_GRAVITY = 0.05;

/** Soldier id -> suppression (0-100). @type {Map<string, number>} */
const suppression = new Map();
/** Soldier id -> the tick it may throw its next grenade. @type {Map<string, number>} */
const nextGrenade = new Map();
/** Soldier id -> the tick its retreat ends. @type {Map<string, number>} */
const retreating = new Map();
/** Soldier id -> the tick it last fell back. @type {Map<string, number>} */
const lastRetreat = new Map();
/** Per dimension: the tick anyone may throw again (no grenade storms). @type {Map<string, number>} */
const nextAnyGrenade = new Map();
/** Medic id -> the tick he may treat someone again. @type {Map<string, number>} */
const nextTreatment = new Map();

/** A medic treats the worst-hurt friend within reach (soldiers and players of his side), himself last.
 * @param {import("@minecraft/server").Entity} medic @param {number} now */
function treat(medic, now) {
  if ((nextTreatment.get(medic.id) ?? 0) > now) return;
  const side = teamOf(medic);
  if (!side) return;
  let worst;
  let worstRatio = 0.75;
  for (const e of safe(() => medic.dimension.getEntities({ location: medic.location, maxDistance: MEDIC.reach })) ?? []) {
    if (e === medic || teamOf(e) !== side || !(e.typeId === "minecraft:player" || isSoldier(e))) continue;
    const hp = safe(() => e.getComponent("minecraft:health"));
    if (!hp || hp.currentValue <= 0) continue;
    const ratio = hp.currentValue / Math.max(1, hp.effectiveMax);
    if (ratio < worstRatio) {
      worstRatio = ratio;
      worst = e;
    }
  }
  const self = safe(() => medic.getComponent("minecraft:health"));
  if (!worst && self && self.currentValue / Math.max(1, self.effectiveMax) < 0.75) worst = medic;
  if (!worst) return;
  const hp = safe(() => worst.getComponent("minecraft:health"));
  if (!hp) return;
  safe(() => hp.setCurrentValue(Math.min(hp.effectiveMax, hp.currentValue + MEDIC.heal)));
  nextTreatment.set(medic.id, now + MEDIC.every);
  particle(worst.dimension, `${NS}:heal`, add(worst.location, { x: 0, y: 1, z: 0 }));
  sound(worst.dimension, `${NS}.heal`, worst.location, 0.8, 1);
  if (worst !== medic) safe(() => medic.lookAt(add(worst.location, { x: 0, y: 1, z: 0 })));
  if (worst.typeId === "minecraft:player") notify(/** @type {import("@minecraft/server").Player} */ (worst), "§aA medic patched you up", 30);
}

/** How pinned down a soldier is (0-100). @param {import("@minecraft/server").Entity} s */
export const suppressionOf = (s) => suppression.get(s.id) ?? 0;
/** Whether a soldier is falling back. @param {import("@minecraft/server").Entity} s */
export const isRetreating = (s) => (retreating.get(s.id) ?? 0) > system.currentTick;

/** Pins a soldier down a little more. @param {import("@minecraft/server").Entity} s @param {number} amount */
export function suppress(s, amount) {
  const v = Math.min(100, suppressionOf(s) + amount);
  suppression.set(s.id, v);
  if (v >= 50) safe(() => s.addEffect("slowness", 40, { amplifier: v >= 80 ? 2 : 1, showParticles: false }));
}

/** A bullet cracked past a soldier. @param {import("@minecraft/server").Entity} s @param {import("@minecraft/server").Player} shooter @param {import("@minecraft/server").Vector3} from */
function nearMiss(s, shooter, from) {
  suppress(s, 22);
  alarm(s, shooter, from);
}

// ------------------------------------------------------------------ grenades

/** The launch velocity that lands a lobbed projectile on `to` from `from` after `ticks` ticks.
 * @param {import("@minecraft/server").Vector3} from @param {import("@minecraft/server").Vector3} to @param {number} ticks @param {number} g */
export function lob(from, to, ticks, g) {
  return { x: (to.x - from.x) / ticks, y: (to.y - from.y + (g * ticks * (ticks - 1)) / 2) / ticks, z: (to.z - from.z) / ticks };
}

/** A soldier throws a grenade at a spot. @param {import("@minecraft/server").Entity} s @param {import("@minecraft/server").Vector3} at @param {string} type */
export function throwGrenade(s, at, type = "frag_grenade") {
  const head = safe(() => s.getHeadLocation());
  if (!head) return false;
  const aim = add(at, { x: (Math.random() - 0.5) * 3, y: 0, z: (Math.random() - 0.5) * 3 });
  const flat = normalize({ x: aim.x - head.x, y: 0, z: aim.z - head.z });
  const from = add(head, add(scale(flat, 0.6), { x: 0, y: 0.2, z: 0 }));
  const ticks = Math.max(14, Math.min(36, Math.round(flatDistance(from, aim) * 1.5)));
  const proj = safe(() => s.dimension.spawnEntity(id(type), from));
  const comp = proj ? safe(() => proj.getComponent("minecraft:projectile")) : undefined;
  if (!proj || !comp) {
    if (proj) safe(() => proj.remove());
    return false;
  }
  safe(() => s.lookAt(aim));
  comp.owner = s;
  safe(() => comp.shoot(lob(from, aim, ticks, GRENADE_GRAVITY)));
  sound(s.dimension, `${NS}.grenade_pin`, from, 1, 1);
  for (const p of players()) {
    if (p.dimension.id !== s.dimension.id || distance(p.location, aim) > 9) continue;
    notify(p, "§c§l! GRENADE !", 30);
    cue(p, `${NS}.grenade_pin`, 0.8, 1.3);
  }
  return true;
}

/** Whom a grenadier would throw at now, if anyone: an enemy it knows of, 7-24 blocks off, best of all one in cover.
 * @param {import("@minecraft/server").Entity} s */
function grenadeTarget(s) {
  const side = teamOf(s);
  if (!side) return undefined;
  const eye = safe(() => s.getHeadLocation());
  if (!eye) return undefined;
  for (const p of players()) {
    if (p.dimension.id !== s.dimension.id || teamOf(p) !== enemyOf(side) || isCreative(p)) continue;
    const d = flatDistance(p.location, s.location);
    if (d < 7 || d > 24 || Math.abs(p.location.y - s.location.y) > 8 || !hunted(p, side)) continue;
    const covered = clearSight(s.dimension, eye, p.getHeadLocation()) <= 0;
    if (Math.random() < (covered ? 0.45 : 0.06)) return p.location;
  }
  const foes = safe(() => s.dimension.getEntities({ location: s.location, maxDistance: 20, families: [enemyOf(side)] })) ?? [];
  const foe = foes.find((e) => e.typeId !== "minecraft:player" && flatDistance(e.location, s.location) >= 7);
  if (foe && Math.random() < 0.03) return foe.location;
  return undefined;
}

// ------------------------------------------------------------------ the tactics tick

/** Soldiers near players (the only ones whose behaviour matters). */
function activeSoldiers() {
  /** @type {Map<string, import("@minecraft/server").Entity>} */
  const out = new Map();
  for (const p of players()) {
    for (const e of safe(() => p.dimension.getEntities({ location: p.location, maxDistance: 72, families: ["frontline_soldier"] })) ?? []) {
      out.set(e.id, e);
    }
  }
  return [...out.values()];
}

function tick() {
  const now = system.currentTick;
  for (const [sid, v] of suppression) {
    const next = v - 10;
    if (next <= 0) suppression.delete(sid);
    else suppression.set(sid, next);
  }
  for (const s of activeSoldiers()) {
    if (!safe(() => s.isValid)) continue;
    // badly hurt: fall back out of the fight and patch up
    const hp = safe(() => s.getComponent("minecraft:health"));
    const ratio = hp ? hp.currentValue / Math.max(1, hp.effectiveMax) : 1;
    const until = retreating.get(s.id);
    if (until !== undefined && until <= now) {
      retreating.delete(s.id);
      safe(() => s.triggerEvent(`${NS}:regroup`));
    } else if (until === undefined && ratio > 0 && ratio < 0.35 && now - (lastRetreat.get(s.id) ?? -99999) > 1200) {
      retreating.set(s.id, now + 160);
      lastRetreat.set(s.id, now);
      safe(() => s.triggerEvent(`${NS}:retreat`));
      safe(() => s.addEffect("regeneration", 160, { amplifier: 1, showParticles: false }));
      suppress(s, 40);
    }
    if (MEDICS.has(s.typeId)) treat(s, now);
    // grenades for enemies in cover
    const type = GRENADIERS[s.typeId];
    if (!type || isRetreating(s) || suppressionOf(s) >= 70) continue;
    if ((nextGrenade.get(s.id) ?? 0) > now || (nextAnyGrenade.get(s.dimension.id) ?? 0) > now) continue;
    const at = grenadeTarget(s);
    if (!at) continue;
    if (throwGrenade(s, at, type)) {
      nextGrenade.set(s.id, now + 500 + Math.floor(Math.random() * 300));
      nextAnyGrenade.set(s.dimension.id, now + 60);
    }
  }
  if (now % 600 === 0) {
    for (const map of [nextGrenade, lastRetreat]) if (map.size > 500) map.clear();
  }
}

export function init() {
  ballistics.nearMiss.push(nearMiss);
  system.runInterval(tick, 20);

  // a pinned-down soldier shoots less and worse: some shots go wild, some never leave cover
  world.afterEvents.entitySpawn.subscribe(({ entity }) => {
    if (![id("bullet"), id("sniper_bullet"), id("buckshot"), id("rocket")].includes(entity.typeId)) return;
    const owner = safe(() => entity.getComponent("minecraft:projectile")?.owner);
    if (!owner || owner.typeId === "minecraft:player") return;
    const s = suppressionOf(owner);
    if (s < 25) return;
    system.run(() => {
      if (!safe(() => entity.isValid)) return;
      if (s >= 40 && Math.random() < Math.min(0.5, (s - 30) / 140)) {
        safe(() => entity.remove());
        return;
      }
      const v = safe(() => entity.getVelocity());
      if (!v) return;
      const speed = Math.hypot(v.x, v.y, v.z);
      if (speed < 0.1) return;
      const dir = spread(scale(v, 1 / speed), (s / 100) * 7);
      safe(() => {
        entity.clearVelocity();
        entity.applyImpulse(scale(dir, speed));
      });
    });
  });

  world.afterEvents.entityDie.subscribe(({ deadEntity }) => {
    const sid = deadEntity.id;
    suppression.delete(sid);
    retreating.delete(sid);
    nextGrenade.delete(sid);
    lastRetreat.delete(sid);
    nextTreatment.delete(sid);
  });
}
