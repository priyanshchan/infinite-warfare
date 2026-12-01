"""The 8x8 wheeled armoured personnel carrier: a sloped bow, faceted hull sides, eight big off-road tyres, a small
turret with a 30 mm autocannon and a coaxial machine gun, a rear troop ramp and an open roof hatch over the troop
compartment so the four passengers' heads and shoulders show.

Model space: 16 units = 1 block, ground at y = 0, the front faces -Z, the vehicle's left is +X. One geometry for
both teams: `build_apc(team)` makes exactly the same boxes in the same order, only the paint differs.

The camouflage, the mud and the dust are painted in world space (each texel is placed where it sits on the
vehicle), so the pattern runs on across neighbouring plates instead of restarting on every box.
"""
from __future__ import annotations

import math

import numpy as np
from PIL import Image

from modelkit import Model, mix, rgba, shade
from models import emblem, vehicle_palette

# ----------------------------------------------------------------------------------------------- layout
RY = 36.5                       # top of the hull roof
SY0, SY1 = 19.0, 28.0           # the sponsons (hull sides over the wheels)
HW = 21.0                       # half width of the sponsons
LHW = 14.0                      # half width of the lower hull between the wheels
AXLES = (-36.0, -15.0, 13.0, 34.0)
AY, WR = 9.0, 9.0               # axle height and tyre radius
TX0, TX1, TXC = 14.5, 21.5, 18.0  # tyre span across (left side; the right side mirrors it)
NOSE_Y, NOSE_Z = 24.5, -53.0    # the nose edge where the glacis meets the bow
G_ANG = math.degrees(math.atan2(RY - NOSE_Y, 23.0))  # the glacis rises 12 over 23 to the roof at z = -30
GS, GC = math.sin(math.radians(G_ANG)), math.cos(math.radians(G_ANG))
UP_L = 9                        # slant length of the upper hull sides
UP_ANG = math.degrees(math.acos((RY - SY1) / UP_L))  # their lean inwards
UP_T = math.tan(math.radians(UP_ANG))
REAR = 54.0
T = (0.0, RY, -4.0)             # the turret ring's axis
TRUN = (0.0, 41.5, -14.0)       # the autocannon's trunnion
MUZZLE = (0.0, 41.5, -61.0)
COAX = (-3.5, 39.0, -26.0)
EXHAUST = (-23.0, 25.0, -22.5)
RAMP_PIVOT = (0.0, 9.0, 54.0)

DARK = "#26272a"
BLACK = "#151618"
GUNMETAL = "#34373a"
RUBBER = "#1d1e20"
GLASS = "#3d5a6a"
RED = "#b0241e"
AMBER = "#d08a1c"
LENS = "#e8e4c4"


# ----------------------------------------------------------------------------------------------- maths
def rot_matrix(rx, ry, rz):
    """The rotation modelkit's renderer (and Bedrock) applies to a cube: X first, then Y, then Z."""
    ax, ay, az = math.radians(-rx), math.radians(ry), math.radians(-rz)
    cx, sx, cy, sy, cz, sz = math.cos(ax), math.sin(ax), math.cos(ay), math.sin(ay), math.cos(az), math.sin(az)
    mx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    my = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    mz = np.array([[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]])
    return mz @ my @ mx


def euler(m):
    """The (rx, ry, rz) cube rotation that gives the matrix m."""
    ay = math.asin(max(-1.0, min(1.0, -m[2, 0])))
    ax = math.atan2(m[2, 1], m[2, 2])
    az = math.atan2(m[1, 0], m[0, 0])
    r = (-math.degrees(ax), math.degrees(ay), -math.degrees(az))
    assert np.allclose(rot_matrix(*r), m, atol=1e-6)
    return tuple(round(v, 3) for v in r)


def glacis_pt(u, h):
    """World (y, z) of a point u along the glacis from the nose and h above its surface."""
    return NOSE_Y + u * GS + h * GC, NOSE_Z + u * GC - h * GS


# ----------------------------------------------------------------------------------------------- boxes
def bx(bone, x0, y0, z0, x1, y1, z1, rot=None, piv=None, infl=0.0, flat=None):
    size = (x1 - x0, y1 - y0, z1 - z0)
    isz = tuple(int(round(v)) for v in size)
    if not all(abs(a - b) < 1e-6 and b > 0 for a, b in zip(size, isz)):
        raise ValueError(f"{bone.name}: cube sizes must be whole numbers, got {size}")
    if rot is not None and not any(rot):
        rot = None
    if flat is not None:
        flat = "#%02x%02x%02x" % rgba(flat)[:3]
        return bone.flat_cube((x0, y0, z0), isz, flat, infl, rot, piv if rot else None)
    return bone.cube((x0, y0, z0), isz, infl, rot, piv if rot else None)


def gbox(bone, x0, x1, u0, u1, h0, h1, flat=None, infl=0.0):
    """A box in the glacis frame: u along the glacis from the nose, h out of its surface."""
    return bx(bone, x0, NOSE_Y + h0, NOSE_Z + u0, x1, NOSE_Y + h1, NOSE_Z + u1, (G_ANG, 0, 0),
              (0, NOSE_Y, NOSE_Z), infl, flat)


def side_box(bone, side, d0, d1, s0, s1, z0, z1, flat=None, infl=0.0):
    """A box on an upper hull side: d out of its outer surface, s up the slope from its foot (side +1 left)."""
    if side > 0:
        x0, x1 = HW + d0, HW + d1
    else:
        x0, x1 = -HW - d1, -HW - d0
    return bx(bone, x0, SY1 + s0, z0, x1, SY1 + s1, z1, (0, 0, -side * UP_ANG), (side * HW, SY1, 0), infl, flat)


def upper_x(y, side):
    return side * (HW - (y - SY1) * UP_T)


def disc_x(bone, cx, cy, cz, r, x0, x1, n, flat=None, start=0.0):
    """A round part on an axle along X: n squares turned evenly about the axle."""
    s = max(1, round(2 * r))
    infl = r - s / 2
    return [bx(bone, x0, cy - s / 2, cz - s / 2, x1, cy + s / 2, cz + s / 2, (start + 90.0 * i / n, 0, 0),
               (cx, cy, cz), infl, flat) for i in range(n)]


def rod_z(bone, cx, cy, z0, z1, r, n, flat=None):
    s = max(1, round(2 * r))
    infl = r - s / 2
    return [bx(bone, cx - s / 2, cy - s / 2, z0, cx + s / 2, cy + s / 2, z1, (0, 0, 90.0 * i / n),
               (cx, cy, z0), infl, flat) for i in range(n)]


def disc_y(bone, cx, cz, r, y0, y1, n, flat=None):
    s = max(1, round(2 * r))
    infl = r - s / 2
    return [bx(bone, cx - s / 2, y0, cz - s / 2, cx + s / 2, y1, cz + s / 2, (0, 90.0 * i / n, 0),
               (cx, y0, cz), infl, flat) for i in range(n)]


# ----------------------------------------------------------------------------------------------- painting
FACES = ("right", "front", "left", "back", "top", "bottom")
NORMALS = {"front": (0, 0, -1), "back": (0, 0, 1), "right": (-1, 0, 0), "left": (1, 0, 0),
           "top": (0, 1, 0), "bottom": (0, -1, 0)}


