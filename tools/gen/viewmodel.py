"""The first-person viewmodel: the arms that hold each gun, and the poses and motion of the gun in view.

The game does not draw the player's arm in first person while an item is held, so every gun model carries a pair
of gloved hands and sleeved forearms (bones hand_r on the grip and hand_l on the handguard, hidden in third person).

Between the hold transform (bone `item`) and the gun the model has two view bones:
    ads    the aim-down-sights pose (the gun slides to the middle with the sight on the crosshair, worked out for
           the factory sights and for every optic the gun takes) and the sprint pose (lowered and canted); the
           stance controller blends between hip, aim and sprint
    sway   breathing, walk bob and the draw
Actions (fire, reloads, inspect...) animate `gun`, the hands and the moving parts (gunanims.py).

All positions are worked out in the preview rig (viewer.py), which is also how the hold transforms were found.
"""
from __future__ import annotations

import math

import numpy as np

import attach
from holds import compute, euler, solve
from kit import FP_SCALE, GRIP, SKELETON, shade
from viewer import FIRST_PERSON_ARM, PLAYER, rot_matrix, transform

GLOVE = "#2a2b2e"
GLOVE_D = "#1d1e20"
SLEEVE = "#4e5638"
SLEEVE_D = "#3a4029"
CUFF = "#2f3324"

# Where the support hand holds each gun (f, u, s in gun units): under the handguard, the front grip of a launcher,
# around the shooting hand on a pistol. Guns not listed hold the handguard at their underbarrel mount.
SUPPORT = {
    "glock17": (3, -4, 3), "m1911": (3, -4, 3), "deagle": (3, -4, 3),
    "mp5": (30, 7, 0), "ump45": (26, 3, 0), "p90": (16, 6, 0),
    "m4a1": (40, 8, 0), "ak47": (46, 6, 0), "scar_h": (40, 6, 0),
    "m249": (44, 10, 0), "pkm": (44, 8, 0), "rem870": (40, 4, 0),
    "awm": (32, 4, 0), "svd": (44, 7, 0), "barrett": (44, 4, 0),
    "carl_gustaf": (9, 2, 0), "rpg7": (17, 4, 0),
    "ak74": (46, 6, 0), "hk416": (40, 6, 0), "vector": (38, 7, 0), "m24": (34, 6, 0), "saiga12": (46, 6, 0), "m110": (48, 5, 0), "fal": (46, 7, 0), "bizon": (32, -6, 0), "m32": (37, 10, 0),
}
SCOPED = {"awm", "svd", "carl_gustaf", "rpg7", "m24"}
# Sight lines measured on the models where the general rule misses (the M32's reflex sight window).
IRON_SIGHT = {"m32": (-4, 37.3, 0)}  # guns whose factory sight is a scope in def_optic

EYE = np.array([0.0, 24.0, 0.0])  # the camera in the preview rig
EYE_RELIEF = 5.0                  # pixels from the eye to the rear of the sight while aiming


# ------------------------------------------------------------------ transforms

def _bones(g):
    bones = {name: (parent, pivot, None) for name, (parent, pivot, _c) in PLAYER.items()}
    for b in g.model.bones:
        if b.name not in bones:
            bones[b.name] = (b.parent, b.pivot, b.rotation)
    return bones


def hip_anim(g):
    _third, first = compute()[g.hold]
    anim = dict(FIRST_PERSON_ARM)
    anim["item"] = (first[0], first[1], FP_SCALE)
    return anim


def to_view(g, pts, anim=None):
    """Preview-rig points of gun-frame points (f, u, s) under the hip hold (or another pose)."""
    model_pts = np.array([[GRIP[0] + s, GRIP[1] + f, GRIP[2] - u] for f, u, s in pts], float)
    return transform(model_pts, "gun", _bones(g), anim or hip_anim(g))


def from_view(g, pts):
    """Gun-frame points (f, u, s) of preview-rig points under the hip hold."""
    o = to_view(g, [(0, 0, 0)])[0]
    basis = to_view(g, [(1, 0, 0), (0, 1, 0), (0, 0, 1)]) - o  # rows: images of f, u, s
    m = basis.T
    return [tuple(np.linalg.solve(m, np.array(p, float) - o)) for p in pts]


# ------------------------------------------------------------------ arms

def _aim_rotation(d):
    """(pitch, yaw) for nested bones (yaw outside, pitch inside) that turn the -f direction to unit vector d, given
    in model axes (x = s, y = f, z = -u)."""
    base = np.array([0.0, -1.0, 0.0])
    best, err = (0.0, 0.0), 9.0
    for step, span in ((4.0, 180), (0.5, 6), (0.05, 0.6)):
        p0, y0 = best
        for p in np.arange(p0 - span, p0 + span + 1e-9, step):
            for y in np.arange(y0 - span, y0 + span + 1e-9, step):
                v = rot_matrix(0, 0, y) @ (rot_matrix(p, 0, 0) @ base)
                e = np.linalg.norm(v - d)
                if e < err:
                    best, err = (float(p), float(y)), e
    return best


