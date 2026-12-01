// Stealth: a soldier has to spot a player before his side will shoot at him.
//
// Every soldier builds up awareness (0-100) of each enemy player it could see: faster up close, in its field of
// view, in daylight, when the player stands tall, sprints, shines a flashlight or has just fired; slower or not at
// all when the player crouches, lies in tall grass, keeps to the dark, hides in foliage or smoke, or is out of its
// line of sight. A suspicious soldier (yellow "?") turns to look; at 100 it has spotted him (red "!") and its whole
// side knows where he is: the player carries the tag fl_seen_<side>, which the soldiers' targeting requires. A side
// that has not seen him for 8 seconds loses him. Gunfire and explosions are heard (suppressors carry a short way),
// a near miss puts a soldier on alert, and an unaware soldier can be taken down silently from behind with the knife.
import { EntityDamageCause, GameMode, system, world } from "@minecraft/server";
import {
  add, distance, dot, enemyOf, heldItem, id, isCreative, isSoldier, length, normalize, NS, players, safe, scale,
  settings, smokeClouds, sub, TEAM_KEYS, teamOf,
} from "./core.js";
import { award, noteHit } from "./teams.js";

/** Blocks a soldier can spot a player from (in the open, in daylight, standing). */
export const RANGE = 48;
/** Ticks a side keeps hunting a player none of its soldiers can see any more. */
export const FORGET = 160;
/** Ticks between scans. */
const SCAN = 4;
/** Awareness a second at point-blank range with everything against the player. */
const RATE = 150;

/**
 * What one soldier makes of one player.
 * @typedef {object} Awareness
 * @property {number} a          0-100
 * @property {boolean} alerted   reached 100 (until it calms down below 50)
 * @property {number} alertAt    the tick it last spotted him (for the "!")
 * @property {number} seen       the tick it last saw him
 * @property {number} mark       the tick its indicator was last shown
 * @property {number} look       the tick it last turned towards him
 */

/** `${soldierId}|${playerId}` -> awareness. @type {Map<string, Awareness>} */
const aware = new Map();
/** Per side: player id -> the tick until which the side knows where he is. @type {Record<string, Map<string, number>>} */
const known = { nato: new Map(), redfang: new Map() };
/** Players whose flashlight is on (kept by weapons.js). @type {Set<string>} */
export const lit = new Set();
/** The tick each player last fired a loud (unsuppressed) shot. @type {Map<string, number>} */
const loud = new Map();
/** What each player's status bar says: -1 nothing, 0 hidden, 1 suspicious, 2 detected. @type {Map<string, number>} */
const status = new Map();

const keyOf = (/** @type {string} */ sid, /** @type {string} */ pid) => `${sid}|${pid}`;

/** @param {string} sid @param {string} pid @returns {Awareness} */
function entry(sid, pid) {
  const k = keyOf(sid, pid);
  let st = aware.get(k);
  if (!st) {
    st = { a: 0, alerted: false, alertAt: -999, seen: -999, mark: -999, look: -999 };
    aware.set(k, st);
  }
  return st;
}

/** How aware a soldier is of a player (0-100). @param {import("@minecraft/server").Entity} soldier @param {import("@minecraft/server").Entity} player */
export function awarenessOf(soldier, player) {
  return aware.get(keyOf(soldier.id, player.id))?.a ?? 0;
}

/** Whether a side currently knows where a player is (and may shoot at him). @param {import("@minecraft/server").Entity} player @param {import("./core.js").Team} side */
export function hunted(player, side) {
  if (!settings().stealth) return true;
  return (known[side]?.get(player.id) ?? 0) > system.currentTick;
}

/** Tells a side where a player is, as if one of its soldiers had just seen him. @param {import("@minecraft/server").Entity} player @param {import("./core.js").Team} side @param {number} [ticks] */
export function reveal(player, side, ticks = FORGET) {
  const map = known[side];
  if (!map) return;
  map.set(player.id, Math.max(map.get(player.id) ?? 0, system.currentTick + ticks));
  setTag(player, side, true);
}

