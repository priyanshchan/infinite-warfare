"""v1.9 attachments, part B: muzzles (heavy and PBS-1 suppressors, linear compensator, duckbill choke),
underbarrel grips (ergonomic, half grip, Grip-Pod), stocks (side-folding, recoil-pad) and coupled magazines.

Each builder gets an attach.At (positions relative to the gun's mount, (df, du, ds)); magazine builders also get the
gun's mag_profile. attach.py merges BUILDERS from here at its end.
"""
from __future__ import annotations

import math

from attach import At, clamp, mag_shape, muzzle_r
from kit import BLACK, DARK, POLY, RUBBER, SILVER, STEEL, mark, ribs, shade

# =========================================================================== helpers


def hexc(color):
    """Flat parts take colours as '#rrggbb' strings (shade() returns tuples)."""
    if isinstance(color, str):
        return color
    return "#%02x%02x%02x" % tuple(color[:3])


def fl(a, df0, df1, du0, du1, ds0, ds1, color):
    """A flat-colour box (no texture space) relative to the mount: screws, buttons, slots, small plates."""
    m = a.m
    return a.g.flat(m["f"] + df0, m["f"] + df1, m["u"] + du0, m["u"] + du1, m["s"] + ds0, m["s"] + ds1,
                    hexc(color), bone=a.bone)


def end_face(cubes, hole, color=DARK, dots=0, dot_r=0.0, dot_color=DARK):
    """Paint the front (+f) end of a rod: a bore hole of radius `hole` and optionally a ring of vent dots."""
    for c in cubes:
        face = c.top
        cx, cy = (face.w - 1) / 2, (face.h - 1) / 2
        for y in range(face.h):
            for x in range(face.w):
                if math.hypot(x - cx, y - cy) <= hole:
                    face.px(x, y, color)
        for i in range(dots):
            t = 2 * math.pi * i / dots
            face.px(round(cx + dot_r * math.cos(t)), round(cy + dot_r * math.sin(t)), dot_color)


def ring_ports(cubes, rows, every=2, color=DARK, start=0):
    """A ring of ports round a rod: dark texels every `every` across each long face, on face rows `rows`
    (row 0 is the front end)."""
    for c in cubes:
        for face in (c.right, c.front, c.left, c.back):
            for y in rows:
                for x in range(start + 1, face.w - 1, every):
                    face.px(x, y, color)


def knurl(cubes, color, every=1):
    for c in cubes:
        ribs(c, ("right", "left", "up", "down"), every, color)


# =========================================================================== muzzles

CAN = "#2d3034"


