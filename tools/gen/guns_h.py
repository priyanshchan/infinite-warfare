"""M24 SWS (7.62x51mm, bolt action) and Saiga-12K (12 gauge, box magazine).

Both are built after the real guns in the kit's (f, u, s) frame (see kit.py), with the detail helpers of guns_b.py
and guns_c.py: real relief for what stands proud (levers, pins, ribs, turrets), painted marks for engravings."""
from __future__ import annotations

import math
import random

from gunbase import *  # noqa: F401,F403
from gunbase import gun, mag_bones, mag_lips, roll_mark, sling_swivel
from guns_b import cap_bevel, disc, lines, on_seg, pins, soften
from guns_c import cone, hi, pipe, ribbed, scyl, stud, vcyl

ANOD = "#2b2d31"      # black anodised aluminium


def speckle(c, seed, p=0.16, dark=0.8, light=1.14):
    """The spatter finish of a moulded fibreglass stock: random darker and lighter flecks over every face."""
    rnd = random.Random(seed)
    for face in c.faces:
        for x in range(face.w):
            for y in range(face.h):
                r = rnd.random()
                if r < p:
                    face.px(x, y, shade(face.get(x, y), dark if r < p * 0.65 else light))


def shell(g, f, u, s=0.0, length=10.5, r=1.5, hull=None, bone=None):
    """A 12-gauge shell lying along the barrel axis, its base at f: brass head with the rim, red hull, crimp."""
    hull = hull or "#b02a28"
    g.rod(f, f + 0.5, u, s, r + 0.15, shade(BRASS, 0.85), bone=bone)  # rim
    g.rod(f + 0.5, f + 2.5, u, s, r, BRASS, bone=bone)  # brass head
    g.rod(f + 2.5, f + length - 0.5, u, s, r, hull, bone=bone)
    g.rod(f + length - 0.5, f + length, u, s, r * 0.7, shade(hull, 0.8), bone=bone)  # the folded crimp


# =========================================================================== M24 SWS

