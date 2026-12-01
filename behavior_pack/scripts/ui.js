// The Field Radio: teams, classes and deployment, starting battles, settings, the field manual and records.
import { EquipmentSlot, ItemStack, system, world } from "@minecraft/server";
import { ActionFormData, FormCancelationReason, MessageFormData, ModalFormData } from "@minecraft/server-ui";
import {
  container, countItem, cue, getNumber, giveItem, id, NS, safe, settings, TEAMS, teamOf, tell, updateSettings,
} from "./core.js";
import { gunsmith, gunWith } from "./gunsmith.js";
import { scopeSettings, setScopeSettings, setSightOffset, sightOffset } from "./weapons.js";
import { armory } from "./shop.js";
import { fmt, money } from "./economy.js";
import { sweepVanilla } from "./soldiers.js";
import { current, deployPoints, endBattle, groundAt, startBattle } from "./battle.js";
import { beacons } from "./gear.js";
import { board, spawnVehicles, vehicleName } from "./vehicles.js";
import { joinTeam, rankFor, RANKS } from "./teams.js";

/** Shows a form, retrying while the player is busy (a chat or another screen open). @template T @param {import("@minecraft/server").Player} player @param {{show: (p: import("@minecraft/server").Player) => Promise<T>}} form @returns {Promise<T | undefined>} */
async function show(player, form) {
  for (let i = 0; i < 30; i++) {
    const res = await form.show(player).catch(() => undefined);
    if (!res) return undefined;
    // @ts-ignore cancelationReason exists on every form response
    if (res.canceled && res.cancelationReason === FormCancelationReason.UserBusy) {
      await new Promise((r) => system.runTimeout(() => r(0), 10));
      continue;
    }
    return res;
  }
  return undefined;
}

// ------------------------------------------------------------------ classes

export const CLASSES = {
  assault: {
    name: "Assault", desc: "Assault rifle, frag grenades and medkits: take ground and keep your squad alive.",
    kit: {
      nato: [["m4a1", 1, ["red_dot", "vertical_grip"]], ["glock17", 1], ["ammo_556", 120], ["ammo_9mm", 51], ["frag_grenade", 2], ["flashbang", 1], ["medkit", 3], ["combat_knife", 1]],
      redfang: [["ak47", 1, ["compensator"]], ["m1911", 1], ["ammo_762x39", 120], ["ammo_45acp", 28], ["frag_grenade", 1], ["molotov", 2], ["medkit", 3], ["combat_knife", 1]],
    },
  },
  engineer: {
    name: "Engineer", desc: "SMG, anti-tank launcher and a repair tool: kill armour, fix your own.",
    kit: {
      nato: [["mp5", 1, ["reflex_sight"]], ["glock17", 1], ["carl_gustaf", 1], ["ammo_84mm", 4], ["ammo_9mm", 120], ["repair_tool", 1], ["c4", 2], ["detonator", 1], ["combat_knife", 1]],
      redfang: [["ump45", 1], ["m1911", 1], ["rpg7", 1], ["ammo_pg7v", 4], ["ammo_45acp", 100], ["repair_tool", 1], ["ied", 2], ["combat_knife", 1]],
    },
  },
  support: {
    name: "Support", desc: "Light machine gun, ammo boxes and smoke: suppress the enemy and keep everyone firing.",
    kit: {
      nato: [["m249", 1, ["holo_sight"]], ["glock17", 1], ["ammo_556", 400], ["ammo_9mm", 34], ["ammo_box", 3], ["smoke_grenade", 2], ["combat_knife", 1]],
      redfang: [["pkm", 1], ["m1911", 1], ["ammo_762x54r", 300], ["ammo_45acp", 28], ["ammo_box", 3], ["smoke_grenade", 2], ["combat_knife", 1]],
    },
  },
  recon: {
    name: "Recon", desc: "Sniper rifle, binoculars and a spawn beacon: spot targets, pick them off, open a new front.",
    kit: {
      nato: [["awm", 1], ["glock17", 1, ["pistol_suppressor"]], ["ammo_338", 25], ["ammo_9mm", 34], ["binoculars", 1], ["spawn_beacon", 1], ["smoke_grenade", 1], ["combat_knife", 1]],
      redfang: [["svd", 1], ["m1911", 1], ["ammo_762x54r", 40], ["ammo_45acp", 28], ["binoculars", 1], ["spawn_beacon", 1], ["smoke_grenade", 1], ["combat_knife", 1]],
    },
  },
};