/** @param {import("@minecraft/server").Entity} player @param {string} side @param {boolean} on */
function setTag(player, side, on) {
  const tag = `fl_seen_${side}`;
  safe(() => {
    const has = player.hasTag(tag);
    if (on && !has) player.addTag(tag);
    else if (!on && has) player.removeTag(tag);
  });
}

// ------------------------------------------------------------------ what helps a player hide

/** Plants a player can hide in (tall grass and the like are passable, so sight rays go through them). */
const PLANTS = /short_grass|tall_grass|^minecraft:grass$|fern|bush|wheat|carrots|potatoes|beetroot|sweet_berry|azalea|dry_grass|bamboo|sugar_cane|reeds|seagrass|kelp|tulip|poppy|dandelion|rose|lilac|peony|sunflower|orchid|allium|bluet|daisy|cornflower|lily|pitcher|torchflower|hanging_roots|mangrove_propagule|cave_vines|weeping_vines|twisting_vines/;
/** Blocks you can see through. */
const SEE_THROUGH = /glass|pane|iron_bars|fence|chain|scaffolding|lantern|torch|cobweb|end_rod|lightning_rod|pointed_dripstone|candle|flower_pot|banner|sign|button|lever|tripwire|rail|copper_bars|light_block/;
/** Foliage: partly see-through. */
const FOLIAGE = /leaves|azalea|bamboo|mangrove_roots|vine|moss_carpet/;

/** How bright it is at a spot (0-15), with daylight for the time of day. @param {import("@minecraft/server").Dimension} dim @param {import("@minecraft/server").Vector3} at */
export function lightAt(dim, at) {
  const total = safe(() => dim.getLightLevel(at)) ?? 15;
  const sky = safe(() => dim.getSkyLightLevel(at)) ?? 0;
  const t = (safe(() => world.getTimeOfDay()) ?? 6000) % 24000;
  const day = t < 12000 ? 1 : t < 13800 ? 1 - ((t - 12000) / 1800) * 0.8 : t < 22200 ? 0.2 : 0.2 + ((t - 22200) / 1800) * 0.8;
  const lamp = total > sky ? total : 0; // brighter than the sky: torches, lamps, fire
  return Math.max(sky * day, lamp);
}

/** How noticeable a player is right now, before distance, view and cover (1 = standing still... in the open by day).
 * @param {import("@minecraft/server").Player} p @param {number} now */
function conspicuity(p, now) {
  const dim = p.dimension;
  const riding = safe(() => p.getComponent("minecraft:riding")?.entityRidingOn);
  if (riding) return 1.6; // vehicles are big, loud and hard to miss
  const sneaking = safe(() => p.isSneaking) ?? false;
  const sprinting = safe(() => p.isSprinting) ?? false;
  let k = 1;
  if (sneaking) k *= 0.45;
  else if (sprinting) k *= 1.6;
  const v = safe(() => p.getVelocity()) ?? { x: 0, y: 0, z: 0 };
  if (Math.hypot(v.x, v.z) < 0.03 && !sprinting) k *= 0.75; // keeping still
  const feet = safe(() => dim.getBlock(p.location)?.typeId) ?? "";
  const legs = safe(() => dim.getBlock(add(p.location, { x: 0, y: 1, z: 0 }))?.typeId) ?? "";
  if (PLANTS.test(feet) || PLANTS.test(legs)) k *= sneaking ? 0.4 : 0.75;
  const head = safe(() => p.getHeadLocation()) ?? p.location;
  const light = lightAt(dim, head);
  k *= 0.18 + 0.82 * Math.pow(light / 15, 1.3);
  if (lit.has(p.id)) k = Math.max(k, 1.2); // a flashlight gives you away, day or night
  if (now - (loud.get(p.id) ?? -999) < 30) k *= 3; // muzzle flash and the report
  if (safe(() => p.getEffect("invisibility"))) k *= 0.08;
  return k;
}

