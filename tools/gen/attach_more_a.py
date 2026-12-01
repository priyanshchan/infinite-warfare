"""More attachments (v1.9), part A: four optics (micro red dot, Kobra, PSO-1, 1-8x LPVO), two side-rail modules (PEQ-15,
high-lumen weapon light) and the 40 mm underbarrel grenade launcher. attach.py merges BUILDERS, SIGHT and SIGHT_REAR.

Positions are relative to the gun's mount, in the (f, u, s) frame of kit.py: f forward, u up, s to the gun's left.
Small parts are flat-colour boxes (no texture space); bodies are textured boxes and rods.
"""
from __future__ import annotations

from attach import At, side_dir  # noqa: F401
from kit import BLACK, DARK, POLY, RED, RUBBER, SILVER, TAN, WHITE, mark, ribs, shade

ANOD = "#2d2f34"      # black anodised aluminium (optics, mounts)
SCOPE = "#303237"     # scope tubes
GRY = "#5d636b"       # screw heads, knurled metal
AMBER = "#c79a4c"     # Kobra window coating
BLUE = "#7fd0f5"      # eyepiece glass
GLASS_F = "#4fb0e6"   # objective glass


# =========================================================================== helpers

def hx(color, k=1.0):
    """shade() as a hex string (flat boxes take colour strings)."""
    r, g, b = shade(color, k)[:3]
    return f"#{r:02x}{g:02x}{b:02x}"


def fl(a, df0, df1, du0, du1, ds0, ds1, color, inflate=0.0, roll=0.0, pivot=None):
    """A flat-colour box (no texture space) relative to the mount."""
    m = a.m
    if pivot is not None:
        pivot = (m["f"] + pivot[0], m["u"] + pivot[1]) + ((m["s"] + pivot[2],) if len(pivot) > 2 else (m["s"],))
    return a.g.flat(m["f"] + df0, m["f"] + df1, m["u"] + du0, m["u"] + du1, m["s"] + ds0, m["s"] + ds1, color,
                    inflate=inflate, roll=roll, pivot=pivot, bone=a.bone)


def rod(a, df0, df1, du, ds, r, color, noise=2, facets=None):
    m = a.m
    return a.g.rod(m["f"] + df0, m["f"] + df1, m["u"] + du, m["s"] + ds, r, color, noise, bone=a.bone, facets=facets)


def frod(a, df0, df1, du, ds, r, color, facets=None):
    """A rod of one flat colour (no texture space): for short collars, rings, bores and fins."""
    n = facets or (4 if r >= 2.75 else 3 if r >= 1.75 else 2 if r >= 0.9 else 1)
    size = max(1, round(2 * r))
    return [fl(a, df0, df1, du - size / 2, du + size / 2, ds - size / 2, ds + size / 2, color, inflate=r - size / 2,
               roll=90.0 * i / n, pivot=(0, du, ds)) for i in range(n)]


def _c(c, w):
    """A span of whole width w centred on c (box sizes are whole units, so centre them exactly)."""
    return c - w / 2, c + w / 2


def vcyl(a, df, du0, du1, ds, r, color, flat=False, n=3):
    """A short round post standing up (axis along u): three crossed boxes, an octagon-ish section."""
    full, mid, nar = max(1, round(2 * r)), max(1, round(1.42 * r)), max(1, round(0.82 * r))
    put = (lambda *p: fl(a, *p)) if flat else (lambda *p: a.box(*p, noise=1))
    out = [put(*_c(df, full), du0, du1, *_c(ds, nar), color),
           put(*_c(df, nar), du0, du1, *_c(ds, full), color)]
    if n > 2:
        out.append(put(*_c(df, mid), du0, du1, *_c(ds, mid), color))
    return out