/** Tops a player's inventory up to their side's class kit (never takes anything away). @param {import("@minecraft/server").Player} player @param {keyof typeof CLASSES} cls */
export function giveKit(player, cls) {
  const team = teamOf(player) ?? "nato";
  for (const [item, n, atts] of /** @type {Array<[string, number, string[]?]>} */ (CLASSES[cls].kit[team])) {
    const full = id(String(item));
    const have = countItem(player, full);
    if (have >= Number(n)) continue;
    if (atts && Number(n) === 1) {
      const rest = container(player)?.addItem(gunWith(full, atts));
      if (rest) safe(() => player.dimension.spawnItem(rest, player.location));
    } else giveItem(player, full, Number(n) - have);
  }
  if (countItem(player, id("field_ration")) < 2) giveItem(player, id("field_ration"), 2 - countItem(player, id("field_ration")));
  const eq = player.getComponent("minecraft:equippable");
  if (eq) {
    for (const [slot, item] of /** @type {const} */ ([[EquipmentSlot.Head, "minecraft:iron_helmet"], [EquipmentSlot.Chest, "minecraft:iron_chestplate"]])) {
      safe(() => {
        if (!eq.getEquipment(slot)) eq.setEquipment(slot, new ItemStack(item, 1));
      });
    }
  }
  safe(() => player.setDynamicProperty("fl:class", cls));
}

// ------------------------------------------------------------------ team, class, deploy

/** @param {import("@minecraft/server").Player} player */
export async function chooseTeam(player) {
  const form = new ActionFormData()
    .title("§lChoose your side")
    .body("§9NATO§r and the §cRed Fang§r cell fight for every flag.\n\nYour side decides who your soldiers are, which flags you capture and who shoots at you.")
    .button("§9§lNATO\n§r§8Coalition forces", "textures/items/frontline/m4a1")
    .button("§c§lRED FANG\n§r§8The terror cell", "textures/items/frontline/ak47");
  const res = await show(player, form);
  if (!res || res.canceled || res.selection === undefined) return teamOf(player);
  const team = res.selection === 0 ? "nato" : "redfang";
  if (teamOf(player) !== team) joinTeam(player, team);
  return team;
}

/** Class and spawn point, then off you go. @param {import("@minecraft/server").Player} player */
export async function deploy(player) {
  const b = current();
  if (!b) return;
  let team = teamOf(player);
  if (!team) team = await chooseTeam(player);
  if (!team) return;
  const classes = /** @type {(keyof typeof CLASSES)[]} */ (Object.keys(CLASSES));
  const last = safe(() => player.getDynamicProperty("fl:class"));
  const cf = new ActionFormData().title("§lDeploy - choose a class")
    .body(`${TEAMS[team].color}${TEAMS[team].name}§r · tickets §9${b.tickets.nato}§r / §c${b.tickets.redfang}`);
  for (const c of classes) cf.button(`§l${CLASSES[c].name}${c === last ? " §8(last)" : ""}\n§r§8${CLASSES[c].desc.split(":")[0]}`);
  const cr = await show(player, cf);
  if (!cr || cr.canceled || cr.selection === undefined) return;
  const cls = classes[cr.selection];

  /** @type {Array<{label: string, x: number, y: number, z: number, apc?: import("@minecraft/server").Entity}>} */
  const points = deployPoints(team);
  for (const bcn of Object.values(beacons())) {
    if (bcn.team === team && bcn.dim === b.dim) points.push({ label: `Beacon (${bcn.name})`, x: bcn.x, y: bcn.y, z: bcn.z });
  }
  // APCs are mobile spawn points: deploy straight into a free seat
  for (const v of spawnVehicles(team, b.dim)) {
    const l = v.location;
    points.push({ label: `${vehicleName(v)} §8(APC, ${Math.round(l.x)} ${Math.round(l.z)})`, x: l.x, y: l.y, z: l.z, apc: v });
  }
  const sf = new ActionFormData().title("§lDeploy - choose where").body(CLASSES[cls].desc);
  for (const p of points) sf.button(`§l${p.label}`);
  const sr = await show(player, sf);
  if (!sr || sr.canceled || sr.selection === undefined) return;
  const at = points[sr.selection];
  const dim = world.getDimension(b.dim);
  const g = groundAt(dim, Math.floor(at.x), Math.floor(at.z));
  const target = { x: at.x + 0.5 + (Math.random() * 4 - 2), y: (g ?? at.y) + 1, z: at.z + 0.5 + (Math.random() * 4 - 2) };
  safe(() => player.teleport(target, { dimension: dim }));
  if (at.apc && safe(() => at.apc?.isValid)) board(player, at.apc);
  giveKit(player, cls);
  safe(() => player.addTag("fl_in_battle"));
  safe(() => player.addEffect("resistance", 60, { amplifier: 4, showParticles: false }));
  cue(player, `${NS}.radio`);
  safe(() => player.onScreenDisplay.setTitle(`§l${CLASSES[cls].name}`, { subtitle: `§7Deployed at ${at.label}`, fadeInDuration: 5, stayDuration: 30, fadeOutDuration: 10 }));
}

