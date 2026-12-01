"""The light vehicles, in detail: the NATO light utility vehicle (an armoured 4x4 with an M2 .50 cal in a gunner's
turret) and the Red Fang technical (a crew-cab pickup with a PKM on a pintle welded into its bed).

Units and frame (as every vehicle): 16 model units = 1 block = 1 metre, the ground is y = 0, the vehicle faces -Z
and its left (driver's) side is +X. The footprint is centred on x = 0, z = 0.

Bones (both vehicles)
---------------------
    root > body                          everything static
           wheel_fl, wheel_fr,           the wheels, pivots on the axle centres (spin about X, the front pair
           wheel_rl, wheel_rr            steers about Y); f/r front/rear, l/r left (+X) / right (-X)
           steering_wheel                the steering wheel (tilted at rest; turn it about its local Z to steer)
           gun_yaw > gun_pitch           the mounted gun: traverse about Y on the ring/pintle axis, elevate about X
                                         on the trunnion. At rest the gun points straight forward (-Z).

SPECS gives the seats, the wheel radius, the gun pivots and muzzle, the exhaust outlet and the extents.
Round parts are faceted: the tyres and rims are 12-sided (six slabs turned 30 degrees apart, their ends the flats),
barrels and posts are squares turned 45 degrees, the gun ring is eight straight segments.
Glass is cut out of the texture (alpha 0) apart from its seal and a few glints, so the interior shows through
with the entity_alphatest material.
"""
from __future__ import annotations

import math
import random

import numpy as np
from PIL import Image

from modelkit import Model, mix, rgba, shade
from models import emblem, paint, panel, rivets, vehicle_palette

RUBBER = "#1d1e20"
STEEL = "#2b2d29"
GUNMETAL = "#34373b"
GUN_DARK = "#1f2124"
BRASS = "#b8973c"
MUD = "#4d3e2b"


# =========================================================================== small helpers

def hexc(c):
    r, g, b, _a = rgba(c)
    return f"#{r:02x}{g:02x}{b:02x}"


def flat(bone, origin, size, color, inflate=0.0, rot=None, pivot=None):
    """A flat-coloured box (no texture space)."""
    return bone.flat_cube(origin, size, hexc(color), inflate, rot, pivot)


def box(bone, origin, size, color, noise=3, seed=0, inflate=0.0, rot=None, pivot=None, bottom=0.72):
    """A painted box: one material, light from above."""
    c = bone.cube(origin, size, inflate, rot, pivot)
    paint(c, color, noise=noise, seed=seed, bottom=bottom)
    return c


def rod(bone, axis, centre, r, a0, a1, color, n=2, painted=False, seed=0):
    """A round bar along `axis` ('x', 'y' or 'z') from a0 to a1, its section a 4n-gon of n turned squares."""
    size = max(1, round(2 * r))
    infl = r - size / 2
    L = max(1, round(a1 - a0))
    cx, cy, cz = centre
    out = []
    for i in range(n):
        ang = 90.0 * i / n
        if axis == "x":
            o, s, rot = (a0, cy - size / 2, cz - size / 2), (L, size, size), (ang, 0, 0)
        elif axis == "y":
            o, s, rot = (cx - size / 2, a0, cz - size / 2), (size, L, size), (0, ang, 0)
        else:
            o, s, rot = (cx - size / 2, cy - size / 2, a0), (size, size, L), (0, 0, ang)
        rot = rot if ang else None
        piv = (cx, cy, cz) if axis != "y" else (cx, a0, cz)
        if axis == "x":
            piv = (a0, cy, cz)
        elif axis == "z":
            piv = (cx, cy, a0)
        k = infl - 0.02 * i  # turned copies sit a hair inside: no coplanar end faces
        if painted:
            out.append(box(bone, o, s, color, 2, seed + i, inflate=k, rot=rot, pivot=piv if rot else None))
        else:
            out.append(flat(bone, o, s, color, inflate=k, rot=rot, pivot=piv if rot else None))
    return out


def ring_y(bone, centre, R, thick, y0, height, color, n=8, painted=True, seed=0):
    """An annulus about a vertical axis: n straight segments turned evenly (a gun ring)."""
    cx, cz = centre
    seg = max(1, round(2 * (R + thick / 2) * math.tan(math.pi / n)) + 1)
    out = []
    for i in range(n):
        ang = 360.0 * i / n
        o = (cx - seg / 2, y0, cz - R - thick / 2)
        s = (seg, height, thick)
        rot = (0, ang, 0) if ang else None
        piv = (cx, y0, cz)
        if painted:
            c = box(bone, o, s, color, 3, seed + i, rot=rot, pivot=piv if rot else None)
            for f in c.sides:
                rivets(f, shade(color, 1.3), step=3, inset=0)
            out.append(c)
        else:
            out.append(flat(bone, o, s, color, rot=rot, pivot=piv if rot else None))
    return out


# --------------------------------------------------------------------------- world-space paint

_GRIDS = {}


def _grid(seed):
    if seed not in _GRIDS:
        _GRIDS[seed] = np.random.default_rng(seed).random((256, 256))
    return _GRIDS[seed]


def vnoise(a, b, cell, seed):
    """Smooth value noise in [0, 1] at world plane coordinates (a, b)."""
    g = _grid(seed)
    a = np.asarray(a, float) / cell + 1000.0
    b = np.asarray(b, float) / cell + 1000.0
    i, j = np.floor(a).astype(np.int64), np.floor(b).astype(np.int64)
    fa, fb = a - i, b - j
    fa, fb = fa * fa * (3 - 2 * fa), fb * fb * (3 - 2 * fb)
    i0, i1, j0, j1 = i % 256, (i + 1) % 256, j % 256, (j + 1) % 256
    v00, v10, v01, v11 = g[j0, i0], g[j0, i1], g[j1, i0], g[j1, i1]
    return (v00 * (1 - fa) + v10 * fa) * (1 - fb) + (v01 * (1 - fa) + v11 * fa) * fb


def face_coords(c, name):
    """World coordinates of each texel of a face of an (unturned) box: plane coords a, b, the world height y and
    whether the face is a side."""
    x0, y0, z0 = c.origin
    w, h, d = c.size
    x1, y1, z1 = x0 + w, y0 + h, z0 + d
    f = getattr(c, name)
    I, J = np.meshgrid(np.arange(f.w) + 0.5, np.arange(f.h) + 0.5)
    if name == "right":
        return z1 - I, y1 - J, y1 - J, True
    if name == "left":
        return z0 + I, y1 - J, y1 - J, True
    if name == "front":
        return x0 + I, y1 - J, y1 - J, True
    if name == "back":
        return x1 - I, y1 - J, y1 - J, True
    if name == "top":
        return x0 + I, z1 - J, np.full(I.shape, y1), False
    return x0 + I, z0 + J, np.full(I.shape, y0), False


FACE_NAMES = ("right", "front", "left", "back", "top", "bottom")
PLANE_KEY = {"right": 1, "left": 1, "front": 2, "back": 2, "top": 3, "bottom": 3}


def skin(c, pal, seed, mud=11.0, lines=True, camo=True, base=None, rust=0.0, dust=0.0, cell=6.0, mud_color=MUD,
         jitter=5, faces=FACE_NAMES):
    """Paint a body panel in world space: the camouflage (or the faded base colour) continues from box to box on the
    same plane, mud climbs the sides up to `mud` units above the ground, rust patches (`rust` 0..1) and dust on the
    tops; seams round the faces."""
    basec = np.array(rgba(base or pal["base"])[:3], float)
    spots = [(np.array(rgba(s)[:3], float), t) for s, t in pal["spots"]] if camo else []
    mudc = np.array(rgba(mud_color)[:3], float)
    rng = np.random.default_rng(abs(hash((c.origin, c.size, seed))) % (2 ** 32))
    for name in faces:
        f = getattr(c, name)
        if f.w == 0 or f.h == 0:
            continue
        a, b, wy, side = face_coords(c, name)
        key = PLANE_KEY[name]
        col = np.empty(a.shape + (3,))
        col[:] = basec
        if not camo:  # faded paint: big soft variation
            v = vnoise(a, b, 9, seed + key * 7)
            col *= (0.9 + 0.18 * v)[..., None]
        for li, (sc, t) in enumerate(spots):
            n = vnoise(a, b, cell, seed + 100 * li + key) * 0.78 + vnoise(a, b, cell / 3, seed + 50 + li + key) * 0.22
            col[n > t] = sc
        if rust:
            n = vnoise(a, b, 3.0, seed + 300 + key) * 0.7 + vnoise(a, b, 1.2, seed + 301 + key) * 0.3
            r1 = n > 1 - rust * 0.5
            r2 = n > 1 - rust * 0.32
            col[r1] = col[r1] * 0.35 + np.array([138, 76, 36.0]) * 0.65
            col[r2] = np.array([104, 52, 26.0])
        if side and mud:
            t = np.clip((mud - wy) / mud, 0, 1)
            m = t * 1.3 + (vnoise(a, wy, 2.0, seed + 77 + key) - 0.5) * 0.9
            mm = m > 0.55
            col[mm] = col[mm] * 0.25 + mudc * 0.75
            dots = rng.random(a.shape) < t * 0.22
            col[dots] = mudc * 0.85
        if not side and dust:
            n = vnoise(a, b, 4.0, seed + 500) * dust
            col = col * (1 - n[..., None]) + np.array([150, 132, 100.0]) * n[..., None]
        if not side and mud and wy.flat[0] < mud:
            mm = rng.random(a.shape) < 0.5
            col[mm] = col[mm] * 0.4 + mudc * 0.6
        col += rng.integers(-jitter, jitter + 1, a.shape)[..., None] if jitter else 0
        if name == "top":
            col *= 1.05
        elif name == "bottom":
            col *= 0.58
        if lines and f.w >= 5 and f.h >= 5:
            col[0, :] *= 0.78
            col[-1, :] *= 0.72
            col[:, 0] *= 0.78
            col[:, -1] *= 0.78
        arr = np.dstack([np.clip(col, 0, 255), np.full(a.shape, 255)]).astype(np.uint8)
        c.img.paste(Image.fromarray(arr, "RGBA"), (f.x, f.y))
    return c