def _arm(g, side, hand, elbow_view, glove_box, finger=None, parent="sway"):
    """A gloved hand at `hand` (gun frame) and a sleeved forearm running towards `elbow_view` (preview rig).

    The hand hangs from the steady viewmodel (`sway`), not from the gun: the forearm keeps its angle whatever the gun
    does, and the animations move the hand (gunanims.follow_gun) to wherever its grip or handguard has gone. Only
    the glove (bone glove_<side>) turns with the gun."""
    hf, hu, hs = hand
    root = g.part(f"hand_{side}", hf, hu, hs, parent=parent)
    glove_bone = g.part(f"glove_{side}", hf, hu, hs, parent=root.name)
    elbow = np.array(from_view(g, [elbow_view])[0])
    d = elbow - np.array(hand, float)
    length = float(np.linalg.norm(d))
    d_model = np.array([d[2], d[0], -d[1]]) / max(1e-6, length)
    pitch, yaw = _aim_rotation(d_model)
    # nested bones: yaw about the up axis, then pitch, so the order of rotations is the game's
    yb = g.model.bone(f"arm_{side}_yaw", g.at(hf, hu, hs), f"hand_{side}", rotation=(0, 0, round(yaw, 2)))
    pb = g.model.bone(f"arm_{side}", g.at(hf, hu, hs), yb.name, rotation=(round(pitch, 2), 0, 0))
    g.bones[yb.name] = yb
    g.bones[pb.name] = pb
    w = 7.0
    # forearm: the sleeve runs back from the wrist; a cuff at the glove
    g.box(hf - length, hf - 4, hu - w / 2, hu + w / 2, hs - w / 2, hs + w / 2, SLEEVE, 4, bone=pb.name)
    g.box(hf - length + 4, hf - 10, hu - w / 2 - 0.5, hu - w / 2 + 1, hs - w / 2 - 0.5, hs + w / 2 + 0.5, SLEEVE_D, 3, bone=pb.name)
    g.box(hf - 6, hf - 3, hu - w / 2 - 0.5, hu + w / 2 + 0.5, hs - w / 2 - 0.5, hs + w / 2 + 0.5, CUFF, 2, bone=pb.name)
    # the glove (in its own bone, which the animations turn with the gun)
    f0, f1, u0, u1, s0, s1 = glove_box
    c = g.box(f0, f1, u0, u1, s0, s1, GLOVE, 3, bone=glove_bone.name)
    for side_name in ("right", "left"):
        face = getattr(c, side_name)
        for y in range(1, face.h, 3):
            face.hline(y, GLOVE_D)  # knuckle seams
    if finger:
        g.box(*finger, GLOVE, 2, bone=glove_bone.name)
    return root


def add_hands(g):
    """The two first-person arms of gun g."""
    kind = g.hold
    # the shooting hand wraps the grip (the origin); its forearm runs down and back to the lower right of the view
    grip = (-1.0, -3.0, 0.0)
    _arm(g, "r", grip, (13.0, 2.0, 2.0), (-5, 3, -9, 2, -4.5, 4.5), finger=(1, 5, 0, 1.5, -4.5, -3))
    # the support hand under the handguard (or round the grip on a pistol); forearm to the lower left
    sf, su, ss = SUPPORT.get(g.key) or (g.mounts.get("underbarrel", {"f": 30}).get("f", 30), 6, 0)
    if kind == "pistol":
        _arm(g, "l", (sf, su, ss + 1), (-2.0, 1.0, 4.0), (sf - 5, sf + 3, su - 8, su + 2, ss - 1, ss + 5.5))
    else:
        _arm(g, "l", (sf, su - 2, ss), (-11.0, 3.0, 6.0), (sf - 5, sf + 5, su - 6, su + 1, ss - 5, ss + 5))
        # (on the 870 the hand rides the pump: follow_gun adds the pump's travel)
    g.hands = True
    return g


# ------------------------------------------------------------------ sights and poses

def iron_sight(g):
    """The rear of the gun's own sight line (f, u, s): the back of the rear sight (or the eyepiece of a factory
    scope), at the height of the front sight's top."""
    if g.key in IRON_SIGHT:
        return IRON_SIGHT[g.key]
    sight = [c for b in g.model.bones if b.name.startswith("def_optic") for c in b.cubes if getattr(c, "ext", None)]
    if g.key in SCOPED and sight:
        rear = min(c.ext[0] for c in sight)
        back = [c for c in sight if c.ext[0] <= rear + 2.5]  # the eyepiece's cubes
        u = sum((c.ext[2] + c.ext[3]) / 2 for c in back) / len(back)
        s_ = sum((c.ext[4] + c.ext[5]) / 2 for c in back) / len(back)
        return (rear, u, s_)
    if not sight:  # sights on the slide or frame (pistols): the topmost parts
        sight = [c for b in g.model.bones if b.name in ("frame", "slide") for c in b.cubes if getattr(c, "ext", None)]
        top = max(c.ext[3] for c in sight)
        sight = [c for c in sight if c.ext[3] >= top - 2.5]
    top = max(c.ext[3] for c in sight)
    rear = min(c.ext[0] for c in sight)
    return (rear, top - 0.8, 0.0)


def optic_sight(g, att_id):
    """Where the eye looks through an optic fitted to gun g."""
    m = g.mounts["optic"]
    du = attach.SIGHT.get(att_id, 8.0)
    return (m["f"] + attach.SIGHT_REAR.get(att_id, -6.0), m["u"] + du, m["s"])


