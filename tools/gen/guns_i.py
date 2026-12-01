"""M110 SASS (7.62x51mm, NATO's marksman rifle) and FN FAL (7.62x51mm, the Red Fang's battle rifle).

Both are built after the real guns in the kit's (f, u, s) frame (see kit.py), to the standard of guns_g.py and
guns_h.py: real relief for what stands proud (levers, pins, rails, sights), painted marks for engravings, and flat
boxes (no texture space) for the smallest bits."""
from __future__ import annotations

import math

from gunbase import *  # noqa: F401,F403
from gunbase import gun, knurl, mag_bones, mag_lips, qd_cup, roll_mark
from guns_a import engrave, side_rail
from guns_b import bore, cap_bevel, disc, edge, end_dot, lines, loop, on_seg, pins, slotted, soften
from guns_c import grain, hi, ribbed, scyl, stud, vcyl
from kit import LOW


# =========================================================================== helpers (this file)

def hexc(color):
    """A colour as '#rrggbb' (flat boxes share a palette keyed by these strings)."""
    if isinstance(color, str):
        return color
    return "#%02x%02x%02x" % tuple(color[:3])


def flat(g, f0, f1, u0, u1, s0, s1, color, **kw):
    """g.flat taking any colour form; nothing at LOW detail."""
    if LOW[0]:
        return None
    return g.flat(f0, f1, u0, u1, s0, s1, hexc(color), **kw)


def dot(g, f, u, s, side, color=None, d=1.0, proud=0.4, bone=None):
    """A pin end or screw head on a side surface at s as a flat box (no texture space); none at LOW detail."""
    if LOW[0]:
        return None
    col = color or shade(SILVER, 0.7)
    s0, s1 = (s - 1 + proud, s + proud) if side == "left" else (s - proud, s + 1 - proud)
    return g.flat(f - 0.5, f + 0.5, u - 0.5, u + 0.5, s0, s1, hexc(col), inflate=(d - 1) / 2, bone=bone)


def dots(g, f, u, half, color=None, d=1.0):
    """The same pin seen on both sides of a part `half` wide each way."""
    dot(g, f, u, half, "left", color, d)
    dot(g, f, u, -half, "right", color, d)


def even(c, color, seed=0, sides=("right", "left")):
    """Repaint the sides of a box in one even tone (no top-to-bottom light), so that several boxes of one moulded
    part read as one surface."""
    from kit import FACES
    for side in sides:
        face = getattr(c, FACES[side])
        face.fill(shade(color, 0.95))
        face.noise(2, seed + len(side))


def box_mag(g, f0, top, width, segs, color, length=12, overlap=0.6):
    """A box magazine of `length` along f made of segments turned to follow a gentle curve (curve_mag in guns_b
    with a longer body for the 7.62 magazines). Returns [(box, df, u_top, h, angle, pivot)] for on_seg."""
    s = width / 2
    out = []
    u = top
    for i, (df, h) in enumerate(segs):
        if i + 1 < len(segs):
            step = segs[i + 1][0] - df
        else:
            step = df - segs[i - 1][0] if i else 0
        ang = math.degrees(math.atan2(step, h))
        piv = (f0 + df + length / 2, u)
        c = g.box(f0 + df, f0 + df + length, u - h - overlap, u, -s, s, color, tilt=ang, pivot=piv)
        if i:
            soften(c, ("top",))
        out.append((c, df, u, h, ang, piv))
        u -= h
    return out


# =========================================================================== M110 SASS