def glass(c, frame="#22251f", tint="#86aab4", glint="#dcecf0", armoured=False, crack=False, seed=0):
    """Glass: cut out (the interior shows), with its seal, a couple of glints and (armoured) a green edge."""
    rnd = random.Random(seed)
    for f in c.faces:
        if f.w == 0 or f.h == 0:
            continue
        f.fill(None)
        f.border(frame)
        if armoured and f.w > 4 and f.h > 4:  # the thick laminate shows green at its edges
            for x in range(1, f.w - 1):
                f.px(x, 1, "#5d8476")
            for y in range(1, f.h - 1):
                f.px(1, y, "#5d8476")
        if f.w > 3 and f.h > 3:  # two short glints in the upper corner
            for x0, n in ((1, 3), (4, 2)):
                for t in range(n):
                    x, y = x0 + t, n - t
                    if 1 <= x < f.w - 1 and 1 <= y < f.h - 1:
                        f.px(x, y, glint if n == 3 else tint)
        if crack and f.w >= 6 and f.h >= 5:  # a bullet star
            cx, cy = rnd.randint(2, max(2, f.w - 3)), rnd.randint(2, max(2, f.h - 3))
            f.px(cx, cy, "#f4f4f0")
            for dx, dy in ((1, 1), (-1, -1), (2, -1)):
                f.px(cx + dx, cy + dy, "#cfdde0")
    mirror_pane(c)
    return c


def mirror_pane(c):
    """A pane of no thickness shows both its faces in one plane (alpha-test entities are not culled): make the back
    face the mirror image of the front so the two agree texel for texel."""
    for fa, fb in ((c.front, c.back), (c.left, c.right)):
        if fa.w and fa.h:
            piece = c.img.crop((fa.x, fa.y, fa.x + fa.w, fa.y + fa.h)).transpose(Image.FLIP_LEFT_RIGHT)
            c.img.paste(piece, (fb.x, fb.y))


def bullet_holes(face, n, seed, dark="#141210", rim="#8a8478"):
    rnd = random.Random(seed)
    for _ in range(n):
        x, y = rnd.randint(1, max(1, face.w - 2)), rnd.randint(1, max(1, face.h - 2))
        face.px(x, y, dark)
        face.px(x + 1, y, rim)
        face.px(x, y - 1, rim)


def stencil_bars(face, x0, y0, n, color="#d8d4c4"):
    """A row of small stencil marks (unit numbers without text)."""
    for i in range(n):
        if i % 3 != 2:
            face.px(x0 + i, y0, color)


# --------------------------------------------------------------------------- wheels

def _radial(c, faces, fn):
    for f in faces:
        for j in range(f.h):
            for i in range(f.w):
                dx, dy = i + 0.5 - f.w / 2, j + 0.5 - f.h / 2
                r = math.hypot(dx, dy)
                th = math.degrees(math.atan2(dy, dx)) % 360
                col = fn(r, th)
                if col is not None:
                    f.px(i, j, col)


def _wheel_cube(bone, axis, centre, u0, L, r2, ang, inflate=0.0, flat_color=None, t=None):
    """A box of the wheel: L along the axis from u0 (relative to the centre), r2 long across and t thick (a square
    when t is None), turned `ang` about the axis. A regular 2n-gon of apothem R is the union of n boxes 2R long and
    one side (2R tan(180/2n)) thick, turned 180/n apart: their ends are the flats."""
    cx, cy, cz = centre
    half = r2 / 2
    t = r2 if t is None else t
    if axis == "x":
        o, s, rot = (cx + u0, cy - half, cz - t / 2), (L, r2, t), (ang, 0, 0)
    elif axis == "z":
        o, s, rot = (cx - t / 2, cy - half, cz + u0), (t, r2, L), (0, 0, ang)
    else:
        o, s, rot = (cx - t / 2, cy + u0, cz - half), (t, L, r2), (0, ang, 0)
    rot = rot if ang else None
    if flat_color is not None:
        return flat(bone, o, s, flat_color, inflate, rot, centre if rot else None)
    return bone.cube(o, s, inflate, rot, centre if rot else None)


def _sides_of(c, axis):
    """The faces across the axis (sidewalls) and the two end faces (the flats of the tread)."""
    if axis == "x":
        return [c.right, c.left], [c.top, c.bottom]
    if axis == "z":
        return [c.front, c.back], [c.top, c.bottom]
    return [c.top, c.bottom], [c.front, c.back]