def ads_delta(g, sight):
    """Rotation and position for bone `ads` (relative to the hip hold) that puts the sight point straight ahead of
    the eye with the gun level and pointing at the crosshair."""
    _third, first = compute()[g.hold]
    f_s, u_s, s_s = sight
    grip_at = (EYE[0] - FP_SCALE * s_s, EYE[1] - FP_SCALE * u_s, EYE_RELIEF - FP_SCALE * f_s)
    rot_a, pos_a = solve(dict(FIRST_PERSON_ARM), (0.0, 0.0, 1.0), (0.0, 1.0, 0.0), grip_at=grip_at)
    ri, ra = rot_matrix(*first[0]), rot_matrix(*rot_a)
    rv = ri.T @ ra
    tv = ri.T @ (np.array(pos_a) - np.array(first[1])) / FP_SCALE
    return euler(rv), tuple(round(float(v), 3) for v in tv)


def sprint_delta(g):
    """The sprint pose: lowered, turned in and canted (relative to the hip hold)."""
    if g.hold == "pistol":
        return (35.0, 0.0, -15.0), (0.0, -6.0, 10.0)
    return (22.0, -30.0, 28.0), (-6.0, -4.0, 14.0)


def _choose(prop, values, default):
    """Molang: values[i] when the property equals i (1-based), else default."""
    expr = f"{default}"
    for i, v in sorted(values.items(), reverse=True):
        expr = f"({prop} == {i} ? {v} : {expr})"
    return expr


def calibration(g, sight):
    """How the ads bone must move to shift the gun on screen: columns for one pixel right, up and forward of the eye."""
    global EYE_RELIEF
    base = np.array(ads_delta(g, sight)[1])
    saved = EYE.copy()
    cols = []
    for axis in range(2):  # right and up: move the eye the sight is brought to
        EYE[:] = saved
        EYE[axis] += 1.0
        cols.append(np.array(ads_delta(g, sight)[1]) - base)
    EYE[:] = saved
    relief = EYE_RELIEF
    EYE_RELIEF = relief + 1.0  # forward: hold the sight further from the eye
    cols.append(np.array(ads_delta(g, sight)[1]) - base)
    EYE_RELIEF = relief
    return np.array(cols).T


def stance_animations(ns, key, g):
    """{name: animation} for the hip/aim/sprint poses of gun `key`, and the bob, and the stance controller."""
    optics = [a for a in getattr(g, "attachments", []) if attach.CATALOGUE[a][1] == "optic"]
    index = {a: i + 1 for i, a in enumerate(attach.slot_items("optic"))}
    base_rot, base_pos = ads_delta(g, iron_sight(g))
    per = {index[a]: ads_delta(g, optic_sight(g, a)) for a in optics}
    prop = f"q.property('{ns}:a_optic')"
    rot = [_choose(prop, {i: r[k] for i, (r, _p) in per.items()}, base_rot[k]) for k in range(3)]
    pos = [_choose(prop, {i: p[k] for i, (_r, p) in per.items()}, base_pos[k]) for k in range(3)]
    # the player's own sight alignment (Field Radio): quarter pixels right, up and forward on screen
    cal = calibration(g, iron_sight(g)) * 0.25
    terms = [" + ".join(f"{cal[k][j]:.4f} * q.property('{ns}:cal_{ax}')" for j, ax in enumerate("xyz")) for k in range(3)]
    pos = [f"{pos[k]} + {terms[k]}" for k in range(3)]
    srot, spos = sprint_delta(g)
    anims = {
        f"animation.{ns}.vm.{key}.ads": {"loop": True, "bones": {"ads": {"rotation": rot, "position": pos}}},
        f"animation.{ns}.vm.{key}.sprint": {"loop": True, "bones": {"ads": {"rotation": list(srot), "position": list(spos)},
                                                                  "sway": {"rotation": ["math.sin(q.life_time * 720.0) * 3.0", 0, "math.cos(q.life_time * 360.0) * 3.0"]}}},
    }
    return anims


def shared_animations(ns):
    """Bob and breathing (all guns), the stance controller and the hide-hands animation for third person."""
    calm = f"(q.property('{ns}:ads') == 1 ? 0.25 : 1.0)"
    speed = "math.clamp(q.modified_move_speed, 0.0, 1.0)"
    walk = "q.modified_distance_moved * 20.0"
    anims = {
        f"animation.{ns}.vm.bob": {"loop": True, "bones": {"sway": {
            "rotation": [f"(math.sin(q.life_time * 80.0) * 0.6 + math.cos({walk}) * 1.2 * {speed}) * {calm}",
                         0, f"math.sin({walk} * 0.5) * 1.5 * {speed} * {calm}"],
            "position": [f"math.sin({walk} * 0.5) * 2.5 * {speed} * {calm}", 0,
                         f"(math.sin(q.life_time * 80.0) * 0.4 - math.abs(math.cos({walk} * 0.5)) * 2.0 * {speed}) * {calm}"],
        }}},
        f"animation.{ns}.vm.hide_hands": {"loop": True, "bones": {"hand_r": {"scale": 0}, "hand_l": {"scale": 0}}},
    }
    aim = f"q.property('{ns}:ads') == 1"  # right click toggles aiming; the scripts set the property
    controllers = {
        f"controller.animation.{ns}.vm.stance": {
            "initial_state": "hip",
            "states": {
                "hip": {"transitions": [{"sprint": "q.is_sprinting"}, {"aim": aim}], "blend_transition": 0.18},
                "aim": {"animations": ["ads"], "transitions": [{"sprint": "q.is_sprinting"}, {"hip": f"!({aim})"}],
                        "blend_transition": 0.15},
                "sprint": {"animations": ["sprint"], "transitions": [{"aim": f"!q.is_sprinting && {aim}"},
                                                                     {"hip": f"!q.is_sprinting && !({aim})"}],
                           "blend_transition": 0.25},
            },
        },
    }
    return anims, controllers


