// Grenades, smoke, rockets and tank shells.
import { EffectTypes, EntityDamageCause, system, world } from "@minecraft/server";
import { add, smokeClouds, consumeHeld, cue, distance, id, isSoldier, isVehicle, normalize, NS, onUse, particle, players, safe, scale, settings, shake, sound, sub, teamOf, tell } from "./core.js";
import { noteHit } from "./teams.js";
import { noise } from "./stealth.js";

/** An explosion: blocks break only when the Destruction setting is on. @param {import("@minecraft/server").Dimension} dim @param {import("@minecraft/server").Vector3} at @param {number} radius @param {import("@minecraft/server").Entity} [source] */
export function explode(dim, at, radius, source) {
  safe(() => dim.createExplosion(at, radius, { breaksBlocks: settings().destruction, causesFire: false, source }));
  sound(dim, `${NS}.explosion`, at, 1.2, 0.9 + Math.random() * 0.2);
  if (source) noise(source, at, 48);
  particle(dim, `${NS}:wreck_fire`, at);
  for (const p of players()) {
    const d = safe(() => (p.dimension.id === dim.id ? distance(p.location, at) : 999)) ?? 999;
    if (d < 30) shake(p, Math.min(0.6, 3 / (d + 2)), 0.5);
  }
}

/** Fragments and blast round a small explosive round (no block damage): full damage at the centre, none at `radius`.
 * @param {import("@minecraft/server").Dimension} dim @param {import("@minecraft/server").Vector3} at @param {number} radius
 * @param {number} damage @param {import("@minecraft/server").Entity} [source] */
export function splash(dim, at, radius, damage, source) {
  for (const e of safe(() => dim.getEntities({ location: at, maxDistance: radius + 1 })) ?? []) {
    if (!(e.typeId === "minecraft:player" || isSoldier(e) || isVehicle(e))) continue;
    const d = distance(add(e.location, { x: 0, y: 0.9, z: 0 }), at);
    const dmg = damage * (1 - d / radius);
    if (dmg < 0.3) continue;
    safe(() => e.applyDamage(dmg, { cause: EntityDamageCause.entityExplosion, damagingEntity: source }));
  }
}

/** Live rockets and tank shells, for their smoke trails. @type {Set<import("@minecraft/server").Entity>} */
const flying = new Set();
/** Smoke clouds: where, until when. */
const clouds = smokeClouds;

const WARHEADS = {
  [id("rocket")]: { radius: 3.2, direct: 80, arm: 0 }, [id("tank_shell")]: { radius: 3.8, direct: 140, arm: 0 },
  // a 40 mm grenade arms only after spinning for some 20 metres: closer, it just strikes (a dud)
  [id("grenade_40mm")]: { radius: 2.6, direct: 30, arm: 6 },
};
/** When each warhead was fired (to arm the 40 mm grenades). @type {Map<string, number>} */
const launched = new Map();
/** Top speed of a rocket with a motor (blocks a tick: the PG-7V's 295 m/s). */
const MOTOR_TOP = 14.5;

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

/** Burning patches left by Molotovs. @type {Array<{dim: import("@minecraft/server").Dimension, at: import("@minecraft/server").Vector3, until: number, owner?: import("@minecraft/server").Entity}>} */
const fires = [];

/** A Molotov bursts: burning fuel spreads over a patch that sets anyone in it alight for 8 seconds (real fire on the
 * ground only with the Destruction setting). @param {import("@minecraft/server").Dimension} dim @param {import("@minecraft/server").Vector3} at @param {import("@minecraft/server").Entity} [owner] */
function burst(dim, at, owner) {
  sound(dim, `${NS}.molotov`, at, 1, 0.95 + Math.random() * 0.1);
  fires.push({ dim, at: { ...at }, until: system.currentTick + 160, owner });
  if (!settings().destruction) return;
  for (let i = 0; i < 6; i++) {
    const p = { x: Math.floor(at.x + Math.random() * 4 - 2), y: Math.floor(at.y), z: Math.floor(at.z + Math.random() * 4 - 2) };
    safe(() => {
      const b = dim.getBlock(p);
      const below = dim.getBlock({ ...p, y: p.y - 1 });
      if (b?.isAir && below && !below.isAir) b.setType("minecraft:fire");
    });
  }
}

