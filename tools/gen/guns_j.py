"""PP-19 Bizon (9x19mm, 64-round helical magazine) and Milkor M32 MGL (six-shot 40x46mm revolving launcher), with
the 40x46mm grenade cartridge both the M32 and its ammunition icon use.

Built after the real weapons in the kit's (f, u, s) frame (see kit.py) to the standard of guns_g.py and guns_h.py:
real relief for what stands proud, painted marks for engravings, flat parts for the smallest bits. One unit is
about 6.6 mm, as on the other guns (a 12-gauge shell is 3 units across, an AK receiver 40 units long)."""
from __future__ import annotations

import math

from gunbase import *  # noqa: F401,F403
from gunbase import gun, mag_bones, roll_mark
from guns_a import side_rail
from guns_b import bore, cap_bevel, disc, edge, lines, loop, pins, soften, stud
from guns_c import cone, hi, pipe, ribbed, scyl, vcyl
from modelkit import rgba

ANOD = "#2b2d31"       # black anodised aluminium
MAGC = "#2c2e31"       # the Bizon's glass-filled polyamide magazine
CASE_AL = "#a9adb0"    # 40 mm aluminium cartridge case
GREN_OD = "#5a6237"    # olive projectile body
GREN_GOLD = "#b99a3c"  # the gold ogive and fuze


# =========================================================================== shared pieces

def _flat(g, f0, f1, u0, u1, s0, s1, color, **kw):
    """g.flat with any colour (the palette wants '#rrggbb'; shade() gives a tuple)."""
    r, gg, b, _a = rgba(color)
    return g.flat(f0, f1, u0, u1, s0, s1, f"#{r:02x}{gg:02x}{b:02x}", **kw)


