// Grenades, smoke, rockets and tank shells.
import { EffectTypes, EntityDamageCause, system, world } from "@minecraft/server";
import { add, consumeHeld, cue, distance, id, isSoldier, isVehicle, normalize, NS, onUse, particle, players, safe, scale, settings, shake, sound, sub, tell } from "./core.js";
import { noteHit } from "./teams.js";

/** An explosion: blocks break only when the Destruction setting is on. @param {import("@minecraft/server").Dimension} dim @param {import("@minecraft/server").Vector3} at @param {number} radius @param {import("@minecraft/server").Entity} [source] */
export function explode(dim, at, radius, source) {
  safe(() => dim.createExplosion(at, radius, { breaksBlocks: settings().destruction, causesFire: false, source }));
  sound(dim, `${NS}.explosion`, at, 1.2, 0.9 + Math.random() * 0.2);
  particle(dim, `${NS}:wreck_fire`, at);
  for (const p of players()) {
    const d = safe(() => (p.dimension.id === dim.id ? distance(p.location, at) : 999)) ?? 999;
    if (d < 30) shake(p, Math.min(0.6, 3 / (d + 2)), 0.5);
  }
}

/** Live rockets and tank shells, for their smoke trails. @type {Set<import("@minecraft/server").Entity>} */
const flying = new Set();
/** Smoke clouds: where, until when. @type {Array<{dim: import("@minecraft/server").Dimension, at: import("@minecraft/server").Vector3, until: number}>} */
const clouds = [];

const WARHEADS = { [id("rocket")]: { radius: 3.2, direct: 80 }, [id("tank_shell")]: { radius: 3.8, direct: 140 } };

/** A flashbang goes off: everyone within 14 blocks who has a clear line to it is blinded and stunned, more the
 * closer they are and the more they faced it. @param {import("@minecraft/server").Dimension} dim @param {import("@minecraft/server").Vector3} at */
function flash(dim, at) {
  particle(dim, `${NS}:flash`, at);
  sound(dim, `${NS}.explosion`, at, 1.0, 1.9);
  for (const e of safe(() => dim.getEntities({ location: at, maxDistance: 14 })) ?? []) {
    const isPlayer = e.typeId === "minecraft:player";
    if (!isPlayer && !isSoldier(e)) continue;
    const head = safe(() => e.getHeadLocation());
    if (!head) continue;
    const toFlash = sub(at, head);
    const d = Math.hypot(toFlash.x, toFlash.y, toFlash.z);
    const dir = normalize(toFlash);
    const wall = safe(() => dim.getBlockFromRay(head, dir, { maxDistance: Math.max(0.1, d - 0.4), includePassableBlocks: false }));
    if (wall) continue; // behind cover
    const view = safe(() => e.getViewDirection()) ?? dir;
    const facing = Math.max(0, view.x * dir.x + view.y * dir.y + view.z * dir.z);
    const strength = Math.max(0, 1 - d / 14) * (0.5 + 0.5 * facing);
    const ticks = Math.round(40 + 140 * strength);
    if (isPlayer) {
      safe(() => e.addEffect("blindness", ticks, { amplifier: 0, showParticles: false }));
      safe(() => e.addEffect("nausea", ticks + 60, { amplifier: 0, showParticles: false }));
      shake(/** @type {import("@minecraft/server").Player} */ (e), 0.35, 1.2);
    } else {  // soldiers stagger, half-blind: slow and weak
      safe(() => e.addEffect("slowness", ticks, { amplifier: 3, showParticles: false }));
      safe(() => e.addEffect("weakness", ticks, { amplifier: 2, showParticles: false }));
      safe(() => e.addEffect("blindness", ticks, { amplifier: 0, showParticles: false }));
    }
  }
}

/** Charges each player has placed: player id -> charges. @type {Map<string, import("@minecraft/server").Entity[]>} */
const charges = new Map();

/** Places a C4 charge where the player is looking (within reach) or at their feet. @param {import("@minecraft/server").Player} player */
function placeCharge(player) {
  const eye = player.getHeadLocation();
  const look = player.getViewDirection();
  const hit = safe(() => player.dimension.getBlockFromRay(eye, look, { maxDistance: 5, includePassableBlocks: false }));
  const at = hit ? add(add(hit.block.location, hit.faceLocation), scale(look, -0.25)) : player.location;
  const charge = safe(() => player.dimension.spawnEntity(id("c4_charge"), at));
  if (!charge) return;
  safe(() => charge.setDynamicProperty("fl:owner", player.id));
  const mine = (charges.get(player.id) ?? []).filter((c) => safe(() => c.isValid));
  mine.push(charge);
  charges.set(player.id, mine);
  consumeHeld(player);
  cue(player, `${NS}.click`, 1, 1.6);
  tell(player, `§7C4 placed (${mine.length} armed). Use the §fC4 Detonator§7 to fire.`);
}

