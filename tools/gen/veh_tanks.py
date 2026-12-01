"""The two main battle tanks: NATO's M1A2-Abrams-style tank and Red Fang's T-72B-style tank.

Built with modelkit like the other vehicles in models.py. 16 model units = 1 block = 1 metre; ground at y = 0;
the tanks face -Z and their left side is +X. Bones (both tanks):

    root > body                       hull, tracks, skirts and everything static
           body > rw_l0 .. rw_lN      left running gear (+X), front to rear: idler, road wheels, drive sprocket
           body > rw_r0 .. rw_rN      the same on the right (-X); each pivots on its axle and spins about X
           body > turret              turns about Y on the turret ring axis
                  turret > barrel     elevates about X on the trunnions (negative X rotation lifts the muzzle)
                  turret > (static helper bones: smoke discharger banks)

Round parts (wheels, gun tube, drums, cupolas, the T-72's dome) are regular polygons made of bars: n slim boxes
turned evenly about the part's axis, each as long as the diameter and as wide as one polygon face.
"""
from __future__ import annotations

import math
import random

import numpy as np
from PIL import Image

from modelkit import Model, mix, rgba, shade
from models import emblem, vehicle_palette

NAMES = ("right", "front", "left", "back", "top", "bottom")
SIDES = ("right", "front", "left", "back")


def hx(c):
    r, g, b, _a = rgba(c)
    return "#%02x%02x%02x" % (r, g, b)


# =========================================================================== noise and painting

_GRID = np.random.default_rng(90210).random((256, 256))


def _vnoise(u, v):
    iu, iv = np.floor(u).astype(np.int64), np.floor(v).astype(np.int64)
    fu, fv = u - iu, v - iv
    fu, fv = fu * fu * (3 - 2 * fu), fv * fv * (3 - 2 * fv)
    g = _GRID
    a, b = g[iu & 255, iv & 255], g[(iu + 1) & 255, iv & 255]
    c, d = g[iu & 255, (iv + 1) & 255], g[(iu + 1) & 255, (iv + 1) & 255]
    return (a * (1 - fu) + b * fu) * (1 - fv) + (c * (1 - fu) + d * fu) * fv


def wnoise(u, v, cell, seed, rough=0.3):
    """Smooth noise sampled in world coordinates, so a camouflage carries on across neighbouring boxes."""
    o1, o2 = (seed * 37.13) % 251, (seed * 11.71) % 241
    return (_vnoise(u / cell + o1, v / cell + o2) * (1 - rough)
            + _vnoise(u / cell * 2.3 + o2, v / cell * 2.3 + o1) * rough)


def _coords(c, name, f):
    """World coordinates (unrotated) of the centre of every texel of a face: (z, y) on the X faces, (x, y) on
    the Z faces, (x, z) on the top and bottom."""
    x0, y0, z0 = c.origin
    w, h, d = c.size
    x1, y1, z1 = x0 + w, y0 + h, z0 + d
    I, J = np.meshgrid(np.arange(f.w) + 0.5, np.arange(f.h) + 0.5)
    if name == "right":
        return z1 - I, y1 - J
    if name == "left":
        return z0 + I, y1 - J
    if name == "front":
        return x0 + I, y1 - J
    if name == "back":
        return x1 - I, y1 - J
    if name == "top":
        return x0 + I, z1 - J
    return x0 + I, z0 + J


class Look:
    def __init__(self, team):
        if team == "nato":
            self.mud, self.dust, self.rust = "#4b3d2b", "#857a5c", "#6a4a2c"
            self.mud_top, self.mud_span, self.cell, self.rustiness = 13.0, 11.0, 12.0, 0.15
        else:
            self.mud, self.dust, self.rust = "#5e4a32", "#d2bf95", "#7c4122"
            self.mud_top, self.mud_span, self.cell, self.rustiness = 15.0, 12.0, 10.0, 1.0


