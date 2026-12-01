"""Every item held in the hand as a 3D model (attachables): the twelve guns (guns.py) with their attachments
(attach.py), the knife, the grenades and the gear. The modelling kit is kit.py; its names are re-exported
here for the other generators.
"""
from __future__ import annotations

import math

from kit import *  # noqa: F401,F403  (Held, GRIP, SCALE, FP_SCALE, SKELETON, materials, mark, ribs, ...)
from kit import FACES, Held, mark, ribs, shade
from kit import BRASS, CHROME, DARK, OD, OD_D, RED, RUBBER, SILVER, STEEL, WHITE  # noqa: F401
import guns as G


# =========================================================================== close quarters

def combat_knife():
    g = Held("combat_knife", "blade")
    h = g.box(-14, 6, -3, 3, -2, 2, RUBBER)
    ribs(h, ("right", "left", "up", "down"), 2, shade(RUBBER, 1.6))
    g.box(-17, -14, -3.5, 3.5, -2.5, 2.5, STEEL)  # pommel
    g.box(6, 8, -6, 6, -2.5, 2.5, STEEL)  # guard
    blade = g.box(8, 34, -4, 4, -0.5, 0.5, SILVER, 1)
    for side in ("right", "left"):
        mark(blade, side, 8, 34, -4, -3, CHROME)  # edge
        mark(blade, side, 12, 30, 0, 1, shade(SILVER, 0.75))  # fuller
        for f in range(9, 18, 2):
            mark(blade, side, f, f + 1, 3, 4, DARK)  # spine serrations
    g.box(34, 38, -3, 3, -0.5, 0.5, SILVER, 1)
    g.box(38, 41, -2, 2, -0.5, 0.5, SILVER, 1)
    g.box(41, 43, -1, 1, -0.5, 0.5, CHROME, 0)
    return g


def _ovoid(g, f0, f1, r, color):
    """A body of revolution about the f axis: stacked rods following a rounded profile."""
    n = f1 - f0
    out = []
    for i in range(n):
        t = (i + 0.5) / n
        rr = r * math.sqrt(max(0.0, 1 - (2 * t - 1) ** 2)) ** 0.7
        out += g.rod(f0 + i, f0 + i + 1, 0, 0, max(1.0, rr), color, 2)
    return out


def frag_grenade():
    g = Held("frag_grenade", "grenade")
    for c in _ovoid(g, -10, 12, 8, OD):
        if c.ext[3] - c.ext[2] >= 6:
            for side in ("right", "left"):
                face = getattr(c, FACES[side])
                for x in range(0, face.w, 3):
                    face.vline(x, OD_D)  # segmented body
    g.rod(12, 15, 0, 0, 3, SILVER)  # fuse
    g.box(6, 18, 6, 7, -1.5, 1.5, SILVER, 1)  # spoon
    g.box(-2, 7, 7, 8, -1.5, 1.5, SILVER, 1, tilt=-8)
    g.box(14, 17, -6, -5, -3, 3, CHROME, 0)  # pin ring
    g.box(14, 17, -2, -1, -3, 3, CHROME, 0)
    g.box(14, 17, -6, -1, -3, -2, CHROME, 0)
    g.box(14, 17, -6, -1, 2, 3, CHROME, 0)
    return g


def smoke_grenade():
    g = Held("smoke_grenade", "grenade")
    for c in g.rod(-12, 12, 0, 0, 6, "#7d8288"):
        for side in ("right", "left", "up", "down"):
            mark(c, side, -2, 4, c.ext[2], c.ext[3], WHITE)
            mark(c, side, 8, 10, c.ext[2], c.ext[3], "#5a5e64")
    g.rod(12, 15, 0, 0, 3, SILVER)
    g.box(4, 18, 6, 7, -1.5, 1.5, SILVER, 1)
    g.box(14, 17, -6, -1, -3, -2, CHROME, 0)
    g.box(14, 17, -6, -1, 2, 3, CHROME, 0)
    g.box(14, 17, -6, -5, -3, 3, CHROME, 0)
    return g