def b_heavy_suppressor(a):
    """A full-size rifle can (Osprey / SilencerCo style): QD collar over the muzzle, wrench flats, a thick long
    tube and a vented end cap."""
    R = muzzle_r(a, 2.8)
    col = a.rod(-3, 3, 0, 0, R - 1.2, "#1f2124")  # QD ratchet collar, slid over the barrel
    knurl(col, shade("#1f2124", 1.5), 2)
    fl(a, -3, 2, R - 1.6, R - 0.6, -0.5, 0.5, STEEL)  # locking lever along the top of the collar
    fl(a, 1, 3, R - 1.4, R + 0.1, -1, 1, SILVER)  # lever tab
    a.bevel(3, 6, -(R - 0.5), R - 0.5, -(R - 0.5), R - 0.5, "#26282b", 1.4)  # wrench flats (an octagon)
    a.rod(6, 7, 0, 0, R - 0.3, CAN)  # rear shoulder
    tube = a.rod(7, 34, 0, 0, R, CAN)
    for c in tube:  # factory engraving and a lighter band at each end of the tube
        for face in (c.right, c.front, c.left, c.back):
            face.hline(1, shade(CAN, 1.25))
            face.hline(face.h - 2, shade(CAN, 1.25))
            for x in range(2, face.w - 2):
                if x % 3:
                    face.px(x, face.h // 2 - 1, shade(CAN, 1.18))
                    face.px(x, face.h // 2 + 1, shade(CAN, 1.12))
    a.rod(34, 35, 0, 0, R - 0.4, CAN)  # front shoulder
    cap = a.rod(35, 37, 0, 0, R - 1.0, "#1f2124")  # vented end cap
    ring_ports(cap, (0,), 2)
    for c in cap:
        c.top.fill("#46494f")
    end_face(cap, 1.3, dots=8, dot_r=R - 2.3, dot_color="#0d0e10")
    fl(a, 36.5, 37.5, -1, 1, -1, 1, DARK)  # bore exit


PBS = "#2a2b2d"


def b_pbs_suppressor(a):
    """The Soviet PBS-1: a thinner rear section with the threaded collar and the wider front expansion chamber
    with its end cap."""
    r = muzzle_r(a, 0)
    thr = a.rod(-2, 3, 0, 0, r + 0.9, PBS)  # threaded collar on the muzzle
    knurl(thr, shade(PBS, 0.65))
    nut = a.rod(3, 5, 0, 0, r + 1.4, "#3a3b3e")  # locking nut, knurled
    knurl(nut, shade("#3a3b3e", 1.45))
    rear = a.rod(5, 18, 0, 0, r + 1.5, PBS)  # rear section (the rubber-wipe housing)
    for c in rear:
        for face in (c.right, c.front, c.left, c.back):
            face.hline(face.h - 2, shade(PBS, 1.3))
    a.rod(18, 19, 0, 0, r + 2.0, shade(PBS, 1.1))  # step up to the front chamber
    front = a.rod(19, 34, 0, 0, r + 2.5, PBS)
    for c in front:
        for face in (c.right, c.front, c.left, c.back):
            face.hline(7, shade(PBS, 0.7))  # the joint between the two baffle stacks
            face.hline(1, shade(PBS, 1.3))
    a.rod(34, 35, 0, 0, r + 2.2, shade(PBS, 1.15))  # end cap rim
    cap = a.rod(35, 36, 0, 0, r + 1.6, PBS)
    for c in cap:
        c.top.fill("#44464a")
    end_face(cap, 1.2)
    fl(a, 35.5, 36.5, -1, 1, -1, 1, DARK)
    for ds in (-1, 1):  # the cap's two spanner holes
        fl(a, 35.5, 36.5, -0.5, 0.5, ds * (r + 0.8) - 0.5, ds * (r + 0.8) + 0.5, "#141517")


def b_linear_comp(a):
    """A linear compensator: wrench flats, a ported inner body and a forward blast can, so the blast goes
    forward, away from the shooter."""
    r = muzzle_r(a, 0)
    a.bevel(-1, 2, -(r + 1), r + 1, -(r + 1), r + 1, BLACK, 0.8)  # wrench flats
    body = a.rod(2, 6, 0, 0, r + 1.2, "#2e3135")  # ported inner body
    ring_ports(body, (0, 1, 2), 2, "#0f1012")  # the ring of ports, angled back under the can's lip
    can = a.rod(4, 13, 0, 0, r + 1.9, "#383b40")  # blast can
    for c in can:
        for face in (c.right, c.front, c.left, c.back):
            face.hline(face.h - 1, shade("#383b40", 0.6))
            face.hline(0, shade("#383b40", 1.3))
        c.top.fill("#0c0d0f")  # open at the front: the annular blast exit
    nub = a.rod(9, 14, 0, 0, r + 0.5, "#4a4e54")  # inner bore tube inside the exit
    end_face(nub, r - 0.3)
    fl(a, 13.5, 14.5, -1, 1, -1, 1, DARK)


def b_duckbill_choke(a):
    """A shotgun duckbill: a threaded choke that flattens horizontally into a wide slot (it spreads the shot
    sideways)."""
    r = muzzle_r(a, 0.6)
    col = "#2c2e32"
    thr = a.rod(-1, 3, 0, 0, r, col)  # knurled grip ring
    knurl(thr, shade(col, 1.5))
    a.rod(3, 5, 0, 0, r - 0.3, col)
    secs = [(5, 8, 0.9, 1.0), (8, 11, 0.7, 1.35), (11, 15, 0.5, 1.7)]  # (f0, f1, height, width) x r
    last = None
    for f0, f1, kh, kw in secs:
        hu = max(1.0, round(r * kh * 2) / 2)
        hs = round(r * kw * 2) / 2
        last = a.bevel(f0, f1, -hu, hu, -hs, hs, col, 0.5 if hu < 2 else 0.8)
        for c in last[:2]:
            ribs(c, ("up", "down"), 3, shade(col, 0.8))
    for c in last[:2]:  # the slot in the end, painted on the end faces
        face = c.top
        c.top.fill(shade(col, 1.1))
        face.fill(DARK, 1, face.h // 2 - 0 - (1 if face.h > 3 else 0), face.w - 1, face.h // 2 + 1)
    hu, hs = max(1.0, round(r * 0.5 * 2) / 2), round(r * 1.7 * 2) / 2
    fl(a, 15, 16, hu - 1, hu, -hs, hs, shade(col, 1.2))  # upper lip
    fl(a, 15, 16, -hu, -hu + 1, -hs, hs, shade(col, 0.9))  # lower lip
    fl(a, 14.5, 15.5, -hu + 1, hu - 1, -hs + 0.5, hs - 0.5, "#0b0c0d")  # the slot itself
    for ds in (-hs + 1.5, hs - 2.5):  # vent holes on top of the flattened section
        fl(a, 9, 10, 0.95 * r * 0.7 - 0.5, 0.95 * r * 0.7 + 0.5, ds, ds + 1, DARK)


# =========================================================================== underbarrel


def b_ergo_grip(a):
    """An ergonomic vertical grip: finger grooves on the front strap, a slight forward rake, textured sides and a
    storage cap at the bottom."""
    clamp(a, 10, 6)
    a.bevel(-4, 4, -3, 0, -2.5, 2.5, POLY, 0.7)  # mounting head
    fl(a, -1, 1, -2.5, -0.5, -3.5, -2.5, SILVER)  # cross bolt and nut
    fl(a, -1, 1, -2.5, -0.5, 2.5, 3.5, STEEL)
    tilt, pv = 8, (0, -3)
    core = a.box(-2.5, 2.5, -17, -3, -2, 2, POLY, tilt=tilt, pivot=pv)
    side = a.box(-2, 2, -17, -3, -2.5, 2.5, POLY, tilt=tilt, pivot=pv)  # the rounded sides
    for c in (core, side):
        for face in (c.right, c.left):  # stippled grip panels
            for y in range(1, face.h - 1):
                for x in range(1 + (y % 2), face.w - 1, 2):
                    face.px(x, y, shade(POLY, 1.35))
    a.box(-2.5, 2.5, -3.5, -3, -2.5, 2.5, POLY, tilt=tilt, pivot=pv)
    for u0 in (-8, -11.5, -15):  # finger swells on the front strap; the finger grooves are between them
        ridge = a.box(2, 3.5, u0, u0 + 2.5, -1.5, 1.5, shade(POLY, 1.08), tilt=tilt, pivot=pv)
        ridge.front.fill(shade(POLY, 1.3))
        ridge.back.fill(shade(POLY, 0.75))
    a.box(-3, 3, -18.5, -17, -2.5, 2.5, "#4a4d52", tilt=tilt, pivot=pv)  # the seam ring of the cap
    cap = a.box(-2.5, 2.5, -20, -18.5, -2, 2, "#2b2d31", tilt=tilt, pivot=pv)  # screw-off storage cap
    for face in (cap.right, cap.left, cap.front, cap.back):
        for x in range(0, face.w, 2):
            face.vline(x, shade("#2b2d31", 1.5)) if face.h <= 2 else None
    for c in a.box(-1, 1, -20.5, -20, -1, 1, SILVER, 1, tilt=tilt, pivot=pv),:
        c.bottom.fill(SILVER)


def b_half_grip(a):
    """A half-height angled grip (Magpul AFG style): a long low body whose underside ramps down to a short front
    finger stop, with textured sides."""
    clamp(a, 14, 6)
    a.bevel(-7, 6, -3, 0, -2, 2, POLY, 0.7)  # body under the rail
    ramp = a.box(-7, 5, -3.5, 1, -2, 2, POLY, tilt=-15, pivot=(-7, -3.5))  # underside ramps down to the front
    stop = a.box(2.5, 6.5, -8, -3, -2, 2, POLY, tilt=10, pivot=(4.5, -3))  # front finger stop
    for c in (ramp, stop):
        for face in (c.right, c.left):
            for x in range(1, face.w - 1, 2):
                face.vline(x, shade(POLY, 1.38), 1, face.h - 1)
    stop.front.fill(shade(POLY, 1.2))
    fl(a, -4, -2, -2.5, -0.5, 2, 3, SILVER)  # screw heads
    fl(a, 2, 4, -2.5, -0.5, 2, 3, SILVER)
    fl(a, -4, -2, -2.5, -0.5, -3, -2, STEEL)
    fl(a, 2, 4, -2.5, -0.5, -3, -2, STEEL)


def b_grip_pod(a):
    """A Grip-Pod: a vertical grip whose lower half is two spring bipod legs folded together, with the leg seam
    and the release button at the front of the head."""
    clamp(a, 10, 6)
    a.bevel(-3.5, 3.5, -4, 0, -3, 3, BLACK, 0.8)  # head with the leg spring
    fl(a, 3.5, 4.5, -3.5, -1.5, -1, 1, "#6e737a")  # leg release button
    fl(a, 3.5, 4, -4, -1, -1.5, 1.5, shade(BLACK, 0.8))  # its guard
    g = a.bevel(-2.5, 2.5, -12, -4, -2.5, 2.5, POLY, 0.6)  # grip
    for c in g[:2]:
        ribs(c, ("right", "left", "up", "down"), 2, shade(POLY, 1.35))
    fl(a, -2, 2, -12.5, -11.5, -2, 2, DARK)  # seam where the legs come out of the grip
    fl(a, -2, 2, -21, -12, -0.5, 0.5, DARK)  # the split between the two legs
    for s0, s1 in ((-2.5, -0.5), (0.5, 2.5)):
        leg = a.box(-2.5, 2.5, -21, -12.5, s0, s1, "#2c2e33")
        for face in (leg.front, leg.back):
            face.vline(0, shade("#2c2e33", 1.3)) if s0 > 0 else face.vline(-1, shade("#2c2e33", 1.3))
        fl(a, -2.5, 2.5, -22.5, -21, s0, s1, RUBBER)  # feet
        fl(a, -0.5, 0.5, -14, -13, s0 - 0.5 if s0 < 0 else s1 - 0.5, s0 + 0.5 if s0 < 0 else s1 + 0.5, SILVER)  # hinge pins
    fl(a, -1, 1, -22.5, -21.5, -0.5, 0.5, DARK)


# =========================================================================== stocks

FRAME = "#2a2c30"


def b_folding_stock(a):
    """A side-folding stock shown extended: hinge block at the receiver with its release button, a thin tubular
    frame and a rubber butt pad."""
    a.bevel(-5, 0, -4, 4, -3, 3, BLACK, 0.8)  # hinge block on the receiver
    for i, (u0, u1) in enumerate(((-4, -1.5), (-1.5, 1.5), (1.5, 4))):  # hinge knuckles on the left side
        fl(a, -7, -5, u0, u1, 1, 4, BLACK if i % 2 else STEEL)
    fl(a, -6.5, -5.5, 4, 5, 2, 3, SILVER)  # hinge pin head
    fl(a, -3, -1, -1, 1, 3, 4, SILVER)  # fold release button
    fl(a, -3.5, -0.5, -1.5, 1.5, 3, 3.5, shade(BLACK, 0.7))
    fl(a, -4, -1, -4.5, -4, -2, 2, DARK)  # lock latch slot
    a.rod(-26, -6, 2.5, 0, 1.1, FRAME)  # top tube
    a.box(-26, -6, -4, -2, -1, 1, FRAME, tilt=11, pivot=(-6, -3))  # lower strut, sloping to the heel
    fl(a, -16.5, -15.5, -4.5, 2, -0.5, 0.5, FRAME)  # brace
    fl(a, -8, -6, 1, 4, -1.5, 1.5, BLACK)  # tube sockets in the hinge block
    fl(a, -8, -6, -4.5, -1.5, -1.5, 1.5, BLACK)
    plate = a.box(-27, -25, -8, 4.5, -1.5, 1.5, FRAME)  # butt plate frame
    ribs(plate, ("up",), 3, shade(FRAME, 1.3))
    fl(a, -26.5, -25.5, -6, -3, 1.5, 2, DARK)  # sling slot
    pad = a.box(-29, -27, -9, 5.5, -3, 3, RUBBER, 2)  # rubber pad
    for face in (pad.right, pad.left):
        for x in range(1, face.w - 1, 2):
            face.vline(x, shade(RUBBER, 1.6), 0, face.h)
    for du in (-6, 2.5):  # pad screws
        fl(a, -27.5, -26.5, du, du + 1, -0.5, 0.5, SILVER)


def b_recoil_pad_stock(a):
    """A solid adjustable stock: polymer body, raised cheek rest on two posts, a thick ventilated rubber recoil
    pad, sling loop and QD cup."""
    body = a.bevel(-23, 0, -8, 5, -3.5, 3.5, POLY, 1.5)
    for c in body[:2]:
        mark(c, "right", a.m["f"] - 13, a.m["f"] - 12, a.m["u"] - 7, a.m["u"] + 4, shade(POLY, 0.6))  # length-adjust seam
        mark(c, "left", a.m["f"] - 13, a.m["f"] - 12, a.m["u"] - 7, a.m["u"] + 4, shade(POLY, 0.6))
    fl(a, -11, -6, -9, -8, -1, 1, BLACK)  # adjustment latch
    fl(a, -7, -6, -10, -8, -1, 1, BLACK)
    cheek = a.bevel(-21, -7, 6, 9, -3, 3, POLY, 0.8)  # cheek rest, raised
    cheek[0].front.fill(shade(POLY, 1.15))
    for df in (-18, -11):
        fl(a, df, df + 1.5, 5, 6, -1, 1, SILVER)  # riser posts
    fl(a, -15, -13, 6.5, 8.5, 3, 4.5, SILVER)  # riser knob
    fl(a, -14.5, -13.5, 7, 8, 4, 5, STEEL)
    fl(a, -23.5, -22.5, -8, 5, -3.5, 3.5, BLACK)  # pad base plate
    pad = a.box(-29, -23.5, -9.5, 6.5, -4, 4, RUBBER, 2)
    for side in ("right", "left"):  # ventilation slots through the pad
        for u0 in range(-7, 5, 3):
            mark(pad, side, a.m["f"] - 28, a.m["f"] - 24.5, a.m["u"] + u0, a.m["u"] + u0 + 1.5, "#050506")
    for face in (pad.front, pad.back):
        for x in range(1, face.w - 1, 2):
            face.px(x, 1, shade(RUBBER, 1.7))
    pad.bottom.fill(shade(RUBBER, 1.25))  # the butt face, ribbed
    for y in range(1, pad.bottom.h, 2):
        pad.bottom.hline(y, shade(RUBBER, 0.8))
    for df in (-20, -16):  # sling loop under the stock
        fl(a, df, df + 1, -10.5, -8, -0.5, 0.5, SILVER)
    fl(a, -20, -15, -11.5, -10.5, -0.5, 0.5, SILVER)
    for ds0, ds1 in ((3.5, 4.5), (-4.5, -3.5)):  # QD sling cups
        fl(a, -6, -4, -6, -4, ds0, ds1, SILVER)
        fl(a, -5.5, -4.5, -5.5, -4.5, ds0 - 0.2 if ds0 > 0 else ds0 + 0.2, ds1 - 0.2 if ds0 > 0 else ds1 + 0.2, DARK)


# =========================================================================== magazines


class _Shifted:
    """The gun model seen through an offset: every box lands (df, du, ds) away (a second magazine beside the
    first)."""

    def __init__(self, g, df, du, ds):
        self.g, self.d = g, (df, du, ds)

    def box(self, f0, f1, u0, u1, s0, s1, color, noise=3, **kw):
        df, du, ds = self.d
        pv = kw.get("pivot")
        if pv is not None:
            kw["pivot"] = (pv[0] + df, pv[1] + du) + ((pv[2] + ds,) if len(pv) > 2 else ())
        return self.g.box(f0 + df, f1 + df, u0 + du, u1 + du, s0 + ds, s1 + ds, color, noise, **kw)

    def flat(self, f0, f1, u0, u1, s0, s1, color, **kw):
        df, du, ds = self.d
        return self.g.flat(f0 + df, f1 + df, u0 + du, u1 + du, s0 + ds, s1 + ds, color, **kw)

    def rod(self, f0, f1, cu, cs, r, color, noise=2, **kw):
        df, du, ds = self.d
        return self.g.rod(f0 + df, f1 + df, cu + du, cs + ds, r, color, noise, **kw)

    def bevel(self, f0, f1, u0, u1, s0, s1, color, b=1.0, noise=3, **kw):
        df, du, ds = self.d
        return self.g.bevel(f0 + df, f1 + df, u0 + du, u1 + du, s0 + ds, s1 + ds, color, b, noise, **kw)


def _mag_front_back(p, u):
    """The magazine's rear and front faces (f) at height u, following its curved segments."""
    segs = p.get("segs")
    if not segs:
        return p["f0"], p.get("f1", p["f0"] + 10)
    top = p["top"]
    prev = segs[0][0]
    for i, (df, h) in enumerate(segs):
        nxt = segs[i + 1][0] if i + 1 < len(segs) else df + (df - prev)
        ang = math.atan2(nxt - df, h) * 0.8 if nxt != df else 0.0
        if u >= top - h or i == len(segs) - 1:
            off = (top - u) * math.tan(ang)
            return p["f0"] + df + off, p["f0"] + df + 10 + off
        prev = df
        top -= h
    return p["f0"], p["f0"] + 10


COUPLER = "#24262a"


def b_coupled_mags(a, profile):
    """Two of the gun's own magazines clamped side by side (jungle style): the second one to the left, a little
    forward and lower, held by a two-part coupler clamp bolted through the middle."""
    p = profile
    w = p["width"]
    gap = 2.0
    ds, df, du = w + gap, 1.5, -2.0
    mag_shape(a, p, 1.0)
    twin = At(_Shifted(a.g, df, du, ds), a.m, a.bone)
    mag_shape(twin, p, 1.0)
    g, bone = a.g, a.bone
    if p["kind"] in ("pistol", "tube"):
        return
    total = sum(h for _d, h in p.get("segs", [(0, 22)]))
    u1 = p["top"] - min(10.0, total * 0.4)  # the clamp band, a third of the way down
    u0 = u1 - 4
    um = (u0 + u1) / 2
    if p["kind"] == "box":
        spans = [(p["f0"], p["f0"] + 26), (p["f0"] + df, p["f0"] + 26 + df)]
        s_lo = -9
    else:
        f_a, f_b = _mag_front_back(p, um)
        f_c, f_d = _mag_front_back(p, um - du)
        spans = [(f_a, f_b), (f_c + df, f_d + df)]
        s_lo = -w / 2
    halves = [(s_lo - 1, w / 2 + gap / 2), (w / 2 + gap / 2, ds + w / 2 + 1)]
    for (fa, fb), (sa, sb) in zip(spans, halves):
        for c in (g.box(fb, fb + 1, u0, u1, sa, sb, COUPLER, 2, bone=bone),  # front strap
                  g.box(fa - 1, fa, u0, u1, sa, sb, COUPLER, 2, bone=bone)):  # rear strap
            c.front.fill(shade(COUPLER, 1.3))
    # the outer cheeks and the centre plate where the two halves meet
    side1 = g.box(spans[0][0] - 1, spans[0][1] + 1, u0, u1, s_lo - 1, s_lo, COUPLER, 2, bone=bone)
    side2 = g.box(spans[1][0] - 1, spans[1][1] + 1, u0, u1, ds + w / 2, ds + w / 2 + 1, COUPLER, 2, bone=bone)
    for c in (side1, side2):
        c.front.fill(shade(COUPLER, 1.3))
    fm0 = min(spans[0][0], spans[1][0]) - 1
    fm1 = max(spans[0][1], spans[1][1]) + 1
    g.flat(fm0, fm1, u0 - 0.5, u1 + 0.5, w / 2, w / 2 + gap, hexc(shade(COUPLER, 0.85)), bone=bone)
    for fa, fb in spans[:1]:  # two through-bolts: heads on the right cheek, nuts on the left
        for fc in (fa + 2, fb - 3):
            g.flat(fc, fc + 1, um - 0.5, um + 0.5, s_lo - 1.5, s_lo - 1, SILVER, bone=bone)
    for fa, fb in spans[1:]:
        for fc in (fa + 2, fb - 3):
            g.flat(fc, fc + 1, um - 0.5, um + 0.5, ds + w / 2 + 1, ds + w / 2 + 1.5, STEEL, bone=bone)


BUILDERS = {
    "heavy_suppressor": b_heavy_suppressor,
    "pbs_suppressor": b_pbs_suppressor,
    "linear_comp": b_linear_comp,
    "duckbill_choke": b_duckbill_choke,
    "ergo_grip": b_ergo_grip,
    "half_grip": b_half_grip,
    "grip_pod": b_grip_pod,
    "folding_stock": b_folding_stock,
    "recoil_pad_stock": b_recoil_pad_stock,
    "coupled_mags": b_coupled_mags,
}