// ------------------------------------------------------------------ the radio menu

/** @param {import("@minecraft/server").Player} player */
export async function radio(player) {
  cue(player, `${NS}.radio`, 0.5, 1.2);
  const b = current();
  const team = teamOf(player);
  /** @type {Array<[string, () => Promise<unknown> | void]>} */
  const options = [];
  if (b) {
    options.push(["§lDeploy / redeploy\n§r§8Class and spawn point", () => deploy(player)]);
    options.push(["§lBattle status\n§r§8Tickets and flags", () => status(player)]);
  } else {
    options.push(["§lStart a conquest battle\n§r§8Flags, tickets, AI soldiers", () => setupBattle(player)]);
  }
  options.push([team ? `§lChange side\n§r§8Now ${TEAMS[team].color}${TEAMS[team].name}` : "§lChoose a side\n§r§8NATO or Red Fang", () => chooseTeam(player)]);
  options.push([`§lArmory\n§r§8Buy gear · ${fmt(money(player))}`, () => armory(player)]);
  options.push(["§lGunsmith\n§r§8Fit scopes, muzzles, grips...", () => gunsmith(player)]);
  options.push(["§lSights and scopes\n§r§8Sight alignment, zoom, scope view size", () => sightForm(player)]);
  options.push(["§lService record\n§r§8Rank, score, kills", () => record(player)]);
  options.push(["§lField manual\n§r§8How everything works", () => manual(player)]);
  options.push(["§lSettings\n§r§8World rules", () => settingsForm(player)]);
  if (b) options.push(["§c§lEnd the battle", () => confirmEnd(player)]);
  const form = new ActionFormData().title("§lField Radio")
    .body(`${b ? "§6A battle is on." : "§7No battle is on. Patrols roam the land."}\n§7Balance: §a${fmt(money(player))}`);
  for (const [label] of options) form.button(label);
  const res = await show(player, form);
  if (!res || res.canceled || res.selection === undefined) return;
  await options[res.selection][1]();
}

/** @param {import("@minecraft/server").Player} player */
async function setupBattle(player) {
  if (!teamOf(player)) await chooseTeam(player);
  const flagsOpts = ["3", "4", "5"];
  const ticketOpts = ["100", "200", "300", "500"];
  const botOpts = ["4", "6", "8", "12", "16"];
  const form = new ModalFormData()
    .title("§lNew conquest battle")
    .label("Your headquarters will be built where you stand; the line of flags runs the way you face.")
    .dropdown("Capture points", flagsOpts, { defaultValueIndex: 0 })
    .dropdown("Tickets per side", ticketOpts, { defaultValueIndex: 1 })
    .dropdown("AI soldiers per side", botOpts, { defaultValueIndex: 2 })
    .toggle("Vehicles at each headquarters (light vehicles, an APC, a tank)", { defaultValue: true });
  const res = await show(player, form);
  if (!res || res.canceled || !res.formValues) return;
  const v = res.formValues.filter((x) => x !== undefined);
  startBattle(player, {
    flags: Number(flagsOpts[Number(v[0])]), tickets: Number(ticketOpts[Number(v[1])]), bots: Number(botOpts[Number(v[2])]),
    vehicles: Boolean(v[3]),
  });
}

/** @param {import("@minecraft/server").Player} player */
async function confirmEnd(player) {
  const form = new MessageFormData().title("§lEnd the battle?").body("All AI soldiers, battle vehicles and flags will be removed.")
    .button1("§cEnd it").button2("Keep fighting");
  const res = await show(player, form);
  if (res && !res.canceled && res.selection === 0) endBattle(undefined);
}