/** Whether smoke hangs between two points. @param {import("@minecraft/server").Dimension} dim @param {import("@minecraft/server").Vector3} a @param {import("@minecraft/server").Vector3} b */
export function smokeBetween(dim, a, b) {
  const now = system.currentTick;
  const ab = sub(b, a);
  const len2 = dot(ab, ab);
  for (const c of smokeClouds) {
    if (c.until < now || c.dim.id !== dim.id) continue;
    const t = len2 > 0 ? Math.max(0, Math.min(1, dot(sub(c.at, a), ab) / len2)) : 0;
    if (distance(add(a, scale(ab, t)), c.at) < 4) return true;
  }
  return false;
}

/** How much of a sight line is clear: 1 clear, less through foliage, 0 blocked. @param {import("@minecraft/server").Dimension} dim
 * @param {import("@minecraft/server").Vector3} from @param {import("@minecraft/server").Vector3} to */
export function clearSight(dim, from, to) {
  let origin = from;
  let k = 1;
  for (let i = 0; i < 5; i++) {
    const span = sub(to, origin);
    const d = length(span);
    if (d < 0.3) return k;
    const dir = scale(span, 1 / d);
    const hit = safe(() => dim.getBlockFromRay(origin, dir, { maxDistance: d - 0.2, includeLiquidBlocks: false, includePassableBlocks: false }));
    if (!hit) return k;
    const type = safe(() => hit.block.typeId) ?? "";
    if (FOLIAGE.test(type)) k *= 0.35;
    else if (!SEE_THROUGH.test(type)) return 0;
    if (k < 0.05) return 0;
    origin = add(add(hit.block.location, hit.faceLocation), scale(dir, 0.75));
  }
  return k;
}

/** How fast a soldier is noticing a player (awareness a second / RATE), 0 when it cannot see him at all.
 * @param {import("@minecraft/server").Entity} s @param {import("@minecraft/server").Player} p @param {number} k the player's conspicuity */
function exposure(s, p, k) {
  const eye = safe(() => s.getHeadLocation());
  const head = safe(() => p.getHeadLocation());
  if (!eye || !head) return 0;
  const to = sub(head, eye);
  const d = length(to);
  if (d > RANGE) return 0;
  if (d < 0.5) return 50;
  const dir = scale(to, 1 / d);
  const view = safe(() => s.getViewDirection()) ?? dir;
  const c = dot(dir, view);
  let cone = c > 0.5 ? 1 : c > -0.17 ? 0.3 : 0; // 60 degrees each side clearly, out to 100 at the edge of vision
  const sneaking = safe(() => p.isSneaking) ?? false;
  if (d < 3) cone = Math.max(cone, sneaking ? 0.12 : 0.8); // footsteps right behind him
  if (cone === 0) return 0;
  const dim = s.dimension;
  let los = clearSight(dim, eye, head);
  if (los < 1) {
    const chest = add(p.location, { x: 0, y: sneaking ? 0.6 : 1.0, z: 0 });
    los = Math.max(los, clearSight(dim, eye, chest) * 0.8);
  }
  if (los <= 0 || smokeBetween(dim, eye, head)) return 0;
  const near = Math.pow(Math.max(0, 1 - d / RANGE), 1.5);
  return cone * los * near * k * (d < 1.8 && cone >= 0.3 ? 8 : 1);
}

// ------------------------------------------------------------------ reactions

/** A soldier turns to look at something. @param {import("@minecraft/server").Entity} s @param {import("@minecraft/server").Vector3} at */
function lookTowards(s, at) {
  safe(() => s.lookAt(at));
}

/** Soldiers of a side near a spot. @param {import("@minecraft/server").Dimension} dim @param {import("@minecraft/server").Vector3} at @param {number} radius @param {string} side */
function soldiersNear(dim, at, radius, side) {
  return (safe(() => dim.getEntities({ location: at, maxDistance: radius, families: ["frontline_soldier"] })) ?? [])
    .filter((e) => teamOf(e) === side && safe(() => e.isValid));
}

