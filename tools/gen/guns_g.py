"""AK-74M (5.45x39mm), H&K HK416 (5.56x45mm) and KRISS Vector (.45 ACP).

Built after the real guns in the kit's (f, u, s) frame (see kit.py) to the same standard as guns_b.py's M4A1 and
AKM: real relief for anything that stands proud, painted marks for engravings and markings."""
from __future__ import annotations

import math

from gunbase import *  # noqa: F401,F403
from gunbase import cartridge, gun, knurl, mag_bones, mag_lips, qd_cup, roll_mark, sling_swivel
from guns_a import engrave, side_rail
from guns_b import (bore, cap_bevel, curve_mag, disc, edge, end_dot, knob, lines, loop, on_seg, pins, slotted, soften,
                    stud)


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


def hk416():
    g = gun("hk416", "rifle", "ar")
    g.bevel(-8, 30, 8, 18, -4, 4, BLACK, 1)
    g.part("bolt", 9, 13)
    g.part("charging_handle", 20, 15, -5)
    g.muzzle = (78.0, 13.5)
    mag_bones(g, 13, 2)
    g.box(8, 18, -10, 2, -3, 3, BLACK)
    g.mag_profile = dict(f0=8, top=2, width=6, segs=[(0, 8), (1, 6), (3, 6)], color=BLACK, kind="rifle")
    g.mount("optic", 8, 19, length=24)
    g.mount("muzzle", 72, 13.5, bore=2.2)
    g.mount("underbarrel", 40, 8, length=14, default=False)
    g.mount("side", 40, 13.5, 4.5, length=10, default=False)
    g.mount("stock", -8, 13)
    g.use("frame")
    return g


def vector():
    g = gun("vector", "rifle", "ar")
    g.bevel(-8, 30, 8, 18, -4, 4, POLY, 1)
    g.part("bolt", 9, 13)
    g.part("charging_handle", 20, 15, -5)
    g.muzzle = (78.0, 13.5)
    mag_bones(g, 13, 2)
    g.box(8, 18, -10, 2, -3, 3, BLACK)
    g.mag_profile = dict(f0=8, top=2, width=6, segs=[(0, 8), (1, 6), (3, 6)], color=BLACK, kind="rifle")
    g.mount("optic", 8, 19, length=24)
    g.mount("muzzle", 72, 13.5, bore=2.2)
    g.mount("underbarrel", 40, 8, length=14, default=False)
    g.mount("side", 40, 13.5, 4.5, length=10, default=False)
    g.mount("stock", -8, 13)
    g.use("frame")
    return g