def tbar(g, fa, ua, fb, ub, s, w, color, noise=2, bone=None):
    """A square bar w units thick from (fa, ua) back to (fb, ub) (fb < fa): a stock strut or tube at an angle."""
    length = math.hypot(fa - fb, ua - ub)
    ang = math.degrees(math.atan2(ua - ub, fa - fb))
    c = g.box(fa - length, fa, ua - w / 2, ua + w / 2, s - w / 2, s + w / 2, color, noise, tilt=ang,
              pivot=(fa, ua, s), bone=bone)
    c.front.vline(c.front.w // 2, shade(color, 1.3))  # a lit line along the top of the round tube
    return c


def solid(g, f0, f1, cu, cs, r, color, n=16, bone=None, noise=2):
    """A solid round bar that stays round when large: a pipe of n flat wall segments (a true polygon) closed by a
    core rod small enough that its corners stay inside. The kit's rod is a star of turned squares whose corners
    reach r * 1.41, fine for thin bars but a gear for a magazine or a cylinder. Returns (wall segments, core)."""
    core_r = 0.68 * r
    t = math.ceil(r - core_r + 0.2)
    wall = pipe(g, f0, f1, cu, cs, r, t, color, n=n, inner=None, noise=noise, bone=bone)
    core = g.rod(f0, f1, cu, cs, core_r, color, noise, bone=bone)
    for c in core:
        for face in (c.top, c.bottom):
            face.fill(shade(color, 0.92))
    return wall, core


def round_40mm(g, f, u, s=0.0, bone=None, parts="all"):
    """A 40x46mm low-velocity grenade cartridge lying along f, its base at f: aluminium case with the rim,
    extractor groove and primer, the copper rotating band, the olive projectile body with its yellow HE band and
    the gold ogive nose with the fuze. 40 mm across (r 3 units); the case is 46 mm (7 units) long and the whole
    round, as in life, about 100 mm (15 units). `parts`: "all" the whole round; "head" only the case head (the
    back of a loaded chamber); "nose" only the ogive and fuze (the front of a loaded chamber)."""
    out = []
    if parts in ("all", "head"):
        out += pipe(g, f, f + 0.6, u, s, 3.15, 1, shade(CASE_AL, 0.9), n=12, inner=None, bone=bone)  # rim
        core = g.rod(f, f + (7 if parts == "all" else 0.6), u, s, 2.1, CASE_AL, bone=bone)  # the case head's face
        for c in core:
            c.bottom.fill(shade(CASE_AL, 0.95))
        out += core
        if hi():
            out.append(_flat(g, f - 0.15, f + 0.85, u - 0.6, u + 0.6, s - 0.6, s + 0.6, shade(BRASS, 0.9),
                             inflate=-0.1, bone=bone))  # primer
    if parts == "all":
        out += pipe(g, f + 0.6, f + 1.2, u, s, 2.75, 1, shade(CASE_AL, 0.62), n=12, inner=None, bone=bone)  # groove
        for c in pipe(g, f + 1.2, f + 7, u, s, 3.0, 1, CASE_AL, n=12, inner=None, bone=bone):  # case
            mark(c, "up", f + 6.2, f + 6.6, 0, 0, shade(CASE_AL, 0.78), c.ext[4], c.ext[5])  # the crimp
            out.append(c)
        out += pipe(g, f + 7, f + 7.7, u, s, 3.05, 1, COPPER, n=12, inner=None, bone=bone)  # rotating band
        for c in pipe(g, f + 7.7, f + 10.5, u, s, 2.95, 1, GREN_OD, n=12, inner=None, bone=bone):  # body
            mark(c, "up", f + 9.2, f + 9.8, 0, 0, "#d4b93c", c.ext[4], c.ext[5])  # yellow HE band
            out.append(c)
        out += g.rod(f + 7, f + 10.5, u, s, 2.0, GREN_OD, bone=bone)
    if parts in ("all", "nose"):
        out += cone(g, f + 10.5, f + 12.6, u, s, 2.95, 2.25, 1, GREN_GOLD, n=12, inner=None, bone=bone)  # ogive
        out += cone(g, f + 12.6, f + 14.2, u, s, 2.25, 1.0, 1, shade(GREN_GOLD, 0.95), n=12, inner=None, bone=bone)
        out += g.rod(f + 10.5, f + 13.8, u, s, 1.6, shade(GREN_GOLD, 0.9), bone=bone)
        out += g.rod(f + 14.0, f + 14.7, u, s, 0.9, shade(GREN_GOLD, 0.8), bone=bone)  # fuze nose
        out.append(_flat(g, f + 14.6, f + 15.2, u - 0.4, u + 0.4, s - 0.4, s + 0.4, shade(SILVER, 0.8), bone=bone))
    return out


# =========================================================================== PP-19 Bizon

def helical_mag(a, profile, scale_len=1.0, color=None):
    """A helical magazine (the Bizon's) drawn from its mag_profile in the frame of the magazine attachment's
    mount (At: the mount is at the cylinder's rear end f0 on its axis `top`). A longer helix (scale_len > 1)
    grows forward and a little fatter."""
    p = profile
    col = color or p["color"]
    k = scale_len - 1.0
    L = p["length"] * (1 + 0.5 * k)
    r = p["radius"] * (1 + 0.12 * k)
    g, m, bone = a.g, a.m, a.bone
    F, U = m["f"], m["u"]
    _helix(g, F, U, L, r, col, bone)
    a.box(-0.5, 6.5, 0, p["radius"] + 1.5, -3.2, 3.2, col)  # the feed tower up into the receiver
    a.box(-1, 0, 1, 4, -1.5, 1.5, shade(col, 1.15), 1)  # the catch lug the paddle holds


def _helix(g, F, U, L, r, col, bone=None):
    """The body of a helical magazine from F (rear) to F + L on the axis at U: end caps, ribbed body, the moulded
    hoops, the spine underneath, the front boss and the latch hook."""
    dark = shade(col, 0.78)
    solid(g, F, F + 1.5, U, 0, r + 0.3, dark, bone=bone)  # rear cap
    wall, core = solid(g, F + 1.5, F + L - 2.5, U, 0, r, col, bone=bone)
    for c in wall:
        for y in range(1, c.front.h, 4):
            c.front.hline(y, shade(c.front.get(0, y), 0.8))  # the fine ribs between the hoops
    f = F + 5.0
    while f + 1 < F + L - 3:
        pipe(g, f, f + 1, U, 0, r + 0.35, 1, shade(col, 1.15), n=16, inner=None, bone=bone)  # moulded hoops
        f += 5.0
    g.box(F + 3, F + L - 3, U - r - 0.7, U - r + 0.5, -1, 1, shade(col, 0.9), 2, bone=bone)  # spine underneath
    solid(g, F + L - 2.5, F + L, U, 0, r + 0.35, dark, bone=bone)  # front cap
    g.rod(F + L, F + L + 0.8, U, 0, 1.6, shade(col, 1.25), bone=bone)  # its centre boss
    g.box(F + L - 3, F + L - 0.5, U + r - 0.5, U + r + 1.5, -1.5, 1.5, dark, 1, bone=bone)  # the front latch hook


def bizon():
    """PP-19 Bizon-2: the AKS-74U-derived stamped receiver with the ejection port showing the bolt, the AK safety
    lever, the charging handle on the right of the carrier, the ribbed dust cover with a low rail on top, the
    tangent rear sight block; the short barrel with its collar, side-rail clamp and the front sight block with the
    hooded post and the lug the magazine hooks into; the 64-round helical magazine under the barrel as the
    fore-end (feed tower at its rear under the receiver, ribbed body, front cap); AK pistol grip, trigger guard
    and magazine release paddle; the slant compensator; and the side-folding tubular stock with its butt plate."""
    g = gun("bizon", "rifle", "ar")
    B = 12.0              # bore line
    RCV = BLUED
    PL = "#2f3134"        # black polymer grip
    # ------------------------------------------------ stamped receiver (AKS-74U pattern, no magazine well)
    core = g.box(-10, 28, 4, 16, -3, 3, RCV)
    mark(core, "right", 8, 20, 12, 15.5, DARK)  # the inside of the ejection port
    for s0, s1, side in ((3, 4, "left"), (-4, -3, "right")):
        if side == "left":
            top = g.box(-10, 28, 9, 15, s0, s1, RCV)
        else:
            top = g.box(-10, 8, 9, 15, s0, s1, RCV)
            g.box(20, 28, 9, 15, s0, s1, RCV)
            g.box(8, 20, 9, 12, s0, s1, RCV)
        low = g.box(-10, 28, 4, 9, s0, s1, RCV)
        dim = g.box(13, 20, 5.5, 8.5, s0 - 0.5 if side == "left" else s0 + 0.5,
                    s1 - 0.5 if side == "left" else s1 + 0.5, shade(RCV, 0.82), 2)  # the dimple over the feed tower
        mark(dim, side, 13, 20, 8, 8.5, shade(RCV, 0.65))
        mark(low, side, -10, 28, 4, 4.5, shade(RCV, 0.75))
        if side == "left":
            roll_mark(top, side, -8, 3, 10.5, shade(RCV, 1.5))  # the arsenal mark and serial
            roll_mark(top, side, -8, -1, 13, shade(RCV, 1.4))
        else:
            mark(top, side, 0, 1, 12.5, 13.5, WHITE)  # AB / OD under the lever
            mark(top, side, 2.5, 3.5, 11, 12, WHITE)
    g.box(-10, 8, 15, 16, -3.6, 3.6, shade(RCV, 1.1), 2)  # rolled top edges the cover rides on
    g.box(20, 28, 15, 16, -3.6, 3.6, shade(RCV, 1.1), 2)
    g.box(8, 20, 15, 16, -1, 3.6, shade(RCV, 1.1), 2)
    g.box(23, 28, 3, 4, -3.5, 3.5, RCV, 2)  # front trunnion foot
    for f, u in ((24, 5.5), (26.5, 5.5), (25.5, 7.5), (21.5, 5.5), (10, 5.5), (10, 8), (-8, 6.5), (-8, 11), (11.5, 11)):
        pins(g, f, u, 4, shade(RCV, 1.7), 1.0)  # rivets
    for f, u in ((-3, 8.5), (1.5, 7.5)):  # trigger and hammer axis pins
        stud(g, f, u, 4, "left", shade(SILVER, 0.7), 1.0)
        stud(g, f, u, -4, "right", shade(SILVER, 0.7), 0.8)
    # trigger guard, magazine release paddle at its front, trigger
    g.box(-2, 9.5, -1, 0, -1, 1, RCV, 2)
    g.box(-3, -1, -0.5, 4, -1, 1, RCV, 2, tilt=-18, pivot=(-2, 4))
    g.box(8.5, 10, -1, 4, -1, 1, RCV, 2)
    g.box(9.5, 11.5, -1.5, 3, -1.8, 1.8, shade(RCV, 1.15), 1)  # release paddle
    g.box(10.6, 11.6, 2, 4, -1, 1, shade(RCV, 1.1), 1)
    pins(g, 9.2, 2.5, 1, size=0.8)
    g.box(1, 2, 1.5, 4, -0.5, 0.5, RCV, 1)
    g.box(1, 2, -0.2, 1.8, -0.5, 0.5, RCV, 1, tilt=20, pivot=(1.5, 1.8))
    # the AK safety lever on the right, pushed down to fire
    disc(g, 1.5, 10.5, -4.6, -4, 1.6, shade(RCV, 1.15))
    lev = g.box(1.5, 20, 10, 11.5, -4.6, -4, shade(RCV, 1.15), 1, tilt=-5, pivot=(1.5, 10.75))
    mark(lev, "right", 14, 18, 10, 11.5, shade(RCV, 1.3))
    g.box(18.5, 20, 8.2, 10.4, -5.1, -4.1, shade(RCV, 1.15), 1, tilt=-5, pivot=(1.5, 10.75))
    g.box(-1, 2.5, 7.5, 9.5, -5.2, -4.2, shade(RCV, 1.2), 1, tilt=-20, pivot=(1.5, 10))  # finger tab
    # AK pistol grip (polymer, ribbed) with its screw
    grip = g.pistol_grip(-10, -2.5, 4, 14, 5.5, PL, angle=18, stipple=False)
    for side in ("left", "right"):
        lines(grip, side, -10, -2.5, -9, 3, 2, shade(PL, 1.35))
    for y in range(1, grip.top.h, 2):
        grip.top.hline(y, shade(PL, 0.6))
    g.box(-11.5, -9.5, 0, 4, -2, 2, PL, 2, tilt=-18, pivot=(-6, 4))  # palm swell
    stud(g, -6.5, -9.2, -2.75, "right", shade(SILVER, 0.7), 0.9)
    # ------------------------------------------------ ribbed dust cover with a low rail on top
    g.bevel(-10, 27, 16, 19.5, -3.5, 3.5, RCV, 1.2)
    for f in (-8, -5, -2, 1, 4, 7, 10, 13, 16, 19, 22):
        g.box(f, f + 1, 18.6, 19.6, -2.6, 2.6, shade(RCV, 1.12), 1, inflate=0.2)  # the stamped ribs across
    g.box(-11, -10, 16.5, 18.5, -1, 1, SILVER, 1)  # recoil spring guide button
    g.box(-10.5, -10, 15.5, 19, -2.5, 2.5, RCV, 2)
    g.box(-7, 25, 19.5, 20.5, -2, 2, ANOD, 2)  # the rail's base
    f = -7.0
    while f + 2 <= 25:
        g.box(f, f + 2, 20.5, 21.5, -2.5, 2.5, shade(ANOD, 1.1), 1)  # its teeth
        f += 3
    if hi():
        for f in (-5.5, 9, 23.5):
            _flat(g, f - 0.5, f + 0.5, 19.8, 20.8, 2, 2.4, shade(SILVER, 0.7))  # rail screws
            _flat(g, f - 0.5, f + 0.5, 19.8, 20.8, -2.4, -2, shade(SILVER, 0.7))
    # ------------------------------------------------ bolt carrier with the charging handle, bolt in the port
    g.part("charging_handle", 22, 13, -5)
    g.use("charging_handle")
    car = g.box(4, 17, 12.5, 15.5, -3.6, -2.6, CHROME, 2)
    mark(car, "right", 8, 13, 15, 15.5, shade(CHROME, 0.7))
    mark(car, "right", 9, 14, 12.5, 13.2, shade(CHROME, 0.8))
    g.box(20.5, 23, 13.2, 14.6, -6.5, -3.5, CHROME, 1)
    g.box(17, 20.5, 14.2, 15.5, -3.6, -2.6, CHROME, 1)
    disc(g, 22, 13.9, -9.2, -6.5, 1.5, CHROME)
    g.part("bolt", 18, 13.5)
    g.use("bolt")
    bh = g.box(16.5, 20, 12.6, 14.4, -3.7, -2.6, shade(STEEL, 1.4), 1)
    mark(bh, "right", 17.5, 19, 13.2, 14, DARK)  # extractor
    g.box(15, 16.5, 13, 14.2, -3.9, -2.8, shade(STEEL, 1.2), 1)
    g.use("frame")
    # ------------------------------------------------ rear sight block on the trunnion (the leaf is in def_optic)
    rs = g.box(28, 35, 14, 20, -3, 3, RCV)
    g.box(30, 35, 20, 21, -2.5, 2.5, RCV, 2)  # the ramp the slider rides
    mark(rs, "left", 30, 34, 15, 17, shade(RCV, 0.75))
    g.box(28, 34, 4, 14, -3.2, 3.2, RCV)  # the trunnion block round the chamber
    for f in (29.5, 33):
        pins(g, f, 15.5, 3, shade(RCV, 1.6))
        pins(g, f, 7, 3.2, shade(RCV, 1.6))
    # ------------------------------------------------ barrel, side-rail clamp, front sight block
    g.rod(34, 36, B, 0, 2.6, RCV)  # barrel collar
    for c in g.rod(36, 52, B, 0, 2.0, RCV):
        roll_mark(c, "left", 41, 45, 12.5, shade(RCV, 1.5))
    for c in g.rod(37, 44, B, 0, 2.6, ANOD):  # the clamp the side rail is on
        ribbed(c, ("down",), 2, shade(ANOD, 0.7), start=0)
    side_rail(g, 37.5, 43.5, B, 2.6, "left", ANOD)
    if hi():
        _flat(g, 39, 40, B - 3.2, B - 2.4, -1, 1, shade(SILVER, 0.7))  # clamp screws underneath
        _flat(g, 41.5, 42.5, B - 3.2, B - 2.4, -1, 1, shade(SILVER, 0.7))
    g.rod(46, 51, B, 0, 2.8, RCV)  # front sight block round the barrel
    g.box(46.5, 50.5, 5.5, 10.5, -2, 2, RCV, 2)  # its lower lug the magazine's front hook clips into
    g.box(47, 50, 4.5, 5.5, -1.2, 1.2, shade(RCV, 0.8), 1)
    g.box(46.5, 50, 14, 19, -2, 2, RCV, 2)  # tower
    for ang in (60, 100, 140, 180, -60, -100, -140):  # the hood, open at the top
        g.box(46.5, 49.5, 21 + 2.4, 21 + 3.4, -0.9, 0.9, RCV, 1, roll=ang, pivot=(0, 21, 0))
    disc(g, 48, 18.2, -2, 2, 1.0, shade(RCV, 1.2))  # windage drum
    stud(g, 50.6, 11, -2.8, "right", SILVER, 0.8)  # compensator detent
    loop(g, 47, 50, 7.5, 10, 2, 3.2, STEEL)  # front sling loop (left)
    g.rod(51, 52, B, 0, 1.8, shade(STEEL, 1.1))  # muzzle thread
    g.muzzle = (58.0, B)
    # ------------------------------------------------ the 64-round helical magazine (def_mag)
    MF0, MU, MR, ML = 12.0, -1.0, 5.5, 39.0
    mag_bones(g, MF0, MU)
    _helix(g, MF0, MU, ML, MR, MAGC)
    g.bevel(MF0 - 0.5, MF0 + 6.5, MU, 6, -3.2, 3.2, MAGC, 1)  # the feed tower up into the receiver
    g.box(MF0 - 1, MF0, MU + 1, MU + 4, -1.5, 1.5, shade(MAGC, 1.15), 1)  # the catch lug under the paddle
    if hi():
        for side, sv in (("left", 3.2), ("right", -3.2)):
            stud(g, MF0 + 3, 2.5, sv, side, shade(MAGC, 1.4), 0.9)  # the tower's rivets
        for f in (MF0 + 9, MF0 + 11, MF0 + 13):
            _flat(g, f, f + 1, MU + 0.5, MU + 1.5, 5.4, 5.9, shade(MAGC, 1.5))  # the moulded calibre mark
    g.mag_profile = dict(kind="helical", f0=MF0, top=MU, width=2 * MR, color=MAGC, length=ML, radius=MR)
    g.use("frame")
    # ------------------------------------------------ factory sights (def_optic): tangent leaf, front post
    g.mount("optic", 9, 21.5, length=30)
    g.use("def_optic")
    leaf = g.box(28.5, 35, 21, 22, -1.5, 1.5, GUNMETAL, 1, tilt=-3, pivot=(35, 21.5))
    for i, f in enumerate(range(30, 34)):
        mark(leaf, "up", f, f + 0.6, 0, 0, WHITE if i % 2 else shade(WHITE, 0.6), -0.5, 0.5)
    g.box(28.5, 30, 22, 23, -1.5, 1.5, GUNMETAL, 1)  # the notch block
    _flat(g, 29, 30, 22.5, 23, -0.5, 0.5, DARK)
    g.box(31.5, 34, 20.5, 23, -2.2, 2.2, GUNMETAL, 1)  # slider
    for s0 in (2.2, -3.2):
        _flat(g, 32, 33.5, 21, 22.5, s0, s0 + 1, SILVER)
    _flat(g, 47.5, 48.5, 18.5, 23, -0.5, 0.5, DARK)  # front post
    g.use("frame")
    # ------------------------------------------------ slant compensator (def_muzzle)
    g.mount("muzzle", 52, B, bore=2.0)
    g.use("def_muzzle")
    for c in g.rod(52, 53.5, B, 0, 2.3, RCV):
        mark(c, "right", 52.5, 53, c.ext[2], c.ext[3], DARK)  # detent notch
    g.rod(53.5, 57, B, 0, 2.4, shade(RCV, 1.1))
    g.box(57, 58.5, B - 2.4, B - 0.2, -2, 2, shade(RCV, 1.1), 2)  # the long lower lip of the slant cut
    g.box(56, 57.1, B + 0.6, B + 2.2, 0.5, 2, DARK, 0)  # the port on the upper left
    bore(g, 57.1, B, 1.0)
    g.use("frame")
    g.mount("side", 40.5, B, 5.6, length=6, default=False)
    # ------------------------------------------------ the hinge block (stays) and the side-folding tubular stock
    g.box(-14, -10, 4.5, 15.5, -3.4, 3.4, RCV, 2)
    for u in (6.5, 9.5, 12.5):  # hinge knuckles on the right (the stock folds to the right)
        g.box(-15, -14, u - 1, u + 1, -4.6, -3, shade(RCV, 1.15), 1)
    g.rod(-15, -14, 9.5, -3.8, 0.5, SILVER)
    disc(g, -12.5, 13.5, 3.4, 4.2, 1.2, shade(SILVER, 0.8))  # stock release button
    loop(g, -9, -6, 15.5, 18, -0.8, 0.8, STEEL)  # rear sling loop on the receiver
    g.mount("stock", -14, 10)
    g.use("def_stock")
    g.bevel(-18, -14, 5, 15, -3.2, 3.2, RCV, 0.8)  # front block on the hinge
    g.box(-17, -14, 5.5, 14.5, -3.6, -3.2, shade(RCV, 1.1), 1)  # hinge strap
    for c in g.rod(-46, -18, 13.5, 0, 1.2, STEEL):  # upper tube
        mark(c, "up", -40, -39, c.ext[2], c.ext[3], DARK, c.ext[4], c.ext[5])
    tbar(g, -18, 6.5, -46, -1.5, 0, 2.2, STEEL)  # lower tube, down to the toe
    g.box(-22, -18, 12.5, 14.5, -1.6, 1.6, RCV, 1)  # the tube sockets in the front block
    g.box(-22, -18, 5.5, 7.5, -1.6, 1.6, RCV, 1, tilt=16, pivot=(-18, 6.5))
    plate = g.bevel(-48.5, -45.5, -4.5, 15.5, -3, 3, RCV, 1)  # butt plate
    g.box(-46, -44.5, 11.5, 15, -2, 2, RCV, 1)  # the upper tube's socket
    g.box(-47, -44.5, -3, 0.5, -2, 2, RCV, 1)  # the lower tube's socket
    for c in plate[:2]:
        for side in ("left", "right"):
            mark(c, side, -48.5, -47.5, -4, 15, shade(RCV, 1.25))
    pad = g.box(-49.5, -48.5, -4, 15, -2.6, 2.6, RUBBER, 2)
    for side in ("left", "right"):
        lines(pad, side, -49.5, -48.5, -3, 15, 2, shade(RUBBER, 1.6))
    if hi():
        for u in (0, 11):
            _flat(g, -49.8, -48.8, u - 0.5, u + 0.5, -0.5, 0.5, shade(SILVER, 0.7))  # plate screws
        g.box(-30, -27, 12, 13, -0.5, 0.5, STEEL, 1)  # sling slot bar
    g.use("frame")
    return g


# =========================================================================== Milkor M32 MGL

def m32():
    """Milkor M32 MGL: the six-shot 40x46mm cylinder (outer shell with the spiral grooves, six chamber tubes seen
    from the front with the grenade noses in them, the ratchet ring and the case heads at the back), the rear frame
    with the breech face, pistol grip, large trigger guard, safety and the axis-pin frame latch; the front frame
    strap, the top strut the rear frame hinges on with the long Picatinny rail and the M2A1 reflex sight; the rail
    housing round the short rifled barrel with side and bottom rails, the forward grip; the collapsible stock on
    its tube with the butt pad.

    Reloading: on the real launcher the rear frame (grip and stock) unlatches and turns sideways about the top
    strut. Here the hand holds the grip, so bone `breech` is everything forward of the breech face (front frame,
    strut, rail, sight, barrel, forward grip and the cylinder, its child) and it turns about the strut's axis the
    other way, which is the same opening seen from the grip."""
    g = gun("m32", "rifle", "launcher_rear")
    MET = "#303236"       # black hard-anodised frame
    MET_L = "#3b3e43"
    CYL = "#4a4e55"       # the cylinder (bare steel, a shade lighter)
    PL = "#2a2c30"        # polymer grips and stock
    CU = 14.5             # cylinder axis
    PR = 6.5              # chamber pitch radius
    BU = CU + PR          # bore line (the top chamber fires)
    CR = 10.5             # cylinder outer radius
    CF0, CF1 = 5.5, 26.5  # cylinder rear and front faces (140 mm long)
    HU = 26.75            # the top strut's axis: the hinge
    # ------------------------------------------------ rear frame: breech face, trigger housing, grip, guard
    g.bevel(-12, 5.5, 4, 12, -3.6, 3.6, MET, 1)  # trigger housing
    rf = g.bevel(-9, 5.5, 12, 25.5, -3.8, 3.8, MET, 1)  # upper rear frame behind the cylinder (the breech face)
    g.box(-12, -9, 12, 22, -3.4, 3.4, MET, 2, tilt=-14, pivot=(-9, 12))  # its sloped back up to the stock
    g.rod(-14, -9, 20, 0, 3.0, MET)  # the stock tube's socket
    g.box(4.5, 5.5, 4.5, 25, -4.6, 4.6, MET_L, 2)  # the breech plate (face) itself
    g.rod(4.6, 5.5, BU, 0, 4.2, MET_L)  # the recoil shield round the firing chamber
    if hi():
        _flat(g, 5.2, 5.6, BU - 0.5, BU + 0.5, -0.5, 0.5, SILVER)  # firing pin hole's bushing
    for c in rf[:2]:
        for side in ("left", "right"):
            mark(c, side, -8, 4, 24.5, 25, shade(MET, 1.25))
    roll = rf[0]
    roll_mark(roll, "left", -7, 3, 21.5, shade(MET, 1.6))  # MILKOR  M32  40MM
    roll_mark(roll, "left", -7, 0, 19.5, shade(MET, 1.45))
    for side, sv in (("left", 3.8), ("right", -3.8)):
        for f, u in ((-6, 15), (2, 15), (-6, 23), (2, 23), (-9, 7), (2, 7)):
            stud(g, f, u, sv, side, shade(SILVER, 0.6), 0.9)
    # the rear frame's knuckle round the strut (the hinge), and the hinge pin's head
    for c in g.rod(-3, 4, HU, 0, 2.3, MET):
        mark(c, "up", 0, 0.5, c.ext[2], c.ext[3], DARK, c.ext[4], c.ext[5])
    g.rod(-3.8, -3, HU, 0, 1.1, SILVER)
    g.box(-3, 4, 24, HU, -2.4, 2.4, MET, 2)
    # the frame latch: the axis-pin release lever on the left at the cylinder's axis
    g.rod(4.5, 5.5, CU, 0, 2.2, MET_L)  # the axis bushing in the breech face
    g.box(-4, 5, CU - 1, CU + 1, 3.8, 4.8, shade(MET, 1.2), 1)  # latch bar
    lt = g.box(-6, -3, CU - 2, CU + 2, 3.8, 5.4, shade(MET, 1.25), 1)  # latch tab
    lines(lt, "left", -6, -3, CU - 2, CU + 2, 1, shade(MET, 0.8))
    stud(g, 3, CU, 4.8, "left", shade(SILVER, 0.7))
    # safety on the left above the grip
    disc(g, -7, 9, 3.6, 4.3, 1.5, shade(MET, 1.15))
    g.box(-7, -3, 8.5, 9.7, 4.0, 4.7, shade(MET, 1.2), 1, tilt=-25, pivot=(-7, 9))
    if hi():
        _flat(g, -9.5, -8.5, 10.5, 11.5, 3.6, 3.9, WHITE)  # S / F marks
        _flat(g, -5, -4, 11.5, 12.5, 3.6, 3.9, RED)
    # pistol grip, the big trigger guard (room for a glove), the double-action trigger
    grip = g.pistol_grip(-10, -2.5, 4, 14, 5.5, PL, angle=16)
    g.box(-11.5, -9.5, 0, 4, -2, 2, PL, 2, tilt=-16, pivot=(-6, 4))
    stud(g, -6.5, -9.2, -2.75, "right", shade(SILVER, 0.7), 0.9)
    g.box(-2, 8, -1.5, -0.3, -1.2, 1.2, MET, 2)  # guard bottom
    g.box(7, 8.5, -1.5, 4.5, -1.2, 1.2, MET, 2)  # guard front, up to the housing's tongue
    g.box(-3, -1, -1, 4, -1.2, 1.2, MET, 2, tilt=-18, pivot=(-2, 4))
    g.box(5, 9, 3, 4.5, -2.4, 2.4, MET, 1)  # the tongue under the cylinder's rear edge
    g.box(2, 3.5, 1, 4, -0.6, 0.6, SILVER, 1)  # trigger
    g.box(2, 3.5, -0.5, 1.5, -0.6, 0.6, SILVER, 1, tilt=25, pivot=(2.75, 1.5))
    if hi():
        loop(g, -11, -8, 12, 14.5, 3.4, 4.4, STEEL)  # rear sling loop (left)
    # ------------------------------------------------ collapsible stock: tube, stock body, butt pad (fixed)
    for c in g.rod(-44, -14, 20, 0, 2.1, ANOD):
        for f in range(-34, -15, 3):
            mark(c, "down", f, f + 1, c.ext[2], c.ext[3], DARK, c.ext[4], c.ext[5])  # the position holes
    for c in g.rod(-16, -14, 20, 0, 2.6, shade(ANOD, 1.15)):  # castle nut
        ribbed(c, ("up", "right", "left"), 2, shade(ANOD, 0.7), start=0)
    sb = g.bevel(-52, -34, 16.5, 23.5, -3.2, 3.2, PL, 1.2)  # the stock body round the tube
    low = g.box(-52, -38, 8, 16.5, -2.8, 2.8, PL, tilt=-10, pivot=(-38, 16.5))  # its lower leg
    soften(low, ("top",))
    for c in sb[:2]:
        for side in ("left", "right"):
            mark(c, side, -50, -36, 18, 18.5, shade(PL, 0.75))
    g.box(-37, -32, 16, 17.5, -1, 1, shade(PL, 1.2), 1)  # the adjustment latch under the tube
    g.box(-34, -32, 14.5, 16, -1, 1, shade(PL, 1.2), 1)
    pad = g.bevel(-54.5, -52, 6.5, 24.5, -3.4, 3.4, RUBBER, 1)
    for c in pad[:2]:
        for side in ("left", "right"):
            lines(c, side, -54.5, -52, 7.5, 24, 2, shade(RUBBER, 1.5))
    if hi():
        g.box(-48, -45, 10, 11, 2.8, 3.6, STEEL, 1)  # sling slot (left)
        g.box(-48, -47, 10, 13, 2.8, 3.6, STEEL, 1)
        g.box(-46, -45, 10, 13, 2.8, 3.6, STEEL, 1)
    # ------------------------------------------------ breech: everything that turns about the strut when opened
    g.part("breech", 28, HU, 0)
    g.use("breech")
    # top strut over the cylinder, the long top rail on it
    g.bevel(4, 30, 25.5, 28, -2.8, 2.8, MET, 0.8)
    g.rod(4, 5, HU, 0, 2.3, MET)  # the strut's front knuckle against the rear frame's
    g.box(-4.5, 45, 28, 29, -2, 2, MET_L, 2)
    tf = -4.5
    while tf + 2 <= 45:
        g.box(tf, tf + 2, 29, 31, -2.6, 2.6, shade(MET_L, 1.08), 1)  # rail teeth
        tf += 3
    g.box(-4.5, 45, 28.6, 29.6, -2.6, 2.6, shade(MET_L, 0.85), 1)
    if hi():
        for f in range(-1, 44, 9):
            _flat(g, f, f + 1, 29.8, 30.8, 2.6, 2.9, WHITE)  # the rail's slot numbers
    # front frame: the narrow strap in front of the cylinder carrying the barrel, the axis and the strut
    ff = g.bevel(26.5, 30, 11.5, 28, -3.2, 3.2, MET, 1)
    solid(g, 26.5, 30, BU, 0, 4.6, MET)  # round the barrel's breech end
    solid(g, 26.5, 30, CU, 0, 2.8, MET, n=12)  # the axis boss
    g.rod(30, 31.2, CU, 0, 1.8, SILVER)  # the axis pin's front end
    for side, sv in (("left", 3.2), ("right", -3.2)):
        stud(g, 28.25, 25, sv, side, shade(SILVER, 0.6), 0.9)
        stud(g, 28.25, 14.5, sv, side, shade(SILVER, 0.6), 0.9)
    roll_mark(ff[0], "left", 27, 29.5, 17, shade(MET, 1.6))
    # the rail housing round the barrel: side rails left and right, the bottom rail for the forward grip
    hs = g.bevel(30, 45, 15.5, 26.5, -4.4, 4.4, MET, 1.2)
    for c in hs[:2]:
        for side in ("left", "right"):
            for f in (32, 39):
                mark(c, side, f, f + 4, 17, 19.5, DARK)  # lightening cuts below the side rails
    side_rail(g, 31, 44, 22.5, 4.4, "left", MET_L)
    side_rail(g, 31, 44, 22.5, -4.4, "right", MET_L)
    g.teeth_rail(31, 44.5, 15.5, -2.5, 2.5, MET_L, down=True)
    g.box(44.5, 45.5, 14, 27, -3.5, 3.5, MET, 2)  # front face of the housing
    # the barrel: short, thick, rifled; its muzzle ring
    for c in solid(g, 45, 54, BU, 0, 3.8, MET)[0]:
        c.front.hline(1, shade(c.front.get(0, 1), 0.75))
    for c in pipe(g, 54, 57, BU, 0, 4.1, 1.2, MET_L, n=16):
        for y in range(0, c.back.h, 2):
            c.back.px(c.back.w // 2, y, shade(DARK, 1.8))  # the lands of the rifling
    g.rod(52, 57.02, BU, 0, 2.9, DARK, 0)  # the 40 mm bore
    g.muzzle = (57.0, BU)
    # forward grip on the bottom rail (folding grip, shown down)
    g.box(33, 41, 11.5, 12.5, -2.6, 2.6, MET, 2)  # its rail clamp
    fg = g.pistol_grip(34, 40, 11.5, 12, 5.5, PL, angle=4)
    for side in ("left", "right"):
        lines(fg, side, 34, 40, 1, 10, 3, shade(PL, 0.7))
    if hi():
        g.box(38, 41.5, 12.5, 14.5, -3.2, -2.6, shade(MET, 1.2), 1)  # its fold latch on the right
        _flat(g, 35.5, 36.5, 11.8, 12.8, 2.6, 3.0, shade(SILVER, 0.6))
    # ------------------------------------------------ the cylinder (turns 60 degrees per shot)
    g.part("cylinder", (CF0 + CF1) / 2, CU, 0, parent="breech")
    g.use("cylinder")
    shell = pipe(g, CF0 + 1, CF1, CU, 0, CR, 1.5, CYL, n=16)
    W = sum(c.front.w for c in shell)
    X = 0
    for c in shell:  # six spiral grooves round the outside
        face = c.front
        for x in range(face.w):
            for y in range(face.h):
                if ((X + x) * 1.0 + y * 0.55) % (W / 6.0) < 1.1:
                    face.px(x, y, shade(face.get(x, y), 0.55))
        X += face.w
    solid(g, CF0 + 1, CF0 + 11, CU, 0, CR - 1.3, shade(CYL, 0.9))  # the solid rear of the cylinder round the cases
    for c in pipe(g, CF0, CF0 + 1, CU, 0, CR - 0.3, 2.5, shade(CYL, 1.15), n=16):  # ratchet ring
        c.bottom.fill(shade(CYL, 1.2))
    for i in range(12):  # its teeth
        g.box(CF0 - 0.6, CF0 + 0.2, CU + CR - 2.3, CU + CR - 0.8, -0.8, 0.8, shade(STEEL, 1.15), 1,
              roll=30.0 * i + 15, pivot=(0, CU, 0))
    g.rod(CF0 + 11, CF1 + 0.3, CU, 0, 2.2, shade(CYL, 0.9))  # the central tube on the axis
    for k in range(6):
        a = math.radians(60.0 * k)
        cu, cs = CU + PR * math.cos(a), -PR * math.sin(a)
        for c in pipe(g, CF0 + 11, CF1 + 0.4, cu, cs, 3.45, 0.8, shade(CYL, 1.08), n=12):
            c.top.fill(shade(CYL, 1.3))  # the bright muzzle rim
        round_40mm(g, CF0 - 0.2, cu, cs, parts="head")
        round_40mm(g, CF0 - 0.2, cu, cs, parts="nose")
    g.use("breech")
    # ------------------------------------------------ the M2A1 reflex sight on the rail (def_optic)
    g.mount("optic", 4, 31, length=40, parent="breech")
    g.use("def_optic")
    SC = "#26282b"
    g.box(-3, 9, 31, 32.5, -3, 3, SC, 2)  # rail clamp
    g.box(-2, 1, 31, 32, -4.2, -3, SC, 1)  # its clamp bar
    scyl(g, 0, 31.6, -5.6, -4.2, 1.0, SILVER)  # thumb nut
    g.box(4, 8, 32.5, 34, -2, 2, SC, 1)  # the pivot bracket the sight body tilts on for range
    g.box(-2, 3, 32.5, 33.5, -2, 2, SC, 1)
    scyl(g, 6, 33.5, -2.6, 2.6, 0.9, SILVER)
    body = g.bevel(-4, 10, 33.5, 35, -3.3, 3.3, SC, 0.8)  # the sight body: base,
    for s0 in (2.5, -3.3):
        g.box(-4, 10, 35, 39.5, s0, s0 + 0.8, SC, 2)  # the window's side walls
    g.box(-4, 10, 39.5, 40.3, -3.3, 3.3, SC, 2)  # and its roof
    g.box(8.5, 10, 35, 39.5, -2.5, 2.5, SC, 1, inflate=-0.1)  # front hood frame
    g.lens(9, 35, 39.5, -2.5, 2.5, "#5aa58a")  # the objective window (green tint)
    g.lens(-4, 35, 39.5, -2.5, 2.5, "#7fd0f5")
    _flat(g, 2, 3, 37, 37.8, -0.4, 0.4, RED)  # the reticle's dot
    drum = disc(g, 2, 36.5, 3.3, 4.8, 2.0, SC)  # range drum on the left
    if hi():
        for c in drum[:2]:
            for y in range(0, c.left.h, 2):
                c.left.px(0, y, WHITE)
        scyl(g, 2, 36.5, -4.5, -3.3, 1.2, SC)  # brightness knob on the right
        _flat(g, -3, -1, 40.3, 41.3, -1.2, 1.2, shade(SC, 1.4))  # battery cap
        roll_mark(body[0], "left", -3, 7, 34, shade(SC, 1.8))
    g.use("breech")
    g.mount("side", 37.5, 22.5, 7.4, length=10, parent="breech", default=False)
    g.use("frame")
    g.mag_profile = None
    return g
