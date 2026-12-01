// Firearms: the trigger (automatic fire while the trigger is held, single shots, pump and bolt actions), bullets
// handed to the ballistics simulation, the universal recoil (the view kicks up and sideways and recovers) and
// spread (hip, aimed, moving, bloom that grows with sustained fire), magazines and reloads, jams and malfunctions,
// attachments (their effects, their models on the gun, scopes, night vision, lasers and flashlights), the
// third-person aiming pose and the AI soldiers' shots.
import { EasingType, EntitySwingSource, system, world } from "@minecraft/server";
import {
  particleWith,
  add, countItem, cue, getNumber, id, isCreative, isVehicle, normalize, NS, particle, players, safe, scale, settings,
  shake, sound, sub, takeItem, notify, onUse, heldItem, distance,
} from "./core.js";
import { noteHit } from "./teams.js";
import { attachment, fitted, modifiers } from "./attachments.js";
import * as ballistics from "./ballistics.js";
import { GUN_DATA } from "./gundata.js";
import { crewWeapon } from "./vehicles.js";
import { lit, noise } from "./stealth.js";
import { suppressionOf } from "./tactics.js";

/**
 * A gun's stats (from tools/gen/defs.py through gundata.js).
 * @typedef {object} Gun
 * @property {string} key        short name (animations)
 * @property {string} name
 * @property {string} caliber
 * @property {string} ammo       reserve ammunition item
 * @property {number} mag        rounds per magazine
 * @property {"auto" | "semi" | "pump" | "bolt" | "launcher"} mode
 * @property {number} rpm        rounds per minute (semi: the fastest follow-up)
 * @property {number} damage     per bullet or pellet at the muzzle
 * @property {number} [pellets]
 * @property {number} velocity   muzzle velocity, m/s
 * @property {number} drag       fraction of speed lost per block
 * @property {number} headshot   damage multiplier
 * @property {number} hip        spread in degrees, hip fire
 * @property {number} ads        spread in degrees, crouched (aiming)
 * @property {number} vrec       degrees the view kicks up per shot
 * @property {number} hrec       degrees the view kicks sideways (either way) per shot
 * @property {number} bloom      degrees of spread added per shot (decays)
 * @property {number} moa        mechanical accuracy: the group the gun itself shoots, in minutes of angle
 * @property {number} handling   how hard it is to hold steady (1 a carbine; pistols and machine guns more)
 * @property {number} bias       which way the muzzle drifts under recoil (-1 left .. 1 right)
 * @property {string} sound
 * @property {number} jam        chance per round of a stoppage (a quarter of them are malfunctions)
 * @property {"rifle" | "pistol" | "launcher"} pose
 * @property {string} [projectile]  fires this entity instead of a bullet
 * @property {number} [power]       its launch speed
 * @property {number} [scope]       the magnification of its factory scope
 * @property {Record<string, Array<[number, string]>>} cues  sounds (and "eject") per action, at ticks into it
 * @property {string} casing        the spent casing it throws: pistol, brass, steel, shell, big or none
 * @property {Record<Action | "fire" | "draw" | "inspect" | "mode" | "reload_empty", number>} timing  ticks of each animated action
 * @property {string[]} slots
 * @property {number} reload     ticks (timing.reload)
 */
/** @typedef {"reload" | "reload_empty" | "jam" | "malfunction"} Action */
/** @typedef {"auto" | "burst" | "semi" | "gl"} FireMode */

/** @type {Record<string, Gun>} */
export const GUNS = {};
for (const [gid, g] of Object.entries(/** @type {Record<string, Omit<Gun, "reload">>} */ (/** @type {unknown} */ (GUN_DATA.guns)))) {
  GUNS[gid] = { ...g, reload: g.timing.reload };
}
export const GUN_IDS = Object.keys(GUNS);

/** Where the sights are zeroed, blocks: the bullet crosses the line of sight again there. */
const ZERO = { pistol: 25, rifle: 100, launcher: 50 };
/** Ticks the trigger counts as held after a use (holding the button repeats the use every few ticks). */
const TRIGGER_WINDOW = 5;

// ------------------------------------------------------------------ telling the gun's model what to play

const ACTIONS = /** @type {Record<string, number>} */ (GUN_DATA.actions);
const SHOT_STATES = Number(GUN_DATA.shotStates);
/** Per player: the action shown and the tick it ends (it is then set back to none). @type {Map<string, {act: number, until: number}>} */
const shownAction = new Map();
/** Per player: the shot counter the model watches. @type {Map<string, number>} */
const shotCount = new Map();

/** Sets a player property the gun's model reads (player properties reach every client). @param {import("@minecraft/server").Player} player @param {string} name @param {number} value */
function prop(player, name, value) {
  safe(() => player.setProperty(`${NS}:${name}`, value));
}

/**
 * Tells the gun's model which animation to play (frontline:act for the action's length; the fire animation through
 * the frontline:shot counter, so every shot restarts it).
 * @param {import("@minecraft/server").Player} player @param {string} gunId @param {Action | "fire" | "draw" | "inspect" | "mode"} action @param {number} [ticks]
 */
export function animate(player, gunId, action, ticks) {
  const g = GUNS[gunId];
  if (action === "fire") {
    const n = ((shotCount.get(player.id) ?? 0) + 1) % SHOT_STATES;
    shotCount.set(player.id, n);
    prop(player, "shot", n);
    return;
  }
  const act = ACTIONS[action] ?? 0;
  shownAction.set(player.id, { act, until: system.currentTick + (ticks ?? g.timing[action]) });
  prop(player, "act", act);
  playCues(player, gunId, action, act);
}

/** Plays an action's sounds in step with its animation (magazine out and in, bolts, slides, pumps, shells) and
 * throws out casings where the action ejects them. Stops if the gun leaves the hand or another action starts.
 * @param {import("@minecraft/server").Player} player @param {string} gunId @param {string} action @param {number} act */
function playCues(player, gunId, action, act) {
  const g = GUNS[gunId];
  for (const [tick, name] of g.cues?.[action] ?? []) {
    const run = () => {
      if (!safe(() => player.isValid) || heldItem(player)?.typeId !== gunId) return;
      if (act && shownAction.get(player.id)?.act !== act) return;
      if (name === "eject") ejectCasing(player, g);
      else sound(player.dimension, `${NS}.${name}`, player.location, 0.9, 0.95 + Math.random() * 0.1);
    };
    if (tick <= 0) run();
    else system.runTimeout(run, tick);
  }
}

/** Per player: the tick of the last casing landing sound (automatic fire throws many; a few are heard). */
const lastTinkle = new Map();

/** A spent casing out of the ejection port, to the right and up, spinning; it lands with a tinkle (a hull with a
 * tock). @param {import("@minecraft/server").Player} player @param {Gun} g */
function ejectCasing(player, g) {
  if (!g.casing || g.casing === "none") return;
  const eye = player.getHeadLocation();
  const look = player.getViewDirection();
  const right = normalize({ x: -look.z, y: 0, z: look.x });
  const port = add(eye, add(scale(look, g.pose === "pistol" ? 0.45 : 0.55), add(scale(right, 0.28), { x: 0, y: -0.2, z: 0 })));
  const kick = normalize(add(add(scale(right, 1.0), { x: 0, y: 0.8 + Math.random() * 0.4, z: 0 }), scale(look, -0.25 + Math.random() * 0.2)));
  particleWith(player.dimension, `${NS}:casing_${g.casing}`, port, { "variable.eject": kick, "variable.speed": 2.6 + Math.random() * 1.2 });
  const now = system.currentTick;
  if (now - (lastTinkle.get(player.id) ?? -100) < 4) return;
  lastTinkle.set(player.id, now);
  const feet = add(player.location, scale(right, 0.8));
  system.runTimeout(() => sound(player.dimension, `${NS}.${g.casing === "shell" ? "casing_shell" : "casing"}`, feet, 0.6, 0.9 + Math.random() * 0.25), 12 + Math.floor(Math.random() * 6));
}

/** Per listener: the tick of the last distant report they heard. */
const lastDistant = new Map();

/** The report of a shot as heard far away: muffled, and late by the time sound takes to cover the distance (343 m/s,
 * 1 block = 1 m). @param {import("@minecraft/server").Player} shooter @param {Gun} g */