def sdisc(a, df, du, ds0, ds1, r, color, flat=False, n=3):
    """A disc or knob with its axis across the gun (along s): three crossed boxes."""
    full, mid, nar = max(1, round(2 * r)), max(1, round(1.42 * r)), max(1, round(0.82 * r))
    put = (lambda *p: fl(a, *p)) if flat else (lambda *p: a.box(*p, noise=1))
    out = [put(*_c(df, full), *_c(du, nar), ds0, ds1, color),
           put(*_c(df, nar), *_c(du, full), ds0, ds1, color)]
    if n > 2:
        out.append(put(*_c(df, mid), *_c(du, mid), ds0, ds1, color))
    return out


def tlens(a, df0, df1, du0, du1, ds0, ds1, color, tilt, pivot):
    """A lens leaning back by `tilt` degrees (positive: its top toward the eye)."""
    c = a.box(df0, df1, du0, du1, ds0, ds1, color, 0, tilt=tilt, pivot=pivot)
    for face in c.faces:
        face.fill(color)
        for i in range(min(face.h, face.w)):
            face.px(i, i, shade(color, 1.45))
        face.px(0, 0, WHITE)
    return c


def recessed_lens(a, df, cu, r_out, r_in, color, rim, back=False):
    """A lens set back inside the end of a tube: the glass, and four rim walls standing proud of it by 1."""
    k = -1 if back else 1
    f0, f1 = sorted((df, df + k))
    a.lens(f0 if not back else f0, cu - r_in, cu + r_in, -r_in, r_in, color)
    g0, g1 = sorted((df, df + 1.5 * k))
    w = r_out - r_in
    fl(a, g0, g1, cu + r_in, cu + r_in + w, -r_out, r_out, rim)
    fl(a, g0, g1, cu - r_in - w, cu - r_in, -r_out, r_out, rim)
    fl(a, g0, g1, cu - r_in, cu + r_in, r_in, r_in + w, rim)
    fl(a, g0, g1, cu - r_in, cu + r_in, -r_in - w, -r_in, rim)


def sd(a, x0, x1):
    """An s span measured outward from a side mount (toward whichever side the mount faces)."""
    d = side_dir(a)
    return tuple(sorted((x0 * d, x1 * d)))


# =========================================================================== optics

def b_micro_red_dot(a):
    """Trijicon RMR-style micro dot: adapter plate, the low body, the angled hood over a sloped lens."""
    C = "#383b41"
    a.box(-4, 4, 0, 1, -2.5, 2.5, BLACK, 2)  # adapter plate
    for df in (-3, 2.5):
        fl(a, df - 0.5, df + 0.5, 0.5, 1.5, -0.5, 0.5, GRY, inflate=-0.1)  # plate screws
    a.bevel(-3.5, 3.5, 1, 2.5, -2.5, 2.5, C, 0.5)  # body
    a.box(-3.5, -1, 2.5, 3.5, -2.5, 2.5, C)  # rear housing (emitter, battery)
    a.box(-3.5, -1.5, 3, 4, -2.5, 2.5, C, 2, tilt=-14, pivot=(-3.5, 3))  # its sloped top
    for ds in (-2.5, 1.5):  # hood walls, rising toward the front
        a.box(-1.5, 3.5, 2.5, 6, ds, ds + 1, C, 2, inflate=-0.12)
        a.box(-2.5, 2, 5, 6.5, ds, ds + 1, C, 2, inflate=-0.12, tilt=16, pivot=(2, 6))
    a.bevel(1.5, 3.5, 6, 7.5, -2.5, 2.5, C, 0.5)  # hood top over the front of the lens
    a.box(-2, 2, 6.25, 7.25, -2.5, 2.5, C, 2, tilt=16, pivot=(2, 7))  # the arch sloping down to the rear
    fl(a, 3.5, 3.7, 2.5, 7.3, -2.3, 2.3, hx(C, 0.75))  # front face of the hood
    tlens(a, 2, 3, 2.5, 6.25, -1.75, 1.75, "#8cc3cf", 16, (2.5, 2.5))
    fl(a, 1.4, 2.3, 4, 5, -0.5, 0.5, RED, inflate=-0.1)  # the dot
    fl(a, -1.2, -0.2, 2.5, 3.2, -0.5, 0.5, "#5a1515")  # LED emitter at the back of the window
    fl(a, -3.2, -2.2, 3.8, 4.8, -0.5, 0.5, GRY, inflate=-0.15)  # elevation screw on top
    fl(a, -3, -2, 2.5, 3.5, -3, -2.5, GRY, inflate=-0.15)  # windage screw on the right
    for ds0 in (-3, 2.5):  # brightness buttons, both sides
        fl(a, -1, 0.5, 1.2, 2.2, ds0, ds0 + 0.5, "#4f535a")
    fl(a, -3.7, -3.5, 1.5, 3, -1.2, 1.2, "#4f535a")  # rear battery/serial plate