def flashbang():
    """An M84 stun grenade: a perforated steel body, the fuze, spoon and pin."""
    g = Held("flashbang", "grenade")
    for c in g.rod(-11, 11, 0, 0, 5.5, "#4c5148"):
        for side in ("right", "left", "up", "down"):
            for f in (-7, -2, 3, 8):
                mark(c, side, f, f + 2, c.ext[2] + 1, c.ext[3] - 1, "#151617")  # the vent holes
    g.rod(-12, -11, 0, 0, 5.8, "#3a3e37")
    g.rod(11, 12, 0, 0, 5.8, "#3a3e37")
    g.rod(12, 15, 0, 0, 3, SILVER)  # fuze
    g.box(4, 17, 6, 7, -1.5, 1.5, SILVER, 1)  # spoon
    g.box(14, 17, -6, -5, -3, 3, CHROME, 0)  # pin ring
    g.box(14, 17, -6, -1, -3, -2, CHROME, 0)
    g.box(14, 17, -6, -1, 2, 3, CHROME, 0)
    return g


def molotov():
    """A bottle of fuel with a burning rag stuffed in its neck."""
    g = Held("molotov", "grenade")
    for c in g.rod(-12, 6, 0, 0, 5.5, "#6b8a3a"):  # green glass, a fuel line inside
        for side in ("right", "left", "up", "down"):
            mark(c, side, -10, 0, c.ext[2], c.ext[3], "#a07a30")
    g.rod(6, 10, 0, 0, 3.5, "#5a7a30")  # shoulder
    g.rod(10, 16, 0, 0, 2, "#5a7a30")  # neck
    g.box(14, 22, -2, 2, -2, 2, "#d8cfb0")  # the rag
    g.box(20, 24, -1.5, 1.5, -1.5, 1.5, "#ff9030", 0)  # the flame
    g.box(23, 26, -1, 1, -1, 1, "#ffd040", 0)
    return g


def ied():
    """A roadside bomb: a pipe charge half buried in rubble, wires and a pressure trigger."""
    g = Held("ied", "gear")
    for f0, u0, s0, col in ((-14, -6, -10, "#6e6a60"), (2, -6, -12, "#7a766a"), (-8, -6, 4, "#5e5a52"), (6, -6, 2, "#6a665c")):
        g.box(f0, f0 + 10, u0, u0 + 5, s0, s0 + 9, col)  # rubble and stones
    g.rod(-12, 12, -1, 0, 4, "#4a4e44")  # the pipe charge
    g.rod(12, 14, -1, 0, 4.6, "#3a3e36")
    g.rod(-14, -12, -1, 0, 4.6, "#3a3e36")
    g.box(-2, 4, 3, 5, -3, 3, "#2a2b2e")  # trigger plate
    g.rod(4, 16, 2, 5, 0.6, "#c8302c")  # wires
    g.rod(4, 18, 2, 6.5, 0.6, "#3a9a3a")
    g.box(-1, 1, 5, 6, -1, 1, "#e02020", 0)  # armed lamp
    return g


# =========================================================================== gear (carried, not aimed)

def c4():
    """An M112 block of C4 in its olive wrapper, a blasting cap and a receiver with its antenna and lamp."""
    g = Held("c4", "gear")
    block = g.box(-14, 14, -4, 4, -8, 8, "#5b6339")
    for side in ("up", "right", "left"):
        mark(block, side, -10, 10, -2, 2, "#d9cf8a", -5, 5) if side == "up" else mark(block, side, -10, 10, -1, 1, "#d9cf8a")
    g.box(-14, 14, 4, 5, -2, 2, "#3a3e2a")  # tape band
    g.box(-4, 8, 5, 9, -5, 5, "#2a2b2e")  # receiver
    g.box(5, 7, 9, 10, 2, 4, "#e02020", 0)  # armed lamp
    g.rod(-3, 10, 7, -6.5, 0.8, "#c8302c")  # wires
    g.rod(-3, 12, 6, -6.5, 0.8, "#3a9a3a")
    g.rod(7, 9, 9, -3, 0.7, SILVER)  # antenna base
    g.box(7.5, 8.5, 9, 22, -3.5, -2.5, DARK)  # antenna
    return g


def detonator():
    """A radio firing device: a grip with a safety cover over the red button, and an antenna."""
    g = Held("detonator", "pistol")
    body = g.box(-6, 6, -10, 12, -4, 4, "#34363b")
    mark(body, "left", -4, 4, 4, 8, "#7fd08a")  # little display
    g.box(-3, 3, 12, 14, -3, 3, "#c8302c")  # the button
    g.box(-4, 4, 14, 15, -3.5, 3.5, "#d6c23a", 1)  # its hinged safety cover, open
    g.box(3, 5, 0, 30, 2, 3, DARK)  # antenna
    g.box(-6, 6, -12, -10, -4.5, 4.5, RUBBER)
    return g