def skin(c, look, base, spots=None, cseed=0, seed=0, cell=9.0, noise=5, mud=1.0, dust=1.0, wear=1.0, rust=0.0,
         lines=False, light=True):
    """Paint every face of a box: base colour or world-space camouflage, grain, light from above, mud low down,
    dust on top, chipped edges and rust streaks."""
    arr = np.asarray(c.img).astype(np.float32).copy()
    rng = np.random.default_rng(seed & 0xFFFFFFFF)
    b = np.array(rgba(base)[:3], np.float32)
    mudc = np.array(rgba(look.mud)[:3], np.float32)
    dustc = np.array(rgba(look.dust)[:3], np.float32)
    rustc = np.array(rgba(look.rust)[:3], np.float32)
    y_top = c.origin[1] + c.size[1]
    for name, f in zip(NAMES, c.faces):
        if f.w <= 0 or f.h <= 0:
            continue
        U, V = _coords(c, name, f)
        pl = 1 if name in ("right", "left") else 2 if name in ("front", "back") else 3
        col = np.empty((f.h, f.w, 3), np.float32)
        col[:] = b
        if spots:
            for k, (sc, t) in enumerate(spots):
                n = wnoise(U, V, cell, cseed + 31 * k + 7 * pl, 0.12)
                col[n > t] = rgba(sc)[:3]
        if noise:
            col += rng.integers(-noise, noise + 1, (f.h, f.w, 1))
        jj = (np.arange(f.h)[:, None] / max(1, f.h - 1))
        if name in SIDES:
            if light:
                col *= (1.04 - 0.12 * jj)[..., None]
            Y = V
            m = np.clip((look.mud_top - Y) / look.mud_span, 0, 1) * mud
            n = wnoise(U, Y, 2.5, seed % 97 + 3)
            amt = np.clip(m * (0.25 + 0.95 * n), 0, 0.93)[..., None]
            col = col * (1 - amt) + mudc * amt
            sp = rng.random((f.h, f.w)) < (m * 0.12 + (Y < look.mud_top + 5) * 0.012 * mud)
            col[sp] = mudc * 0.82
            if rust > 0 and f.h > 3:
                for x in range(f.w):
                    if rng.random() < 0.07 * rust:
                        y0 = rng.integers(0, max(1, f.h // 3))
                        ln = rng.integers(2, max(3, f.h))
                        for y in range(y0, min(f.h, y0 + ln)):
                            a = 0.5 * (1 - (y - y0) / ln)
                            col[y, x] = col[y, x] * (1 - a) + rustc * a
            if dust > 0:  # a dusty film fading down from the top edge
                a = (np.clip(0.35 - jj * 1.2, 0, 1) * 0.6 * dust)[..., None] * wnoise(U, V, 3, seed % 89)[..., None]
                col = col * (1 - a) + dustc * a
        elif name == "top":
            if dust > 0:
                n = wnoise(U, V, 3.5, seed % 101 + 5)
                a = (np.clip((n - 0.3) * 1.5, 0, 1) * 0.5 * dust)[..., None]
                col = col * (1 - a) + dustc * a
            m = np.clip((look.mud_top - y_top) / look.mud_span, 0, 1) * mud
            if m > 0:
                n = wnoise(U, V, 2.5, seed % 97 + 9)
                a = np.clip(m * (0.3 + 0.8 * n), 0, 0.9)[..., None]
                col = col * (1 - a) + mudc * a
        else:
            col *= 0.62
            col = col * (1 - 0.4 * mud) + mudc * 0.62 * 0.4 * mud
        if lines and f.w > 4 and f.h > 4:
            col[0, :] *= 0.74
            col[-1, :] *= 0.74
            col[:, 0] *= 0.74
            col[:, -1] *= 0.74
        if wear > 0 and f.w > 2 and f.h > 2:
            edge = np.zeros((f.h, f.w), bool)
            edge[0, :] = edge[-1, :] = True
            edge[:, 0] = edge[:, -1] = True
            chip = edge & (rng.random((f.h, f.w)) < 0.12 * wear)
            col[chip] = col[chip] * 1.16 + 6
            pit = rng.random((f.h, f.w)) < 0.002 * wear
            col[pit] = col[pit] * 0.45 + 18
        arr[f.y:f.y + f.h, f.x:f.x + f.w, :3] = col
        arr[f.y:f.y + f.h, f.x:f.x + f.w, 3] = 255
    c.img.paste(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGBA"))
    return c


def wfill(c, name, a0, a1, b0, b1, color):
    """Fill the texels of face `name` whose centres lie in a rectangle given in world coordinates (see _coords).
    `color` may be a function of the colour already there."""
    f = getattr(c, name)
    U, V = _coords(c, name, f)
    mask = (U >= a0) & (U < a1) & (V >= b0) & (V < b1)
    for j, i in zip(*np.nonzero(mask)):
        f.px(int(i), int(j), color(f.get(int(i), int(j))) if callable(color) else color)


def fbolt(f, i, j, hi, lo):
    f.px(i, j, hi)
    f.px(i, j + 1, lo)


def bolt_rows(f, color, step=4, inset=1, rows=True, cols=False):
    hi, lo = shade(color, 1.2), shade(color, 0.55)
    if rows and f.h > 2 * inset + 2:
        for x in range(inset + 1, f.w - inset - 1, step):
            fbolt(f, x, inset, hi, lo)
            fbolt(f, x, f.h - 2 - inset, hi, lo)
    if cols and f.w > 2 * inset + 2:
        for y in range(inset + step, f.h - inset - 2, step):
            fbolt(f, inset, y, hi, lo)
            fbolt(f, f.w - 1 - inset, y, hi, lo)


def darken(k):
    return lambda c: shade(c, k)


def _fit(ex, ey, ez, weights=(1, 1, 1)):
    """Integer box sizes and one inflate that best give the extents ex, ey, ez."""
    best = None
    for k in range(-10, 11):
        i = k * 0.05
        s = [max(1, int(math.floor(e - 2 * i + 0.5))) for e in (ex, ey, ez)]
        err = sum(wt * abs(sk + 2 * i - e) for sk, e, wt in zip(s, (ex, ey, ez), weights))
        key = (round(err, 4), abs(i))
        if best is None or key < best[0]:
            best = (key, s, i)
    return best[1], best[2]


# =========================================================================== the running gear: belts round wheels

def belt(circles):
    """The path of a track round wheels given as (z, y, r) in counter-clockwise order (bottom run towards +z).
    Returns [('line', (z, y), (z, y)), ('arc', (z, y), r, a0, sweep)] with angles in radians."""
    n = len(circles)
    tans = []
    for i in range(n):
        A, B = circles[i], circles[(i + 1) % n]
        dz, dy = B[0] - A[0], B[1] - A[1]
        L = math.hypot(dz, dy)
        u = (dz / L, dy / L)
        vr = (u[1], -u[0])  # right of travel: the outside of a counter-clockwise loop
        ca = max(-1.0, min(1.0, (A[2] - B[2]) / L))
        sa = math.sqrt(1 - ca * ca)
        nrm = (ca * u[0] + sa * vr[0], ca * u[1] + sa * vr[1])
        pa = (A[0] + A[2] * nrm[0], A[1] + A[2] * nrm[1])
        pb = (B[0] + B[2] * nrm[0], B[1] + B[2] * nrm[1])
        tans.append((pa, pb, nrm))
    out = []
    for i in range(n):
        C = circles[i]
        nin, nout = tans[i - 1][2], tans[i][2]
        a0, a1 = math.atan2(nin[1], nin[0]), math.atan2(nout[1], nout[0])
        sweep = (a1 - a0) % (2 * math.pi)
        if 1e-3 < sweep < 1.6 * math.pi:
            out.append(("arc", (C[0], C[1]), C[2], a0, sweep))
        out.append(("line", tans[i][0], tans[i][1]))
    return out


# =========================================================================== the kit


class TK:
    def __init__(self, m, team, seed):
        self.m, self.team, self.seed = m, team, seed
        self.pal = vehicle_palette(team)
        self.look = Look(team)
        self.n = 0
        self.bones = {}

    def bone(self, name, pivot, parent, rotation=None):
        b = self.m.bone(name, pivot, parent, rotation)
        self.bones[name] = b
        return b

    def nseed(self):
        self.n += 1
        return self.seed * 7919 + self.n * 104729

    # ------------------------------------------------------------------ boxes
    def cube(self, bone, x0, x1, y0, y1, z0, z1, rot=None, pivot=None, inflate=0.0, flat=None):
        (sx, sy, sz), i = _fit(x1 - x0, y1 - y0, z1 - z0)
        cx, cy, cz = (x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2
        origin = (cx - sx / 2, cy - sy / 2, cz - sz / 2)
        if rot is not None and not any(rot):
            rot = None
        if rot is not None and pivot is None:
            pivot = (cx, cy, cz)
        if flat is not None:
            return bone.flat_cube(origin, (sx, sy, sz), hx(flat), i + inflate, rot, pivot)
        return bone.cube(origin, (sx, sy, sz), i + inflate, rot, pivot)

    def flat(self, bone, x0, x1, y0, y1, z0, z1, color, rot=None, pivot=None, inflate=0.0):
        return self.cube(bone, x0, x1, y0, y1, z0, z1, rot, pivot, inflate, flat=color)

    def armor(self, bone, x0, x1, y0, y1, z0, z1, rot=None, pivot=None, inflate=0.0, camo=True, lines=True,
              mud=1.0, dust=1.0, wear=1.0, base=None, cell=None, noise=4, light=True):
        c = self.cube(bone, x0, x1, y0, y1, z0, z1, rot, pivot, inflate)
        skin(c, self.look, base or self.pal["base"], self.pal["spots"] if camo else None, self.seed, self.nseed(),
             cell or self.look.cell, noise, mud, dust, wear, self.look.rustiness, lines, light)
        return c

    def metal(self, bone, x0, x1, y0, y1, z0, z1, color, rot=None, pivot=None, inflate=0.0, mud=0.6, dust=0.5,
              wear=0.5, lines=False, noise=3, rust=None):
        c = self.cube(bone, x0, x1, y0, y1, z0, z1, rot, pivot, inflate)
        skin(c, self.look, color, None, self.seed, self.nseed(), 4, noise, mud, dust, wear,
             self.look.rustiness * 0.6 if rust is None else rust, lines)
        return c

    # ------------------------------------------------------------------ round parts
    def bars(self, bone, axis, center, lo, hi, r, n=4, color="#444444", flat=False, rb=None, phase=0.0,
             step=0.04, painter=None, mud=0.4, dust=0.3, camo=False):
        """A regular 2n-gon prism of inradius r (r along the first perpendicular axis, rb along the second for
        an oval) round `axis` ('x', 'y' or 'z') through `center`, spanning lo..hi along the axis."""
        cx, cy, cz = center
        ra, rb = r, (rb if rb is not None else r)
        mid = (lo + hi) / 2
        out = []
        tn = math.tan(math.pi / (2 * n))
        for k in range(n):
            ang = phase + 180.0 * k / n
            a = math.radians(ang)
            off = (k - (n - 1) / 2) * step
            A = hi - lo
            if axis == "y":  # long along x, short along z, turned about y
                h = math.hypot(ra * math.cos(a), rb * math.sin(a))
                hp = math.hypot(ra * math.sin(a), rb * math.cos(a))
                L, T = 2 * h, 2 * hp * tn
                (sx, sy, sz), i = _fit(L, A, T, (1, 0.05, 1))
                origin = (cx - sx / 2, mid + off - sy / 2, cz - sz / 2)
                size, rot, piv = (sx, sy, sz), (0, ang, 0), (cx, mid, cz)
            elif axis == "x":  # long along z, short along y, turned about x
                h = math.hypot(rb * math.cos(a), ra * math.sin(a))
                hp = math.hypot(rb * math.sin(a), ra * math.cos(a))
                L, T = 2 * h, 2 * hp * tn
                (sx, sy, sz), i = _fit(A, T, L, (0.05, 1, 1))
                origin = (mid + off - sx / 2, cy - sy / 2, cz - sz / 2)
                size, rot, piv = (sx, sy, sz), (ang, 0, 0), (mid, cy, cz)
            else:  # z: long along x, short along y, turned about z
                h = math.hypot(ra * math.cos(a), rb * math.sin(a))
                hp = math.hypot(ra * math.sin(a), rb * math.cos(a))
                L, T = 2 * h, 2 * hp * tn
                (sx, sy, sz), i = _fit(L, T, A, (1, 1, 0.05))
                origin = (cx - sx / 2, cy - sy / 2, mid + off - sz / 2)
                size, rot, piv = (sx, sy, sz), (0, 0, ang), (cx, cy, mid)
            if abs(ang % 360) < 1e-6:
                rot = None
            if flat:
                c = bone.flat_cube(origin, size, hx(color), i, rot, piv if rot else None)
            else:
                c = bone.cube(origin, size, i, rot, piv if rot else None)
                if painter:
                    painter(c, ang, axis)
                else:
                    self.round_paint(c, ang, axis, color, mud, dust, camo)
            out.append(c)
        return out

    def round_paint(self, c, ang, axis, color, mud=0.4, dust=0.3, camo=False):
        skin(c, self.look, color, self.pal["spots"] if camo else None, self.seed, self.nseed(), self.look.cell, 3,
             mud, 0, 0.3, self.look.rustiness * 0.5, False, False)
        a = math.radians(ang)
        if axis == "z":
            ny = {"top": math.cos(a), "bottom": -math.cos(a), "left": -math.sin(a), "right": math.sin(a)}
        elif axis == "x":
            ny = {"top": math.cos(a), "bottom": -math.cos(a), "back": math.sin(a), "front": -math.sin(a)}
        else:
            ny = {}
        for name, v in ny.items():
            f = getattr(c, name)
            k = 0.86 + 0.2 * v
            for yy in range(f.h):
                for xx in range(f.w):
                    f.px(xx, yy, shade(f.get(xx, yy), k))

    # ------------------------------------------------------------------ wheels
    def wheel(self, name, xc, yc, zc, r, width, outer, kind="road", tyre=1.2, color=None, hub_r=None, spokes=0,
              teeth=0, inner_disc=True, spoke_color="#1d1d1b", spoke_len=None):
        """A running-gear wheel in its own bone (pivot on the axle). `outer` is +1 on the left track, -1 on the
        right: the side that faces outwards."""
        b = self.bone(name, (xc, yc, zc), "body")
        color = color or self.pal["base"]
        rub, steel = "#232322", shade(color, 0.9)
        x_out = xc + outer * width / 2

        def disc_paint(c, ang, axis, r=r):
            skin(c, self.look, color, None, self.seed, self.nseed(), 4, 3, 1.1, 0.2, 0.3, self.look.rustiness * 0.4,
                 False, False)
            for face in ("left", "right"):
                f = getattr(c, face)
                U, _V = _coords(c, face, f)
                for i in range(f.w):
                    rad = abs(U[0, i] - zc)
                    for j in range(f.h):
                        if rad > r - tyre and kind != "sprocket":
                            f.px(i, j, rub if (i + j) % 5 else "#2c2b29")
                        elif rad > r - tyre - 0.8:
                            f.px(i, j, shade(f.get(i, j), 0.72))
            for face in ("front", "back", "top", "bottom"):
                f = getattr(c, face)
                if kind != "sprocket":
                    f.fill(rub)
                    f.noise(4, self.nseed() % 1000)
            for face in ("top", "bottom", "front", "back"):  # mud packed on the tyre
                f = getattr(c, face)
                for i in range(f.w):
                    for j in range(f.h):
                        if random.Random(self.seed + i * 31 + j * 7 + f.x).random() < 0.25:
                            f.px(i, j, self.look.mud)

        # the outer disc
        lo, hi = (xc, xc + width / 2) if outer > 0 else (xc - width / 2, xc)
        self.bars(b, "x", (xc, yc, zc), lo, hi, r, 4, painter=disc_paint)
        if inner_disc:
            lo2, hi2 = (xc - width / 2, xc - width / 2 + 1.5) if outer > 0 else (xc + width / 2 - 1.5, xc + width / 2)
            self.bars(b, "x", (xc, yc, zc), lo2, hi2, r * 0.92, 4, color=shade(color, 0.6), flat=True)
        # hub: a painted square with its bolts, a flat square turned 45 degrees under it, and the cap
        hr = hub_r or r * 0.45
        hx0 = x_out - (0.2 if outer > 0 else -0.2)
        h1 = self.metal(b, min(hx0, hx0 + outer * 0.8), max(hx0, hx0 + outer * 0.8), yc - hr, yc + hr, zc - hr, zc + hr,
                        shade(color, 0.95), mud=0.7, dust=0.1, wear=0.6)
        for face in ("left", "right"):
            f = getattr(h1, face)
            f.border(shade(color, 0.7))
            cxp, cyp = f.w // 2, f.h // 2
            for ang in range(0, 360, 60 if hr > 2 else 90):
                bx = int(round(cxp - 0.5 + (hr * 0.62) * math.cos(math.radians(ang))))
                by = int(round(cyp - 0.5 + (hr * 0.62) * math.sin(math.radians(ang))))
                fbolt(f, bx, by, "#a8a28e", "#26251f")
        self.flat(b, min(hx0, hx0 + outer * 0.6), max(hx0, hx0 + outer * 0.6), yc - hr, yc + hr, zc - hr, zc + hr,
                  shade(color, 0.8), rot=(45, 0, 0), pivot=(xc, yc, zc))
        cap = hr * 0.45
        self.flat(b, min(x_out + outer * 0.5, x_out + outer * 1.1), max(x_out + outer * 0.5, x_out + outer * 1.1),
                  yc - cap, yc + cap, zc - cap, zc + cap, "#3a3a34")
        if spokes:  # an idler's spoked look: dark windows between bars
            for k in range(spokes):
                a = 360.0 * k / spokes + 180.0 / spokes
                hole = r * 0.6
                hl = spoke_len or 0.9
                self.flat(b, min(x_out - outer * 0.05, x_out + outer * 0.25), max(x_out - outer * 0.05, x_out + outer * 0.25),
                          yc - 0.7, yc + 0.7, zc + hole - hl, zc + hole + hl, spoke_color, rot=(a, 0, 0), pivot=(xc, yc, zc))
        if teeth:  # sprocket teeth round the rim, two rings
            for ring_x in (x_out - outer * 0.9,):
                for k in range(teeth):
                    a = 360.0 * k / teeth
                    self.flat(b, ring_x - 0.6, ring_x + 0.6, yc - 0.9, yc + 0.9, zc + r - 0.5, zc + r + 1.5,
                              "#4a463e", rot=(a, 0, 0), pivot=(ring_x, yc, zc))
        return b

    # ------------------------------------------------------------------ tracks
    def track(self, bone, x0, w, circles, outer, t=2, pitch=3, connectors=True, horns=False, skip_top=False):
        steel, pin, gap = "#45433d", "#6e6a5e", "#1c1b1a"
        pad = "#2a2927"
        segs = belt(circles)
        pieces = []
        for s in segs:
            if s[0] == "line":
                (z0, y0), (z1, y1) = s[1], s[2]
                L = math.hypot(z1 - z0, y1 - y0)
                if L < 0.3:
                    continue
                u = ((z1 - z0) / L, (y1 - y0) / L)
                pieces.append(((z0 + z1) / 2, (y0 + y1) / 2, u, L + 0.4, True))
            else:
                _, (zc, yc), r, a0, sweep = s
                k = max(1, int(math.ceil(math.degrees(sweep) / 22.0)))
                d = sweep / k
                for i in range(k):
                    am = a0 + d * (i + 0.5)
                    pz, py = zc + r * math.cos(am), yc + r * math.sin(am)
                    u = (-math.sin(am), math.cos(am))
                    L = 2 * (r + t) * math.tan(d / 2) + 0.5
                    pieces.append((pz, py, u, L, False))
        for pz, py, u, L, straight in pieces:
            if skip_top and u[0] < -0.9 and straight:
                continue
            Ls = max(1, int(math.ceil(L)))
            rx = math.degrees(math.atan2(u[1], u[0]))
            c = bone.cube((x0, py - t, pz - Ls / 2), (w, t, Ls), 0.0, (rx, 0, 0) if abs(rx) > 1e-6 else None,
                          (x0, py, pz) if abs(rx) > 1e-6 else None)
            skin(c, self.look, steel, None, self.seed, self.nseed(), 4, 3, 1.4, 0.1, 0.2, 0.6, False, False)
            phase = 0
            for face in ("left", "right"):
                f = getattr(c, face)
                for i in range(f.w):
                    p = (i + phase) % pitch
                    for j in range(f.h):
                        if p == 0:
                            f.px(i, j, gap)
                        elif j == 0 and p == 1:
                            f.px(i, j, mix(pin, self.look.mud, 0.45))
            for face, ac in (("top", "v"), ("bottom", "v")):
                f = getattr(c, face)
                for j in range(f.h):
                    p = j % pitch
                    for i in range(f.w):
                        if p == 0:
                            f.px(i, j, gap)
                        elif face == "bottom":
                            if i in (f.w // 2 - 1, f.w // 2):
                                f.px(i, j, gap)
                            else:
                                f.px(i, j, mix(pad, self.look.mud, 0.45 if (i + j) % 3 else 0.7))
                        elif i in (f.w // 2 - 1, f.w // 2):
                            f.px(i, j, shade(steel, 0.7))
            if connectors and straight and abs(u[1]) < 0.75 and py < 10:
                n = int(L // pitch)
                xo = x0 + w if outer > 0 else x0
                for i in range(n):
                    zz = pz - (n * pitch) / 2 + (i + 0.5) * pitch
                    self.flat(bone, xo - 0.35, xo + 0.35, py - t + 0.3, py - 0.3, zz - 0.6, zz + 0.6, "#4a4740",
                              rot=(rx, 0, 0) if abs(rx) > 1e-6 else None, pivot=(xo, py, pz))
            if horns and straight and u[0] < -0.9:  # guide horns on the top run (every other link)
                n = int(L // (2 * pitch))
                for i in range(n):
                    zz = pz - (n * 2 * pitch) / 2 + (i + 0.5) * 2 * pitch
                    self.flat(bone, x0 + w / 2 - 0.8, x0 + w / 2 + 0.8, py, py + 1.6, zz - 0.6, zz + 0.6, "#4e4b43",
                              rot=(rx, 0, 0), pivot=(x0 + w / 2, py, pz))
        return pieces

    # ------------------------------------------------------------------ small parts
    def glass(self, bone, x0, x1, y0, y1, z0, z1, color="#24343a", glint="#86b4c4", rot=None, pivot=None):
        c = self.cube(bone, x0, x1, y0, y1, z0, z1, rot, pivot)
        for f in c.faces:
            f.fill(color)
            for i in range(min(f.w, f.h)):
                f.px(i, i, glint)
        return c

    def mg(self, bone, x, y, z, length, scale=1.0, color="#2b2c2e", ammo=None):
        """A machine gun pointing at -Z: receiver at (x, y, z) (rear-top of the receiver), barrel forward."""
        s = scale
        rec = self.metal(bone, x - 1 * s, x + 1 * s, y - 2 * s, y, z - 7 * s, z, color, mud=0, dust=0.3, wear=0.8)
        rec.right.hline(1, shade(color, 1.4))
        rec.left.hline(1, shade(color, 1.4))
        self.flat(bone, x - 0.6 * s, x + 0.6 * s, y - 0.2, y + 0.6 * s, z - 6 * s, z - 2 * s, shade(color, 1.2))
        bz = z - 7 * s
        self.bars(bone, "z", (x, y - 1 * s, 0), bz - length, bz, 0.42 * s, 2, color=shade(color, 0.85), flat=True)
        self.bars(bone, "z", (x, y - 1 * s, 0), bz - length * 0.45, bz, 0.7 * s, 2, color=shade(color, 1.05), flat=True)
        self.flat(bone, x - 0.6 * s, x + 0.6 * s, y - 1.6 * s, y - 0.4 * s, bz - length - 1.2 * s, bz - length,
                  "#19191a")
        self.flat(bone, x - 0.3, x + 0.3, y, y + 0.9 * s, bz - length + 0.5, bz - length + 1.2, color)  # front sight
        for sx in (-0.9, 0.9):  # spade grips
            self.flat(bone, x + sx * s - 0.3, x + sx * s + 0.3, y - 1.8 * s, y - 0.2 * s, z, z + 1.6 * s, "#1e1e1f")
        if ammo:
            a = self.metal(bone, x + 1 * s, x + 3.4 * s, y - 3.2 * s, y - 0.6 * s, z - 6 * s, z - 2.5 * s, ammo,
                           mud=0, dust=0.4)
            a.left.border(shade(ammo, 0.7))
        return rec


def _r(v):
    return int(math.floor(v + 0.5))


# =========================================================================== NATO: M1A2-style


def build_tank_nato() -> Model:
    m = Model("vehicle_tank_nato", bounds=(11.0, 5.0, 1.6))
    k = TK(m, "nato", 41)
    pal = k.pal
    base = pal["base"]
    dark = shade(base, 0.62)
    root = k.bone("root", (0, 0, 0), None)
    body = k.bone("body", (0, 0, 0), "root")
    turret = k.bone("turret", (0, 25, -2), "body")
    barrel = k.bone("barrel", (0, 33.5, -25), "turret")

    # ---------------------------------------------------------------- running gear
    road_z = [-38, -26, -14, -2, 10, 22, 34]
    wy, wr = 7.0, 5.0
    idler, sprocket = (-50.0, 10.0, 5.0), (49.0, 11.0, 5.5)
    for side, outer, tx0 in (("l", 1, 17.0), ("r", -1, -26.0)):
        xc = tx0 + 4.5
        names = [f"rw_{side}{i}" for i in range(9)]
        k.wheel(names[0], xc, idler[1], idler[0], idler[2], 8, outer, kind="idler", spokes=6, tyre=0.9)
        for i, z in enumerate(road_z):
            k.wheel(names[i + 1], xc, wy, z, wr, 8, outer)
        k.wheel(names[8], xc, sprocket[1], sprocket[0], sprocket[2] - 0.5, 8, outer, kind="sprocket", teeth=11,
                color=shade(base, 0.85))
        circles = [(z, wy, wr) for z in road_z] + [(sprocket[0], sprocket[1], sprocket[2]), (16, 16.0, 1.5),
                                                    (-20, 16.0, 1.5), (idler[0], idler[1], idler[2])]
        k.track(body, tx0, 9, circles, outer, skip_top=False)
        for z in (16, -20):  # return rollers (behind the skirts)
            k.bars(body, "x", (xc, 16, z), xc - 2, xc + 2, 1.5, 2, color="#2e2e2b", flat=True)

    # ---------------------------------------------------------------- hull
    belly = k.armor(body, -16, 16, 7, 20, -50, 57, lines=False, wear=0.3)
    deck = k.armor(body, -26, 26, 20, 25, -36, 58, lines=False)
    gp = (0, 25, -36)  # the glacis hinges on the front edge of the deck
    gr = (9.5, 0, 0)
    glacis = k.armor(body, -26, 26, 20, 25, -60, -36, rot=gr, pivot=gp, lines=False)
    nose = k.armor(body, -16, 16, 16, 19, -59, -46, rot=(-45, 0, 0), pivot=(0, 16, -59), lines=False)
    for c in (glacis,):
        wfill(c, "top", -26, 26, -60, -59, darken(0.7))
        for x in range(-24, 25, 4):
            wfill(c, "top", x, x + 1, -59.6, -58.6, "#a39d84")
    # deck top: engine grilles, access panels, fuel caps
    t = deck.top
    for (xa, xb, za, zb) in ((-14, 14, 34, 56), (-24, -16, 26, 56), (16, 24, 26, 56), (-14, 14, 22, 32)):
        wfill(deck, "top", xa, xb, za, zb, darken(0.82))
        wfill(deck, "top", xa, xb, za, za + 1, darken(0.6))
        wfill(deck, "top", xa, xa + 1, za, zb, darken(0.6))
    for z in range(35, 56, 2):
        wfill(deck, "top", -13, 13, z, z + 1, "#2a2a26")
    for z in range(27, 56, 3):
        wfill(deck, "top", -23, -17, z, z + 1, "#2e2e29")
        wfill(deck, "top", 17, 23, z, z + 1, "#2e2e29")
    for x0_ in (-22, 18):
        wfill(deck, "top", x0_, x0_ + 3, -30, -27, "#3a3a33")
    bolt_rows(deck.left, base, step=5)
    bolt_rows(deck.right, base, step=5)
    # raised grille frames on the engine deck
    for z0_, z1_ in ((34, 56),):
        k.flat(body, -14.5, 14.5, 25, 25.5, z0_ - 0.5, z0_, dark)
        k.flat(body, -14.5, 14.5, 25, 25.5, z1_, z1_ + 0.5, dark)
        k.flat(body, -14.5, -14, 25, 25.5, z0_, z1_, dark)
        k.flat(body, 14, 14.5, 25, 25.5, z0_, z1_, dark)
        k.flat(body, -0.25, 0.25, 25, 25.4, z0_, z1_, dark)
    # rear plate, turbine exhaust grille, lights, tow pintle
    rear_u = k.armor(body, -26, 26, 18, 25, 58, 60, lines=True)
    rear_l = k.armor(body, -16, 16, 8, 18, 57, 59, lines=True)
    grille = k.metal(body, -14, 14, 13, 24, 59.5, 61, "#33332f", mud=0.5, dust=0.2)
    for y in range(0, grille.back.h, 2):
        grille.back.hline(y, "#1b1b19")
    grille.back.border("#4a4a44")
    for x in range(-13, 14, 4):
        k.flat(body, x - 0.25, x + 0.25, 13.5, 23.5, 60.8, 61.3, "#4a4943")
    for sx in (-1, 1):
        k.metal(body, sx * 22 - 2, sx * 22 + 2, 21, 24, 59.5, 61, "#2c2c2a", mud=0.2)
        k.flat(body, sx * 22 - 1.6, sx * 22 - 0.2, 21.5, 23.5, 60.9, 61.2, "#b02a22")
        k.flat(body, sx * 22 + 0.2, sx * 22 + 1.6, 21.5, 23.5, 60.9, 61.2, "#d8a030")
        k.flat(body, sx * 22 - 2.4, sx * 22 + 2.4, 24, 24.5, 59.5, 62, "#2c2c2a")  # light guard
        k.flat(body, sx * 22 - 2.4, sx * 22 - 1.9, 20.5, 24.5, 61.5, 62, "#2c2c2a")
        k.flat(body, sx * 22 + 1.9, sx * 22 + 2.4, 20.5, 24.5, 61.5, 62, "#2c2c2a")
        k.flat(body, sx * 10 - 1.5, sx * 10 + 1.5, 9, 11, 59, 61, "#30302c")  # tow eyes
        k.flat(body, sx * 10 - 0.6, sx * 10 + 0.6, 8.5, 11.5, 60.5, 61.5, "#30302c")
    k.flat(body, -2, 2, 9, 12, 59, 61.5, "#262624")  # pintle
    emblem(rear_u.back, "nato", cx=rear_u.back.w // 2, cy=3, r=2)
    # rear stowage boxes on the fenders
    for sx in (-1, 1):
        bx = k.armor(body, min(sx * 18, sx * 26), max(sx * 18, sx * 26), 25, 29, 46, 57.5, lines=True)
        bolt_rows(bx.top, base, step=4)
        for f in (bx.left, bx.right, bx.back):
            f.fill("#2e2e29", f.w // 2 - 1, 1, f.w // 2 + 1, 2)  # latches
    # front: headlights with guards, tow cables, hooks, periscopes and the driver's hatch (all on the glacis)
    for sx in (-1, 1):
        xa = sx * 21.5
        k.metal(body, xa - 3, xa + 3, 25, 27.5, -58.5, -55, "#2e2f2b", rot=gr, pivot=gp, mud=0.3)
        for dx, colr in ((-1.6, "#f2ecc8"), (1.4, "#e0a648")):
            k.glass(body, xa + dx - 1, xa + dx + 1, 25.5, 27, -58.9, -58.4, colr, "#ffffff", rot=gr, pivot=gp)
        k.flat(body, xa - 3.6, xa - 3.1, 25, 29, -59.2, -54, "#2a2b27", rot=gr, pivot=gp)
        k.flat(body, xa + 3.1, xa + 3.6, 25, 29, -59.2, -54, "#2a2b27", rot=gr, pivot=gp)
        k.flat(body, xa - 3.6, xa + 3.6, 28.5, 29, -59.2, -58.7, "#2a2b27", rot=gr, pivot=gp)
        k.flat(body, xa - 3.6, xa + 3.6, 28.5, 29, -54.5, -54, "#2a2b27", rot=gr, pivot=gp)
        k.flat(body, sx * 9 - 1.2, sx * 9 + 1.2, 10, 13, -57.5, -55.5, "#2c2c29")  # tow hooks on the nose
    for zc in (-57.2, -55.4):  # tow cables across the glacis, eyes at the ends
        cab = k.metal(body, -16, 16, 25, 26, zc - 0.5, zc + 0.5, "#4c4a42", rot=gr, pivot=gp, mud=0.4, dust=0.3)
        for f in cab.faces:  # twisted strands
            for i in range(f.w):
                for j in range(f.h):
                    if (i + j) % 3 == 0:
                        f.px(i, j, "#33322d")
        for sx in (-1, 1):
            k.flat(body, sx * 17 - 1.5, sx * 17 + 1.5, 25, 25.8, zc - 1.2, zc + 1.2, "#3e3c35", rot=gr, pivot=gp)
    # the driver's hatch (open: lid raised and swung aside) and three periscopes
    ring = k.metal(body, -4, 4, 25, 25.6, -47, -39, shade(base, 0.85), rot=gr, pivot=gp, mud=0.2)
    ring.top.fill("#151514", 1, 1, ring.top.w - 1, ring.top.h - 1)
    lid = k.armor(body, 4.5, 11.5, 26, 27, -46.5, -39.5, rot=gr, pivot=gp, lines=True)
    bolt_rows(lid.top, base, step=3)
    for dx in (-3.5, 0, 3.5):
        k.metal(body, dx - 1.3, dx + 1.3, 25, 26.8, -49.5, -47.5, "#2b2b28", rot=gr, pivot=gp, mud=0)
        k.glass(body, dx - 1.1, dx + 1.1, 25.3, 26.5, -49.8, -49.4, rot=gr, pivot=gp)
    # fender flaps in front of the tracks
    for sx in (-1, 1):
        k.metal(body, min(sx * 17, sx * 26), max(sx * 17, sx * 26), 14, 17, -61, -60, "#262624", rot=(-15, 0, 0),
                pivot=(0, 17, -60.5), mud=1.0)

    # ---------------------------------------------------------------- skirts with bolts
    panels = [(-61, -46, 11, 2), (-46, -31, 8, 2), (-31, -16, 8, 2), (-16, -1, 8, 1), (-1, 14, 8, 1),
              (14, 29, 8, 1), (29, 44, 8, 1)]
    for sx in (-1, 1):
        for i, (za, zb, yb, th) in enumerate(panels):
            xa, xb = (26.3, 26.3 + th) if sx > 0 else (-26.3 - th, -26.3)
            p = k.armor(body, xa, xb, yb, 22, za + 0.1, zb - 0.1, lines=True, mud=1.2)
            for f in (p.left, p.right):
                bolt_rows(f, base, step=5, inset=1, rows=True, cols=False)
                f.fill(shade(base, 0.55), f.w // 2 - 2, 4, f.w // 2 + 2, 5)  # lifting handle
        k.armor(body, min(sx * 26.3, sx * 27.3), max(sx * 26.3, sx * 27.3), 14, 22, 44, 47.5, rot=(30, 0, 0),
                pivot=(0, 22, 44), lines=True)
        k.flat(body, min(sx * 26, sx * 28.6), max(sx * 26, sx * 28.6), 22, 22.6, -61, 47, shade(base, 0.7))  # top lip

    # ---------------------------------------------------------------- turret
    core = k.armor(turret, -21, 21, 25, 40, -20, 12, lines=False)
    bustle = k.armor(turret, -19.5, 19.5, 28, 40, 12, 36, lines=False)
    for c in (core, bustle):
        for f in (c.left, c.right):
            bolt_rows(f, base, step=4, inset=1)
    emblem(core.left, "nato", cx=core.left.w // 2 + 4, cy=7, r=4)
    emblem(core.right, "nato", cx=core.right.w // 2 - 4, cy=7, r=4)
    for f in (bustle.left, bustle.right):
        f.vline(f.w // 2, shade(base, 0.6))
    bustle.back.hline(4, shade(base, 0.6))
    # cheeks: big slabs turned back about Y so the front closes in a wedge round the gun
    for sx in (-1, 1):
        ax, az = sx * 8.5, -30.5
        ang = math.degrees(math.atan2(10.5, 12.5))
        ry = -ang if sx > 0 else ang
        if sx > 0:
            ch = k.armor(turret, ax, ax + 16.5, 24.8, 39.8, az, az + 4, rot=(0, ry, 0), pivot=(ax, 25, az), lines=True)
            k.armor(turret, ax, ax + 16.5, 38.9, 39.9, az, az + 9, rot=(0, ry, 0), pivot=(ax, 25, az), lines=False)
        else:
            ch = k.armor(turret, ax - 16.5, ax, 24.8, 39.8, az, az + 4, rot=(0, ry, 0), pivot=(ax, 25, az), lines=True)
            k.armor(turret, ax - 16.5, ax, 38.9, 39.9, az, az + 9, rot=(0, ry, 0), pivot=(ax, 25, az), lines=False)
        bolt_rows(ch.front, base, step=4, inset=1, rows=True, cols=True)
        ch.front.hline(5, shade(base, 0.72))
        w = k.armor(turret, min(sx * 6, sx * 8.5), max(sx * 6, sx * 8.5), 25, 39.5, -30.5, -20, lines=False)
        # side panels of the turret: a bolted applique on each side
        sp = k.armor(turret, min(sx * 21, sx * 21.8), max(sx * 21, sx * 21.8), 29, 38, -18, 8, lines=True)
        bolt_rows(sp.left if sx > 0 else sp.right, base, step=3, cols=True)
    k.armor(turret, -6, 6, 25, 28.5, -30, -20, lines=False)  # under the gun slot
    # roof: hatches, sights, mast
    # commander's cupola (right side) with an M2-style heavy MG
    cx_, cz_ = -9.0, 1.0
    k.bars(turret, "y", (cx_, 0, cz_), 40, 42, 5.4, 6, color=shade(base, 0.92), camo=True)
    k.bars(turret, "y", (cx_, 0, cz_), 42, 43.2, 4.6, 6, color=shade(base, 0.82), flat=True)
    for i in range(6):
        a = math.radians(i * 60 + 30)
        gx, gz = cx_ + 5.0 * math.cos(a), cz_ + 5.0 * math.sin(a)
        k.flat(turret, gx - 1.1, gx + 1.1, 40.8, 41.8, gz - 0.4, gz + 0.4, "#2f4650", rot=(0, -math.degrees(a) + 90, 0),
               pivot=(gx, 41, gz))
    k.bars(turret, "y", (cx_, 0, cz_), 43.1, 43.4, 3.5, 4, color="#121211", flat=True)
    hl = k.armor(turret, cx_ - 4, cx_ + 4, 43, 44, cz_ + 3.5, cz_ + 11.5, rot=(-80, 0, 0), pivot=(cx_, 43.5, cz_ + 4),
                 lines=True)
    bolt_rows(hl.top, base, step=3)
    k.flat(turret, cx_ - 1, cx_ + 1, 42.5, 45, cz_ - 6, cz_ - 3.5, "#2a2b2a")  # cradle post
    k.mg(turret, cx_, 47, cz_ + 1.5, 16, scale=1.2, ammo="#4c5432")
    # loader's hatch (left, closed) with an M240-style MG behind a shield
    lx, lz = 9.0, 3.0
    k.bars(turret, "y", (lx, 0, lz), 40, 40.9, 4.2, 4, color=shade(base, 0.8), flat=True)
    lh = k.armor(turret, lx - 3.4, lx + 3.4, 40.8, 41.6, lz - 3.4, lz + 3.4, lines=True)
    bolt_rows(lh.top, base, step=3, cols=True)
    k.flat(turret, lx - 0.6, lx + 0.6, 40, 44, lz - 6.5, lz - 5.5, "#2b2b29")
    k.mg(turret, lx, 45.5, lz - 4, 11, scale=0.9, ammo="#4c5432")
    shield = k.armor(turret, lx - 4, lx + 4, 41, 47.5, lz - 13.5, lz - 12.5, lines=True)
    shield.front.fill("#1c2326", 3, 1, 5, 3)
    shield.back.fill("#1c2326", 3, 1, 5, 3)
    # gunner's primary sight on the right front
    gps = k.armor(turret, -17, -9, 40, 44.5, -21, -13, lines=True)
    gps.front.fill("#141414", 1, 1, gps.front.w - 1, 3)
    k.glass(turret, -16, -10, 41, 43, -21.4, -21)
    for dx in (-17.5, -9.5):  # armoured doors open to the sides
        k.armor(turret, dx - 0.5, dx + 0.5, 40.5, 44, -25, -21, lines=False)
    k.flat(turret, -17.3, -8.7, 44.5, 45, -22, -13, shade(base, 0.7))
    # independent commander's viewer on the left front
    k.bars(turret, "y", (12, 0, -14), 40, 43.5, 1.8, 4, color=shade(base, 0.8), flat=True)
    citv = k.armor(turret, 9.5, 14.5, 43.5, 47.5, -16.5, -11.5, lines=True)
    k.glass(turret, 10.2, 13.8, 44.2, 46.6, -16.9, -16.4)
    k.flat(turret, 9.2, 14.8, 47.5, 48, -16.8, -11.2, shade(base, 0.7))
    # crosswind sensor mast
    k.flat(turret, -1.4, -0.6, 40, 49, -17.4, -16.6, "#2a2a28")
    k.flat(turret, -2.5, 0.5, 49, 50, -18, -16, "#3a3a36")
    k.flat(turret, -4.5, 2.5, 48.4, 48.9, -17.3, -16.7, "#2a2a28")
    # blowout panels on the bustle roof
    for sx in (-1, 1):
        bp = k.armor(turret, min(sx * 2, sx * 16), max(sx * 2, sx * 16), 40, 40.6, 14, 33, lines=True)
        bolt_rows(bp.top, base, step=3, cols=True)
        bp.top.hline(bp.top.h // 2, shade(base, 0.7))
    # lifting eyes and grab rails
    for x, z in ((-19, -17), (19, -17), (-17, 34), (17, 34)):
        k.flat(turret, x - 0.8, x + 0.8, 40, 41.2, z - 0.3, z + 0.3, "#30302b")
    for sx in (-1, 1):
        k.flat(turret, min(sx * 21.8, sx * 22.6), max(sx * 21.8, sx * 22.6), 38.4, 39, -14, 6, "#30302b")
    # smoke grenade dischargers: a bank of six on each side, fanned out
    for sx, nm in ((1, "smoke_l"), (-1, "smoke_r")):
        px_ = sx * 21.6
        sb = k.bone(nm, (px_, 33, -16), "turret", rotation=(0, -32 * sx, 0))
        k.flat(sb, px_ - 1.6, px_ + 1.6, 30.5, 36.5, -14.5, -12.5, "#33352c")
        for row in range(2):
            for col in range(3):
                tx = px_ - 1.4 + col * 1.4 - 0.7 + 0.7
                ty = 31.6 + row * 2.2
                tube = k.metal(sb, tx - 0.7, tx + 0.7, ty - 0.7, ty + 0.7, -18, -13.5, shade(base, 0.9),
                               rot=(-22, 0, 0), pivot=(tx, ty, -13.5), mud=0, dust=0.3)
                tube.front.fill("#141414")
    # antennas
    for sx in (-1, 1):
        k.flat(turret, sx * 15 - 1, sx * 15 + 1, 40, 42, 29, 31, "#2c2c29")
        k.flat(turret, sx * 15 - 0.25, sx * 15 + 0.25, 42, 66, 29.75, 30.25, "#1c1c1b")
    # bustle rack (rear and sides) with stowage
    rail = "#2c2d29"
    floor = k.metal(turret, -21, 21, 30, 31, 36, 45, "#34362f", mud=0.2)
    for f in (floor.top, floor.bottom):
        for x in range(0, f.w, 3):
            f.vline(x, "#1d1d1b")
    for y0_ in (34, 37.5):
        k.flat(turret, -21, 21, y0_, y0_ + 0.6, 44.5, 45.1, rail)
    for x in range(-21, 22, 6):
        k.flat(turret, x - 0.3, x + 0.3, 31, 38.1, 44.5, 45.1, rail)
    for sx in (-1, 1):
        xo = sx * 24
        k.flat(turret, min(xo, sx * 19.5), max(xo, sx * 19.5), 31, 31.6, 14, 45, rail)
        for y0_ in (34, 37.5):
            k.flat(turret, xo - 0.3, xo + 0.3, y0_, y0_ + 0.6, 14, 45.1, rail)
        for z in range(14, 46, 6):
            k.flat(turret, xo - 0.3, xo + 0.3, 31, 38.1, z - 0.3, z + 0.3, rail)
        for (za, zb, colr, h) in ((15, 22, "#5a5e3c", 5), (22.5, 28, "#6e6448", 4), (28.5, 35, "#4f5532", 6),
                                  (35.5, 43, "#5e5a40", 4.5)):
            bag = k.metal(turret, min(sx * 19.6, sx * 23.6), max(sx * 19.6, sx * 23.6), 31.6, 31.6 + h, za, zb, colr,
                          mud=0, dust=0.8, wear=0.2, noise=5)
            bag.top.hline(bag.top.h // 2, shade(colr, 0.75))
    for (xa, xb, colr, h) in ((-20, -12, "#5a5e3c", 5), (-11.5, -4, "#7a7254", 3.5), (-3.5, 5, "#4f5532", 6),
                              (5.5, 13, "#3e4a2e", 4), (13.5, 20.5, "#6a6446", 5.5)):
        box = k.metal(turret, xa, xb, 31, 31 + h, 37, 44, colr, mud=0, dust=0.9, wear=0.3, noise=5)
        box.back.border(shade(colr, 0.7))
        box.top.vline(box.top.w // 2, shade(colr, 0.75))
    k.bars(turret, "x", (0, 38.2, 40), -18, 18, 1.4, 3, color="#5d6040", flat=True)  # rolled tarp on top

    # ---------------------------------------------------------------- gun
    mant = k.armor(barrel, -6, 6, 28.5, 38.5, -33, -25.5, lines=True)
    bolt_rows(mant.front, base, step=3, cols=True)
    mant.front.fill("#161616", 9, 2, 11, 4)  # coax port
    k.bars(barrel, "z", (0, 33.5, 0), -36.5, -33, 3.4, 4, color=shade(base, 0.85), camo=True)
    k.bars(barrel, "z", (0, 33.5, 0), -53, -36, 2.6, 6, color=base, camo=True)
    k.bars(barrel, "z", (0, 33.5, 0), -63, -53, 3.1, 6, color=shade(base, 0.95), camo=True)
    k.bars(barrel, "z", (0, 33.5, 0), -96, -63, 2.3, 6, color=base, camo=True)
    k.bars(barrel, "z", (0, 33.5, 0), -100, -96, 2.5, 6, color="#3d3f38")
    for z in (-53, -62, -44, -72, -82, -91):
        k.bars(barrel, "z", (0, 33.5, 0), z - 0.5, z + 0.5, (3.3 if -63 <= z <= -53 else 2.75), 6,
               color=shade(base, 0.6), flat=True)
    k.bars(barrel, "z", (0, 33.5, 0), -100.2, -99.9, 1.5, 4, color="#0c0c0c", flat=True)
    k.flat(barrel, -1.2, 1.2, 35.6, 37.4, -98, -94.5, "#2e302a")  # muzzle reference sensor
    k.flat(barrel, -0.8, 0.8, 35.9, 37, -98.3, -98, "#9ab8c0")
    k.bars(barrel, "z", (4, 31, 0), -34, -32.5, 0.6, 2, color="#151515", flat=True)  # coax muzzle
    return m




# =========================================================================== Red Fang: T-72B-style


def build_tank_redfang() -> Model:
    m = Model("vehicle_tank_redfang", bounds=(11.0, 5.0, 1.6))
    k = TK(m, "redfang", 72)
    pal = k.pal
    base = pal["base"]
    dark = shade(base, 0.6)
    olive = "#5b5a3a"
    k.bone("root", (0, 0, 0), None)
    body = k.bone("body", (0, 0, 0), "root")
    turret = k.bone("turret", (0, 23, -4), "body")
    barrel = k.bone("barrel", (0, 29, -19), "turret")

    # ---------------------------------------------------------------- running gear
    road_z = [-34, -20.5, -7, 6.5, 20, 33.5]
    wy, wr = 8.0, 6.0
    idler, sprocket = (-46.0, 10.0, 5.0), (46.0, 10.5, 5.5)
    rollers = [(22, 16.0, 1.8), (-1, 16.0, 1.8), (-24, 16.0, 1.8)]
    wheel_col = shade(olive, 1.05)
    for side, outer, tx0 in (("l", 1, 17.0), ("r", -1, -26.0)):
        xc = tx0 + 4.5
        names = [f"rw_{side}{i}" for i in range(8)]
        k.wheel(names[0], xc, idler[1], idler[0], idler[2], 8, outer, kind="idler", spokes=6, tyre=0.4,
                color=wheel_col)
        for i, z in enumerate(road_z):
            k.wheel(names[i + 1], xc, wy, z, wr, 8, outer, color=wheel_col, spokes=6, tyre=1.3,
                    spoke_color=shade(wheel_col, 1.18), spoke_len=1.6, hub_r=2.4)
        k.wheel(names[7], xc, sprocket[1], sprocket[0], sprocket[2] - 0.5, 8, outer, kind="sprocket", teeth=12,
                color=shade(wheel_col, 0.85))
        circles = [(z, wy, wr) for z in road_z] + [(sprocket[0], sprocket[1], sprocket[2])] + rollers + \
                  [(idler[0], idler[1], idler[2])]
        k.track(body, tx0, 9, circles, outer, horns=True)
        for z, y, r in rollers:  # return rollers (static)
            xo = xc + outer * 2
            k.bars(body, "x", (xc, y, z), min(xc, xo), max(xc, xo), r, 3, color="#3a3a30", flat=True)
            k.flat(body, min(xo, xo + outer * 0.4), max(xo, xo + outer * 0.4), y - 0.8, y + 0.8, z - 0.8, z + 0.8,
                   "#55544a")
            k.flat(body, min(xc, xc - outer * 6), max(xc, xc - outer * 6), y - 0.5, y + 0.5, z - 0.5, z + 0.5,
                   "#2c2c26")

    # ---------------------------------------------------------------- hull
    k.armor(body, -16, 16, 7, 19, -48, 54, lines=False, wear=0.3, mud=1.3)
    deck = k.armor(body, -24, 24, 19, 23, -34, 55, lines=False)
    gp, gr = (0, 23, -34), (22.8, 0, 0)
    glacis = k.armor(body, -24, 24, 18, 23, -55, -34, rot=gr, pivot=gp, lines=False)
    wfill(glacis, "top", -24, 24, -55, -54, darken(0.7))
    k.armor(body, -16, 16, 9, 12, -53, -45, rot=(-50, 0, 0), pivot=(0, 12, -53), lines=False, mud=1.4)
    blade = k.armor(body, -18, 18, 7.5, 9, -55, -44, rot=(-50, 0, 0), pivot=(0, 12, -53), lines=True, mud=1.5)
    for f in (blade.bottom, blade.top):
        for x in range(2, f.w, 6):
            f.vline(x, shade(base, 0.65))
    for sx in (-1, 1):  # fenders and the front mudguards
        fe = k.armor(body, min(sx * 24, sx * 27), max(sx * 24, sx * 27), 19.2, 20.2, -49, 54, lines=False)
        k.armor(body, min(sx * 17, sx * 27), max(sx * 17, sx * 27), 19.2, 20.2, -54, -49, rot=(-8, 0, 0),
                pivot=(0, 20, -49), lines=True)
    # deck: engine louvres, hatches, radiator grilles
    for (xa, xb, za, zb) in ((-14, 14, 24, 53), (-22, -16, 24, 53), (16, 22, 24, 53), (-12, 12, 13, 22)):
        wfill(deck, "top", xa, xb, za, zb, darken(0.84))
        wfill(deck, "top", xa, xb, za, za + 1, darken(0.62))
        wfill(deck, "top", xa, xa + 1, za, zb, darken(0.62))
    for z in range(25, 53, 2):
        wfill(deck, "top", -13, 13, z, z + 1, "#2d2a24")
    for z in range(42, 53, 2):
        k.flat(body, -13, 13, 23, 23.4, z, z + 0.6, "#4a4136")
    for x in (-19, 19):
        k.flat(body, x - 2, x + 2, 23, 23.5, 30, 50, shade(base, 0.7))
    # exhaust louvre on the left side, sooty
    ex = k.metal(body, 24, 25.2, 20.5, 23, 28, 38, "#2a2622", mud=0, dust=0.2, rust=0.6)
    for z in range(0, ex.left.w, 2):
        ex.left.vline(z, "#121110")
    wfill(deck, "top", 19, 24, 26, 40, lambda c: mix(c, "#1c1a18", 0.45))
    # rear plate, fuel drums and the unditching log
    rp = k.armor(body, -24, 24, 8, 23, 55, 56.5, lines=True)
    for sx in (-1, 1):
        k.flat(body, sx * 20 - 1.5, sx * 20 + 1.5, 21, 23, 56.5, 57.2, "#b02a22")
        for dz in (0,):
            k.flat(body, sx * 9 - 0.6, sx * 9 + 0.6, 17, 27, 56.5, 61, "#3b3a33")  # drum brackets
            k.flat(body, sx * 9 - 0.6, sx * 9 + 0.6, 17, 17.6, 56.5, 66, "#3b3a33")
        k.flat(body, sx * 12 - 1.5, sx * 12 + 1.5, 9, 11, 56.5, 58, "#33322c")  # tow hooks
    drum = "#4f5536"

    def drum_paint(c, ang, axis):
        k.round_paint(c, ang, axis, drum, mud=0.4, dust=0.8)
        for face in ("front", "back", "top", "bottom"):
            f = getattr(c, face)
            for x in (3, f.w // 2, f.w - 4):
                f.vline(x, shade(drum, 0.6))
        for face in ("left", "right"):
            f = getattr(c, face)
            f.fill(shade(drum, 0.85))
            f.border(shade(drum, 0.6))

    for x0_, x1_ in ((-14.5, -1), (1, 14.5)):
        k.bars(body, "x", (0, 22, 61.5), x0_, x1_, 4.4, 4, painter=drum_paint)
        for xb in (x0_ + 3, x1_ - 3):
            k.bars(body, "x", (0, 22, 61.5), xb - 0.4, xb + 0.4, 4.7, 4, color="#2f2f2a", flat=True)
    wood = "#6e5232"

    def log_paint(c, ang, axis):
        k.round_paint(c, ang, axis, wood, mud=0.6, dust=0.5)
        for face in ("front", "back", "top", "bottom"):
            f = getattr(c, face)
            for y in range(0, f.h, 2):
                f.hline(y, shade(wood, 0.8), 0, f.w)
        for face in ("left", "right"):
            f = getattr(c, face)
            f.fill("#a8875a")
            f.border("#5a4024")
    k.bars(body, "x", (0, 14.2, 59.3), -21, 21, 2.3, 3, painter=log_paint)
    for xb in (-12, 12):
        k.bars(body, "x", (0, 14.2, 59.3), xb - 0.4, xb + 0.4, 2.6, 3, color="#2a2925", flat=True)
    # fender boxes: fuel tanks on the right, stowage on the left
    for (za, zb) in ((-30, -14), (-13, 3), (4, 20)):
        ft = k.armor(body, -27, -24, 20.2, 25.5, za, zb, lines=True)
        bolt_rows(ft.right, base, step=4)
        ft.top.fill("#3a3a33", ft.top.w // 2 - 1, 2, ft.top.w // 2 + 1, 4)  # filler cap
        k.flat(body, -26, -25, 25.5, 26.2, za + 2, za + 3.4, "#3a3a33")
    k.flat(body, -26.5, -24.5, 22, 23, -14, 4, "#2b2b27")  # pipes between the tanks
    for (za, zb) in ((-30, -20), (-19, -7), (-6, 8), (9, 26)):
        sb = k.armor(body, 24, 27, 20.2, 24.5, za, zb, lines=True)
        sb.left.fill("#2e2e29", sb.left.w // 2 - 1, 1, sb.left.w // 2 + 1, 2)
    emblem(k.armor(body, -27, -24, 20.2, 25.5, 21, 27, lines=True).right, "redfang", r=2)
    # tow cables along the left hull side and track spares on the glacis
    for i, y in enumerate((23.3, 24.3)):
        cab = k.metal(body, 19.5 + i, 20.5 + i, y - 0.5, y + 0.5, -32, 20, "#4b463c", mud=0.3, dust=0.6)
        for f in cab.faces:
            for x in range(0, f.w, 2):
                f.vline(x, "#2f2c26")
    # headlights with guards, on the glacis
    for sx, big in ((1, True), (-1, False)):
        xa = sx * 19
        k.metal(body, xa - 2.5, xa + 2.5, 23, 25.5, -48, -45, "#2c2b27", rot=gr, pivot=gp, mud=0.4)
        k.glass(body, xa - 2, xa - 0.2, 23.4, 25.1, -48.4, -47.9, "#f0e6c0", "#ffffff", rot=gr, pivot=gp)
        if big:
            k.glass(body, xa + 0.2, xa + 2, 23.4, 25.1, -48.4, -47.9, "#5a2a2a", "#c08080", rot=gr, pivot=gp)
        for dx in (-3, 2.5):
            k.flat(body, xa + dx, xa + dx + 0.5, 23, 27, -49, -44, "#2a2925", rot=gr, pivot=gp)
        k.flat(body, xa - 3, xa + 3, 26.5, 27, -49, -48.5, "#2a2925", rot=gr, pivot=gp)
    # Kontakt-1 style reactive bricks on the glacis
    for row, zr in enumerate((-52.5, -47.5, -42.5, -37.5)):
        xs = [-21 + i * 5.5 for i in range(8)]
        for i, xb in enumerate(xs):
            if row == 1 and abs(xb + 2.25) < 6:  # room for the headlight on this row
                pass
            if row == 1 and abs(abs(xb + 2.25) - 19) < 3.5:
                continue
            e = k.armor(body, xb - 0.1, xb + 4.6, 23, 24.6, zr, zr + 4.3, rot=gr, pivot=gp, lines=True, mud=0.4,
                        wear=1.4)
            bolt_rows(e.top, base, step=3, inset=0)
    k.flat(body, -23, 23, 23, 23.6, -33.5, -32.5, dark, rot=gr, pivot=gp)  # the splash rib
    # the driver's hatch (open, swung aside) and periscope
    dh = k.metal(body, -3.5, 3.5, 23, 23.6, -33, -26, shade(base, 0.85), mud=0.2)
    dh.top.fill("#141412", 1, 1, dh.top.w - 1, dh.top.h - 1)
    lid = k.armor(body, -11.5, -4.5, 23.6, 24.6, -33, -26, lines=True)
    bolt_rows(lid.top, base, step=3)
    k.metal(body, -1.8, 1.8, 23, 24.8, -35.5, -33.5, "#2a2a26", mud=0)
    k.glass(body, -1.5, 1.5, 23.4, 24.4, -35.8, -35.4)
    # rubber side skirts in sagging sections
    for sx in (-1, 1):
        for i in range(10):
            za = -49 + i * 10.3
            zb = za + 10
            rk = random.Random(i * 7 + (sx > 0)).uniform(-1.2, 1.2)
            sk = k.metal(body, min(sx * 27, sx * 27.6), max(sx * 27, sx * 27.6), 15.6, 20.2, za, zb, "#2d2a25",
                         rot=(rk, 0, 0), pivot=(sx * 27, 20, (za + zb) / 2), mud=1.4, dust=1.0, wear=0.8)
            for f in (sk.left, sk.right):
                for x in range(0, f.w, 3):
                    f.px(x, 1, "#5a564c")

    # ---------------------------------------------------------------- turret: a low cast dome
    cz = -5.0
    layers = [(23, 25, 16.6, 17.6), (25, 28, 17.0, 18.0), (28, 30.5, 16.2, 17.3), (30.5, 33, 14.6, 15.8),
              (33, 35, 12.2, 13.4), (35, 36.4, 9.2, 10.0)]
    for li, (y0, y1, a, b) in enumerate(layers):
        k.bars(turret, "y", (0, 0, cz), y0, y1, a, 8, rb=b, color=base, camo=True, step=0.03,
               phase=11.25 if li % 2 else 0.0, mud=0.3)
    # the thick frontal cheeks of the B model
    for sx in (-1, 1):
        k.bars(turret, "y", (sx * 8.5, 0, -15.5), 25, 31.5, 7.6, 4, rb=6.4, color=base, camo=True, step=0.03)
        k.bars(turret, "y", (sx * 8.0, 0, -14.0), 31.5, 33.5, 6.6, 4, rb=5.4, color=base, camo=True, step=0.03)
    # reactive bricks round the front of the dome
    for sx in (-1, 1):
        for R, y0, y1, phis in ((17.0, 30.3, 33.0, (18, 33, 48, 63, 78)), (13.4, 33.0, 35.2, (24, 42, 60))):
            for phi in phis:
                p = math.radians(phi)
                px_, pz_ = sx * R * math.sin(p), cz - R * math.cos(p)
                ry = -phi * sx
                e = k.armor(turret, px_ - 2.4, px_ + 2.4, y0, y1, pz_ - 1.4, pz_ + 1.6, rot=(0, ry, 0),
                            pivot=(px_, y0, pz_), lines=True, wear=1.4, mud=0.2)
                bolt_rows(e.front, base, step=3, inset=0)
    # commander's cupola (right) with a heavy MG
    cx_, cz_ = -8.0, 0.5
    k.bars(turret, "y", (cx_, 0, cz_), 34.6, 36.8, 4.9, 6, color=shade(base, 0.9), camo=True)
    k.bars(turret, "y", (cx_, 0, cz_), 36.8, 37.6, 4.3, 6, color=shade(base, 0.75), flat=True)
    k.bars(turret, "y", (cx_, 0, cz_), 37.55, 37.8, 3.3, 4, color="#121211", flat=True)
    for i in range(5):
        a = math.radians(200 + i * 35)
        gx, gz = cx_ + 4.7 * math.cos(a), cz_ + 4.7 * math.sin(a)
        k.flat(turret, gx - 1, gx + 1, 35.6, 36.5, gz - 0.4, gz + 0.4, "#2b3e44", rot=(0, -math.degrees(a) + 90, 0),
               pivot=(gx, 36, gz))
    hl = k.armor(turret, cx_ - 3.8, cx_ + 3.8, 37.6, 38.6, cz_ + 3.4, cz_ + 11, rot=(-75, 0, 0),
                 pivot=(cx_, 38, cz_ + 3.8), lines=True)
    bolt_rows(hl.top, base, step=3)
    k.bars(turret, "z", (cx_ - 3.2, 38.2, 0), cz_ - 5.5, cz_ - 3.5, 1.1, 3, color="#2a2a26", flat=True)  # IR lamp
    k.flat(turret, cx_ - 4, cx_ - 2.4, 37.4, 39, cz_ - 5.7, cz_ - 5.5, "#4a1e22")
    k.flat(turret, cx_ + 1.5, cx_ + 3, 37.6, 41.5, cz_ + 2, cz_ + 3.5, "#2b2b28")  # MG mount
    k.flat(turret, cx_ + 1, cx_ + 3.5, 41.5, 42.2, cz_ - 5, cz_ + 3.5, "#2b2b28")
    k.mg(turret, cx_ + 2.2, 44.0, cz_ + 3, 19, scale=1.25, ammo="#55593a")
    # gunner's hatch (left, closed) and his sight
    gx_, gz_ = 8.0, 2.0
    k.bars(turret, "y", (gx_, 0, gz_), 34.8, 35.9, 4.2, 4, color=shade(base, 0.8), flat=True)
    gh = k.armor(turret, gx_ - 3.3, gx_ + 3.3, 35.8, 36.6, gz_ - 3.3, gz_ + 3.3, lines=True)
    bolt_rows(gh.top, base, step=3, cols=True)
    sight = k.armor(turret, 4.5, 10.5, 34.5, 39, -14, -8.5, lines=True)
    sight.front.fill("#141414", 1, 1, sight.front.w - 1, 3)
    k.glass(turret, 5.2, 9.8, 36.2, 38.2, -14.4, -14)
    k.flat(turret, 4.2, 10.8, 39, 39.5, -15.5, -8.2, dark)
    # rear: stowage bin, snorkel tube, antenna
    bin_ = k.armor(turret, 2, 16, 24, 31.5, 8, 17.5, lines=True)
    bolt_rows(bin_.back, base, step=4)
    bin_.back.fill(dark, bin_.back.w // 2 - 1, 1, bin_.back.w // 2 + 1, 2)
    emblem(bin_.left, "redfang", r=3)
    k.bars(turret, "x", (0, 27.4, 18.6), -15, 15, 1.6, 3, color=shade(base, 0.85), camo=True)
    for xb in (-10, 0, 10):
        k.bars(turret, "x", (0, 27.4, 18.6), xb - 0.5, xb + 0.5, 1.9, 3, color="#2c2b26", flat=True)
    k.flat(turret, -16, -14.5, 25.5, 29.5, 17.5, 19.5, "#2c2b26")
    k.flat(turret, 9, 11, 35, 36.5, 8, 10, "#2c2b26")
    k.flat(turret, 9.75, 10.25, 36.5, 62, 8.75, 9.25, "#1b1b1a")
    # hand rails round the dome sides
    for sx in (-1, 1):
        for (p0, p1) in ((80, 110), (112, 140)):
            pm = math.radians((p0 + p1) / 2)
            R = 18.4
            px_, pz_ = sx * R * math.sin(pm), cz - R * math.cos(pm)
            ln = 2 * R * math.sin(math.radians((p1 - p0) / 2))
            k.flat(turret, px_ - ln / 2, px_ + ln / 2, 29.6, 30.2, pz_ - 0.3, pz_ + 0.3, "#3a3830",
                   rot=(0, -sx * math.degrees(pm), 0), pivot=(px_, 30, pz_))
    # smoke grenade launchers on the cheeks, four a side
    for sx, nm in ((1, "smoke_l"), (-1, "smoke_r")):
        p = math.radians(62)
        px_, pz_ = sx * 16.8 * math.sin(p), cz - 16.8 * math.cos(p)
        sb = k.bone(nm, (px_, 31, pz_), "turret", rotation=(0, -40 * sx, 0))
        k.flat(sb, px_ - 3.2, px_ + 3.2, 30.2, 31, pz_ - 1, pz_ + 1.5, "#3a3a32")
        for i in range(4):
            tx = px_ - 2.4 + i * 1.6
            tube = k.metal(sb, tx - 0.7, tx + 0.7, 30.6, 32, pz_ - 3.5, pz_ + 0.5, shade(base, 0.85),
                           rot=(-28, 0, 0), pivot=(tx, 31, pz_ + 0.5), mud=0, dust=0.4)
            tube.front.fill("#141414")

    # ---------------------------------------------------------------- gun
    k.bars(barrel, "z", (0, 29, 0), -24.5, -20, 4.2, 4, color=base, camo=True)
    canvas = "#4a4234"
    k.bars(barrel, "z", (0, 29, 0), -28, -24.5, 3.2, 4, color=canvas)
    k.bars(barrel, "z", (0, 29, 0), -56, -28, 2.1, 6, color=base, camo=True)
    k.bars(barrel, "z", (0, 29, 0), -58, -56, 2.5, 6, color=shade(base, 0.9), camo=True)
    k.bars(barrel, "z", (0, 29, 0), -69, -58, 2.9, 6, color=base, camo=True)
    k.bars(barrel, "z", (0, 29, 0), -71, -69, 2.5, 6, color=shade(base, 0.9), camo=True)
    k.bars(barrel, "z", (0, 29, 0), -97, -71, 1.9, 6, color=base, camo=True)
    k.bars(barrel, "z", (0, 29, 0), -100, -97, 2.0, 6, color="#4a4840")
    for z in (-36, -46, -79, -89):
        k.bars(barrel, "z", (0, 29, 0), z - 0.5, z + 0.5, 2.35 if z > -60 else 2.15, 6, color=shade(base, 0.55),
               flat=True)
    k.bars(barrel, "z", (0, 29, 0), -100.2, -99.9, 1.3, 4, color="#0c0c0c", flat=True)
    k.bars(barrel, "z", (3.6, 27.2, 0), -26, -23, 0.6, 2, color="#151515", flat=True)  # coax muzzle
    # IR searchlight on the right, linked to the gun
    k.bars(barrel, "z", (-11.5, 31.5, 0), -27, -21.5, 3.0, 4, color=shade(base, 0.9), camo=True)
    k.bars(barrel, "z", (-11.5, 31.5, 0), -27.4, -27, 2.5, 4, color="#3d1a22", flat=True)
    k.flat(barrel, -11.5 - 2.2, -11.5 + 2.2, 31.2, 31.8, -27.5, -27.3, "#6a3444")
    k.flat(barrel, -12.5, -10.5, 27, 28.5, -25, -22, "#2c2b27")  # bracket
    k.flat(barrel, -11, -4, 27.5, 28.3, -24, -23, "#2c2b27")
    return m


# Seats are where a rider's hips go (model units). Seat 0 is the driver in his hatch at the hull front, seat 1 the
# commander standing in his cupola (it does not turn with the turret). length/width/height are the extents without
# the gun (length includes the rear stowage and, on the T-72, the fuel drums; height is the top of the cupola MG or
# sensor mast, without the antenna whips). Running-gear bones: rw_<l|r>0 is the front idler, then the road wheels
# front to rear, and the last one (rw_l8/rw_r8 on the NATO tank, rw_l7/rw_r7 on the Red Fang tank) the drive sprocket.
SPECS = {
    "tank_nato": dict(
        seats=[(0, 13, -43), (-9, 34, 1)],
        wheel_radius=5.0,
        turret_pivot=(0, 25, -2), barrel_pivot=(0, 33.5, -25), muzzle=(0, 33.5, -100), coax_muzzle=(4, 31, -34),
        exhaust=[(-6, 18.5, 61.5), (6, 18.5, 61.5)],
        length=124, width=57, height=50,
        cubes=679),
    "tank_redfang": dict(
        seats=[(0, 12, -29.5), (-8, 30, 0.5)],
        wheel_radius=6.0,
        turret_pivot=(0, 23, -4), barrel_pivot=(0, 29, -19), muzzle=(0, 29, -100), coax_muzzle=(3.6, 27.2, -26),
        exhaust=[(25.5, 21.7, 33)],
        length=124, width=55, height=45,
        cubes=840),
}