# ------------------------------------------------------------------ the scope view
#
# While the player aims through a magnified optic the gun is hidden and the optic's scope view shows instead: the
# scope seen from just behind its eyepiece, as a 3D model. The rim of the eyepiece (a 16-sided ring), the tube
# receding to the lens, the reticle in the lens, and round it the turrets, the mount and the receiver. The world
# shows through the lens and all round the scope. Every part is built along the line of sight from the eye, in gun
# units; nothing behind the lens may enter the cone the lens looks down (the world must show through it).

# Which reticle each magnified optic shows, and the factory scopes'.
RETICLE = {"prism_2x": "prism", "combat_4x": "acog", "holo_magnifier": "holo", "variable_6x": "duplex",
           "marksman_8x": "tactical", "sniper_12x": "mildot", "sniper_16x": "fine", "night_vision_4x": "nv",
           "pso_4x": "pso", "lpvo_8x": "lpvo",
           "awm": "mildot", "m24": "duplex", "svd": "pso", "rpg7": "pgo", "carl_gustaf": "pgo"}
# The body round the eyepiece: "tube" (a rifle scope with turrets) unless listed.
BODY = {"prism_2x": "prism", "combat_4x": "prism", "holo_magnifier": "magnifier", "night_vision_4x": "nv",
        "pso_4x": "pso", "svd": "pso", "rpg7": "pgo", "carl_gustaf": "pgo"}
BIG = {"sniper_12x", "sniper_16x", "awm", "marksman_8x"}  # big scopes have a focus knob on the left too
FIBER = {"combat_4x": "#53d86a", "prism_2x": "#e9a425"}   # the fibre-optic light pipe on a prism sight
INK = "#080808"         # etched reticle lines
LIT = {"acog": "#e2482c", "prism": "#e9a425", "holo": "#ff3b30", "nv": "#4dff7c", "lpvo": "#ff3b30"}
D_RIM, D_LENS, D_RET = 22.0, 30.0, 40.0   # from the eye: the eyepiece's rim, the end of the tube, the reticle
A_LENS, A_WALL, A_RIM = 14.5, 19.5, 25.0  # degrees off the line of sight: the clear glass, the rim's inner and outer edge
N_FACETS = 16
RIM_C = "#25272b"       # the eyepiece
RUBBER = "#151515"      # rubber eyecups
BODY_C = "#2b2e33"      # scope bodies
BODY_HI = "#4a4f57"
BODY_LO = "#1a1b1e"
WALL_LO = (16, 17, 19)  # the inside of the tube, top (in shadow) to bottom (lit)
WALL_HI = (104, 109, 117)
EDGE = "#0b0b0c"        # the dark ring at the edge of the glass


def _mix(a, b, t, steps=6):
    """A colour between a and b (RGB), t in 0..1 rounded to a few steps (each colour takes a texel)."""
    t = round(max(0.0, min(1.0, t)) * steps) / steps
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b))


def _rgb(hexcolor):
    return tuple(int(hexcolor[i:i + 2], 16) for i in (1, 3, 5))


def _box(g, bone, f0, f1, u0, u1, s0, s1, color, rot=None, pivot=None):
    """A flat-colour box of exact size (gun frame), optionally turned (model-space Euler) about a gun-frame pivot."""
    origin = (GRIP[0] + s0, GRIP[1] + f0, GRIP[2] - u1)
    c = g.bones[bone].flat_cube(origin, (s1 - s0, f1 - f0, u1 - u0), color, 0.0, rot, g.at(*pivot) if pivot else None)
    c.ext = (f0, f1, u0, u1, s0, s1)
    return c


def _facet(g, bone, f0, f1, cu, cs, r0, r1, a, color, n=N_FACETS):
    """One facet of a ring round the line of sight: a slab from radius r0 to r1 turned `a` degrees about the axis."""
    w = 2 * r1 * math.tan(math.pi / n) + 0.12
    return _box(g, bone, f0, f1, cu + r0, cu + r1, cs - w / 2, cs + w / 2, color, (0, a, 0), (f0, cu, cs))


def _annulus(g, bone, f0, f1, cu, cs, r0, r1, color, n=N_FACETS):
    """A ring of n facets. `color` is a colour or a function of the facet's angle from the top (degrees)."""
    for k in range(n):
        a = 360.0 * (k + 0.5) / n
        _facet(g, bone, f0, f1, cu, cs, r0, r1, a, color(a) if callable(color) else color, n)


def _bottom_lit(a):
    return _mix(WALL_LO, WALL_HI, (1 - math.cos(math.radians(a))) / 2)