def _corners(fname, x0, y0, z0, x1, y1, z1):
    return {
        "front": ((x0, y1, z0), (x1, y1, z0), (x0, y0, z0)),
        "back": ((x1, y1, z1), (x0, y1, z1), (x1, y0, z1)),
        "right": ((x0, y1, z1), (x0, y1, z0), (x0, y0, z1)),
        "left": ((x1, y1, z0), (x1, y1, z1), (x1, y0, z0)),
        "top": ((x0, y1, z1), (x1, y1, z1), (x0, y1, z0)),
        "bottom": ((x0, y0, z0), (x1, y0, z0), (x0, y0, z1)),
    }[fname]


def face_points(c, fname):
    """World position of every texel of one face (h, w, 3) and the face's world normal."""
    x0, y0, z0 = c.origin
    x1, y1, z1 = x0 + c.size[0], y0 + c.size[1], z0 + c.size[2]
    tl, tr, bl = (np.array(p, float) for p in _corners(fname, x0, y0, z0, x1, y1, z1))
    f = getattr(c, fname)
    s = (np.arange(f.w) + 0.5) / f.w
    t = (np.arange(f.h) + 0.5) / f.h
    pts = tl + s[None, :, None] * (tr - tl) + t[:, None, None] * (bl - tl)
    n = np.array(NORMALS[fname], float)
    if c.rotation:
        m = rot_matrix(*c.rotation)
        pv = np.array(c.pivot or (0, 0, 0), float)
        pts = (pts - pv) @ m.T + pv
        n = m @ n
    return pts, n


def tex_uv(c, fname, h, v):
    """Texel (u, v) on a face for a point given by its horizontal and vertical coordinates in the box's own
    (unrotated) frame: front/back x, y; right/left z, y; top/bottom x, z."""
    x0, y0, z0 = c.origin
    x1, y1, z1 = x0 + c.size[0], y0 + c.size[1], z0 + c.size[2]
    return {
        "front": (h - x0, y1 - v), "back": (x1 - h, y1 - v), "right": (z1 - h, y1 - v),
        "left": (h - z0, y1 - v), "top": (h - x0, z1 - v), "bottom": (h - x0, v - z0),
    }[fname]


def rect(c, fname, h0, h1, v0, v1, color=None, f=None):
    """Paint (or darken by f) a rectangle given in the box's own coordinates (see tex_uv)."""
    a = tex_uv(c, fname, h0, v0)
    b = tex_uv(c, fname, h1, v1)
    face = getattr(c, fname)
    u0, u1 = sorted((a[0], b[0]))
    w0, w1 = sorted((a[1], b[1]))
    for y in range(int(math.floor(w0 + 1e-6)), int(math.ceil(w1 - 1e-6))):
        for x in range(int(math.floor(u0 + 1e-6)), int(math.ceil(u1 - 1e-6))):
            if 0 <= x < face.w and 0 <= y < face.h:
                face.px(x, y, color if f is None else shade(face.get(x, y), f))


def dk(face, x, y, f):
    if 0 <= x < face.w and 0 <= y < face.h:
        face.px(x, y, shade(face.get(x, y), f))


def seam(face, f=0.72, bead=1.12):
    """A panel edge: a dark line round the face and a light weld bead inside it."""
    if face.w < 3 or face.h < 3:
        return
    for x in range(face.w):
        dk(face, x, 0, bead)
        dk(face, x, face.h - 1, f)
    for y in range(face.h):
        dk(face, 0, y, bead)
        dk(face, face.w - 1, y, f)


def bolts(face, step=4, inset=1, rows=(True, True), cols=False):
    for x in range(inset, face.w - inset, step):
        for y, on in ((inset, rows[0]), (face.h - 1 - inset, rows[1])):
            if on:
                dk(face, x, y, 1.35)
                dk(face, x, y + 1, 0.75)
    if cols:
        for y in range(inset + step, face.h - inset - 1, step):
            for x in (inset, face.w - 1 - inset):
                dk(face, x, y, 1.35)
                dk(face, x, y + 1, 0.75)


def panel_lines(face, xs=(), ys=(), f=0.74):
    for x in xs:
        for y in range(face.h):
            dk(face, x, y, f)
    for y in ys:
        for x in range(face.w):
            dk(face, x, y, f)


def slats(face, every=2, f=0.45, x0=1, x1=None, y0=1, y1=None, vertical=False):
    x1 = face.w - 1 if x1 is None else x1
    y1 = face.h - 1 if y1 is None else y1
    for y in range(y0, y1):
        for x in range(x0, x1):
            if ((x - x0) if vertical else (y - y0)) % every == 0:
                dk(face, x, y, f)