def m24():
    """M24 Sniper Weapon System: Remington 700 long action (round receiver, ejection port showing the bolt, tang
    safety, bolt release) with a one-piece rail, the bolt with its shroud, cocking piece and swept handle with a
    ball knob; heavy 24-inch barrel free-floated in an OD-green H-S Precision fibreglass stock (beavertail
    fore-end, near-vertical pistol grip, adjustable butt plate with spacer posts and thumb wheel); hinged
    floorplate over the five-round magazine; Leupold Mark 4 10x40 on steel rings; Harris bipod on the front
    stud."""
    g = gun("m24", "rifle", "bolt")
    BU = 15.0              # bore line
    ACT = "#34373c"        # matte black action
    BBL = "#2e3034"
    BOLT = "#8d939a"       # the bolt body
    HAND = "#4d5157"       # blackened handle and knob
    HS = OD
    stock_parts = []

    def hs(cs):
        stock_parts.extend(cs if isinstance(cs, list) else [cs])
        return cs

    # ------------------------------------------------ stock round the action, fore-end, wrist and grip
    body = hs(cap_bevel(g, -8, 20, 4, 13.5, -4.5, 4.5, HS, 1.5, top=False))
    for side, s0 in (("right", -4.5), ("left", 4.5)):
        mark(body[0], side, -8, 20, 13, 13.5, shade(HS, 1.18))  # the inletting edge catches the light
    fore = hs(cap_bevel(g, 20, 57, 6, 11.5, -4.5, 4.5, HS, 1.5, top=False))
    for s0 in (-4.5, 2.5):
        wall = hs(g.box(20, 57, 11.5, 13.5, s0, s0 + 2, HS))
        mark(wall, "up", 20, 57, 0, 0, shade(HS, 1.2), s0, s0 + 2)
    g.box(20, 57, 11.5, 12.5, -2.5, 2.5, shade(HS, 0.5), 1)  # the channel floor under the floated barrel
    hs(g.bevel(56.5, 58.5, 6, 13, -4, 4, HS, 1))  # rounded fore-end tip
    hs(g.box(54, 58, 6, 7, -3.5, 3.5, HS, tilt=18, pivot=(54, 6)))  # its underside sweeping up
    for side in ("right", "left"):
        lines(fore[0], side, 24, 52, 8, 9, 3, shade(HS, 0.82), vertical=True)  # moulded grip panel
    hs(g.box(13, 30, 4, 7, -4, 4, HS, tilt=7, pivot=(13, 4)))  # the belly under the magazine tapering into the fore-end
    hs(g.bevel(-14.5, -7.5, 3.5, 12.5, -3.5, 3.5, HS, 1))  # wrist behind the action
    grip = g.pistol_grip(-12, -4, 5, 17, 6, HS, angle=13, stipple=True)
    speckle(grip, 11, 0.08)
    hs(g.box(-12.5, -4.5, 3, 6, -3, 3, HS, tilt=-13, pivot=(-8, 6)))  # the grip's root
    # front sling stud and the stud the bipod clamps to
    for f in (44, 51):
        g.box(f - 0.5, f + 0.5, 4.5, 5.5, -0.5, 0.5, SILVER, 1)
    if hi():
        sling_swivel(g, 44, 4.5)
    # ------------------------------------------------ bottom metal: trigger guard, trigger, bolt stop
    g.box(-9, 1, 3.5, 4.5, -2, 2, ACT, 2)  # guard plate inlet in the stock
    g.box(14, 16, 3.5, 4.5, -2, 2, ACT, 2)  # the front tang of the bottom metal
    g.box(-7.5, -6, -0.5, 4, -1, 1, ACT, 2, tilt=-12, pivot=(-6.75, 4))  # guard: rear
    g.box(-7, 1, -1.5, -0.5, -1, 1, ACT, 2)  # bottom
    g.box(0, 1, -1.5, 3.5, -1, 1, ACT, 2)  # front
    g.box(-2.5, -1.5, 1.5, 4, -0.5, 0.5, SILVER, 1)  # trigger shoe
    g.box(-2.6, -1.4, 0, 1.8, -0.5, 0.5, SILVER, 1, tilt=-25, pivot=(-2, 1.8))
    if hi():
        g.box(-0.5, 0.2, 2.8, 4, -0.5, 0.5, ACT, 1)  # bolt stop in front of the trigger
        g.box(-7.5, -6.5, 3.5, 4.2, -0.5, 0.5, shade(SILVER, 0.7), 1, inflate=0.1)  # rear action screw
        g.box(14.5, 15.5, 3.3, 4.2, -0.5, 0.5, shade(SILVER, 0.7), 1, inflate=0.1)  # front action screw
    # ------------------------------------------------ Remington 700 long action
    pipe(g, -8, -4, BU, 0, 2.6, 0.8, ACT, n=12, keep=lambda a: not 45 < a < 135)  # the handle's notch
    g.rod(-4, 0, BU, 0, 2.6, ACT)  # rear bridge
    port = pipe(g, 0, 11, BU, 0, 2.6, 0.8, ACT, n=12, keep=lambda a: not 15 < a < 105)
    ring = g.rod(11, 19, BU, 0, 2.6, ACT)  # front ring
    for c in ring:
        roll_mark(c, "left", 12, 18, 14, shade(SILVER, 0.6))  # "REMINGTON M24"
    g.box(19, 20, 9, 17.3, -2.8, 2.8, "#26282c", 2)  # recoil lug
    g.box(-14.5, -8, 11.6, 12.6, -1.5, 1.5, ACT, 2)  # tang
    g.box(-8.5, -7.5, 12, 18, -2.5, 2.5, ACT, 1)  # the receiver's rear face
    # two-position safety on the tang, right side
    g.box(-11.5, -9.5, 12, 13.2, -2.6, -1.5, ACT, 1)
    tab = g.box(-12, -10, 12.6, 14.2, -3.2, -2.2, STEEL, 1, tilt=10, pivot=(-11, 13))
    if hi():
        for y in range(0, tab.right.h, 2):
            tab.right.hline(y, shade(STEEL, 1.35))
        stud(g, 7, 12.6, -2.6, "right", shade(SILVER, 0.6))  # receiver pins
        stud(g, 7, 12.6, 2.6, "left", shade(SILVER, 0.6))
    # one-piece picatinny base
    g.box(-8, 19, 17.5, 18.5, -2, 2, ANOD, 2)
    g.teeth_rail(-7.5, 18.5, 18.5, -2.5, 2.5, ANOD)
    if hi():
        for f in (-6, -2, 12, 16):
            stud(g, f, 17.9, 2, "left", shade(SILVER, 0.55))
            stud(g, f, 17.9, -2, "right", shade(SILVER, 0.55))
    # ------------------------------------------------ heavy barrel: shank, taper in steps, crown (def_muzzle)
    g.rod(20, 31, BU, 0, 2.4, BBL)
    for c in g.rod(31, 52, BU, 0, 2.2, BBL):
        roll_mark(c, "left", 32, 42, 14.5, shade(SILVER, 0.55))  # "7.62 MM M24 SWS"
    g.rod(52, 76, BU, 0, 2.05, BBL)
    g.rod(75.8, 97.1, BU, 0, 1.9, BBL)
    g.muzzle = (99.0, BU)
    # ------------------------------------------------ bolt: body, shroud and cocking piece, swept handle and knob
    g.part("bolt", -5, BU, 0)
    g.use("bolt")
    for c in g.rod(-11, 11, BU, 0, 1.9, BOLT):
        ribs(c, ("right", "left", "up", "down"), 3, shade(BOLT, 0.82))  # the jewelled body
    g.box(8, 11, 15.5, 16.5, -2.2, -1.2, shade(BOLT, 0.7), 1)  # extractor
    g.rod(-7, -4.2, BU, 0, 2.2, HAND)  # the handle's root
    g.rod(-12.5, -8, BU, 0, 2.3, ACT)  # shroud
    g.rod(-13.5, -12.5, BU, 0, 1.6, ACT)
    g.box(-14.5, -11.5, 12.4, 13.4, -0.6, 0.6, STEEL, 1)  # cocking piece
    if hi():
        g.box(-14.7, -14, 12.6, 13.2, -0.4, 0.4, RED, 0)  # cocked: the red band shows
    a1, a2 = 25.0, 40.0
    g.box(-5.75, -4.25, 13.8, 14.8, -6.5, -2, HAND, 1, inflate=0.15, roll=a1, pivot=(-5, 14.3, -2))
    e1 = (14.3 - 4.5 * math.sin(math.radians(a1)), -2 - 4.5 * math.cos(math.radians(a1)))
    g.box(-7, -5.5, e1[0] - 0.5, e1[0] + 0.5, e1[1] - 3.8, e1[1] + 0.3, HAND, 1, inflate=0.15, roll=a2,
          pivot=(-6.25, e1[0], e1[1] + 0.3))
    K = (-7.3, e1[0] - 3.8 * math.sin(math.radians(a2)) - 0.3, e1[1] + 0.3 - 3.8 * math.cos(math.radians(a2)) - 0.6)
    g.knob = K
    g.rod(K[0] - 1.6, K[0] + 1.6, K[1], K[2], 1.6, HAND)  # the ball knob: three crossed rounds
    if hi():
        scyl(g, K[0], K[1], K[2] - 1.6, K[2] + 1.6, 1.5, HAND)
        vcyl(g, K[0], K[2], K[1] - 1.6, K[1] + 1.6, 1.5, HAND)
    g.use("frame")
    # ------------------------------------------------ five-round magazine under the hinged floorplate (def_mag)
    mag_bones(g, 7, 9)
    MG = "#2a2b2e"
    g.box(2, 12, 4, 9, -3, 3, MG)  # the sheet-steel magazine box
    fp = g.box(1.5, 13.5, 3, 4, -2, 2, ACT, 2)  # floorplate
    if hi():
        mark(fp, "down", 3, 12, 0, 0, shade(ACT, 1.3), -0.5, 0.5)
        g.box(13, 14.5, 3.2, 4, -2.4, 2.4, shade(ACT, 1.2), 1)  # its hinge knuckle
        g.box(2.5, 11.5, 8.5, 9, -2, 2, shade(STEEL, 1.1), 1)  # follower
        mag_lips(g, 2, 12, 9, 6, MG, round_len=9, r=1.1)
    g.mag_profile = dict(f0=2, top=9, width=6, segs=[(0, 5)], color=MG, kind="sniper")
    # ------------------------------------------------ Leupold Mark 4 10x40 on two rings (def_optic)
    g.mount("optic", 5, 21.5, length=26)
    g.use("def_optic")
    SC = "#2a2c30"
    CU = 25.5
    for f0 in (-5, 10):
        g.box(f0, f0 + 3.5, 21.5, 23.5, -2.8, 2.8, ANOD, 2)  # ring base on the rail
        g.box(f0 + 0.75, f0 + 2.75, 21.7, 23.3, 2.8, 3.8, ANOD, 1)  # cross-bolt nut (left)
        stud(g, f0 + 1.75, 22.5, -2.8, "right", shade(SILVER, 0.6), d=1.2)
        g.rod(f0 + 0.5, f0 + 3, CU, 0, 3.0, ANOD)  # ring
        if hi():
            g.box(f0 + 0.5, f0 + 3, CU - 0.5, CU + 0.5, -3.5, 3.5, shade(ANOD, 1.25), 1, inflate=-0.1)  # cap split
            for f in (f0 + 1, f0 + 2.5):
                stud(g, f, CU + 1.2, 3.1, "left", shade(SILVER, 0.6), d=0.8)
                stud(g, f, CU + 1.2, -3.1, "right", shade(SILVER, 0.6), d=0.8)
    for c in g.rod(-9, 17, CU, 0, 2.4, SC):  # main tube
        roll_mark(c, "left", -7, 0, CU - 0.5, shade(SILVER, 0.6))  # "LEUPOLD"
    g.bevel(0, 6, 22.5, 28.5, -3, 3, SC, 1)  # turret saddle
    el = vcyl(g, 3, 0, 28, 31, 2.2, SC)  # big M3 elevation turret with its range dial
    for face in (el[0].right, el[0].left):
        for y in range(1, face.h - 1, 2):
            face.px(face.w - 1, y, shade(WHITE, 0.8))  # the click scale
    vcyl(g, 3, 0, 28.3, 29.3, 2.5, shade(SC, 1.3))  # its knurled skirt
    vcyl(g, 3, 0, 31, 31.8, 1.7, shade(SC, 0.8))
    wind = scyl(g, 3, CU, -6.2, -2.9, 2.0, SC)  # windage
    for c in wind:
        c.right.fill(shade(SC, 1.15))
        for x in range(0, c.right.w, 2):
            c.right.px(x, 0, WHITE)
    scyl(g, 3, CU, -7, -6.2, 1.6, shade(SC, 0.8))
    scyl(g, 3, CU, 2.9, 4.2, 1.6, SC)  # the left cap
    cone(g, 17, 20, CU, 0, 2.4, 3.4, 1, SC, n=12)  # objective bell
    pipe(g, 20, 26, CU, 0, 3.4, 1, SC, n=12)
    g.lens(25, CU - 2.4, CU + 2.4, -2.4, 2.4)
    cone(g, -12, -9, CU, 0, 3.0, 2.4, 1, SC, n=12)  # eyepiece
    g.rod(-18, -12, CU, 0, 3.0, SC)
    for c in g.rod(-15, -13, CU, 0, 3.15, SC):  # fast-focus ring
        ribbed(c, ("up", "right", "left"), 2, shade(SC, 1.4), start=0)
    g.rod(-18.5, -18, CU, 0, 2.7, shade(SC, 0.8))
    g.lens(-18.8, CU - 2, CU + 2, -2, 2, "#7fd0f5")
    # ------------------------------------------------ crowned muzzle (def_muzzle)
    g.mount("muzzle", 97, BU, bore=1.9)
    g.use("def_muzzle")
    g.rod(96.9, 99.1, BU, 0, 1.9, shade(BBL, 1.15))
    g.box(98.5, 99.1, BU - 1, BU + 1, -1, 1, DARK, 0)  # the recessed crown and bore
    # ------------------------------------------------ Harris bipod, legs folded forward (def_underbarrel)
    g.mount("underbarrel", 51, 5.5)
    g.use("def_underbarrel")
    g.box(49, 53, 3.5, 5, -1.5, 1.5, ANOD, 2)  # the clamp on the stud
    g.box(53, 54.5, 3.7, 4.7, -0.6, 0.6, SILVER, 1)  # its screw
    g.box(48, 54, 2, 3.5, -4.5, 4.5, ANOD, 2)  # the spring housing across
    for s in (-3.6, 3.6):
        side = "left" if s > 0 else "right"
        plate = g.box(48, 54, 0.8, 3.8, s + (0.4 if s > 0 else -1.4), s + (1.4 if s > 0 else -0.4), ANOD, 2)
        stud(g, 52, 2, s + (1.4 if s > 0 else -1.4), side, shade(SILVER, 0.7))  # leg pivot
        g.rod(51, 70, 2, s, 0.9, ANOD)  # leg
        ext = g.rod(70, 79, 2, s, 0.6, shade(SILVER, 0.85))  # extension with its notches
        if hi():
            for c in ext:
                ribbed(c, ("up", "right", "left"), 2, shade(SILVER, 0.55), start=0)
            for c in g.rod(53, 59, 3.4, s * 0.6, 0.45, SILVER):  # the leg spring
                ribbed(c, ("up", "right", "left"), 1, shade(SILVER, 0.6), start=0)
        g.box(68.5, 70.5, 1, 3, s - 1.1, s + 1.1, ANOD, 1)  # leg lock
        g.box(79, 81, 1, 3, s - 1.2, s + 1.2, RUBBER, 1)  # foot
    g.box(50.5, 51.5, 0.5, 2, -0.5, 0.5, STEEL, 1)  # its own sling stud
    g.mount("side", 38, 9.5, 4.5, length=10, default=False)
    # ------------------------------------------------ butt stock with the adjustable butt plate (def_stock)
    g.mount("stock", -13, 8)
    g.use("def_stock")
    comb = hs(cap_bevel(g, -42.5, -12.5, 5, 12, -3.5, 3.5, HS, 1))
    lean = math.degrees(math.atan2(7, 29.5))
    low = hs(g.box(-42.5, -12.5, -5, 5, -3, 3, HS, tilt=lean, pivot=(-42.5, -5)))
    soften(low, ("top",))
    for c in comb[:2]:
        for side in ("right", "left"):
            mark(c, side, -40, -16, 6, 6.5, shade(HS, 0.85))  # parting line of the mould
    g.box(-43.5, -42.5, -5.5, 12.5, -3.5, 3.5, ANOD, 2)  # the stock's end plate
    for u in (10, -1.5):
        g.rod(-45.5, -43.5, u, 0, 0.7, SILVER)  # spacer posts
    wheel = g.rod(-45.3, -43.7, 4.2, 0, 2.2, ANOD)  # length-of-pull thumb wheel
    for c in wheel:
        ribbed(c, ("up", "right", "left", "down"), 1, shade(ANOD, 1.5), start=0)
    g.box(-46.5, -45.5, -6, 13, -4, 4, ANOD, 2)  # pad plate
    pad = g.bevel(-48.5, -46.5, -6.5, 13.5, -4, 4, RUBBER, 1)
    for c in pad[:2]:
        for side in ("right", "left"):
            lines(c, side, -48.5, -46.5, -5, 12, 2, shade(RUBBER, 1.3))
    if hi():
        stud(g, -45, 11.5, -3.8, "right", shade(SILVER, 0.6))
        g.box(-37.5, -36.5, -4.5, -3.2, -0.5, 0.5, SILVER, 1)  # rear sling stud
        sling_swivel(g, -37, -4.5)
    for i, c in enumerate(stock_parts):
        speckle(c, 31 + i * 7)
    g.use("frame")
    return g