def b_kobra_sight(a):
    """EKP-1S-03 Kobra: the boxy body on its side-clamp bracket, the tall square window with the amber screen,
    the chevron, the brightness knob on the right."""
    C = "#2c2e33"
    a.box(-7, 6, 0, 2, -3, 3, BLACK)  # rail base
    a.box(-6, 5, -1.5, 3, 3, 4.5, BLACK)  # side bracket (left)
    a.box(-6, 5, -1.5, 0, -4, -3, shade(BLACK, 0.8))  # the jaw on the right
    fl(a, -4, 3, 0.5, 1.5, 4.5, 5.2, "#3c3f45")  # clamp lever
    fl(a, -5.5, -4, 0, 2, 4.5, 5.5, "#3c3f45")  # its paddle
    sdisc(a, 3, 1, 4.5, 5.3, 1.0, GRY, flat=True)  # pivot bolt
    body = a.bevel(-8, 6, 2, 6.5, -3.5, 3.5, C, 1)
    for c in body[:2]:
        mark(c, "right", -7, -1, 4, 5, shade(C, 0.7))
    # the window: two walls sloping down to the rear, a thick top and the screen leaning back in it
    for ds in (-3.5, 2.5):
        a.box(1, 6, 6, 12.5, ds, ds + 1, C, 2)
        a.box(-3, 4, 4, 6.5, ds, ds + 1, C, 2, tilt=52, pivot=(-3, 6.5))
    a.bevel(0.5, 6, 11, 13, -3.5, 3.5, C, 0.7)
    a.box(5, 6, 6, 7, -3.5, 3.5, C, 2)  # sill
    fl(a, 6, 6.2, 6, 13, -3.5, 3.5, hx(C, 0.75))  # front of the frame
    tlens(a, 3, 4, 6.5, 11, -2.5, 2.5, AMBER, 12, (3.5, 6.5))
    for rl in (40, -40):  # the chevron (an upturned V)
        o = 0.3 if rl > 0 else -0.3
        fl(a, 2.4, 3.0, 8.3, 9.3, o - 0.2, o + 0.2, RED, inflate=-0.05, roll=rl, pivot=(2.7, 8.8, o))
    # the brightness knob at the right rear, the battery cap at the right front, the switch window at the back
    for c in sdisc(a, -4.5, 4.5, -5.5, -3.5, 2.2, "#3e4147"):
        ribs(c, ("up", "down"), 2, shade("#3e4147", 0.7))
    fl(a, -4.75, -4.25, 5.6, 6.6, -5.6, -5, WHITE)  # index mark
    sdisc(a, -4.5, 4.5, -5.9, -5.5, 1.2, GRY, flat=True)  # knob centre
    sdisc(a, 3, 4.2, -5, -3.5, 1.4, shade(C, 1.1))  # battery cap
    fl(a, 2.6, 3.4, 3.5, 4.9, -5.2, -5, GRY)
    fl(a, -8.2, -8, 3, 6, -2, 2, "#45484e")  # rear plate
    fl(a, -8.3, -8.1, 4, 5, -1, 0, "#1d5a26")  # the green switch window