/** @param {import("@minecraft/server").Player} player */
async function status(player) {
  const b = current();
  if (!b) return;
  const lines = [`§9NATO §f${b.tickets.nato}§7/${b.max} tickets`, `§cRed Fang §f${b.tickets.redfang}§7/${b.max} tickets`, ""];
  for (const p of b.points) {
    const who = p.owner === 1 ? "§9NATO" : p.owner === 2 ? "§cRed Fang" : "§7neutral";
    lines.push(`§fFlag §l${p.key}§r: ${who} §8(${p.progress > 0 ? "+" : ""}${Math.round(p.progress)})${p.built ? "" : " §8- not built yet (chunk loading)"}`);
  }
  lines.push("", "§7The side holding more flags drains the other's tickets. Every death costs one.");
  await show(player, new ActionFormData().title("§lBattle status").body(lines.join("\n")).button("Close"));
}

/** @param {import("@minecraft/server").Player} player */
async function record(player) {
  const score = getNumber(player, "fl:score");
  const rank = rankFor(score);
  const next = RANKS.find((r) => r.score > score);
  const kills = getNumber(player, "fl:kills");
  const deaths = getNumber(player, "fl:deaths");
  const body = [
    `§6${rank.name}§r - ${score} points`, next ? `§7Next: ${next.name} at ${next.score}` : "§7Highest rank reached", "",
    `Kills: §a${kills}§r   Deaths: §c${deaths}§r   K/D: §f${deaths ? (kills / deaths).toFixed(2) : kills}`,
  ].join("\n");
  await show(player, new ActionFormData().title("§lService record").body(body).button("Close"));
}