# =========================================================================== Saiga-12K

def saiga12():
    """Saiga-12K (030 pattern): AK-type stamped receiver with the big ejection port showing the bolt, the long
    safety lever with its hold-open notch, the charging handle on the carrier, ribbed dust cover and side scope
    rail; black polymer pistol grip, fore-end and upper handguard over the gas tube; the large gas block with its
    two-position regulator and the front sight between its wings; the tangent rear sight; threaded barrel with a
    protector; side-folding polymer stock on its hinge block; and the 8-round curved 12-gauge magazine."""
    g = gun("saiga12", "rifle", "ar")
    B = 12.0                # bore line
    RCV = BLUED
    PL = "#3a3c41"          # black polymer furniture
    # ------------------------------------------------ stamped receiver with the big port and magazine well
    g.box(-10, 31, 4, 16, -3, 3, RCV)  # core
    for s0, s1, side in ((3, 4, "left"), (-4, -3, "right")):
        if side == "left":
            top = g.box(-10, 31, 9, 16, s0, s1, RCV)
        else:
            top = g.box(-10, 6, 9, 16, s0, s1, RCV)
            g.box(6, 25, 9, 11, s0, s1, RCV)  # the port's sill
            g.box(25, 31, 9, 16, s0, s1, RCV)
            g.box(6, 25, 15, 16, s0, s1, RCV)
        g.box(-10, 11, 4, 9, s0, s1, RCV)
        g.box(25, 31, 4, 9, s0, s1, RCV)
        g.box(11, 25, 4, 6, s0, s1, RCV)  # the wide magazine well
        dim = g.box(11, 25, 6, 9, s0 - 0.5 if side == "left" else s0 + 0.5,
                    s1 - 0.5 if side == "left" else s1 + 0.5, shade(RCV, 0.82), 2)
        mark(dim, side, 11, 25, 8.5, 9, shade(RCV, 0.65))
        if side == "left":
            roll_mark(top, side, 0, 10, 13, shade(RCV, 1.5))  # "SAIGA-12K" and the serial
    g.box(6, 25, 11, 13, -3.2, -2.9, DARK, 0)  # the open port below the bolt
    g.box(-10, 31, 15.5, 16.5, -3.5, 3.5, shade(RCV, 1.1), 2)  # rolled top edges the cover rides on
    g.box(27, 31, 3, 4, -3.5, 3.5, RCV, 2)  # front trunnion foot
    for f, u in ((28.5, 5.5), (28.5, 7.5), (8.5, 5.5), (8.5, 8), (-8, 6.5), (-8, 11), (2, 12.5)):
        pins(g, f, u, 4, shade(RCV, 1.7), 1.0)  # rivets
    for f, u in ((-3, 8.5), (1.5, 7.5)):  # hammer and trigger axis pins
        stud(g, f, u, 4, "left", shade(SILVER, 0.7))
        stud(g, f, u, -4, "right", shade(SILVER, 0.7), d=0.8)
    if hi():
        # the side scope rail (dovetail) on the left
        g.box(-2, 14, 9.5, 13.5, 4, 4.6, RCV, 2)
        g.box(-2, 14, 10, 13, 4.6, 5.1, shade(RCV, 1.15), 1)
        for f in (1, 11):
            stud(g, f, 11.5, 5.1, "left", shade(SILVER, 0.6))
        g.box(24, 26, 6.5, 8, 4, 5, shade(RCV, 1.2), 1)  # the folded stock's catch
    # trigger guard, magazine release paddle, trigger
    g.box(-2, 9, -1, 0, -1, 1, RCV, 2)
    g.box(-3, -1, -0.5, 4, -1, 1, RCV, 2, tilt=-18, pivot=(-2, 4))
    g.box(8, 9.5, -1, 4, -1, 1, RCV, 2)
    g.box(9, 11, -1.5, 3, -1.8, 1.8, shade(RCV, 1.15), 1)  # release paddle
    g.box(10.3, 11.3, 2, 4, -1, 1, shade(RCV, 1.1), 1)
    pins(g, 8.7, 2.5, 1, size=0.8)
    if hi():
        g.box(6.5, 7.5, 0.5, 3.5, -0.5, 0.5, shade(RCV, 1.2), 1, tilt=-10, pivot=(7, 3.5))  # bolt hold-open lever
    g.box(1, 2, 1.5, 4, -0.5, 0.5, RCV, 1)
    g.box(1, 2, -0.2, 1.8, -0.5, 0.5, RCV, 1, tilt=20, pivot=(1.5, 1.8))
    # the long safety lever on the right, at SAFE, with the bolt hold-open notch
    disc(g, 1.5, 10.5, -4.6, -4, 1.6, shade(RCV, 1.15))
    g.box(1, 5, 10.5, 13, -4.6, -4, shade(RCV, 1.15), 1, tilt=28, pivot=(1.5, 10.5))
    lever = g.box(4, 21, 13, 14.8, -4.6, -4, shade(RCV, 1.15), 1)
    mark(lever, "right", 15, 16.5, 13, 13.6, DARK)  # the hold-open notch
    g.box(20, 21, 13.5, 14.8, -5, -4, shade(RCV, 1.15), 1)
    g.box(-1, 2.5, 7.5, 9.5, -5.2, -4.2, shade(RCV, 1.2), 1, tilt=-20, pivot=(1.5, 10))  # finger tab
    if hi():
        g.box(-0.5, 0.5, 12.5, 13.5, -4.1, -3.9, WHITE, 0)  # the "OD" mark under the lever
    # pistol grip (polymer, ribbed)
    grip = g.pistol_grip(-10, -2.5, 4, 14, 5.5, PL, angle=18, stipple=False)
    for side in ("right", "left"):
        lines(grip, side, -10, -2.5, -10, 4, 2, shade(PL, 0.75))
    g.box(-11.5, -9.5, 0, 4, -2, 2, PL, 2, tilt=-18, pivot=(-6, 4))  # palm swell
    # ------------------------------------------------ ribbed dust cover
    g.bevel(-10, 29, 16, 20, -3.5, 3.5, RCV, 1.5)
    for f in (-3, 0, 3, 6, 9, 12, 15, 18, 21, 24):
        g.box(f, f + 1, 19, 20, -2, 2, shade(RCV, 1.12), 1, inflate=0.22)
    g.box(-11, -10, 16.5, 18.5, -1, 1, SILVER, 1)  # spring guide button
    g.box(-10.5, -10, 15.5, 19, -2.5, 2.5, RCV, 2)
    # ------------------------------------------------ bolt (seen in the port) and carrier with its handle
    g.part("bolt", 20, 13.5, -3)
    g.use("bolt")
    bh = g.box(19, 25, 11.5, 14.5, -3.4, -2.4, CHROME, 2)
    mark(bh, "right", 19, 25, 11.5, 14.5, shade(STEEL, 1.45))
    mark(bh, "right", 21.5, 24, 12.5, 13.5, DARK)  # extractor
    stud(g, 20, 13, -3.4, "right", shade(SILVER, 0.6), d=0.8)  # its pin
    g.use("frame")
    g.part("charging_handle", 22, 14, -5)
    g.use("charging_handle")
    car = g.box(4, 19, 13, 15.5, -3.6, -2.6, CHROME, 2)
    mark(car, "right", 8, 14, 15, 15.5, shade(CHROME, 0.7))
    g.box(19, 23.5, 13.2, 14.8, -6.5, -3.5, CHROME, 1)
    disc(g, 22.5, 14, -9.4, -6.5, 1.6, CHROME)
    g.use("frame")
    # ------------------------------------------------ rear sight block (the leaf is in def_optic)
    rs = g.box(29, 37, 14, 19, -3, 3, RCV)
    g.box(31, 37, 19, 20, -2.5, 2.5, RCV, 2)  # the ramp the slider rides
    mark(rs, "left", 31, 36, 15, 17, shade(RCV, 0.75))
    for f in (30.5, 35.5):
        pins(g, f, 15, 3, shade(RCV, 1.6))  # the block's pins
    disc(g, 36, 16.5, -4, -3, 1.0, RCV)  # gas tube lock lever
    g.box(36, 38.5, 16.5, 17.5, -4.2, -3.2, RCV, 1, tilt=15, pivot=(36, 17))
    # ------------------------------------------------ polymer fore-end, upper handguard, gas tube, gas block
    g.box(31, 35, 6, 14, -4.5, 4.5, RCV)  # rear ferrule
    low = g.bevel(34.5, 58.5, 6, 14, -4.5, 4.5, PL, 1.5)
    for c in low[:2]:
        for side in ("right", "left"):
            for u in (9.5, 11.5):
                mark(c, side, 37, 55, u, u + 1, shade(PL, 0.7))  # grooves between the ribs
    for s0 in (-5, 4.5):
        for u in (8.5, 10.5, 12.5):
            g.box(37, 55, u, u + 1, s0, s0 + 0.5, shade(PL, 1.12), 1)  # the moulded ribs along the fore-end
    swell = g.bevel(55, 59, 5.5, 14.5, -5, 5, PL, 1.5)
    for c in swell[:2]:
        lines(c, "right", 55, 59, 6, 14, 1, shade(PL, 0.8), vertical=True)
        lines(c, "left", 55, 59, 6, 14, 1, shade(PL, 0.8), vertical=True)
    g.bevel(59, 61, 5.5, 15.5, -5.5, 5.5, RCV, 1.5)  # front retainer band
    g.box(57, 61, 9.5, 10.5, -6.5, -5.5, RCV, 1)  # its lever
    g.rod(36.5, 38, 18, 0, 2.3, RCV)  # gas tube rear cap
    uhg = g.bevel(38, 57, 15, 21, -3.5, 3.5, PL, 1.5)
    for c in uhg[:2]:
        for side in ("right", "left"):
            for f in range(41, 55, 3):
                mark(c, side, f + 1, f + 2, 16.5, 19.5, shade(PL, 0.7))  # the grooves between the ribs
    for f in range(41, 55, 3):
        for s0 in (-4, 3.5):
            g.box(f, f + 1, 16.5, 19.5, s0, s0 + 0.5, shade(PL, 1.12), 1)  # cooling ribs across the handguard
    g.rod(57, 66, 18, 0, 1.9, RCV)  # gas tube (no vents on the 12)
    # the gas block: round the barrel and the gas cylinder, the regulator at its front
    g.rod(65, 72, B, 0, 3.0, RCV)
    g.rod(65, 72, 18, 0, 2.4, RCV)
    g.box(65, 72, B, 18, -2.5, 2.5, RCV)
    for c in g.rod(72, 74.5, 18, 0, 1.8, shade(RCV, 1.15)):  # gas regulator plug
        ribbed(c, ("up", "right", "left"), 1, shade(RCV, 0.75), start=0)
    g.box(73, 74, 18.5, 21, -0.5, 0.5, shade(RCV, 1.2), 1)  # its lever
    if hi():
        stud(g, 68.5, 15, -2.4, "right", shade(SILVER, 0.6))
        stud(g, 68.5, 15, 2.4, "left", shade(SILVER, 0.6))
        g.box(66, 70, 9, 10, -1.8, 1.8, RCV, 1)  # sling loop under the block
        g.box(66, 67, 7, 9, -1, 1, RCV, 1)
        g.box(69, 70, 7, 9, -1, 1, RCV, 1)
        g.box(66, 70, 7, 8, -1, 1, RCV, 1)
    g.box(66, 71, 20, 22, -2, 2, RCV, 2)  # front sight base on the block
    # ------------------------------------------------ barrel and the muzzle thread
    g.rod(34.5, 65, B, 0, 2.3, RCV)
    g.rod(72, 84, B, 0, 2.3, RCV)
    g.rod(84, 85, B, 0, 2.0, shade(STEEL, 1.1))  # thread
    g.muzzle = (88.0, B)
    # ------------------------------------------------ 8-round 12-gauge magazine (def_mag)
    MF0, MTOP, MW = 12, 3, 7
    segs = [(0, 7), (1.5, 7), (3.5, 7), (6.5, 7)]
    MG = "#2e3034"
    mag_bones(g, MF0 + 6, MTOP)
    u = MTOP
    body = []
    for i, (df, h) in enumerate(segs):
        nxt = segs[i + 1][0] if i + 1 < len(segs) else df + (df - segs[i - 1][0])
        ang = math.degrees(math.atan2(nxt - df, h))
        piv = (MF0 + df + 6.5, u)
        c = g.box(MF0 + df, MF0 + df + 13, u - h - 0.6, u, -MW / 2, MW / 2, MG, tilt=ang, pivot=piv)
        if i:
            soften(c, ("top",))
        for side in ("right", "left"):
            for uu in range(int(u - h) + 1, int(u), 2):
                mark(c, side, MF0 + df + 1.5, MF0 + df + 11.5, uu, uu + 1, shade(MG, 1.3))  # moulded ribs
        seg = (c, df, u, h, ang, piv)
        body.append(seg)
        f = MF0 + df
        on_seg(g, seg, f - 0.5, f + 0.5, u - h - 0.6, u, -2.5, 2.5, shade(MG, 0.85), 1)  # rear spine
        on_seg(g, seg, f + 12.5, f + 13.5, u - h - 0.6, u, -3, 3, shade(MG, 0.9), 1)  # front edge
        for s0 in (-MW / 2 - 0.5, MW / 2 - 0.5):
            on_seg(g, seg, f + 9.5, f + 10.5, u - h - 0.6, u, s0, s0 + 1, shade(MG, 1.15), 1)  # stiffening rib
        u -= h
    c, df, u, h, ang, piv = body[-1]
    f = MF0 + df
    on_seg(g, body[-1], f - 1, f + 14, u - h - 2.4, u - h - 0.4, -MW / 2 - 0.6, MW / 2 + 0.6, shade(MG, 0.75), 2)
    on_seg(g, body[-1], f + 1, f + 4, u - h - 2.9, u - h - 1.9, -1, 1, shade(MG, 1.2), 1)  # floorplate catch
    on_seg(g, body[0], MF0 + 11, MF0 + 14.5, MTOP, MTOP + 1.5, -1.5, 1.5, MG, 1)  # front locking lug
    on_seg(g, body[0], MF0 - 1, MF0 + 1, MTOP - 2, MTOP, -1.5, 1.5, MG, 1)  # rear lug
    g.box(MF0 + 1, MF0 + 12, MTOP, MTOP + 1, -MW / 2, -MW / 2 + 1, shade(MG, 0.85), 2)  # feed lips
    g.box(MF0 + 1, MF0 + 12, MTOP, MTOP + 1, MW / 2 - 1, MW / 2, shade(MG, 0.85), 2)
    if hi():
        shell(g, MF0 + 1.5, MTOP + 0.6, 0, 10, 1.5)  # the top shell between the lips
    g.mag_profile = dict(f0=MF0 + 1.5, top=MTOP, width=MW, segs=segs, color=MG, kind="shotgun")
    # ------------------------------------------------ sights (def_optic): tangent rear leaf, front post in its wings
    g.mount("optic", 10, 20, length=24)
    g.use("def_optic")
    leaf = g.box(29.5, 37, 20, 21, -1.5, 1.5, GUNMETAL, 1, tilt=-3, pivot=(37, 20.5))
    for i, f in enumerate(range(31, 36)):
        mark(leaf, "up", f, f + 0.6, 0, 0, WHITE if i % 2 else shade(WHITE, 0.6), -0.5, 0.5)
    g.box(29.5, 31, 21, 22, -1.5, 1.5, GUNMETAL, 1)  # the notch block
    g.box(30, 31, 21.5, 22, -0.5, 0.5, DARK, 0)
    g.box(33, 35.5, 19.5, 22, -2.2, 2.2, GUNMETAL, 1)  # slider
    for s0 in (2.2, -3.2):
        g.box(33.5, 35, 20, 21.5, s0, s0 + 1, SILVER, 1)
    g.box(67, 70, 22, 23.5, -2, 2, RCV, 2)  # front sight tower
    for s0 in (-2.2, 1.2):
        g.box(66.5, 70.5, 22, 27, s0, s0 + 1, RCV, 2)  # the protective wings
    g.box(68, 69, 23, 26.5, -0.5, 0.5, DARK, 1)  # post
    disc(g, 68.5, 23.2, -2.2, 2.2, 0.8, shade(RCV, 1.2))  # windage drum
    # ------------------------------------------------ thread protector (def_muzzle)
    g.mount("muzzle", 85, B, bore=2.3)
    g.use("def_muzzle")
    for c in g.rod(85, 88, B, 0, 2.5, RCV):
        ribbed(c, ("up", "right", "left", "down"), 1, shade(RCV, 1.4), start=0)
    g.box(87.5, 88.1, B - 1.2, B + 1.2, -1.2, 1.2, DARK, 0)
    g.use("frame")
    g.mount("underbarrel", 47, 6, length=14, default=False)
    g.mount("side", 47, 10, 4.7, length=10, default=False)
    # ------------------------------------------------ side-folding polymer stock on its hinge block (def_stock)
    g.box(-13, -10, 4, 16, -3.5, 3.5, RCV, 2)  # the rear trunnion and hinge block (stays on the gun)
    if hi():
        scyl(g, -11, 10.5, 3.4, 4.6, 1.1, SILVER)  # fold release button (left)
        for u in (6, 14):
            pins(g, -11.5, u, 3.5, shade(RCV, 1.6))  # trunnion rivets
    g.mount("stock", -12.5, 10)
    g.use("def_stock")
    for u0, u1 in ((5, 8), (11, 14)):
        g.box(-15, -12.5, u0, u1, 2.4, 4.4, RCV, 1)  # hinge knuckles on the left
    vcyl(g, -13, 3.6, 4.5, 14.5, 0.8, SILVER)  # the hinge pin
    g.box(-16, -12.5, 4.5, 14.5, -3, 2.4, RCV, 2)  # the stock's front plate
    wrist = g.bevel(-23, -16, 4.5, 13.5, -3, 3, PL, 1)
    upper = g.box(-47, -20, 6, 14, -3.5, 3.5, PL, tilt=6, pivot=(-20, 14))
    lower = g.box(-47, -20, -4.5, 3.5, -3, 3, PL, tilt=15, pivot=(-47, 3.5))
    soften(upper, ("bottom",))
    for c in (upper, lower):
        for side in ("right", "left"):
            mark(c, side, -43, -24, c.ext[2] + 3, c.ext[2] + 4, shade(PL, 0.65))  # the long lightening groove
    for side in ("right", "left"):
        lines(wrist[0], side, -22, -17, 6, 13, 2, shade(PL, 0.8), vertical=True)
    pad = g.box(-49.5, -46.5, -5, 12, -4, 4, RUBBER, 2, tilt=9, pivot=(-48, 3))  # ribbed rubber butt pad
    for side in ("right", "left"):
        lines(pad, side, -49.5, -46.5, -5, 12, 2, shade(RUBBER, 1.35))
    if hi():
        for u in (0, 8):
            g.box(-50, -49, u - 0.5, u + 0.5, -0.5, 0.5, shade(SILVER, 0.6), 1, tilt=9, pivot=(-48, 3))  # pad screws
        g.box(-18, -16, 12, 13.5, 3, 4, RCV, 1)  # the hook that latches the folded stock
        for u in (6.5, 12.5):
            pins(g, -14, u, 3, shade(RCV, 1.6))
    g.box(-27, -23, 12.5, 13.5, 3.6, 4.6, STEEL, 1)  # rear sling loop (left)
    g.box(-27, -26, 9.5, 13.5, 3.6, 4.6, STEEL, 1)
    g.box(-24, -23, 9.5, 13.5, 3.6, 4.6, STEEL, 1)
    g.use("frame")
    return g
