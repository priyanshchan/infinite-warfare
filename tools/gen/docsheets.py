#!/usr/bin/env python3
"""The README's weapon images: side views of every gun, guns held in first and third person, attachment loadouts
and animation frames.

Usage:  python3 tools/gen/docsheets.py
"""
from __future__ import annotations

from PIL import Image, ImageDraw

import attach
import gunsheet
import held as H
import viewer
from defs import GUNS, ROOT

OUT = ROOT / "docs" / "images"
NAMES = dict((g[0], g[1]) for g in GUNS)


def label(img, text, xy=(8, 6), fill=(235, 235, 235, 255)):
    ImageDraw.Draw(img).text(xy, text, fill=fill)
    return img


def held_views():
    """Third person (two angles) and first person of a few guns."""
    keys = ["m4a1", "ak47", "awm", "glock17"]
    rows = []
    for k in keys:
        g = H.build_gun(k, False)
        a = viewer.third_person(g.model, g.hold, g.hold)
        b = viewer.third_person(g.model, g.hold, g.hold, yaw=30)
        c = viewer.first_person(g.model, g.hold)
        row = Image.new("RGB", (360 * 2 + 480, 420), (30, 32, 40))
        row.paste(a, (0, 0))
        row.paste(b, (360, 0))
        row.paste(c, (720, 60))
        label(row, NAMES[k])
        rows.append(row)
    sheet = Image.new("RGB", (rows[0].width, sum(r.height for r in rows)))
    for i, r in enumerate(rows):
        sheet.paste(r, (0, i * r.height))
    sheet.save(OUT / "guns.png")


LOADOUTS = [
    ("m4a1", ["red_dot", "vertical_grip", "flash_hider"], "M4A1: red dot, vertical grip, flash hider"),
    ("m4a1", ["variable_6x", "rifle_suppressor", "bipod", "laser_light", "precision_stock"], "M4A1: 1-6x, suppressor, bipod, laser-light, precision stock"),
    ("m4a1", ["holo_magnifier", "compensator", "angled_grip", "drum_mag", "heavy_stock"], "M4A1: holo + magnifier, compensator, angled grip, drum, heavy stock"),
    ("ak47", ["combat_4x", "muzzle_brake", "stubby_grip", "extended_mag", "flashlight"], "AKM: 4x, brake, stubby grip, extended mag, flashlight"),
    ("awm", ["sniper_12x", "rifle_suppressor", "bipod"], "AWM: 12x scope, suppressor, bipod"),
    ("mp5", ["holo_sight", "pistol_suppressor", "laser_sight", "quick_mag"], "MP5A3: holo, suppressor, laser, quick-pull mag"),
    ("rem870", ["reflex_sight", "full_choke", "flashlight", "extended_tube"], "Remington 870: reflex, full choke, light, extended tube"),
    ("glock17", ["reflex_sight", "pistol_suppressor", "laser_light", "extended_mag"], "Glock 17: reflex, suppressor, laser-light, extended mag"),
    ("svd", ["night_vision_4x", "flash_hider"], "SVD: night-vision scope, flash hider"),
    ("m4a1", ["lpvo_8x", "heavy_suppressor", "ugl_40mm", "peq15", "recoil_pad_stock"], "M4A1: 1-8x LPVO, heavy can, 40mm UGL, PEQ-15"),
    ("ak74", ["kobra_sight", "pbs_suppressor", "ergo_grip", "folding_stock", "coupled_mags"], "AK-74M: Kobra, PBS-1, ergo grip, folding stock, coupled mags"),
    ("m110", ["pso_4x", "linear_comp", "grip_pod", "weapon_light_hl"], "M110 SASS: PSO-1, linear comp, Grip-Pod, light"),
    ("fal", ["combat_4x", "rifle_suppressor", "half_grip"], "FN FAL: 4x, suppressor, half grip"),
    ("bizon", ["micro_red_dot", "pbs_suppressor", "extended_mag"], "PP-19 Bizon: RMR, PBS-1, extended helical mag"),
    ("m32", ["red_dot", "weapon_light_hl"], "M32 MGL: red dot, light"),
    ("rem870", ["micro_red_dot", "duckbill_choke", "weapon_light_hl"], "Remington 870: RMR, duckbill choke, light"),
    ("glock17", ["micro_red_dot", "compact_suppressor", "weapon_light_hl"], "Glock 17: RMR, compact can, high-lumen light"),
    ("hk416", ["holo_sight", "linear_comp", "half_grip", "peq15", "folding_stock"], "HK416: holo, linear comp, half grip, PEQ-15"),
]