def m110():
    """Knight's Armament M110 Semi-Automatic Sniper System: AR-10 pattern upper and lower (ejection port with its
    dust cover, brass deflector, forward assist, bolt release, magazine release, ambidextrous SAFE/FIRE selector,
    the charging handle at the rear of the upper), 20-inch free-floated heavy barrel under the long URX rail
    handguard (top rail the full length of the gun, side and bottom rail sections at the front), the KAC QDC flash
    suppressor that takes the suppressor, the 20-round 7.62 box magazine, A2 pistol grip, KAC folding back-up
    sights, and a PRS-style adjustable stock (cheek riser, length-of-pull spacers and wheel, rubber pad, monopod).
    Black receivers, flat dark earth furniture."""
    g = gun("m110", "rifle", "ar")
    B = 14.5               # bore line
    UP = BLACK
    LO = shade(BLACK, 0.92)
    MK = shade(LO, 1.6)    # roll marks
    FDE = TAN
    BBL = "#35383d"        # the heavy barrel's black nitride
    # ------------------------------------------------ lower receiver (the larger AR-10 forging)
    tower = g.box(-9, -6, 3, 13.5, -3.5, 3.5, LO)  # buffer tower behind the upper
    g.rod(-9, -6, B, 0, 3.4, LO)
    body = g.box(-6, 10, 3, 10.5, -4, 4, LO)  # fire-control housing
    g.box(-6, 10, 2.5, 3.5, -3.5, 3.5, shade(LO, 0.8), 2)
    well = g.box(10, 25, 1, 10.5, -4, 4, LO)  # the long 7.62 magazine well
    g.bevel(9.5, 25.5, -1.5, 1.5, -4.5, 4.5, LO, 0.75)  # its flared mouth
    g.box(24, 27, 6.5, 10.5, -2.5, 2.5, LO)  # front pivot lug
    g.box(10, 25, 10, 11, -4.25, 4.25, shade(LO, 1.1), 1, inflate=0.1)  # the lip under the upper
    for side in ("left", "right"):
        mark(well, side, 11, 24, 2, 2.5, shade(LO, 0.75))  # the magwell's moulded edge
    roll_mark(well, "left", 12, 23, 7.5, MK)  # KNIGHT'S ARMAMENT  M110
    roll_mark(well, "left", 12.5, 21, 5, MK)  # 7.62 MM  SASS
    mark(well, "left", 13.5, 20, 3.5, 4, shade(LO, 1.4))  # serial number
    mark(tower, "left", -8.5, -6.5, 4, 5, shade(LO, 0.7))
    engrave(body, "left", 3.5, 9.6, ["x", "x"], WHITE)  # SAFE
    engrave(body, "left", -4, 9.6, ["x", "x"], RED)  # FIRE (semi-automatic only)
    # trigger guard, match trigger
    g.box(1.5, 10.5, -1, 0, -1, 1, LO, 2)
    g.box(9.5, 10.5, -1, 3, -1, 1, LO, 2)
    g.box(0.5, 2.5, -1, 3, -1, 1, LO, 2, tilt=-18, pivot=(1.5, 3))
    dots(g, 10, 1.5, 1, d=0.8)
    g.box(4.5, 5.5, 1, 3, -0.5, 0.5, STEEL, 1)
    g.box(4.5, 5.5, -0.5, 1.5, -0.5, 0.5, STEEL, 1, tilt=22, pivot=(5, 1.5))
    # bolt release (left), magazine release with its fence (right)
    g.box(7.5, 9.5, 5.5, 10.5, 4, 5, LO, 2)
    paddle = g.box(7, 10, 4.5, 6.5, 4.4, 5.4, shade(LO, 1.15), 1)
    lines(paddle, "left", 7, 10, 4.5, 6.5, 2, shade(LO, 0.6), vertical=True)
    dot(g, 8.5, 9.3, 5, "left", d=0.8)
    disc(g, 11.8, 7.2, -5.2, -4.2, 1.1, shade(STEEL, 0.9))
    g.box(9.5, 14, 4.5, 5.5, -4.9, -3.9, LO, 2)
    g.box(13.5, 14.5, 4.5, 9, -4.9, -3.9, LO, 2)
    # ambidextrous selector at SAFE
    disc(g, -1, 7.8, 4, 5, 1.5, LO)
    g.box(-1, 3.5, 7.2, 8.4, 4.5, 5.5, shade(LO, 1.2), 1)
    g.box(2.5, 4, 6.8, 8.8, 4.8, 5.8, shade(LO, 1.2), 1)
    disc(g, -1, 7.8, -5, -4, 1.5, LO)
    g.box(-4, -1, 7.3, 8.3, -5.5, -4.5, shade(LO, 1.2), 1)
    # takedown and pivot pins, hammer and trigger pins
    for f, u in ((-3.5, 9.3), (25.5, 8.5)):
        disc(g, f, u, 3.9, 4.9, 1.0, shade(LO, 1.3))
        disc(g, f, u, -4.9, -3.9, 1.0, shade(LO, 1.3))
    for f, u in ((2, 6.6), (5, 6.2)):
        dots(g, f, u, 4)
    # A2 pistol grip with its finger nub (flat dark earth)
    g.pistol_grip(-6, 2, 3, 15, 6, FDE, angle=18)
    g.box(2, 3, -4.5, -1.5, -2.5, 2.5, FDE, 2, tilt=-18, pivot=(-2, 3))
    g.box(-7, -5, 1, 3, -2.5, 2.5, FDE, 2, tilt=-18, pivot=(-2, 3))  # tang against the lower
    # ------------------------------------------------ upper receiver (the port open, the carrier showing)
    core = g.box(-6, 27, 10.5, 18, -3.5, 3.5, UP)
    up_l = g.box(-6, 27, 11.5, 17, 3.5, 4.5, UP)
    g.box(-6, 5, 11.5, 17, -4.5, -3.5, UP)
    up_rf = g.box(16, 27, 11.5, 17, -4.5, -3.5, UP)
    g.box(5, 16, 11.5, 12.5, -4.5, -3.5, UP)  # the port's sill
    g.box(5, 16, 16, 17, -4.5, -3.5, UP)
    for sv in (3.5, -3.5):
        edge(g, -6, 27, 17, sv, UP)
    edge(g, -6, 27, 11.5, 3.5, UP, 0.85)
    mark(core, "right", 5, 16, 12.5, 16, DARK)  # the inside of the port
    roll_mark(up_l, "left", 17, 25, 14.5, shade(UP, 1.5))  # KAC and the caliber
    mark(up_l, "left", 24, 27, 11.5, 17, shade(UP, 0.8))
    mark(up_rf, "right", 22, 27, 12, 13, shade(UP, 0.8))
    g.box(-6, 27, 18, 19, -3.5, 3.5, UP, 2)  # rail riser
    HF0, HF1 = 27, 86
    rail = g.teeth_rail(-5.5, HF1, 19, -3, 3)  # one top rail from the rear of the upper to the end of the handguard
    for i, f in enumerate(range(-4, HF1 - 1, 3)):
        if i % 2 == 0:
            mark(rail[0], "left", f, f + 1, 19, 20, shade(WHITE, 0.8))  # the numbered T-marks
    # dust cover hanging open on its hinge rod
    g.rod(5, 16, 12, -4.7, 0.5, STEEL)
    dc = g.box(5, 16, 8, 12, -5.4, -4.4, UP, 2, roll=-12, pivot=(10.5, 12, -4.7))
    g.box(6, 15, 9.5, 10.5, -5.9, -4.9, shade(UP, 1.15), 1, roll=-12, pivot=(10.5, 12, -4.7))
    mark(dc, "right", 5, 6, 8.5, 10.5, DARK)
    # brass deflector behind the port
    g.box(2, 4, 12.5, 17.5, -5.5, -4.5, UP, 2)
    g.box(-1, 3.5, 12.5, 14.5, -5.5, -4.5, UP, 2, tilt=-38, pivot=(3.5, 14.5))
    # forward assist
    g.box(-6, 1, 13, 15.5, -5, -4, UP, 2)
    g.rod(-6, 1, 14.8, -4.8, 1.8, UP)
    g.rod(1, 2.5, 14.8, -4.8, 1.2, UP)
    g.rod(-8.5, -6, 14.8, -4.8, 1.4, STEEL)
    for c in g.rod(-9, -8.5, 14.8, -4.8, 1.6, shade(STEEL, 0.8)):
        ribbed(c, ("up", "right", "down"), 1, shade(STEEL, 0.6), start=0)
    # bolt carrier seen through the port (moves with the bolt)
    g.part("bolt", 10, 14)
    car = g.box(5.5, 15.5, 13, 15.5, -4.1, -3.1, STEEL, 2, bone="bolt")
    mark(car, "right", 12.5, 15.5, 13, 15.5, shade(STEEL, 1.25))  # the bolt head
    mark(car, "right", 13, 14, 13.5, 14.5, DARK)  # extractor
    mark(car, "right", 7, 10, 14, 15, shade(STEEL, 0.7))  # cam-pin slot
    # charging handle at the rear of the upper, under the rail; latch on the left
    g.part("charging_handle", -10, 18.5)
    g.use("charging_handle")
    g.box(-6, -4, 18, 19, -1.5, 1.5, UP, 2)
    g.box(-9, -6, 17.5, 19.5, -4, 4, UP, 2)
    edge(g, -9, -6, 18.2, 3.8, UP, 1.0)
    g.box(-9, -7, 17.5, 19.5, 4, 6, shade(UP, 1.15), 1)  # latch
    g.box(-9, -7, 17.5, 19.5, -6, -4, shade(UP, 1.15), 1)  # (ambidextrous)
    g.use("frame")
    # ------------------------------------------------ rifle-length buffer tube, end plate and castle nut
    for c in g.rod(-36, -12, B, 0, 2.8, UP):
        for f in (-33, -30.5, -28, -25.5, -23, -20.5, -18, -15.5):
            mark(c, "down", f, f + 1, 0, 0, DARK, c.ext[4], c.ext[5])
    g.box(-36, -13, 11.2, 12.2, -0.5, 0.5, UP, 1)  # the key rib under it
    for c in g.rod(-12.5, -10, B, 0, 3.3, UP):
        for side in ("right", "left", "up", "down"):
            mark(c, side, -11.5, -10.5, c.ext[2], c.ext[2] + 1, DARK)
    g.box(-10, -9, 9.5, 17.5, -4, 4, STEEL, 2)  # end plate with its QD socket
    qd_cup(g, -9.5, 11, 4, "left", STEEL)
    # ------------------------------------------------ URX rail handguard (free-floated)
    g.box(HF0, HF0 + 2, 8, 19, -5.5, 5.5, shade(UP, 0.8))  # the clamp round the barrel nut
    hg = g.bevel(HF0 + 2, HF1, 8, 19, -5, 5, UP, 2)
    for f in range(31, HF1 - 3, 4):  # the vent holes along the four chamfers
        for u, sv in ((18, 4), (9, 4)):
            g.flat(f, f + 1.5, u - 0.6, u + 0.6, sv - 0.4, sv + 0.6, DARK)
            g.flat(f, f + 1.5, u - 0.6, u + 0.6, -sv - 0.6, -sv + 0.4, DARK)
    for side in ("left", "right"):
        for f in range(31, 56, 6):  # the long cuts on the flanks behind the side rails
            mark(hg[0], side, f, f + 4, 12.5, 16.5, shade(UP, 0.55))
            mark(hg[0], side, f + 0.5, f + 3.5, 13, 16, DARK)
    roll_mark(hg[0], "left", 31, 41, 17.5, shade(UP, 1.5))  # KAC logo on the flank
    side_rail(g, 58, HF1 - 1, B, 5, "left")
    side_rail(g, 58, HF1 - 1, B, -5, "right")
    g.teeth_rail(40, HF1 - 1, 8, -3, 3, down=True)  # bottom rail section
    for side, sv in (("left", 5), ("right", -5)):  # the cross bolts clamping the rail to the barrel nut
        for u in (10.5, 17):
            dot(g, HF0 + 2.5, u, sv, side, SILVER, 1.0)
        for f in (60, 72, 83):
            dot(g, f, 11, sv, side, SILVER, 0.8)  # the rail sections' screws
    g.box(HF1, HF1 + 1, 8.5, 18.5, -4.5, 4.5, shade(UP, 0.85), 2)  # front end cap
    for sv, side in ((5, "left"), (-5, "right")):
        qd_cup(g, HF0 + 6, 9.8, sv, side)
        qd_cup(g, 55, 9.8, sv, side)
    g.rod(80, HF1 + 1.2, B, 0, 2.3, BBL)  # the barrel seen inside the front
    g.box(30, 34, 7, 8, -1.5, 1.5, UP, 1)  # rear sling stud under the handguard
    g.box(31.5, 32.5, 5.5, 7, -0.5, 0.5, STEEL, 1)
    # ------------------------------------------------ 20-inch heavy barrel
    for c in g.rod(HF1 + 1, 101, B, 0, 2.3, BBL):
        roll_mark(c, "left", HF1 + 2, HF1 + 9, B + 1, shade(SILVER, 0.55))  # 7.62 NATO 1/11.25
    g.rod(99.5, 101, B, 0, 2.0, shade(BBL, 1.2))  # the thread shoulder
    g.muzzle = (110.0, B)
    # ------------------------------------------------ 20-round 7.62 box magazine (def_mag)
    MF0, MTOP, MW, ML = 11, 2, 7, 12
    MG = "#2d2f34"
    segs = [(0, 7), (0.3, 5), (0.7, 4), (1.2, 4)]
    mag_bones(g, MF0 + 6, MTOP)
    body = box_mag(g, MF0, MTOP, MW, segs, MG, ML)
    for i, seg in enumerate(body):
        c, df, u, h, ang, piv = seg
        f = MF0 + df
        on_seg(g, seg, f - 0.4, f + 0.6, u - h - 0.6, u, -2.5, 2.5, shade(MG, 0.85), 1)  # rear spine
        on_seg(g, seg, f + ML - 0.6, f + ML + 0.4, u - h - 0.6, u, -3, 3, shade(MG, 0.95), 1)  # front edge
        for s0 in (MW / 2 - 0.5, -MW / 2 - 0.5):  # pressed stiffening ribs down each side
            on_seg(g, seg, f + 2, f + 3, u - h - 0.6, u, s0, s0 + 1, shade(MG, 1.18), 1)
            on_seg(g, seg, f + 9, f + 10, u - h - 0.6, u, s0, s0 + 1, shade(MG, 1.18), 1)
        if i == 1:
            for side in ("left", "right"):
                mark(c, side, f + 4, f + 8, u - 4, u - 1, shade(MG, 1.3))  # the stamped markings panel
                roll_mark(c, side, f + 4.5, f + 7.5, u - 3, shade(MG, 0.75))
    c, df, u, h, ang, piv = body[-1]
    f = MF0 + df
    on_seg(g, body[-1], f - 1, f + ML + 1, u - h - 2.4, u - h - 0.4, -MW / 2 - 0.5, MW / 2 + 0.5, shade(MG, 0.8), 2)
    on_seg(g, body[-1], f + 3, f + 9, u - h - 2.9, u - h - 1.9, -2, 2, shade(MG, 0.7), 1)  # base plate catch
    g.box(MF0 + 3, MF0 + 6, 0, 2, MW / 2 - 0.2, MW / 2 + 0.3, shade(MG, 0.9), 1)  # the catch window
    mag_lips(g, MF0 + 1.5, MF0 + 10.5, MTOP, MW, MG, round_len=9, r=1.3)
    g.mag_profile = dict(f0=MF0 + 1, top=MTOP, width=MW, segs=segs, color=MG, kind="dmr")
    # ------------------------------------------------ folding back-up iron sights, deployed (def_optic)
    g.use("frame")
    g.mount("optic", 10, 22, length=52)
    g.use("def_optic")
    # rear: KAC folding micro sight on the receiver rail, its aperture up
    g.box(-4, 1, 22, 23.5, -3.5, 3.5, UP, 2, inflate=0.1)
    g.box(-3.5, 0.5, 23.5, 25.5, -2.5, 2.5, UP, 2)
    for s0, s1 in ((1.6, 2.6), (-2.6, -1.6)):  # protective ears
        g.box(-3, 0, 25, 28.5, s0, s1, UP, 2, inflate=0.1)
    g.box(-2.5, 0, 25, 27, -1, 1, UP, 2)
    ap = g.box(-2.5, -0.5, 27, 28.5, -1, 1, UP, 1)
    end_dot(ap, DARK)
    disc(g, -1, 24.2, -3.9, -2.6, 1.0, UP)  # windage knob
    dot(g, -1.5, 22.8, 3.4, "left", SILVER)  # the clamp's cross bolt
    # front: on the end of the handguard rail, the post between its wings
    g.box(79, 85, 22, 23.5, -3.5, 3.5, UP, 2, inflate=0.1)
    g.box(80, 84, 23.5, 25.5, -2.5, 2.5, UP, 2)
    for s0, s1 in ((1.5, 2.5), (-2.5, -1.5)):
        g.box(80.5, 83.5, 25, 28.5, s0, s1, UP, 2, inflate=0.1)
    g.box(81.5, 82.5, 24, 27.7, -0.5, 0.5, DARK, 1)  # post
    dot(g, 82, 24.2, 2.6, "left", SILVER, 0.8)  # its hinge
    dot(g, 82, 24.2, -2.6, "right", SILVER, 0.8)
    dot(g, 81, 22.8, 3.4, "left", SILVER)
    # ------------------------------------------------ KAC QDC flash suppressor (def_muzzle)
    g.use("frame")
    g.mount("muzzle", 101, B, bore=2.3)
    g.use("def_muzzle")
    for c in g.rod(101, 103.5, B, 0, 2.9, UP):  # the ratchet collar the suppressor locks onto
        ribbed(c, ("up", "right", "left", "down"), 1, shade(UP, 1.45), start=0)
    g.rod(103.5, 104.5, B, 0, 2.6, UP)
    g.rod(104, 110, B, 0, 1.4, DARK, 0)  # the bore seen between the tines
    for ang in range(0, 360, 60):  # six open tines
        g.box(104.5, 110, B + 1.5, B + 2.6, -0.6, 0.6, UP, 1, roll=ang, pivot=(0, B, 0))
    g.use("frame")
    g.mount("underbarrel", 64, 5, length=40, default=False)
    g.mount("side", 71, B, 8, length=24, default=False)
    # ------------------------------------------------ PRS-style adjustable stock (def_stock)
    g.mount("stock", -34, B)
    g.use("def_stock")
    ST = FDE
    g.bevel(-14, -11, 10, 19, -4, 4, ST, 1)  # the front collar on the tube
    top = cap_bevel(g, -46, -14, 10.5, 18.5, -3.5, 3.5, ST, 1)  # the body round the tube
    lean = math.degrees(math.atan2(13.5, 32))
    slab = g.box(-46, -12, -3, 4, -3, 3, ST, inflate=0.25, tilt=lean, pivot=(-46, -3))  # the underside sloping to the toe
    rear = g.box(-46, -33, 4, 11, -3, 3, ST)  # the rear of the lower body over the slope
    for i, c in enumerate((slab, rear)):
        even(c, ST, 5 + i)
    for side in ("left", "right"):
        mark(top[0], side, -44, -16, 11, 11.5, shade(ST, 0.75))  # the parting line
        lines(rear, side, -44, -35, 5, 10, 2, shade(ST, 0.85))  # grip texture under the cheek
    # the cheek riser on its two posts, and its knob
    for f in (-40, -27):
        g.box(f - 1, f + 1, 18.5, 19.5, -1.2, 1.2, SILVER, 1)
    cheek = cap_bevel(g, -43, -20, 19.5, 23, -3.5, 3.5, ST, 1.2)
    for side in ("left", "right"):
        mark(cheek[0], side, -42, -22, 19.5, 20, shade(ST, 0.75))
    disc(g, -33.5, 15, 3.5, 5.5, 2.2, UP)  # cheek height knob (left)
    disc(g, -33.5, 15, 5.5, 6, 1.2, shade(UP, 1.3))
    # length-of-pull wheel, spacers, butt plate and rubber pad
    for c in g.rod(-48.5, -46, 10, 0, 3.3, UP):
        ribbed(c, ("up", "right", "left", "down"), 1, shade(UP, 1.5), start=0)
    for i, f in enumerate((-49.5, -48.5, -47.5)):
        g.box(f, f + 1, 0, 20, -3.5, 3.5, ST if i % 2 else shade(ST, 0.85), 2)  # spacers between the rails
    g.box(-50.5, -46, 19.5, 20.5, -1, 1, SILVER, 1)  # the two rails the pad rides on
    g.box(-50.5, -46, 1, 2, -1, 1, SILVER, 1)
    g.box(-51, -49.5, -3.5, 21.5, -3.5, 3.5, UP, 2, inflate=0.1)  # butt plate
    pad = g.bevel(-53, -51, -4, 22, -4, 4, RUBBER, 1)
    for c in pad[:2]:
        lines(c, "left", -53, -51, -3.5, 21.5, 1.5, shade(RUBBER, 1.6))
        lines(c, "right", -53, -51, -3.5, 21.5, 1.5, shade(RUBBER, 1.6))
    # monopod: the knurled knob and its foot, retracted under the rear of the stock
    g.box(-45, -37, -4, -3, -1.5, 1.5, UP, 2, tilt=lean, pivot=(-46, -3))  # its rail along the slope
    for c in vcyl(g, -41.5, 0, -5.5, -2, 1.9, UP):
        lines(c, "left", -43.5, -39.5, -5.5, -2, 1, shade(UP, 1.5), vertical=True)
    g.box(-43, -40, -6.5, -5.5, -1.5, 1.5, RUBBER, 1)
    qd_cup(g, -19, 12.5, 3.5, "left", UP)  # sling cups
    qd_cup(g, -19, 12.5, -3.5, "right", UP)
    qd_cup(g, -42, 1.5, 3.3, "left", UP)
    g.use("frame")
    return g