const MANUAL = {
  "Controls": [
    "§lFire§r: left click (the attack button). Hold it for automatic fire; pistols, the SVD, the shotguns and the bolt rifles fire once per click. Taking a gun in hand draws it first. You cannot fire while sprinting.",
    "§lAim / scope§r: right click to raise the sights or look through the scope, right click again to lower them. Through a magnified optic you see the scope itself (its eyepiece, the tube, the reticle in the lens, the turrets) and the view zooms. The game will not let an add-on narrow the view past 30 degrees, so set §lYour Field of View§r in §lSights and scopes§r (Field Radio) to your own Video setting: the zoom works from it. With §lDeep zoom§r on, 3x and stronger scopes also slow you down while you look through them, which narrows the view further. Scopes of 4x and up read the range to what is under the crosshair. If the sights do not line up with the crosshair, or a scope's ring looks too big or small, adjust them there too.",
    "§lFire mode§r: shift + right click switches between AUTO, 3-round BURST and SEMI.",
    "§lInspect§r: jump while crouched to look your gun over.",
    "§lReload§r: automatic when empty, or double-tap crouch. Your gun's own reload plays: magazine out, a fresh one in, the bolt or slide racked.",
    "§lJams§r: now and then a gun stops. JAMMED: double-tap crouch to tap and rack it (one round lost). MALFUNCTION: double-tap crouch to strip the magazine, rack and reload (two rounds lost). Turn them off in Settings.",
    "Aiming tightens the spread and cuts recoil. Moving, sprinting and jumping spread your shots.",
    "§lReload§r: a tactical reload while rounds remain; an empty reload (bolt or slide released) when the magazine is dry.",
    "§lHeadshots§r deal extra damage; sniper headshots kill almost anything.",
    "Spare ammo is an item in your inventory; each gun shows magazine | reserve on the HUD.",
  ],
  "Ballistics": [
    "Every round is a real bullet in flight, at its cartridge's muzzle velocity: 9x19mm 375 m/s, .45 ACP 253 m/s, 5.56x45mm 910 m/s, 7.62x39mm 715 m/s, 7.62x54mmR 830 m/s, .338 Lapua 914 m/s, buckshot 400 m/s (1 block = 1 m).",
    "Bullets slow down in the air and fall with gravity. Close up they land at once; far away they take time to arrive and drop: lead moving targets and aim a little high at long range. Slow pistol rounds drop the most.",
    "Air drag follows the real drag curve: it climbs steeply as a bullet slows through the speed of sound, so long shots bleed speed and drop faster at the end of their flight.",
    "The soldiers' bullets fly the same way: their guns' real velocity, drag and drop. You hear them crack past.",
    "Rockets and tank shells fall with real gravity too. The RPG-7's rocket motor lights a few metres out and speeds it up. 40 mm grenades fly slowly in a high arc and only arm after about 20 metres: closer, they just thump in as duds.",
    "Sights are zeroed at 25 blocks (pistols) and 100 blocks (rifles).",
    "A bullet loses damage as it slows. Near misses crack past your ears.",
    "Recoil: the muzzle climbs with every shot, a little more over the first rounds of a burst, and drifts to the gun's own side (an AK pulls right). It settles after the burst. Sustained fire also spreads your shots (bloom): fire in short bursts.",
    "Accuracy: aimed shots group by the gun's real mechanical accuracy (a sniper rifle half a minute of angle, an AK about five) plus how steadily you hold it: crouching steadies you, moving unsettles you, a bipod braced while crouched almost stops the wobble. Hip fire is wide. Shots scatter like real ones: most near the aim point, fewer further out.",
    "Attachments really change it: grips, stocks, brakes and compensators cut the climb and the drift; optics and good stocks steady your aim; lasers tighten hip fire; heavy parts unsettle it. The Gunsmith shows the figures: recoil per shot, the group at 100 m, the bullet's flight to 200 m, how far the shot is heard, and what each attachment changes.",
  ],
  "Attachments": [
    "Fit attachments at the §lGunsmith§r (Field Radio), or use an attachment item. They show on the gun in your hand.",
    "§lOptics§r: reflex, red dot, holographic, 2x prism, 3x magnifier, 4x combat, 1-6x, 8x, 12x and a 4x night-vision scope. Magnified optics zoom when you aim (right click); the night-vision scope lights up the dark. Also: micro red dot, Kobra, PSO-1 4x and a 1-8x LPVO.",
    "§lMuzzles§r: suppressors (quiet, no flash: compact, rifle, heavy, PBS-1), compensators (less sideways recoil), muzzle brake (less vertical recoil), flash hider, shotgun chokes (tighter pattern; the duckbill spreads it flat).",
    "§lUnderbarrel§r: vertical grip (vertical recoil), angled grip (horizontal recoil), ergonomic grip, half grip, stubby grip, handstop, bipod and Grip-Pod (braced while crouched), 40mm grenade launcher.",
    "§lSide rail§r: laser sight (tighter hip fire, a red dot where you aim), flashlight (lights up where you aim), laser-light module, PEQ-15, high-lumen light.",
    "§lGrenade launcher§r: the 40mm underbarrel launcher adds a GL fire mode (shift + right click). Left click loads a 40mm grenade from your pouch, then fires it in an arc; the status bar shows where it will land at your current aim.",
    "§lStocks§r and §lmagazines§r: heavy, lightweight, skeleton, folding, recoil-pad and precision stocks; extended, drum, quick-pull and coupled magazines, extended shotgun tube, 300-round box.",
  ],
  "Money and the Armory": [
    "Everyone starts with $1,000. Funding arrives every few minutes: NATO's from the government, the Red Fang's from the cell's backers ($300 a time; the interval is a setting).",
    "Kills pay a bounty: $150 a soldier (+$75 for a headshot), $300 a player, $500 a vehicle. Capturing a flag pays $250 and winning a battle $1,000.",
    "Spend it at the §lArmory§r (Field Radio): weapons, ammunition, attachments, equipment and vehicles. Creative players buy for free.",
    "Soldiers you kill drop the gun they carried (sometimes with attachments fitted), ammunition for it and now and then a spare attachment: take them and use them.",
  ],
  "Classes": Object.values(CLASSES).map((c) => `§l${c.name}§r: ${c.desc}`),
  "Conquest": [
    "Stand at a flag (8 blocks) with more of your side than the enemy's to raise your colours.",
    "An enemy flag must be pulled down to neutral before you can take it.",
    "The side holding more flags drains the other's tickets; every death costs a ticket.",
    "AI soldiers reinforce from their side's front-line flag and push on the nearest flag they don't hold.",
    "After dying you redeploy with any class at headquarters, a held flag or a team spawn beacon.",
  ],
  "Stealth": [
    "Soldiers must §lspot§r you before their side will shoot at you. Your status bar says §aHIDDEN§r, §eSUSPICIOUS§r or §cDETECTED§r while enemies are near.",
    "A yellow §e?§r over a soldier: he has noticed something and turns to look. A red §c!§r: he has spotted you and radios it in; his whole side can now fire on you wherever they see you.",
    "They notice you faster up close, in front of them, in daylight, standing tall, sprinting, with a flashlight on or right after a loud shot. Crouch, keep still, hide in tall grass, leaves, shadows or smoke, and stay out of their line of sight.",
    "Lose them for 8 seconds and they lose you: they go back to searching.",
    "Gunfire is heard far around (snipers and launchers furthest); a suppressor cuts that to a few blocks. Explosions are heard too. Near misses and wounds put soldiers on alert, and they look where the shot came from.",
    "§lTakedown§r: hit an unaware soldier from behind or the side with the §lCombat Knife§r to kill him silently ($100 bonus).",
    "Soldiers under fire are §lpinned down§r: they slow and shoot less and worse. Badly hurt ones fall back to recover. Riflemen throw §lgrenades§r at enemies hiding behind cover: move when you see the GRENADE warning!",
    "Stealth can be turned off in Settings.",
  ],
  "Vehicles": [
    "Each side fields its own: NATO the §lM1151 HMMWV§r (M2 .50 cal), the §lStryker Dragoon§r APC and the §lM1A2 Abrams§r; the Red Fang the §lTechnical§r (PKM), the §lBTR-82A§r APC and the §lT-72B§r.",
    "§lSeats§r: the first in drives, the next ride along; the §lgunner§r works the guns (the light vehicle's third seat, the tank's and APC's second). With nobody in the gunner's seat, the driver works them.",
    "§lGunner§r: the turret or gun mount turns towards where you look, at its own speed (a tank turret takes seconds to come round), and the guns fire where the barrel points. Left click fires.",
    "§lWeapons§r: hotbar slot 1, 2 or 3 picks the weapon. Tank: APFSDS (armour-piercing, kills armour), HE (explodes, for infantry and cover), coaxial machine gun. APC: 30 mm HE, 30 mm AP, coax. The tank's cannon reloads between rounds (6 s Abrams, 7.5 s T-72's autoloader); machine guns overheat if held too long.",
    "§lSmoke§r: right click with any item fires the tank's or APC's smoke launchers: a wall of smoke ahead that hides you from sight. Two salvos, 45 s to reload each.",
    "§lAmmunition§r is limited: an §lAmmo Box§r used next to a vehicle tops it up.",
    "§lArmour§r: rifle bullets barely scratch it. Heavy machine guns hurt light vehicles; rockets, APFSDS and 30 mm AP kill armour.",
    "§lDamage§r: below half health a vehicle smokes; below a quarter its engine burns and it keeps losing health until an Engineer's §lRepair Tool§r brings it back. A destroyed vehicle blows up and leaves a burning wreck: good cover.",
    "§lAPC§r: a mobile spawn point. While it has a free seat your side can deploy straight into it.",
    "Deployment kits place vehicles outside battles; in battles each headquarters has two light vehicles, an APC and a tank.",
  ],
  "Gear": [
    "§lMedkit§r heals you and teammates within 5 blocks.",
    "§lAmmo Box§r gives a magazine for every gun to you and teammates within 6 blocks.",
    "§lBinoculars§r mark an enemy for your side; marked enemies take more damage.",
    "§lSpawn Beacon§r (block): your side can deploy on it. §lAmmo Crates§r resupply you.",
    "§lSmoke Grenades§r hide everyone inside the cloud. §lBarbed Wire§r slows and cuts.",
    "§lM84 Flashbang§r: blinds and stuns everyone with a clear line to it, worst for those facing it. Look away!",
    "§lC4§r: use it to stick a charge where you look; use the §lC4 Detonator§r to fire all your charges.",
    "§lMolotov Cocktail§r (Red Fang): bursts into a patch of burning fuel that sets anyone in it alight.",
    "§lIED§r (Red Fang): plant it on the ground; it arms in 3 seconds and blows when an enemy comes near.",
  ],
};