def b_pso_4x(a):
    """PSO-1 4x24: the long thin tube on its side bracket, elevation and windage drums, the reticle-lamp battery
    cap, the long rubber eyecup and the objective sunshade."""
    C = "#2a2c30"
    cu = 8.5
    # side bracket: rail base, the plate up the left side, the clamp lever and knob
    a.box(-8, 10, 0, 2, -3, 3, BLACK)
    a.box(-8, 10, -1.5, 3, 3, 4.5, C)
    a.box(-6, 8, 2, cu - 1, 1.5, 4, C)  # the web up to the tube
    fl(a, -7, 7, 0, 1, 4.5, 5.5, "#3f4248")  # the long clamp lever
    sdisc(a, 7.5, 1.5, 4.5, 6, 1.5, GRY, flat=True, n=2)  # clamp knob
    for df in (-5, 5):  # the two saddles round the tube
        a.box(df - 1.5, df + 1.5, 2, cu, -2.5, 2.5, C, 2)
        frod(a, df - 1.5, df + 1.5, cu, 0, 2.6, C, facets=2)
        fl(a, df - 0.5, df + 0.5, cu - 1, cu, 3.9, 4.4, GRY)
    # eyepiece end
    for c in rod(a, -24, -15, cu, 0, 2.7, RUBBER, facets=2):
        ribs(c, ("right", "left"), 3, shade(RUBBER, 1.5))
    rod(a, -15, -8, cu, 0, 2.4, C, facets=2)
    a.lens(-25, cu - 1.5, cu + 1.5, -1.5, 1.5, BLUE)
    # tube, turret housing and drums
    rod(a, -8, 13, cu, 0, 2.0, C, facets=2)
    a.bevel(-4, 6, cu - 2.6, cu + 2.6, -2.6, 2.6, C, 1)
    vcyl(a, 2, cu + 2.6, cu + 4.5, 0, 2.0, C)  # elevation drum
    vcyl(a, 2, cu + 4.5, cu + 5.2, 0, 1.4, GRY, flat=True, n=2)
    fl(a, 0, 4, cu + 4.4, cu + 4.6, -0.25, 0.25, WHITE)
    sdisc(a, 2, cu, 2.6, 4.5, 2.0, C)  # windage drum (left)
    sdisc(a, 2, cu, 4.5, 5.2, 1.4, GRY, flat=True, n=2)
    vcyl(a, -2.5, cu + 2.6, cu + 4.2, 1.0, 1.2, C, n=2)  # reticle-lamp battery housing
    vcyl(a, -2.5, cu + 4.2, cu + 5.0, 1.0, 1.4, GRY, flat=True, n=2)  # its knurled cap
    fl(a, -3.5, -1.5, cu + 0.5, cu + 1.5, 2.5, 3.2, "#3f4248")  # lamp switch
    # objective end
    frod(a, 13, 15, cu, 0, 2.35, C, facets=2)
    rod(a, 15, 20, cu, 0, 2.6, C, facets=2)
    rod(a, 20, 26, cu, 0, 2.8, C, facets=3)  # sunshade
    recessed_lens(a, 26, cu, 2.7, 1.9, GLASS_F, hx(C, 0.8))