function distantReport(shooter, g) {
  const at = shooter.location;
  const kind = g.damage >= 13 || (g.pellets ?? 1) > 1 || g.projectile ? "heavy" : g.velocity < 500 ? "light" : "rifle";
  for (const p of players()) {
    if (p === shooter || p.dimension.id !== shooter.dimension.id) continue;
    const d = distance(p.location, at);
    if (d < 40 || d > 420) continue;
    const now = system.currentTick;
    if (now - (lastDistant.get(p.id) ?? -100) < 3) continue;
    lastDistant.set(p.id, now);
    const volume = Math.max(0.12, Math.min(0.9, 30 / d));
    system.runTimeout(() => safe(() => p.playSound(`${NS}.distant_${kind}`, { volume, pitch: 0.9 + Math.random() * 0.15 })), Math.max(1, Math.round(d / 17.15)));
  }
}

/** Ends actions whose time is up (back to none, so the same action can play again). */
function endActions() {
  const now = system.currentTick;
  for (const p of players()) {
    const a = shownAction.get(p.id);
    if (a && a.until <= now) {
      shownAction.delete(p.id);
      prop(p, "act", 0);
    }
  }
}

/** The action a player's gun is showing (draw, inspect...), if any. @param {import("@minecraft/server").Player} player */
export function busyWith(player) {
  const a = shownAction.get(player.id);
  if (!a || a.until <= system.currentTick) return undefined;
  return Object.keys(ACTIONS).find((k) => ACTIONS[k] === a.act);
}

/** The fire modes a gun offers, TaCZ-style: automatics switch between auto, 3-round burst and semi; with an underbarrel
 * grenade launcher fitted, GL too. @param {Gun} g @param {import("./attachments.js").Mods} [mods] @returns {FireMode[]} */
export function modesOf(g, mods) {
  /** @type {FireMode[]} */
  const modes = g.mode === "auto" ? ["auto", "burst", "semi"] : ["semi"];
  if (mods?.ugl) modes.push("gl"); // an underbarrel grenade launcher fitted
  return modes;
}

/** The fire mode a player has chosen for a gun. @param {import("@minecraft/server").Player} player @param {string} gunId @returns {FireMode} */
export function fireMode(player, gunId) {
  const item = heldItem(player);
  const modes = modesOf(GUNS[gunId], item?.typeId === gunId ? modifiers(item) : undefined);
  const v = safe(() => player.getDynamicProperty(`fl:mode:${gunId}`));
  return typeof v === "string" && modes.includes(/** @type {FireMode} */ (v)) ? /** @type {FireMode} */ (v) : modes[0];
}

/** Switches to the gun's next fire mode (using the gun while sprinting). @param {import("@minecraft/server").Player} player @param {string} gunId */
export function switchMode(player, gunId) {
  const g = GUNS[gunId];
  const item = heldItem(player);
  const modes = modesOf(g, item?.typeId === gunId ? modifiers(item) : undefined);
  if (modes.length < 2) return;
  const next = modes[(modes.indexOf(fireMode(player, gunId)) + 1) % modes.length];
  safe(() => player.setDynamicProperty(`fl:mode:${gunId}`, next));
  animate(player, gunId, "mode");
  cue(player, `${NS}.click`, 0.9, 1.4);
  notify(player, next === "gl" ? `§f40mm grenade launcher ${uglLoaded(player, gunId) ? "§aLOADED" : "§6EMPTY - left click to load"}`
    : `§f${g.name} §e${next.toUpperCase()}`, 30);
}

// ------------------------------------------------------------------ the underbarrel grenade launcher

const AMMO_40 = id("ammo_40mm");
/** Muzzle velocity of a 40x46mm grenade, blocks a tick (76 m/s). */
export const GL_SPEED = 3.8;
/** Ticks to load the launcher: open the breech, a round in, close it. */
const UGL_LOAD = 50;
/** Players loading their launcher: until when. @type {Map<string, number>} */
const uglLoading = new Map();

/** @param {import("@minecraft/server").Player} player @param {string} gunId */
export const uglLoaded = (player, gunId) => safe(() => player.getDynamicProperty(`fl:ugl:${gunId}`)) === 1;

/** How far a 40 mm grenade carries when fired at the view's pitch (flat ground, no drag), in blocks. @param {number} pitch */
export function grenadeRange(pitch) {
  const a = (-pitch * Math.PI) / 180;
  const g = 0.0245;
  const v = GL_SPEED;
  const vy = v * Math.sin(a);
  const vx = v * Math.cos(a);
  const t = (vy + Math.sqrt(vy * vy + 2 * g * 1.6)) / g; // from eye height back down to the ground
  return Math.max(0, vx * t);
}

/** Loads the underbarrel launcher (one 40mm grenade from the inventory). @param {import("@minecraft/server").Player} player @param {string} gunId */
function loadUGL(player, gunId) {
  if (uglLoading.has(player.id) || uglLoaded(player, gunId)) return;
  if (!isCreative(player) && countItem(player, AMMO_40) < 1) {
    cue(player, `${NS}.dry_fire`);
    notify(player, "§cNo 40mm grenades", 30);
    return;
  }
  const now = system.currentTick;
  uglLoading.set(player.id, now + UGL_LOAD);
  cue(player, `${NS}.bolt_open`, 0.9, 0.8);
  system.runTimeout(() => cue(player, `${NS}.shell_in`, 1, 0.7), 22);
  system.runTimeout(() => {
    uglLoading.delete(player.id);
    if (!safe(() => player.isValid) || heldItem(player)?.typeId !== gunId) return;
    if (!isCreative(player) && !takeItem(player, AMMO_40, 1)) return;
    safe(() => player.setDynamicProperty(`fl:ugl:${gunId}`, 1));
    cue(player, `${NS}.bolt_close`, 1, 0.75);
  }, UGL_LOAD);
}

/** Fires the underbarrel launcher, or loads it when empty. @param {import("@minecraft/server").Player} player @param {string} gunId */
function fireUGL(player, gunId) {
  const st = stateOf(player);
  const now = system.currentTick;
  if (st.next > now || uglLoading.has(player.id)) return;
  if (!uglLoaded(player, gunId)) {
    loadUGL(player, gunId);
    return;
  }
  safe(() => player.setDynamicProperty(`fl:ugl:${gunId}`, 0));
  st.next = now + 10;
  const eye = player.getHeadLocation();
  const look = player.getViewDirection();
  const dim = player.dimension;
  const at = add(eye, add(scale(look, 1.2), { x: 0, y: -0.35, z: 0 }));
  const proj = safe(() => dim.spawnEntity(id("grenade_40mm"), at));
  const comp = proj ? safe(() => proj.getComponent("minecraft:projectile")) : undefined;
  if (comp) {
    comp.owner = player;
    safe(() => comp.shoot(scale(scatter(look, 0.6), GL_SPEED)));
  }
  sound(dim, `${NS}.gl_fire`, eye, 1, 0.95 + Math.random() * 0.1);
  particle(dim, `${NS}:gun_smoke`, at);
  noise(player, eye, 48);
  kick(player, st, 3.2, (Math.random() - 0.5) * 0.8);
  st.lastShot = now;
  shake(player, 0.12, 0.1);
  system.runTimeout(() => loadUGL(player, gunId), 12); // reload straight after, if there is a round
}

/** @type {Record<string, string[]>} */
const POSE_IDS = { rifle: [], pistol: [], launcher: [] };
for (const [key, g] of Object.entries(GUNS)) POSE_IDS[g.pose].push(key);

// ------------------------------------------------------------------ per-player state

/**
 * @typedef {object} State
 * @property {number} next       tick of the next allowed shot
 * @property {number} trigger    tick until which the trigger is held
 * @property {boolean} firing    an automatic gun is firing
 * @property {number} acc        ticks banked towards the next automatic shot
 * @property {number} bloom      degrees of spread from sustained fire
 * @property {number} owed       degrees of vertical kick not yet recovered
 * @property {number} lastShot
 * @property {string} attKey     the attachments shown on the gun in hand
 * @property {string[]} attShown
 * @property {number} attRefresh
 * @property {boolean} nv        night vision given by a scope
 * @property {number} warned     tick of the last "stopped" warning
 * @property {number} burst      rounds left in a burst
 * @property {string} held       the gun in hand last tick (to play the draw)
 * @property {number} modeAt     tick of the last fire-mode switch
 * @property {boolean} ads       aiming down the sights
 * @property {number} zoom       the magnification in use while aiming
 * @property {number} deep       the deep-zoom Slowness amplifier while aiming through a strong scope (-1: none)
 * @property {boolean} slowed    whether the scope's Slowness is on
 * @property {number} lastUse    tick of the last right click (a held button repeats it)
 * @property {number} run        rounds in the current string of fire (the muzzle climbs more over the first few)
 * @property {number} offV       recoil the shots carry that the view could not show (degrees up)
 * @property {number} offH       and sideways
 * @property {{tick: number, from: {x: number, y: number}, to: {x: number, y: number}} | undefined} camCheck  a kick to verify
 * @property {number} camFails   kicks the view did not follow
 * @property {boolean} camOK     the view follows kicks
 */