class Painter:
    def __init__(self, team):
        self.team = team
        self.nato = team == "nato"
        pal = vehicle_palette(team)
        self.pal = pal
        self.base = np.array(rgba(pal["base"])[:3], float)
        self.spots = [(np.array(rgba(c)[:3], float), t) for c, t in pal["spots"]]
        self.mud = np.array(rgba("#4a3a28" if self.nato else "#6a5236")[:3], float)
        self.mud_wet = np.array(rgba("#33281c" if self.nato else "#4a3a26")[:3], float)
        self.dust = np.array(rgba("#8e8868" if self.nato else "#d2bf94")[:3], float)
        self.interior = "#858b74" if self.nato else "#6c6450"
        self.seat = pal["seat"]
        self.canvas = pal["canvas"]
        self.trim = pal["trim"]
        self.wear = 1.0 if self.nato else 1.9
        rng = np.random.default_rng(5711 if self.nato else 9127)
        self.lat = [rng.random((23, 19, 29)) for _ in range(8)]
        self.seed = 0

    # ------------------------------------------------------------------ noise
    def noise(self, p, cell, k):
        g = self.lat[k % len(self.lat)]
        q = p / cell + 50.0
        i = np.floor(q).astype(int)
        f = q - i
        f = f * f * (3 - 2 * f)
        out = 0.0
        for dx in (0, 1):
            for dy in (0, 1):
                for dz in (0, 1):
                    w = ((f[..., 0] if dx else 1 - f[..., 0]) * (f[..., 1] if dy else 1 - f[..., 1])
                         * (f[..., 2] if dz else 1 - f[..., 2]))
                    out = out + w * g[(i[..., 0] + dx) % g.shape[0], (i[..., 1] + dy) % g.shape[1],
                                      (i[..., 2] + dz) % g.shape[2]]
        return out

    def camo(self, p):
        col = np.broadcast_to(self.base, p.shape).copy()
        for k, (c, t) in enumerate(self.spots):
            n = 0.7 * self.noise(p, 9.0, k) + 0.3 * self.noise(p, 3.6, k + 3)
            n = np.clip(0.5 + (n - 0.5) * 2.3, 0, 1)
            col[n > t] = c
        return col

    # ------------------------------------------------------------------ the one skin pass
    def skin(self, c, color=None, camo=False, inner=(), mud=1.0, dust=1.0, grain=4, chips=True, interior=None):
        """Paint every face of a box: its base (a flat colour or the world-space camouflage), then dust on the
        faces that look up, mud splashed low down, worn edges and grain. Faces named in `inner` are inside the
        hull and get the interior paint instead."""
        self.seed += 1
        rng = np.random.default_rng(self.seed * 7 + (0 if self.nato else 3))
        icol = np.array(rgba(interior or self.interior)[:3], float)
        for fname in FACES:
            face = getattr(c, fname)
            if face.w == 0 or face.h == 0:
                continue
            p, n = face_points(c, fname)
            if fname in inner:
                col = np.broadcast_to(icol, p.shape).copy()
                col *= (0.92 + 0.1 * self.noise(p, 2.5, 6))[..., None]
                col *= np.clip(1.0 - (np.clip(30 - p[..., 1], 0, 12) / 40), 0.6, 1)[..., None]  # dimmer lower down
            else:
                if camo:
                    col = self.camo(p)
                else:
                    col = np.broadcast_to(np.array(rgba(color)[:3], float), p.shape).copy()
                up = n[1]
                if dust and up > 0.45:  # dust settles on what faces up
                    a = (0.12 + 0.3 * self.noise(p, 4.0, 4)) * dust * (1.4 if not self.nato else 1.0) * up
                    col = col + (self.dust - col) * np.clip(a, 0, 0.6)[..., None]
                if mud and up < 0.6:  # mud thrown up by the tyres
                    y = p[..., 1]
                    lim = 16.0 + 5.0 * self.noise(p, 3.0, 5)
                    a = np.clip((lim - y) / 12.0, 0, 1) ** 1.3 * mud
                    splat = rng.random(a.shape) < a * 0.9
                    col = col + (self.mud - col) * (a * 0.55)[..., None]
                    col[splat] = col[splat] * 0.4 + self.mud_wet * 0.6
                if chips and self.wear > 0 and face.w >= 3 and face.h >= 3:  # worn edges show bare metal
                    edge = np.zeros(col.shape[:2], bool)
                    edge[0, :] = edge[-1, :] = True
                    edge[:, 0] = edge[:, -1] = True
                    ch = edge & (rng.random(edge.shape) < 0.18 * self.wear)
                    col[ch] = col[ch] * 0.55 + np.array([70, 66, 60]) * 0.45
                    if not self.nato:  # sun-bleached, scuffed paint all over
                        sc = rng.random(edge.shape) < 0.025
                        col[sc] = col[sc] * 0.5 + np.array([60, 48, 38]) * 0.5
            if grain:
                col = col + rng.integers(-grain, grain + 1, col.shape[:2])[..., None]
            arr = np.concatenate([np.clip(col, 0, 255), np.full(col.shape[:2] + (1,), 255.0)], axis=2)
            c.img.paste(Image.fromarray(arr.astype(np.uint8), "RGBA"), (face.x, face.y))
        return c

    def armour(self, c, inner=(), seams=True, **kw):
        self.skin(c, camo=True, inner=inner, **kw)
        if seams:
            for fname in FACES:
                if fname not in inner:
                    seam(getattr(c, fname))
        return c

    def solid(self, c, color, inner=(), **kw):
        return self.skin(c, color=color, inner=inner, **kw)

    def metal(self, c, color=GUNMETAL, **kw):
        kw.setdefault("mud", 0.4)
        kw.setdefault("dust", 0.5)
        kw.setdefault("chips", False)
        self.skin(c, color=color, **kw)
        return c

    def inside(self, c, **kw):
        return self.skin(c, inner=FACES, **kw)

    def round_lit(self, c, color, ang, axis="z"):
        """Shade the four long faces of a turned square like a lit round bar (after skin)."""
        names = {"z": ("top", "left", "bottom", "right"), "x": ("top", "back", "bottom", "front")}[axis]
        for k, name in enumerate(names):
            face = getattr(c, name)
            f = 0.82 + 0.3 * math.cos(math.radians(90 * k + ang))
            for y in range(face.h):
                for x in range(face.w):
                    dk(face, x, y, f)