def medkit():
    g = Held("medkit", "gear")
    bag = g.box(-16, 24, -8, 20, -12, 12, "#b02a26")
    for face in (bag.right, bag.left, bag.front):
        cx, cy = face.w // 2, face.h // 2
        face.fill(WHITE, cx - 2, cy - 7, cx + 2, cy + 7)
        face.fill(WHITE, cx - 7, cy - 2, cx + 7, cy + 2)
        face.border("#7e1a17")
    g.box(-8, 16, 20, 23, -2, 2, DARK)  # handle
    g.box(-16, 24, 6, 8, -13, 13, "#2a2a2a", 1)  # zip
    return g


def ammo_box():
    g = Held("ammo_box", "gear")
    can = g.box(-20, 24, -12, 24, -12, 12, OD)
    for side in ("right", "left"):
        mark(can, side, -16, 20, 8, 12, "#d9cf8a")
        mark(can, side, -16, 8, 2, 5, "#d9cf8a")
    g.box(-20, 24, 24, 28, -13, 13, OD_D)  # lid
    g.box(-4, 8, 28, 31, -2, 2, DARK)  # handle
    g.box(20, 24, 12, 24, -14, 14, DARK)  # latch
    return g


def repair_tool():
    g = Held("repair_tool", "pistol")
    g.pistol_grip(-6, 2, 10, 14, 6, "#3a3a3e", angle=12)
    g.rod(-24, 24, 22, 0, 9, RED)
    g.rod(-26, -24, 22, 0, 8, SILVER)
    g.rod(24, 34, 22, 0, 4, BRASS)
    g.rod(34, 66, 22, 0, 2, SILVER)
    g.rod(64, 72, 22, 0, 3, DARK)
    g.box(-4, 4, 31, 35, -6, 6, BRASS, 1)
    g.muzzle = (72.0, 22.0)
    return g


def binoculars():
    g = Held("binoculars", "gear")
    for s in (-10, 10):
        g.rod(-8, 24, 14, s, 7, "#3b4030")
        g.lens(24, 9, 19, s - 5, s + 5)
        g.rod(-16, -8, 14, s, 5, RUBBER)
    g.box(0, 18, 11, 17, -4, 4, DARK)
    g.rod(6, 12, 19, 0, 2.5, SILVER)
    return g


def field_radio():
    g = Held("field_radio", "gear")
    body = g.box(-14, 30, -8, 8, -9, 9, "#3b4030")
    mark(body, "up", 14, 26, 0, 0, "#7fd08a", -6, 6)
    for f in range(-10, 10, 4):
        for s in range(-6, 6, 4):
            mark(body, "up", f, f + 2, 0, 0, DARK, s, s + 2)
    g.rod(30, 36, 4, -5, 2, DARK)  # knob
    g.rod(30, 80, 0, 5, 1.5, RUBBER)  # antenna
    g.box(-18, -14, -9, 9, -11, 11, DARK)
    return g




GUNS = list(G.GUNS)
GEAR = {
    "combat_knife": combat_knife, "frag_grenade": frag_grenade, "smoke_grenade": smoke_grenade, "medkit": medkit,
    "ammo_box": ammo_box, "repair_tool": repair_tool, "binoculars": binoculars, "field_radio": field_radio,
    "flashbang": flashbang, "c4": c4, "detonator": detonator, "molotov": molotov, "ied": ied,
}


def build_gun(key, with_attachments=True):
    """A gun model as held in game: with its attachments (hidden until fitted) and the first-person arms; or the
    bare gun (icons, soldiers, previews)."""
    g = G.GUNS[key]()
    if with_attachments:
        import attach
        import viewmodel
        attach.fit_all(g)
        viewmodel.add_hands(g)
        viewmodel.add_scope_views(g)
    return g.finish()


def build_all(bare=False):
    out = {key: build_gun(key, not bare) for key in GUNS}
    out.update({key: fn().finish() for key, fn in GEAR.items()})
    return out


ALL = {**G.GUNS, **GEAR}