def _top_lit(base):
    lo, hi = _rgb(base), tuple(min(255, int(v * 1.9) + 14) for v in _rgb(base))
    return lambda a: _mix(lo, hi, (1 + math.cos(math.radians(a))) / 2 * 0.8)


def _turret(g, bone, d, f0, cu, cs, axis, sign, base, top, r, cap=BODY_HI):
    """A turret (an octagonal drum with a knurled cap) standing out from the scope along `axis` ('u' up or 's'
    sideways, `sign` +1/-1), from `base` to `top` (distances from the line of sight), radius r, centred d from the
    eye."""
    fc = f0 + d
    for rot in (None, 45.0):
        if axis == "u":
            u0, u1 = cu + sign * base, cu + sign * top
            u0, u1 = min(u0, u1), max(u0, u1)
            _box(g, bone, fc - r, fc + r, u0, u1, cs - r * 0.83, cs + r * 0.83, BODY_C,
                 (0, 0, rot) if rot else None, (fc, (u0 + u1) / 2, cs))
        else:
            s0, s1 = cs + sign * base, cs + sign * top
            s0, s1 = min(s0, s1), max(s0, s1)
            _box(g, bone, fc - r, fc + r, cu - r * 0.83, cu + r * 0.83, s0, s1, BODY_C,
                 (rot, 0, 0) if rot else None, (fc, cu, (s0 + s1) / 2))
    # the cap: a little wider, lighter, with knurling on the face towards the eye
    h = (top - base) * 0.38
    if axis == "u":
        u0, u1 = (cu + top - h, cu + top) if sign > 0 else (cu - top, cu - top + h)
        _box(g, bone, fc - r - 0.6, fc + r + 0.6, u0, u1, cs - r - 0.6, cs + r + 0.6, cap)
        for k in range(-3, 4):
            x = cs + k * (r + 0.6) / 3.6
            _box(g, bone, fc - r - 0.9, fc - r - 0.6, u0 + 0.3, u1 - 0.3, x - 0.25, x + 0.25, BODY_LO)
    else:
        s0, s1 = (cs + top - h, cs + top) if sign > 0 else (cs - top, cs - top + h)
        _box(g, bone, fc - r - 0.6, fc + r + 0.6, cu - r - 0.6, cu + r + 0.6, s0, s1, cap)
        for k in range(-3, 4):
            y = cu + k * (r + 0.6) / 3.6
            _box(g, bone, fc - r - 0.9, fc - r - 0.6, y - 0.25, y + 0.25, s0 + 0.3, s1 - 0.3, BODY_LO)


def _receiver(g, bone, f0, cu, cs):
    """The top of the gun under the scope: the mount, the rail and the receiver, low enough to stay out of the
    lens's view."""
    _box(g, bone, f0 + 14, f0 + 58, cu - 30, cu - 17.6, cs - 8, cs + 8, BODY_LO)          # receiver
    _box(g, bone, f0 + 16, f0 + 58, cu - 17.6, cu - 17, cs - 6.5, cs + 6.5, "#202226")    # rail base
    for k in range(9):                                                                   # rail teeth
        f = f0 + 22 + k * 4
        _box(g, bone, f, f + 2, cu - 17, cu - 16.2, cs - 6.5, cs + 6.5, "#34373c")
    _box(g, bone, f0 + 34, f0 + 56, cu - 16.2, cu - 15.4, cs - 7.5, cs + 7.5, BODY_C)     # the scope mount's base
    for sgn in (-1, 1):                                                                  # its cross-bolt nuts
        _box(g, bone, f0 + 37, f0 + 41, cu - 17.5, cu - 14.8, cs + sgn * 7.5, cs + sgn * 9.5, BODY_HI)


def _line(g, bone, fp, cu, cs, x0, x1, y0, y1, color, thick, roll=0.0):
    """A reticle line from (x0, y0) to (x1, y1) (one of them straight, or turned by `roll`), `thick` units wide."""
    shrink = -(0.5 - thick / 2)
    return g.flat(fp, fp + 1, cu + y0 - 0.5 * (y1 == y0), cu + y1 + 0.5 * (y1 == y0),
                  cs + x0 - 0.5 * (x1 == x0), cs + x1 + 0.5 * (x1 == x0), color, inflate=shrink, roll=roll,
                  pivot=(fp, cu, cs) if roll else None, bone=bone)


def _dot(g, bone, fp, cu, cs, x, y, color, size):
    return g.flat(fp, fp + 1, cu + y - 0.5, cu + y + 0.5, cs + x - 0.5, cs + x + 0.5, color, inflate=-(0.5 - size / 2), bone=bone)


def _ring(g, bone, fp, cu, cs, radius, color, thick, n=28):
    for k in range(n):
        a = math.radians(360.0 * k / n)
        _dot(g, bone, fp, cu, cs, radius * math.cos(a), radius * math.sin(a), color, thick)