def b_lpvo_8x(a):
    """1-8x LPVO in a one-piece cantilever mount: 30 mm tube, short objective, capped turrets, the magnification
    ring with its throw lever."""
    C = "#2b2d31"
    M = "#34373c"
    cu = 7.5
    # one-piece cantilever mount: base on the rail, the web, two rings, the forward overhang
    a.bevel(-9, 3, 0, 2, -3, 3, M, 0.7)
    for df in (-6, 0):
        fl(a, df - 1, df + 1, 0.5, 1.5, 3, 4, GRY)  # cross-bolt nuts
    a.box(-8, 2, 2, cu - 1.5, -1.5, 1.5, M)  # web
    a.box(2, 11, cu - 3.5, cu - 1.5, -1.5, 1.5, M, 2, tilt=12, pivot=(2, cu - 3.5))  # cantilever arm
    for df in (-6, 9):
        frod(a, df - 1.5, df + 1.5, cu, 0, 2.85, M, facets=2)
        fl(a, df - 1.5, df + 1.5, cu + 2.5, cu + 3.1, -1.8, 1.8, hx(M, 1.1))  # ring cap
        fl(a, df - 0.5, df + 0.5, cu + 2.6, cu + 3.3, -1.8, 1.8, GRY)  # its screws
    # tube
    rod(a, -11, 10, cu, 0, 2.15, C, facets=2)
    a.box(-2, 4, cu - 2.5, cu + 2.5, -2.5, 2.5, C)  # turret saddle
    vcyl(a, 1, cu + 2.5, cu + 4.7, 0, 1.8, C)  # elevation (capped)
    vcyl(a, 1, cu + 4.7, cu + 5.1, 0, 1.4, hx(C, 1.2), flat=True, n=2)
    sdisc(a, 1, cu, -4.7, -2.5, 1.8, C)  # windage on the right
    sdisc(a, 1, cu, -5.1, -4.7, 1.4, hx(C, 1.2), flat=True, n=2)
    sdisc(a, 1, cu, 2.5, 4.3, 1.6, C, n=2)  # illumination dial on the left
    fl(a, 0.6, 1.4, cu + 1.2, cu + 1.6, 4.0, 4.4, RED)
    # objective
    frod(a, 10, 12, cu, 0, 2.6, C, facets=2)
    rod(a, 12, 17, cu, 0, 3.0, C, facets=3)
    recessed_lens(a, 17, cu, 2.9, 2.1, GLASS_F, hx(C, 0.8))
    # eyepiece: the magnification ring with its throw lever, the eyepiece bell
    frod(a, -12, -11, cu, 0, 2.4, C, facets=2)
    for c in rod(a, -16, -12, cu, 0, 2.75, C, facets=3):
        ribs(c, ("right", "left"), 2, shade(C, 0.6))
    a.box(-15.5, -13.5, cu - 0.75, cu + 0.75, -5.6, -2.5, shade(C, 1.15), 2)  # throw lever (right)
    fl(a, -15.8, -13.2, cu - 1, cu + 1, -6.4, -5.6, hx(C, 1.15))
    fl(a, -14, -13.5, cu + 2.5, cu + 2.9, -0.25, 0.25, WHITE)  # power index
    rod(a, -23, -16, cu, 0, 3.0, C, facets=3)
    frod(a, -24, -23, cu, 0, 2.8, RUBBER, facets=3)
    a.lens(-25, cu - 2, cu + 2, -2, 2, BLUE)


# =========================================================================== side rail