/** A soldier has spotted a player: the "!" and the radio call to the soldiers around it.
 * @param {import("@minecraft/server").Entity} s @param {import("@minecraft/server").Player} p @param {Awareness} st @param {number} now */
function spotted(s, p, st, now) {
  st.alerted = true;
  st.alertAt = now;
  const side = teamOf(s);
  if (!side) return;
  reveal(p, side);
  const where = p.location;
  for (const mate of soldiersNear(s.dimension, s.location, 32, side)) {
    if (mate === s) continue;
    const m = entry(mate.id, p.id);
    if (m.a < 60) {
      m.a = 60;
      lookTowards(mate, add(where, { x: 0, y: 1.4, z: 0 }));
    }
  }
}

/** Gunfire, an explosion or another noise a player made at `at`, heard by the enemy within `radius` blocks.
 * @param {import("@minecraft/server").Entity} player @param {import("@minecraft/server").Vector3} at @param {number} radius */
export function noise(player, at, radius) {
  if (player.typeId !== "minecraft:player") return;
  if (radius >= 24) loud.set(player.id, system.currentTick);
  const side = teamOf(player);
  if (!side || !settings().stealth) return;
  const enemy = enemyOf(side);
  for (const s of soldiersNear(player.dimension, at, radius, enemy)) {
    const st = entry(s.id, player.id);
    const d = distance(s.location, at);
    const heard = d < radius * 0.5 ? 75 : 45; // close: nearly sure; far: something is out there
    if (st.a < heard) {
      st.a = heard;
      lookTowards(s, add(at, { x: (Math.random() - 0.5) * d * 0.2, y: 0, z: (Math.random() - 0.5) * d * 0.2 }));
    }
  }
}

/** A bullet cracked past a soldier, or it was hurt: it is on alert and looks where it came from.
 * @param {import("@minecraft/server").Entity} s @param {import("@minecraft/server").Entity} shooter @param {import("@minecraft/server").Vector3} from */
export function alarm(s, shooter, from) {
  if (shooter.typeId !== "minecraft:player") return;
  const st = entry(s.id, shooter.id);
  if (st.a < 80) st.a = 80;
  lookTowards(s, from);
}

// ------------------------------------------------------------------ the scan

/** Shows a player what a soldier makes of him: "?" growing suspicious, "!" when spotted. Only he sees it.
 * @param {import("@minecraft/server").Player} p @param {import("@minecraft/server").Entity} s @param {Awareness} st @param {number} now */
function indicator(p, s, st, now) {
  if (now - st.mark < 10) return;
  const effect = now - st.alertAt < 30 ? `${NS}:alert_spotted` : st.a >= 15 && st.a < 100 ? `${NS}:alert_suspicious` : undefined;
  if (!effect) return;
  st.mark = now;
  const at = safe(() => s.location);
  if (at) safe(() => p.spawnParticle(effect, { x: at.x, y: at.y + 2.45, z: at.z }));
}