# ----------------------------------------------------------------------------------------------- the wheel
def tyre_paint(P, c, kind):
    """kind: 'tread' squares of the carcass, painted with a chunky directional tread and sidewalls."""
    P.solid(c, RUBBER, mud=0.0, dust=0.0, chips=False, grain=3)
    tint = np.array(rgba("#5a4a34" if P.nato else "#8a7656")[:3], float)
    for name in ("top", "bottom", "front", "back"):
        f = getattr(c, name)
        for y in range(f.h):
            for x in range(f.w):
                k = (y + (x if x < f.w // 2 else f.w - 1 - x)) % 4
                if k == 0:
                    f.px(x, y, "#0e0e10")
                elif k == 1:
                    f.px(x, y, "#2a2b2e")
        f.noise(3, P.seed)
    for name in ("right", "left"):
        f = getattr(c, name)
        cx = cy = (f.w - 1) / 2
        for y in range(f.h):
            for x in range(f.w):
                r = math.hypot(x - cx, y - cy)
                if r > f.w / 2 - 1.2:
                    f.px(x, y, "#2b2c2f")  # the shoulder lugs
                elif abs(r - f.w * 0.34) < 0.6:
                    f.px(x, y, "#303135")  # moulded ring
                # dust and dried mud on the sidewall
                if (x * 7 + y * 13 + P.seed) % 5 == 0 and y > f.h * 0.4:
                    f.px(x, y, mix(f.get(x, y), tuple(int(v) for v in tint) + (255,), 0.5))


def build_wheel(m, P, name, side, z):
    cx = side * TXC
    b = m.bone(name, (cx, AY, z), "body")
    x0, x1 = (TX0, TX1) if side > 0 else (-TX1, -TX0)
    # carcass: three squares turned 30 degrees apart make a 12-sided tyre
    for i, c in enumerate(disc_x(b, cx, AY, z, 8.4, x0, x1, 4)):
        tyre_paint(P, c, "tread")
    # chunky lugs, alternating sides of the tread: a round, knobbly silhouette
    for k in range(16):
        ang = 22.5 * k + 11.25
        lx0 = x0 if k % 2 == 0 else x1 - 4
        bx(b, lx0, AY - WR - 0.2, z - 1.5, lx0 + 4, AY - WR + 0.8, z + 1.5, (ang, 0, 0),
           (cx, AY, z), -0.2, flat=RUBBER if k % 4 else "#232427")
    # the rim and hub on the outer face
    out = x1 if side > 0 else x0  # outer face of the tyre
    rx0 = out - 0.8 if side > 0 else out - 0.2
    for i, c in enumerate(disc_x(b, cx, AY, z, 5.2, rx0, rx0 + 1, 3)):
        P.solid(c, P.pal["base"], mud=0.6, dust=0.3)
        o = c.left if side > 0 else c.right
        cc = (o.w - 1) / 2
        for y in range(o.h):
            for x in range(o.w):
                r = math.hypot(x - cc, y - cc)
                if r > cc - 0.6:
                    dk(o, x, y, 0.62)
                elif abs(r - cc * 0.55) < 0.5:
                    dk(o, x, y, 0.8)
    hx0 = out + 0.2 if side > 0 else out - 1.2
    hub = disc_x(b, cx, AY, z, 2.6, hx0, hx0 + 1, 2)
    for c in hub:
        P.metal(c, shade(P.pal["base"], 0.8))
    # wheel nuts round the hub
    for k in range(8):
        a = math.radians(45 * k + 22.5)
        yy, zz = AY + 3.7 * math.cos(a), z + 3.7 * math.sin(a)
        nx = out - 0.1 if side > 0 else out - 0.9
        bx(b, nx, yy - 0.5, zz - 0.5, nx + 1, yy + 0.5, zz + 0.5, None, None, -0.22, flat="#9a9886")
    # the central-tyre-inflation valve cap
    cx0 = out + 1.0 if side > 0 else out - 2.0
    bx(b, cx0, AY - 1, z - 1, cx0 + 1, AY + 1, z + 1, None, None, -0.1, flat="#5c5e52")
    return b


# ----------------------------------------------------------------------------------------------- the model
def build_apc(team: str) -> Model:
    P = Painter(team)
    pal = P.pal
    m = Model("vehicle_apc", bounds=(8.5, 4.6, 2.0))
    m.bone("root", (0, 0, 0))
    body = m.bone("body", (0, 0, 0), "root")
    turret = m.bone("turret", T, "body")
    barrel = m.bone("barrel", TRUN, "turret")
    ramp = m.bone("ramp", RAMP_PIVOT, "body")
    base = pal["base"]
    trim = pal["trim"]

    # ================================================================ hull
    # the nose: a wedge whose top face is the glacis and whose front face is the steep lower bow
    nose_b = gbox(body, -19.5, 19.5, 0, 26, -7, 0)
    P.armour(nose_b, inner=("back",))
    g = nose_b.top  # the glacis: weld seams, the driver's side emblem, a cover plate
    panel_lines(g, ys=(6, 15), f=0.78)
    bolts(g, step=5, inset=1)
    emblem(g, team, cx=29, cy=16, r=5)
    rect(nose_b, "top", -18, -4, NOSE_Z + 19, NOSE_Z + 24, f=0.9)
    nose_a = gbox(body, -14, 14, 0.5, 26.5, -15.5, -0.5)
    P.armour(nose_a, inner=("back", "top"))
    panel_lines(nose_a.front, ys=(5,), f=0.8)
    bolts(nose_a.front, step=4, inset=1)
    # trim vane folded flat against the bow
    vane = gbox(body, -15, 15, -1, 0, -12, -1)
    P.armour(vane)
    slats(vane.front, every=4, f=0.82, y0=1, y1=vane.front.h - 1, vertical=True)
    for x in (-13, 12):
        gbox(body, x, x + 1, -1.6, 0.4, -10, -8, flat=DARK, infl=-0.1)
        gbox(body, x, x + 1, -1.6, 0.4, -4, -2, flat=DARK, infl=-0.1)

    # lower hull between the wheels; its top is the crew floor
    lower = bx(body, -LHW, 9, -44, LHW, SY0, 52)
    P.armour(lower, inner=("top",), seams=False)
    for x in range(lower.top.w):
        for y in range(lower.top.h):
            if (x + y) % 3 == 0 and x % 2 == 0:
                dk(lower.top, x, y, 0.88)  # chequer plate
    for f in (lower.right, lower.left):
        f.fill(shade(f.get(2, 2), 0.6))  # the wheel wells are in shadow
        f.noise(4, 3)
    # belly: a shallow V
    bx(body, -11, 8, -42, 11, 9, 50, flat="#2e2b25")
    bx(body, -7, 7, -40, 7, 8, 48, flat="#28251f")

    # sponsons over the wheels
    for side in (1, -1):
        s = bx(body, 14 if side > 0 else -21, SY0, -46, 21 if side > 0 else -14, SY1, REAR)
        P.armour(s, inner=("right" if side > 0 else "left", "top"))
        o = s.left if side > 0 else s.right
        # access panels and bolts along the side; tex u runs front->rear on the left, rear->front on the right
        for zp in (-30, -2, 26):
            rect(s, "left" if side > 0 else "right", zp, zp + 18, SY1 - 1.5, SY0 + 1.5, f=0.93)
            for zz in (zp, zp + 17):
                rect(s, "left" if side > 0 else "right", zz, zz + 1, SY1 - 1.5, SY0 + 1.5, f=0.72)
            rect(s, "left" if side > 0 else "right", zp, zp + 18, SY1 - 1.5, SY1 - 2.5, f=0.72)
            rect(s, "left" if side > 0 else "right", zp, zp + 18, SY0 + 2.5, SY0 + 1.5, f=0.8)
        panel_lines(o, ys=(1,), f=0.8)
        bolts(o, step=5, inset=1, rows=(True, False))
        dkface = s.bottom
        for y in range(dkface.h):
            for x in range(dkface.w):
                dk(dkface, x, y, 0.45)
        s.front.fill("#2a2620")

    # upper hull sides, leaning in
    for side in (1, -1):
        u = side_box(body, side, -1, 0, 0, UP_L, -30, REAR)
        P.armour(u, inner=("right" if side > 0 else "left",))
        o = "left" if side > 0 else "right"
        of = getattr(u, o)
        # vision blocks over the troop compartment and the driver
        for zc in (14.5, 31.0, 47.5) + ((-24.0,) if side > 0 else ()):
            rect(u, o, zc - 1.5, zc + 1.5, SY1 + 6.5, SY1 + 4.5, GLASS)
            rect(u, o, zc - 2.5, zc + 2.5, SY1 + 7.5, SY1 + 6.5, f=0.7)
        emblem(of, team, cx=int(round(tex_uv(u, o, 5.0, 0)[0])), cy=4, r=4)
        bolts(of, step=6, inset=1, rows=(True, False))
        panel_lines(of, xs=(int(tex_uv(u, o, -14.0, 0)[0]), int(tex_uv(u, o, 12.0, 0)[0])), f=0.8)

    # roof plates (the driver's hatch and the long troop hatch are left open)
    roof = [(-18.5, 18.5, -30, -27), (-18.5, 6.5, -27, -17), (16.5, 18.5, -27, -17), (-18.5, 18.5, -17, -14),
            (-18.5, 18.5, -14, 12), (-18.5, 18.5, 12, 14), (9.5, 18.5, 14, 48), (-18.5, -9.5, 14, 48),
            (-18.5, 18.5, 48, 54)]
    roofs = []
    for x0, x1, z0, z1 in roof:
        r = bx(body, x0, RY - 1, z0, x1, RY, z1)
        P.armour(r, inner=("bottom",), mud=0)
        bolts(r.top, step=5, inset=1)
        roofs.append(r)
    # engine air intake louvres on the right of the front roof
    intake = bx(body, -17, RY, -26, -3, RY + 1, -18)
    P.armour(intake, mud=0)
    slats(intake.top, every=2, f=0.4)
    # the turret ring's armoured collar on the hull roof
    ringplate = disc_y(body, T[0], T[2], 12.5, RY - 0.1, RY + 0.9, 2)
    for c in ringplate:
        P.armour(c, mud=0, seams=False)
        bolts(c.top, step=3, inset=0)

    # driver: hatch opening, periscopes, the hatch swung up on its outboard hinge, seat and dash inside
    for x in (7.0, 10.5, 14.0):
        p = bx(body, x, RY, -29.5, x + 2, RY + 2, -27.5)
        P.metal(p, DARK)
        p.front.fill(GLASS)
        p.front.px(0, 0, "#9ec4d4")
    sp = bx(body, 16.5, RY, -26, 18.5, RY + 2, -24)
    P.metal(sp, DARK)
    sp.left.fill(GLASS)
    lid = bx(body, 6.5, RY, -27, 16.5, RY + 1, -17, (0, 0, 100), (16.5, RY, -22))
    P.armour(lid, inner=("bottom",), mud=0)
    rect(lid, "top", 8, 15, -24, -20, f=0.85)
    bx(body, 15.5, RY, -26, 17.5, RY + 1, -24, None, None, -0.2, flat=DARK)  # hinge
    bx(body, 15.5, RY, -20, 17.5, RY + 1, -18, None, None, -0.2, flat=DARK)
    seat = bx(body, 8, SY0, -22, 15, 25, -16)
    P.solid(seat, P.seat, mud=0, dust=0, chips=False)
    dash = bx(body, 7, 27, -29, 16, 31, -26)
    P.solid(dash, "#2d2f2c", mud=0, dust=0, chips=False)
    dash.back.fill("#6fc27a", 1, 1, 3, 2)
    dash.back.fill("#d8b840", 5, 1, 7, 2)
    bx(body, 10.5, 27, -25.5, 12.5, 30, -24.5, (-30, 0, 0), (11.5, 27, -25), 0.0, flat="#1b1b1b")  # steering column
    bx(body, 9, 29, -25, 14, 30, -24, (-30, 0, 0), (11.5, 29.5, -24.5), 0.0, flat="#1b1b1b")  # wheel

    # troop compartment: front bulkhead, back-to-back benches, kit on the walls
    bulk = bx(body, -14, SY0 + 0.5, 12, 14, RY - 1, 13)
    P.inside(bulk)
    rect(bulk, "back", -12, -6, 32, 26, "#3e4a34")  # radio
    rect(bulk, "back", -11, -7, 31, 30, "#6fc27a")
    backrest = bx(body, -1.5, SY0, 15, 1.5, 33, 47)
    P.inside(backrest)
    for fn in ("left", "right"):
        f = getattr(backrest, fn)
        f.fill(P.seat, 0, 0, None, 6)
        for x in range(0, f.w, 8):
            f.vline(x, shade(P.seat, 0.7), 0, 6)
        f.hline(6, shade(P.interior, 0.7))
    for side in (1, -1):
        bench = bx(body, 1.5 if side > 0 else -8.5, SY0, 15, 8.5 if side > 0 else -1.5, 27, 47)
        P.inside(bench)
        bench.top.fill(P.seat)
        bench.top.noise(4, 5)
        for y in range(0, bench.top.h, 8):
            bench.top.hline(y, shade(P.seat, 0.7))
        bench.top.border(shade(P.seat, 0.6))
        o = bench.left if side > 0 else bench.right
        o.fill(shade(P.interior, 0.55))
        o.hline(0, P.seat)
        o.hline(1, shade(P.seat, 0.8))
    bx(body, 10, SY0, 30, 13, 22, 36, flat="#56603c")  # ammo cans
    bx(body, 10, 22, 31, 13, 24, 35, flat="#4d5636")
    bx(body, -13, SY0, 38, -10, 23, 44, flat="#56603c")
    bx(body, 11, 22, 13, 13, 29, 15, None, None, -0.25, flat="#b02a22")  # fire extinguisher
    bx(body, -13, 29, 18, -12, 30, 44, None, None, -0.2, flat="#3a3a3a")  # grab rail
    bx(body, 12, 29, 18, 13, 30, 44, None, None, -0.2, flat="#3a3a3a")

    # the long troop hatch: four doors folded open onto the roof, a coaming round the opening
    for side in (1, -1):
        for z0 in (14.5, 31.5):
            d = bx(body, 9.5 if side > 0 else -18.5, RY, z0, 18.5 if side > 0 else -9.5, RY + 1, z0 + 16)
            P.armour(d, inner=("top",), mud=0)
            rect(d, "top", 11 if side > 0 else -17, 17 if side > 0 else -11, z0 + 3, z0 + 13, f=0.85)
            bx(body, (12 if side > 0 else -15), RY + 1, z0 + 7, (15 if side > 0 else -12), RY + 2, z0 + 9,
               None, None, -0.25, flat="#3a3a3a")  # handle
            for zh in (z0 + 2, z0 + 12):
                bx(body, 9 if side > 0 else -10, RY, zh, 10 if side > 0 else -9, RY + 1, zh + 2, None, None, -0.15,
                   flat=DARK)
    for z0 in (13.5, 47.5):
        lip = bx(body, -9.5, RY - 0.5, z0, 9.5, RY + 0.5, z0 + 1)
        P.armour(lip, mud=0, seams=False)

    # wheel housings: flared arches over every tyre, skirts between them
    for side in (1, -1):
        fx0, fx1 = (19.0, 22.0) if side > 0 else (-22.0, -19.0)
        for z in AXLES:
            for phi in (-66, -33, 33, 66):
                a = bx(body, fx0, AY + 10.5, z - 3, fx1, AY + 11.5, z + 3, (-phi, 0, 0), (0, AY, z))
                P.armour(a, seams=False)
                a.bottom.fill("#2a2620")
        sx0, sx1 = (20.0, 21.0) if side > 0 else (-21.0, -20.0)
        for z0, z1, y0 in ((-5, 3, 11), (44, REAR, 11), (-27, -24, 14), (22, 25, 14)):
            sk = bx(body, sx0, y0, z0, sx1, SY0, z1)
            P.armour(sk, inner=("right" if side > 0 else "left",), seams=False)
        # mud flap behind the rear tyres
        bx(body, 15 if side > 0 else -21, 7, 44, 21 if side > 0 else -15, 13, 45, None, None, -0.3, flat="#202022")

    # headlights with brush guards
    for side in (1, -1):
        hx0 = 14.5 if side > 0 else -18.5
        hl = bx(body, hx0, 24, -53.5, hx0 + 4, 27, -50.5)
        P.metal(hl, shade(base, 0.85))
        hl.front.fill("#1c1c1c")
        hl.front.px(1 if side > 0 else 2, 1, LENS)
        hl.front.px(1 if side > 0 else 2, 2, shade(LENS, 0.8))
        hl.front.px(3 if side > 0 else 0, 1, AMBER)
        hl.front.px(2 if side > 0 else 1, 1, "#fff8d8")
        gx = (hx0 - 0.5, hx0 + 1.5, hx0 + 3.5)
        for x in gx:
            bx(body, x, 23.5, -55, x + 1, 28.5, -54, None, None, -0.3, flat=DARK)
        bx(body, hx0 - 0.5, 27.5, -55, hx0 + 4.5, 28.5, -54, None, None, -0.3, flat=DARK)
        bx(body, hx0 - 0.5, 23.5, -55, hx0 + 4.5, 24.5, -54, None, None, -0.3, flat=DARK)
        bx(body, hx0 - 0.5, 27.5, -55, hx0 + 0.5, 28.5, -50, None, None, -0.3, flat=DARK)
        bx(body, hx0 + 3.5, 27.5, -55, hx0 + 4.5, 28.5, -50, None, None, -0.3, flat=DARK)
        # tow hooks on the bow
        tx = 8 if side > 0 else -10
        bx(body, tx, 12.5, -49, tx + 2, 15.5, -46, None, None, -0.1, flat=DARK)
        bx(body, tx - 0.5, 11.5, -50, tx + 2.5, 12.5, -48, None, None, -0.2, flat="#3c3d40")
        # rear-view mirror on a stalk at the bow corner
        my = glacis_pt(5.0, 0.0)
        bx(body, side * 20.5 - 0.5, my[0], my[1] - 0.5, side * 20.5 + 0.5, my[0] + 5, my[1] + 0.5, None, None, -0.3,
           flat=DARK)
        bx(body, side * 20.5 - 0.5, my[0] + 4, my[1] - 1.5, side * 20.5 + 0.5, my[0] + 7, my[1] + 0.5, None, None,
           -0.1, flat="#2e3134")
        # indicator on the sponson corner
        bx(body, side * 21 - (0 if side > 0 else 1), 25.5, -46.5, side * 21 + (1 if side > 0 else 0), 26.5, -45.5, None,
           None, -0.15, flat=AMBER)

    # spare wheel on the right of the glacis (engine side), on a bracket
    ctr_y, ctr_z = glacis_pt(11.0, 3.9)
    pc = (-9.5, ctr_y, ctr_z)
    for i in range(3):
        rr = euler(rot_matrix(G_ANG, 0, 0) @ rot_matrix(0, 30.0 * i, 0))
        c = bx(body, pc[0] - 8, pc[1] - 3.5, pc[2] - 8, pc[0] + 8, pc[1] + 3.5, pc[2] + 8, rr, pc, 0.2)
        tyre_paint(P, c, "spare")
        for fname in ("top",):
            f = getattr(c, fname)
            cc = (f.w - 1) / 2
            for y in range(f.h):
                for x in range(f.w):
                    r = math.hypot(x - cc, y - cc)
                    if r > f.w / 2 - 1.2:
                        f.px(x, y, "#2b2c2f")
    hy, hz = glacis_pt(11.0, 7.3)
    for i in range(2):
        rr = euler(rot_matrix(G_ANG, 0, 0) @ rot_matrix(0, 45.0 * i, 0))
        c = bx(body, -14.5, hy - 0.5, hz - 5, -4.5, hy + 0.5, hz + 5, rr, (-9.5, hy, hz))
        P.solid(c, base, mud=0, chips=False)
        cc = (c.top.w - 1) / 2
        for y in range(c.top.h):
            for x in range(c.top.w):
                if math.hypot(x - cc, y - cc) < 1.6:
                    c.top.px(x, y, shade(base, 0.6))
    gbox(body, -10.5, -8.5, 3, 19, 0, 4, flat=DARK, infl=-0.2)  # clamp bar under the wheel
    gbox(body, -10, -9, 10, 12, 0, 9, flat="#3c3d40", infl=-0.1)  # the clamp's screw

    # exhaust grille and silencer on the right side (the engine is front right)
    gr = side_box(body, -1, -0.5, 0.5, 1, 7, -28, -16)
    P.metal(gr, shade(base, 0.7))
    slats(getattr(gr, "right"), every=2, f=0.35, vertical=True)
    ex = bx(body, -23, 23, -25, -21, 27, -20)
    P.metal(ex, "#3c3330", mud=0.3)
    ex.right.fill(BLACK, 1, 1, 4, 3)
    for x in range(1, 4):
        ex.right.px(x, 1, "#3a2c24")
    bx(body, -23.5, 22.5, -26, -22.5, 27.5, -19, None, None, -0.2, flat="#4a4440")  # heat shield

    # stowage bins on the upper sides, latches, tools and a tow cable
    for side in (1, -1):
        for z0 in (17.0, 33.0):
            bin_ = side_box(body, side, 0, 3, 1, 6, z0, z0 + 13)
            P.armour(bin_)
            o = "left" if side > 0 else "right"
            of = getattr(bin_, o)
            panel_lines(of, ys=(1,), f=0.7)
            for zl in (z0 + 2, z0 + 10):
                side_box(body, side, 2.6, 3.6, 3, 5, zl, zl + 1, flat=DARK, infl=-0.2)
        # grab handle and step for the crew
        side_box(body, side, 0, 1, 7, 8, -27 if side > 0 else 2, -21 if side > 0 else 8, flat="#3a3a3a", infl=-0.25)
        # step for the crew
        bx(body, 21 if side > 0 else -23, 21, -26, 23 if side > 0 else -21, 22, -22, None, None, -0.1, flat=DARK)
    for z0, z1 in ((-12.0, 10.0),):  # tow cable on the left sponson
        bx(body, 21, 25.5, z0, 22, 26.5, z1, None, None, -0.25, flat="#4a4a48")
        bx(body, 21, 23.5, z0 + 1, 22, 24.5, z1 - 1, None, None, -0.25, flat="#4a4a48")
        bx(body, 21, 23.5, z0, 22, 26.5, z0 + 1, None, None, -0.2, flat="#3a3a38")
        bx(body, 21, 23.5, z1 - 1, 22, 26.5, z1, None, None, -0.2, flat="#3a3a38")
    bx(body, -22, 25, -6, -21, 26, 12, None, None, -0.25, flat="#6a4a2a")  # shovel handle
    bx(body, -22, 24, 12, -21, 27, 16, None, None, -0.15, flat="#3a3d36")  # shovel blade
    bx(body, -22, 22, -2, -21, 23, 14, None, None, -0.25, flat="#6a4a2a")  # pick handle
    bx(body, -22, 20.5, 13, -21, 24.5, 14, None, None, -0.2, flat="#3a3d36")  # pick head

    # rear: frame round the ramp, lights, jerry cans, tow hooks
    for side in (1, -1):
        post = bx(body, 12.5 if side > 0 else -18.5, 9.5, 51.5, 18.5 if side > 0 else -12.5, RY - 1, 54.5)
        P.armour(post)
        bolts(post.back, step=4, inset=1, cols=True)
        bx(body, (14.5 if side > 0 else -16.5), 31, 54.2, (16.5 if side > 0 else -14.5), 33, 55.2, None, None, -0.1,
           flat=RED)
        bx(body, (14.5 if side > 0 else -16.5), 29, 54.2, (16.5 if side > 0 else -14.5), 30, 55.2, None, None, -0.1,
           flat=AMBER)
        jc = bx(body, 13.5 if side > 0 else -17.5, 18, 54.5, 17.5 if side > 0 else -13.5, 26, 57.5)
        P.solid(jc, "#4e5a36" if P.nato else "#7a6a44", mud=0.6)
        for f in (jc.back, jc.left, jc.right):
            for k in range(min(f.w, f.h)):
                dk(f, k, k + 1, 0.75)
                dk(f, f.w - 1 - k, k + 1, 0.75)
        jc.top.fill("#2a2a2a", 0, 0, 2, 1)
        bx(body, 13 if side > 0 else -18, 21, 54.5, 18 if side > 0 else -13, 22, 57.5, None, None, -0.25, flat=DARK)  # strap
        bx(body, (14.5 if side > 0 else -16.5), 9.5, 54, (16.5 if side > 0 else -14.5), 12.5, 56, None, None, -0.1,
           flat=DARK)  # tow hook
    lintel = bx(body, -12.5, 33.5, 51.5, 12.5, RY - 1, 54.5)
    P.armour(lintel, inner=("bottom",))
    bx(body, -2, 30.5, 54.5, 2, 33.5, 55.5, None, None, -0.1, flat="#2e3134")  # convoy light
    bx(body, -1, 31.5, 54.9, 1, 32.5, 55.9, None, None, -0.1, flat="#e8e0b0")
    for side in (1, -1):  # whip antennas at the rear corners of the roof
        ax = 15 if side > 0 else -17
        bx(body, ax, RY, 50, ax + 2, RY + 2, 52, None, None, 0.0, flat=DARK)
        bx(body, ax + 0.5, RY + 2, 50.5, ax + 1.5, RY + 30, 51.5, None, None, -0.36, flat=BLACK)

    # ================================================================ ramp (hinged along its bottom edge)
    rp = bx(ramp, -12.5, 9, 52, 12.5, 34, 54)
    P.armour(rp, inner=("front",))
    b_ = rp.back
    panel_lines(b_, xs=(3, b_.w - 4), f=0.82)
    panel_lines(b_, ys=(5, b_.h - 4), f=0.82)
    bolts(b_, step=4, inset=1, cols=True)
    emblem(b_, team, cx=6, cy=7, r=3)
    door = bx(ramp, -10.5, 13, 53.5, -2.5, 31, 54.5)
    P.armour(door)
    rect(door, "back", -7.5, -5.5, 27, 25.5, GLASS)
    bx(ramp, -5, 20, 54.5, -3, 21, 55.5, None, None, -0.2, flat="#3a3a3a")  # door handle
    for y0 in (14.0, 27.0):
        bx(ramp, -11.5, y0, 53.5, -10.5, y0 + 3, 55.5, None, None, -0.15, flat=DARK)  # door hinges
    for x in (4.0, 9.0):  # grab handles
        bx(ramp, x, 18, 54.3, x + 1, 26, 55.3, None, None, -0.3, flat="#3a3a3a")
    for x in (-11.0, -2.0, 7.0):  # ramp hinges
        bx(ramp, x, 8.5, 53, x + 4, 10.5, 55, None, None, -0.1, flat=DARK)
    bx(ramp, 10, 30, 54, 12, 33, 55, None, None, -0.15, flat="#3a3a3a")

    # ================================================================ wheels
    for i, z in enumerate(AXLES):
        build_wheel(m, P, f"wheel_l{i}", 1, z)
    for i, z in enumerate(AXLES):
        build_wheel(m, P, f"wheel_r{i}", -1, z)

    # ================================================================ turret
    tx, ty, tz = T
    for c in disc_y(turret, tx, tz, 11, ty, ty + 2, 2):
        P.armour(c, mud=0, seams=False)
        bolts(c.front, step=3, inset=0, rows=(True, False))
    core = bx(turret, -9, ty + 1, -13, 9, ty + 6, 10)
    P.armour(core, mud=0, inner=("top",))
    for x0, x1, z0, z1 in ((-9, 9, -13, -9), (-9, 9, 1, 10), (5, 9, -9, 1), (-9, -5, -9, 1)):
        up = bx(turret, x0, ty + 6, z0, x1, ty + 10, z1)
        P.armour(up, mud=0)
        bolts(up.top, step=4, inset=1)
        for fn, cond in (("front", z0 == 1), ("back", z1 == -9), ("left", x1 == -5), ("right", x0 == 5)):
            if cond:  # the faces round the hatch opening
                f = getattr(up, fn)
                f.fill(P.interior)
                f.noise(3, 2)
    for side in (1, -1):
        sp_ = bx(turret, (9 if side > 0 else -11), ty + 1, -13, (11 if side > 0 else -9), ty + 10, 9,
                 (0, 0, -side * 9.46), (side * 11, ty + 1, 0))
        P.armour(sp_, mud=0, inner=("right" if side > 0 else "left",))
        o = sp_.left if side > 0 else sp_.right
        bolts(o, step=4, inset=1)
        cheek = bx(turret, (4.5 if side > 0 else -11.5), ty - 1, -17, (11.5 if side > 0 else -4.5),
                   ty + 1, -7, (66.04, 0, 0), (0, ty + 1, -17))
        P.armour(cheek, mud=0)
        bolts(cheek.top, step=3, inset=1)
        # smoke grenade dischargers: a row of four tubes angled forward and up
        mx0 = 10.5 if side > 0 else -13.5
        mount = bx(turret, mx0, ty + 5, -2, mx0 + 3, ty + 6, 9)
        P.metal(mount, shade(base, 0.75))
        for k in range(4):
            zc = -0.5 + 2.6 * k
            tb = bx(turret, mx0 + 0.5, ty + 6, zc - 2, mx0 + 2.5, ty + 8, zc + 2, (-35, 0, 0), (mx0 + 1.5, ty + 6, zc))
            P.solid(tb, base, mud=0, chips=False)
            tb.front.fill("#141414")
            tb.front.border(shade(base, 0.6))
        # grab rail along the turret side
        side_rx = side * 11.3
        bx(turret, side_rx - 0.5, ty + 3.5, -9, side_rx + 0.5, ty + 4.5, 0, None, None, -0.3, flat="#3a3a3a")
    # front plate under the mantlet
    lowf = bx(turret, -4.5, ty + 1, -16, 4.5, ty + 2, -12)
    P.armour(lowf, mud=0)
    # bustle at the rear with a stowage basket
    bustle = bx(turret, -8, ty + 2, 10, 8, ty + 8, 14)
    P.armour(bustle, mud=0)
    bolts(bustle.back, step=4, inset=1)
    roll = bx(turret, -7, ty + 8, 10.5, 7, ty + 10, 13.5)
    P.solid(roll, P.canvas, mud=0, chips=False)
    for x in range(1, roll.top.w, 4):
        roll.top.vline(x, shade(P.canvas, 0.7))
        roll.back.vline(x, shade(P.canvas, 0.7))
    for x0, x1, z0, z1 in ((-8.5, 8.5, 14, 15), (-8.5, -7.5, 9, 15), (7.5, 8.5, 9, 15)):
        bx(turret, x0, ty + 10, z0, x1, ty + 11, z1, None, None, -0.3, flat="#3a3a3a")
    for x in (-8.5, -0.5, 7.5):
        bx(turret, x, ty + 7, 14, x + 1, ty + 11, 15, None, None, -0.3, flat="#3a3a3a")
    # gunner's sight (front right) and commander's panoramic sight (rear left)
    gs = bx(turret, -8.5, ty + 10, -12.5, -4.5, ty + 13, -8.5)
    P.armour(gs, mud=0, seams=False)
    gs.front.fill(GLASS, 0, 1, 4, 3)
    gs.front.px(0, 1, "#9ec4d4")
    P.solid(bx(turret, -9, ty + 13, -13, -4, ty + 14, -10, None, None, -0.1), shade(base, 0.8), mud=0)  # armoured hood
    bx(turret, 4.5, ty + 10, 3.5, 6.5, ty + 14, 5.5, flat=DARK)
    ps = bx(turret, 3.5, ty + 14, 2.5, 7.5, ty + 17, 6.5)
    P.armour(ps, mud=0, seams=False)
    ps.front.fill(GLASS, 0, 1, 4, 2)
    ps.front.px(3, 1, "#9ec4d4")
    P.solid(bx(turret, 3, ty + 17, 2, 8, ty + 18, 7, None, None, -0.1), shade(base, 0.8), mud=0)
    # the gunner's hatch, open and standing up behind him, and a ring round the opening
    hl_ = bx(turret, -4.5, ty + 10, 1, 4.5, ty + 11, 10, (80, 0, 0), (0, ty + 10, 1))
    P.armour(hl_, mud=0, inner=("top",))
    rect(hl_, "bottom", -3, 3, 3, 8, f=0.85)
    bx(turret, -1, ty + 11, 5, 1, ty + 12, 7, (80, 0, 0), (0, ty + 10, 1), -0.25, flat="#3a3a3a")
    for x0, x1, z0, z1 in ((-5.5, 5.5, -10, -9), (-5.5, 5.5, 1, 2), (-5.5, -4.5, -9, 1), (4.5, 5.5, -9, 1)):
        P.solid(bx(turret, x0, ty + 10, z0, x1, ty + 11, z1, None, None, -0.15), shade(base, 0.7), mud=0, chips=False)
    # antenna, lifting eyes, a laser warning receiver
    bx(turret, -8, ty + 10, 6, -6, ty + 12, 8, flat=DARK)
    bx(turret, -7.5, ty + 12, 6.5, -6.5, ty + 36, 7.5, None, None, -0.36, flat=BLACK)
    for x, z in ((7, -11), (-7, 8.5), (7, 8.5)):
        bx(turret, x - 0.5, ty + 10, z - 0.5, x + 0.5, ty + 11, z + 0.5, None, None, -0.05, flat=DARK)
    lw = bx(turret, -2, ty + 10, -12.5, 2, ty + 12, -10.5)
    P.metal(lw, shade(base, 0.8))
    lw.front.fill("#2a2a2a", 1, 0, 3, 1)

    # ================================================================ autocannon and coaxial MG
    px_, py_, pz_ = TRUN
    mant = bx(barrel, -4.5, py_ - 4, -18, 4.5, py_ + 4, -13)
    P.armour(mant, mud=0)
    bolts(mant.front, step=3, inset=1)
    mf = bx(barrel, -3.5, py_ - 3, -19, 3.5, py_ + 3, -18)
    P.armour(mf, mud=0, seams=False)
    for i, c in enumerate(rod_z(barrel, 0, py_, -27, -19, 2.2, 3)):
        P.metal(c, shade(base, 0.85), mud=0, chips=True)
        P.round_lit(c, base, 30 * i)
        panel_lines(c.top, ys=(2, 5), f=0.75)
    for i, c in enumerate(rod_z(barrel, 0, py_, -33, -27, 1.5, 2)):
        P.metal(c, "#3a3d36", mud=0)
        P.round_lit(c, "#3a3d36", 45 * i)
    for i, c in enumerate(rod_z(barrel, 0, py_, -57, -33, 0.95, 2)):
        P.metal(c, "#2e3032", mud=0)
        P.round_lit(c, "#2e3032", 45 * i)
    for z in (-47.0, -44.0, -41.0, -38.0, -35.0):  # cooling ribs
        rod_z(barrel, 0, py_, z, z + 1, 1.35, 2, flat="#232527")
    for i, c in enumerate(rod_z(barrel, 0, py_, -61, -57, 1.6, 2)):  # muzzle brake
        P.metal(c, "#2a2c2e", mud=0)
        for fn in ("top", "bottom", "left", "right"):
            f = getattr(c, fn)
            for y in range(f.h):
                for x in range(f.w):
                    if (fn in ("top", "bottom") and y % 2 == 1 and 0 < x < f.w - 1) or \
                       (fn in ("left", "right") and x % 2 == 1 and 0 < y < f.h - 1):
                        f.px(x, y, "#0c0c0c")
        c.front.fill("#0a0a0a", 1, 1, 2, 2)
    bx(barrel, -0.5, py_ - 0.5, -61.3, 0.5, py_ + 0.5, -60.3, None, None, 0.0, flat="#050505")  # bore
    bx(barrel, -0.5, py_ - 2.5, -38, 0.5, py_ - 1.5, -27, None, None, -0.15, flat="#3a3d36")  # recuperator
    # dual ammo feed chutes curving in from the turret walls
    for side in (1, -1):
        for k, (z0, ang) in enumerate(((-24.0, 0.0), (-21.0, -25.0))):
            ch = bx(barrel, side * 2.2 - 1, py_ - 1, z0, side * 2.2 + 1, py_ + 1, z0 + 3, (0, side * ang, 0),
                    (side * 2.2, py_, z0 + 1.5), -0.1)
            P.solid(ch, "#3f4636" if P.nato else "#5e5440", mud=0, chips=False)
            slats(ch.top, every=1, f=0.8, x0=0, y0=0)
    # coaxial machine gun beside the cannon
    coax = bx(barrel, -5, py_ - 4, -21, -2, py_ - 1, -18)
    P.metal(coax, "#2a2c2e", mud=0)
    bx(barrel, -4, COAX[1] - 0.5, COAX[2], -3, COAX[1] + 0.5, -21, None, None, -0.15, flat="#1a1b1d")
    bx(barrel, -4.5, COAX[1] - 1, -23, -2.5, COAX[1] + 1, -21, None, None, -0.15, flat="#202224")

    # ----------------------------------------------------------------- pack the texture
    m.pack()
    return m


def _cubes(m):
    return sum(len(b.cubes) for b in m.bones)


SPECS = {"apc": dict(
    seats=[(11.5, 28.5, -22.0),   # 0 driver: front left, head and shoulders out of the driver's hatch
           (0.0, 38.5, -4.0),     # 1 gunner: on the turret ring axis, chest and head out of the turret hatch
           (5.0, 28.5, 22.0),     # 2-5 passengers on the back-to-back benches, facing outward (+X / -X),
           (-5.0, 28.5, 22.0),    #     heads and shoulders out of the long open roof hatch
           (5.0, 28.5, 40.0),
           (-5.0, 28.5, 40.0)],
    wheel_radius=WR,
    turret_pivot=T, barrel_pivot=TRUN, muzzle=MUZZLE, coax_muzzle=COAX,
    exhaust=EXHAUST, ramp_pivot=RAMP_PIVOT,
    length=REAR - NOSE_Z, width=2 * HW, height=RY,
    cubes=None)}


def _count():
    SPECS["apc"]["cubes"] = _cubes(build_apc("nato"))


_count()