def b_peq15(a):
    """AN/PEQ-15 style aiming laser / IR illuminator: the tan box on its rail grabber, the illuminator lens and the
    laser aperture at the front, the big activation switch and the mode knob at the rear."""
    d = side_dir(a)
    T = TAN
    o = lambda x0, x1: sd(a, x0, x1)
    a.box(-5, 5, -3, 3, *o(0, 1.5), BLACK)  # rail grabber
    fl(a, -1, 1, -4.5, -3, *o(0.2, 1.4), GRY)  # its thumbscrew
    sdisc(a, 0, -5, *o(0, 1.6), 1.0, "#4d5158", flat=True)
    body = a.bevel(-7.5, 7.5, -4.5, 4.5, *o(1.5, 6.5), T, 1)
    for c in body[:2]:
        side = "left" if d > 0 else "right"
        mark(c, side, -6, 6, -3.5, 3.5, shade(T, 0.9))
    fl(a, -2, 4, -3.5, -1, *o(6.5, 6.7), hx(T, 0.7))  # label plate
    for df in (2, 4.5):  # windage / elevation adjusters
        sdisc(a, df, 2.5, *o(6.5, 7.0), 0.8, "#6b6d6a", flat=True)
    # front: the IR illuminator with its focus bezel, the aiming laser aperture
    sc = 4 * d
    rod(a, 7.5, 9, -1.5, sc, 2.1, shade(T, 0.85))
    fl(a, 9, 9.3, -3, 0, sc - 1.5, sc + 1.5, "#3a2f33")
    fl(a, 9.1, 9.4, -2.3, -1.5, sc - 0.9, sc - 0.1, "#8e8a90")  # glint on the frosted glass
    fl(a, 7.5, 8.5, 1.5, 4, *o(2.5, 5.5), hx(T, 0.8))  # laser aperture block
    fl(a, 8.5, 8.8, 2, 3.5, *o(3, 4.5), "#e02020")
    fl(a, 8.5, 8.8, 2, 3.5, *o(4.6, 5.2), "#1c1c1f")  # the IR laser beside it
    # rear: activation switch, mode knob, battery cap
    fl(a, -8.5, -7.5, 0.5, 3.5, *o(2.5, 5.5), "#3d3a35")  # pressure switch
    fl(a, -8.8, -8.5, 1, 3, *o(3, 5), "#55524b")
    sdisc(a, -4.5, 2, *o(6.5, 7.6), 1.6, shade(T, 0.75))  # mode selector
    fl(a, -4.75, -4.25, 2.2, 3.6, *o(7.6, 7.8), BLACK)
    frod(a, -9, -7.5, -2.5, 4 * d, 1.5, hx(T, 0.8))  # battery cap
    fl(a, -9.2, -9, -3.2, -1.8, *o(3.6, 4.4), hx(T, 0.6))