def reticle(g, bone, fp, cu, cs, r, kind):
    """Draws one reticle in the glass (radius r) of a scope view, in the plane f = fp."""
    ink = LIT.get(kind, INK)
    if kind in ("duplex", "mildot", "nv"):
        post, fine = 0.9, 0.22
        for sgn in (-1, 1):  # heavy outer posts, fine centre cross
            _line(g, bone, fp, cu, cs, min(sgn * r, sgn * r * 0.38), max(sgn * r, sgn * r * 0.38), 0, 0, ink, post)
            _line(g, bone, fp, cu, cs, 0, 0, min(sgn * r, sgn * r * 0.38), max(sgn * r, sgn * r * 0.38), ink, post)
        _line(g, bone, fp, cu, cs, -r * 0.38, r * 0.38, 0, 0, ink, fine)
        _line(g, bone, fp, cu, cs, 0, 0, -r * 0.38, r * 0.38, ink, fine)
        if kind == "mildot":
            for k in range(1, 5):
                for sgn in (-1, 1):
                    _dot(g, bone, fp, cu, cs, sgn * k * r * 0.075, 0, ink, 0.55)
                    _dot(g, bone, fp, cu, cs, 0, sgn * k * r * 0.075, ink, 0.55)
    elif kind == "acog":  # a lit chevron over a bullet-drop ladder
        _line(g, bone, fp, cu, cs, -1.6, 0, 0, 0, ink, 0.35, roll=-38)
        _line(g, bone, fp, cu, cs, 0, 1.6, 0, 0, ink, 0.35, roll=38)
        _line(g, bone, fp, cu, cs, 0, 0, -r * 0.55, -0.6, INK, 0.2)
        for k, w in ((1, 2.4), (2, 1.9), (3, 1.5), (4, 1.1), (5, 0.8)):
            y = -k * r * 0.09
            _line(g, bone, fp, cu, cs, -w, w, y, y, INK, 0.2)
        for sgn in (-1, 1):
            _line(g, bone, fp, cu, cs, min(sgn * r, sgn * r * 0.55), max(sgn * r, sgn * r * 0.55), 0, 0, INK, 0.5)
    elif kind == "prism":
        _ring(g, bone, fp, cu, cs, r * 0.2, ink, 0.4, 32)
        _dot(g, bone, fp, cu, cs, 0, 0, ink, 0.6)
        for sgn in (-1, 1):
            _line(g, bone, fp, cu, cs, min(sgn * r, sgn * r * 0.6), max(sgn * r, sgn * r * 0.6), 0, 0, INK, 0.4)
    elif kind == "holo":  # the holographic ring and dot, magnified
        _ring(g, bone, fp, cu, cs, r * 0.32, ink, 0.45, 40)
        _dot(g, bone, fp, cu, cs, 0, 0, ink, 0.7)
    elif kind == "fine":  # a fine cross right across the glass, a pinpoint centre
        _line(g, bone, fp, cu, cs, -r, r, 0, 0, ink, 0.14)
        _line(g, bone, fp, cu, cs, 0, 0, -r, r, ink, 0.14)
        for sgn in (-1, 1):  # thin outer posts
            _line(g, bone, fp, cu, cs, min(sgn * r, sgn * r * 0.7), max(sgn * r, sgn * r * 0.7), 0, 0, ink, 0.4)
            _line(g, bone, fp, cu, cs, 0, 0, min(sgn * r, sgn * r * 0.7), max(sgn * r, sgn * r * 0.7), ink, 0.4)
    elif kind == "tactical":  # a fine mil cross with hash marks, and holdover lines and wind dots below it
        _line(g, bone, fp, cu, cs, -r, r, 0, 0, ink, 0.15)
        _line(g, bone, fp, cu, cs, 0, 0, -r * 0.68, r, ink, 0.15)
        step = r * 0.075
        for k in range(1, 12):
            t = 0.55 if k % 2 else 0.95
            for sgn in (-1, 1):
                if k * step < r * 0.95:
                    _line(g, bone, fp, cu, cs, sgn * k * step, sgn * k * step, -t / 2, t / 2, ink, 0.12)
                    if sgn > 0:
                        _line(g, bone, fp, cu, cs, -t / 2, t / 2, k * step, k * step, ink, 0.12)
        for k, w in ((1, 0.32), (2, 0.42), (3, 0.52), (4, 0.6)):  # the holdover lines
            y = -k * r * 0.15
            _line(g, bone, fp, cu, cs, -r * w, r * w, y, y, ink, 0.13)
            for j in range(1, 6):  # wind dots along each
                x = j * r * w / 5
                for sgn in (-1, 1):
                    _dot(g, bone, fp, cu, cs, sgn * x, y + 0.45, ink, 0.32)
        _line(g, bone, fp, cu, cs, 0, 0, -r, -r * 0.68, ink, 0.6)  # the bottom post
    elif kind == "lpvo":  # a lit horseshoe and dot over a fine cross with heavy posts
        for k in range(30):
            a = math.radians(200 + 300 * k / 29)  # open at the bottom
            _dot(g, bone, fp, cu, cs, r * 0.16 * math.sin(a), r * 0.16 * math.cos(a), ink, 0.32)
        _dot(g, bone, fp, cu, cs, 0, 0, ink, 0.45)
        for sgn in (-1, 1):
            _line(g, bone, fp, cu, cs, min(sgn * r, sgn * r * 0.45), max(sgn * r, sgn * r * 0.45), 0, 0, INK, 0.7)
            _line(g, bone, fp, cu, cs, min(sgn * r * 0.22, sgn * r * 0.45), max(sgn * r * 0.22, sgn * r * 0.45), 0, 0, INK, 0.14)
        _line(g, bone, fp, cu, cs, 0, 0, -r, -r * 0.45, INK, 0.7)
        _line(g, bone, fp, cu, cs, 0, 0, -r * 0.45, -r * 0.22, INK, 0.14)
    elif kind == "pso":  # PSO-1: chevrons for 1000 m, 1100, 1200, 1300; a lateral scale; the rangefinder curve
        for k, sz in enumerate((1.6, 1.2, 1.2, 1.2)):
            y = -k * r * 0.12
            _line(g, bone, fp, cu, cs, -sz, 0, y, y, INK, 0.25, roll=-40)
            _line(g, bone, fp, cu, cs, 0, sz, y, y, INK, 0.25, roll=40)
        _line(g, bone, fp, cu, cs, -r * 0.6, r * 0.6, 0, 0, INK, 0.2)
        for k in range(-5, 6):
            if k:
                _line(g, bone, fp, cu, cs, k * r * 0.1, k * r * 0.1, 0, 0.7 if k % 2 else 1.3, INK, 0.2)
        for k in range(8):  # the stadiametric curve at the lower left
            x, y = -r * 0.6 + k * r * 0.06, -r * 0.45 - (k * k) * r * 0.004
            _dot(g, bone, fp, cu, cs, x, y, INK, 0.35)
        _line(g, bone, fp, cu, cs, 0, 0, -r, -r * 0.55, INK, 0.6)
    elif kind == "pgo":  # RPG optic: range scale up the left, lead marks either side
        _line(g, bone, fp, cu, cs, 0, 0, -r * 0.7, r * 0.2, INK, 0.25)
        for k in range(8):
            y = r * 0.15 - k * r * 0.1
            w = 1.6 if k % 2 == 0 else 0.9
            _line(g, bone, fp, cu, cs, -w, 0, y, y, INK, 0.25)
        for k in (-3, -2, -1, 1, 2, 3):
            _line(g, bone, fp, cu, cs, k * r * 0.12, k * r * 0.12, -0.6, 0.6, INK, 0.25)
        _line(g, bone, fp, cu, cs, -r * 0.5, r * 0.5, 0, 0, INK, 0.2)