/** @type {Map<string, State>} */
const states = new Map();
/** @param {import("@minecraft/server").Player} player @returns {State} */
function stateOf(player) {
  let s = states.get(player.id);
  if (!s) {
    s = { next: 0, trigger: 0, firing: false, acc: 0, bloom: 0, owed: 0, lastShot: -100, attKey: "", attShown: [], attRefresh: 0, nv: false, warned: -100, burst: 0, held: "", modeAt: -100, ads: false, zoom: 1, deep: -1, slowed: false, lastUse: -100, run: 0, offV: 0, offH: 0, camCheck: undefined, camFails: 0, camOK: false };
    states.set(player.id, s);
  }
  return s;
}

/** Actions under way (reloads and clearing stoppages). @type {Map<string, {gun: string, done: number, kind: Action}>} */
const reloading = new Map();
/** Guns that have stopped: player -> the gun and what went wrong. @type {Map<string, {gun: string, kind: "jam" | "malfunction"}>} */
const stopped = new Map();

/** The magazine size of a gun item (attachments change it). @param {string} gun @param {import("@minecraft/server").ItemStack | undefined} item */
export function magSizeOf(gun, item) {
  const m = modifiers(item?.typeId === gun ? item : undefined);
  return Math.max(1, Math.round(GUNS[gun].mag * m.mag) + m.mag_add);
}

/** The magazine size of the gun a player holds. @param {import("@minecraft/server").Player} player @param {string} gun */
export function magSize(player, gun) {
  return magSizeOf(gun, heldItem(player));
}

/** Rounds in the magazine of a gun (stored per player and gun type; a new gun comes loaded). @param {import("@minecraft/server").Player} player @param {string} gun */
export function magOf(player, gun) {
  return getNumber(player, `fl:mag:${gun}`, GUNS[gun].mag);
}

/** @param {import("@minecraft/server").Player} player @param {string} gun @param {number} n */
export function setMag(player, gun, n) {
  safe(() => player.setDynamicProperty(`fl:mag:${gun}`, n));
}

/** What stopped a player's gun, if it has. @param {import("@minecraft/server").Player} player @param {string} gun */
export function stoppage(player, gun) {
  const s = stopped.get(player.id);
  return s && s.gun === gun ? s.kind : undefined;
}

/** @param {import("@minecraft/server").Player} player @param {string} gun */
export function reserveOf(player, gun) {
  return isCreative(player) ? 999 : countItem(player, GUNS[gun].ammo);
}

/** @param {import("@minecraft/server").Player} player */
export function isReloading(player) {
  return reloading.has(player.id);
}

/** @param {import("@minecraft/server").Player} player @param {string} gun */
export function startReload(player, gun) {
  const g = GUNS[gun];
  if (reloading.has(player.id)) return;
  if (stoppage(player, gun)) {
    clearStoppage(player, gun);
    return;
  }
  if (magOf(player, gun) >= magSize(player, gun)) return;
  if (reserveOf(player, gun) <= 0) {
    cue(player, `${NS}.dry_fire`);
    notify(player, `§cNo ${g.caliber} left`);
    return;
  }
  stateOf(player).firing = false;
  setAds(player, false);
  // TaCZ-style: a tactical reload while rounds remain; an empty reload (longer: the bolt or slide is released) when dry
  const kind = magOf(player, gun) > 0 ? "reload" : "reload_empty";
  const ticks = Math.max(8, Math.round(g.timing[kind] * modifiers(heldItem(player)).reload));
  reloading.set(player.id, { gun, done: system.currentTick + ticks, kind });
  animate(player, gun, kind, ticks);
  playerMotion(player, "reload");
  sound(player.dimension, `${NS}.reload`, player.location, 0.9, 30 / g.reload + 0.4);
}

/** Clears a jam (tap and rack) or a malfunction (strip the magazine, rack, reload): the action the stoppage needs.
 * @param {import("@minecraft/server").Player} player @param {string} gun */
export function clearStoppage(player, gun) {
  const kind = stoppage(player, gun);
  if (!kind || reloading.has(player.id)) return;
  const g = GUNS[gun];
  reloading.set(player.id, { gun, done: system.currentTick + g.timing[kind], kind });
  animate(player, gun, kind);
  playerMotion(player, kind === "jam" ? "rack" : "reload");
  sound(player.dimension, `${NS}.reload`, player.location, 0.8, kind === "jam" ? 1.4 : 0.9);
  notify(player, kind === "jam" ? "§eClearing the jam..." : "§eClearing the malfunction...", g.timing[kind]);
}

/** The arm motion seen by others (third person) while reloading or racking. @param {import("@minecraft/server").Player} player @param {"reload" | "rack"} motion */
function playerMotion(player, motion) {
  safe(() => player.playAnimation(`animation.${NS}.player.${motion}`, { controller: `${NS}_action`, blendOutTime: 0.2 }));
}

function finishReloads() {
  const now = system.currentTick;
  for (const p of players()) {
    const r = reloading.get(p.id);
    if (!r || r.done > now) continue;
    reloading.delete(p.id);
    const g = GUNS[r.gun];
    if (r.kind === "jam") {
      stopped.delete(p.id);
      setMag(p, r.gun, Math.max(0, magOf(p, r.gun) - 1)); // the stuck round is thrown out
      cue(p, `${NS}.click`, 0.8, 1.2);
      notify(p, "§aCleared");
      continue;
    }
    if (r.kind === "malfunction") {
      stopped.delete(p.id);
      setMag(p, r.gun, Math.max(0, magOf(p, r.gun) - 2)); // two rounds lost in the double feed
    }
    const need = magSize(p, r.gun) - magOf(p, r.gun);
    const got = need <= 0 ? 0 : isCreative(p) ? need : takeItem(p, g.ammo, need);
    setMag(p, r.gun, magOf(p, r.gun) + got);
    cue(p, `${NS}.click`, 0.8, 1.2);
    if (r.kind === "malfunction") notify(p, "§aCleared and reloaded");
  }
}

/** Cancels a reload when the player switches away. @param {import("@minecraft/server").Player} player @param {string | undefined} held */
export function checkReload(player, held) {
  const r = reloading.get(player.id);
  if (r && r.gun !== held) reloading.delete(player.id);
}

// ------------------------------------------------------------------ spread and recoil

/** A direction turned by a random angle inside a cone of `degrees` (evenly over the cone's disc).
 * @param {import("@minecraft/server").Vector3} dir @param {number} degrees */
export function cone(dir, degrees) {
  if (degrees <= 0) return dir;
  const r = Math.tan((degrees * Math.PI) / 180) * Math.sqrt(Math.random());
  const a = Math.random() * Math.PI * 2;
  // two directions square to dir
  const side = normalize(Math.abs(dir.y) > 0.99 ? { x: 1, y: 0, z: 0 } : { x: -dir.z, y: 0, z: dir.x });
  const up = { x: side.y * dir.z - side.z * dir.y, y: side.z * dir.x - side.x * dir.z, z: side.x * dir.y - side.y * dir.x };
  return normalize(add(dir, add(scale(side, Math.cos(a) * r), scale(up, Math.sin(a) * r))));
}

/** Whether the player is aiming down the sights (right click toggles it; sprinting drops it). @param {import("@minecraft/server").Player} player */
const aiming = (player) => stateOf(player).ads && !(safe(() => player.isSprinting) ?? false);

/** How much the sights in use magnify: the fitted optic, the gun's factory scope, or a slight zoom over iron
 * sights and 1x optics (TaCZ-style). @param {Gun} g @param {import("./attachments.js").Mods} mods */
export function zoomOf(g, mods) {
  if (mods.zoom > 1) return mods.zoom;
  if (mods.zoom === 1 && mods.ads < 1) return 1.25; // a 1x red dot, reflex or holo
  return g.scope ?? 1.15;
}

/** The narrowest and widest field of view the game lets an add-on set, in degrees: the same range as the Field of
 * View slider in Video settings. A scope can narrow the view only this far with the camera. */
export const FOV_MIN = 30;
export const FOV_MAX = 110;