function scan() {
  const now = system.currentTick;
  const on = settings().stealth;
  const dt = SCAN / 20;
  for (const p of players()) {
    const side = teamOf(p);
    for (const t of TEAM_KEYS) if (t === side) setTag(p, t, false);
    if (!side) {
      status.set(p.id, -1);
      continue;
    }
    const enemy = enemyOf(side);
    if (!on) {
      setTag(p, enemy, true);
      status.set(p.id, -1);
      continue;
    }
    const ghost = isCreative(p) || safe(() => p.getGameMode() === GameMode.Spectator);
    const k = ghost ? 0 : conspicuity(p, now);
    const near = soldiersNear(p.dimension, p.location, RANGE, enemy);
    let best = 0;
    for (const s of near) {
      const st = entry(s.id, p.id);
      const e = k > 0 ? exposure(s, p, k) : 0;
      if (e > 0) {
        st.a = Math.min(100, st.a + e * RATE * dt);
        st.seen = now;
      } else {
        st.a = Math.max(0, st.a - (st.alerted ? 5 : 12) * dt);
      }
      if (st.a >= 100) {
        if (!st.alerted) spotted(s, p, st, now);
        else if (e > 0) reveal(p, enemy);
      } else if (st.a < 50) st.alerted = false;
      // something moved over there: it turns to look
      if (e > 0 && st.a >= 30 && st.a < 100 && now - st.look > 20) {
        st.look = now;
        lookTowards(s, safe(() => p.getHeadLocation()) ?? p.location);
      }
      indicator(p, s, st, now);
      best = Math.max(best, st.a);
    }
    const wasHunted = safe(() => p.hasTag(`fl_seen_${enemy}`)) ?? false;
    const isHunted = (known[enemy].get(p.id) ?? 0) > now;
    setTag(p, enemy, isHunted);
    if (wasHunted && !isHunted) {
      // lost him: the soldiers who had him go back to searching
      for (const s of near) {
        const st = aware.get(keyOf(s.id, p.id));
        if (st && st.a > 60) {
          st.a = 60;
          st.alerted = false;
        }
      }
    }
    status.set(p.id, isHunted ? 2 : best >= 15 ? 1 : near.length ? 0 : -1);
  }
}

/** Forgets soldiers that are gone and calm soldiers that saw nothing for a while. */
function tidy() {
  const now = system.currentTick;
  const live = new Set();
  for (const dimId of ["overworld", "nether", "the_end"]) {
    for (const e of safe(() => world.getDimension(dimId).getEntities({ families: ["frontline_soldier"] })) ?? []) live.add(e.id);
  }
  for (const [k, st] of aware) {
    if (!live.has(k.split("|")[0]) || (st.a <= 0 && now - st.seen > 200)) aware.delete(k);
  }
  for (const map of Object.values(known)) for (const [pid, until] of map) if (until < now) map.delete(pid);
}

/** The status bar's stealth reading for a player ("" when no enemy is near or stealth is off). @param {import("@minecraft/server").Player} p */
export function stealthText(p) {
  switch (status.get(p.id) ?? -1) {
    case 0: return "§aHIDDEN";
    case 1: return "§eSUSPICIOUS";
    case 2: return "§c§lDETECTED§r";
    default: return "";
  }
}

// ------------------------------------------------------------------ knife takedowns

/** Whether a soldier would not see a knife coming from a player: unaware of him and turned away.
 * @param {import("@minecraft/server").Entity} s @param {import("@minecraft/server").Player} p */
export function canTakeDown(s, p) {
  const side = teamOf(s);
  if (!side || side === teamOf(p)) return false;
  const st = aware.get(keyOf(s.id, p.id));
  if (st && (st.alerted || st.a >= 60)) return false;
  if (hunted(p, side) && settings().stealth && (st?.a ?? 0) >= 30) return false;
  const view = safe(() => s.getViewDirection());
  if (!view) return false;
  const back = normalize({ x: p.location.x - s.location.x, y: 0, z: p.location.z - s.location.z });
  const flat = normalize({ x: view.x, y: 0, z: view.z });
  return dot(back, flat) < 0.2; // behind it or to its side
}

/** A silent kill: no alarm for its friends. @param {import("@minecraft/server").Entity} s @param {import("@minecraft/server").Player} p */
function takeDown(s, p) {
  silent.add(s.id);
  noteHit(s, "Combat Knife (takedown)", false);
  safe(() => s.applyDamage(1000, { cause: EntityDamageCause.entityAttack, damagingEntity: p }));
  award(p, 50, "Silent takedown", 100);
  // the hit that started it left the soldier briefly invulnerable: finish the job once that has passed
  system.runTimeout(() => {
    if (safe(() => s.isValid && (s.getComponent("minecraft:health")?.currentValue ?? 0) > 0)) {
      safe(() => s.applyDamage(1000, { cause: EntityDamageCause.entityAttack, damagingEntity: p }));
    }
  }, 11);
}