def add_scope_view(g, name, sight, kind, body="tube", big=False, fiber=None):
    """The scope view of one optic (bone `name`, under `sway`, hidden until the player aims through it)."""
    f_s, u_s, s_s = sight
    eye_f = f_s - EYE_RELIEF / FP_SCALE
    t = lambda deg: math.tan(math.radians(deg))
    bone = g.model.bone(name, g.at(eye_f + D_RET, u_s, s_s), "sway")
    g.bones[name] = bone
    f_rim, f_lens = eye_f + D_RIM, eye_f + D_LENS
    rubber = body in ("pso", "pgo", "nv")
    a_rim = A_RIM + (2.5 if rubber else -2.0 if body == "magnifier" else 0.0)
    r_in, r_out = D_RIM * t(A_WALL), D_RIM * t(a_rim)
    r_wall = D_LENS * t(A_LENS + 1.1)
    r_glass = D_LENS * t(A_LENS)
    # the eyepiece: its rim facing the eye, a lit lip on the inside edge and a highlight round the outside
    _annulus(g, name, f_rim, f_rim + 1.5, u_s, s_s, r_in, r_out, RUBBER if rubber else RIM_C)
    _annulus(g, name, f_rim - 0.25, f_rim + 0.4, u_s, s_s, r_in, r_in + 0.45, _bottom_lit)
    _annulus(g, name, f_rim - 0.15, f_rim + 0.4, u_s, s_s, r_out - 0.5, r_out, _top_lit(RUBBER if rubber else RIM_C))
    if rubber:  # a rubber eyecup flares out round the rim
        _annulus(g, name, f_rim + 1.5, f_rim + 5, u_s, s_s, r_out - 1.0, r_out + 0.2, RUBBER)
    # the tube: its wall runs from the rim to the lens (lit from below), and a dark edge round the glass
    _annulus(g, name, f_rim + 0.5, f_lens, u_s, s_s, r_wall, r_wall + 0.6, _bottom_lit)
    _annulus(g, name, f_lens, f_lens + 0.6, u_s, s_s, r_glass, r_wall + 0.6, EDGE)
    # what stands round the scope, outside the lens's view
    if body in ("tube", "pso"):
        _turret(g, name, 46, eye_f, u_s, s_s, "u", 1, 14.0, 31.0, 5.0)                    # elevation
        _turret(g, name, 46, eye_f, u_s, s_s, "s", -1 if body == "pso" else 1, 14.0, 29.0, 4.6)  # windage
        if big:
            _turret(g, name, 44, eye_f, u_s, s_s, "s", -1, 14.0, 24.0, 6.2, cap=BODY_C)   # focus
        if body == "pso":  # the PSO-1's lamp battery and its housing on the left
            _box(g, name, eye_f + 36, eye_f + 46, u_s - 20, u_s - 13, s_s - 21, s_s - 13, BODY_C)
            _box(g, name, eye_f + 35.4, eye_f + 36, u_s - 19, u_s - 14, s_s - 20, s_s - 14, BODY_HI)
    elif body == "prism":  # a squared housing just proud of the round eyepiece, a light pipe along the top
        f0 = eye_f + D_RIM + 4
        top, side = (D_RIM + 4) * t(28.0), (D_RIM + 4) * t(27.0)
        _box(g, name, f0, f0 + 16, u_s + top - 2.5, u_s + top, s_s - side, s_s + side, BODY_C)       # top
        _box(g, name, f0 - 0.3, f0, u_s + top - 2.5, u_s + top, s_s - side, s_s + side, BODY_HI)
        for sgn in (-1, 1):                                                                          # shoulders
            s0, s1 = (s_s + side - 2.5, s_s + side) if sgn > 0 else (s_s - side, s_s - side + 2.5)
            _box(g, name, f0, f0 + 16, u_s - top * 0.35, u_s + top, s0, s1, BODY_C)
            _box(g, name, f0 - 0.3, f0, u_s - top * 0.35, u_s + top, s0, s1, BODY_LO)
        if fiber:
            _box(g, name, f0 + 2, f0 + 15, u_s + top, u_s + top + 1.4, s_s - 0.9, s_s + 0.9, fiber)
            _box(g, name, f0 + 1, f0 + 3, u_s + top, u_s + top + 2.2, s_s - 1.5, s_s + 1.5, BODY_LO)
    elif body == "magnifier":  # the flip mount's lever on the right
        _box(g, name, eye_f + 30, eye_f + 38, u_s - 2.5, u_s + 2.5, s_s + 11, s_s + 19, BODY_C)
        _box(g, name, eye_f + 29.6, eye_f + 30, u_s - 2, u_s + 2, s_s + 11.5, s_s + 18.5, BODY_HI)
    elif body == "nv":  # a box body, the battery cap on the left, the infrared lamp on top
        f0 = eye_f + D_RIM + 7
        top, side = (D_RIM + 7) * t(30.0), (D_RIM + 7) * t(31.0)
        _box(g, name, f0, f0 + 22, u_s + top - 3, u_s + top, s_s - side * 0.6, s_s + side * 0.6, BODY_C)
        _box(g, name, f0 - 0.3, f0, u_s + top - 3, u_s + top, s_s - side * 0.6, s_s + side * 0.6, BODY_HI)
        _turret(g, name, 40, eye_f, u_s, s_s, "s", -1, side, side + 7, 4.0)
        _box(g, name, eye_f + 38, eye_f + 46, u_s + top, u_s + top + 4, s_s - 3, s_s + 3, BODY_LO)
        _box(g, name, eye_f + 37.7, eye_f + 38, u_s + top + 0.5, u_s + top + 3.5, s_s - 2.5, s_s + 2.5, "#5a1414")
    elif body == "pgo":  # the sight's body on the launcher's left
        _box(g, name, eye_f + 26, eye_f + 46, u_s - 12, u_s + 10, s_s - 22, s_s - 13, BODY_C)
        _box(g, name, eye_f + 25.7, eye_f + 26, u_s - 11, u_s + 9, s_s - 21.5, s_s - 13.5, BODY_HI)
    if body != "pgo":
        _receiver(g, name, eye_f, u_s, s_s)
    r_ret = D_RET * t(A_LENS)
    reticle(g, name, eye_f + D_RET, u_s, s_s, r_ret, kind)
    return bone