/** Planted IEDs: the charge, the side that planted it, the tick it arms. @type {Array<{e: import("@minecraft/server").Entity, team: string | undefined, arms: number, owner?: import("@minecraft/server").Player}>} */
const ieds = [];

/** Plants an IED where the player looks (on the ground within reach) or at their feet; it arms after 3 seconds.
 * @param {import("@minecraft/server").Player} player */
function plantIed(player) {
  const eye = player.getHeadLocation();
  const look = player.getViewDirection();
  const hit = safe(() => player.dimension.getBlockFromRay(eye, look, { maxDistance: 5, includePassableBlocks: false }));
  const at = hit ? add(add(hit.block.location, hit.faceLocation), { x: 0, y: 0.05, z: 0 }) : player.location;
  const charge = safe(() => player.dimension.spawnEntity(id("ied_charge"), at));
  if (!charge) return;
  const team = teamOf(player);
  safe(() => charge.setDynamicProperty("fl:team", team ?? ""));
  ieds.push({ e: charge, team, arms: system.currentTick + 60, owner: player });
  consumeHeld(player);
  cue(player, `${NS}.ied_beep`, 0.6, 1.2);
  tell(player, "§7IED planted: it arms in 3 seconds and goes off when an enemy comes near.");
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
    if (item.typeId === id("ied")) {
      if (!repeat) plantIed(player);
      return true;
    }
    return false;
  });
  world.afterEvents.entitySpawn.subscribe(({ entity }) => {
    const type = entity.typeId;
    if (WARHEADS[type]) {
      flying.add(entity);
      launched.set(entity.id, system.currentTick);
      if (launched.size > 300) launched.delete(launched.keys().next().value ?? "");
      // the Red Fang's RPG gunners fire the PG-7V too: its motor lights a few metres out
      const owner = safe(() => entity.getComponent("minecraft:projectile")?.owner);
      if (type === id("rocket") && owner?.typeId === id("redfang_rpg")) safe(() => entity.addTag("fl_motor"));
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
    const age = system.currentTick - (launched.get(e.projectile.id) ?? -999);
    launched.delete(e.projectile.id);
    if (w.arm && age < w.arm) {
      // not armed yet: it strikes like a stone and lies there
      if (hit) safe(() => hit.applyDamage(6, { cause: EntityDamageCause.projectile, damagingEntity: owner }));
      sound(e.dimension, `${NS}.cover`, e.location, 1, 0.6);
      particle(e.dimension, `${NS}:impact_dust`, e.location);
      return;
    }
    if (hit && isVehicle(hit)) {
      noteHit(hit, type === id("rocket") ? "Rocket" : "Tank HE", false);
      // shaped-charge rockets go through armour; a tank's HE shell is meant for soft targets
      const armour = hit.typeId === id("tank") ? (type === id("rocket") ? 1 : 0.4) : hit.typeId === id("apc") ? (type === id("rocket") ? 1 : 0.7) : 1;
      safe(() => hit.applyDamage(w.direct * armour, { cause: EntityDamageCause.entityExplosion, damagingEntity: owner }));
    }
    const at = e.location;
    const dim = e.dimension;
    system.run(() => explode(dim, at, w.radius, owner));
  };
  world.afterEvents.projectileHitBlock.subscribe((e) => warhead(e));
  world.afterEvents.projectileHitEntity.subscribe((e) => warhead(e, safe(() => e.getEntityHit().entity)));
  // Molotovs burst where they land (thrown by players and by Red Fang demolitionists)
  /** @param {{projectile: import("@minecraft/server").Entity, dimension: import("@minecraft/server").Dimension, location: import("@minecraft/server").Vector3, source?: import("@minecraft/server").Entity}} e */
  const molotov = (e) => {
    if (safe(() => e.projectile.typeId) !== id("molotov")) return;
    const owner = e.source ?? safe(() => e.projectile.getComponent("minecraft:projectile")?.owner);
    const at = e.location;
    const dim = e.dimension;
    system.run(() => {
      safe(() => e.projectile.remove());
      burst(dim, at, owner);
    });
  };
  world.afterEvents.projectileHitBlock.subscribe(molotov);
  world.afterEvents.projectileHitEntity.subscribe(molotov);

  // Burning patches: flames, and anyone standing in one catches fire
  system.runInterval(() => {
    const now = system.currentTick;
    for (let i = fires.length - 1; i >= 0; i--) {
      const f = fires[i];
      if (f.until < now) {
        fires.splice(i, 1);
        continue;
      }
      for (let k = 0; k < 3; k++) particle(f.dim, "minecraft:basic_flame_particle", add(f.at, { x: Math.random() * 3 - 1.5, y: 0.2, z: Math.random() * 3 - 1.5 }));
      if ((now - f.until) % 20 === 0) sound(f.dim, `${NS}.fire_burn`, f.at, 0.7, 1);
      for (const e of safe(() => f.dim.getEntities({ location: f.at, maxDistance: 2.4 })) ?? []) {
        if (e.typeId === "minecraft:item" || e.typeId.startsWith(`${NS}:corpse`)) continue;
        safe(() => e.setOnFire(4, true));
        if (f.owner && e !== f.owner) noteHit(e, "Molotov", false);
      }
    }
  }, 5);

  // IEDs: once armed, an enemy of the planter's side coming within 2.5 blocks sets one off (a beep, then the blast)
  system.runInterval(() => {
    const now = system.currentTick;
    for (let i = ieds.length - 1; i >= 0; i--) {
      const d = ieds[i];
      if (!safe(() => d.e.isValid)) {
        ieds.splice(i, 1);
        continue;
      }
      if (now < d.arms) continue;
      const near = safe(() => d.e.dimension.getEntities({ location: d.e.location, maxDistance: 2.5 })) ?? [];
      const enemy = near.find((e) => (e.typeId === "minecraft:player" || isSoldier(e) || isVehicle(e)) && (!d.team || teamOf(e) !== d.team));
      if (!enemy) continue;
      ieds.splice(i, 1);
      const at = d.e.location;
      const dim = d.e.dimension;
      sound(dim, `${NS}.ied_beep`, at, 1, 1.5);
      system.runTimeout(() => {
        safe(() => d.e.remove());
        explode(dim, at, 4.2, d.owner);
      }, 8);
    }
  }, 4);
  // IEDs planted before the world was reloaded
  system.runTimeout(() => {
    for (const dimId of ["minecraft:overworld", "minecraft:nether", "minecraft:the_end"]) {
      for (const e of safe(() => world.getDimension(dimId).getEntities({ type: id("ied_charge") })) ?? []) {
        const t = safe(() => e.getDynamicProperty("fl:team"));
        ieds.push({ e, team: typeof t === "string" && t ? t : undefined, arms: 0 });
      }
    }
  }, 40);

  system.runInterval(() => {
    for (const r of flying) {
      if (!safe(() => r.isValid)) {
        flying.delete(r);
        continue;
      }
      if (r.typeId !== id("grenade_40mm")) particle(r.dimension, `${NS}:rocket_trail`, r.location);
      // a rocket motor burns for its first half second or so, speeding the rocket up to its top speed
      const age = system.currentTick - (launched.get(r.id) ?? system.currentTick);
      if (age >= 2 && age <= 12 && safe(() => r.hasTag("fl_motor"))) {
        const v = safe(() => r.getVelocity());
        const speed = v ? Math.hypot(v.x, v.y, v.z) : 0;
        if (v && speed > 0.1 && speed < MOTOR_TOP) {
          safe(() => r.applyImpulse(scale(v, Math.min(2.5, MOTOR_TOP - speed) / speed)));
          particle(r.dimension, `${NS}:muzzle_flash`, r.location);
        }
      }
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
