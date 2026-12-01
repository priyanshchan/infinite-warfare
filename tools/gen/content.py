#!/usr/bin/env python3
"""Writes every JSON file of both packs, and the 3D models with their textures, from the tables in defs.py
and the model builders in held.py and models.py.

Usage:  python3 tools/gen/content.py
Generated folders are wiped and rewritten, so edit the tables and builders, not the output.
"""
from __future__ import annotations

import json
import math
import shutil
import zlib

import numpy as np
from PIL import Image

import gunanims
import held as H
import holds
import models as M
import attach
import viewmodel
from defs import (AI_WEAPONS, AMMO, BLOCKS, BP, CALIBER, DESCRIPTION, FOOD, GEAR, GUN_STATS, GUNS, MELEE, MIN_ENGINE, NS,
                  PROJECTILES, ROOT, RP, SOLDIERS, TEAMS, THROWABLES, TITLE, UUIDS, VEHICLE_KITS, VEHICLES, VERSION)
from poses import POSES

LANG: list[str] = []
RENDER_CONTROLLERS: dict[str, dict] = {}
ANIMATIONS: dict[str, dict] = {}
ANIMATION_CONTROLLERS: dict[str, dict] = {}
SOUND_ENTITIES: dict[str, dict] = {}
ITEM_TEXTURES: dict[str, str] = {}
TERRAIN: dict[str, str] = {}
BLOCK_SOUNDS: dict[str, dict] = {}


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


def nid(name):
    return f"{NS}:{name}"


def other(team):
    return "redfang" if team == "nato" else "nato"


def save_model(model, folder, texture_name=None, texture=None):
    """Writes a model's geometry (and texture) into the resource pack."""
    write(RP / "models" / folder / f"{model.name}.geo.json", model.geometry())
    if texture_name:
        path = RP / "textures" / "models" / f"{texture_name}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        (texture or model.hd()).save(path)


def same_layout(a, b):
    return [c.uv for bn in a.bones for c in bn.cubes] == [c.uv for bn in b.bones for c in bn.cubes]


# ====================================================================== manifests

def manifests():
    version_text = ".".join(map(str, VERSION))
    write(BP / "manifest.json", {
        "format_version": 2,
        "header": {"name": f"{TITLE} [BP]", "description": f"{DESCRIPTION} §7v{version_text}",
                   "uuid": UUIDS["bp_header"], "version": VERSION, "min_engine_version": MIN_ENGINE},
        "modules": [
            {"type": "data", "uuid": UUIDS["bp_data"], "version": VERSION},
            {"type": "script", "language": "javascript", "uuid": UUIDS["bp_script"], "entry": "scripts/main.js",
             "version": VERSION},
        ],
        "dependencies": [
            {"uuid": UUIDS["rp_header"], "version": VERSION},
            {"module_name": "@minecraft/server", "version": "2.8.0"},
            {"module_name": "@minecraft/server-ui", "version": "2.0.0"},
        ],
        "metadata": {"authors": ["Frontline add-on contributors"], "license": "MIT"},
    })
    write(RP / "manifest.json", {
        "format_version": 2,
        "header": {"name": f"{TITLE} [RP]", "description": f"{DESCRIPTION} §7v{version_text}",
                   "uuid": UUIDS["rp_header"], "version": VERSION, "min_engine_version": MIN_ENGINE},
        "modules": [{"type": "resources", "uuid": UUIDS["rp_resources"], "version": VERSION}],
        "dependencies": [{"uuid": UUIDS["bp_header"], "version": VERSION}],
        "metadata": {"authors": ["Frontline add-on contributors"], "license": "MIT"},
    })


# ====================================================================== items

def item(name, display, category="items", stack=64, rarity=None, extra=None):
    ITEM_TEXTURES[f"{NS}_{name}"] = f"textures/items/{NS}/{name}"
    LANG.append(f"item.{NS}.{name}.name={display}")
    comps = {
        "minecraft:icon": {"textures": {"default": f"{NS}_{name}"}},
        "minecraft:display_name": {"value": f"item.{NS}.{name}.name"},
        "minecraft:max_stack_size": stack,
    }
    if rarity and rarity != "common":
        comps["minecraft:rarity"] = rarity
    comps.update(extra or {})
    write(BP / "items" / f"{name}.json", {
        "format_version": "1.21.50",
        "minecraft:item": {"description": {"identifier": nid(name), "menu_category": {"category": category}},
                           "components": comps},
    })


def items():
    for name, display, rarity in GUNS:
        display = f"{display} ({CALIBER[GUN_STATS[name]['ammo']]})"
        item(name, display, "equipment", 1, rarity, {
            "minecraft:hand_equipped": True,
            "minecraft:can_destroy_in_creative": False,
        })
    for name, display, stack in AMMO:
        item(name, display, "equipment", stack)
    for att_id, (display, slot, _guns, _mods) in attach.CATALOGUE.items():
        item(att_id, display, "equipment", 16, "uncommon" if slot == "optic" else None,
             {"minecraft:can_destroy_in_creative": False})
    for name, display, projectile in THROWABLES:
        item(name, display, "equipment", 4, None, {
            "minecraft:throwable": {"do_swing_animation": True, "launch_power_scale": 1.0, "max_launch_power": 1.3},
            "minecraft:projectile": {"projectile_entity": nid(projectile), "minimum_critical_power": 1.0},
        })
    for name, display, stack, rarity in GEAR:
        item(name, display, "equipment", stack, rarity, {"minecraft:can_destroy_in_creative": False})
    for name, display, damage, durability in MELEE:
        item(name, display, "equipment", 1, None, {
            "minecraft:hand_equipped": True,
            "minecraft:damage": damage,
            "minecraft:durability": {"max_durability": durability},
            "minecraft:enchantable": {"slot": "sword", "value": 10},
            "minecraft:can_destroy_in_creative": False,
        })
    for name, display, nutrition, saturation in FOOD:
        item(name, display, "items", 16, None, {
            "minecraft:use_animation": "eat",
            "minecraft:use_modifiers": {"use_duration": 1.6, "movement_modifier": 0.35},
            "minecraft:food": {"nutrition": nutrition, "saturation_modifier": saturation},
        })
    for name, display, entity in VEHICLE_KITS:
        item(name, display, "equipment", 1, "rare", {"minecraft:entity_placer": {"entity": nid(entity)}})
    write(RP / "textures" / "item_texture.json", {
        "resource_pack_name": NS, "texture_name": "atlas.items",
        "texture_data": {k: {"textures": v} for k, v in sorted(ITEM_TEXTURES.items())},
    })


# Player properties the scripts set and every client reads (see player_entity() and gunanims.py).
PROPS = {"act": len(gunanims.ACTIONS), "shot": gunanims.SHOT_STATES - 1, "ads": 1, "armed": 1}
# The player's own sight alignment (quarter pixels on screen: right, up, forward), set in the Field Radio.
CAL_PROPS = ("cal_x", "cal_y", "cal_z")
for _slot in attach.SLOT_ORDER:
    PROPS[f"a_{_slot}"] = len(attach.slot_items(_slot))


def attachment_animation(g):
    """A looping animation that shows each attachment of gun g only while it is fitted, and hides the factory part it
    replaces, by scaling the bones. The player property frontline:a_<slot> holds the fitted attachment's index in
    its slot (attach.slot_items, 1-based; 0 = none); the scripts set it for the gun in hand, so everyone sees it."""
    bones = {}
    by_slot = {}
    for att_id in getattr(g, "attachments", []):
        slot = attach.CATALOGUE[att_id][1]
        by_slot.setdefault(slot, []).append(att_id)
        idx = attach.slot_items(slot).index(att_id) + 1
        on = f"(q.property('{NS}:a_{slot}') == {idx} ? 1.0 : 0.0)"
        bones[f"a_{att_id}"] = {"scale": [on, on, on]}
    for slot in by_slot:
        part = "def_mag" if slot == "magazine" else f"def_{slot}"
        if part in g.bones:
            off = f"(q.property('{NS}:a_{slot}') > 0 ? 0.0 : 1.0)"
            bones[part] = {"scale": [off, off, off]}
    return {"loop": True, "bones": bones}


def _neg(v):
    """A keyframe component negated (numbers, or Molang text)."""
    if isinstance(v, (int, float)):
        return round(-float(v), 3) if v else v
    return f"-({v})"


def game_side(anim):
    """The game applies an attachable's animated positions mirrored sideways (X) against the model, though not its
    rotations (seen in play: the aim pose pushed the pistol right instead of centring the sights). The animations
    are designed in model space, as the preview draws them; this mirrors their X positions for the game."""
    for channels in anim.get("bones", {}).values():
        pos = channels.get("position")
        if pos is None:
            continue
        if isinstance(pos, list):
            channels["position"] = [_neg(pos[0])] + list(pos[1:])
        elif isinstance(pos, dict):
            for t, k in pos.items():
                if isinstance(k, list):
                    pos[t] = [_neg(k[0])] + list(k[1:])
                elif isinstance(k, dict):
                    for side in ("pre", "post"):
                        if isinstance(k.get(side), list):
                            k[side] = [_neg(k[side][0])] + list(k[side][1:])
    return anim


def attachables():
    """The 3D models drawn in the hand in place of the flat item icon. Guns carry the first-person arms and the
    TaCZ-style viewmodel: hip / aim / sprint stance, bob, and the actions driven by player properties."""
    built = H.build_all()
    hold_table = holds.compute()
    guns = {k: built[k] for k in gunanims.TIMING}
    gun_anims, gun_names = gunanims.attachable_animations(NS, guns)
    ANIMATIONS.update(gun_anims)
    ANIMATIONS.update(gunanims.player_animations(NS))
    shared, stance_ctrl = viewmodel.shared_animations(NS)
    ANIMATIONS.update(shared)
    ANIMATION_CONTROLLERS.update(stance_ctrl)
    ANIMATION_CONTROLLERS.update(gunanims.controllers(NS))
    for key, g in built.items():
        save_model(g.model, "entity/held", f"held/{key}")  # the game reads models from models/entity
        animations = {"first": f"animation.{NS}.hold.{g.hold}.first_person",
                      "third": f"animation.{NS}.hold.{g.hold}.third_person"}
        animate = [{"first": "c.is_first_person"}, {"third": "!c.is_first_person"}]
        if key in guns:
            ANIMATIONS.update(viewmodel.stance_animations(NS, key, g))
            animations.update({
                "hide_hands": f"animation.{NS}.vm.hide_hands", "bob": f"animation.{NS}.vm.bob",
                "stance": f"controller.animation.{NS}.vm.stance", "ads": f"animation.{NS}.vm.{key}.ads",
                "sprint": f"animation.{NS}.vm.{key}.sprint",
                "actions": f"controller.animation.{NS}.gun.actions", "shots": f"controller.animation.{NS}.gun.fire",
                **gun_names[key],
            })
            animate += [{"hide_hands": "!c.is_first_person"}, {"bob": "c.is_first_person"},
                        {"stance": "c.is_first_person"}, "actions", "shots"]
            scope = viewmodel.scope_animation(NS, g)
            if scope:
                ANIMATIONS[f"animation.{NS}.vm.{key}.scope"] = scope
                ANIMATIONS[f"animation.{NS}.vm.{key}.scope_hidden"] = viewmodel.scope_hidden(g)
                animations["scope"] = f"animation.{NS}.vm.{key}.scope"
                animations["scope_hidden"] = f"animation.{NS}.vm.{key}.scope_hidden"
                animate += [{"scope": "c.is_first_person"}, {"scope_hidden": "!c.is_first_person"}]
            if getattr(g, "attachments", None):
                name = f"animation.{NS}.gun.{key}.attachments"
                ANIMATIONS[name] = attachment_animation(g)
                animations["attachments"] = name
                animate.append("attachments")
        write(RP / "attachables" / f"{key}.json", {
            "format_version": "1.10.0",
            "minecraft:attachable": {"description": {
                # The identifier must be the item's own: only then does the model replace the flat item.
                "identifier": nid(key),
                "materials": {"default": "entity_alphatest", "enchanted": "entity_alphatest_glint"},
                "textures": {"default": f"textures/models/held/{key}",
                             "enchanted": "textures/misc/enchanted_item_glint"},
                "geometry": {"default": f"geometry.{NS}.held_{key}"},
                "animations": animations,
                "scripts": {"animate": animate},
                "render_controllers": ["controller.render.item_default"],
            }},
        })
    for kind, (third, first) in hold_table.items():
        for view, (rot, pos), sc in (("third_person", third, H.SCALE), ("first_person", first, H.FP_SCALE)):
            ANIMATIONS[f"animation.{NS}.hold.{kind}.{view}"] = {
                "loop": True,
                "bones": {"item": {"rotation": list(rot), "position": [float(v) for v in pos], "scale": sc}},
            }
    # Third-person poses the scripts play on players holding a gun; zero in first person.
    for kind, pose in POSES.items():
        bones = {}
        for bone, (rx, ry, rz) in pose.items():
            pitch = " + q.target_x_rotation" if bone in ("rightArm", "leftArm") else ""
            bones[bone] = {"rotation": [f"({rx}{pitch}) * (1.0 - v.is_first_person)",
                                        f"({ry}) * (1.0 - v.is_first_person)", f"({rz}) * (1.0 - v.is_first_person)"]}
        ANIMATIONS[f"animation.{NS}.player.aim_{kind}"] = {"loop": True, "bones": bones}
    for name, anim in ANIMATIONS.items():
        if name.startswith((f"animation.{NS}.gun.", f"animation.{NS}.vm.", f"animation.{NS}.hold.")):
            game_side(anim)
    gun_data(built)
    return built