def loadouts():
    W, Hh = 560, 300
    cols = 3
    sheet = Image.new("RGBA", (W * cols, Hh * ((len(LOADOUTS) + cols - 1) // cols)), (150, 160, 172, 255))
    for i, (k, ids, text) in enumerate(LOADOUTS):
        g = attach.loadout(k, ids)
        img = gunsheet.side(g.model, W)
        img = img.crop((0, (img.height - Hh) // 2, W, (img.height - Hh) // 2 + Hh))
        sheet.alpha_composite(img, ((i % cols) * W, (i // cols) * Hh))
        label(sheet, text, ((i % cols) * W + 8, (i // cols) * Hh + 6), (20, 20, 20, 255))
    sheet.save(OUT / "attachments.png")


SCOPES = [("awm", None), ("m4a1", "combat_4x"), ("m4a1", "variable_6x"), ("m4a1", "marksman_8x"), ("m4a1", "lpvo_8x"),
          ("svd", None), ("m4a1", "night_vision_4x"), ("rpg7", None)]


def scope_views():
    """What the player sees through magnified optics (the gun and hands give way to the scope view)."""
    import viewmodel
    imgs = []
    for k, optic in SCOPES:
        g = H.build_gun(k)
        want = f"scope_{optic}" if optic else "scope_factory"
        for b in g.model.bones:
            if (b.name.startswith("scope_") and b.name != want) or b.name.startswith("a_"):
                b.cubes = []
        sight = viewmodel.optic_sight(g, optic) if optic else viewmodel.iron_sight(g)
        rot, pos = viewmodel.ads_delta(g, sight)
        hidden = ((0, 0, 0), (0, 0, 0), 0.0)
        extra = {"ads": (rot, pos, 1.0), "gun": hidden, "hand_r": hidden, "hand_l": hidden}
        img = viewer.first_person(g.model, g.hold, size=(480, 270), fov=60.0, extra=extra)
        name = attach.CATALOGUE[optic][0] if optic else f"{NAMES[k]} scope"
        imgs.append(label(img, name))
    cols = 2
    sheet = Image.new("RGB", (480 * cols, 270 * ((len(imgs) + cols - 1) // cols)))
    for i, im in enumerate(imgs):
        sheet.paste(im, ((i % cols) * 480, (i // cols) * 270))
    sheet.save(OUT / "scopes.png")


def animations():
    rows = [("m4a1", "reload", [0.3, 0.7, 1.4, 2.0]), ("awm", "fire", [0.05, 0.55, 0.75, 0.95]),
            ("rem870", "reload", [0.6, 1.2, 2.6, 3.2]), ("carl_gustaf", "reload", [0.3, 1.0, 1.9, 3.6])]
    imgs = []
    for k, action, times in rows:
        frames = viewer.frames(k, action, times)
        row = Image.new("RGB", (frames[0].width * len(frames), frames[0].height))
        for i, f in enumerate(frames):
            row.paste(f, (i * f.width, 0))
            label(row, f"{NAMES[k]} {action} {times[i]:.2f}s", (i * f.width + 8, 6))
        imgs.append(row)
    sheet = Image.new("RGB", (imgs[0].width, sum(i.height for i in imgs)))
    for j, r in enumerate(imgs):
        sheet.paste(r, (0, j * r.height))
    sheet.save(OUT / "animations.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    gunsheet.main(str(OUT / "gun_sides.png"), bare=True)
    held_views()
    loadouts()
    animations()
    scope_views()
    print("docsheets: gun_sides, guns, attachments, animations, scopes")


if __name__ == "__main__":
    main()