/** The field of view, in degrees, that gives a magnification of the player's own view (`base`, their Field of View
 * setting), or as near as the game allows. @param {number} zoom @param {number} [base] */
export function fovFor(zoom, base = 60) {
  const fov = (2 * Math.atan(Math.tan((base * Math.PI) / 360) / zoom) * 180) / Math.PI;
  return Math.max(FOV_MIN, Math.min(FOV_MAX, fov));
}

/** How a player sees through scopes (Field Radio > Sights and scopes): their own Field of View setting (the zoom
 * works from it), the scope view's size in percent, and deep zoom (strong scopes slow the player, which narrows the
 * view further where the game lets movement change it).
 * @typedef {{ fov: number, size: number, deep: boolean }} ScopeSettings */

/** @param {import("@minecraft/server").Player} player @returns {ScopeSettings} */
export function scopeSettings(player) {
  const raw = safe(() => player.getDynamicProperty("fl:scope"));
  /** @type {ScopeSettings} */
  const out = { fov: 60, size: 100, deep: true };
  try {
    const v = typeof raw === "string" ? JSON.parse(raw) : undefined;
    if (v && typeof v === "object") {
      if (Number.isFinite(v.fov)) out.fov = Math.max(FOV_MIN, Math.min(FOV_MAX, Math.round(v.fov)));
      if (Number.isFinite(v.size)) out.size = Math.max(50, Math.min(200, Math.round(v.size)));
      if (typeof v.deep === "boolean") out.deep = v.deep;
    }
  } catch {
    // unreadable: the defaults
  }
  return out;
}

/** Saves and applies a player's scope settings. @param {import("@minecraft/server").Player} player @param {ScopeSettings} v */
export function setScopeSettings(player, v) {
  const clean = { fov: Math.max(FOV_MIN, Math.min(FOV_MAX, Math.round(v.fov))), size: Math.max(50, Math.min(200, Math.round(v.size))), deep: Boolean(v.deep) };
  safe(() => player.setDynamicProperty("fl:scope", JSON.stringify(clean)));
  prop(player, "sv", clean.size);
  const st = stateOf(player);
  if (st.ads) {
    // look through the sights again with the new settings
    setAds(player, false);
    setAds(player, true);
  }
}

/** Deep zoom: how hard a scope of this magnification slows the player while they look through it (the Slowness
 * amplifier; -1 for none). The camera stops at 30 degrees, so stronger scopes narrow the view further this way. @param {number} zoom */
export const deepZoom = (zoom) => (zoom >= 8 ? 3 : zoom >= 6 ? 2 : zoom >= 3 ? 1 : -1);

/** Keeps the deep-zoom slowness on while the player looks through a strong scope, and takes it off (only the one
 * the scope put on) when they stop. @param {import("@minecraft/server").Player} player @param {State} st */
function steady(player, st) {
  if (st.deep >= 0) {
    safe(() => player.addEffect("slowness", 40, { amplifier: st.deep, showParticles: false }));
    st.slowed = true;
  } else if (st.slowed) {
    st.slowed = false;
    safe(() => player.removeEffect("slowness"));
  }
}

/** Into or out of the sights: the gun comes up to the eye (the model reads frontline:ads), the view zooms to the
 * optic's magnification and a magnified optic shows its scope view.
 * @param {import("@minecraft/server").Player} player @param {boolean} on */
export function setAds(player, on) {
  const st = stateOf(player);
  if (st.ads === on) return;
  st.ads = on;
  prop(player, "ads", on ? 1 : 0);
  const item = heldItem(player);
  const g = item ? GUNS[item.typeId] : undefined;
  const ease = { easeTime: 0.15, easeType: EasingType.OutQuad };
  if (on && g) {
    const zoom = zoomOf(g, modifiers(item));
    st.zoom = zoom;
    const view = scopeSettings(player);
    safe(() => player.camera.setFov({ fov: fovFor(zoom, view.fov), easeOptions: ease }));
    st.deep = view.deep ? deepZoom(zoom) : -1;
    steady(player, st);
    sound(player.dimension, `${NS}.ads`, player.location, 0.6, 1.0 + Math.random() * 0.1);
  } else {
    st.zoom = 1;
    st.deep = -1;
    steady(player, st);
    // back to the player's own field of view
    const cleared = safe(() => {
      player.runCommand("camera @s fov_clear 0.15 out_quad");
      return true;
    });
    if (!cleared) safe(() => player.camera.setFov({ easeOptions: ease }));
  }
}

/** The spread of the next shot in degrees: hip or aimed, how the player moves, and bloom from sustained fire.
 * @param {import("@minecraft/server").Player} player @param {Gun} g @param {import("./attachments.js").Mods} mods @param {State} st */
export function spreadOf(player, g, mods, st) {
  const aim = aiming(player);
  const crouched = safe(() => player.isSneaking) ?? false;
  const braced = aim && crouched && mods.bipod > 0;
  const v = safe(() => player.getVelocity());
  const speed = v ? Math.hypot(v.x, v.z) : 0;
  let s;
  if ((g.pellets ?? 1) > 1) {
    // a shotgun's pattern: the choke sets it; aiming tightens it a little
    s = aim ? g.ads * mods.ads : g.hip * mods.spread;
  } else if (aim) {
    // aimed fire: the gun's own group (MOA) plus how steadily it is held: the stance, the gun's weight and balance,
    // and what is fitted to it (optics, stocks and grips steady it; heavy parts unsettle it)
    s = (g.moa ?? 3) / 60 + SWAY[crouched ? "crouched" : "standing"] * (g.handling ?? 1) * mods.ads * (braced ? 0.25 : 1);
  } else s = g.hip * mods.spread;
  if (safe(() => player.isSprinting)) s = s * 1.8 + 1;
  else if (speed > 0.05) s = aim ? s + 0.35 * Math.min(1, speed * 4) * (g.handling ?? 1) : s * (1.25 + Math.min(1, speed * 2) * 0.35);
  if (safe(() => player.isOnGround) === false && !safe(() => player.getComponent("minecraft:riding"))) s = s * 1.6 + 1.5;
  return s + st.bloom * (aim ? 0.5 : 1);
}

/**
 * A gun's figures with a set of attachments, for the Gunsmith: spreads as the size of the group at 100 m, recoil per
 * shot, the bullet's flight to 200 m, how far the shot is heard, the magazine and the reload.
 * @param {string} gunId @param {import("./attachments.js").Mods} mods
 */
export function gunStats(gunId, mods) {
  const g = GUNS[gunId];
  const cm = (/** @type {number} */ deg) => Math.round(Math.tan((deg * Math.PI) / 180) * 10000); // cm across at 100 m
  const shotgun = (g.pellets ?? 1) > 1;
  const aimed = (/** @type {"standing" | "crouched"} */ stance) =>
    shotgun ? g.ads * mods.ads : (g.moa ?? 3) / 60 + SWAY[stance] * (g.handling ?? 1) * mods.ads;
  const speed = (g.velocity * mods.velocity) / 20;
  const f = g.projectile ? undefined : ballistics.flight(speed, g.drag, 200);
  return {
    hip: cm(g.hip * mods.spread), aimStanding: cm(aimed("standing")), aimCrouched: cm(aimed("crouched") * (mods.bipod ? 0.25 : 1)),
    vrec: Math.round(g.vrec * mods.vrec * 100) / 100, hrec: Math.round(g.hrec * mods.hrec * 100) / 100,
    velocity: Math.round(g.velocity * mods.velocity), flight: f ? Math.round(f.seconds * 100) / 100 : 0, drop: f ? Math.round(f.drop * 100) : 0,
    heard: Math.round(Math.max(6, (g.projectile ? 64 : g.pose === "pistol" ? 40 : g.damage >= 13 ? 80 : 56) * mods.noise)),
    mag: Math.max(1, Math.round(g.mag * mods.mag) + mods.mag_add),
    reload: Math.round((g.reload * mods.reload) / 2) / 10, zoom: mods.zoom,
  };
}

/** How far the muzzle wanders while aiming, in degrees, by stance (before the gun's handling and attachments). */
export const SWAY = { standing: 0.22, crouched: 0.12 };

/** A direction scattered about `dir` the way shots really group: most near the aim point, fewer further out (a
 * normal spread, `degrees` holding about 86% of the shots; none beyond 1.6 times it).
 * @param {import("@minecraft/server").Vector3} dir @param {number} degrees */