def ied_charge():
    """A planted IED: hidden in rubble, it fires when an enemy of its planter's side comes near (explosives.js)."""
    LANG.append(f"entity.{nid('ied_charge')}.name=IED")
    write(BP / "entities" / "ied_charge.json", {
        "format_version": "1.21.0",
        "minecraft:entity": {
            "description": {"identifier": nid("ied_charge"), "is_spawnable": False, "is_summonable": True, "is_experimental": False},
            "components": {
                "minecraft:type_family": {"family": ["frontline_ied", "inanimate"]},
                "minecraft:health": {"value": 6, "max": 6},
                "minecraft:collision_box": {"width": 0.6, "height": 0.25},
                "minecraft:physics": {"has_gravity": True},
                "minecraft:pushable": {"is_pushable": False, "is_pushable_by_piston": False},
                "minecraft:knockback_resistance": {"value": 1.0},
                "minecraft:damage_sensor": {"triggers": [{"cause": "all", "deals_damage": False}]},
                "minecraft:persistent": {},
            },
        },
    })
    write(RP / "entity" / "ied_charge.entity.json", {
        "format_version": "1.10.0",
        "minecraft:client_entity": {"description": {
            "identifier": nid("ied_charge"), "materials": {"default": "entity_alphatest"},
            "textures": {"default": "textures/models/projectiles/ied_charge"},
            "geometry": {"default": f"geometry.{NS}.projectile_ied_charge"},
            "animations": {"scale": f"animation.{NS}.projectile.small"}, "scripts": {"animate": ["scale"]},
            "render_controllers": [f"controller.render.{NS}.single"],
        }},
    })


def c4_charge():
    """A placed C4 charge: it sits where it was put until its owner's detonator fires it (explosives.js)."""
    LANG.append(f"entity.{nid('c4_charge')}.name=C4 Charge")
    write(BP / "entities" / "c4_charge.json", {
        "format_version": "1.21.0",
        "minecraft:entity": {
            "description": {"identifier": nid("c4_charge"), "is_spawnable": False, "is_summonable": True, "is_experimental": False},
            "components": {
                "minecraft:type_family": {"family": ["frontline_c4", "inanimate"]},
                "minecraft:health": {"value": 6, "max": 6},
                "minecraft:collision_box": {"width": 0.4, "height": 0.25},
                "minecraft:physics": {"has_gravity": True},
                "minecraft:pushable": {"is_pushable": False, "is_pushable_by_piston": False},
                "minecraft:knockback_resistance": {"value": 1.0},
                "minecraft:damage_sensor": {"triggers": [{"cause": "all", "deals_damage": False}]},
                "minecraft:persistent": {},
            },
        },
    })
    write(RP / "entity" / "c4_charge.entity.json", {
        "format_version": "1.10.0",
        "minecraft:client_entity": {"description": {
            "identifier": nid("c4_charge"), "materials": {"default": "entity_alphatest"},
            "textures": {"default": f"textures/models/projectiles/c4_charge"},
            "geometry": {"default": f"geometry.{NS}.projectile_c4_charge"},
            "animations": {"scale": f"animation.{NS}.projectile.small"}, "scripts": {"animate": ["scale"]},
            "render_controllers": [f"controller.render.{NS}.single"],
        }},
    })


def player_entity():
    """The player, with the properties the guns' animations and attachments read (PROPS). This replaces the vanilla
    player definition: the components are the game's own (tools/gen/vanilla/player.json, from Mojang's
    bedrock-samples), with only the properties added."""
    vanilla = json.loads((ROOT / "tools" / "gen" / "vanilla" / "player.json").read_text(encoding="utf-8"))
    desc = vanilla["minecraft:entity"]["description"]
    props = desc.setdefault("properties", {})
    for name, top in PROPS.items():
        props[f"{NS}:{name}"] = {"type": "int", "range": [0, top], "default": 0, "client_sync": True}
    for name in CAL_PROPS:
        props[f"{NS}:{name}"] = {"type": "int", "range": [-40, 40], "default": 0, "client_sync": True}
    # the size of the scope view across the line of sight, in percent (Field Radio > Sights and scopes)
    props[f"{NS}:sv"] = {"type": "int", "range": [0, 200], "default": 100, "client_sync": True}
    write(BP / "entities" / "player.json", vanilla)
    # The game's own first-person player (resource pack), with one change: while a gun is in hand (frontline:armed),
    # the attack swing is held at rest, so firing with left click does not swing the arm and the gun with it.
    client = json.loads((ROOT / "tools" / "gen" / "vanilla" / "player.entity.json").read_text(encoding="utf-8"))
    scripts = client["minecraft:client_entity"]["description"].setdefault("scripts", {})
    scripts["pre_animation"] = [f"variable.attack_time = q.property('{NS}:armed') > 0 ? 0.0 : variable.attack_time;"] + \
        scripts.get("pre_animation", [])
    write(RP / "entity" / "player.entity.json", client)


# The spent casing each cartridge leaves (the particle the scripts throw out of the port).
CASING = {"ammo_9mm": "pistol", "ammo_45acp": "pistol", "ammo_50ae": "pistol", "ammo_57": "pistol",
          "ammo_762x39": "steel", "ammo_545": "steel", "ammo_12g": "shell", "ammo_338": "big", "ammo_50bmg": "big",
          "ammo_84mm": "none", "ammo_pg7v": "none", "ammo_40mm": "none"}


def gun_data(built):
    """Writes everything the scripts need to know about the guns and attachments (gundata.js), and the attachment
    reference (docs/attachments.md)."""
    names = dict((g[0], g[1]) for g in GUNS)
    guns = {}
    for k in gunanims.TIMING:
        st = dict(GUN_STATS[k])
        st["ammo"] = nid(st["ammo"])
        if "projectile" in st:
            st["projectile"] = nid(st["projectile"])
        st["sound"] = f"{NS}.{st['sound']}"
        guns[nid(k)] = {"key": k, "name": names[k], "caliber": CALIBER[GUN_STATS[k]["ammo"]], **st,
                        "timing": gunanims.TIMING[k],
                        "cues": {act: [list(c) for c in cues] for act, cues in gunanims.CUES.get(k, {}).items()},
                        "casing": CASING.get(GUN_STATS[k]["ammo"], "brass"),
                        "slots": [s for s in attach.SLOT_ORDER if s in built[k].mounts or
                                  (s == "magazine" and built[k].mag_profile is not None)],
                        "mounts": {slot: m for slot, m in built[k].mounts.items()}}
    atts = {nid(a): {"key": a, "name": v[0], "slot": v[1], "guns": [nid(x) for x in v[2]], "mods": v[3],
                     "index": attach.slot_items(v[1]).index(a) + 1}
            for a, v in attach.CATALOGUE.items()}
    skin_index = {skin: i for i, skin in enumerate(all_skins())}
    soldiers = {nid(name): {"gun": nid(spec["gun"]), "skins": [skin_index[k] for k in spec["skins"]]}
                for name, spec in SOLDIERS.items()}
    data = {"guns": guns, "attachments": atts, "slots": attach.SLOT_ORDER, "soldiers": soldiers,
            "actions": gunanims.ACTIONS, "shotStates": gunanims.SHOT_STATES}
    js = ("// Generated by tools/gen/content.py from defs.py, attach.py, guns*.py and gunanims.py - do not edit.\n"
          "// guns: stats, animation timings (the cooldown lengths the 3D models listen for), slots and mounts.\n"
          "// attachments: name, slot, the guns each fits, its effects and its index in its slot (the player property).\n"
          "// soldiers: the gun each soldier type carries and the corpse skin of each of its uniforms.\n"
          f"export const GUN_DATA = {json.dumps(data, indent=2)};\n")
    (BP / "scripts" / "gundata.js").write_text(js, encoding="utf-8")
    lines = ["# Weapon attachments", "",
             "Generated by `tools/gen/content.py` from `tools/gen/attach.py`. Fit attachments with the **Gunsmith** "
             "(Field Radio > Gunsmith, or use an attachment item while it is in your inventory).", "",
             "## Effects", "",
             "Numbers multiply the gun's own value (0.7 = 30% less). `spread`: hip-fire spread; `ads`: spread while "
             "crouched (aiming); `vrec` / `hrec`: vertical / horizontal recoil; `velocity`: muzzle velocity (flatter "
             "and longer flight); `noise`: how loud; `reload`: reload time; `mag`: magazine size; `mag_add`: extra "
             "rounds; `zoom`: magnification while aiming; `nv`: night vision while aiming; `laser`: a laser dot; "
             "`light`: lights up where you aim; `flash`: hides the muzzle flash; `bipod`: much steadier when crouched.", "",
             "| Attachment | Slot | Effects | Fits |", "| --- | --- | --- | --- |"]
    for a, (name, slot, gs, mods) in attach.CATALOGUE.items():
        eff = ", ".join(f"{k} ×{v}" if isinstance(v, float) else f"{k} {v}" for k, v in mods.items())
        lines.append(f"| {name} | {slot} | {eff} | {', '.join(names[x] for x in gs)} |")
    lines += ["", "## How a fitted attachment shows on the gun", "",
              "- Every attachment is modelled onto every gun it fits, in a bone `a_<id>` under the gun's `att_<slot>` "
              "bone (under `mag` for magazines), placed from the gun's mount.",
              "- The scripts set a player property per slot, `frontline:a_<slot>`, to the fitted attachment's index in "
              "its slot (0 = none) for the gun in hand. Player properties reach every client, so everyone sees them.",
              "- The gun's looping animation `animation.frontline.gun.<gun>.attachments` scales `a_<id>` to full size "
              "while its slot property holds its index, and the factory part `def_<slot>` to nothing while the slot "
              "holds anything.", "",
              "## Mounts per gun", "",
              "Positions are in the gun's own frame and units (quarter pixels): `f` forward along the barrel, `u` up, "
              "`s` to the gun's left; `length` is the usable rail length.", ""]
    for k in gunanims.TIMING:
        lines += [f"### {names[k]} ({CALIBER[GUN_STATS[k]['ammo']]})", "", "| Slot | f | u | s | rail length |",
                  "| --- | --- | --- | --- | --- |"]
        for slot, m in built[k].mounts.items():
            lines.append(f"| {slot} | {m['f']} | {m['u']} | {m['s']} | {m['length'] or '-'} |")
        fits = [attach.CATALOGUE[a][0] for a in getattr(built[k], "attachments", [])]
        lines += ["", f"Takes: {', '.join(fits) if fits else 'none'}.", ""]
    (ROOT / "docs" / "attachments.md").write_text("\n".join(lines), encoding="utf-8")