def wheel(bone, centre, R, width, outer, rim_color, axis="x", seed=0, rim_r=None, lugs=12, mud=0.15,
          hub_color=None, bolts=8):
    """A chunky off-road wheel on `bone`: a 12-sided tyre (six turned slabs) with a painted tread and twelve
    raised lugs (they reach R + 0.3: put the centre R + 0.3 above the ground), a steel rim with its lip, wheel bolts and a hub. `outer` is +1 when the outer
    face looks along +axis. Returns the number of boxes."""
    rim_r = rim_r or round(R * 0.58)
    n0 = len(bone.cubes)
    half_w = width / 2
    u_in, u_out = (-half_w, half_w) if outer > 0 else (half_w, -half_w)
    rnd = random.Random(seed)
    mudc = rgba(MUD)

    def side_fn(r, th):
        if r > R - 1.1:
            lug = (th % 30) < 15
            col = "#242527" if lug else "#1c1d1f"
        elif r > R - 1.6:
            col = "#26272a"
        elif r > rim_r - 0.2:
            col = "#202124" if abs(r - (R - 2.6)) > 0.5 else "#2a2b2e"
        else:
            col = "#18191b"
        if mud and r > R - 2.2 and rnd.random() < mud * 0.6:
            col = mix(col, mudc, 0.6)
        return col

    flat_t = max(1, round(2 * R * math.tan(math.radians(15))))
    for k, ang in enumerate(range(0, 180, 30)):
        c = _wheel_cube(bone, axis, centre, -half_w, width, 2 * R, ang, inflate=-0.02 * k, t=flat_t)
        sides, treads = _sides_of(c, axis)
        for f in c.faces:
            f.fill(RUBBER)
        _radial(c, sides, side_fn)
        for f in treads:
            across_x = axis == "x"
            n_along = f.h if across_x else f.w
            for j in range(n_along):
                for i in range(width):
                    blk = (j // 2) % 2
                    lug = (i < width * 0.62) if blk == 0 else (i >= width * 0.38)
                    groove = (j % 2 == 1) and not lug
                    col = "#323337" if lug else ("#0f1011" if groove else "#18191b")
                    if mud and rnd.random() < mud * 0.5:
                        col = mix(col, mudc, 0.55)
                    if across_x:
                        f.px(i, j, col)
                    else:
                        f.px(j, i, col)
    # raised lugs round the tread, staggered left and right
    lw = math.ceil(width * 0.6)
    for i in range(lugs):
        ang = i * 360.0 / lugs
        u0 = u_in if i % 2 == 0 else u_out
        ua = min(u0, u0 + (lw if u0 == min(u_in, u_out) else -lw))
        cx, cy, cz = centre
        if axis == "x":
            o, s, rot = (cx + ua, cy - R - 0.5, cz - 1.5), (lw, 1, 3), (ang, 0, 0)
        elif axis == "z":
            o, s, rot = (cx - 1.5, cy - R - 0.5, cz + ua), (3, 1, lw), (0, 0, ang)
        else:
            o, s, rot = (cx - 1.5, cy + ua, cz - R - 0.5), (3, lw, 1), (0, ang, 0)
        flat(bone, o, s, "#2a2b2e", inflate=-0.2, rot=rot if ang else None, pivot=centre if ang else None)
    # the rim, standing half a unit proud of the sidewall
    rim_lo = u_out - 0.5 if outer > 0 else u_out - 0.5
    lip = shade(rim_color, 0.7)

    def rim_fn(r, th):
        if r > rim_r - 0.8:
            return lip
        if abs(r - rim_r * 0.55) < 0.45 and (th % 45) < 22:
            return shade(rim_color, 0.55)  # the bolt circle's recess
        return rim_color

    rim_t = max(1, round(2 * rim_r * math.tan(math.radians(15))))
    for k, ang in enumerate(range(0, 180, 30)):
        c = _wheel_cube(bone, axis, centre, rim_lo, 1, 2 * rim_r, ang, inflate=-0.02 * k, t=rim_t)
        for f in c.faces:
            f.fill(lip)
        sides, _treads = _sides_of(c, axis)
        _radial(c, sides, rim_fn)
        for f in sides:
            f.noise(4, seed + k)
    # inner rim (seen from underneath)
    _wheel_cube(bone, axis, centre, (u_in - 0.6) if outer > 0 else (u_in - 0.4), 1, 2 * rim_r - 2, 45,
                flat_color=shade(rim_color, 0.5))
    # hub and bolts
    hub = hub_color or shade(rim_color, 0.8)
    hub_u = u_out + 0.3 if outer > 0 else u_out - 1.3
    hs = max(2, round(rim_r * 0.7))
    for k, ang in enumerate((0, 45, 90, 135)):
        _wheel_cube(bone, axis, centre, hub_u, 1, hs, ang, inflate=-0.02 * k, flat_color=hub,
                    t=max(1, round(hs * math.tan(math.radians(22.5)))))
    cap_u = u_out + 0.9 if outer > 0 else u_out - 1.9
    _wheel_cube(bone, axis, centre, cap_u, 1, 1, 0, flat_color=shade(hub, 0.6))
    br = rim_r * 0.55
    bolt_u = u_out + 0.2 if outer > 0 else u_out - 1.2
    for i in range(bolts):
        ang = math.radians(i * 360 / bolts + 22.5)
        cx, cy, cz = centre
        dy, dz = br * math.cos(ang), br * math.sin(ang)
        if axis == "x":
            o = (cx + bolt_u, cy + dy - 0.5, cz + dz - 0.5)
        elif axis == "z":
            o = (cx + dz - 0.5, cy + dy - 0.5, cz + bolt_u)
        else:
            o = (cx + dz - 0.5, cy + bolt_u, cz + dy - 0.5)
        flat(bone, o, (1, 1, 1), "#c8c4b0" if i % 4 else "#9a9688", inflate=-0.28)
    return len(bone.cubes) - n0


def mirror(bone, x_side, y, z, arm_len=3):
    """A rectangular side mirror on a short arm (x_side is +1 for the left side)."""
    s = x_side
    x_in = 17 if s > 0 else -17
    flat(bone, (x_in if s > 0 else x_in - arm_len, y, z), (arm_len, 1, 1), "#202220", inflate=-0.25)
    flat(bone, (x_in if s > 0 else x_in - arm_len, y - 3, z), (arm_len, 1, 1), "#202220", inflate=-0.25)
    hx = x_in + arm_len - 0.5 if s > 0 else x_in - arm_len - 2.5
    head = box(bone, (hx, y - 4, z - 0.5), (3, 5, 1), "#1e201e", 2, seed=int(z))
    head.back.fill("#7c98a2", 1, 1, 2, 4)  # the glass faces the driver
    head.back.px(1, 1, "#d8e8ee")
    return head


# =========================================================================== the NATO light utility vehicle

def build_humvee() -> Model:
    pal = vehicle_palette("nato")
    m = Model("vehicle_humvee", bounds=(6.0, 3.6, 1.6))
    m.bone("root", (0, 0, 0))
    body = m.bone("body", (0, 0, 0), "root")
    S = 1171  # the camouflage's seed (shared by every panel so the pattern runs on from panel to panel)
    base = pal["base"]
    dark = shade(base, 0.6)
    trim = pal["trim"]
    seat = "#3b3a2c"

    def sk(origin, size, rot=None, pivot=None, inflate=0.0, mud=11.0, lines=True, camo=True, b=body, base_c=None):
        c = b.cube(origin, size, inflate, rot, pivot)
        skin(c, pal, S, mud=mud, lines=lines, camo=camo, base=base_c, dust=0.18)
        return c

    # ------------------------------------------------------------ chassis and running gear
    for sx in (-1, 1):
        box(body, (6 if sx > 0 else -8, 4.5, -33), (2, 3, 66), STEEL, 3, 1)  # frame rails
    for z in (-31, -12, 8, 30):
        flat(body, (-6, 5, z), (12, 2, 2), "#262824")  # cross members
    flat(body, (-11, 3.8, -34), (22, 1, 12), "#30332a")  # skid plate
    for z0 in (-27, 23):  # differentials and half shafts
        box(body, (-3.5, 4, z0), (7, 5, 6), "#2a2c27", 3, z0)
        rod(body, "x", (0, 7.5, z0 + 3), 0.9, -12, 12, "#262823")
    for z, sx in ((-24, 1), (-24, -1), (26, 1), (26, -1)):  # control arms and dampers
        x0 = 3 if sx > 0 else -12
        flat(body, (x0, 4.5, z - 3), (9, 1, 2), "#2e302b")
        flat(body, (x0, 10, z + 1), (9, 1, 2), "#2e302b")
        flat(body, ((8 if sx > 0 else -10), 6, z + 2.5), (2, 9, 2), "#3a3c34", inflate=-0.3, rot=(0, 0, 18 * sx),
             pivot=(9 * sx, 6, z + 3))
    flat(body, (-12, 8, -10), (24, 1, 29), "#24261f")  # under-floor
    # the fuel tank and exhaust run under the right side
    box(body, (-12, 5, 0), (6, 4, 12), "#2e3029", 3, 5)
    rod(body, "z", (-10.5, 5.5, 0), 0.7, -14, 14, "#4a4038")
    flat(body, (-16.5, 4.8, 13.3), (6, 1, 1), "#4a4038", inflate=0.15)  # elbow out to the side
    flat(body, (-17.2, 4.6, 13.1), (1, 1, 1), "#151413", inflate=0.3)  # outlet (soot)

    # ------------------------------------------------------------ front: engine bay, fenders, hood, grille
    sk((-11.5, 8, -33), (23, 11, 23), lines=False, mud=0)  # engine housing (seen inside the wheel wells)
    for sx in (-1, 1):
        x0 = 12 if sx > 0 else -17
        sk((x0, 16, -33), (5, 3, 18))  # fender over the front wheel
        sk((x0, 7, -15), (5, 13, 6))  # cowl side behind the front wheel
        # inner wheel-well wall and the arch flare (top strip with chamfered corners)
        flat(body, ((11.5 if sx > 0 else -12.5), 8, -32), (1, 8, 16), "#22231e")
        xf = 16.8 if sx > 0 else -17.8
        for z0, ln in ((-32.5, 16),):
            sk((xf, 15.2, z0), (1, 1, ln), lines=False)
            sk((xf, 15.2, -16.8), (1, 1, 3), rot=(-45, 0, 0), pivot=(xf, 15.7, -16.5), lines=False)
        flat(body, ((14 if sx > 0 else -16), 9, -15.2), (2, 6, 1), "#1a1b18")  # mud flap
    hood_rot, hood_piv = (3.6, 0, 0), (0, 21, -10)
    hood = sk((-17, 19, -33.5), (34, 2, 23.5 // 1), rot=hood_rot, pivot=hood_piv)
    hood.top.fill(shade(base, 0.7), 0, 0, None, 1)
    bulge = sk((-9, 20.6, -30), (18, 1, 19), rot=hood_rot, pivot=hood_piv, inflate=-0.2)
    bulge.top.fill(shade(base, 0.55), 3, 1, 15, 5)  # the intake screen at the back of the bulge
    for y in range(1, 5):
        bulge.top.hline(y, "#1e201a", 3, 15) if y % 2 else None
    emblem(bulge.top, "nato", 9, 12, 5)
    for sx in (-1, 1):  # rubber hood latches over the front edge
        flat(body, (13 * sx - 0.5, 16.5, -34.2), (1, 3, 1), "#151614")
        flat(body, (8 * sx - 1, 20.9, -33), (2, 1, 3), "#151614", rot=hood_rot, pivot=hood_piv)
    grille = body.cube((-11.5, 9, -33.9), (23, 10, 1))
    paint(grille, shade(base, 0.85), noise=3, seed=4)
    g = grille.front
    g.fill(shade(base, 0.8))
    for x in range(2, g.w - 2):
        if x % 2 == 0 and not (3 <= x <= 7 or g.w - 8 <= x <= g.w - 4):
            g.vline(x, "#141511", 2, g.h - 2)
    g.border(shade(base, 0.6))
    for sx in (-1, 1):  # round headlights in the grille, with wire guards
        cx = 6.5 * sx
        rod(body, "z", (cx, 14.5, 0), 2.1, -34.6, -33.6, "#1b1c1a")
        lens = body.cube((cx - 1.5, 13, -34.9), (3, 3, 1), inflate=-0.1)
        paint(lens, "#e8e2b8", noise=2, seed=sx + 5)
        lens.front.fill("#f6f0cc")
        lens.front.px(0, 0, "#ffffff")
        lens.front.px(1, 0, "#ffffff")
        for dy in (-1.5, 0.5):
            flat(body, (cx - 2, 14.5 + dy, -35.6), (4, 1, 1), "#262722", inflate=-0.35)
        flat(body, (cx - 0.5, 12.5, -35.6), (1, 4, 1), "#262722", inflate=-0.35)
        # turn signal and blackout marker on the fender front
        flat(body, (14.5 * sx - 1, 17, -33.4), (2, 1, 1), "#d88a28", inflate=-0.1)
        flat(body, (12.5 * sx - 0.5, 17, -33.4), (1, 1, 1), "#c8302c", inflate=-0.15)
    # bumper with a winch in the middle, tow shackles and a brush guard
    for sx in (-1, 1):
        bp = sk(((6 if sx > 0 else -17), 7, -36), (11, 4, 3), mud=13, camo=False, base_c=shade(base, 0.75))
        rivets(bp.front, shade(base, 0.95), step=3, inset=1)
        sh = 12.5 * sx
        flat(body, (sh - 1, 5.6, -36.5), (2, 2, 1), "#2a2a24", inflate=-0.1)  # tow shackle mounts
        flat(body, (sh - 1, 5.2, -37.4), (2, 1, 2), "#8a2a22", inflate=-0.2)  # red shackle
        for x in (3.5 * sx, 9.5 * sx):  # brush guard uprights
            flat(body, (x - 0.5, 11, -36), (1, 8, 1), "#2b2d26", inflate=0.05)
    flat(body, (-10, 18.5, -36), (20, 1, 1), "#2b2d26", inflate=0.05)
    for sx in (-1, 1):
        flat(body, (9.5 * sx - 0.5, 18.5, -36), (1, 1, 3), "#2b2d26", inflate=0.05)  # back to the hood
    box(body, (-6, 6.5, -36), (12, 1, 3), "#2a2c26", 2, 9)
    box(body, (-6, 10.5, -36), (12, 1, 3), "#2a2c26", 2, 10)
    for sx in (-1, 1):
        flat(body, (5 * sx - 0.5, 7.5, -36), (1, 3, 3), "#2a2c26")
    drum = rod(body, "x", (0, 9, -34.6), 1.5, -4.5, 4.5, "#3a3a34", painted=True, seed=12)
    for d in drum:
        for f in (d.front, d.back, d.top, d.bottom):
            for x in range(0, f.w, 2):
                f.vline(x, "#55554c")
    flat(body, (-2.5, 7.8, -37), (5, 1, 1), "#9a9c94", inflate=-0.1)  # fairlead rollers
    flat(body, (-2.5, 9.8, -37), (5, 1, 1), "#9a9c94", inflate=-0.1)
    flat(body, (-0.5, 8.2, -37.4), (1, 2, 1), "#b0b0a8", inflate=-0.2)  # cable
    flat(body, (-0.5, 6.4, -37.6), (1, 2, 1), "#8a2a22", inflate=-0.1)  # hook

    # ------------------------------------------------------------ cab: tub, doors, windscreen, roof
    flat(body, (-15, 8, -10), (30, 1, 29), "#2a2b25")  # floor
    for sx in (-1, 1):
        x0 = 15 if sx > 0 else -17
        sk((x0, 6, -9), (2, 2, 27), mud=14, lines=False, camo=False, base_c=shade(base, 0.7))  # rocker
    cowl = sk((-17, 20, -11), (34, 2, 2), lines=False)
    for sx in (-1, 1):  # wiper arms
        flat(body, (5 * sx - 3, 21.8, -10.3), (6, 1, 1), "#151614", inflate=-0.3, rot=(0, 0, 14 * sx),
             pivot=(5 * sx, 22, -10))
    doors = []
    for sx in (-1, 1):
        xo = 15 if sx > 0 else -17
        for k, (z0, z1) in enumerate(((-9, 5), (5, 18))):
            L = z1 - z0
            lower = sk((xo, 8, z0), (2, 13, L), mud=11)
            outer = lower.left if sx > 0 else lower.right
            outer.border(shade(base, 0.55))
            # bolt rows of the armour kit and the handle
            for yy in (2, 10):
                for xx in range(2, outer.w - 1, 3):
                    outer.px(xx, yy, shade(base, 1.35))
            hx = (outer.w - 4) if sx > 0 else 1  # the handle toward the rear edge
            if k == 0:
                emblem(outer, "nato", outer.w // 2, 6, 5)
            flat(body, ((17 if sx > 0 else -17.6), 17, (z1 - 3.5) if sx > 0 else (z1 - 3.5)), (1, 1, 3),
                 "#1a1b18", inflate=-0.15)  # pull handle
            flat(body, ((17 if sx > 0 else -17.4), 17.3, z1 - 3.2), (1, 1, 1), "#4a4a40", inflate=-0.1)
            if k == 0:
                for hy in (10, 18):  # hinges on the front edge
                    flat(body, ((16.6 if sx > 0 else -17.6), hy, z0 - 0.3), (1, 2, 1), "#262722")
            # window frame: posts, top rail, glass
            sk((xo, 21, z0), (2, 7, 2), lines=False)
            sk((xo, 21, z1 - 2), (2, 7, 2), lines=False)
            sk((xo, 26, z0 + 2), (2, 2, L - 4), lines=False)
            sk((xo, 21, z0 + 2), (2, 1, L - 4), lines=False)
            gl = body.cube(((16 if sx > 0 else -16), 22, z0 + 2), (0, 4, L - 4))
            glass(gl, armoured=True)
            doors.append(lower)
    # windscreen: split armoured panes, raked back 12 degrees
    ws_rot, ws_piv = (-12, 0, 0), (0, 22, -10)
    for sx in (-1, 1):
        sk(((15 if sx > 0 else -17), 22, -11), (2, 7, 2), rot=ws_rot, pivot=ws_piv, lines=False)
        gl = body.cube(((1 if sx > 0 else -15), 22.5, -10), (14, 6, 0), rotation=ws_rot, pivot=ws_piv)
        glass(gl, armoured=True, seed=sx)
        sk(((1 if sx > 0 else -15), 22, -11), (14, 1, 2), rot=ws_rot, pivot=ws_piv, lines=False)
    sk((-1, 22, -11), (2, 7, 2), rot=ws_rot, pivot=ws_piv, lines=False)
    sk((-17, 28, -11.5), (34, 1, 2), rot=ws_rot, pivot=ws_piv, lines=False)
    for sx in (-1, 1):
        mirror(body, sx, 25.5, -10.5)
    # roof, open round the turret ring (ring centre x 0, z 5)
    roof = [sk((-17, 28, -9.5), (34, 2, 8.5)), sk((-17, 28, 11), (34, 2, 9)),
            sk((6, 28, -1), (11, 2, 12)), sk((-17, 28, -1), (11, 2, 12))]
    for r in roof:
        r.top.border(shade(base, 0.6))
    for cxz in ((6, -1), (-6, -1), (6, 11), (-6, 11)):  # corner fillers round the ring opening
        flat(body, (cxz[0] - 1.5, 28.2, cxz[1] - 1.5), (3, 2, 3), hexc(shade(base, 0.85)), rot=(0, 45, 0),
             pivot=(cxz[0], 28.2, cxz[1]))
    for sx in (-1, 1):  # drip rails
        flat(body, ((16.6 if sx > 0 else -17.6), 27.6, -9), (1, 1, 29), hexc(shade(base, 0.7)))
    # rear: sloped armoured back, quarter panels, trunk, tail
    back = sk((-17, 28, 20), (34, 2, 8), rot=(-38, 0, 0), pivot=(0, 30, 20))
    bw = body.cube((-6, 30.04, 21.5), (12, 0, 5), rotation=(-38, 0, 0), pivot=(0, 30, 20))  # small rear window
    bw.top.fill("#20231f")
    bw.top.fill("#3a5a58", 1, 1, 11, 4)
    bw.top.px(2, 1, "#c8dce0")
    for sx in (-1, 1):
        x0 = 12 if sx > 0 else -17
        sk((x0, 16, 18), (5, 7, 16))  # over the rear wheel
        sk(((15 if sx > 0 else -17), 21, 18), (2, 6, 4), lines=False)
        sk(((15 if sx > 0 else -17), 21, 21), (2, 4, 4), lines=False)
        xf = 16.8 if sx > 0 else -17.8
        sk((xf, 15.2, 19.3), (1, 1, 14), lines=False)
        sk((xf, 15.2, 18.8), (1, 1, 3), rot=(45, 0, 0), pivot=(xf, 15.7, 19.5), lines=False)
        flat(body, ((11.5 if sx > 0 else -12.5), 8, 19), (1, 8, 15), "#22231e")
        flat(body, ((14 if sx > 0 else -16), 9, 33.3), (2, 6, 1), "#1a1b18")  # rear mud flaps
    sk((-12, 8, 18), (24, 15, 16), lines=False, mud=0)  # cargo box
    lid = sk((-16, 23, 25), (32, 1, 9))
    lid.top.border(shade(base, 0.55))
    for sx in (-1, 1):
        flat(body, (8 * sx - 1, 23.6, 25.3), (2, 1, 1), "#262722")  # lid hinges
        flat(body, (8 * sx - 1, 22.5, 33.6), (2, 1, 1), "#1b1c19")  # latches
    tail = sk((-17, 9, 33), (34, 14, 1), mud=12)
    t = tail.back
    for x in range(2, t.w - 2, 4):
        t.px(x, 1, shade(base, 1.35))
    for sx in (-1, 1):  # light clusters at the corners
        lx = 14.5 * sx
        flat(body, (lx - 2, 17, 33.5), (4, 3, 1), "#1c1d1a")
        flat(body, (lx - 1.5, 18.6, 33.7), (1, 1, 1), "#c8302c", inflate=-0.1)
        flat(body, (lx - 0.2, 18.6, 33.7), (1, 1, 1), "#d88a28", inflate=-0.1)
        flat(body, (lx - 1.5, 17.3, 33.7), (1, 1, 1), "#e8e2c8", inflate=-0.15)
        flat(body, (lx - 0.2, 17.3, 33.7), (1, 1, 1), "#8a1c1a", inflate=-0.15)
        flat(body, (11 * sx - 2, 8, 33.5), (4, 3, 2), "#2a2c26")  # bumperettes
        flat(body, (11 * sx - 1, 6.6, 34.4), (2, 2, 1), "#262722")  # tow eyes
    flat(body, (-1.5, 6.5, 33.5), (3, 3, 2), "#262722")  # pintle hitch
    flat(body, (-1, 7.5, 35.2), (2, 1, 2), "#3a3c36", inflate=-0.1)
    # spare wheel on a carrier at the back right, jerry cans at the back left
    flat(body, (-13, 12, 33.6), (10, 1, 2), "#262722")
    flat(body, (-8.5, 9, 33.6), (1, 16, 2), "#262722")
    wheel(body, (-8, 16.5, 36.2), 7, 4, 1, shade(base, 0.85), axis="z", seed=91, mud=0.15)
    for i, x0 in enumerate((3, 8.8)):
        jc = panel(body.cube((x0, 11, 34), (5, 7, 2)), dict(pal, base="#4c5432"), 40 + i, lines=False,
                   rivet=False, camo=False)
        for f in (jc.front, jc.back):
            for yy in range(1, f.h - 1):  # the X stamped into each face
                xx = int(round((yy - 1) / max(1, f.h - 3) * (f.w - 1)))
                f.px(xx, yy, shade("#4c5432", 0.7))
                f.px(f.w - 1 - xx, yy, shade("#4c5432", 0.7))
        flat(body, (x0 + 0.5, 18, 34.5), (4, 1, 1), "#3a4026", inflate=-0.2)  # handles
        flat(body, (x0 + 3.5, 18, 35), (1, 1, 1), "#2a2e1c", inflate=-0.1)  # spout cap
    flat(body, (2.5, 14, 35.8), (12, 1, 1), "#1e1f1a", inflate=-0.25)  # strap
    # antennas on the rear deck corners
    for sx in (-1, 1):
        ax_ = 14 * sx
        flat(body, (ax_ - 1, 24, 30), (2, 2, 2), "#1d1e1b")
        flat(body, (ax_ - 0.5, 26, 30.5), (1, 3, 1), "#3a3b36", inflate=0.1)
        flat(body, (ax_ - 0.5, 29, 30.5), (1, 18 if sx > 0 else 14, 1), "#121312", inflate=-0.36)
    # tie-downs, grab handles, a fire extinguisher and stencils
    for sx in (-1, 1):
        flat(body, ((17 if sx > 0 else -17.6), 21.4, -6), (1, 1, 6), "#1b1c19", inflate=-0.2)  # grab rail
        flat(body, ((16.6 if sx > 0 else -17.6), 7, -15.5), (1, 1, 1), "#3a3a32")
    # ------------------------------------------------------------ interior
    dash = box(body, (-15, 16, -11), (30, 5, 3), "#24251f", 2, 21)
    d = dash.back  # the back face runs from +X (col 0) to -X
    d.fill("#151612", 2, 1, 12, 4)  # instrument cluster in front of the driver
    for gx in (3, 6, 9):
        d.px(gx, 2, "#d8d0a0")
        d.px(gx + 1, 2, "#7fa070")
    d.fill("#3a3a30", 17, 1, 27, 4)  # glovebox / radio
    d.px(19, 2, "#c8302c")
    d.px(21, 2, "#7fd08a")
    box(body, (-3.5, 9, -9), (7, 7, 27), "#2a2b24", 2, 22)  # the tall transmission tunnel
    flat(body, (-4, 18, 3), (8, 1, 6), "#3a3b30")  # gunner's platform
    flat(body, (-0.5, 9, 8.5), (1, 9, 1), "#2a2b24")
    lever = flat(body, (4.2, 16, -3), (1, 4, 1), "#141412", inflate=-0.25, rot=(-15, 0, 0), pivot=(4.7, 16, -2.5))
    flat(body, (4.1, 19.6, -3.6), (1, 1, 1), "#3a3a36", inflate=-0.05)  # knob
    flat(body, (2.2, 16, -1), (1, 3, 1), "#141412", inflate=-0.3, rot=(-10, 0, 0), pivot=(2.7, 16, -0.5))
    for x0, z0 in ((6, 0), (-13, 0), (6, 11), (-13, 11)):  # seats
        cush = box(body, (x0, 10, z0), (7, 3, 7), seat, 4, x0 + z0)
        cush.top.border(shade(seat, 0.75))
        flat(body, (x0 + 1, 9, z0 + 1), (5, 1, 5), "#1e1f1a")
        bk = box(body, (x0, 13, z0 + 6), (7, 10, 2), seat, 4, x0 + z0 + 1, rot=(-8, 0, 0),
                 pivot=(x0 + 3.5, 13, z0 + 7))
        bk.front.border(shade(seat, 0.75))
        flat(body, (x0 + 1.5, 23.3, z0 + 6.8), (4, 2, 1), seat, rot=(-8, 0, 0), pivot=(x0 + 3.5, 13, z0 + 7))
    box(body, (-14, 16, 17.5), (6, 6, 2), "#3e4430", 2, 31)  # radio rack behind the rear seat
    flat(body, (-13, 22, 18), (1, 4, 1), "#141412", inflate=-0.3)
    flat(body, (9.5, 9, -7), (2, 1, 2), "#141412", rot=(30, 0, 0), pivot=(10, 9.5, -6))  # pedals
    flat(body, (-12, 9, 17), (2, 5, 2), "#c8302c", inflate=-0.2)  # fire extinguisher
    # steering wheel on its own bone, tilted toward the driver
    sw = m.bone("steering_wheel", (9.5, 20, -6.5), "body", rotation=(-30, 0, 0))
    flat(body, (9, 19.5, -10.5), (1, 1, 4), "#141412", inflate=0.05, rot=(25, 0, 0), pivot=(9.5, 20, -6.5))  # column
    for i in range(8):
        a = i * 45
        flat(sw, (8.4, 22.1, -6.9), (2, 1, 1), "#161614", inflate=-0.05, rot=(0, 0, a), pivot=(9.5, 20, -6.5))
    flat(sw, (8.5, 19, -6.8), (2, 2, 1), "#24241f", inflate=-0.1)
    flat(sw, (7.5, 19.6, -6.7), (4, 1, 1), "#161614", inflate=-0.3)

    # ------------------------------------------------------------ wheels
    R, WID = 7, 5
    for name, (x, z) in (("wheel_fl", (14.5, -24)), ("wheel_fr", (-14.5, -24)),
                         ("wheel_rl", (14.5, 26)), ("wheel_rr", (-14.5, 26))):
        wb = m.bone(name, (x, 7.3, z), "body")
        wheel(wb, (x, 7.3, z), R, WID, 1 if x > 0 else -1, shade(base, 0.85), seed=len(name) + int(z))

    # ------------------------------------------------------------ the gunner's turret and the M2
    RC = (0, 5)  # ring centre (x, z)
    gy = m.bone("gun_yaw", (0, 30, 5), "body")
    ring_y(gy, RC, 7, 2, 30, 2, shade(base, 0.7), n=8, seed=60)
    for i in range(4):  # shield brackets
        a = math.radians(45 + 90 * i)
        flat(gy, (8.3 * math.sin(a) - 0.5, 31.5, 5 - 8.3 * math.cos(a) - 0.5), (1, 2, 1), "#262722")

    def sh(origin, size, rot=None, pivot=None, lines=True):
        c = gy.cube(origin, size, 0.0, rot, pivot)
        skin(c, pal, S + 3, mud=0, lines=lines, dust=0.1)
        return c
    # front shield: plates either side of the gun, a plate under it, a window and a top bar over it
    for sx in (-1, 1):
        p = sh(((2.5 if sx > 0 else -6.5), 31, -5), (4, 13, 1))
        for f in (p.front, p.back):
            rivets(f, shade(base, 1.3), step=3, inset=1)
    sh((-2.5, 31, -5), (5, 4, 1))
    sh((-2.5, 42, -5), (5, 2, 1))
    glass(gy.cube((-2.5, 39, -4.5), (5, 3, 0)), armoured=True, seed=3)
    flat(gy, (-2.5, 38.5, -5), (5, 1, 1), "#262722", inflate=-0.1)
    # angled wings with windows
    for sx in (-1, 1):
        x0 = 6.5 if sx > 0 else -13.5
        piv = (6.5 * sx, 31, -5)
        rot = (0, -35 * sx, 0)
        sh((x0, 31, -5), (7, 6, 1), rot=rot, pivot=piv)
        sh((x0, 42, -5), (7, 2, 1), rot=rot, pivot=piv)
        sh(((6.5 if sx > 0 else -7.5), 37, -5), (1, 5, 1), rot=rot, pivot=piv, lines=False)
        sh(((12.5 if sx > 0 else -13.5), 37, -5), (1, 5, 1), rot=rot, pivot=piv, lines=False)
        glass(gy.cube(((7.5 if sx > 0 else -12.5), 37, -4.5), (5, 5, 0), rotation=rot, pivot=piv), armoured=True, seed=7)
    # side plates running back from the wings, with windows
    for sx in (-1, 1):
        xs = 11.7 if sx > 0 else -12.7
        sh((xs, 31, -1.2), (1, 6, 13))
        sh((xs, 41, -1.2), (1, 3, 13))
        sh((xs, 37, -1.2), (1, 4, 2), lines=False)
        sh((xs, 37, 9.8), (1, 4, 2), lines=False)
        glass(gy.cube(((12.2 if sx > 0 else -12.2), 37, 0.8), (0, 4, 9)), armoured=True, seed=9)
        flat(gy, ((11.2 if sx > 0 else -12.2), 31, 9), (1, 1, 3), "#262722")  # side plate brace
    # the pintle and cradle (traverse with the ring)
    rod(gy, "y", (0, 0, -1.5), 0.9, 30, 35, "#2c2e2a", painted=True, seed=61)
    flat(gy, (-1.5, 35, -2.5), (3, 1, 2), "#2a2c28")
    for sx in (-1, 1):
        flat(gy, (1.6 * sx - 0.5, 35, -2.5), (1, 3, 2), "#2a2c28")

    gp = m.bone("gun_pitch", (0, 36.5, -1.5), "gun_yaw")
    rec = box(gp, (-1.5, 35, -5), (3, 3, 9), GUNMETAL, 2, 70)
    for f in (rec.right, rec.left):
        f.hline(1, GUN_DARK, 1, f.w - 1)
        for xx in range(1, f.w - 1, 2):
            f.px(xx, f.h - 1, "#4a4e54")
    rec.top.fill(shade(GUNMETAL, 1.1), 0, 4, None, None)
    flat(gp, (-1.5, 37.8, -4.5), (3, 1, 5), "#2c2f33", inflate=-0.15)  # feed cover
    flat(gp, (-0.5, 38.4, -4.5), (1, 1, 4), "#3c4046", inflate=-0.3)  # cover latch
    flat(gp, (-1.5, 34.6, 4), (3, 3, 1), GUN_DARK, inflate=0.05)  # back plate
    for sx in (-1, 1):  # spade grips and the butterfly trigger
        flat(gp, (1.1 * sx - 0.5, 34.5, 4.8), (1, 3, 1), "#222222", inflate=-0.1, rot=(15, 0, 0), pivot=(sx, 36, 5))
        flat(gp, (1.1 * sx - 0.5, 35.6, 5.3), (1, 1, 2), "#1a1a1a", inflate=-0.05)
    flat(gp, (-1, 36.2, 4.6), (2, 1, 1), "#3c3c3c", inflate=-0.2)
    flat(gp, (-0.5, 38, 2.5), (1, 2, 1), "#26282b", inflate=-0.1)  # rear sight leaf
    flat(gp, (-2.4, 35.6, -1), (1, 1, 3), "#26282b", inflate=-0.1)  # charging handle (right side)
    flat(gp, (-2.8, 35.5, 1.6), (1, 2, 1), "#1c1c1c", inflate=-0.15)
    jacket = rod(gp, "z", (0, 36.5, 0), 1.25, -11, -5, "#2c2f33", painted=True, seed=72)
    for j in jacket:
        for f in j.sides:
            for yy in range(1, f.h - 1, 2):
                f.px(f.w // 2, yy, "#0c0c0c")  # cooling holes
    rod(gp, "z", (0, 36.5, 0), 0.6, -22, -11, "#25272a", painted=True, seed=73)
    rod(gp, "z", (0, 36.5, 0), 0.85, -23.5, -21.5, "#1c1d1f")
    flat(gp, (-0.5, 37.3, -5.8), (1, 2, 1), "#26282b", inflate=-0.15)  # front sight
    flat(gp, (-0.5, 38.4, -11), (1, 1, 4), "#202225", inflate=-0.1)  # carry handle grip
    for zz in (-11, -8):
        flat(gp, (-0.5, 37.2, zz), (1, 2, 1), "#202225", inflate=-0.2)
    # ammo can on the left on a tray, the belt into the feedway
    flat(gp, (1.5, 34.2, -4.5), (4, 1, 6), "#2a2c28")
    can = box(gp, (2, 35, -4.5), (3, 4, 6), "#4b5531", 3, 74)
    for f in (can.right, can.left):
        f.fill("#d8d4c4", 1, 1, 4, 2)  # the yellow-white stencil band
        f.hline(0, shade("#4b5531", 0.7))
    flat(gp, (1.8, 38.9, -4.4), (3, 1, 6), "#3e4628", inflate=-0.1)  # lid
    flat(gp, (2.8, 39.1, -1.8), (1, 1, 1), "#2a2a22", inflate=-0.05)  # latch
    for i in range(3):
        flat(gp, (1.3 + i * 0.4, 38.0 - i * 0.4, -3.6 + i * 0.1), (1, 1, 2), BRASS, inflate=-0.2)
    flat(gp, (1.2, 37.3, -3.3), (1, 1, 2), "#1a1a18", inflate=-0.25)
    return m


# =========================================================================== the Red Fang technical

def build_technical() -> Model:
    pal = vehicle_palette("redfang")
    m = Model("vehicle_technical", bounds=(6.0, 3.4, 1.4))
    m.bone("root", (0, 0, 0))
    body = m.bone("body", (0, 0, 0), "root")
    S = 2333
    base = pal["base"]
    door_b = "#8b9ca2"  # the replacement door, from a pale blue truck
    rust_c = "#7a3e1e"
    seat = "#4a3a2a"
    PIPE = "#2c2a26"

    def sk(origin, size, rot=None, pivot=None, inflate=0.0, mud=10.0, lines=True, b=body, base_c=None, rust=0.3,
           holes=0, seed_off=0):
        c = b.cube(origin, size, inflate, rot, pivot)
        skin(c, pal, S + seed_off, mud=mud, lines=lines, camo=False, base=base_c, rust=rust, dust=0.3,
             mud_color="#6a5236")
        if holes:
            for i, f in enumerate(c.sides):
                if f.w > 4 and f.h > 4:
                    bullet_holes(f, holes, S + i + int(c.origin[2]))
        return c

    # ------------------------------------------------------------ chassis
    for sx in (-1, 1):
        box(body, (5 if sx > 0 else -7, 4, -38), (2, 3, 78), "#3a2e24", 4, 1)
    for z in (-35, -14, 10, 30):
        flat(body, (-5, 4.5, z), (10, 2, 2), "#33291f")
    for z0 in (-29, 21):
        box(body, (-3, 3.5, z0), (6, 5, 6), "#3a3026", 3, z0)
        rod(body, "x", (0, 6.3, z0 + 3), 0.9, -11, 11, "#2e2820")
    for sx in (-1, 1):  # leaf springs on the rear axle, wishbones in front
        flat(body, ((5 if sx > 0 else -7), 4.5, 16), (2, 1, 16), "#2a241e", inflate=0.1)
        flat(body, ((3 if sx > 0 else -11), 5, -28), (8, 1, 2), "#2a241e")
        flat(body, ((3 if sx > 0 else -11), 8.5, -25), (8, 1, 2), "#2a241e")
    flat(body, (-11, 7, -14), (22, 1, 24), "#2a241e")  # cab floor pan
    box(body, (-11, 6, 10), (6, 4, 8), "#3a3026", 3, 7)  # fuel tank
    rod(body, "z", (-9.5, 5, 0), 0.6, -12, 41, "#4a3a30")  # exhaust out the back
    flat(body, (-10.1, 4.4, 40.6), (1, 1, 1), "#121110", inflate=0.25)

    # ------------------------------------------------------------ front clip
    sk((-10.5, 8, -38), (21, 10, 23), lines=False, mud=0, rust=0)  # engine housing
    for sx in (-1, 1):
        x0 = 10.5 if sx > 0 else -15
        sk((x0, 14, -38), (5, 5, 23))  # front fender
        sk((x0, 7, -19), (5, 8, 4), holes=1 if sx < 0 else 0)  # behind the front wheel
        sk((x0, 9, -38), (5, 5, 4))  # ahead of the front wheel
        flat(body, ((10 if sx > 0 else -11), 7, -33), (1, 7, 14), "#2a2219")  # wheel-well wall
        flat(body, ((12.5 if sx > 0 else -14.5), 8, -19.4), (2, 6, 1), "#1c1a17")  # mud flap
        flat(body, ((14.6 if sx > 0 else -15.6), 13.6, -33.5), (1, 1, 14), "#2a241c")  # arch lip
    hood_rot, hood_piv = (4, 0, 0), (0, 20, -15)
    hood = sk((-15, 18, -38), (30, 2, 23), rot=hood_rot, pivot=hood_piv, rust=0.45)
    hood.top.fill(shade(base, 0.7), 0, 0, None, 1)
    for x in range(6, 24, 6):  # pressed ribs
        hood.top.vline(x, shade(base, 0.86), 2, 20)
    grille = body.cube((-9, 10, -38.6), (18, 7, 1))
    paint(grille, "#2a2622", noise=3, seed=4)
    g = grille.front
    for y in range(1, g.h - 1, 2):
        g.hline(y, "#5a5650", 1, g.w - 1)  # horizontal chrome bars, dull
    g.border("#3a3530")
    g.fill("#1a1816", 7, 2, 11, 5)  # badge torn off: an empty, rusty hole
    g.px(8, 3, rust_c)
    for sx in (-1, 1):  # square headlights, one smashed
        hx = 9.5 if sx > 0 else -13.5
        hl = body.cube((hx, 13, -38.7), (4, 3, 1))
        paint(hl, "#3a3530", noise=2, seed=sx)
        hl.front.fill("#e8e4c8" if sx > 0 else "#4a4a46", 1, 0, 3, 2)
        hl.front.px(1, 0, "#ffffff" if sx > 0 else "#9aa0a0")
        flat(body, ((10 if sx > 0 else -13), 11, -38.4), (3, 1, 1), "#d88a28", inflate=-0.15)  # indicator
    # steel bumper and a welded bull bar
    bp = sk((-15, 7, -40.5), (30, 3, 2), mud=12, base_c="#4a443c", rust=0.55)
    for sx in (-1, 1):
        flat(body, (11 * sx - 1, 5.5, -41.3), (2, 2, 1), "#7a2a1c", inflate=-0.1)  # tow hooks
        for x in (4 * sx, 11 * sx):
            flat(body, (x - 0.5, 10, -41), (1, 10, 1), PIPE, inflate=0.1)
        flat(body, (11 * sx - 0.5, 19.4, -41), (1, 1, 3), PIPE, inflate=0.1)
    flat(body, (-11.5, 19.4, -41), (23, 1, 1), PIPE, inflate=0.1)
    flat(body, (-4.5, 15, -41), (9, 1, 1), PIPE, inflate=0.1)
    flat(body, (-6, 5, -41), (12, 1, 1), "#7a6a58", inflate=-0.1)  # a number plate, blank and bent
    flat(body, (-6, 4.8, -41.3), (1, 2, 1), "#3a3028", inflate=-0.2)

    # ------------------------------------------------------------ cab
    for sx in (-1, 1):
        x0 = 13 if sx > 0 else -15
        sk(((13 if sx > 0 else -15), 5, -15), (2, 2, 25), mud=14, base_c="#4a3e30", rust=0.5, lines=False)  # sills
    cowl = sk((-15, 19, -16), (30, 1, 2), lines=False)
    for sx in (-1, 1):
        flat(body, (5 * sx - 3, 19.8, -15.4), (6, 1, 1), "#141210", inflate=-0.3, rot=(0, 0, 10 * sx),
             pivot=(5 * sx, 20, -15))  # wipers
        step = sk(((15 if sx > 0 else -17), 6, -13), (2, 1, 21), mud=14, base_c="#3a342c", rust=0.5, lines=False)
        for zz in (-10, 3):  # step brackets
            flat(body, ((14 if sx > 0 else -15), 5, zz), (1, 2, 1), "#2a2420")
        for zz in (12, 37):  # tie-down hooks on the bed rails
            flat(body, ((13.2 if sx > 0 else -14.2), 20.4, zz), (1, 1, 1), "#2a2420", inflate=-0.15)
        flat(body, ((15 if sx > 0 else -15.6), 22.5, -9.5), (1, 1, 1), "#2a2622", inflate=-0.2)  # lock knob
    ws_rot, ws_piv = (-30, 0, 0), (0, 20, -15)
    for sx in (-1, 1):
        sk(((13 if sx > 0 else -15), 20, -16), (2, 9, 2), rot=ws_rot, pivot=ws_piv, lines=False)
    gl = body.cube((-13, 20.5, -15), (26, 8, 0), rotation=ws_rot, pivot=ws_piv)
    glass(gl, frame="#1e1c18", seed=11, crack=True)
    gl.front.fill("#b8a070", 0, gl.front.h - 1, None, None)
    for x, y in ((18, 3), (19, 4), (17, 4), (20, 5), (16, 2)):  # the crack spreading from the bullet star
        gl.front.px(x, y, "#d8e4e6")
        gl.back.px(gl.back.w - 1 - x, y, "#d8e4e6")
    sk((-15, 28.2, -17), (30, 1, 2), rot=ws_rot, pivot=ws_piv, lines=False)
    roof = sk((-14, 27, -11), (28, 2, 20), rust=0.4)
    roof.top.border(shade(base, 0.62))
    for x in range(4, 26, 5):
        roof.top.vline(x, shade(base, 0.9), 2, 18)
    for sx in (-1, 1):  # drip rails
        flat(body, ((13.6 if sx > 0 else -14.6), 26.6, -10.5), (1, 1, 19), "#3a3026")
    # doors: the left one in faded sand, the right one a pale blue replacement
    for sx in (-1, 1):
        xo = 13 if sx > 0 else -15
        bc = None if sx > 0 else door_b
        lower = sk((xo, 7, -14), (2, 12, 16), base_c=bc, holes=3 if sx > 0 else 2, seed_off=0 if sx > 0 else 9,
                   rust=0.3 if sx > 0 else 0.18)
        outer = lower.left if sx > 0 else lower.right
        outer.border(shade(bc or base, 0.55))
        emblem(outer, "redfang", outer.w // 2 + (1 if sx > 0 else -1), 5, 4)
        for i in range(outer.w):  # paint drips under the sprayed emblem
            if i % 5 == 2:
                outer.vline(i, "#a8241e", 9, 11)
        flat(body, ((15 if sx > 0 else -15.6), 16, -1.5 if sx > 0 else -1.5), (1, 1, 3), "#2a2622", inflate=-0.2)
        sk((xo, 19, -14), (2, 1, 16), base_c=bc, lines=False, rust=0.2)
        sk((xo, 19, -11), (2, 8, 2), base_c=bc, lines=False, rust=0.2)
        sk((xo, 19, 0), (2, 8, 2), base_c=bc, lines=False, rust=0.2)
        sk((xo, 26, -9), (2, 1, 9), base_c=bc, lines=False, rust=0.2)
        sk((xo, 19, -14.2), (2, 4, 3), base_c=bc, lines=False, rust=0.2)  # the mirror sail
        gl = body.cube(((14 if sx > 0 else -14), 20, -9), (0, 6, 9))
        glass(gl, seed=20 + sx, crack=sx > 0)
        mirror(body, sx, 23, -12.5, arm_len=2)
        # extra-cab quarter with a small window
        sk((xo, 7, 2), (2, 20, 7), holes=1)
        gq = body.cube(((15.02 if sx > 0 else -15.02), 21, 3.5), (0, 4, 4))
        glass(gq, seed=30 + sx)
        for f in gq.faces:
            f.fill("#1a1a18")
            f.fill("#3a4a4c", 1, 1, 3, 3)
        gq.front.px(1, 1, "#a8c0c4")
        mirror_pane(gq)
    back = sk((-15, 13, 8), (30, 14, 2))
    bwin = body.cube((-9, 19, 7.9), (18, 6, 0))
    glass(bwin, seed=40)
    for f in bwin.faces:
        f.fill("#2a2a26", 0, 2, 4, 6)  # cardboard over a broken pane
    bwin.front.fill("#8a6a44", 0, 2, 4, 6)
    mirror_pane(bwin)
    # interior: bench seat, dash, steering wheel, gear lever
    flat(body, (-13, 8, -14), (26, 1, 22), "#2a2620")
    dash = box(body, (-13, 15, -16), (26, 5, 3), "#3a342c", 3, 21)
    d = dash.back
    d.fill("#1a1816", 2, 1, 10, 4)
    for gx in (3, 6, 8):
        d.px(gx, 2, "#d8c890")
    d.fill("#4a4038", 16, 1, 24, 3)
    flat(body, (-12, 20, -14.5), (5, 1, 2), "#6a2a6a", inflate=-0.1)  # a scarf on the dash
    box(body, (-2.5, 8, -14), (5, 3, 14), "#2a2620", 2, 22)  # transmission hump
    flat(body, (0.8, 10, -6), (1, 5, 1), "#141210", inflate=-0.25, rot=(-15, 0, 0), pivot=(1.3, 10, -5.5))
    flat(body, (0.7, 14.6, -6.8), (1, 1, 1), "#c8b890", inflate=-0.05)
    cush = box(body, (-12, 10, -5), (24, 3, 7), seat, 4, 31)
    for x in range(1, cush.top.w - 1, 3):
        cush.top.vline(x, shade(seat, 0.8))
    cush.top.fill("#8a6a3a", 14, 2, 20, 5)  # a blanket thrown over the passenger side
    bk = box(body, (-12, 13, 2), (24, 10, 2), seat, 4, 32, rot=(-10, 0, 0), pivot=(0, 13, 3))
    bk.front.fill("#6a5236", 12, 3, 22, 7)
    bk.front.border(shade(seat, 0.7))
    sw = m.bone("steering_wheel", (7, 19.5, -9), "body", rotation=(-30, 0, 0))
    flat(body, (6.5, 19, -13), (1, 1, 4), "#141210", inflate=0.05, rot=(25, 0, 0), pivot=(7, 19.5, -9))
    for i in range(8):
        flat(sw, (5.9, 21.6, -9.4), (2, 1, 1), "#1a1714", inflate=-0.05, rot=(0, 0, i * 45), pivot=(7, 19.5, -9))
    flat(sw, (6, 18.5, -9.3), (2, 2, 1), "#2a2420", inflate=-0.1)
    flat(sw, (5, 19.1, -9.2), (4, 1, 1), "#1a1714", inflate=-0.3)

    # ------------------------------------------------------------ the bed
    sk((-13, 12, 10), (26, 1, 30), lines=False, rust=0.5, mud=0)  # floor
    for sx in (-1, 1):
        xo = 13 if sx > 0 else -15
        sk((xo, 7, 10), (2, 14, 7), holes=2)  # ahead of the rear wheel
        sk((xo, 14, 17), (2, 7, 14), holes=1 if sx > 0 else 3)  # over it
        sk((xo, 7, 31), (2, 14, 8), holes=1)  # behind it
        flat(body, ((13 if sx > 0 else -15), 21, 10), (2, 1, 29), "#4a3e30", inflate=-0.1)  # top rail
        flat(body, ((14.6 if sx > 0 else -15.6), 13.6, 17.5), (1, 1, 13), "#2a241c")  # arch lip
        box(body, ((9 if sx > 0 else -13), 13, 18), (4, 4, 12), "#6a5a44", 3, 50 + sx)  # wheel hump
        flat(body, ((12.5 if sx > 0 else -14.5), 8, 30.6), (2, 6, 1), "#1c1a17")  # mud flap
        flat(body, ((10 if sx > 0 else -11), 7, 18), (1, 6, 13), "#2a2219")
        tl = flat(body, ((13.2 if sx > 0 else -14.8), 14, 38.6), (2, 5, 2), "#2a2420", inflate=-0.05)
        flat(body, ((13.4 if sx > 0 else -14.6), 16.5, 39.8), (2, 2, 1), "#b8261e" if sx > 0 else "#5a1a14", inflate=-0.1)
        flat(body, ((13.4 if sx > 0 else -14.6), 14.6, 39.8), (2, 1, 1), "#d88a28", inflate=-0.15)
    flat(body, (12.5, 18.5, 20), (1, 2, 2), "#2a2420", inflate=-0.1)  # fuel filler (left side)
    gate = sk((-13, 9, 39), (26, 12, 1), holes=4, rust=0.45)
    gate.back.border(shade(base, 0.55))
    for x in range(3, gate.back.w - 3, 4):
        gate.back.vline(x, shade(base, 0.82), 2, gate.back.h - 2)
    flat(body, (-3, 18.5, 39.6), (6, 1, 1), "#2a2420", inflate=-0.15)  # handle
    for sx in (-1, 1):
        flat(body, (12.5 * sx - 0.5, 21, 38.8), (1, 1, 1), "#3a342c", inflate=-0.1)  # chains
    bump = sk((-14, 7, 40), (28, 2, 1), mud=12, base_c="#4a443c", rust=0.6)
    flat(body, (-1.5, 5, 39.5), (3, 2, 2), "#2a2420")  # hitch
    flat(body, (-0.5, 5.5, 41.2), (1, 1, 1), "#4a443c", inflate=0.1)
    # roll bar behind the cab with two lamps
    for sx in (-1, 1):
        flat(body, (11.5 * sx - 0.5, 13, 11.5), (1, 18, 1), PIPE, inflate=0.15)
        flat(body, (11.5 * sx - 0.5, 21, 11.5), (1, 1, 8), PIPE, inflate=0.12)  # brace to the bed rail
        lamp = box(body, (7 * sx - 1.5, 31, 11), (3, 3, 2), "#1e1c1a", 2, 60 + sx)
        lamp.front.fill("#e0d8b0" if sx > 0 else "#7a7466", 1, 1, 2, 2)
    flat(body, (-12, 30, 11.5), (24, 1, 1), PIPE, inflate=0.15)
    flat(body, (-0.5, 13, 11.5), (1, 17, 1), PIPE, inflate=0.1, rot=(0, 0, 33), pivot=(0, 13, 12))
    # antenna on the left front fender, with a red rag
    flat(body, (12.5, 19, -22), (1, 1, 1), "#1a1814", inflate=0.1)
    flat(body, (12.5, 20, -22), (1, 22, 1), "#101010", inflate=-0.38)
    flat(body, (12.6, 38.5, -21.8), (1, 3, 2), "#a8241e", inflate=-0.3)
    # sandbags against the bulkhead, crates, jerry cans and the spare tyre
    bag = "#9a8a62"
    for i, (x0, y0, z0) in enumerate(((-12, 13, 10.5), (-8, 13, 10.5), (-4, 13, 10.5), (0, 13, 10.5), (4, 13, 10.5),
                                      (8, 13, 10.5), (-10, 16, 10.7), (-6, 16, 10.7), (2, 16, 10.7),
                                      (6, 16, 10.7))):
        sb = box(body, (x0, y0, z0), (4, 3, 3), mix(bag, "#7a6a48", (i % 3) * 0.3), 5, 70 + i, inflate=0.15)
        for f in sb.faces:  # burlap weave
            for yy in range(f.h):
                for xx in range(f.w):
                    if (xx + yy) % 2 == 0:
                        f.px(xx, yy, shade(f.get(xx, yy), 0.9))
        sb.front.vline(0 if i % 2 else 3, "#5a4a30")
    crate = box(body, (4, 13, 32), (8, 5, 6), "#5a6a3a", 4, 81)  # the passenger sits on this ammo crate
    for f in crate.sides:
        f.border("#3a4426")
        f.hline(f.h // 2, "#3a4426")
    crate.top.fill("#4a5a30", 1, 1, 7, 5)
    crate.right.fill("#d8d0a8", 1, 1, 4, 2)
    crate2 = box(body, (4.5, 13, 26), (7, 4, 5), "#7a5a34", 4, 82)  # a wooden box
    for f in crate2.sides:
        for x in range(0, f.w, 2):
            f.vline(x, "#5a3e20")
        f.border("#4a3018")
    for i, z0 in enumerate((19, 22.5)):
        jc = box(body, (8.5, 17, z0), (3, 6, 3), "#6a6a3e" if i else "#8a2a1e", 4, 90 + i)
        for f in (jc.right, jc.left):
            for yy in range(1, f.h - 1):
                xx = int(round((yy - 1) / max(1, f.h - 3) * (f.w - 1)))
                f.px(xx, yy, shade(jc.top.get(0, 0), 0.7))
        flat(body, (9, 23, z0 + 0.5), (1, 1, 2), "#2a2420", inflate=-0.2)
    wheel(body, (-8, 14.5, 34), 5, 3, 1, "#8a7a5a", axis="y", seed=95, rim_r=3, lugs=10, mud=0.4)
    flat(body, (-13, 16.4, 33.5), (10, 1, 1), "#3a2a1a", inflate=-0.3)  # rope over it
    # a belt box and a rag on the floor near the gun
    flat(body, (-5, 13, 21), (3, 2, 4), "#4a5230", inflate=-0.05)
    flat(body, (2, 13, 30), (2, 1, 3), "#6a2a2a", inflate=-0.2)

    # ------------------------------------------------------------ wheels
    for name, (x, z) in (("wheel_fl", (13, -26)), ("wheel_fr", (-13, -26)),
                         ("wheel_rl", (13, 24)), ("wheel_rr", (-13, 24))):
        wb = m.bone(name, (x, 6.3, z), "body")
        wheel(wb, (x, 6.3, z), 6, 4, 1 if x > 0 else -1, "#a89870", seed=len(name) + int(z), rim_r=4, bolts=6,
              mud=0.3)

    # ------------------------------------------------------------ the pintle and the PKM
    flat(body, (-3, 13, 22), (6, 1, 6), "#4a443c", inflate=-0.2)  # welded base plate
    rod(body, "y", (0, 0, 25), 1.2, 13, 24, "#3a342c", painted=True, seed=100)  # sleeve
    for sx in (-1, 1):  # gussets
        flat(body, (sx * 1.5 - 0.5 + sx * 0.5, 13, 24.5), (1, 5, 1), "#3a342c", inflate=0.05, rot=(0, 0, -12 * sx),
             pivot=(sx * 1.2, 13, 25))
        flat(body, (-0.5, 13, 25 + sx * 2 - 0.5 + (0 if sx > 0 else 0)), (1, 5, 1), "#3a342c", inflate=0.05,
             rot=(12 * sx, 0, 0), pivot=(0, 13, 25 + sx * 1.2))
    gy = m.bone("gun_yaw", (0, 13, 25), "body")
    rod(gy, "y", (0, 0, 25), 0.75, 23, 36, "#4a4640", seed=101)
    flat(gy, (-1.5, 23.5, 23.5), (3, 1, 3), "#2a2622", inflate=0.1)  # collar
    flat(gy, (-1.5, 35.5, 24), (3, 1, 2), "#2e2a26")  # yoke
    for sx in (-1, 1):
        flat(gy, (sx * 1.6 - 0.5, 35.5, 24), (1, 3, 2), "#2e2a26")
    flat(gy, (1.6, 33, 24.5), (2, 1, 1), "#2a2622", inflate=-0.2)  # traverse lock handle

    gp = m.bone("gun_pitch", (0, 38, 25), "gun_yaw")
    PK = "#2a2b2d"
    rec = box(gp, (-1, 38, 21), (2, 2, 7), PK, 2, 110)
    for f in (rec.right, rec.left):
        f.hline(1, "#18191a", 1, f.w - 1)
        f.px(1, 0, "#4a4c50")
    flat(gp, (-1, 39.7, 21.5), (2, 1, 5), "#323438", inflate=-0.15)  # top cover
    flat(gp, (-0.5, 40.3, 26.4), (1, 1, 1), "#202124", inflate=-0.1)  # rear sight
    flat(gp, (-1, 37.4, 21), (2, 1, 4), "#202124", inflate=-0.1)  # under the receiver
    rod(gp, "z", (0, 39.2, 0), 0.55, 9, 21, "#1c1d1f", painted=True, seed=111)  # barrel
    rod(gp, "z", (0, 39.2, 0), 0.75, 7.5, 9.5, "#151617")  # flash hider
    flat(gp, (-0.5, 38.1, 12), (1, 1, 9), "#202124", inflate=-0.2)  # gas tube
    flat(gp, (-0.5, 37.9, 11.6), (1, 2, 1), "#202124", inflate=-0.05)  # gas block
    flat(gp, (-0.5, 39.8, 9.8), (1, 2, 1), "#202124", inflate=-0.2)  # front sight
    flat(gp, (-0.5, 39.7, 17), (1, 2, 1), "#202124", inflate=-0.2)  # carry handle post
    flat(gp, (-0.5, 40.9, 15.5), (1, 1, 3), "#5a3a22", inflate=-0.15)  # carry handle
    for sx in (-1, 1):  # bipod, folded back under the barrel
        flat(gp, (sx * 0.5 - 0.5, 37.3, 11.8), (1, 1, 7), "#1a1b1c", inflate=-0.3)
    flat(gp, (-0.5, 35.4, 25), (1, 3, 1), "#4a3020", inflate=0.1, rot=(18, 0, 0), pivot=(0, 37.5, 25.5))  # grip
    flat(gp, (-0.5, 36.6, 23.5), (1, 1, 2), "#18191a", inflate=-0.25)  # trigger guard
    stock = box(gp, (-1, 36.6, 28), (2, 3, 5), "#4a2e1c", 3, 112)  # skeleton stock
    for f in (stock.right, stock.left):
        f.fill("#1a1210", 1, 1, f.w - 1, f.h - 1)  # the hollow
    flat(gp, (-1, 36.3, 32.6), (2, 4, 1), "#1c1d1e", inflate=-0.05)  # butt plate
    flat(gp, (-0.5, 35.8, 28.5), (1, 1, 3), "#4a2e1c", inflate=-0.1)
    box_ = box(gp, (-4, 34.5, 21.5), (3, 4, 5), "#4a4e36", 3, 113)  # 100-round box on the right
    for f in (box_.right, box_.left):
        f.hline(0, "#3a3e28")
        f.fill("#5a5e44", 1, 1, 4, 2)
    flat(gp, (-4, 38.4, 21.5), (3, 1, 5), "#3a3e28", inflate=-0.15)
    for i in range(3):  # the belt into the feedway
        flat(gp, (-2.4 + i * 0.5, 38.2 + i * 0.4, 22.5), (1, 1, 2), BRASS, inflate=-0.2)
    flat(gp, (1, 38.5, 22), (1, 1, 2), "#202124", inflate=-0.15)  # charging handle (left)
    return m


# Model units. seats: the top of the seat cushion where the rider's hips go (0 driver, front left; 1 front passenger;
# 2 the gunner, standing; 3 rear/bed passenger). length/width/height: the body itself (bumper to tail, side to side
# without mirrors, ground to roof); the spare wheel carrier, mirrors, turret and antennas reach beyond (see the report).
SPECS = {
    "humvee": dict(
        seats=[(9.5, 13.0, 3.5), (-9.5, 13.0, 3.5), (0.0, 30.0, 8.0), (-9.5, 13.0, 14.5)],
        wheel_radius=7.3,
        gun_yaw_pivot=(0.0, 30.0, 5.0), gun_pitch_pivot=(0.0, 36.5, -1.5), muzzle=(0.0, 36.5, -23.5),
        exhaust=(-17.5, 5.1, 13.6),
        length=72, width=34, height=30,
        cubes=517),
    "technical": dict(
        seats=[(7.0, 13.0, -1.5), (-7.0, 13.0, -1.5), (0.0, 25.0, 31.0), (8.0, 18.0, 35.0)],
        wheel_radius=6.3,
        gun_yaw_pivot=(0.0, 13.0, 25.0), gun_pitch_pivot=(0.0, 38.0, 25.0), muzzle=(0.0, 39.2, 7.5),
        exhaust=(-9.6, 4.9, 41.8),
        length=82, width=30, height=29,
        cubes=407),
}
