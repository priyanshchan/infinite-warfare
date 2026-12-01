"""AK-74M (5.45x39mm), H&K HK416 (5.56x45mm) and KRISS Vector (.45 ACP).

Built after the real guns in the kit's (f, u, s) frame (see kit.py) to the same standard as guns_b.py's M4A1 and
AKM: real relief for anything that stands proud, painted marks for engravings and markings."""
from __future__ import annotations

from gunbase import *  # noqa: F401,F403
from gunbase import cartridge, gun, mag_bones, mag_lips, qd_cup, roll_mark
from guns_a import engrave, side_rail
from guns_b import bore, cap_bevel, curve_mag, disc, edge, end_dot, lines, loop, on_seg, pins, rbox, slotted, stud


# =========================================================================== AK-74M

def ak74():
    """AK-74M: stamped receiver with the side-mount dovetail, ribbed dust cover, tangent rear sight, black polymer
    furniture, 90-degree gas block, hooded front post, the long two-chamber 5.45 muzzle brake, a
    side-folding skeleton polymer stock and the plum 30-round 5.45 magazine."""
    g = gun("ak74", "rifle", "ar")
    B = 12.0  # bore line
    RCV = BLUED
    PL = "#5b3537"  # plum polymer furniture (early AK-74M)
    PLUM = "#563234"  # 5.45 magazine polymer, a shade darker
    # ------------------------------------------------ stamped receiver: core and side plates with the dimple
    core = g.box(-10, 30, 4, 16, -3, 3, RCV)
    mark(core, "right", 8, 20, 12, 15.5, DARK)  # the inside of the ejection port
    for s0, s1, side in ((3, 4, "left"), (-4, -3, "right")):
        if side == "left":
            top = g.box(-10, 30, 9, 15, s0, s1, RCV)
        else:  # the ejection port under the dust cover
            top = g.box(-10, 8, 9, 15, s0, s1, RCV)
            g.box(20, 30, 9, 15, s0, s1, RCV)
            g.box(8, 20, 9, 12, s0, s1, RCV)
        g.box(-10, 13, 4, 9, s0, s1, RCV)
        g.box(18, 30, 4, 9, s0, s1, RCV)
        g.box(13, 18, 4, 6, s0, s1, RCV)
        dim = g.box(13, 18, 6, 9, s0 - 0.5 if side == "left" else s0 + 0.5, s1 - 0.5 if side == "left" else s1 + 0.5,
                    shade(RCV, 0.8), 2)
        mark(dim, side, 13, 18, 8, 9, shade(RCV, 0.65))
        if side == "left":
            roll_mark(top, side, -8, 2, 10.5, shade(RCV, 1.5))  # arsenal triangle-arrow and serial
        else:
            mark(top, side, 0, 1, 12.5, 13.5, WHITE)  # "AB" (auto) and "OD" (semi) under the lever
            mark(top, side, 2.5, 3.5, 11, 12, WHITE)
    g.box(-10, 8, 15, 16, -3.6, 3.6, shade(RCV, 1.1), 2)  # the rolled top edges the cover rides on
    g.box(20, 30, 15, 16, -3.6, 3.6, shade(RCV, 1.1), 2)
    g.box(8, 20, 15, 16, -1, 3.6, shade(RCV, 1.1), 2)
    g.box(26, 30, 3, 4, -3.5, 3.5, RCV, 2)  # front trunnion foot
    for f, u in ((24, 5.5), (27, 5.5), (25.5, 7.5), (21.5, 5.5), (9, 5.5), (9, 8), (-8, 6.5), (-8, 11), (11.5, 11)):
        pins(g, f, u, 4, shade(RCV, 1.7), 1.0)  # rivets
    for f, u in ((-3, 8.5), (1.5, 7.5)):  # trigger and hammer axis pins
        stud(g, f, u, 4, "left", shade(SILVER, 0.7), 1.0)
        stud(g, f, u, -4, "right", shade(SILVER, 0.7), 0.8)
    # side-mount dovetail rail riveted to the left plate
    plate = g.box(4, 23, 9.5, 14.5, 4, 4.8, shade(RCV, 0.9), 2)
    dove = g.box(5, 22, 11, 14, 4.8, 5.6, shade(RCV, 1.05), 2)
    edge(g, 5, 22, 14, 5.2, RCV, 1.25, k=0.8)
    edge(g, 5, 22, 11, 5.2, RCV, 0.8, k=0.8)
    mark(dove, "left", 12, 15, 12, 13, DARK)  # the cross slot the mount's lock bar sits in
    for f in (6.5, 13.5, 20.5):
        stud(g, f, 10.2, 4.8, "left", shade(RCV, 1.6), 0.9)
    mark(plate, "left", 4, 23, 9.5, 10, shade(RCV, 0.7))
    # folded-stock catch at the front left of the receiver
    g.box(25.5, 29, 9.5, 12.5, 4, 5, RCV, 2)
    g.box(27.5, 29, 12.5, 14, 4.5, 5.5, RCV, 1)
    # trigger guard with the magazine release at its front, trigger
    g.box(-2, 10.5, -1, 0, -1, 1, RCV, 2)
    g.box(-3, -1, -0.5, 4, -1, 1, RCV, 2, tilt=-18, pivot=(-2, 4))
    g.box(9.5, 11, -1, 4, -1, 1, RCV, 2)
    g.box(10.5, 12.5, -1.5, 3, -1.8, 1.8, shade(RCV, 1.15), 1)  # release paddle
    g.box(11.8, 12.8, 2, 4, -1, 1, shade(RCV, 1.1), 1)
    pins(g, 10.2, 2.5, 1, size=0.8)
    g.box(1, 2, 1.5, 4, -0.5, 0.5, RCV, 1)
    g.box(1, 2, -0.2, 1.8, -0.5, 0.5, RCV, 1, tilt=20, pivot=(1.5, 1.8))
    # long safety lever on the right, pushed down to fire (it uncovers the port)
    disc(g, 1.5, 10.5, -4.6, -4, 1.6, shade(RCV, 1.15))
    lev = g.box(1.5, 20, 10, 11.5, -4.6, -4, shade(RCV, 1.15), 1, tilt=-5, pivot=(1.5, 10.75))
    mark(lev, "right", 14, 18, 10, 11.5, shade(RCV, 1.3))
    g.box(18.5, 20, 8.2, 10.4, -5.1, -4.1, shade(RCV, 1.15), 1, tilt=-5, pivot=(1.5, 10.75))  # the tip
    g.box(-1, 2.5, 7.5, 9.5, -5.2, -4.2, shade(RCV, 1.2), 1, tilt=-20, pivot=(1.5, 10))  # finger tab
    # polymer pistol grip, ribbed, with its grip screw
    grip = g.pistol_grip(-10, -2.5, 4, 14, 5.5, PL, angle=18, stipple=False)
    for side in ("left", "right"):
        lines(grip, side, -10, -2.5, -9, 3, 2, shade(PL, 1.35))
    for y in range(1, grip.top.h, 2):
        grip.top.hline(y, shade(PL, 0.6))  # front-strap grooves
    g.box(-11.5, -9.5, 0, 4, -2, 2, PL, 2, tilt=-18, pivot=(-6, 4))  # palm swell at the top rear
    stud(g, -6.5, -9.2, -2.75, "right", shade(SILVER, 0.7), 0.9)
    # ------------------------------------------------ ribbed dust cover
    g.bevel(-10, 28, 16, 20, -3.5, 3.5, RCV, 1.5)
    for f in (-3, 0, 3, 6, 9, 12, 15, 18, 21):
        g.box(f, f + 1, 19, 20, -2, 2, shade(RCV, 1.12), 1, inflate=0.22)
    g.box(-11, -10, 16.5, 18.5, -1, 1, SILVER, 1)  # recoil spring guide button
    g.box(-10.5, -10, 15.5, 19, -2.5, 2.5, RCV, 2)
    # ------------------------------------------------ bolt carrier with its charging handle, bolt in the port
    g.part("charging_handle", 22, 13, -5)
    g.use("charging_handle")
    car = g.box(4, 17, 12.5, 15.5, -3.6, -2.6, CHROME, 2)
    mark(car, "right", 8, 13, 15, 15.5, shade(CHROME, 0.7))
    mark(car, "right", 9, 14, 12.5, 13.2, shade(CHROME, 0.8))  # the cam track
    g.box(20.5, 23, 13.2, 14.6, -6.5, -3.5, CHROME, 1)
    g.box(17, 20.5, 14.2, 15.5, -3.6, -2.6, CHROME, 1)
    disc(g, 22, 13.9, -9.2, -6.5, 1.5, CHROME)
    g.part("bolt", 18, 13.5)
    g.use("bolt")
    bh = g.box(16.5, 20, 12.6, 14.4, -3.7, -2.6, shade(STEEL, 1.4), 1)
    mark(bh, "right", 17.5, 19, 13.2, 14, DARK)  # extractor
    g.box(15, 16.5, 13, 14.2, -3.9, -2.8, shade(STEEL, 1.2), 1)  # cam lug
    g.use("frame")
    # ------------------------------------------------ rear sight block (the leaf is the factory sight)
    rs = g.box(28, 37, 14, 19, -3, 3, RCV)
    g.box(30, 37, 19, 20, -2.5, 2.5, RCV, 2)  # the ramp the slider rides
    disc(g, 36, 16.5, -4, -3, 1.0, RCV)  # gas tube lock lever
    g.box(36, 38.5, 16.5, 17.5, -4.2, -3.2, RCV, 1, tilt=15, pivot=(36, 17))
    mark(rs, "left", 30, 36, 15, 17, shade(RCV, 0.75))  # the leaf spring
    # ------------------------------------------------ handguards (polymer), gas tube, gas block
    g.box(30, 34, 6.5, 14, -4.3, 4.3, RCV)  # rear handguard ferrule
    low = g.bevel(34, 56, 6.5, 14.5, -4.6, 4.6, PL, 1.5)
    swell = g.bevel(50.5, 56.5, 6, 14.5, -5.2, 5.2, PL, 1.8)
    for s0, s1 in ((4.6, 5.2), (-5.2, -4.6)):  # the 74M's raised side ribs
        for u in (8.2, 10.2, 12.2):
            g.box(36, 50.5, u, u + 0.8, s0, s1, shade(PL, 1.18), 1)
    for side in ("right", "left"):
        mark(low[0], side, 34, 36, 7, 14, shade(PL, 0.8))
        mark(swell[0], side, 51, 56, 9, 12, shade(PL, 1.25))
    g.bevel(56.5, 58.5, 6, 15.5, -5.4, 5.4, RCV, 1.5)  # front retainer band
    g.box(55, 58.5, 9.5, 10.5, -6, -5.4, RCV, 1)  # its lever
    g.rod(36, 37.5, 18, 0, 2.3, RCV)  # gas tube rear cap
    uhg = g.bevel(37.5, 54, 15, 20.6, -3.3, 3.3, PL, 1.3)
    g.box(38, 53.5, 20.2, 21, -1.2, 1.2, shade(PL, 1.15), 1)  # the ridge along its top
    for c in uhg[:2]:
        for side in ("right", "left"):
            mark(c, side, 39, 52, 15.5, 16, shade(PL, 0.75))
    for c in g.rod(54, 60, 18, 0, 1.8, RCV):
        for f in (55, 56.6, 58.2):
            for side in ("right", "left"):
                mark(c, side, f, f + 1, 17.5, 18.5, DARK)  # vents
    g.rod(59, 64, B, 0, 2.8, RCV)  # gas block round the barrel
    g.rod(58.5, 63, 18, 0, 2.3, RCV)  # and round the gas chamber
    g.box(59, 63, B, 18, -1.8, 1.8, RCV)
    g.rod(63, 64.5, 18, 0, 1.5, shade(RCV, 1.1))
    g.box(60, 63, 14, 15, 1.8, 3.6, STEEL, 1)  # front sling loop (left)
    g.box(60, 61, 11.5, 15, 3, 4, STEEL, 1)
    g.box(62, 63, 11.5, 15, 3, 4, STEEL, 1)
    g.box(60, 63, 11.5, 12.5, 3, 4, STEEL, 1)
    # ------------------------------------------------ barrel, front sight, cleaning rod
    g.rod(36, 59, B, 0, 2, RCV)
    g.rod(64, 79.5, B, 0, 2, RCV)
    g.rod(73, 78, B, 0, 2.8, RCV)
    g.box(73, 78, 7.5, 10.5, -1.8, 1.8, RCV, 2)  # the base under the barrel
    g.box(74, 77, 6, 7.5, -0.8, 0.8, RCV, 2)  # bayonet lug
    g.box(73.5, 77, 14, 17.5, -2, 2, RCV, 2)  # tower
    for ang in (60, 100, 140, 180, -60, -100, -140):  # the hood, open at the top
        g.box(73.5, 76.5, 20 + 2.4, 20 + 3.4, -0.9, 0.9, RCV, 1, roll=ang, pivot=(0, 20, 0))
    g.box(74.5, 75.5, 17, 21.5, -0.5, 0.5, DARK, 1)  # post
    disc(g, 75, 17.6, -1.8, 1.8, 1.0, shade(RCV, 1.2))  # windage drum
    stud(g, 77.3, 11, -2.8, "right", SILVER, 0.8)  # brake detent
    g.rod(34, 77, 8, 0, 0.6, STEEL)  # cleaning rod
    g.box(76.5, 78, 7.3, 8.8, -0.9, 0.9, STEEL, 1)
    g.muzzle = (93.0, B)
    # ------------------------------------------------ 5.45 magazine (plum polymer, less curved than the 7.62)
    MF0, MTOP, MW = 13, 3, 6
    segs = [(0, 7), (1.5, 6), (4, 6), (7, 6), (10.5, 5)]
    mag_bones(g, MF0 + 4, MTOP)
    body = curve_mag(g, MF0, MTOP, MW, segs, PLUM, last_turn=1.1)
    for i, seg in enumerate(body):
        c, df, u, h, ang, piv = seg
        f = MF0 + df
        for s0 in (2.6, -3.6):  # two stiffening ribs a side, along the curve
            on_seg(g, seg, f + 2.5, f + 3.5, u - h - 0.6, u, s0, s0 + 1, shade(PLUM, 1.15), 1)
            on_seg(g, seg, f + 6.5, f + 7.5, u - h - 0.6, u, s0, s0 + 1, shade(PLUM, 1.15), 1)
        on_seg(g, seg, f - 0.4, f + 0.6, u - h - 0.6, u, -2, 2, shade(PLUM, 0.85), 1)  # rear spine
        on_seg(g, seg, f + 9.4, f + 10.4, u - h - 0.6, u, -2.5, 2.5, shade(PLUM, 0.92), 1)  # front edge
        if i == 1:
            for side in ("left", "right"):
                mark(c, side, f + 4, f + 6, u - 3, u - 2, shade(PLUM, 1.4))  # the moulded arsenal mark
    c, df, u, h, ang, piv = body[-1]
    f = MF0 + df
    on_seg(g, body[-1], f - 1, f + 11, u - h - 2.4, u - h - 0.4, -MW / 2 - 0.8, MW / 2 + 0.8, shade(PLUM, 0.8), 2)
    on_seg(g, body[-1], f + 1, f + 3, u - h - 2.9, u - h - 1.9, -1, 1, shade(PLUM, 1.1), 1)  # floorplate catch
    on_seg(g, body[0], MF0 + 8, MF0 + 11, MTOP, MTOP + 1.5, -1.5, 1.5, shade(PLUM, 0.9), 1)  # front locking lug
    on_seg(g, body[0], MF0 - 1, MF0 + 1, MTOP - 2, MTOP, -1.5, 1.5, shade(PLUM, 0.9), 1)  # rear lug
    mag_lips(g, MF0 + 1.5, MF0 + 8.5, MTOP, MW, PLUM, round_len=7, r=1.0)
    g.mag_profile = dict(f0=MF0, top=MTOP, width=MW, segs=segs, color=PLUM, kind="ak")
    # ------------------------------------------------ mounts and factory parts
    g.use("frame")
    g.mount("optic", 8, 20.5, length=18)  # optics ride a side-mount over the dust cover
    g.use("def_optic")  # tangent rear sight leaf, slider and notch
    leaf = g.box(28.5, 37, 20, 21, -1.5, 1.5, GUNMETAL, 1, tilt=-3, pivot=(37, 20.5))
    for i, f in enumerate(range(30, 36)):
        mark(leaf, "up", f, f + 0.6, 0, 0, WHITE if i % 2 else shade(WHITE, 0.6), -0.5, 0.5)
    g.box(28.5, 30, 21, 22, -1.5, 1.5, GUNMETAL, 1)  # the notch block
    g.box(29, 30, 21.5, 22, -0.5, 0.5, DARK, 0)
    g.box(32, 34.5, 19.5, 22, -2.2, 2.2, GUNMETAL, 1)  # slider
    for s0 in (2.2, -3.2):
        g.box(32.5, 34, 20, 21.5, s0, s0 + 1, SILVER, 1)
    g.use("frame")
    g.mount("muzzle", 79, B, bore=2)
    g.use("def_muzzle")  # the 5.45 brake: threaded collar, expansion chamber, side windows, fish-mouth front
    for c in g.rod(79, 81, B, 0, 2.3, RCV):
        for f in (79.5, 80.5):
            mark(c, "right", f, f + 0.5, c.ext[2], c.ext[3], DARK)  # the detent notches
    BR = shade(RCV, 1.12)
    g.rod(81, 86.5, B, 0, 2.7, BR)
    for f in (82.5, 84, 85.5):  # the three compensator ports, offset to the left
        g.box(f, f + 1, B + 2.1, B + 2.8, 0.3, 1.5, DARK, 0)
    g.rod(85, 91.5, B, 0, 1.4, DARK, 0)  # the bore seen through the windows
    g.box(86.5, 91.5, B + 1.7, B + 2.7, -1.5, 1.5, BR, 2)  # bridges over and under the side windows
    g.box(86.5, 91.5, B - 2.7, B - 1.7, -1.5, 1.5, BR, 2)
    for u in (B + 1.7, B - 1.7):
        for s in (1.5, -1.5):
            edge(g, 86.5, 91.5, u, s, BR, 1.2 if u > B else 0.8, k=0.9)
    g.rod(91.5, 93, B, 0, 2.7, BR)  # front ring
    for s0, s1 in ((1.8, 3), (-3, -1.8)):  # its fish-mouth cuts
        g.box(91.5, 93.2, B - 1, B + 1, s0, s1, DARK, 0)
    bore(g, 93, B, 1.0)
    g.use("frame")
    g.mount("underbarrel", 46, 6, length=12, default=False)
    g.mount("side", 46, 10, 5.2, length=10, default=False)
    # rear of the receiver: the folding-stock hinge block (stays on the gun) and rear sling loop
    g.box(-14, -10, 4.5, 15.5, -3.4, 3.4, RCV, 2)
    hinge = g.box(-14, -11, 5, 15, 3.4, 4.4, RCV, 2)
    disc(g, -12.5, 13.5, 4.4, 5.2, 1.2, shade(SILVER, 0.8))  # the stock release button
    for u in (6.5, 9.5, 12.5):  # hinge knuckles
        g.box(-15, -14, u - 1, u + 1, 3, 4.6, shade(RCV, 1.15), 1)
    g.rod(-15, -14, 9.5, 3.8, 0.5, SILVER)
    loop(g, -9, -6, 15.5, 18, -0.8, 0.8, STEEL)
    g.mount("stock", -14, 10)
    g.use("def_stock")  # side-folding skeleton polymer stock
    g.box(-18, -14, 5, 15, -3.2, 3.2, PL, 2)  # front block on the hinge
    g.box(-16, -14, 5.5, 14.5, 3.2, 3.6, RCV, 1)  # steel hinge strap
    upper = g.box(-50, -17, 10.5, 14.5, -2.6, 2.6, PL, tilt=5, pivot=(-17, 14.5))  # the comb
    g.box(-48, -18, 13.8, 14.8, -1.6, 1.6, shade(PL, 1.15), 1, tilt=5, pivot=(-17, 14.5))
    lower = g.box(-50, -17, 4.5, 7.5, -2.4, 2.4, PL, tilt=15, pivot=(-17, 6))
    for c in (upper, lower):
        for side in ("left", "right"):
            mark(c, side, c.ext[0] + 3, c.ext[1] - 3, c.ext[2] + 1, c.ext[2] + 2, shade(PL, 0.7))  # the moulding seam
    butt = g.box(-51, -45, -5, 12, -3, 3, PL, tilt=6, pivot=(-48, 3))
    for side in ("left", "right"):
        mark(butt, side, -50, -46, -2, 9, shade(PL, 0.8))
    pad = g.box(-53, -51, -6, 12.5, -3.4, 3.4, RUBBER, 2, tilt=6, pivot=(-48, 3))
    for side in ("left", "right"):
        lines(pad, side, -53, -51, -5, 12, 2, shade(RUBBER, 1.6))
    g.use("frame")
    return g