# ====================================================================== blocks

def blocks():
    for name, display, sound, seconds, colour, light, render in BLOCKS:
        LANG.append(f"tile.{nid(name)}.name={display}")
        BLOCK_SOUNDS[nid(name)] = {"sound": sound}
        TERRAIN[f"{NS}_{name}"] = f"textures/blocks/{NS}/{name}"
        comps = {
            "minecraft:material_instances": {"*": {"texture": f"{NS}_{name}", "render_method": render}},
            "minecraft:map_color": colour,
        }
        if name in M.BLOCK_MODELS:
            model = M.BLOCK_MODELS[name]()
            save_model(model, "blocks")
            path = RP / "textures" / "blocks" / NS / f"{name}.png"
            path.parent.mkdir(parents=True, exist_ok=True)
            model.hd().save(path)
            comps["minecraft:geometry"] = f"geometry.{NS}.block_{name}"
        else:
            comps["minecraft:geometry"] = "minecraft:geometry.full_block"
        if seconds < 0:
            comps["minecraft:destructible_by_mining"] = False
            comps["minecraft:destructible_by_explosion"] = False
        else:
            comps["minecraft:destructible_by_mining"] = {"seconds_to_destroy": seconds}
            comps["minecraft:destructible_by_explosion"] = {"explosion_resistance": 8 if name == "sandbags" else 3}
        if light:
            comps["minecraft:light_emission"] = light
        if name == "barbed_wire":
            comps["minecraft:collision_box"] = False
            comps["minecraft:light_dampening"] = 0
        if name in ("ammo_crate", "spawn_beacon"):
            comps["minecraft:light_dampening"] = 0
            comps["minecraft:collision_box"] = {"origin": [-7, 0, -7], "size": [14, 12 if name == "ammo_crate" else 8, 14]}
            comps["minecraft:selection_box"] = {"origin": [-7, 0, -7], "size": [14, 12 if name == "ammo_crate" else 16, 14]}
        if name.startswith("flag_"):
            comps["minecraft:loot"] = "loot_tables/empty.json"
        write(BP / "blocks" / f"{name}.json", {
            "format_version": "1.21.80",
            "minecraft:block": {"description": {"identifier": nid(name), "menu_category": {"category": "construction"}},
                                "components": comps},
        })
    write(RP / "textures" / "terrain_texture.json", {
        "resource_pack_name": NS, "texture_name": "atlas.terrain", "padding": 8, "num_mip_levels": 4,
        "texture_data": {k: {"textures": v} for k, v in sorted(TERRAIN.items())},
    })
    write(RP / "blocks.json", {"format_version": "1.21.40", **BLOCK_SOUNDS})


# ====================================================================== soldiers

def team_test(team, subject="other"):
    return {"any_of": [{"test": "is_family", "subject": subject, "value": team},
                       {"test": "has_tag", "subject": subject, "value": f"fl_team_{team}"}]}


def soldier(name, spec):
    team, enemy = spec["team"], other(spec["team"])
    w = AI_WEAPONS[spec["weapon"]]
    skins = spec["skins"]
    LANG.append(f"entity.{nid(name)}.name={spec['name']}")
    LANG.append(f"item.spawn_egg.entity.{nid(name)}.name=Spawn {spec['name']}")
    groups = {
        f"{NS}:despawnable": {"minecraft:despawn": {"despawn_from_distance": {"min_distance": 64, "max_distance": 128}}},
    }
    for i in range(len(skins)):
        groups[f"{NS}:skin_{i}"] = {"minecraft:variant": {"value": i}}
    # Badly hurt, a soldier falls back from the enemy for a while (the script starts and ends it).
    groups[f"{NS}:retreating"] = {"minecraft:behavior.avoid_mob_type": {
        "priority": 1, "remove_target": False, "ignore_visibility": True, "entity_types": [
            {"filters": team_test(enemy), "max_dist": 18, "walk_speed_multiplier": 1.15, "sprint_speed_multiplier": 1.4,
             "sprint_distance": 8}]}}
    comps = {
        "minecraft:type_family": {"family": ["frontline_soldier", team, f"{NS}_{team}", "human", "mob"]},
        "minecraft:health": {"value": spec["hp"], "max": spec["hp"]},
        "minecraft:collision_box": {"width": 0.6, "height": 1.9},
        "minecraft:movement": {"value": spec["speed"]},
        "minecraft:movement.basic": {},
        "minecraft:jump.static": {},
        "minecraft:can_climb": {},
        "minecraft:navigation.walk": {"can_path_over_water": True, "avoid_water": True, "can_pass_doors": True,
                                      "can_open_doors": True, "avoid_damage_blocks": True, "can_walk": True},
        "minecraft:physics": {},
        "minecraft:pushable": {"is_pushable": True, "is_pushable_by_piston": True},
        "minecraft:nameable": {},
        "minecraft:follow_range": {"value": 64, "max": 64},
        "minecraft:breathable": {"total_supply": 15, "suffocate_time": 0},
        "minecraft:experience_reward": {"on_death": f"query.last_hit_by_player ? {spec['xp']} : 0"},
        "minecraft:loot": {"table": f"loot_tables/entities/{name}.json"},
        "minecraft:is_hidden_when_invisible": {},
        "minecraft:conditional_bandwidth_optimization": {},
        "minecraft:hurt_on_condition": {"damage_conditions": [{
            "filters": {"test": "in_lava", "subject": "self", "operator": "==", "value": True},
            "cause": "lava", "damage_per_tick": 4}]},
        # Teammates' bullets (and players of the same team) never hurt.
        "minecraft:damage_sensor": {"triggers": [
            {"on_damage": {"filters": team_test(team)}, "deals_damage": False},
            {"cause": "fall", "damage_multiplier": 0.5},
        ]},
        "minecraft:shooter": {"def": nid(w["projectile"])},
        "minecraft:behavior.float": {"priority": 0},
        "minecraft:behavior.hurt_by_target": {"priority": 1, "entity_types": {"filters": {"none_of": [
            {"test": "is_family", "subject": "other", "value": team},
            {"test": "has_tag", "subject": "other", "value": f"fl_team_{team}"}]}}},
        "minecraft:behavior.nearest_attackable_target": {
            "priority": 2, "must_see": True, "must_see_forget_duration": 4.0, "reselect_targets": True,
            "scan_interval": 10, "within_radius": 56.0,
            # Stealth: enemy soldiers are fair game; a player only once this side has spotted him (the script
            # tags him fl_seen_<side> while the side knows where he is).
            "entity_types": [
                {"filters": {"all_of": [team_test(enemy),
                                        {"test": "is_family", "subject": "other", "operator": "!=", "value": "player"}]},
                 "max_dist": 56},
                {"filters": {"all_of": [team_test(enemy),
                                        {"test": "is_family", "subject": "other", "value": "player"},
                                        {"test": "has_tag", "subject": "other", "value": f"fl_seen_{team}"}]},
                 "max_dist": 56},
                {"filters": {"all_of": [{"test": "is_family", "subject": "other", "value": "monster"}]}, "max_dist": 20},
            ],
        },
        "minecraft:behavior.ranged_attack": {
            "priority": 3, "attack_interval_min": w["interval"][0], "attack_interval_max": w["interval"][1],
            "attack_radius": w["radius"], "burst_shots": w["burst"], "burst_interval": 0.12,
            "speed_multiplier": 1.0, "target_in_sight_time": 0.4,
        },
        # With nobody to fight, soldiers advance on the nearest flag their team does not hold.
        "minecraft:behavior.move_to_block": {
            "priority": 5, "tick_interval": 60, "search_range": 40, "search_height": 6, "goal_radius": 3.5,
            "stay_duration": 30, "speed_multiplier": 1.0, "start_chance": 1.0, "target_selection_method": "nearest",
            "target_blocks": [nid("flag_neutral"), nid(f"flag_{enemy}")],
        },
        "minecraft:behavior.random_stroll": {"priority": 7, "speed_multiplier": 0.8},
        "minecraft:behavior.look_at_player": {"priority": 8, "look_distance": 8, "probability": 0.02},
        "minecraft:behavior.random_look_around": {"priority": 9},
    }
    spawned = [{"add": {"component_groups": [f"{NS}:despawnable"]}}]
    if len(skins) > 1:
        spawned.append({"randomize": [{"weight": 1, "add": {"component_groups": [f"{NS}:skin_{i}"]}}
                                      for i in range(len(skins))]})
    else:
        spawned[0]["add"]["component_groups"].append(f"{NS}:skin_0")
    write(BP / "entities" / f"{name}.json", {
        "format_version": "1.21.0",
        "minecraft:entity": {
            "description": {"identifier": nid(name), "is_spawnable": True, "is_summonable": True,
                            "is_experimental": False},
            "component_groups": groups,
            "components": comps,
            "events": {
                "minecraft:entity_spawned": {"sequence": spawned},
                f"{NS}:make_persistent": {"remove": {"component_groups": [f"{NS}:despawnable"]}},
                f"{NS}:retreat": {"add": {"component_groups": [f"{NS}:retreating"]}},
                f"{NS}:regroup": {"remove": {"component_groups": [f"{NS}:retreating"]}},
            },
        },
    })

    # ---- client: one geometry and texture per uniform
    geos, texs = {}, {}
    for i, skin in enumerate(skins):
        model = M.soldier(name, skin)
        save_model(model, "entity", f"soldiers/{skin}")
        geos[f"skin_{i}"] = f"geometry.{NS}.soldier_{skin}"
        texs[f"skin_{i}"] = f"textures/models/soldiers/{skin}"
    write(RP / "entity" / f"{name}.entity.json", {
        "format_version": "1.10.0",
        "minecraft:client_entity": {"description": {
            "identifier": nid(name),
            "materials": {"default": "entity_alphatest"},
            "textures": texs,
            "geometry": geos,
            "animations": {
                "look": f"animation.{NS}.soldier.look", "walk": f"animation.{NS}.soldier.walk",
                "aim": f"animation.{NS}.soldier.aim", "gun": f"animation.{NS}.soldier.gun",
            },
            "scripts": {"animate": ["look", "walk", "aim", "gun"]},
            "render_controllers": [f"controller.render.{NS}.{name}"],
            "spawn_egg": {"base_color": spec["egg"][0], "overlay_color": spec["egg"][1]},
        }},
    })
    RENDER_CONTROLLERS[f"controller.render.{NS}.{name}"] = {
        "arrays": {
            "textures": {"Array.skins": [f"Texture.skin_{i}" for i in range(len(skins))]},
            "geometries": {"Array.geos": [f"Geometry.skin_{i}" for i in range(len(skins))]},
        },
        "geometry": "Array.geos[query.variant]",
        "materials": [{"*": "Material.default"}],
        "textures": ["Array.skins[query.variant]"],
    }
    SOUND_ENTITIES[nid(name)] = {"volume": 1.0, "pitch": [0.9, 1.1],
                                 "events": {"hurt": "game.player.hurt", "death": "game.player.die",
                                            "step": {"sound": "step.gravel", "volume": 0.2, "pitch": 1.0}}}


def all_skins():
    """Every soldier uniform, in a fixed order (the corpse's skin property indexes it)."""
    return [skin for spec in SOLDIERS.values() for skin in spec["skins"]]