export function scatter(dir, degrees) {
  if (degrees <= 0) return dir;
  const sigma = (degrees * Math.PI) / 180 / 2;
  const u = Math.max(1e-9, Math.random());
  const r = Math.tan(Math.min(sigma * Math.sqrt(-2 * Math.log(u)), sigma * 3.2));
  const a = Math.random() * Math.PI * 2;
  const side = normalize(Math.abs(dir.y) > 0.99 ? { x: 1, y: 0, z: 0 } : { x: -dir.z, y: 0, z: dir.x });
  const up = { x: side.y * dir.z - side.z * dir.y, y: side.z * dir.x - side.x * dir.z, z: side.x * dir.y - side.y * dir.x };
  return normalize(add(dir, add(scale(side, Math.cos(a) * r), scale(up, Math.sin(a) * r))));
}

/** A view direction from a pitch and yaw in degrees. @param {number} pitch @param {number} yaw */
const viewDir = (pitch, yaw) => {
  const p = (pitch * Math.PI) / 180;
  const y = (yaw * Math.PI) / 180;
  return { x: -Math.sin(y) * Math.cos(p), y: -Math.sin(p), z: Math.cos(y) * Math.cos(p) };
};

/** Kicks the view: up by `v` degrees and sideways by `h`. @param {import("@minecraft/server").Player} player @param {State} st @param {number} v @param {number} h */
function kick(player, st, v, h) {
  if (!settings().cameraRecoil) return;
  if (st.camFails >= 3 && !st.camOK) {
    // this game version does not turn a player's view from scripts: the shots climb on their own instead
    st.offV = Math.min(25, st.offV + v);
    st.offH = Math.max(-15, Math.min(15, st.offH + h));
    return;
  }
  const r = safe(() => player.getRotation());
  if (!r) return;
  const x = Math.max(-89, r.x - v);
  safe(() => player.setRotation({ x, y: r.y + h }));
  st.owed += r.x - x;
  if (!st.camOK) st.camCheck = { tick: system.currentTick, from: { x: r.x, y: r.y }, to: { x, y: r.y + h } };
}

/** Whether the view followed the last kick: if it never does, recoil moves the shots instead.
 * @param {import("@minecraft/server").Player} player @param {State} st */
function checkCamera(player, st) {
  const c = st.camCheck;
  if (!c || system.currentTick <= c.tick) return;
  st.camCheck = undefined;
  const r = safe(() => player.getRotation());
  if (!r || Math.abs(c.to.x - c.from.x) + Math.abs(c.to.y - c.from.y) < 0.2) return;
  const moved = Math.abs(r.x - c.from.x) + Math.abs(r.y - c.from.y);
  const toward = Math.abs(r.x - c.to.x) + Math.abs(r.y - c.to.y);
  if (toward < moved) st.camOK = true;
  else if (moved < 0.01) st.camFails++;
}

/** After a burst the view settles back down by part of the kick. @param {import("@minecraft/server").Player} player @param {State} st */
function recover(player, st) {
  if (system.currentTick - st.lastShot >= 3 && (st.offV > 0.01 || Math.abs(st.offH) > 0.01)) {
    // the shooter brings the muzzle back down after a string of fire
    st.offV *= 0.8;
    st.offH *= 0.8;
    if (st.offV < 0.05) st.offV = 0;
    if (Math.abs(st.offH) < 0.05) st.offH = 0;
  }
  if (st.owed <= 0.05 || system.currentTick - st.lastShot < 3) return;
  const back = Math.min(st.owed, Math.max(0.1, st.owed * 0.18));
  st.owed -= back;
  if (st.owed < 0.4 * back) st.owed = 0;
  if (!settings().cameraRecoil) return;
  const r = safe(() => player.getRotation());
  if (r) safe(() => player.setRotation({ x: Math.min(89, r.x + back * 0.6), y: r.y }));
}

// ------------------------------------------------------------------ shooting

/** Fires one round (or one load of pellets, or a rocket). @param {import("@minecraft/server").Player} player @param {string} gunId @param {Gun} g */
function fireRound(player, gunId, g) {
  const dim = player.dimension;
  const st = stateOf(player);
  const eye = player.getHeadLocation();
  const view = player.getViewDirection();
  // recoil the view could not show still moves the shots
  const rot = st.offV || st.offH ? safe(() => player.getRotation()) : undefined;
  const look = rot ? viewDir(Math.max(-89, rot.x - st.offV), rot.y + st.offH) : view;
  const item = heldItem(player);
  const mods = modifiers(item);
  const aim = aiming(player);
  const right = normalize({ x: -look.z, y: 0, z: look.x });
  const muzzle = add(eye, add(scale(look, 1.1), add(scale(right, g.pose === "pistol" ? 0.2 : 0.28), { x: 0, y: -0.2, z: 0 })));

  if (!mods.flash) particle(dim, `${NS}:muzzle_flash`, muzzle);
  particle(dim, `${NS}:gun_smoke`, muzzle);
  const quiet = mods.noise < 0.5;
  sound(dim, quiet ? `${NS}.suppressed` : g.sound, eye, quiet ? 0.9 : Math.min(1.2, Math.max(0.2, mods.noise)), (quiet ? 1.1 : 0.95) + Math.random() * 0.1);
  if (!quiet) distantReport(player, g);
  // the enemy hears it: suppressors carry only a short way
  noise(player, eye, Math.max(6, (g.projectile ? 64 : g.pose === "pistol" ? 40 : g.damage >= 13 ? 80 : 56) * mods.noise));
  animate(player, gunId, "fire");
  playCues(player, gunId, "fire", 0);

  if (g.projectile) {
    const proj = safe(() => dim.spawnEntity(g.projectile ?? "", add(eye, scale(look, 1.4))));
    const comp = proj ? safe(() => proj.getComponent("minecraft:projectile")) : undefined;
    if (comp) {
      comp.owner = player;
      safe(() => comp.shoot(scale(scatter(look, spreadOf(player, g, mods, st)), g.power ?? 2.5)));
      if (g.key === "rpg7") safe(() => proj?.addTag("fl_motor")); // the PG-7V's rocket motor lights a few metres out
    }
  } else {
    const spreadDeg = spreadOf(player, g, mods, st);
    const speed = (g.velocity * mods.velocity) / 20; // m/s to blocks a tick
    const base = ballistics.zeroed(look, speed, ZERO[g.pose] ?? 100);
    const pellets = g.pellets ?? 1;
    for (let i = 0; i < pellets; i++) {
      // pellets fan out around the aim point; the whole load also wanders by the shooter's spread
      const dir = pellets > 1 ? scatter(base, i === 0 ? spreadDeg * 0.3 : spreadDeg) : scatter(base, spreadDeg);
      ballistics.launch(player, eye, dir, {
        speed: speed * (pellets > 1 ? 0.94 + Math.random() * 0.12 : 1), drag: g.drag, damage: g.damage * mods.damage,
        headshot: g.headshot, weapon: g.name, tracer: pellets === 1 || i % 3 === 0,
      });
    }
  }

  // recoil: the muzzle climbs, more over the first rounds of a string, and drifts towards the gun's own side with
  // some randomness; grips, stocks, brakes and suppressors (mods) and bracing on a bipod tame it
  const braced = aim && mods.bipod && safe(() => player.isSneaking) ? 0.4 : 1;
  st.run = system.currentTick - st.lastShot <= 6 ? st.run + 1 : 0;
  const climb = 1 + 0.12 * Math.min(st.run, 5);
  const v = g.vrec * mods.vrec * (aim ? 0.85 : 1) * braced * climb * (0.85 + Math.random() * 0.3);
  const h = g.hrec * mods.hrec * braced * ((g.bias ?? 0) * 0.6 + (Math.random() * 2 - 1) * 0.7);
  kick(player, st, v, h);
  st.bloom = Math.min(g.bloom * 12, st.bloom + g.bloom * ((mods.vrec + mods.hrec) / 2));
  st.lastShot = system.currentTick;
  shake(player, Math.min(0.25, 0.015 + g.vrec * 0.02 * mods.vrec * braced), 0.06);
}

/** One round off the magazine and out of the barrel, if the gun can fire. Returns false when it cannot.
 * @param {import("@minecraft/server").Player} player @param {string} gunId */