/** @param {import("@minecraft/server").Player} player */
async function manual(player) {
  const pages = Object.keys(MANUAL);
  const form = new ActionFormData().title("§lField manual");
  for (const p of pages) form.button(`§l${p}`);
  const res = await show(player, form);
  if (!res || res.canceled || res.selection === undefined) return;
  const page = pages[res.selection];
  await show(player, new ActionFormData().title(`§l${page}`).body(MANUAL[/** @type {"Controls"} */ (page)].join("\n\n")).button("Back"));
  await manual(player);
}

/** Lets a player line up the gun's sights with the crosshair on their own screen (it differs between devices and
 * field-of-view settings). Applies to every gun; saved with the player. @param {import("@minecraft/server").Player} player */
async function sightForm(player) {
  const [x, y, z] = sightOffset(player);
  const view = scopeSettings(player);
  const form = new ModalFormData().title("§lSights and scopes")
    .slider("Move the gun left (-) or right (+)", -40, 40, { defaultValue: x, valueStep: 1 })
    .slider("Move the gun down (-) or up (+)", -40, 40, { defaultValue: y, valueStep: 1 })
    .slider("Bring the gun closer (-) or push it away (+)", -40, 40, { defaultValue: z, valueStep: 1 })
    .slider("Your Field of View (Settings > Video): scopes zoom from it", 30, 110, { defaultValue: view.fov, valueStep: 1 })
    .slider("Scope view size (%)", 50, 200, { defaultValue: view.size, valueStep: 5 })
    .toggle("Deep zoom: 3x and stronger scopes slow you down, which narrows the view further", { defaultValue: view.deep })
    .toggle("Reset all to default", { defaultValue: false });
  const res = await show(player, form);
  if (!res || res.canceled || !res.formValues) return;
  const v = res.formValues.filter((n) => n !== undefined);
  const reset = Boolean(v[6]);
  const next = reset ? [0, 0, 0] : [Number(v[0]), Number(v[1]), Number(v[2])];
  setSightOffset(player, next);
  setScopeSettings(player, reset ? { fov: 60, size: 100, deep: true } : { fov: Number(v[3]), size: Number(v[4]), deep: Boolean(v[5]) });
  tell(player, `§aSights ${next.join(" / ")}. §7Aim with right click to check them: the rear sight (or the scope's centre) should sit right under the crosshair. If a scope's ring looks too big or too small, change its size. Adjust again from the Field Radio.`);
}