def corpse():
    """The body of a fallen soldier: takes the soldier's place, falls with a death animation (backward or forward),
    lies a while and sinks into the ground. The scripts set its uniform and which way it falls."""
    skins = all_skins()
    LANG.append(f"entity.{nid('corpse')}.name=Fallen Soldier")
    write(BP / "entities" / "corpse.json", {
        "format_version": "1.21.0",
        "minecraft:entity": {
            "description": {"identifier": nid("corpse"), "is_spawnable": False, "is_summonable": True, "is_experimental": False,
                            "properties": {
                                f"{NS}:skin": {"type": "int", "range": [0, len(skins) - 1], "default": 0, "client_sync": True},
                                f"{NS}:fall": {"type": "int", "range": [0, 1], "default": 0, "client_sync": True}}},
            "component_groups": {f"{NS}:gone": {"minecraft:instant_despawn": {}}},
            "components": {
                "minecraft:type_family": {"family": ["frontline_corpse", "inanimate"]},
                "minecraft:health": {"value": 20, "max": 20},
                "minecraft:damage_sensor": {"triggers": [{"cause": "all", "deals_damage": False}]},
                "minecraft:collision_box": {"width": 0.6, "height": 0.3},
                "minecraft:physics": {},
                "minecraft:pushable": {"is_pushable": False, "is_pushable_by_piston": True},
                "minecraft:knockback_resistance": {"value": 1.0},
                "minecraft:fire_immune": True,
                "minecraft:conditional_bandwidth_optimization": {},
                "minecraft:timer": {"looping": False, "time": 12.0, "time_down_event": {"event": f"{NS}:despawn"}},
            },
            "events": {f"{NS}:despawn": {"add": {"component_groups": [f"{NS}:gone"]}}},
        },
    })
    write(RP / "entity" / "corpse.entity.json", {
        "format_version": "1.10.0",
        "minecraft:client_entity": {"description": {
            "identifier": nid("corpse"),
            "materials": {"default": "entity_alphatest"},
            "textures": {f"skin_{i}": f"textures/models/soldiers/{k}" for i, k in enumerate(skins)},
            "geometry": {f"skin_{i}": f"geometry.{NS}.soldier_{k}" for i, k in enumerate(skins)},
            "animations": {"back": f"animation.{NS}.corpse.fall_back", "front": f"animation.{NS}.corpse.fall_forward",
                           "sink": f"animation.{NS}.corpse.sink"},
            "scripts": {"animate": [{"back": f"q.property('{NS}:fall') == 0"}, {"front": f"q.property('{NS}:fall') == 1"}, "sink"]},
            "render_controllers": [f"controller.render.{NS}.corpse"],
        }},
    })
    prop = f"q.property('{NS}:skin')"
    RENDER_CONTROLLERS[f"controller.render.{NS}.corpse"] = {
        "arrays": {
            "textures": {"Array.skins": [f"Texture.skin_{i}" for i in range(len(skins))]},
            "geometries": {"Array.geos": [f"Geometry.skin_{i}" for i in range(len(skins))]},
        },
        "geometry": f"Array.geos[{prop}]",
        "materials": [{"*": "Material.default"}],
        "textures": [f"Array.skins[{prop}]"],
        "part_visibility": [{"*": True}, {"gun": False}],  # the gun was dropped
    }

    def keys(frames):
        return {f"{t:.2f}".rstrip("0").rstrip(".") if t else "0.0": list(v) for t, v in frames}

    # Shot and falling on its back: a jolt, knees buckle, arms fly up, it tips backward and lands with a bounce.
    ANIMATIONS[f"animation.{NS}.corpse.fall_back"] = {"loop": "hold_on_last_frame", "animation_length": 1.0, "bones": {
        "root": {"rotation": keys([(0, (0, 0, 0)), (0.18, (8, 0, 0)), (0.45, (-35, 0, 4)), (0.75, (-92, 0, 6)),
                                   (0.86, (-85, 0, 5)), (1.0, (-90, 0, 5))]),
                 "position": keys([(0, (0, 0, 0)), (0.18, (0, -1.5, 0)), (0.45, (0, -1, 0)), (0.75, (0, 2.4, 0)),
                                   (0.86, (0, 3.2, 0)), (1.0, (0, 2.2, 0))])},
        "body": {"rotation": keys([(0, (0, 0, 0)), (0.18, (14, 0, 0)), (0.75, (0, 0, 0))])},
        "head": {"rotation": keys([(0, (0, 0, 0)), (0.18, (28, 0, 0)), (0.6, (-25, 10, 0)), (1.0, (-8, 32, 0))])},
        "rightArm": {"rotation": keys([(0, (0, 0, 0)), (0.25, (-75, 0, 20)), (0.6, (-120, 0, 40)), (1.0, (-20, 0, 70))])},
        "leftArm": {"rotation": keys([(0, (0, 0, 0)), (0.25, (-55, 0, -18)), (0.6, (-100, 0, -35)), (1.0, (-30, 0, -55))])},
        "rightLeg": {"rotation": keys([(0, (0, 0, 0)), (0.25, (-28, 0, 0)), (0.6, (-40, 0, 6)), (1.0, (-6, 0, 12))])},
        "leftLeg": {"rotation": keys([(0, (0, 0, 0)), (0.25, (12, 0, 0)), (0.6, (-10, 0, -4)), (1.0, (2, 0, -9))])},
    }}
    # Falling forward onto the face: doubles over, drops to the knees and topples, arms out to break the fall.
    ANIMATIONS[f"animation.{NS}.corpse.fall_forward"] = {"loop": "hold_on_last_frame", "animation_length": 1.0, "bones": {
        "root": {"rotation": keys([(0, (0, 0, 0)), (0.15, (-7, 0, 0)), (0.45, (30, 0, -3)), (0.78, (92, 0, -5)),
                                   (0.88, (86, 0, -4)), (1.0, (90, 0, -4))]),
                 "position": keys([(0, (0, 0, 0)), (0.3, (0, -3, 0)), (0.5, (0, -3.5, 0)), (0.78, (0, 2.4, 0)),
                                   (0.88, (0, 3.0, 0)), (1.0, (0, 2.2, 0))])},
        "body": {"rotation": keys([(0, (0, 0, 0)), (0.3, (25, 0, 0)), (0.78, (5, 0, 0)), (1.0, (0, 0, 0))])},
        "head": {"rotation": keys([(0, (0, 0, 0)), (0.3, (20, 0, 0)), (0.78, (-30, -20, 0)), (1.0, (-25, -40, 0))])},
        "rightArm": {"rotation": keys([(0, (0, 0, 0)), (0.3, (-20, 0, 10)), (0.7, (-150, 0, 30)), (1.0, (-165, 0, 40))])},
        "leftArm": {"rotation": keys([(0, (0, 0, 0)), (0.3, (-10, 0, -10)), (0.7, (-60, 0, -40)), (1.0, (-15, 0, -60))])},
        "rightLeg": {"rotation": keys([(0, (0, 0, 0)), (0.3, (-50, 0, 0)), (0.78, (-10, 0, 8)), (1.0, (0, 0, 10))])},
        "leftLeg": {"rotation": keys([(0, (0, 0, 0)), (0.3, (-40, 0, 0)), (0.78, (5, 0, -6)), (1.0, (8, 0, -8))])},
    }}
    # Near the end of its time the body sinks into the ground before it is gone.
    ANIMATIONS[f"animation.{NS}.corpse.sink"] = {"loop": True, "bones": {
        "root": {"position": [0, "math.max(0.0, q.life_time - 10.5) * -10.0", 0]}}}


def soldier_animations():
    speed = "math.clamp(query.modified_move_speed, 0.0, 1.0)"
    swing = "math.cos(query.modified_distance_moved * 38.17)"
    swing_b = "math.cos(query.modified_distance_moved * 38.17 + 180.0)"
    ANIMATIONS[f"animation.{NS}.soldier.look"] = {"loop": True, "bones": {
        "head": {"rotation": ["query.target_x_rotation", "query.target_y_rotation", 0.0]}}}
    ANIMATIONS[f"animation.{NS}.soldier.walk"] = {"loop": True, "bones": {
        "rightLeg": {"rotation": [f"{swing} * 45.0 * {speed}", 0.0, 0.0]},
        "leftLeg": {"rotation": [f"{swing_b} * 45.0 * {speed}", 0.0, 0.0]},
        "body": {"rotation": [f"4.0 * {speed}", 0.0, 0.0]},
    }}
    right, left = POSES["rifle"]["rightArm"], POSES["rifle"]["leftArm"]
    ANIMATIONS[f"animation.{NS}.soldier.aim"] = {"loop": True, "bones": {
        "rightArm": {"rotation": [f"{-18 + right[0]} + query.target_x_rotation", right[1], right[2]]},
        "leftArm": {"rotation": [f"{left[0]} + query.target_x_rotation", left[1], left[2]]},
    }}
    ANIMATIONS[f"animation.{NS}.soldier.gun"] = {"loop": True, "bones": {"gun": {"scale": H.SCALE}}}


# ====================================================================== projectiles

def projectiles(models):
    for name, (power, gravity, damage) in PROJECTILES.items():
        on_hit = {"remove_on_hit": {}}
        if damage:
            on_hit["impact_damage"] = {"damage": damage, "knockback": False, "semi_random_diff_damage": False,
                                       "destroy_on_hit": True}
        if name in ("frag_grenade", "smoke_grenade", "flashbang"):
            on_hit = {"stick_in_ground": {"shake_time": 0.0}}
        proj = {"on_hit": on_hit, "power": power or 0.8, "gravity": gravity, "inertia": 1.0, "liquid_inertia": 0.6,
                "anchor": 1, "offset": [0, -0.1, 0], "uncertainty_base": 5.0 if name == "bullet" else 2.0,
                "uncertainty_multiplier": 0.0, "reflect_on_hurt": False}
        lifetime = 6 if name in ("frag_grenade", "smoke_grenade", "flashbang") else 8 if name == "grenade_40mm" else 4
        write(BP / "entities" / f"{name}.json", {
            "format_version": "1.21.0",
            "minecraft:entity": {
                "description": {"identifier": nid(name), "is_spawnable": False, "is_summonable": True,
                                "is_experimental": False, "runtime_identifier": "minecraft:snowball"},
                "component_groups": {f"{NS}:expire": {"minecraft:instant_despawn": {}}},
                "components": {
                    "minecraft:collision_box": {"width": 0.25, "height": 0.25},
                    "minecraft:projectile": proj,
                    "minecraft:physics": {},
                    "minecraft:pushable": {"is_pushable": False, "is_pushable_by_piston": True},
                    "minecraft:conditional_bandwidth_optimization": {
                        "default_values": {"max_optimized_distance": 80.0, "max_dropped_ticks": 7,
                                           "use_motion_prediction_hints": True}},
                    "minecraft:timer": {"looping": False, "time": lifetime, "time_down_event": {"event": f"{NS}:expire"}},
                },
                "events": {f"{NS}:expire": {"add": {"component_groups": [f"{NS}:expire"]}}},
            },
        })
        model = models[name]
        save_model(model, "entity", f"projectiles/{name}")
        anims = {}
        animate = []
        if model.bones[0].scale != 1.0:
            anims["scale"] = f"animation.{NS}.projectile.small"
            animate.append("scale")
        write(RP / "entity" / f"{name}.entity.json", {
            "format_version": "1.10.0",
            "minecraft:client_entity": {"description": {
                "identifier": nid(name),
                "materials": {"default": "entity_emissive_alpha" if name in ("bullet", "sniper_bullet") else "entity_alphatest"},
                "textures": {"default": f"textures/models/projectiles/{name}"},
                "geometry": {"default": f"geometry.{NS}.projectile_{name}"},
                **({"animations": anims, "scripts": {"animate": animate}} if animate else {}),
                "render_controllers": [f"controller.render.{NS}.single"],
            }},
        })
    ANIMATIONS[f"animation.{NS}.projectile.small"] = {"loop": True, "bones": {"root": {"scale": H.SCALE}}}
    RENDER_CONTROLLERS[f"controller.render.{NS}.single"] = {
        "geometry": "Geometry.default", "materials": [{"*": "Material.default"}], "textures": ["Texture.default"]}


# ====================================================================== vehicles

# Each vehicle type has a model per side (the APC one model in two paints); tools/gen/veh_*.py build them and give
# their seats, gun pivots and exhausts (model units: x left, y up, front at -z).
VARIANT_BUILDERS = {
    ("jeep", "nato"): ("veh_light", "build_humvee", (), "humvee"),
    ("jeep", "redfang"): ("veh_light", "build_technical", (), "technical"),
    ("tank", "nato"): ("veh_tanks", "build_tank_nato", (), "tank_nato"),
    ("tank", "redfang"): ("veh_tanks", "build_tank_redfang", (), "tank_redfang"),
    ("apc", "nato"): ("veh_apc", "build_apc", ("nato",), "apc"),
    ("apc", "redfang"): ("veh_apc", "build_apc", ("redfang",), "apc"),
}
SIDES = ("nato", "redfang")
# How far below the seat cushion a rider's position is put so he sits on it (blocks).
SEAT_DROP = 0.4