function shoot(player, gunId) {
  const g = GUNS[gunId];
  if (!safe(() => player.isValid)) return false;
  if (heldItem(player)?.typeId !== gunId || reloading.has(player.id) || stoppage(player, gunId)) return false;
  const mag = magOf(player, gunId);
  if (mag <= 0) {
    cue(player, `${NS}.dry_fire`);
    startReload(player, gunId);
    return false;
  }
  setMag(player, gunId, mag - 1);
  safe(() => fireRound(player, gunId, g));
  // A stoppage now and then: a jam (tap, rack) or, a quarter of the time, a malfunction (strip, rack, reload).
  if (settings().malfunctions && mag - 1 > 0 && Math.random() < g.jam) {
    const kind = Math.random() < 0.25 ? "malfunction" : "jam";
    stopped.set(player.id, { gun: gunId, kind });
    stateOf(player).firing = false;
    system.runTimeout(() => {
      cue(player, `${NS}.dry_fire`, 1, 0.8);
      notify(player, kind === "jam" ? "§cJAMMED §7- double-tap crouch to clear it" : "§cMALFUNCTION §7- double-tap crouch to clear it", 60);
    }, 2);
    return false;
  }
  if (mag - 1 <= 0) {
    stateOf(player).firing = false;
    system.runTimeout(() => startReload(player, gunId), 6);
    return false;
  }
  return true;
}

/** The trigger is pressed (each use of the gun; holding the button repeats it).
 * @param {import("@minecraft/server").Player} player @param {string} gunId */
export function pullTrigger(player, gunId) {
  const g = GUNS[gunId];
  const now = system.currentTick;
  const st = stateOf(player);
  if (reloading.has(player.id)) return;
  if (safe(() => player.isSprinting)) return; // TaCZ: no firing while sprinting (the gun is lowered)
  const busy = busyWith(player);
  if (busy === "draw" || busy === "mode") return;
  if (busy === "inspect") {  // firing cuts an inspection short
    shownAction.delete(player.id);
    prop(player, "act", 0);
  }
  const stuck = stoppage(player, gunId);
  if (stuck) {
    if (now - st.warned > 6) {
      st.warned = now;
      cue(player, `${NS}.dry_fire`);
      notify(player, stuck === "jam" ? "§cJAMMED §7- double-tap crouch to clear it" : "§cMALFUNCTION §7- double-tap crouch to clear it");
    }
    return;
  }
  const mode = fireMode(player, gunId);
  if (mode === "gl") {
    fireUGL(player, gunId);
    return;
  }
  if (g.mode === "auto" && mode !== "semi") {
    st.trigger = now + TRIGGER_WINDOW;
    if (!st.firing && st.next <= now) {
      st.firing = true;
      st.acc = 0;
      st.burst = mode === "burst" ? 3 : 0;
      if (!shoot(player, gunId)) st.firing = false;
      else if (st.burst) st.burst--;
      st.next = now + 1;
    }
    return;
  }
  if (st.next > now) return;
  // single shots: semi-automatics as fast as the trigger allows; pump and bolt guns once the action has cycled
  const cycle = g.mode === "pump" || g.mode === "bolt" || g.mode === "launcher" ? g.timing.fire : 0;
  st.next = now + Math.max(cycle, Math.ceil(1200 / g.rpm));
  shoot(player, gunId);
}

/** Automatic fire while the trigger is held, at the gun's rate of fire. */
function autoFire() {
  const now = system.currentTick;
  for (const p of players()) {
    const st = states.get(p.id);
    if (!st) continue;
    st.bloom = Math.max(0, st.bloom - (0.06 + st.bloom * 0.12));
    if (st.firing) {
      const gunId = heldItem(p)?.typeId;
      const g = gunId ? GUNS[gunId] : undefined;
      const bursting = st.burst > 0;
      if (!g || !gunId || g.mode !== "auto" || (now > st.trigger && !bursting) || safe(() => p.isSprinting)) {
        st.firing = false;
        st.burst = 0;
      } else {
        st.acc += 1;
        const interval = 1200 / g.rpm;
        while (st.firing && st.acc >= interval) {
          st.acc -= interval;
          if (!shoot(p, gunId)) st.firing = false;
          else if (bursting && --st.burst <= 0) {  // the burst is over: a pause before the next
            st.firing = false;
            st.next = now + Math.ceil(interval * 3);
          }
        }
        if (fireMode(p, gunId) === "burst" && !bursting && st.firing) {
          st.firing = false;  // a burst finished on the trigger window
          st.next = now + Math.ceil(interval * 3);
        }
      }
    }
    if (!st.firing) recover(p, st);
  }
}

// ------------------------------------------------------------------ attachments on the gun in hand

const LIGHT_BLOCK = "minecraft:light_block_13";
/** Where each player's flashlight lights the world. @type {Map<string, {dim: string, x: number, y: number, z: number}>} */
const lights = new Map();

function saveLights() {
  safe(() => world.setDynamicProperty("fl:lights", JSON.stringify([...lights.values()])));
}

/** @param {{dim: string, x: number, y: number, z: number}} at */
function clearLight(at) {
  safe(() => {
    const b = world.getDimension(at.dim).getBlock(at);
    if (b && b.typeId.startsWith("minecraft:light_block")) b.setType("minecraft:air");
  });
}

/** Moves a player's flashlight spot to `at` (or turns it off). @param {import("@minecraft/server").Player} player @param {import("@minecraft/server").Vector3 | undefined} at */
function setLight(player, at) {
  const prev = lights.get(player.id);
  const next = at ? { dim: player.dimension.id, x: Math.floor(at.x), y: Math.floor(at.y), z: Math.floor(at.z) } : undefined;
  if (prev && next && prev.dim === next.dim && prev.x === next.x && prev.y === next.y && prev.z === next.z) return;
  if (prev) {
    clearLight(prev);
    lights.delete(player.id);
  }
  if (next) {
    const placed = safe(() => {
      const b = player.dimension.getBlock(next);
      if (!b || !b.isAir) return false;
      b.setType(LIGHT_BLOCK);
      return true;
    });
    if (placed) lights.set(player.id, next);
  }
  if (lights.has(player.id)) lit.add(player.id);
  else lit.delete(player.id);
  saveLights();
}

/** Where the player's aim meets a block or body, up to `max` blocks. @param {import("@minecraft/server").Player} player @param {number} max */
function aimPoint(player, max) {
  const eye = player.getHeadLocation();
  const look = player.getViewDirection();
  const hit = safe(() => player.dimension.getBlockFromRay(eye, look, { maxDistance: max, includeLiquidBlocks: false, includePassableBlocks: false }));
  let d = hit ? distance(eye, add(hit.block.location, hit.faceLocation)) : max;
  const ents = safe(() => player.dimension.getEntitiesFromRay(eye, look, { maxDistance: d, excludeTypes: ["minecraft:item"] })) ?? [];
  const first = ents.find((h) => h.entity !== player);
  if (first) d = first.distance;
  return { eye, look, d, hit: Boolean(hit || first) };
}

const SLOT_NAMES = /** @type {string[]} */ (GUN_DATA.slots);

/** Keeps the gun in hand showing its fitted attachments: one player property per slot holds the fitted attachment's
 * index in its slot (0 = none), which the gun's model reads; everyone sees them.
 * @param {import("@minecraft/server").Player} player @param {import("@minecraft/server").ItemStack | undefined} item @param {State} st */
function syncAttachments(player, item, st) {
  const gun = item && GUNS[item.typeId] ? item : undefined;
  const on = gun ? fitted(gun) : {};
  const values = SLOT_NAMES.map((slot) => {
    const attId = /** @type {Record<string, string | undefined>} */ (on)[slot];
    return attId ? attachment(attId)?.index ?? 0 : 0;
  });
  const key = values.join(",");
  if (key === st.attKey && system.currentTick % 100 !== 0) return;
  st.attKey = key;
  SLOT_NAMES.forEach((slot, i) => prop(player, `a_${slot}`, values[i]));
}