def add_scope_views(g):
    """Scope views for every magnified optic gun g takes, and for its factory scope."""
    views = {}
    for a in getattr(g, "attachments", []):
        if attach.CATALOGUE[a][1] == "optic" and attach.CATALOGUE[a][3].get("zoom", 1) >= 2:
            views[a] = add_scope_view(g, f"scope_{a}", optic_sight(g, a), RETICLE.get(a, "duplex"),
                                      BODY.get(a, "tube"), a in BIG, FIBER.get(a))
    if g.key in SCOPED:
        views[""] = add_scope_view(g, "scope_factory", iron_sight(g), RETICLE.get(g.key, "duplex"),
                                   BODY.get(g.key, "tube"), g.key in BIG)
    g.scope_views = views
    return views


def scope_animation(ns, g):
    """While the player aims through a magnified optic: its scope view shows (sized across the line of sight by the
    player's own setting, frontline:sv percent) and the gun and the hands hide."""
    ads = f"q.property('{ns}:ads') == 1"
    optic = f"q.property('{ns}:a_optic')"
    size = f"(q.property('{ns}:sv') > 0 ? q.property('{ns}:sv') * 0.01 : 1.0)"
    order = attach.slot_items("optic")
    conds = []
    bones = {}
    for att_id in getattr(g, "scope_views", {}):
        cond = f"({ads} && {optic} == 0)" if att_id == "" else f"({ads} && {optic} == {order.index(att_id) + 1})"
        conds.append(cond)
        on = f"({cond} ? 1.0 : 0.0)"
        wide = f"({cond} ? {size} : 0.0)"
        bones["scope_factory" if att_id == "" else f"scope_{att_id}"] = {"scale": [wide, on, wide]}
    if not conds:
        return None
    off = f"(({' || '.join(conds)}) ? 0.0 : 1.0)"
    for b in ("gun", "hand_r", "hand_l"):
        bones[b] = {"scale": [off, off, off]}
    return {"loop": True, "bones": bones}


def scope_hidden(g):
    """Third person: the scope views never show."""
    views = getattr(g, "scope_views", {})
    if not views:
        return None
    return {"loop": True, "bones": {("scope_factory" if a == "" else f"scope_{a}"): {"scale": 0} for a in views}}