/** @param {import("@minecraft/server").Player} player */
async function settingsForm(player) {
  const s = settings();
  const damage = [0.6, 1, 1.4];
  const form = new ModalFormData().title("§lSettings")
    .toggle("Friendly fire", { defaultValue: s.friendlyFire })
    .toggle("Explosions break blocks", { defaultValue: s.destruction })
    .toggle("AI patrols outside battles", { defaultValue: s.patrols })
    .slider("Minutes between patrols", 2, 10, { defaultValue: s.patrolMinutes, valueStep: 1 })
    .dropdown("AI damage", ["Low", "Normal", "High"], { defaultValueIndex: Math.max(0, damage.indexOf(s.botDamage)) })
    .toggle("Status bar (HUD)", { defaultValue: s.hud })
    .toggle("Weapon jams and malfunctions", { defaultValue: s.malfunctions })
    .toggle("Recoil moves the view", { defaultValue: s.cameraRecoil })
    .dropdown("Bullet drop", ["Off", "Realistic", "Heavy (x3)"], { defaultValueIndex: s.bulletDrop <= 0 ? 0 : s.bulletDrop > 1 ? 2 : 1 })
    .toggle("Tracers", { defaultValue: s.tracers })
    .slider("Minutes between funding payments", 1, 10, { defaultValue: s.salaryMinutes, valueStep: 1 })
    .toggle("Vanilla mobs (animals, monsters, villagers)", { defaultValue: s.vanillaMobs })
    .toggle("Stealth (soldiers must spot you before they shoot)", { defaultValue: s.stealth });
  const res = await show(player, form);
  if (!res || res.canceled || !res.formValues) return;
  const v = res.formValues.filter((x) => x !== undefined);
  updateSettings({
    friendlyFire: Boolean(v[0]), destruction: Boolean(v[1]), patrols: Boolean(v[2]), patrolMinutes: Number(v[3]),
    botDamage: damage[Number(v[4])] ?? 1, hud: Boolean(v[5]), malfunctions: Boolean(v[6]),
    cameraRecoil: Boolean(v[7]), bulletDrop: [0, 1, 3][Number(v[8])] ?? 1, tracers: Boolean(v[9]),
    salaryMinutes: Number(v[10]) || 2, vanillaMobs: Boolean(v[11]), stealth: Boolean(v[12]),
  });
  sweepVanilla();
  tell(player, "§aSettings saved.");
}