/** Scopes, night vision, lasers and flashlights for one player. @param {import("@minecraft/server").Player} player @param {State} st @param {number} n */
function gunExtras(player, st, n) {
  const item = heldItem(player);
  const g = item ? GUNS[item.typeId] : undefined;
  syncAttachments(player, item, st);
  const mods = g ? modifiers(item) : undefined;
  const aim = g && aiming(player);
  if (n % 5 === 0) {
    if (st.ads && (!g || safe(() => player.isSprinting))) setAds(player, false); // sprinting or a new item drops the sights
    else if (st.ads && st.deep >= 0 && n % 20 === 0) steady(player, st);
    if (mods && aim && mods.nv) {
      safe(() => player.addEffect("night_vision", 400, { amplifier: 0, showParticles: false }));
      st.nv = true;
    } else if (st.nv) {
      st.nv = false;
      safe(() => player.removeEffect("night_vision"));
    }
  }
  if (mods && mods.laser && n % 2 === 0) {
    const { eye, look, d, hit } = aimPoint(player, 80);
    if (hit) particle(player.dimension, `${NS}:laser_dot`, add(eye, scale(look, d - 0.05)));
    const right = normalize({ x: -look.z, y: 0, z: look.x });
    const from = add(eye, add(scale(look, 0.9), add(scale(right, 0.3), { x: 0, y: -0.22, z: 0 })));
    const to = add(eye, scale(look, Math.min(d, 18)));
    const span = sub(to, from);
    const len = Math.hypot(span.x, span.y, span.z);
    for (let t = 1.2; t < len; t += 1.2) particle(player.dimension, `${NS}:laser_beam`, add(from, scale(span, t / len)));
  }
  if (n % 3 === 0) {
    if (mods && mods.light) {
      const { eye, look, d } = aimPoint(player, 28);
      setLight(player, add(eye, scale(look, Math.max(1.5, d - 0.6))));
    } else if (lights.has(player.id)) setLight(player, undefined);
  }
}

// ------------------------------------------------------------------ the aiming pose

/** What each player held last time we looked (to start and change the pose). */
const lastHeld = new Map();

/** @param {import("@minecraft/server").Player} player @param {string | undefined} held */
function updatePose(player, held) {
  const gun = held ? GUNS[held] : undefined;
  const pose = gun ? gun.pose : "";
  const key = `${pose}`;
  const prev = lastHeld.get(player.id);
  if (prev === key && system.currentTick % 100 !== 0) return;
  lastHeld.set(player.id, key);
  // with a gun in hand the left-click swing is held at rest (the player model reads this), so firing does not
  // swing the arm and the gun with it
  prop(player, "armed", gun ? 1 : 0);
  if (!gun) return;
  const ids = POSE_IDS[pose].map((x) => `'${x}'`).join(", ");
  safe(() => player.playAnimation(`animation.${NS}.player.aim_${pose}`, {
    controller: `${NS}_aim`,
    blendOutTime: 0.15,
    stopExpression: `!q.is_item_name_any('slot.weapon.mainhand', 0, ${ids})`,
  }));
}

/** The player's own sight alignment, in quarter pixels on screen (right, up, forward): the aim pose adds it.
 * @param {import("@minecraft/server").Player} player */
export function sightOffset(player) {
  const raw = safe(() => player.getDynamicProperty("fl:sights"));
  try {
    const v = typeof raw === "string" ? JSON.parse(raw) : undefined;
    if (Array.isArray(v) && v.length === 3) return v.map((n) => Math.max(-40, Math.min(40, Math.round(Number(n) || 0))));
  } catch {
    // unreadable: none
  }
  return [0, 0, 0];
}

/** Saves and applies a player's sight alignment. @param {import("@minecraft/server").Player} player @param {number[]} xyz */
export function setSightOffset(player, xyz) {
  const v = xyz.map((n) => Math.max(-40, Math.min(40, Math.round(n))));
  safe(() => player.setDynamicProperty("fl:sights", JSON.stringify(v)));
  ["cal_x", "cal_y", "cal_z"].forEach((k, i) => prop(player, k, v[i]));
}

/** @param {import("@minecraft/server").Player} player @param {string | undefined} held */
export function tickPlayer(player, held) {
  updatePose(player, held);
  checkReload(player, held);
  const st = states.get(player.id);
  if (st?.camCheck) checkCamera(player, st);
}

/** Every tick: the draw when a gun comes to hand, and inspecting it (jump while crouched). @param {import("@minecraft/server").Player} player */
function handling(player) {
  const st = stateOf(player);
  const held = heldItem(player)?.typeId ?? "";
  if (held !== st.held) {
    st.held = held;
    st.firing = false;
    if (st.ads) setAds(player, false);
    if (GUNS[held]) animate(player, held, "draw");
    else if (shownAction.has(player.id)) {
      shownAction.delete(player.id);
      prop(player, "act", 0);
    }
  }
  if (!GUNS[held] || reloading.has(player.id) || busyWith(player)) return;
  if (safe(() => player.isSneaking) && safe(() => player.isJumping) && system.currentTick - st.lastShot > 10) {
    animate(player, held, "inspect");
  }
}

const MODE_LABEL = { auto: "AUTO", semi: "SEMI", pump: "PUMP", bolt: "BOLT", launcher: "" };

/** A scope's range reading: metres to whatever is under the crosshair (out to 600), or undefined.
 * @param {import("@minecraft/server").Player} player */
export function rangefinder(player) {
  const eye = safe(() => player.getHeadLocation());
  if (!eye) return undefined;
  let best = Infinity;
  const hits = safe(() => player.getEntitiesFromViewDirection({ maxDistance: 600 })) ?? [];
  for (const h of hits) if (h.entity && h.entity.id !== player.id && h.distance < best) best = h.distance;
  const b = safe(() => player.getBlockFromViewDirection({ maxDistance: 600 }));
  if (b && b.block) {
    const at = add(b.block.location, b.faceLocation ?? { x: 0.5, y: 0.5, z: 0.5 });
    best = Math.min(best, Math.hypot(at.x - eye.x, at.y - eye.y, at.z - eye.z));
  }
  return Number.isFinite(best) ? Math.round(best) : undefined;
}

/** The ammo readout for the HUD. @param {import("@minecraft/server").Player} player @param {string} held */
export function ammoText(player, held) {
  const g = GUNS[held];
  if (!g) return "";
  const r = reloading.get(player.id);
  if (r) {
    const total = r.kind === "reload" || r.kind === "reload_empty" ? Math.max(8, Math.round(g.timing[r.kind] * modifiers(heldItem(player)).reload)) : g.timing[r.kind];
    const pct = 1 - (r.done - system.currentTick) / total;
    const bars = Math.round(Math.max(0, Math.min(1, pct)) * 10);
    const what = r.kind === "reload" || r.kind === "reload_empty" ? "RELOADING" : r.kind === "jam" ? "CLEARING JAM" : "CLEARING MALFUNCTION";
    return `§f${g.name} §6${what} §a${"|".repeat(bars)}§8${"|".repeat(10 - bars)}`;
  }
  const stuck = stoppage(player, held);
  if (stuck) return `§f${g.name} §c${stuck === "jam" ? "JAMMED" : "MALFUNCTION"} §7- double-tap crouch`;
  const mag = magOf(player, held);
  const size = magSize(player, held);
  const reserve = reserveOf(player, held);
  const magColor = mag === 0 ? "§c" : mag <= size / 4 ? "§6" : "§f";
  const st = stateOf(player);
  const fm = g.mode === "auto" || g.mode === "semi" ? fireMode(player, held) : undefined;
  if (fm === "gl") {
    const loading = uglLoading.has(player.id);
    const range = Math.round(grenadeRange(safe(() => player.getRotation().x) ?? 0));
    return `§f${g.name} §e40mm GL ${loading ? "§6LOADING" : uglLoaded(player, held) ? "§aLOADED" : "§cEMPTY"} §8| §7${isCreative(player) ? "∞" : countItem(player, AMMO_40)} §8| §7lands ~${range} m`;
  }
  const mode = fm ? fm.toUpperCase() : MODE_LABEL[g.mode];
  const range = st.ads && st.zoom >= 4 ? rangefinder(player) : undefined;
  const sights = st.ads ? ` §b[${st.zoom >= 2 ? `${Math.round(st.zoom * 10) / 10}x` : "ADS"}]${range !== undefined ? ` §3${range} m` : ""}` : "";
  const lands = g.projectile === id("grenade_40mm") ? ` §8| §7lands ~${Math.round(grenadeRange(safe(() => player.getRotation().x) ?? 0))} m` : "";
  return `§f${g.name} §8${g.caliber}${mode ? ` §e${mode}` : ""}${sights} ${magColor}${mag}§7/${size} §8| §7${isCreative(player) ? "∞" : reserve}${lands}`;
}

// ------------------------------------------------------------------ AI soldiers' shots