/** Fires every charge the player placed. @param {import("@minecraft/server").Player} player */
function detonate(player) {
  const mine = (charges.get(player.id) ?? []).filter((c) => safe(() => c.isValid));
  // charges from before a reload of the world: find them by owner
  const found = safe(() => player.dimension.getEntities({ type: id("c4_charge") }))?.filter((c) => safe(() => c.getDynamicProperty("fl:owner")) === player.id) ?? [];
  const all = [...new Set([...mine, ...found])];
  charges.delete(player.id);
  cue(player, `${NS}.click`, 1, 0.7);
  if (!all.length) {
    tell(player, "§7No C4 armed.");
    return;
  }
  all.forEach((c, i) => system.runTimeout(() => {
    if (!safe(() => c.isValid)) return;
    const at = c.location;
    const dim = c.dimension;
    safe(() => c.remove());
    explode(dim, at, 4.5, player);
  }, 4 + i * 3));
}

export function init() {
  onUse((player, item, repeat) => {
    if (item.typeId === id("c4")) {
      if (!repeat) placeCharge(player);
      return true;
    }
    if (item.typeId === id("detonator")) {
      if (!repeat) detonate(player);
      return true;
    }
    return false;
  });
  world.afterEvents.entitySpawn.subscribe(({ entity }) => {
    const type = entity.typeId;
    if (WARHEADS[type]) {
      flying.add(entity);
      return;
    }
    if (type === id("frag_grenade")) {
      sound(entity.dimension, `${NS}.grenade_pin`, entity.location);
      const owner = safe(() => entity.getComponent("minecraft:projectile")?.owner);
      system.runTimeout(() => {
        if (!safe(() => entity.isValid)) return;
        const at = entity.location;
        const dim = entity.dimension;
        safe(() => entity.remove());
        explode(dim, at, 3.0, owner);
      }, 50);
    }
    if (type === id("flashbang")) {
      sound(entity.dimension, `${NS}.grenade_pin`, entity.location, 1, 1.2);
      system.runTimeout(() => {
        if (!safe(() => entity.isValid)) return;
        const at = entity.location;
        const dim = entity.dimension;
        safe(() => entity.remove());
        flash(dim, at);
      }, 30);
    }
    if (type === id("smoke_grenade")) {
      sound(entity.dimension, `${NS}.grenade_pin`, entity.location, 1, 0.8);
      system.runTimeout(() => {
        if (!safe(() => entity.isValid)) return;
        const at = entity.location;
        const dim = entity.dimension;
        safe(() => entity.remove());
        sound(dim, "random.fizz", at, 1, 0.6);
        clouds.push({ dim, at, until: system.currentTick + 20 * 20 });
      }, 30);
    }
  });

  /** @param {{projectile: import("@minecraft/server").Entity, dimension: import("@minecraft/server").Dimension, location: import("@minecraft/server").Vector3, source?: import("@minecraft/server").Entity}} e @param {import("@minecraft/server").Entity} [hit] */
  const warhead = (e, hit) => {
    const type = safe(() => e.projectile.typeId);
    const w = type ? WARHEADS[type] : undefined;
    if (!w) return;
    flying.delete(e.projectile);
    const owner = e.source ?? safe(() => e.projectile.getComponent("minecraft:projectile")?.owner);
    if (hit && isVehicle(hit)) {
      noteHit(hit, type === id("rocket") ? "Rocket" : "Tank Cannon", false);
      safe(() => hit.applyDamage(w.direct, { cause: EntityDamageCause.entityExplosion, damagingEntity: owner }));
    }
    const at = e.location;
    const dim = e.dimension;
    system.run(() => explode(dim, at, w.radius, owner));
  };
  world.afterEvents.projectileHitBlock.subscribe((e) => warhead(e));
  world.afterEvents.projectileHitEntity.subscribe((e) => warhead(e, safe(() => e.getEntityHit().entity)));

  system.runInterval(() => {
    for (const r of flying) {
      if (!safe(() => r.isValid)) {
        flying.delete(r);
        continue;
      }
      particle(r.dimension, `${NS}:rocket_trail`, r.location);
    }
  }, 2);

  // Smoke screens: a thick cloud, and anyone inside is hidden (invisible to sight-based targeting).
  system.runInterval(() => {
    const now = system.currentTick;
    for (let i = clouds.length - 1; i >= 0; i--) {
      const c = clouds[i];
      if (c.until < now) {
        clouds.splice(i, 1);
        continue;
      }
      particle(c.dim, `${NS}:smoke_screen`, c.at);
      for (const e of safe(() => c.dim.getEntities({ location: c.at, maxDistance: 4.5 })) ?? []) {
        if (e.typeId === "minecraft:player" || e.typeId.startsWith(`${NS}:nato_`) || e.typeId.startsWith(`${NS}:redfang_`)) {
          safe(() => e.addEffect(EffectTypes.get("invisibility") ?? "invisibility", 30, { showParticles: false }));
        }
      }
    }
  }, 15);
}