# =========================================================================== HK416

def hk416():
    """H&K HK416 (A5-style): flat-top upper with a monolithic top rail, free-float quad rail, short-stroke piston
    gas block with its regulator, H&K lower with the big integral trigger guard and flared magwell, HK diopter
    sights, HK slim stock and the HK steel STANAG magazine."""
    g = gun("hk416", "rifle", "ar")
    B = 13.5  # bore line
    LO = shade(BLACK, 0.92)
    MK = shade(LO, 1.6)  # roll marks
    # ------------------------------------------------ lower receiver
    g.box(-8, -5, 3, 13, -3.5, 3.5, LO)  # buffer tower
    g.rod(-8, -5, B, 0, 3.3, LO)
    body = g.box(-5, 10, 3, 10, -3.5, 3.5, LO)
    g.box(-5, 10, 3, 4, -3, 3, shade(LO, 0.8))
    well = g.box(10, 23, 1, 10, -3.5, 3.5, LO)
    g.bevel(9.5, 23.5, -1.5, 1.5, -4.4, 4.4, LO, 0.8)  # the flared mouth
    g.box(21.5, 24.5, -2, 4, -4, 4, LO, 2, tilt=-14, pivot=(23, -2))  # the HK flare at its front
    g.box(22, 25, 6, 10, -2.5, 2.5, LO)  # front pivot lug
    g.box(10, 23, 9.5, 10.5, -3.7, 3.7, shade(LO, 1.1), 1)
    roll_mark(well, "left", 12, 21, 7, MK)  # HK416
    roll_mark(well, "left", 12.5, 20, 4.5, MK)  # Heckler & Koch GmbH
    mark(well, "left", 13, 19, 3, 3.5, shade(LO, 1.4))  # serial
    engrave(body, "left", 3.2, 9.5, ["x", "x"], WHITE)  # SAFE: a white round
    engrave(body, "left", 0.5, 10.3, ["x"], RED)  # single fire: one red round
    engrave(body, "left", -4, 9.5, ["x.x.x", "x.x.x"], RED)  # automatic: a row of red rounds
    # the big integral (winter) trigger guard and trigger
    g.box(1, 10.5, -1.5, -0.3, -1.3, 1.3, LO, 2)
    g.box(9.3, 10.8, -1.5, 3, -1.3, 1.3, LO, 2)
    g.box(-0.5, 2, -1.5, 3, -1.3, 1.3, LO, 2, tilt=-24, pivot=(1, 3))
    g.box(4.5, 5.5, 1, 3, -0.5, 0.5, STEEL, 1)
    g.box(4.5, 5.5, -0.5, 1.5, -0.5, 0.5, STEEL, 1, tilt=22, pivot=(5, 1.5))
    # bolt catch (left), ambidextrous magazine release, selector, pins
    g.box(7.5, 9.5, 5.5, 10, 3.2, 4.2, LO, 2)
    paddle = g.box(7, 10, 4.5, 6.5, 3.6, 4.6, shade(LO, 1.15), 1)
    lines(paddle, "left", 7, 10, 4.5, 6.5, 2, shade(LO, 0.6), vertical=True)
    stud(g, 8.5, 9, 4.2, "left", size=0.8)
    disc(g, 11.8, 7.2, -4.4, -3.4, 1.1, shade(STEEL, 0.9))
    g.box(9.5, 14, 4.5, 5.5, -4.1, -3.1, LO, 2)
    g.box(13.5, 14.5, 4.5, 9, -4.1, -3.1, LO, 2)
    g.box(10.6, 12, 0.5, 3.5, 3.4, 4.3, shade(LO, 1.2), 1)  # left release lever behind the well
    disc(g, -1, 7.8, 3.2, 4.2, 1.5, LO)
    g.box(-1, 3.5, 7.2, 8.4, 3.7, 4.7, shade(LO, 1.2), 1)
    g.box(2.5, 4, 6.8, 8.8, 4.0, 5.0, shade(LO, 1.2), 1)
    disc(g, -1, 7.8, -4.2, -3.2, 1.5, LO)
    g.box(-4, -1, 7.3, 8.3, -4.7, -3.7, shade(LO, 1.2), 1)
    for f, u in ((-3.5, 9), (24, 8.3)):
        disc(g, f, u, 3.1, 4.1, 1.0, shade(LO, 1.3))
        disc(g, f, u, -4.1, -3.1, 1.0, shade(LO, 1.3))
    for f, u in ((2, 6.6), (5, 6.2)):
        pins(g, f, u, 3.5, size=1)
    # HK battle grip: palm swell, finger grooves on the front strap, beavertail
    grip = g.pistol_grip(-6.5, 2, 3, 15, 6.4, POLY, angle=17)
    for u in (-2.5, -6, -9.5):
        g.box(1.5, 3, u - 1, u + 1, -2.6, 2.6, POLY, 2, tilt=-17, pivot=(-2, 3))
    g.box(-8.5, -5, 1.5, 4, -2.8, 2.8, POLY, 2, tilt=-10, pivot=(-5, 3))  # beavertail under the tower
    g.box(-7.5, -5.5, -9, -2, -3.6, 3.6, POLY, 2, tilt=-17, pivot=(-2, 3))  # the palm swell
    # ------------------------------------------------ upper receiver (port open, the carrier shows)
    core = g.box(-5, 25, 10, 17, -3, 3, BLACK)
    up_l = g.box(-5, 25, 11, 16, 3, 4, BLACK)
    g.box(-5, 4, 11, 16, -4, -3, BLACK)
    g.box(14, 25, 11, 16, -4, -3, BLACK)
    g.box(4, 14, 11, 12, -4, -3, BLACK)
    g.box(4, 14, 15, 16, -4, -3, BLACK)
    for s0 in (3, -3):
        edge(g, -5, 25, 16, s0, BLACK)
    edge(g, -5, 25, 11, 3, BLACK, 0.85)
    mark(core, "right", 4, 14, 12, 15, DARK)
    roll_mark(up_l, "left", 15, 23, 13, shade(BLACK, 1.5))  # the HK logo and caliber
    g.box(-5, 25, 17, 18, -3, 3, BLACK, 2)
    rail = g.teeth_rail(-5, 61, 18, -3, 3)  # one top rail from the receiver to the front of the handguard
    for i, f in enumerate(range(-4, 60, 3)):
        if i % 2 == 0:
            mark(rail[0], "left", f, f + 1, 18, 19, shade(WHITE, 0.8))  # the numbered T-marks
    g.rod(4, 14, 11.5, -4.2, 0.5, STEEL)  # dust cover hanging open
    dc = g.box(4, 14, 7.5, 11.5, -4.9, -3.9, BLACK, 2, roll=-12, pivot=(9, 11.5, -4.2))
    g.box(5, 13, 9, 10, -5.4, -4.4, shade(BLACK, 1.15), 1, roll=-12, pivot=(9, 11.5, -4.2))
    mark(dc, "right", 4, 5, 8, 10, DARK)
    g.box(1.5, 3.5, 12, 16.5, -5, -4, BLACK, 2)  # brass deflector
    g.box(-1.5, 3, 12, 14, -5, -4, BLACK, 2, tilt=-38, pivot=(3, 14))
    g.box(-5, 1, 12.5, 15, -4.5, -3.5, BLACK, 2)  # forward assist
    g.rod(-5, 1, 14.3, -4.3, 1.8, BLACK)
    g.rod(1, 2.5, 14.3, -4.3, 1.2, BLACK)
    g.rod(-7.5, -5, 14.3, -4.3, 1.4, STEEL)
    g.rod(-8, -7.5, 14.3, -4.3, 1.6, shade(STEEL, 0.8))
    # bolt carrier through the port
    g.part("bolt", 9, 13)
    car = g.box(4.5, 13.5, 12.5, 14.5, -3.6, -2.6, STEEL, 2, bone="bolt")
    mark(car, "right", 10.5, 13.5, 12.5, 14.5, shade(STEEL, 1.25))
    mark(car, "right", 11, 12, 13, 14, DARK)
    mark(car, "right", 6, 9, 13, 14, shade(STEEL, 0.7))
    # charging handle with the enlarged latch
    g.part("charging_handle", -10, 16)
    g.use("charging_handle")
    g.box(-5, -3, 17, 18.5, -1.5, 1.5, BLACK, 2)
    g.box(-7.5, -5, 17, 18.5, -4, 4, BLACK, 2)
    edge(g, -7.5, -5, 17.5, 3.6, BLACK, 1.0)
    g.box(-7.5, -5.5, 16.8, 18.8, 4, 6, shade(BLACK, 1.15), 1)
    g.box(-7.5, -5.5, 16.8, 18.8, -6, -4, shade(BLACK, 1.15), 1)
    g.use("frame")
    # ------------------------------------------------ receiver extension, end plate, castle nut
    for c in g.rod(-30, -10, B, 0, 2.6, BLACK):
        for f in (-27, -24.5, -22, -19.5, -17, -14.5):
            mark(c, "down", f, f + 1, 0, 0, DARK, c.ext[4], c.ext[5])
    g.box(-30, -11, 10.4, 11.4, -0.5, 0.5, BLACK, 1)
    for c in g.rod(-11.5, -9, B, 0, 3.2, BLACK):
        for side in ("right", "left", "up", "down"):
            mark(c, side, -10.5, -9.5, c.ext[2], c.ext[2] + 1, DARK)
    g.box(-9, -8, 8.5, 16.5, -3.6, 3.6, STEEL, 2)
    qd_cup(g, -8.5, 9.8, 3.6, "left", STEEL)
    qd_cup(g, -8.5, 9.8, -3.6, "right", STEEL)
    # ------------------------------------------------ free-float quad rail
    HF0, HF1 = 25, 61
    g.box(HF0, HF0 + 1.5, 9, 18, -4.6, 4.6, shade(BLACK, 0.8))  # the barrel nut ring
    hg = g.bevel(HF0 + 1.5, HF1, 8.5, 18, -4, 4, BLACK, 1.6)
    for f in range(30, 58, 4):  # vent holes along the chamfers
        for u, sv in ((16.5, 3.3), (10, 3.3)):
            g.box(f, f + 1.5, u - 0.6, u + 0.6, sv - 0.2, sv + 0.6, DARK, 0)
            g.box(f, f + 1.5, u - 0.6, u + 0.6, -sv - 0.6, -sv + 0.2, DARK, 0)
    side_rail(g, HF0 + 3, HF1 - 1, B, 4, "left")
    side_rail(g, HF0 + 3, HF1 - 1, B, -4, "right")
    g.teeth_rail(HF0 + 3, HF1 - 1, 8.5, -3, 3, down=True)
    for side, sv in (("left", 4), ("right", -4)):  # the cross bolts clamping the rail to the barrel nut
        for f in (HF0 + 2.2,):
            for u in (10, 16.5):
                stud(g, f, u, sv, side, SILVER, 1.0)
    g.box(HF1, HF1 + 1, 9, 18, -4.2, 4.2, shade(BLACK, 0.85), 2)  # front end cap
    for sv, side in ((4.2, "left"), (-4.2, "right")):
        qd_cup(g, HF1 - 3, 9.4, sv * 0.95, side)
    g.rod(52, HF1 + 1.2, B, 0, 2.3, STEEL)  # barrel seen inside the front
    # ------------------------------------------------ piston gas block, regulator, barrel
    g.rod(HF1 + 1, HF1 + 6, B, 0, 2.9, BLACK)
    g.box(HF1 + 1, HF1 + 6, B, 17.5, -2.3, 2.3, BLACK, 2)
    gc = g.rod(HF1 + 1, HF1 + 6.5, 17.5, 0, 2.2, BLACK)  # the piston cylinder
    g.rod(HF1 + 6.5, HF1 + 8, 17.5, 0, 1.6, shade(STEEL, 1.1))  # the two-position gas regulator
    g.box(HF1 + 7, HF1 + 8.1, 17, 18, -1.7, 1.7, DARK, 0)
    g.box(HF1 + 2, HF1 + 6, 9.5, 11, -0.8, 0.8, BLACK, 1)  # bayonet lug
    g.box(HF1 + 4.5, HF1 + 6, 9, 11, -1.2, 1.2, BLACK, 1)
    for f in (HF1 + 2, HF1 + 5):
        pins(g, f, 12, 2.9, size=0.8)
    g.rod(HF1 + 6, 79, B, 0, 2.1, STEEL)
    g.muzzle = (88.0, B)
    # ------------------------------------------------ HK steel magazine
    MF0, MTOP, MW = 11, 2, 6
    HKM = "#4c5057"
    segs = [(0, 8), (0.3, 6), (1.2, 6), (2.6, 6)]
    mag_bones(g, MF0 + 5, MTOP)
    body = curve_mag(g, MF0, MTOP, MW, segs, HKM, last_turn=1.0)
    for i, seg in enumerate(body):
        c, df, u, h, ang, piv = seg
        f = MF0 + df
        for s0 in (2.6, -3.6):  # the pressed ribs down the front and back of each side
            on_seg(g, seg, f + 1, f + 2, u - h - 0.6, u, s0, s0 + 1, shade(HKM, 1.15), 1)
            on_seg(g, seg, f + 8, f + 9, u - h - 0.6, u, s0, s0 + 1, shade(HKM, 1.15), 1)
        on_seg(g, seg, f + 9.4, f + 10.3, u - h - 0.6, u, -2.6, 2.6, shade(HKM, 1.1), 1)  # the rounded front
        if i == 1:
            for side in ("left", "right"):
                mark(c, side, f + 3, f + 7, u - 4, u - 1, shade(HKM, 1.25))  # stamped markings panel
                roll_mark(c, side, f + 3.5, f + 6.5, u - 3, shade(HKM, 0.7))
    c, df, u, h, ang, piv = body[-1]
    f = MF0 + df
    fp = on_seg(g, body[-1], f - 1, f + 11, u - h - 2.4, u - h - 0.4, -MW / 2 - 0.8, MW / 2 + 0.8, POLY, 2)
    on_seg(g, body[-1], f + 2, f + 8, u - h - 2.9, u - h - 1.9, -2, 2, shade(POLY, 0.8), 1)
    on_seg(g, body[-1], f - 1.5, f, u - h - 2.4, u - h - 0.4, -2, 2, shade(POLY, 1.1), 1)  # the finger tab
    mag_lips(g, MF0 + 1, MF0 + 9, MTOP, MW, HKM, round_len=7)
    g.mag_profile = dict(f0=MF0, top=MTOP, width=MW, segs=segs, color=HKM, kind="rifle")
    # ------------------------------------------------ mounts and factory parts
    g.use("frame")
    g.mount("optic", 8, 21, length=44)
    g.use("def_optic")  # HK diopter rear sight (up) and folding front sight
    g.box(-4, 2, 21, 22.5, -3.5, 3.5, BLACK, 2)
    for s0, s1 in ((2.5, 3.5), (-3.5, -2.5)):  # protective ears round the drum
        g.box(-3.5, 1.5, 22.5, 27, s0, s1, BLACK, 2)
        g.box(-3, 1, 27, 28.5, s0, s1, BLACK, 2)
    drum = disc(g, -1, 25.5, -2.5, 2.5, 2.2, shade(BLACK, 1.15))
    ap = g.box(-2, 0, 27, 28.5, -1, 1, BLACK, 1)
    end_dot(ap, DARK)
    disc(g, -1, 23.5, -4.5, -3.5, 1.2, STEEL)  # windage knob
    g.box(54, 59, 21, 22.5, -3, 3, BLACK, 2)
    for s0, s1 in ((1.5, 2.5), (-2.5, -1.5)):  # the hood ears round the post
        g.box(54.5, 58, 22.5, 28.5, s0, s1, BLACK, 2)
    g.box(54.5, 58, 22.5, 24, -1.5, 1.5, BLACK, 2)
    g.box(55.8, 56.8, 24, 27.7, -0.5, 0.5, DARK, 1)  # post
    disc(g, 58, 22, -3.5, 3.5, 0.8, SILVER)  # its hinge
    g.use("frame")
    g.mount("muzzle", 79, B, bore=2.1)
    g.use("def_muzzle")  # HK flash hider: long slotted body, closed underneath
    g.rod(79, 80.5, B, 0, 2.3, STEEL)
    g.rod(80.5, 82, B, 0, 2.6, BLACK)
    for ang in (0, 45, -45, 90, -90, 135, -135):
        g.box(82, 87, B + 1.6, B + 2.6, -0.5, 0.5, BLACK, 1, roll=ang, pivot=(0, B, 0))
    g.box(82, 87, B - 2.6, B - 1.4, -1.0, 1.0, BLACK, 1)
    g.rod(81.5, 87.5, B, 0, 1.3, DARK)
    g.rod(87, 88, B, 0, 2.6, BLACK)
    bore(g, 88, B, 1.2)
    g.use("frame")
    g.mount("underbarrel", 43, 5.5, length=28, default=False)
    g.mount("side", 50, B, 7, length=12, default=False)
    g.mount("stock", -28, B)
    g.use("def_stock")  # HK slim stock
    g.rod(-46, -28.5, B, 0, 3.4, BLACK)
    comb = cap_bevel(g, -50, -30, 16, 19.5, -2.8, 2.8, BLACK, 1)
    g.box(-31, -29, 15, 18.5, -2.4, 2.4, BLACK, 2)  # the comb's front, against the tube
    butt = g.box(-50, -44, 0.5, 17, -3.2, 3.2, BLACK)
    web = g.box(-45, -27, 1, 7, -2.8, 2.8, BLACK, tilt=31, pivot=(-45, 1))
    for side in ("left", "right"):
        mark(butt, side, -49, -45, 3, 13, shade(BLACK, 0.75))
        mark(web, side, -41, -32, 2.5, 5, shade(BLACK, 0.75))
        mark(comb[0], side, -48, -33, 16.5, 17.5, shade(BLACK, 0.8))
    g.box(-50, -44, 0, 2, -2.2, 2.2, DARK, 1)  # sling slot in the toe
    pad = g.bevel(-52, -50, 0, 19.5, -3.6, 3.6, RUBBER, 0.8)
    for c in pad[:2]:
        lines(c, "left", -52, -50, 0.5, 19, 1.5, shade(RUBBER, 1.6))
        lines(c, "right", -52, -50, 0.5, 19, 1.5, shade(RUBBER, 1.6))
    qd_cup(g, -46, 14, 3.2, "left")
    qd_cup(g, -46, 14, -3.2, "right")
    g.box(-37, -30, 9.2, 10.2, -1, 1, shade(BLACK, 1.2), 1)  # adjustment lever
    g.box(-38, -36, 8.5, 10, -1.5, 1.5, shade(BLACK, 1.2), 1)
    g.use("frame")
    return g