def vehicle_variants():
    """(kind, side) -> (model, spec), each model packed."""
    import importlib
    out = {}
    for (kind, side), (mod, fn, args, key) in VARIANT_BUILDERS.items():
        m = importlib.import_module(mod)
        model = getattr(m, fn)(*args)
        model.pack()
        spec = dict(m.SPECS[key])
        if kind == "apc":  # the passengers' benches face outward: seats 2 and 4 to the left, 3 and 5 to the right
            spec["facing"] = {2: -90, 4: -90, 3: 90, 5: 90}
        out[(kind, side)] = (model, spec)
    return out


def to_entity(p):
    """A point in model units to the entity's own frame in blocks (x left, y up, z forward)."""
    return [round(p[0] / 16, 4), round(p[1] / 16, 4), round(-p[2] / 16, 4)]


def burnt(img, seed):
    """A vehicle's texture as a burnt-out wreck: soot black, scorched metal, rust."""
    a = np.asarray(img).astype(np.float32)
    rgb = a[..., :3]
    grey = rgb.mean(axis=2, keepdims=True)
    rng = np.random.default_rng(seed)
    noise = rng.random(a.shape[:2])[..., None]
    soot = grey * 0.22 + rgb * 0.06 + noise * 18
    rust = np.array([96, 52, 30], np.float32) * (0.6 + 0.4 * noise)
    out = np.where(noise > 0.86, rust, soot)
    out = np.round(out / 6) * 6  # fewer shades: the texture compresses far better
    out[a[..., 3] == 0] = 0
    a[..., :3] = np.clip(out, 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def vehicle_data(variants):
    """What the scripts need to know of each vehicle's model: seats, the gun's pivots and muzzle, exhausts, size."""
    data = {}
    for (kind, side), (model, spec) in variants.items():
        d = {"seats": [to_entity(p) for p in spec["seats"]],
             "exhaust": [to_entity(p) for p in (spec["exhaust"] if isinstance(spec["exhaust"][0], (list, tuple)) else [spec["exhaust"]])],
             "length": round(spec["length"] / 16, 3), "width": round(spec["width"] / 16, 3), "height": round(spec["height"] / 16, 3)}
        if "turret_pivot" in spec:
            d["turret"] = {"pivot": to_entity(spec["turret_pivot"]), "barrel": to_entity(spec["barrel_pivot"]),
                           "muzzle": to_entity(spec["muzzle"]), "coax": to_entity(spec.get("coax_muzzle", spec["muzzle"]))}
        else:
            d["gun"] = {"pivot": to_entity(spec["gun_yaw_pivot"]), "barrel": to_entity(spec["gun_pitch_pivot"]),
                        "muzzle": to_entity(spec["muzzle"])}
        data.setdefault(kind, {})[side] = d
    js = ("// Generated by tools/gen/content.py from the vehicle models (tools/gen/veh_*.py) - do not edit.\n"
          "// Per vehicle and side, in the vehicle's own frame in blocks (x left, y up, z forward): the seats, the turret's\n"
          "// or mount's pivot, the gun's trunnion and muzzle (and the coaxial gun's), the exhausts and the hull's size.\n"
          f"export const VEHICLE_MODELS = {json.dumps(data)};\n")
    (BP / "scripts" / "vehicledata.js").write_text(js, encoding="utf-8")


def seat_list(spec):
    seats = []
    for i, p in enumerate(spec["seats"]):
        seat = {"position": [round(p[0] / 16, 3), round(p[1] / 16 - SEAT_DROP, 3), round(-p[2] / 16, 3)]}
        facing = spec.get("facing", {}).get(i)
        if facing is not None:
            seat["rotate_rider_by"] = facing
        seats.append(seat)
    return seats


def rideable(spec, seats):
    return {"seat_count": seats, "family_types": ["player"], "interact_text": "action.interact.ride.horse",
            "pull_in_entities": False, "crouching_skip_interact": True, "seats": seat_list(spec)}


def vehicles():
    variants = vehicle_variants()
    vehicle_data(variants)
    geos = {}  # kind -> side -> geometry id
    for (kind, side), (model, spec) in variants.items():
        LANG.append(f"entity.{nid(kind)}.name={VEHICLES[kind]['name']}")
        if model.name not in [g for k in geos.values() for g in k.values()] or kind != "apc":
            save_model(model, "entity")
        path = RP / "textures" / "models" / "vehicles" / f"{kind}_{side}.png"
        path.parent.mkdir(parents=True, exist_ok=True)
        model.hd().save(path)
        # wrecks are soot and rust: half the resolution is plenty (the game maps UVs proportionally)
        hd = model.hd()
        burnt(hd.resize((hd.width // 2, hd.height // 2), Image.BOX), zlib.crc32(f"{kind}{side}".encode())).save(
            RP / "textures" / "models" / "vehicles" / f"wreck_{kind}_{side}.png")
        geos.setdefault(kind, {})[side] = f"geometry.{NS}.{model.name}"
    if variants[("apc", "nato")][0].geometry() != variants[("apc", "redfang")][0].geometry():
        raise AssertionError("the APC's two paints must share one geometry")

    for kind, spec in VEHICLES.items():
        LANG.append(f"item.spawn_egg.entity.{nid(kind)}.name=Spawn {spec['name']}")
        nato_spec = variants[(kind, "nato")][1]
        red_spec = variants[(kind, "redfang")][1]
        width = spec["collision"][0]
        comps = {
            "minecraft:type_family": {"family": ["frontline_vehicle", kind, "inanimate"]},
            "minecraft:health": {"value": spec["hp"], "max": spec["hp"]},
            "minecraft:collision_box": {"width": width, "height": spec["collision"][1]},
            "minecraft:movement": {"value": spec["speed"]},
            "minecraft:movement.basic": {},
            "minecraft:input_ground_controlled": {},
            "minecraft:rideable": rideable(nato_spec, spec["seats"]),
            "minecraft:variable_max_auto_step": {"base_value": 1.0625, "controlled_value": 1.0625,
                                                 "jump_prevented_value": 1.0625},
            "minecraft:physics": {},
            "minecraft:pushable": {"is_pushable": False, "is_pushable_by_piston": False},
            "minecraft:knockback_resistance": {"value": 1.0},
            "minecraft:persistent": {},
            "minecraft:nameable": {},
            "minecraft:breathable": {"total_supply": 15, "suffocate_time": 0, "breathes_water": True},
            # small arms barely scratch armour; rockets, cannon and heavy machine guns do the work
            "minecraft:damage_sensor": {"triggers": [
                {"cause": "fall", "deals_damage": False},
                {"cause": "suffocation", "deals_damage": False},
                {"cause": "projectile", "damage_multiplier": spec["resist"][0]},
                {"cause": "entity_attack", "damage_multiplier": spec["resist"][1]},
                {"cause": "fire", "damage_multiplier": spec["resist"][2]},
                {"cause": "fire_tick", "damage_multiplier": spec["resist"][2]},
            ]},
            "minecraft:is_hidden_when_invisible": {},
        }
        if kind == "tank":
            comps["minecraft:fire_immune"] = {}
        yaw_prop, pitch_prop = ("mg_yaw", "mg_pitch") if kind == "jeep" else ("turret", "pitch")
        description = {"identifier": nid(kind), "is_spawnable": True, "is_summonable": True, "is_experimental": False,
                       "properties": {
                           f"{NS}:team": {"type": "int", "range": [0, 1], "default": 0, "client_sync": True},
                           f"{NS}:{yaw_prop}": {"type": "float", "range": [-180.0, 180.0], "default": 0.0, "client_sync": True},
                           f"{NS}:{pitch_prop}": {"type": "float", "range": [-45.0, 30.0], "default": 0.0, "client_sync": True}}}
        # each side's model seats its crew in its own places
        groups = {f"{NS}:seats_nato": {"minecraft:rideable": rideable(nato_spec, spec["seats"])},
                  f"{NS}:seats_redfang": {"minecraft:rideable": rideable(red_spec, spec["seats"])}}
        # An AI crew drives on the nearest flag its side does not hold (the script works the guns).
        for side in SIDES:
            groups[f"{NS}:ai_crew_{side}"] = {
                "minecraft:navigation.walk": {"can_path_over_water": False, "avoid_water": True, "can_walk": True,
                                              "can_pass_doors": False, "can_open_doors": False, "avoid_damage_blocks": True},
                "minecraft:behavior.move_to_block": {
                    "priority": 3, "tick_interval": 40, "search_range": 64, "search_height": 10, "goal_radius": 7,
                    "stay_duration": 200, "speed_multiplier": 0.9, "start_chance": 1.0, "target_selection_method": "nearest",
                    "target_blocks": [nid("flag_neutral"), nid(f"flag_{other(side)}")]},
            }
        write(BP / "entities" / f"{kind}.json", {
            "format_version": "1.21.0",
            "minecraft:entity": {"description": description, "component_groups": groups, "components": comps,
                                 "events": {
                                     f"{NS}:paint_nato": {"set_property": {f"{NS}:team": 0},
                                                          "remove": {"component_groups": [f"{NS}:seats_redfang"]},
                                                          "add": {"component_groups": [f"{NS}:seats_nato"]}},
                                     f"{NS}:paint_redfang": {"set_property": {f"{NS}:team": 1},
                                                             "remove": {"component_groups": [f"{NS}:seats_nato"]},
                                                             "add": {"component_groups": [f"{NS}:seats_redfang"]}},
                                     **{f"{NS}:ai_crew_{side}": {"add": {"component_groups": [f"{NS}:ai_crew_{side}"]}}
                                        for side in SIDES},
                                     f"{NS}:ai_crew_off": {"remove": {"component_groups": [f"{NS}:ai_crew_{side}" for side in SIDES]}},
                                 }},
        })
        anims = {"wheels": f"animation.{NS}.{kind}.wheels", "gun": f"animation.{NS}.{kind}.gun"}
        write(RP / "entity" / f"{kind}.entity.json", {
            "format_version": "1.10.0",
            "minecraft:client_entity": {"description": {
                "identifier": nid(kind),
                "materials": {"default": "entity_alphatest"},
                "textures": {side: f"textures/models/vehicles/{kind}_{side}" for side in SIDES},
                "geometry": {side: geos[kind][side] for side in SIDES},
                "animations": anims,
                "scripts": {"animate": list(anims)},
                "render_controllers": [f"controller.render.{NS}.vehicle"],
                "spawn_egg": {"base_color": spec["egg"][0], "overlay_color": spec["egg"][1]},
            }},
        })
        SOUND_ENTITIES[nid(kind)] = {"volume": 1.0, "pitch": [0.9, 1.0],
                                     "events": {"hurt": "random.anvil_land", "death": "random.explode",
                                                "step": {"sound": f"{NS}.engine", "volume": 0.5, "pitch": 1.0}}}
        # wheels and road wheels turn with the distance driven (degrees a block for each radius), the front ones steer
        bones = sorted({bn.name for side in SIDES for bn in variants[(kind, side)][0].bones})
        radius = variants[(kind, "nato")][1]["wheel_radius"] / 16
        spin = f"query.modified_distance_moved * {round(360 / (2 * math.pi * radius), 1)}"
        steer = "math.clamp(query.target_y_rotation, -30, 30) * 0.5"
        steering = {"wheel_fl", "wheel_fr", "wheel_l0", "wheel_r0", "wheel_l1", "wheel_r1"}
        wheel_bones = {}
        for b in bones:
            if b.startswith("wheel_") or b.startswith("rw_"):
                wheel_bones[b] = {"rotation": [spin, steer if b in steering else 0, 0]}
        ANIMATIONS[f"animation.{NS}.{kind}.wheels"] = {"loop": True, "bones": wheel_bones}
        yaw_bone, pitch_bone = ("gun_yaw", "gun_pitch") if kind == "jeep" else ("turret", "barrel")
        ANIMATIONS[f"animation.{NS}.{kind}.gun"] = {"loop": True, "bones": {
            yaw_bone: {"rotation": [0, f"query.property('{NS}:{yaw_prop}')", 0]},
            pitch_bone: {"rotation": [f"query.property('{NS}:{pitch_prop}')", 0, 0]},
        }}
    RENDER_CONTROLLERS[f"controller.render.{NS}.vehicle"] = {
        "arrays": {"textures": {"Array.paint": ["Texture.nato", "Texture.redfang"]},
                   "geometries": {"Array.model": ["Geometry.nato", "Geometry.redfang"]}},
        "geometry": f"Array.model[query.property('{NS}:team')]",
        "materials": [{"*": "Material.default"}],
        "textures": [f"Array.paint[query.property('{NS}:team')]"],
    }
    wreck(geos)


# The wreck kinds, in the order of the frontline:kind property (vehicles.js WRECK).
WRECKS = [("jeep", "nato"), ("jeep", "redfang"), ("tank", "nato"), ("tank", "redfang"), ("apc", "nato"), ("apc", "redfang")]


def wreck(geos):
    """A destroyed vehicle's burnt-out hull: cover to hide behind, gone after a few minutes."""
    LANG.append(f"entity.{nid('wreck')}.name=Wreck")
    write(BP / "entities" / "wreck.json", {
        "format_version": "1.21.0",
        "minecraft:entity": {
            "description": {"identifier": nid("wreck"), "is_spawnable": False, "is_summonable": True, "is_experimental": False,
                            "properties": {
                                f"{NS}:kind": {"type": "int", "range": [0, len(WRECKS) - 1], "default": 0, "client_sync": True},
                                f"{NS}:turret": {"type": "float", "range": [-180.0, 180.0], "default": 0.0, "client_sync": True},
                                f"{NS}:pitch": {"type": "float", "range": [-45.0, 30.0], "default": 0.0, "client_sync": True}}},
            "component_groups": {f"{NS}:gone": {"minecraft:instant_despawn": {}}},
            "components": {
                "minecraft:type_family": {"family": ["frontline_wreck", "inanimate"]},
                "minecraft:health": {"value": 1000, "max": 1000},
                "minecraft:collision_box": {"width": 2.2, "height": 1.5},
                "minecraft:physics": {},
                "minecraft:pushable": {"is_pushable": False, "is_pushable_by_piston": False},
                "minecraft:knockback_resistance": {"value": 1.0},
                "minecraft:damage_sensor": {"triggers": [{"cause": "all", "deals_damage": False}]},
                "minecraft:fire_immune": {},
                "minecraft:timer": {"looping": False, "time": 360, "time_down_event": {"event": f"{NS}:despawn"}},
            },
            "events": {f"{NS}:despawn": {"add": {"component_groups": [f"{NS}:gone"]}}},
        },
    })
    keys = [f"{k}_{s}" for k, s in WRECKS]
    write(RP / "entity" / "wreck.entity.json", {
        "format_version": "1.10.0",
        "minecraft:client_entity": {"description": {
            "identifier": nid("wreck"),
            "materials": {"default": "entity_alphatest"},
            "textures": {k: f"textures/models/vehicles/wreck_{k}" for k in keys},
            "geometry": {f"{k}_{s}": geos[k][s] for k, s in WRECKS},
            "animations": {"pose": f"animation.{NS}.wreck.pose"},
            "scripts": {"animate": ["pose"]},
            "render_controllers": [f"controller.render.{NS}.wreck"],
        }},
    })
    ANIMATIONS[f"animation.{NS}.wreck.pose"] = {"loop": True, "bones": {
        b: {"rotation": rot} for b, rot in (
            ("turret", [0, f"query.property('{NS}:turret')", 0]), ("gun_yaw", [0, f"query.property('{NS}:turret')", 0]),
            ("barrel", [f"query.property('{NS}:pitch')", 0, 0]), ("gun_pitch", [f"query.property('{NS}:pitch')", 0, 0]))}}
    RENDER_CONTROLLERS[f"controller.render.{NS}.wreck"] = {
        "arrays": {"textures": {"Array.burnt": [f"Texture.{k}" for k in keys]},
                   "geometries": {"Array.hull": [f"Geometry.{k}" for k in keys]}},
        "geometry": f"Array.hull[query.property('{NS}:kind')]",
        "materials": [{"*": "Material.default"}],
        "textures": [f"Array.burnt[query.property('{NS}:kind')]"],
    }


# ====================================================================== the capture flag

def capture_flag():
    LANG.append(f"entity.{nid('capture_flag')}.name=Capture Point")
    models = {o: M.capture_flag(o) for o in M.FLAG_SKINS}
    for mo in models.values():
        mo.pack()
    first = models["flag_neutral"]
    for o, mo in models.items():
        assert same_layout(first, mo), o
        save_model(mo, "entity", f"flags/{o}")
    write(BP / "entities" / "capture_flag.json", {
        "format_version": "1.21.0",
        "minecraft:entity": {
            "description": {"identifier": nid("capture_flag"), "is_spawnable": False, "is_summonable": True,
                            "is_experimental": False, "properties": {
                                f"{NS}:owner": {"type": "int", "range": [0, 2], "default": 0, "client_sync": True},
                                f"{NS}:raise": {"type": "float", "range": [0.0, 1.0], "default": 0.0, "client_sync": True}}},
            "components": {
                "minecraft:type_family": {"family": ["frontline_flag", "inanimate"]},
                "minecraft:collision_box": {"width": 0.4, "height": 3.0},
                "minecraft:health": {"value": 1000, "max": 1000},
                "minecraft:damage_sensor": {"triggers": [{"cause": "all", "deals_damage": False}]},
                "minecraft:physics": {"has_gravity": False},
                "minecraft:pushable": {"is_pushable": False, "is_pushable_by_piston": False},
                "minecraft:knockback_resistance": {"value": 1.0},
                "minecraft:persistent": {},
                "minecraft:fire_immune": {},
                "minecraft:nameable": {"always_show": True, "allow_name_tag_renaming": False},
            },
        },
    })
    write(RP / "entity" / "capture_flag.entity.json", {
        "format_version": "1.10.0",
        "minecraft:client_entity": {"description": {
            "identifier": nid("capture_flag"),
            "materials": {"default": "entity_alphatest"},
            "textures": {o: f"textures/models/flags/{o}" for o in M.FLAG_SKINS},
            "geometry": {"default": f"geometry.{NS}.capture_flag"},
            "animations": {"wave": f"animation.{NS}.flag.wave", "raise": f"animation.{NS}.flag.raise"},
            "scripts": {"animate": ["wave", "raise"]},
            "render_controllers": [f"controller.render.{NS}.capture_flag"],
        }},
    })
    RENDER_CONTROLLERS[f"controller.render.{NS}.capture_flag"] = {
        "arrays": {"textures": {"Array.owner": [f"Texture.{o}" for o in M.FLAG_SKINS]}},
        "geometry": "Geometry.default", "materials": [{"*": "Material.default"}],
        "textures": [f"Array.owner[query.property('{NS}:owner')]"],
    }
    ANIMATIONS[f"animation.{NS}.flag.wave"] = {"loop": True, "bones": {
        f"cloth{i}": {"rotation": [0, f"math.sin(query.life_time * 220.0 - {i * 70}) * {6 + i * 5}", 0]} for i in range(4)}}
    ANIMATIONS[f"animation.{NS}.flag.raise"] = {"loop": True, "bones": {
        "cloth": {"position": [0, f"(query.property('{NS}:raise') - 1.0) * 22.0", 0]}}}


# ====================================================================== loot, recipes, particles

def entry(name, weight=1, lo=1, hi=1):
    e = {"type": "item", "name": name if ":" in name else nid(name), "weight": weight}
    if (lo, hi) != (1, 1):
        e["functions"] = [{"function": "set_count", "count": {"min": lo, "max": hi}}]
    return e


def loot_tables():
    # Soldiers drop their gear through the scripts (soldiers.js): the gun they carried, its ammunition, attachments.
    for name in SOLDIERS:
        write(BP / "loot_tables" / "entities" / f"{name}.json", {"pools": []})
    write(BP / "loot_tables" / "empty.json", {"pools": []})


def ingredient(name):
    if name.startswith("#"):
        return {"tag": name[1:]}
    return {"item": name if ":" in name else nid(name)}


def shaped(ident, pattern, key, result, count=1):
    write(BP / "recipes" / f"{ident}.json", {"format_version": "1.20.10", "minecraft:recipe_shaped": {
        "description": {"identifier": nid(ident)}, "tags": ["crafting_table"], "pattern": pattern,
        "key": {k: ingredient(v) for k, v in key.items()}, "unlock": {"context": "AlwaysUnlocked"},
        "result": {"item": nid(result), "count": count}}})


def shapeless(ident, ingredients, result, count=1):
    write(BP / "recipes" / f"{ident}.json", {"format_version": "1.20.10", "minecraft:recipe_shapeless": {
        "description": {"identifier": nid(ident)}, "tags": ["crafting_table"],
        "ingredients": [ingredient(i) for i in ingredients], "unlock": {"context": "AlwaysUnlocked"},
        "result": {"item": nid(result), "count": count}}})


_I, _N, _C, _R = "minecraft:iron_ingot", "minecraft:iron_nugget", "minecraft:copper_ingot", "minecraft:redstone"
_GL, _GP, _BS = "minecraft:glass", "minecraft:glass_pane", "minecraft:blackstone"
_SPY, _WOOL, _LEATHER = "minecraft:spyglass", "#minecraft:wool", "minecraft:leather"
ATTACHMENT_RECIPES = {  # id: (pattern, key, count)
    "reflex_sight": (["NGN"], {"N": _N, "G": _GP}, 1),
    "red_dot": (["NGN", " R "], {"N": _I, "G": _GP, "R": _R}, 1),
    "holo_sight": (["IGI", "NRN"], {"I": _I, "G": _GP, "N": _N, "R": _R}, 1),
    "holo_magnifier": (["IGI", "NRS"], {"I": _I, "G": _GP, "N": _N, "R": _R, "S": _SPY}, 1),
    "prism_2x": (["GIG", " R "], {"I": _I, "G": _GL, "R": _R}, 1),
    "combat_4x": (["IGS"], {"I": _I, "G": _GL, "S": _SPY}, 1),
    "variable_6x": (["IGS", " C "], {"I": _I, "G": _GL, "S": _SPY, "C": _C}, 1),
    "marksman_8x": (["ISS", " C "], {"I": _I, "S": _SPY, "C": _C}, 1),
    "sniper_12x": (["SSS", "ICI"], {"I": _I, "S": _SPY, "C": _C}, 1),
    "night_vision_4x": (["IGS", "ERE"], {"I": _I, "G": _GL, "S": _SPY, "R": _R, "E": "minecraft:emerald"}, 1),
    "pistol_suppressor": (["IWI"], {"I": _I, "W": _WOOL}, 1),
    "rifle_suppressor": (["IWI", "IWI"], {"I": _I, "W": _WOOL}, 1),
    "compensator": ([" N ", "NIN"], {"I": _I, "N": _N}, 1),
    "muzzle_brake": (["NIN", "NIN"], {"I": _I, "N": _N}, 1),
    "flash_hider": (["N N", " I "], {"I": _I, "N": _N}, 1),
    "full_choke": (["NIN"], {"I": _I, "N": _N}, 1),
    "cylinder_choke": (["NCN"], {"C": _C, "N": _N}, 1),
    "vertical_grip": (["I", "B", "B"], {"I": _I, "B": _BS}, 1),
    "angled_grip": (["IB", " B"], {"I": _I, "B": _BS}, 1),
    "stubby_grip": (["I", "B"], {"I": _I, "B": _BS}, 1),
    "handstop": (["IN"], {"I": _I, "N": _N}, 1),
    "bipod": (["NIN", "I I"], {"I": _I, "N": _N}, 1),
    "laser_sight": (["IRG"], {"I": _I, "R": _R, "G": _GP}, 1),
    "flashlight": (["ITG"], {"I": _I, "T": "minecraft:torch", "G": _GP}, 1),
    "laser_light": (["ITG", " R "], {"I": _I, "T": "minecraft:torch", "G": _GP, "R": _R}, 1),
    "heavy_stock": (["BBI", "B  "], {"I": _I, "B": _BS}, 1),
    "light_stock": (["NNI", "N  "], {"I": _I, "N": _N}, 1),
    "precision_stock": (["LBI", "B  "], {"I": _I, "B": _BS, "L": _LEATHER}, 1),
    "extended_mag": (["I", "I", "I"], {"I": _I}, 1),
    "drum_mag": (["III", "I I", "III"], {"I": _I}, 1),
    "quick_mag": (["I", "I", "L"], {"I": _I, "L": _LEATHER}, 1),
    "extended_tube": (["III"], {"I": _I}, 1),
    "big_box": (["III", "LIL"], {"I": _I, "L": _LEATHER}, 1),
}


def recipes():
    I, G, N, C, R = "minecraft:iron_ingot", "minecraft:gunpowder", "minecraft:iron_nugget", "minecraft:copper_ingot", "minecraft:redstone"
    P, W, B = "minecraft:blackstone", "#minecraft:planks", "minecraft:iron_block"
    shaped("glock17", ["II", " P"], {"I": I, "P": P}, "glock17")
    shaped("m1911", ["II", " W"], {"I": I, "W": W}, "m1911")
    shaped("mp5", ["III", " PI"], {"I": I, "P": P}, "mp5")
    shaped("ump45", ["III", "PPI"], {"I": I, "P": P}, "ump45")
    shaped("m4a1", ["III", "CPI", " C "], {"I": I, "P": P, "C": C}, "m4a1")
    shaped("ak47", ["III", "WPI", " C "], {"I": I, "P": P, "C": C, "W": W}, "ak47")
    shaped("m249", ["III", "BPI", "BC "], {"I": I, "P": P, "C": C, "B": B}, "m249")
    shaped("rem870", ["III", "WPI"], {"I": I, "P": P, "W": W}, "rem870")
    shaped("awm", ["GII", "IPI", " P "], {"I": I, "P": P, "G": "minecraft:spyglass"}, "awm")
    shaped("svd", ["GII", "IPI", " W "], {"I": I, "P": P, "G": "minecraft:spyglass", "W": W}, "svd")
    shaped("carl_gustaf", ["III", "TPT", "CCC"], {"I": I, "P": P, "T": "minecraft:tnt", "C": C}, "carl_gustaf")
    shaped("rpg7", ["III", "TPT", "WWW"], {"I": I, "P": P, "T": "minecraft:tnt", "W": W}, "rpg7")
    shaped("deagle", ["IIC", " P"], {"I": I, "P": P, "C": C}, "deagle")
    shaped("p90", ["PPP", "IPI"], {"I": I, "P": P}, "p90")
    shaped("scar_h", ["III", "CPC", " C "], {"I": I, "P": P, "C": C}, "scar_h")
    shaped("barrett", ["GII", "BPB", " P "], {"I": I, "P": P, "B": B, "G": "minecraft:spyglass"}, "barrett")
    shaped("pkm", ["III", "BPI", "WC "], {"I": I, "P": P, "C": C, "B": B, "W": W}, "pkm")
    shapeless("ammo_50ae", [G, G, C, N, N], "ammo_50ae", 7)
    shapeless("ammo_57", [G, C, C, N], "ammo_57", 50)
    shapeless("ammo_762x51", [G, G, C, C, I], "ammo_762x51", 20)
    shapeless("ammo_50bmg", [G, G, G, C, C, I], "ammo_50bmg", 5)
    shaped("ak74", ["III", "CPW", " C "], {"I": I, "P": P, "C": C, "W": W}, "ak74")
    shaped("hk416", ["III", "IPC", " C "], {"I": I, "P": P, "C": C}, "hk416")
    shaped("vector", ["III", "PPC"], {"I": I, "P": P, "C": C}, "vector")
    shaped("m24", ["GII", "IPI", " C "], {"I": I, "P": P, "C": C, "G": "minecraft:spyglass"}, "m24")
    shaped("saiga12", ["III", "WPW"], {"I": I, "P": P, "W": W}, "saiga12")
    shaped("m110", ["GII", "IPI", " C "], {"I": I, "P": P, "G": "minecraft:spyglass", "C": C}, "m110")
    shaped("fal", ["III", "WPW", " W "], {"I": I, "P": P, "W": W}, "fal")
    shaped("bizon", ["II ", "IPI", " C "], {"I": I, "P": P, "C": C}, "bizon")
    shaped("m32", ["III", "TPT", " C "], {"I": I, "P": P, "T": "minecraft:tnt", "C": C}, "m32")
    shapeless("ammo_545", [G, G, N, N], "ammo_545", 30)
    shapeless("ammo_9mm", [G, C, N], "ammo_9mm", 17)
    shapeless("ammo_45acp", [G, C, N, N], "ammo_45acp", 14)
    shapeless("ammo_556", [G, G, C, N], "ammo_556", 30)
    shapeless("ammo_762x39", [G, G, C, I], "ammo_762x39", 30)
    shapeless("ammo_762x54r", [G, G, C, C, N], "ammo_762x54r", 10)
    shapeless("ammo_338", [G, G, G, C, I], "ammo_338", 5)
    shapeless("ammo_12g", [G, "minecraft:paper", N, N], "ammo_12g", 8)
    shapeless("ammo_84mm", ["minecraft:tnt", I, G, C], "ammo_84mm", 1)
    shapeless("ammo_pg7v", ["minecraft:tnt", I, G], "ammo_pg7v", 1)
    shapeless("ammo_40mm", ["minecraft:tnt", I, "minecraft:copper_ingot"], "ammo_40mm", 2)
    for att_id, recipe in ATTACHMENT_RECIPES.items():
        pattern, key, count = recipe
        shaped(att_id, pattern, key, att_id, count)
    shaped("frag_grenade", [" N ", "NGN", " N "], {"N": I, "G": G}, "frag_grenade", 2)
    shaped("smoke_grenade", [" N ", "NCN", " N "], {"N": I, "C": "minecraft:coal"}, "smoke_grenade", 2)
    shaped("flashbang", [" N ", "NGN", " S "], {"N": I, "G": G, "S": "minecraft:glowstone_dust"}, "flashbang", 2)
    shapeless("c4", ["minecraft:tnt", "minecraft:slime_ball", "minecraft:paper"], "c4", 2)
    shaped("detonator", [" R ", "ICI"], {"R": R, "I": I, "C": C}, "detonator")
    shapeless("molotov", ["minecraft:glass_bottle", "minecraft:string", "minecraft:coal"], "molotov", 2)
    shapeless("ied", ["minecraft:tnt", "minecraft:gravel", "minecraft:redstone"], "ied", 2)
    shaped("combat_knife", ["I", "S"], {"I": I, "S": "minecraft:stick"}, "combat_knife")
    shapeless("medkit", ["minecraft:paper", "minecraft:string", "minecraft:glistering_melon_slice", "minecraft:red_dye"], "medkit", 2)
    shapeless("ammo_box", ["minecraft:chest", G, I], "ammo_box", 2)
    shaped("repair_tool", ["I ", "RI", " C"], {"I": I, "R": R, "C": C}, "repair_tool")
    shaped("binoculars", ["GIG"], {"G": "minecraft:glass_pane", "I": I}, "binoculars")
    shaped("field_radio", [" R", "IC", "II"], {"I": I, "R": R, "C": C}, "field_radio")
    shapeless("field_ration", ["minecraft:bread", "minecraft:cooked_beef", "minecraft:paper"], "field_ration", 2)
    shaped("sandbags", ["SSS", "SPS", "SSS"], {"S": "minecraft:sand", "P": "minecraft:paper"}, "sandbags", 4)
    shaped("barbed_wire", ["N N", " I ", "N N"], {"N": N, "I": I}, "barbed_wire", 3)
    shaped("ammo_crate", ["WGW", "WIW"], {"W": "#minecraft:planks", "G": G, "I": I}, "ammo_crate")
    shaped("spawn_beacon", [" R ", "ICI", "III"], {"I": I, "R": R, "C": "minecraft:compass"}, "spawn_beacon")
    shaped("jeep_kit", ["I I", "BCB", "O O"], {"I": I, "B": "minecraft:iron_block", "C": "minecraft:chest",
                                              "O": "minecraft:coal_block"}, "jeep_kit")
    shaped("tank_kit", ["BTB", "BRB", "OOO"], {"B": "minecraft:iron_block", "T": "minecraft:tnt",
                                              "R": "minecraft:redstone_block", "O": "minecraft:obsidian"}, "tank_kit")
    shaped("apc_kit", ["BRB", "BCB", "OOO"], {"B": "minecraft:iron_block", "R": "minecraft:redstone_block",
                                              "C": "minecraft:chest", "O": "minecraft:coal_block"}, "apc_kit")


def particle(name, comps, material="particles_alpha", texture="textures/particle/particles"):
    write(RP / "particles" / f"{name}.json", {"format_version": "1.10.0", "particle_effect": {
        "description": {"identifier": nid(name),
                        "basic_render_parameters": {"material": material, "texture": texture}},
        "components": comps}})


def dot(size, colour):
    return {"minecraft:particle_appearance_billboard": {
                "size": [size, size], "facing_camera_mode": "rotate_xyz",
                "uv": {"texture_width": 128, "texture_height": 128, "uv": [0, 0], "uv_size": [8, 8]}},
            "minecraft:particle_appearance_tinting": {"color": colour}}


def burst(count, speed, life, gravity, size, colour, radius=0.15):
    return {"minecraft:emitter_rate_instant": {"num_particles": count},
            "minecraft:emitter_lifetime_once": {"active_time": 0.1},
            "minecraft:emitter_shape_sphere": {"radius": radius, "direction": "outwards"},
            "minecraft:particle_lifetime_expression": {"max_lifetime": f"{life} + variable.particle_random_1 * {life / 2}"},
            "minecraft:particle_initial_speed": speed,
            "minecraft:particle_motion_dynamic": {"linear_acceleration": [0, -gravity, 0], "linear_drag_coefficient": 1.5},
            "minecraft:particle_motion_collision": {"collision_radius": 0.05, "coefficient_of_restitution": 0.1,
                                                    "collision_drag": 6},
            **dot(size, colour)}


def smoke(count, rise, life, size_from, size_to, colour, radius=0.3, speed=0.4):
    return {"minecraft:emitter_rate_instant": {"num_particles": count},
            "minecraft:emitter_lifetime_once": {"active_time": 0.1},
            "minecraft:emitter_shape_sphere": {"radius": radius, "direction": "outwards"},
            "minecraft:particle_lifetime_expression": {"max_lifetime": f"{life} + variable.particle_random_1 * {life / 3}"},
            "minecraft:particle_initial_speed": speed,
            "minecraft:particle_motion_dynamic": {"linear_acceleration": [0, rise, 0], "linear_drag_coefficient": 1.2},
            "minecraft:particle_appearance_billboard": {
                "size": [f"{size_from} + variable.particle_age / variable.particle_lifetime * {size_to - size_from}"] * 2,
                "facing_camera_mode": "rotate_xyz",
                "uv": {"texture_width": 128, "texture_height": 128,
                       "flipbook": {"base_UV": [56, 0], "size_UV": [8, 8], "step_UV": [-8, 0], "frames_per_second": 8,
                                    "max_frame": 8, "stretch_to_lifetime": True, "loop": False}}},
            "minecraft:particle_appearance_tinting": {"color": colour}}


def particles():
    particle("muzzle_flash", {"minecraft:emitter_rate_instant": {"num_particles": 3},
                              "minecraft:emitter_lifetime_once": {"active_time": 0.05},
                              "minecraft:emitter_shape_sphere": {"radius": 0.05, "direction": "outwards"},
                              "minecraft:particle_lifetime_expression": {"max_lifetime": 0.06},
                              "minecraft:particle_initial_speed": 0.5,
                              **dot(0.22, [1.0, 0.82, 0.4, 1.0])}, "particles_add")
    particle("tracer", {"minecraft:emitter_rate_instant": {"num_particles": 1},
                        "minecraft:emitter_lifetime_once": {"active_time": 0.05}, "minecraft:emitter_shape_point": {},
                        "minecraft:particle_lifetime_expression": {"max_lifetime": 0.07},
                        **dot(0.07, [1.0, 0.92, 0.6, 1.0])}, "particles_add")
    particle("gun_smoke", smoke(3, 0.7, 0.8, 0.1, 0.3, [0.8, 0.8, 0.8, 0.5]))
    particle("blood", burst(10, 2.5, 0.45, 14, 0.07, [0.55, 0.03, 0.03, 1.0]))
    particle("sparks", burst(9, 5.0, 0.25, 10, 0.05, [1.0, 0.78, 0.35, 1.0]), "particles_add")
    particle("impact_dust", burst(8, 2.0, 0.5, 6, 0.09, [0.55, 0.5, 0.42, 1.0]))
    particle("smoke_screen", smoke(10, 0.15, 9.0, 1.2, 3.4, [0.82, 0.82, 0.8, 0.92], radius=1.8, speed=1.2))
    particle("rocket_trail", smoke(2, 0.3, 1.0, 0.15, 0.6, [0.7, 0.7, 0.7, 0.7], radius=0.05, speed=0.1))
    particle("heal", burst(8, 1.0, 0.8, -1.5, 0.09, [0.4, 1.0, 0.45, 1.0], radius=0.5), "particles_add")
    particle("spot", {"minecraft:emitter_rate_instant": {"num_particles": 1},
                      "minecraft:emitter_lifetime_once": {"active_time": 0.05}, "minecraft:emitter_shape_point": {},
                      "minecraft:particle_lifetime_expression": {"max_lifetime": 1.05},
                      **dot(0.35, [1.0, 0.2, 0.15, 1.0])}, "particles_add")
    particle("capture_nato", burst(14, 1.5, 1.0, -2, 0.12, [0.3, 0.55, 1.0, 1.0], radius=1.0), "particles_add")
    particle("capture_redfang", burst(14, 1.5, 1.0, -2, 0.12, [1.0, 0.3, 0.25, 1.0], radius=1.0), "particles_add")
    particle("flash", {"minecraft:emitter_rate_instant": {"num_particles": 1},
                       "minecraft:emitter_lifetime_once": {"active_time": 0.05}, "minecraft:emitter_shape_point": {},
                       "minecraft:particle_lifetime_expression": {"max_lifetime": 0.25},
                       "minecraft:particle_appearance_billboard": {
                           "size": ["3.5 - variable.particle_age * 8", "3.5 - variable.particle_age * 8"],
                           "facing_camera_mode": "rotate_xyz",
                           "uv": {"texture_width": 128, "texture_height": 128, "uv": [0, 0], "uv_size": [8, 8]}},
                       "minecraft:particle_appearance_tinting": {"color": [1.0, 1.0, 0.95, 1.0]}}, "particles_add")
    # Spent casings: thrown out of the port (direction and speed from the script), spinning, falling, bouncing.
    for kind, size, colour in (("pistol", (0.035, 0.05), [0.86, 0.68, 0.25, 1.0]), ("brass", (0.035, 0.085), [0.88, 0.7, 0.27, 1.0]),
                               ("steel", (0.035, 0.08), [0.42, 0.44, 0.33, 1.0]), ("shell", (0.06, 0.12), [0.75, 0.13, 0.11, 1.0]),
                               ("big", (0.05, 0.14), [0.86, 0.66, 0.22, 1.0])):
        particle(f"casing_{kind}", {
            "minecraft:emitter_rate_instant": {"num_particles": 1},
            "minecraft:emitter_lifetime_once": {"active_time": 0.05},
            "minecraft:emitter_shape_point": {"direction": ["variable.eject.x", "variable.eject.y", "variable.eject.z"]},
            "minecraft:particle_lifetime_expression": {"max_lifetime": 1.6},
            "minecraft:particle_initial_speed": "variable.speed",
            "minecraft:particle_initial_spin": {"rotation": "variable.particle_random_1 * 360", "rotation_rate": 900},
            "minecraft:particle_motion_dynamic": {"linear_acceleration": [0, -16, 0], "linear_drag_coefficient": 0.4,
                                                  "rotation_drag_coefficient": 1.2},
            "minecraft:particle_motion_collision": {"collision_radius": 0.03, "coefficient_of_restitution": 0.35,
                                                    "collision_drag": 4},
            "minecraft:particle_appearance_billboard": {
                "size": list(size), "facing_camera_mode": "rotate_xyz",
                "uv": {"texture_width": 128, "texture_height": 128, "uv": [0, 0], "uv_size": [8, 8]}},
            "minecraft:particle_appearance_tinting": {"color": colour},
            "minecraft:particle_appearance_lighting": {},
        })
    particle("laser_dot", {"minecraft:emitter_rate_instant": {"num_particles": 1},
                           "minecraft:emitter_lifetime_once": {"active_time": 0.05}, "minecraft:emitter_shape_point": {},
                           "minecraft:particle_lifetime_expression": {"max_lifetime": 0.11},
                           **dot(0.09, [1.0, 0.08, 0.05, 1.0])}, "particles_add")
    particle("laser_beam", {"minecraft:emitter_rate_instant": {"num_particles": 1},
                            "minecraft:emitter_lifetime_once": {"active_time": 0.05}, "minecraft:emitter_shape_point": {},
                            "minecraft:particle_lifetime_expression": {"max_lifetime": 0.11},
                            **dot(0.025, [1.0, 0.1, 0.08, 0.7])}, "particles_add")
    particle("bullet_trail", {"minecraft:emitter_rate_instant": {"num_particles": 1},
                              "minecraft:emitter_lifetime_once": {"active_time": 0.05}, "minecraft:emitter_shape_point": {},
                              "minecraft:particle_lifetime_expression": {"max_lifetime": 0.12},
                              **dot(0.045, [1.0, 0.9, 0.55, 0.9])}, "particles_add")
    particle("wreck_fire", smoke(4, 1.5, 2.5, 0.4, 1.6, [0.25, 0.22, 0.2, 0.9], radius=0.8))
    # Stealth: the "?" of a suspicious soldier and the "!" of one that has spotted you (shown only to you).
    for name, u in (("alert_suspicious", 0), ("alert_spotted", 16)):
        particle(name, {"minecraft:emitter_rate_instant": {"num_particles": 1},
                        "minecraft:emitter_lifetime_once": {"active_time": 0.05}, "minecraft:emitter_shape_point": {},
                        "minecraft:particle_lifetime_expression": {"max_lifetime": 0.56},
                        "minecraft:particle_appearance_billboard": {
                            "size": [0.3, 0.3], "facing_camera_mode": "rotate_xyz",
                            "uv": {"texture_width": 32, "texture_height": 16, "uv": [u, 0], "uv_size": [16, 16]}}},
                 texture=f"textures/particle/{NS}_alerts")
    # Vehicles: exhaust, dust thrown up by the wheels and tracks, a damaged engine smoking and burning, the cannon.
    particle("exhaust", smoke(2, 0.6, 1.1, 0.1, 0.45, [0.22, 0.22, 0.22, 0.55], radius=0.05, speed=0.4))
    particle("dust", smoke(3, 0.25, 1.4, 0.3, 1.1, [0.62, 0.55, 0.42, 0.55], radius=0.4, speed=0.7))
    particle("damage_smoke", smoke(3, 1.4, 2.4, 0.3, 1.5, [0.1, 0.1, 0.1, 0.85], radius=0.3, speed=0.3))
    particle("damage_fire", {"minecraft:emitter_rate_instant": {"num_particles": 5},
                             "minecraft:emitter_lifetime_once": {"active_time": 0.1},
                             "minecraft:emitter_shape_sphere": {"radius": 0.4, "direction": "outwards"},
                             "minecraft:particle_lifetime_expression": {"max_lifetime": "0.35 + variable.particle_random_1 * 0.3"},
                             "minecraft:particle_initial_speed": 0.3,
                             "minecraft:particle_motion_dynamic": {"linear_acceleration": [0, 3.0, 0], "linear_drag_coefficient": 1.0},
                             "minecraft:particle_appearance_billboard": {
                                 "size": ["0.28 - variable.particle_age * 0.3", "0.28 - variable.particle_age * 0.3"],
                                 "facing_camera_mode": "rotate_xyz",
                                 "uv": {"texture_width": 128, "texture_height": 128, "uv": [0, 0], "uv_size": [8, 8]}},
                             "minecraft:particle_appearance_tinting": {"color": {
                                 "gradient": {"0.0": [1.0, 0.85, 0.35, 1.0], "0.6": [1.0, 0.45, 0.1, 1.0], "1.0": [0.5, 0.1, 0.05, 0.6]},
                                 "interpolant": "variable.particle_age / variable.particle_lifetime"}}}, "particles_add")
    particle("cannon_blast", smoke(16, 0.3, 1.8, 0.4, 2.4, [0.78, 0.74, 0.68, 0.8], radius=0.4, speed=3.5))
    particle("cannon_flash", {"minecraft:emitter_rate_instant": {"num_particles": 4},
                              "minecraft:emitter_lifetime_once": {"active_time": 0.05},
                              "minecraft:emitter_shape_sphere": {"radius": 0.2, "direction": "outwards"},
                              "minecraft:particle_lifetime_expression": {"max_lifetime": 0.1},
                              "minecraft:particle_initial_speed": 2.0,
                              **dot(1.1, [1.0, 0.78, 0.38, 1.0])}, "particles_add")


# ====================================================================== texts

def texts():
    lines = [f"pack.name={TITLE}", f"pack.description={DESCRIPTION}", "action.interact.mount=Get in"]
    body = "\n".join(lines + sorted(set(LANG))) + "\n"
    for pack in (BP, RP):
        (pack / "texts").mkdir(parents=True, exist_ok=True)
        (pack / "texts" / "en_US.lang").write_text(body, encoding="utf-8")
        write(pack / "texts" / "languages.json", ["en_US"])


GENERATED = [BP / d for d in ("entities", "items", "blocks", "recipes", "loot_tables", "spawn_rules", "texts")]
GENERATED += [RP / d for d in ("entity", "models", "animations", "animation_controllers", "render_controllers", "particles", "texts",
                               "attachables", "textures/models")]


def main():
    for folder in GENERATED:
        if folder.exists():
            shutil.rmtree(folder)
    manifests()
    player_entity()
    items()
    attachables()
    blocks()
    for name, spec in SOLDIERS.items():
        soldier(name, spec)
    soldier_animations()
    corpse()
    proj_models = M.projectile_models()
    projectiles(proj_models)
    save_model(proj_models["c4_charge"], "entity", "projectiles/c4_charge")
    c4_charge()
    save_model(proj_models["ied_charge"], "entity", "projectiles/ied_charge")
    ied_charge()
    vehicles()
    capture_flag()
    loot_tables()
    recipes()
    particles()
    write(RP / "animations" / f"{NS}.animation.json", {"format_version": "1.10.0", "animations": ANIMATIONS})
    write(RP / "animation_controllers" / f"{NS}.animation_controllers.json",
          {"format_version": "1.10.0", "animation_controllers": ANIMATION_CONTROLLERS})
    write(RP / "render_controllers" / f"{NS}.render_controllers.json",
          {"format_version": "1.8.0", "render_controllers": RENDER_CONTROLLERS})
    write(RP / "sounds.json", {"entity_sounds": {"entities": SOUND_ENTITIES}})
    texts()
    print(f"content: {len(ITEM_TEXTURES)} items, {len(SOLDIERS)} soldiers, {len(VEHICLES)} vehicles, "
          f"{len(PROJECTILES)} projectiles, {len(BLOCK_SOUNDS)} blocks")


if __name__ == "__main__":
    main()