def _light(a, f0, f1, cu, cs, head_len=5):
    """A high-lumen weapon light along f from f0 (tail) to f1 (bezel) centred on (cu, cs)."""
    C = "#34373d"
    frod(a, f0 - 1, f0, cu, cs, 1.25, RUBBER)  # tail-cap push switch
    frod(a, f0, f0 + 2, cu, cs, 2.15, hx(C, 0.85))  # tail cap
    b0 = f1 - head_len - 1
    for c in rod(a, f0 + 2, b0, cu, cs, 1.95, C, facets=2):  # body, knurled
        mark(c, "up", f0 + 4, f0 + 7, c.ext[2], c.ext[3], shade(C, 0.75))
    frod(a, b0, b0 + 1, cu, cs, 2.4, C)  # flare to the head
    rod(a, b0 + 1, f1 - 1, cu, cs, 2.65, C, facets=3)  # head core
    for i in range(int(head_len // 1.5)):  # cooling fins
        f = b0 + 1.5 + i * 1.5
        if f + 0.8 <= f1 - 1:
            frod(a, f, f + 0.8, cu, cs, 2.9, hx(C, 1.15), facets=3)
    frod(a, f1 - 1, f1, cu, cs, 3.05, C)  # bezel
    a.lens(f1, cu - 2, cu + 2, cs - 2, cs + 2, "#f6f1d8")
    fl(a, f1 + 0.6, f1 + 1.0, cu - 0.75, cu + 0.75, cs - 0.75, cs + 0.75, "#fffbe6")  # the LED


def b_weapon_light_hl(a):
    """SureFire-style high-lumen light: round body, finned head, tail-cap switch, offset rail mount; centred
    under the rail on pistols."""
    if abs(a.m["s"]) < 0.5:  # pistol: under the dust-cover rail
        a.box(-4, 4, -2.5, 0.5, -2.5, 2.5, "#2a2c31")  # body clamp
        fl(a, -1, 1, -0.5, 0.5, -3, -2.5, GRY)  # the clamp bar's screw
        fl(a, -1, 1, -0.5, 0.5, 2.5, 3, GRY)
        _light(a, -5, 8, -4.5, 0, head_len=4)
        for ds in (-3.5, 2.5):  # ambidextrous paddle switches at the back
            fl(a, -6.5, -3.5, -5.5, -3, ds, ds + 1, RUBBER)
        return
    o = lambda x0, x1: sd(a, x0, x1)
    d = side_dir(a)
    a.box(-3, 3, -2.5, 2.5, *o(0, 1.5), BLACK)  # rail clamp
    fl(a, -1, 1, -3.5, -2.5, *o(0.3, 1.3), GRY)  # its cross bolt nut
    a.box(-2, 4, -2.5, 1, *o(1.5, 3), BLACK, tilt=-10, pivot=(1, 0))  # offset arm, down and out
    a.box(-4, 5, -4.5, -2, *o(2.5, 6.5), BLACK)  # the ring round the body
    _light(a, -9, 12, -2.5, 4.6 * d)
    fl(a, -11, -9.5, -3.1, -1.9, *o(6.3, 7.5), RUBBER)  # remote-switch boot on the tail


# =========================================================================== underbarrel launcher

def b_ugl_40mm(a):
    """M203-style 40 mm launcher: the rail clamp along the handguard, the breech housing, the aluminium barrel
    (open 40 mm bore), front clamp, trigger and guard, barrel latch and the leaf sight on the right."""
    g = a.g
    m = a.m
    AL = "#40444b"   # anodised aluminium barrel
    RC = "#33363c"   # receiver
    L = max(m.get("length", 12), 10)
    rear = -max(L / 2, 6) - 6
    mz = g.mounts.get("muzzle")
    front = rear + 54
    if mz is not None:
        front = min(front, mz["f"] - m["f"] - 3)
    R, RB = 3.6, 2.7  # barrel and bore radius
    cu = -0.6 - R  # barrel axis below the rail
    # the rail clamp running along the handguard, and its cross bolts
    rail = [a.box(rear, front - 10, -2, 0.5, -3, 3, RC, 2)]
    for c in rail:
        for f in range(int(rear) + 3, int(front - 12), 5):
            mark(c, "left", f, f + 1, -1.5, -0.5, DARK)
            mark(c, "right", f, f + 1, -1.5, -0.5, DARK)
    for df in (rear + 3, rear + 12):
        fl(a, df - 1, df + 1, -1.5, -0.5, 3, 3.6, GRY)
        fl(a, df - 0.7, df + 0.7, -1.4, -0.6, -3.5, -3, GRY)
    # breech housing (receiver)
    u0, u1 = cu - 4.8, -1.5
    rx = [a.box(rear, rear + 16, u0 + 1, u1, -3.8, 3.8, RC, 2)]
    fl(a, rear, rear + 16, u0, u0 + 1, -2.8, 2.8, hx(RC, 0.8))  # its underside, chamfered
    for k in (-1, 1):
        fl(a, rear, rear + 16, u0 + 0.5, u0 + 1.5, k * 3.3 - 0.5, k * 3.3 + 0.5, hx(RC, 0.8), inflate=0.2,
           roll=45, pivot=(0, u0 + 1, k * 3.3))
    for c in rx:
        mark(c, "left", rear + 2, rear + 14, cu - 1, cu - 0.5, shade(RC, 0.7))
        mark(c, "right", rear + 2, rear + 14, cu - 1, cu - 0.5, shade(RC, 0.7))
    fl(a, rear - 0.3, rear, cu - 3.5, -2, -2.8, 2.8, hx(RC, 0.75))  # rear face of the breech
    fl(a, rear + 4, rear + 6, cu - 1.5, cu + 1.5, 3.8, 4.4, "#4b4f56")  # barrel latch (left)
    fl(a, rear + 4.5, rear + 5.5, cu - 1, cu + 1, 4.4, 4.8, GRY)
    # barrel: the tube, grip rings, the front clamp and the open muzzle
    bar = rod(a, rear + 15, front - 2, cu, 0, R, AL, facets=2)
    for c in bar:
        for f in range(int(rear) + 20, int(front - 6), 3):
            mark(c, "up", f, f + 1, c.ext[4], c.ext[5], shade(AL, 0.72))
            mark(c, "down", f, f + 1, c.ext[4], c.ext[5], shade(AL, 0.72))
    frod(a, rear + 15, rear + 17, cu, 0, R + 0.35, RC, facets=2)  # barrel collar at the breech
    fc = front - 12  # front clamp / barrel guide
    frod(a, fc, fc + 3, cu, 0, R + 0.4, RC, facets=2)
    a.box(fc, fc + 3, -1.5, 0.5, -2.5, 2.5, RC)
    fl(a, fc + 1, fc + 2, cu + 1, cu + 2, R + 0.2, R + 0.8, GRY)
    for k in range(8):  # muzzle ring: the bore is open
        fl(a, front - 2.5, front, cu + RB, cu + R, -1.5, 1.5, hx(AL, 1.05), roll=45 * k, pivot=(0, cu, 0))
    frod(a, front - 6, front - 2.5, cu, 0, RB + 0.1, "#141517", facets=2)  # the dark bore
    # trigger, guard and safety under the breech
    tb = cu - 4.8
    fl(a, rear, rear + 10, tb - 7, tb - 6, -1.25, 1.25, RC)  # guard bottom
    fl(a, rear + 9, rear + 10, tb - 7, tb, -1.25, 1.25, RC)  # guard front
    fl(a, rear, rear + 1, tb - 7, tb, -1.25, 1.25, RC)  # guard rear
    a.box(rear + 4, rear + 5, tb - 5, tb, -0.5, 0.5, SILVER, 1, tilt=-12, pivot=(rear + 4.5, tb))  # trigger
    fl(a, rear + 7, rear + 8, tb - 2, tb, -0.5, 0.5, "#4b4f56")  # safety tab ahead of the trigger
    # leaf sight on the right of the handguard, standing up from the clamp
    sm = g.mounts.get("side")
    hw = 4.5 if sm is None else max(4.5, abs(sm["s"]))
    lf = rear + 8
    fl(a, lf - 2, lf + 2, -1.5, -0.5, -hw - 1.5, -3, RC)  # bracket
    fl(a, lf - 2, lf + 2, -1.5, 3, -hw - 1.5, -hw - 0.5, RC)  # base plate
    fl(a, lf - 0.5, lf + 0.5, 2, 3, -hw - 2.2, -hw - 0.3, GRY)  # hinge
    lo, hi = -hw - 1.6, -hw - 0.6
    fl(a, lf - 2, lf - 1.2, 2.5, 12, lo, hi, "#2b2d31")  # leaf frame: two sides, the top, rungs
    fl(a, lf + 1.2, lf + 2, 2.5, 12, lo, hi, "#2b2d31")
    fl(a, lf - 2, lf + 2, 11.2, 12, lo, hi, "#2b2d31")
    fl(a, lf - 2, lf + 2, 2.5, 3.3, lo, hi, "#2b2d31")
    for u in (5, 7.5, 10):
        fl(a, lf - 1.2, lf + 1.2, u, u + 0.4, lo + 0.2, hi - 0.2, "#2b2d31")
        fl(a, lf + 1.2, lf + 1.8, u, u + 0.4, lo - 0.1, lo + 0.1, WHITE)  # range marks


BUILDERS = {
    "micro_red_dot": b_micro_red_dot,
    "kobra_sight": b_kobra_sight,
    "pso_4x": b_pso_4x,
    "lpvo_8x": b_lpvo_8x,
    "peq15": b_peq15,
    "weapon_light_hl": b_weapon_light_hl,
    "ugl_40mm": b_ugl_40mm,
}

# sight line: height above the mount, and how far behind the mount the eye looks in (the rear lens)
SIGHT = {"micro_red_dot": 4.75, "kobra_sight": 8.75, "pso_4x": 8.5, "lpvo_8x": 7.5}
SIGHT_REAR = {"micro_red_dot": -4.0, "kobra_sight": -8.5, "pso_4x": -25.0, "lpvo_8x": -25.0}