# =========================================================================== KRISS Vector

def vector():
    """KRISS Vector SMG (Gen II, .45 ACP): tall aluminium upper with a full-length top rail, the angular polymer
    lower whose Super V recoil housing slants up from the magwell to the barrel shroud, the short lower rail,
    big squared trigger guard, a Glock 21 magazine with its extension in the magwell ahead of the guard,
    flip-up sights, a thread protector and the side-folding stock."""
    g = gun("vector", "rifle", "ar")
    B = 14.0  # bore line
    UP = "#464a51"  # the anodised aluminium upper
    PL = "#2b2d32"  # the polymer lower and furniture
    # ------------------------------------------------ upper receiver, barrel shroud, top rail
    upc = g.box(-14, 33, 11, 21, -3, 4, UP)
    up_r = g.box(-14, 7, 11, 21, -4, -3, UP)  # the right skin, cut for the ejection port
    g.box(16, 33, 11, 21, -4, -3, UP)
    g.box(7, 16, 11, 13, -4, -3, UP)
    g.box(7, 16, 19, 21, -4, -3, UP)
    mark(upc, "right", 7, 16, 13, 19, DARK)
    g.box(-14, 42, 21, 22, -3.5, 3.5, UP, 2)
    for sv in (3.5, -3.5):
        edge(g, -14, 42, 21.5, sv, UP, 1.2)
    for s0, s1, side in ((4, 4.5, "left"), (-4.5, -4, "right")):  # the raised panels at the rear of the upper
        pnl = g.box(-12.5, 5, 13, 19.5, s0, s1, shade(UP, 1.08), 2)
        mark(pnl, side, -12.5, 5, 19, 19.5, shade(UP, 1.3))
        g.box(-12.5, 5, 12, 13, s0 - (0 if side == "left" else 0), s1, shade(UP, 0.9), 1)
    g.box(5, 7, 13, 19.5, -4.8, -4, shade(UP, 1.1), 2)  # brass deflector behind the port
    for s0, s1 in ((4, 4.4), (-4.4, -4)):  # the lip along the top of the upper under the rail
        g.box(-13, 33, 20, 21, s0, s1, shade(UP, 1.15), 1)
        g.box(7, 33, 11, 11.8, s0, s1, shade(UP, 0.85), 1)  # and the step along its foot
    g.box(16, 17, 13, 19, -4.5, -4, shade(UP, 0.9), 1)  # the port's front lip
    g.box(24, 28, 12.2, 14.2, -4.8, -4, shade(UP, 1.1), 1)  # the catch the folded stock clips onto
    g.box(25, 27, 12.6, 13.8, -5.4, -4.8, SILVER, 1)
    for f in (-12, 3):  # the top rail's end screws
        stud(g, f, 21.5, 3.5, "left", shade(SILVER, 0.7), 0.8)
        stud(g, f, 21.5, -3.5, "right", shade(SILVER, 0.7), 0.8)
    g.teeth_rail(-13, 42, 22, -3, 3)
    shroud = slotted(g, 33, 42, 10, 21, -3.3, 3.3, UP, [(12, 14, [(34.5, 37), (38.5, 41)]),
                                                         (16, 18, [(34.5, 37), (38.5, 41)])])
    for sv in (3.3, -3.3):
        edge(g, 33, 42, 10.5, sv - (0.5 if sv > 0 else -0.5), UP, 0.8)
        edge(g, 33, 42, 20.5, sv - (0.5 if sv > 0 else -0.5), UP, 1.2)
    g.box(41.5, 42.5, 10.5, 20.5, -2.8, 2.8, shade(UP, 0.85), 2)  # the front face
    for side, sv in (("left", 4), ("right", -4)):  # the screws holding the upper to the lower
        for f, u in ((-11, 12.5), (30, 12.5)):
            stud(g, f, u, sv, side, shade(SILVER, 0.7), 0.9)
    left = upc
    roll_mark(left, "left", -9, 3, 18.5, shade(UP, 1.6))  # KRISS USA  VECTOR SMG
    roll_mark(left, "left", -8, -1, 17, shade(UP, 1.45))  # CAL .45 ACP
    # side rail on the right of the shroud, sling point on the left
    side_rail(g, 34, 41.5, 15, -3.3, "right", UP)
    qd_cup(g, 36, 12, 3.3, "left", UP)
    qd_cup(g, 24.5, 0, 4.2, "left", PL)  # and one on the housing
    # ------------------------------------------------ polymer lower: trigger housing, magwell, Super V housing
    low = g.box(-6, 27, 3, 11, -4.2, 4.2, PL)
    g.box(-14, -4, 4.5, 11, -4, 4, PL)  # the tail under the stock hinge
    g.box(-14.5, -14, 11, 21.5, -3.6, 3.6, shade(UP, 0.85), 2)  # the end plate the hinge bolts to
    g.box(-14, -10, 9, 11.5, -4.2, 4.2, PL, 2)
    loop(g, -13, -9.5, 6, 8.5, 4, 5, STEEL)  # rear sling loop
    for s0, s1, side in ((4.2, 4.6, "left"), (-4.6, -4.2, "right")):  # the raised panel round the selector
        pn = g.box(-5, 11, 4, 10, s0, s1, shade(PL, 1.1), 2)
        mark(pn, side, -5, 11, 9.5, 10, shade(PL, 1.35))
    edge(g, -14, -4, 5, 3.6, PL, 0.8)
    edge(g, -14, -4, 5, -3.6, PL, 0.8)
    edge(g, -6, 11.5, 3.5, 3.7, PL, 0.8)
    edge(g, -6, 11.5, 3.5, -3.7, PL, 0.8)
    for side in ("left", "right"):
        mark(low, side, -6, 27, 10.4, 11, shade(PL, 0.7))  # the seam with the upper
    well = g.box(11.5, 21, -4, 3, -3.6, 3.6, PL)
    g.bevel(11, 21.5, -5.5, -3.5, -4.3, 4.3, PL, 0.8)  # flared mouth
    # Super V housing: the block ahead of the well, its underside slanting up from the well to the shroud
    vh = g.box(21, 27, -5.5, 11, -4.2, 4.2, PL)
    slant = g.box(21, 40, -5.5, -1, -4.2, 4.2, PL, tilt=45, pivot=(21, -5.5))
    g.box(27, 33, 3, 11, -4.2, 4.2, PL)
    g.box(27, 34, 8, 11, -3.3, 3.3, PL)
    for s0, s1, side in ((4.2, 4.7, "left"), (-4.7, -4.2, "right")):  # the raised V on each side
        g.box(23, 38, -3.2, -2, s0, s1, shade(PL, 1.15), 1, tilt=45, pivot=(21, -5.5))
        g.box(21.8, 23, -4.5, 9.5, s0, s1, shade(PL, 1.15), 1)
        g.box(23, 31, 9.5, 10.5, s0, s1, shade(PL, 1.15), 1)
        mark(vh, side, 23, 27, 6, 9, shade(PL, 0.8))
    for f in (12.5, 14.5, 16.5, 18.5):  # grip ribs down the sides of the well
        for s0, s1 in ((3.6, 4.1), (-4.1, -3.6)):
            g.box(f, f + 1, -3.5, 2.5, s0, s1, shade(PL, 1.12), 1)
    g.teeth_rail(34.5, 41.5, 10, -2.5, 2.5, UP, down=True)  # short lower rail
    for f in (35.5, 40):
        pins(g, f, 9.5, 2.5, size=0.8)
    g.box(41, 42, 7, 10, -2.5, 2.5, UP, 1)  # the rail's front stop
    # big squared trigger guard and trigger
    g.box(0, 11.5, -2, -0.8, -1.4, 1.4, PL, 2)
    g.box(10.5, 11.8, -2, 3, -1.4, 1.4, PL, 2)
    g.box(-1.5, 1, -2, 3, -1.4, 1.4, PL, 2, tilt=-14, pivot=(0, 3))
    g.box(9.5, 11, -1.2, 0, -1.4, 1.4, PL, 1, tilt=40, pivot=(10.5, -0.8))  # the rounded inner corner
    g.box(0.5, 2, -1.2, 0, -1.4, 1.4, PL, 1, tilt=-40, pivot=(1, -0.8))
    g.box(4, 5, 1, 3, -0.5, 0.5, STEEL, 1)
    g.box(4, 5, -0.5, 1.5, -0.5, 0.5, STEEL, 1, tilt=18, pivot=(4.5, 1.5))
    # magazine release paddle at the front of the guard, bolt catch, ambidextrous safety, push pins
    g.box(9.4, 10.5, -0.8, 2.5, -1, 1, shade(PL, 1.25), 1)
    disc(g, 12.5, 1.5, 3.6, 4.4, 1.0, shade(PL, 1.3))  # ambidextrous magazine release buttons
    disc(g, 12.5, 1.5, -4.4, -3.6, 1.0, shade(PL, 1.3))
    g.box(4, 5.5, 1.6, 3, -0.6, 0.6, SILVER, 1)  # the flat trigger shoe
    g.box(7, 10, 5, 6.5, -5, -4.2, shade(PL, 1.2), 1)  # bolt catch, both sides
    g.box(7, 10, 5, 6.5, 4.2, 5, shade(PL, 1.2), 1)
    lines(g.box(7.5, 9.5, 4.2, 5.2, 4.2, 5, shade(PL, 1.2), 1), "left", 7.5, 9.5, 4.2, 5.2, 1, shade(PL, 0.7), vertical=True)
    for sv, side in ((4.2, "left"), (-4.2, "right")):
        d = 1 if side == "left" else -1
        disc(g, -2, 8, sv, sv + 0.8 * d, 1.5, shade(PL, 1.1)) if d > 0 else disc(g, -2, 8, sv - 0.8, sv, 1.5, shade(PL, 1.1))
        s0, s1 = sorted((sv + 0.6 * d, sv + 1.6 * d))
        g.box(-6, -2, 7.4, 8.6, s0, s1, shade(PL, 1.25), 1, tilt=-20, pivot=(-2, 8))  # lever on SAFE
    engrave(low, "left", 1, 9.5, ["x"], WHITE)  # S
    engrave(low, "left", -1.5, 5.5, ["x"], RED)  # F
    for f, u in ((-11, 8), (24.5, 8.5)):  # takedown pins
        disc(g, f, u, 4.2, 5, 1.0, shade(STEEL, 0.9))
        disc(g, f, u, -5, -4.2, 1.0, shade(STEEL, 0.9))
    for f, u in ((2, 6), (6.5, 7)):
        pins(g, f, u, 4.2, size=0.8)
    # pistol grip with its beavertail
    grip = g.pistol_grip(-6.5, 1.5, 3, 15, 6, PL, angle=14)
    g.box(-9.5, -5, 2, 4.5, -2.8, 2.8, PL, 2, tilt=-8, pivot=(-5, 3))
    g.box(-7.6, -5.8, -9, -1, -3.4, 3.4, PL, 2, tilt=-14, pivot=(-2.5, 3))  # palm swell
    # ------------------------------------------------ bolt (in the port) and the left-side charging handle
    g.part("bolt", 11, 16)
    bb = g.box(7.5, 15.5, 13.5, 18.5, -3.6, -2.6, STEEL, 2, bone="bolt")
    mark(bb, "right", 13, 15.5, 13.5, 18.5, shade(STEEL, 1.25))  # breech face
    mark(bb, "right", 13.5, 14.5, 15, 17, DARK)  # extractor
    g.box(9, 12, 14, 15, -3.9, -3.4, shade(STEEL, 0.8), 1, bone="bolt")  # the bolt's guide rib
    mark(upc, "left", 17, 30.5, 15.5, 16.5, DARK)  # the charging slot
    g.part("charging_handle", 28.5, 16, 5)
    g.use("charging_handle")
    g.box(27, 30, 15.2, 16.8, 3.6, 5, STEEL, 1)
    g.box(27.5, 30, 14.8, 17.2, 5, 7, shade(UP, 1.2), 1)  # the folding handle, open
    g.box(28, 29.5, 15.3, 16.7, 7, 7.6, shade(UP, 1.3), 1)
    g.use("frame")
    # ------------------------------------------------ barrel and muzzle thread
    g.rod(40, 44, B, 0, 1.7, STEEL)
    g.rod(42.5, 43.2, B, 0, 2.2, shade(UP, 0.9))  # the barrel nut at the shroud's face
    g.muzzle = (47.5, B)
    # ------------------------------------------------ Glock 21 magazine with its extension
    MF0, MTOP, MD, MW = 13, 8, 6.5, 4.6
    mag_bones(g, MF0 + MD / 2, MTOP)
    mb = g.box(MF0, MF0 + MD, -14, MTOP, -MW / 2, MW / 2, PL)
    for sv in (MW / 2 - 0.6, -MW / 2 + 0.6):  # the rounded front edges (upright chamfers)
        rbox(g, MF0 + MD - 1.1, MF0 + MD - 0.1, -14, MTOP, sv - 0.5, sv + 0.5, shade(PL, 1.12), 1, 0.2,
             (0.0, 0.0, 45.0), (MF0 + MD - 0.6, -3, sv))
    for side in ("left", "right"):
        mark(mb, side, MF0 + 0.5, MF0 + 1, -13, -4, shade(PL, 0.75))
        for u in (-12, -10, -8, -6):  # the round-count holes down the back
            mark(mb, side, MF0 + 0.5, MF0 + 1.5, u, u + 0.8, DARK)
    g.box(MF0 + MD - 0.4, MF0 + MD + 0.2, -13, 2, -1.2, 1.2, shade(PL, 1.1), 1)  # the front rib
    ext = g.box(MF0 - 0.3, MF0 + MD + 0.3, -19, -14, -MW / 2 - 0.3, MW / 2 + 0.3, shade(PL, 1.08), 3)  # extension
    for side in ("left", "right"):
        lines(ext, side, MF0 + 0.5, MF0 + MD - 0.5, -18, -15, 1.5, shade(PL, 0.75))
    g.box(MF0 - 0.6, MF0 + MD + 0.6, -14.6, -13.8, -MW / 2 - 0.6, MW / 2 + 0.6, shade(PL, 1.15), 1)  # its collar
    bp = g.bevel(MF0 - 0.8, MF0 + MD + 0.8, -20.5, -19, -MW / 2 - 0.6, MW / 2 + 0.6, shade(PL, 0.8), 0.5)
    g.box(MF0 + MD, MF0 + MD + 1.3, -20.5, -19.5, -1.5, 1.5, shade(PL, 0.8), 1)  # the lip of the base plate
    g.box(MF0 + 1, MF0 + MD - 1, MTOP, MTOP + 1, -MW / 2, -MW / 2 + 1, PL, 1)  # feed lips and the top round
    g.box(MF0 + 1, MF0 + MD - 1, MTOP, MTOP + 1, MW / 2 - 1, MW / 2, PL, 1)
    cartridge(g, MF0 + 0.8, MTOP + 0.6, 0, MD - 1.5, 1.1)
    g.mag_profile = dict(f0=MF0 + MD / 2 - 5, top=MTOP, width=MW, segs=[(0, MTOP + 19)], color=PL,
                         kind="smg_straight")
    # ------------------------------------------------ mounts and factory parts
    g.use("frame")
    g.mount("optic", 12, 25, length=40)
    g.use("def_optic")  # flip-up sights, up
    g.box(-11, -5, 25, 26.5, -3, 3, UP, 2)
    for s0, s1 in ((1.8, 3), (-3, -1.8)):
        g.box(-10, -6, 26.5, 30.5, s0, s1, UP, 2)
    g.box(-9, -7, 26.5, 29.5, -1.8, 1.8, UP, 2)
    ap = g.box(-9, -7, 29.5, 31, -1.2, 1.2, UP, 1)
    end_dot(ap, DARK)
    disc(g, -6, 26, 3, 3.8, 0.9, SILVER)
    for s0, s1 in ((1.8, 3), (-3, -1.8)):
        g.box(-9.5, -6.5, 30.5, 31, s0, s1, shade(UP, 1.15), 1)
    disc(g, -8, 28, -4, -3, 1.0, UP)  # windage drum
    disc(g, -8, 28, 3, 4, 1.0, UP)  # and its lock on the left
    g.box(-11, -10, 25, 26, -3.6, 3.6, shade(UP, 0.9), 1)  # the rail clamp
    g.box(35, 40.5, 25, 26.5, -3, 3, UP, 2)
    for s0, s1 in ((1.6, 2.8), (-2.8, -1.6)):
        g.box(36, 39.5, 26.5, 30.5, s0, s1, UP, 2)
    g.box(36, 39.5, 26.5, 28, -1.6, 1.6, UP, 2)
    g.box(37.2, 38.2, 28, 31, -0.5, 0.5, DARK, 1)  # post
    disc(g, 40, 26, 3, 3.8, 0.9, SILVER)
    for s0, s1 in ((1.6, 2.8), (-2.8, -1.6)):
        g.box(36.5, 39, 30.5, 31, s0, s1, shade(UP, 1.15), 1)
    g.box(39.5, 40.5, 25, 26, -3.6, 3.6, shade(UP, 0.9), 1)
    disc(g, 37.7, 27.2, -3.6, -2.8, 0.8, UP)  # elevation screw
    g.use("frame")
    g.mount("muzzle", 44, B, bore=1.7)
    g.use("def_muzzle")  # knurled thread protector
    g.rod(47, 47.5, B, 0, 1.8, shade(BLACK, 1.2))
    bore(g, 47.6, B, 0.9)
    for c in g.rod(44, 47, B, 0, 2.1, BLACK):
        for f in (44.5, 45.5, 46.5):
            for side in ("right", "left", "up", "down"):
                mark(c, side, f, f + 0.5, c.ext[2], c.ext[3], DARK, c.ext[4], c.ext[5])
    g.use("frame")
    g.mount("underbarrel", 38, 7, length=7, default=False)
    g.mount("side", 38, 15, -6.3, length=7, default=False)
    # stock hinge (stays on the gun)
    g.box(-16, -14, 13, 21, -3.2, 3.2, UP, 2)
    for u in (14, 17, 20):
        g.box(-17, -16, u - 1, u + 0.5, -4, -2.5, shade(UP, 1.15), 1)
    g.rod(-17, -16, 17, -3.2, 0.5, SILVER)
    disc(g, -15, 19.5, 3.2, 4, 0.8, SILVER)  # the folding release
    g.mount("stock", -16, 17)
    g.use("def_stock")  # side-folding stock, open
    g.box(-19, -16, 13.5, 20.5, -2.8, 2.8, PL, 2)
    for u in (15.5, 18.5):  # the stock's hinge knuckles between the receiver's
        g.box(-17, -16, u - 1, u + 0.5, -4, -2.5, shade(UP, 1.0), 1)
    top = g.box(-45, -18, 16, 20, -2.2, 2.2, PL)
    for side in ("left", "right"):
        for f in (-40, -34, -28):
            mark(top, side, f, f + 4, 17, 19, DARK)  # the lightening slots
    g.box(-44, -19, 19.5, 20.5, -1.6, 1.6, shade(PL, 1.15), 1)  # cheek ridge
    g.box(-44, -16, 4, 6.5, -1.8, 1.8, PL, tilt=17.5, pivot=(-44, 5.25))  # the brace up to the hinge
    g.box(-43, -40, 3, 7, -2.2, 2.2, PL, 2)  # its foot on the butt
    disc(g, -41.5, 5, -2.6, 2.6, 0.8, SILVER)  # and its pin
    g.box(-20, -17, 12, 14, -2, 2, PL, 2)
    disc(g, -18, 19, 2.8, 3.5, 0.8, SILVER)  # the latch button
    qd_cup(g, -45, 17, 3, "left", UP)
    qd_cup(g, -45, 17, -3, "right", UP)
    edge(g, -43, -18, 20, 1.7, PL, 1.2, k=0.8)
    edge(g, -43, -18, 20, -1.7, PL, 1.2, k=0.8)
    butt = g.box(-47, -43, 2, 20.5, -3, 3, PL)
    for side in ("left", "right"):
        mark(butt, side, -46, -44, 4, 18, shade(PL, 0.8))
    pad = g.box(-49, -47, 1.5, 21, -3.2, 3.2, RUBBER, 2)
    g.box(-48.5, -45, 21, 22, -2.6, 2.6, PL, 2)  # the cap over the butt
    for side in ("left", "right"):
        lines(pad, side, -49, -47, 2, 20.5, 1.5, shade(RUBBER, 1.6))
    g.box(-46, -43, 2, 4, -1.5, 1.5, DARK, 1)  # sling slot in the toe
    g.box(-44, -42, 13.5, 20.5, -2.4, 2.4, PL, 2)  # the length-adjust collar
    stud(g, -43, 17, 2.4, "left", SILVER, 0.8)
    g.use("frame")
    return g