/** Soldiers killed silently (their friends are not alarmed). @type {Set<string>} */
const silent = new Set();

/** The player behind a hit: the attacker or the owner of the projectile. @param {import("@minecraft/server").Entity | undefined} e */
function playerBehind(e) {
  if (!e) return undefined;
  if (e.typeId === "minecraft:player") return /** @type {import("@minecraft/server").Player} */ (e);
  const owner = safe(() => e.getComponent("minecraft:projectile")?.owner);
  return owner?.typeId === "minecraft:player" ? /** @type {import("@minecraft/server").Player} */ (owner) : undefined;
}

export function init() {
  system.runInterval(scan, SCAN);
  system.runInterval(tidy, 100);

  // the knife from behind on an unaware soldier: a silent takedown
  world.afterEvents.entityHitEntity.subscribe(({ damagingEntity, hitEntity }) => {
    if (damagingEntity.typeId !== "minecraft:player" || !isSoldier(hitEntity)) return;
    const p = /** @type {import("@minecraft/server").Player} */ (damagingEntity);
    if (heldItem(p)?.typeId !== id("combat_knife")) return;
    if (canTakeDown(hitEntity, p)) takeDown(hitEntity, p);
    else {
      const side = teamOf(hitEntity);
      if (side && side !== teamOf(p)) {
        const st = entry(hitEntity.id, p.id);
        if (!st.alerted) spotted(hitEntity, p, st, system.currentTick);
        st.a = 100;
      }
    }
  });

  // a soldier that is hurt and lives knows it is under fire (a one-shot kill from hiding stays hidden)
  world.afterEvents.entityHurt.subscribe(({ hurtEntity, damageSource }) => {
    if (!isSoldier(hurtEntity) || !settings().stealth) return;
    const p = playerBehind(damageSource.damagingEntity);
    if (!p || teamOf(p) === teamOf(hurtEntity)) return;
    if (damageSource.cause === EntityDamageCause.entityAttack && heldItem(p)?.typeId === id("combat_knife")) return; // the hit handler decides
    if (silent.has(hurtEntity.id)) return;
    const alive = (safe(() => hurtEntity.getComponent("minecraft:health")?.currentValue) ?? 0) > 0;
    if (!alive) return;
    const side = teamOf(hurtEntity);
    if (!side) return;
    const st = entry(hurtEntity.id, p.id);
    st.a = 100;
    if (!st.alerted) {
      st.alerted = true;
      st.alertAt = system.currentTick;
    }
    reveal(p, side, 100);
    lookTowards(hurtEntity, safe(() => p.getHeadLocation()) ?? p.location);
  });

  // a friend falling dead in plain view puts the soldiers who saw it on alert
  world.afterEvents.entityDie.subscribe(({ deadEntity, damageSource }) => {
    if (!isSoldier(deadEntity) || !settings().stealth) return;
    const quiet = silent.delete(deadEntity.id);
    const p = playerBehind(damageSource.damagingEntity);
    const side = teamOf(deadEntity);
    const at = safe(() => deadEntity.location);
    if (!p || !side || !at) return;
    const body = add(at, { x: 0, y: 0.6, z: 0 });
    for (const mate of soldiersNear(deadEntity.dimension, at, quiet ? 6 : 14, side)) {
      const eye = safe(() => mate.getHeadLocation());
      if (!eye || clearSight(mate.dimension, eye, body) <= 0) continue;
      const st = entry(mate.id, p.id);
      if (st.a < 55) st.a = 55;
      lookTowards(mate, body);
    }
  });

  // a fresh life: nobody knows where you are
  world.afterEvents.playerSpawn.subscribe(({ player }) => {
    for (const map of Object.values(known)) map.delete(player.id);
    for (const k of [...aware.keys()]) if (k.endsWith(`|${player.id}`)) aware.delete(k);
    for (const t of TEAM_KEYS) setTag(player, t, !settings().stealth && teamOf(player) === enemyOf(t));
  });
}