/** The gun each kind of soldier carries: its sound and its name in the kill feed. */
const BOT_GUNS = {
  [id("nato_rifleman")]: ["fire_m4a1", "Colt M4A1"], [id("nato_marksman")]: ["fire_m110", "M110 SASS"],
  [id("nato_heavy")]: ["rocket_launch", "Carl Gustaf M4"], [id("redfang_fighter")]: ["fire_ak47", "AKM"],
  [id("redfang_sniper")]: ["fire_svd", "SVD Dragunov"], [id("redfang_rpg")]: ["rocket_launch", "RPG-7"],
  [id("redfang_gunner")]: ["fire_pkm", "PKM"], [id("redfang_shotgunner")]: ["fire_saiga12", "Saiga-12K"],
  [id("nato_gunner")]: ["fire_m249", "M249 SAW"], [id("nato_breacher")]: ["fire_rem870", "Remington 870"],
  [id("nato_medic")]: ["fire_hk416", "HK416"], [id("redfang_demolition")]: ["fire_ak74", "AK-74"],
};
const lastBotSound = new Map();
/** Damage of a soldier's round before the AI damage setting: rifle and machine-gun bullets, sniper rounds, and each
 * of a shotgun's six pellets. */
const BOT_DAMAGE = { [id("bullet")]: 4, [id("sniper_bullet")]: 13, [id("buckshot")]: 1.6 };
const SOLDIER_GUN = /** @type {Record<string, {gun: string}>} */ (/** @type {unknown} */ (GUN_DATA.soldiers));

/** A soldier's shot flies as a real bullet: his gun's muzzle velocity, drag and drop, the same as a player's, along
 * the line the game aimed it. Pinned-down soldiers shoot wild, or not at all.
 * @param {import("@minecraft/server").Entity} entity the game's projectile, removed
 * @param {import("@minecraft/server").Entity} owner @param {import("@minecraft/server").Vector3} at @param {string} name */
function botBullet(entity, owner, at, name) {
  const type = entity.typeId;
  const v = safe(() => entity.getVelocity());
  const len = v ? Math.hypot(v.x, v.y, v.z) : 0;
  const dir = v && len > 0.05 ? scale(v, 1 / len) : safe(() => owner.getViewDirection());
  if (!dir) return;
  safe(() => entity.remove());
  const sup = suppressionOf(owner);
  if (sup >= 40 && Math.random() < Math.min(0.5, (sup - 30) / 140)) return;
  const g = GUNS[SOLDIER_GUN[owner.typeId]?.gun ?? ""];
  const pellets = type === id("buckshot") ? 6 : 1;
  const extra = (sup / 100) * 7;
  for (let i = 0; i < pellets; i++) {
    ballistics.launch(owner, at, scatter(dir, extra + (pellets > 1 ? 3.5 : 0)), {
      speed: (g?.velocity ?? (type === id("sniper_bullet") ? 830 : 715)) / 20, drag: g?.drag ?? 0.0011,
      damage: (BOT_DAMAGE[type] ?? 4) * settings().botDamage, headshot: 1.25, weapon: name, tracer: i === 0,
    });
  }
}
/** The soldier who fired each AI projectile still in the air (for the kill feed). @type {Map<string, string>} */
const botShooter = new Map();

export function init() {
  ballistics.init();
  // Clear flashlight spots left by a world that closed with a light on.
  safe(() => {
    const raw = world.getDynamicProperty("fl:lights");
    if (typeof raw === "string") for (const at of JSON.parse(raw)) clearLight(at);
    world.setDynamicProperty("fl:lights", undefined);
  });

  // Right click: into or out of the sights. Shift + right click: the next fire mode. (Holding the button repeats
  // the use every few ticks: those repeats are ignored.)
  onUse((player, item, repeat) => {
    if (!GUNS[item.typeId]) return false;
    const st = stateOf(player);
    const now = system.currentTick;
    const held = now - st.lastUse < 8 || repeat;
    st.lastUse = now;
    if (held) return true;
    if (safe(() => player.isSneaking)) switchMode(player, item.typeId);
    else if (!reloading.has(player.id) && !(safe(() => player.isSprinting) ?? false)) setAds(player, !st.ads);
    return true;
  });

  // Left click fires: every swing of the arm with a gun in hand pulls the trigger (holding the button keeps
  // swinging, so automatic guns keep firing).
  world.afterEvents.playerSwingStart.subscribe((e) => {
    const item = e.heldItemStack;
    if (!item || !GUNS[item.typeId]) return;
    if (e.swingSource !== EntitySwingSource.Attack && e.swingSource !== EntitySwingSource.Mine) return;
    if (crewWeapon(e.player)) return; // on a technical's gun, left click fires that
    pullTrigger(e.player, item.typeId);
  });
  // A gun is not a pickaxe: left click on a block fires instead of breaking it.
  world.beforeEvents.playerBreakBlock.subscribe((e) => {
    if (e.itemStack && GUNS[e.itemStack.typeId]) e.cancel = true;
  });
  world.afterEvents.playerSpawn.subscribe(({ player }) => {
    stateOf(player).ads = true;
    system.run(() => setAds(player, false)); // a fresh life starts with the normal view
    system.runTimeout(() => {
      setSightOffset(player, sightOffset(player)); // the player's own sight alignment
      prop(player, "sv", scopeSettings(player).size); // and scope view size
    }, 5);
  });

  world.afterEvents.entitySpawn.subscribe(({ entity }) => {
    if (![id("bullet"), id("sniper_bullet"), id("rocket"), id("buckshot")].includes(entity.typeId)) return;
    const owner = safe(() => entity.getComponent("minecraft:projectile")?.owner);
    if (!owner || owner.typeId === "minecraft:player") return;
    const loc = safe(() => entity.location);
    if (!loc) return;
    const [snd, name] = BOT_GUNS[owner.typeId] ?? ["assault_rifle", "Rifle"];
    botShooter.set(entity.id, name);
    if (botShooter.size > 400) botShooter.delete(botShooter.keys().next().value ?? "");
    particle(entity.dimension, `${NS}:muzzle_flash`, loc);
    const key = owner.id;
    if ((lastBotSound.get(key) ?? 0) + 2 <= system.currentTick) {
      lastBotSound.set(key, system.currentTick);
      sound(entity.dimension, `${NS}.${snd}`, loc, 0.9, 0.95 + Math.random() * 0.1);
    }
    if (entity.typeId !== id("rocket")) botBullet(entity, owner, loc, name);
  });

  // Hits by the soldiers' bullets: blood or sparks, a hit to the kill feed, and the damage setting.
  world.afterEvents.projectileHitEntity.subscribe((e) => {
    const type = e.projectile?.typeId;
    if (type !== id("bullet") && type !== id("sniper_bullet") && type !== id("buckshot")) return;
    const target = safe(() => e.getEntityHit().entity);
    if (!target) return;
    particle(e.dimension, isVehicle(target) ? `${NS}:sparks` : `${NS}:blood`, e.location);
    const shooter = safe(() => botShooter.get(e.projectile.id));
    noteHit(target, shooter ?? (type === id("bullet") ? "Rifle" : "Sniper Rifle"), false);
    const f = settings().botDamage;
    if (target.typeId === "minecraft:player" && f !== 1) {
      system.run(() => safe(() => {
        const hp = target.getComponent("minecraft:health");
        if (!hp || hp.currentValue <= 0) return;
        const base = type === id("bullet") ? 4 : type === id("buckshot") ? 9 : 13;
        hp.setCurrentValue(Math.max(1, Math.min(hp.effectiveMax, hp.currentValue + base * (1 - f))));
      }));
    }
  });
  world.afterEvents.projectileHitBlock.subscribe((e) => {
    const type = e.projectile?.typeId;
    if (type === id("bullet") || type === id("sniper_bullet") || type === id("buckshot")) particle(e.dimension, `${NS}:impact_dust`, e.location);
  });

  system.runInterval(finishReloads, 1);
  system.runInterval(autoFire, 1);
  system.runInterval(endActions, 1);
  system.runInterval(() => {
    for (const p of players()) safe(() => handling(p));
  }, 1);
  let n = 0;
  system.runInterval(() => {
    n++;
    for (const p of players()) safe(() => gunExtras(p, stateOf(p), n));
  }, 1);

  // Double-tap crouch to reload (crouching itself aims).
  /** @type {Map<string, {down: boolean, last: number}>} */
  const sneak = new Map();
  system.runInterval(() => {
    for (const p of players()) {
      const down = safe(() => p.isSneaking) ?? false;
      const s = sneak.get(p.id) ?? { down: false, last: -100 };
      if (down && !s.down) {
        if (system.currentTick - s.last <= 8) {
          const held = heldItem(p)?.typeId;
          if (held && GUNS[held]) startReload(p, held);
          s.last = -100;
        } else s.last = system.currentTick;
      }
      s.down = down;
      sneak.set(p.id, s);
    }
  }, 1);
}