# =========================================================================== FN FAL

def fal():
    """FN FAL (metric pattern, 50.00 rifle): the long milled upper receiver with its lightening flats, the ejection
    port showing the bolt carrier, the folding charging handle running in its slot on the left, the folding
    carrying handle on the barrel, the sheet-steel top cover (here a railed one, the scope mount), the trigger frame
    with the takedown lever, the S/R/A selector, the bolt hold-open and the magazine release; the walnut fore-end
    with its cooling holes between steel ferrules, the gas block with the regulator sleeve, the gas plug and the
    winged front sight; the long slotted flash hider with the bayonet ring; the aperture rear sight; the checkered
    walnut pistol grip and the fixed walnut butt stock with its steel butt plate; the 20-round straight 7.62
    magazine; sling swivels."""
    g = gun("fal", "rifle", "ar")
    B = 14.0               # bore line
    RCV = BLUED
    HI = shade(RCV, 1.55)  # worn edges and pin heads
    W = WALNUT
    WL = WALNUT_L
    wood = []

    def wd(cs):
        wood.extend(cs if isinstance(cs, list) else [cs])
        return cs

    # ------------------------------------------------ trigger frame (lower receiver)
    tf = g.box(-17, 12, 3, 8, -3.5, 3.5, RCV)  # the trigger housing
    rearb = g.box(-17, -14, 3, 18, -3.5, 3.5, RCV)  # the frame's rear, where the stock and the recoil spring tube fit
    well = g.box(12, 27, 0, 8, -4, 4, RCV)  # magazine well
    g.box(11.5, 27.5, -1, 0.5, -4.5, 4.5, shade(RCV, 1.1), 2)  # its lip
    g.box(26, 28, 4, 8, -3, 3, RCV, 2)  # the front hinge lug (the action breaks open about it)
    disc(g, 27, 6, 3, 4, 1.3, HI)
    disc(g, 27, 6, -4, -3, 1.3, HI)
    for side in ("left", "right"):
        mark(well, side, 13, 26, 6.5, 7, shade(RCV, 0.7))
        mark(tf, side, -15, 10, 3.5, 4, shade(RCV, 0.75))
    roll_mark(well, "left", 14, 25, 4.5, HI)  # FABRIQUE NATIONALE HERSTAL
    roll_mark(well, "left", 15, 23, 2.5, HI)  # serial
    # S / R / A selector (left) and its markings
    engrave(tf, "left", -6.5, 7.5, ["x"], WHITE)  # S
    engrave(tf, "left", -4, 7.5, ["x"], WHITE)  # R
    engrave(tf, "left", -1.5, 7.5, ["x"], RED)  # A
    disc(g, -5, 5.5, 3.5, 4.5, 1.6, shade(RCV, 1.2))
    g.box(-8.5, -5, 5, 6, 4, 5, shade(RCV, 1.25), 1, tilt=-30, pivot=(-5, 5.5))  # its lever at S
    # the takedown (rear locking) lever at the back of the frame, left
    disc(g, -15.5, 9, 3.5, 4.5, 1.3, HI)
    g.box(-15.5, -9, 8.5, 9.5, 4, 5, shade(RCV, 1.2), 1, tilt=12, pivot=(-15.5, 9))
    g.box(-10, -8, 9.2, 10.5, 4.2, 5.2, shade(RCV, 1.2), 1)  # its thumb tab
    # bolt hold-open lever and its release button (left, behind the well)
    g.box(8.5, 11.5, 5, 6, 3.5, 4.5, shade(RCV, 1.2), 1, tilt=10, pivot=(8.5, 5.5))
    disc(g, 10.5, 3.8, 3.5, 4.3, 0.8, SILVER)
    # magazine release paddle behind the well
    g.box(10, 12, -1.5, 3, -2, 2, shade(RCV, 1.15), 1)
    lines(g.box(10.5, 12, -2.5, -1.5, -2.5, 2.5, shade(RCV, 1.15), 1), "left", 10.5, 12, -2.5, -1.5, 1, HI)
    # trigger guard and trigger
    g.box(0, 10, -1.5, -0.5, -1, 1, RCV, 2)
    g.box(9, 10, -1.5, 3, -1, 1, RCV, 2)
    g.box(-1, 1, -1.5, 3, -1, 1, RCV, 2, tilt=-20, pivot=(0, 3))
    g.box(4, 5, 1, 3, -0.5, 0.5, STEEL, 1)
    g.box(4, 5, -0.5, 1.5, -0.5, 0.5, STEEL, 1, tilt=22, pivot=(4.5, 1.5))
    dots(g, 9.5, 1, 1, d=0.8)
    for f, u in ((-11, 5.5), (2.5, 5.5), (6, 6.5)):  # hammer, trigger and sear pins
        dots(g, f, u, 3.5)
    # checkered walnut pistol grip
    grip = g.pistol_grip(-6.5, 1.5, 3, 14, 6, W, angle=14, stipple=False)
    for side in ("left", "right"):
        knurl(grip, side, -5.5, 0.5, -9, 1, shade(W, 0.7))
    g.box(-7.5, -5, 1.5, 3, -2.5, 2.5, RCV, 2, tilt=-14, pivot=(-3, 3))  # the grip's steel tang
    dot(g, -2.5, -4.5, 3, "left", HI, 1.2)  # the grip screw's escutcheon
    # ------------------------------------------------ milled upper receiver
    core = g.box(-14, 28, 8, 18, -3, 3, RCV)
    lw = g.box(-14, 28, 8, 18, 3, 4, RCV)
    g.box(-14, 6, 8, 18, -4, -3, RCV)
    rf = g.box(18, 28, 8, 18, -4, -3, RCV)
    g.box(6, 18, 8, 11, -4, -3, RCV)  # the port's sill
    g.box(6, 18, 16, 18, -4, -3, RCV)
    mark(core, "right", 6, 18, 11, 16, DARK)  # the inside of the port
    for s in (4, -4):
        edge(g, -14, 28, 18, s * 0.9, RCV, 1.25)
    for c, side in ((lw, "left"), (rf, "right")):  # the long machined lightening flats
        mark(c, side, c.ext[0] + 2, 26.5, 9, 10, shade(RCV, 0.72))
        mark(c, side, c.ext[0] + 2, 26.5, 10, 10.5, shade(RCV, 1.25))
    mark(lw, "left", 4, 28, 14, 15.5, DARK)  # the charging handle's slot
    mark(lw, "left", 4, 28, 15.5, 16, shade(RCV, 1.3))
    roll_mark(lw, "left", -11, 0, 12, HI)  # FN  CAL 7.62
    # front of the receiver: the barrel nut shoulder
    g.box(27.5, 29.5, 7.5, 18.5, -4.3, 4.3, RCV, 2)
    # ------------------------------------------------ top cover with its scope rail
    g.bevel(-14, 16, 18, 19.5, -3.5, 3.5, shade(RCV, 1.06), 0.6)
    tc = g.box(-14.5, -13.5, 17.5, 19.5, -2.5, 2.5, RCV, 2)  # the cover's turned-down rear lip
    g.box(-3, 15, 19.5, 20, -2.5, 2.5, RCV, 2)
    rail = g.teeth_rail(-3.5, 15.5, 19.5, -3, 3)
    for f in (-1.5, 13.5):
        dot(g, f, 20.5, 3, "left", HI, 0.8)
        dot(g, f, 20.5, -3, "right", HI, 0.8)
    # ------------------------------------------------ bolt carrier in the port, the charging handle on the left
    g.part("bolt", 12, 13.5)
    car = g.box(6.5, 17.5, 11.5, 15.5, -3.6, -2.6, STEEL, 2, bone="bolt")
    mark(car, "right", 14.5, 17.5, 11.5, 15.5, shade(STEEL, 1.3))  # the bolt's face end
    mark(car, "right", 15, 16.5, 14, 15, DARK)  # extractor
    mark(car, "right", 8, 13, 12, 13, shade(STEEL, 0.7))
    g.part("charging_handle", 25, 14.8, 6)
    g.use("charging_handle")
    g.box(22.5, 27.5, 14, 15.5, 3.5, 4.5, STEEL, 1)  # the slide in the slot
    g.box(24, 26.5, 14.2, 15.4, 4.5, 6.5, STEEL, 1)  # stem
    g.box(23, 27, 13, 16.5, 6.5, 7.5, STEEL, 1)  # the folding knob's hinge
    k = g.box(23.5, 26.5, 13.5, 16, 7.5, 10, shade(STEEL, 1.1), 1)  # the knob, unfolded
    lines(k, "left", 23.5, 26.5, 13.5, 16, 1, shade(STEEL, 0.75), vertical=True)
    g.use("frame")
    # ------------------------------------------------ carrying handle, folded back along the left of the receiver
    g.box(28.5, 32.5, 11, 17, 4, 5, RCV, 2)  # its pivot block on the barrel
    disc(g, 30.5, 14, 5, 6, 1.6, HI)
    g.box(18, 31, 12.5, 13.5, 5, 6, RCV, 1)  # the two arms
    g.box(18, 31, 9.5, 10.5, 5, 6, RCV, 1)
    hand = g.box(17, 19.5, 9, 14, 5, 6.5, POLY, 2)  # the grip
    lines(hand, "left", 17, 19.5, 9, 14, 1, shade(POLY, 1.4))
    # ------------------------------------------------ rear sight (def_optic): the aperture on its ears
    g.mount("optic", 6, 22.5, length=19)
    g.use("def_optic")
    g.box(-13, -6, 19.5, 21, -3, 3, RCV, 2)  # base on the cover
    for s0, s1 in ((2, 3), (-3, -2)):
        g.box(-12.5, -7, 21, 25.5, s0, s1, RCV, 2)  # protective ears
    g.box(-11, -9, 21, 24, -1, 1, GUNMETAL, 1)  # the slide
    ap = g.box(-10.5, -9.5, 24, 25.5, -1, 1, GUNMETAL, 1)  # the aperture
    end_dot(ap, DARK)
    for c in scyl(g, -8, 20.3, -4, -3, 0.8, HI):  # windage screws
        pass
    scyl(g, -8, 20.3, 3, 4, 0.8, HI)
    for f in (-12, -7.5):
        dot(g, f, 20.5, 3, "left", HI, 0.8)
    g.use("frame")
    # ------------------------------------------------ barrel
    g.rod(29, 98, B, 0, 2.0, RCV)
    g.rod(29, 33, B, 0, 2.6, RCV)  # the reinforce ahead of the receiver
    # ------------------------------------------------ walnut fore-end between its ferrules, the cooling holes
    g.box(32.5, 34, 7, 18, -4.5, 4.5, RCV, 2)  # rear ferrule
    for c in wd(cap_bevel(g, 34, 66, 7, 11, -4.5, 4.5, W, 1.5, top=False)):
        pass
    holes = [(37, 39.5), (42, 44.5), (47, 49.5), (52, 54.5), (57, 59.5), (62, 64.5)]
    wd(slotted(g, 34, 66, 11, 16, -4.5, 4.5, W, [(12.5, 14.5, holes)]))
    top = wd(cap_bevel(g, 34, 66, 16, 18, -4.5, 4.5, W, 1, top=True))
    g.box(34, 66, 17.5, 18.5, -1.5, 1.5, shade(RCV, 1.05), 2)  # the sheet-steel strip over the gas tube
    for c in wood:
        grain(c, W, int(c.ext[0] * 7 + c.ext[2] * 3))
    for c in top[:1]:
        mark(c, "left", 34, 66, 16, 16.5, shade(W, 0.7))  # the joint between the halves
        mark(c, "right", 34, 66, 16, 16.5, shade(W, 0.7))
    g.box(66, 67.5, 7, 18.5, -4.5, 4.5, RCV, 2)  # front ferrule
    dots(g, 33.2, 9, 4.5, HI)
    dots(g, 66.7, 9, 4.5, HI)
    # ------------------------------------------------ gas block, regulator sleeve, gas plug, front sight
    g.rod(67.5, 75, B, 0, 2.9, RCV)
    g.rod(67.5, 74, 18.5, 0, 2.1, RCV)  # the gas cylinder
    g.box(68, 74, B, 18.5, -2, 2, RCV, 2)
    for c in g.rod(67.5, 69.5, 18.5, 0, 2.5, shade(RCV, 1.15)):  # the regulator sleeve with its numbered ring
        ribbed(c, ("up", "right", "left"), 1, shade(RCV, 0.75), start=0)
    flat(g, 68.5, 69, 20.5, 21, -0.5, 0.5, WHITE)
    g.rod(74, 76, 18.5, 0, 1.6, shade(RCV, 1.2))  # the gas plug
    g.box(75, 76, 18, 21.5, -0.5, 0.5, shade(RCV, 1.2), 1)  # its lever (open: rifle)
    g.box(69, 74, 20.5, 22, -2, 2, RCV, 2)  # front sight base
    for s0, s1 in ((1.5, 2.5), (-2.5, -1.5)):
        g.box(69, 74, 22, 25.5, s0, s1, RCV, 2)  # the protective wings
    g.box(71, 72, 22, 24.8, -0.5, 0.5, DARK, 1, inflate=-0.1)  # post
    dots(g, 71.5, 21.2, 2, HI, 0.8)
    dots(g, 70.5, 16, 2, HI)
    g.box(70, 73, 10, 11, -1.5, 1.5, RCV, 1)  # front sling swivel under the block
    g.box(70, 71, 8, 10, -0.5, 0.5, STEEL, 1)
    g.box(72, 73, 8, 10, -0.5, 0.5, STEEL, 1)
    g.box(70, 73, 8, 9, -0.5, 0.5, STEEL, 1)
    g.muzzle = (109.0, B)
    # ------------------------------------------------ 20-round straight 7.62 steel magazine (def_mag)
    MF0, MTOP, MW, ML = 13, 1, 7, 12
    MG = "#3a3d43"
    segs = [(0, 6), (0.4, 5), (1.0, 5), (1.8, 4)]
    mag_bones(g, MF0 + 6, MTOP)
    body = box_mag(g, MF0, MTOP, MW, segs, MG, ML)
    for i, seg in enumerate(body):
        c, df, u, h, ang, piv = seg
        f = MF0 + df
        on_seg(g, seg, f - 0.4, f + 0.6, u - h - 0.6, u, -2.5, 2.5, shade(MG, 0.85), 1)  # rear spine
        on_seg(g, seg, f + ML - 0.6, f + ML + 0.4, u - h - 0.6, u, -3, 3, shade(MG, 0.95), 1)  # front edge
        for s0 in (MW / 2 - 0.5, -MW / 2 - 0.5):  # the pressed rib down each side
            on_seg(g, seg, f + 5.5, f + 6.5, u - h - 0.6, u, s0, s0 + 1, shade(MG, 1.18), 1)
        if i == 2:
            for side in ("left", "right"):
                roll_mark(c, side, f + 2, f + 9, u - 2, shade(MG, 1.35))
    c, df, u, h, ang, piv = body[-1]
    f = MF0 + df
    on_seg(g, body[-1], f - 0.5, f + ML + 0.5, u - h - 2, u - h - 0.4, -MW / 2 - 0.5, MW / 2 + 0.5, shade(MG, 0.8), 2)
    on_seg(g, body[0], MF0 + ML - 1, MF0 + ML + 1.5, MTOP - 1.5, MTOP + 1, -1.5, 1.5, MG, 1)  # front lug
    on_seg(g, body[0], MF0 + 3, MF0 + 6, MTOP - 3, MTOP - 1, -MW / 2 - 0.5, -MW / 2 + 0.5, shade(MG, 1.1), 1)  # catch
    mag_lips(g, MF0 + 1.5, MF0 + 10.5, MTOP, MW, MG, round_len=9, r=1.3)
    g.mag_profile = dict(f0=MF0 + 1, top=MTOP, width=MW, segs=segs, color=MG, kind="rifle")
    # ------------------------------------------------ slotted flash hider with the bayonet ring (def_muzzle)
    g.use("frame")
    g.mount("muzzle", 98, B, bore=2.0)
    g.use("def_muzzle")
    g.rod(98, 101, B, 0, 2.7, RCV)  # the collar
    g.box(98.5, 101.5, B - 4.5, B - 2, -1, 1, RCV, 1)  # bayonet lug under it
    for c in g.rod(98.5, 100.5, B, 0, 2.9, RCV):  # the bayonet ring
        pass
    g.rod(100.5, 108.5, B, 0, 1.4, DARK, 0)
    for ang in range(0, 360, 45):  # eight long tines
        g.box(101, 108.5, B + 1.6, B + 2.6, -0.6, 0.6, RCV, 1, roll=ang, pivot=(0, B, 0))
    g.rod(108, 109, B, 0, 2.7, RCV)  # the closed front ring
    bore(g, 109, B, 1.3)
    g.use("frame")
    g.mount("underbarrel", 50, 7, length=18, default=False)
    g.mount("side", 54, 12, 4.5, length=12, default=False)
    # ------------------------------------------------ fixed walnut butt stock (def_stock)
    g.mount("stock", -17, B)
    g.use("def_stock")
    stock = []
    lean = math.degrees(math.atan2(11, 42))
    stock += cap_bevel(g, -57, -17, 9, 17.5, -3.5, 3.5, W, 1.2)  # the comb
    stock.append(g.box(-57, -15, -6, 1, -3, 3, W, inflate=0.25, tilt=lean, pivot=(-57, -6)))  # the belly
    stock.append(g.box(-57, -27, 0, 10, -3, 3, W))  # the butt over the belly
    for i, c in enumerate(stock):
        grain(c, W, 61 + i * 5)
    for side in ("left", "right"):
        mark(stock[0], side, -54, -20, 15.5, 16, shade(W, 1.15))
    g.box(-18, -17, 5, 17, -3.5, 3.5, RCV, 2)  # the stock's front cap against the frame
    # steel butt plate with its serrations and the trap
    g.box(-60, -57, -7, 18, -3.5, 3.5, RCV, 2, inflate=0.2)
    for u in range(-6, 18, 2):
        g.box(-60.5, -60, u, u + 1, -3, 3, shade(RCV, 1.3), 1)
    g.box(-58, -56, 17, 18.5, -1.5, 1.5, RCV, 1)  # the plate's tangs over the wood
    g.box(-58, -55, -7, -5.5, -1.5, 1.5, RCV, 1, tilt=lean, pivot=(-57, -6))
    dot(g, -59, 12, 3.7, "left", HI)
    dot(g, -59, -2, 3.7, "left", HI)
    loop(g, -51, -47, 3.5, 6.5, 3.5, 4.5, STEEL)  # rear sling swivel (left)
    g.box(-51, -47, 3.5, 6.5, 3.2, 3.5, RCV, 1)
    g.use("frame")
    return g
