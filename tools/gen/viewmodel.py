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

# Which reticle each magnified optic shows, and the factory scopes'.
RETICLE = {"prism_2x": "prism", "combat_4x": "acog", "holo_magnifier": "holo", "variable_6x": "duplex",
           "marksman_8x": "duplex", "sniper_12x": "mildot", "sniper_16x": "mildot", "night_vision_4x": "nv",
           "awm": "mildot", "m24": "duplex", "svd": "pso", "rpg7": "pgo", "carl_gustaf": "pgo"}
HOUSING = "#050506"     # the scope's body around the eyepiece
TUBE = "#24272c"        # the inside of the tube, a ring round the glass
INK = "#080808"         # etched reticle lines
LIT = {"acog": "#e2482c", "prism": "#e9a425", "holo": "#ff3b30", "nv": "#4dff7c"}
SCOPE_DIST = 40.0       # gun units from the eye to the scope view's plane
FIELD = 22.0            # degrees from the centre to the edge of the glass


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


def add_scope_view(g, name, sight, kind):
    """The view through a magnified optic: a black scope body round a round glass, the tube's inner ring and the
    reticle, filling the view while the player aims through it (bone `name`, under `sway`, hidden otherwise)."""
    f_s, u_s, s_s = sight
    eye_f = f_s - EYE_RELIEF / FP_SCALE
    fp = eye_f + SCOPE_DIST
    r_in = SCOPE_DIST * math.tan(math.radians(FIELD))
    r_out = SCOPE_DIST * math.tan(math.radians(72))
    bone = g.model.bone(name, g.at(fp, u_s, s_s), "sway")
    g.bones[name] = bone
    n = 48
    w = 2 * r_out * math.tan(math.pi / n) + 0.6
    for k in range(n):  # the housing: slabs round the glass, each turned to its angle about the line of sight
        roll = 360.0 * k / n
        g.flat(fp + 1, fp + 2, u_s + r_in + 0.9, u_s + r_out, s_s - w / 2, s_s + w / 2, HOUSING, roll=roll,
               pivot=(fp, u_s, s_s), bone=name)
    wi = 2 * (r_in + 1.2) * math.tan(math.pi / n) + 0.3
    for k in range(n):  # the tube's inner ring, a little nearer the eye
        roll = 360.0 * (k + 0.5) / n
        g.flat(fp, fp + 1, u_s + r_in, u_s + r_in + 1.2, s_s - wi / 2, s_s + wi / 2, TUBE, roll=roll,
               pivot=(fp, u_s, s_s), bone=name)
    reticle(g, name, fp + 0.5, u_s, s_s, r_in, kind)
    return bone


def add_scope_views(g):
    """Scope views for every magnified optic gun g takes, and for its factory scope."""
    views = {}
    for a in getattr(g, "attachments", []):
        if attach.CATALOGUE[a][1] == "optic" and attach.CATALOGUE[a][3].get("zoom", 1) >= 2:
            views[a] = add_scope_view(g, f"scope_{a}", optic_sight(g, a), RETICLE.get(a, "duplex"))
    if g.key in SCOPED:
        views[""] = add_scope_view(g, "scope_factory", iron_sight(g), RETICLE.get(g.key, "duplex"))
    g.scope_views = views
    return views


def scope_animation(ns, g):
    """While the player aims through a magnified optic: its scope view shows and the gun (and arms) hide."""
    ads = f"q.property('{ns}:ads') == 1"
    optic = f"q.property('{ns}:a_optic')"
    order = attach.slot_items("optic")
    conds = []
    bones = {}
    for att_id in getattr(g, "scope_views", {}):
        cond = f"({ads} && {optic} == 0)" if att_id == "" else f"({ads} && {optic} == {order.index(att_id) + 1})"
        conds.append(cond)
        on = f"({cond} ? 1.0 : 0.0)"
        bones["scope_factory" if att_id == "" else f"scope_{att_id}"] = {"scale": [on, on, on]}
    if not conds:
        return None
    off = f"(({' || '.join(conds)}) ? 0.0 : 1.0)"
    bones["gun"] = {"scale": [off, off, off]}
    return {"loop": True, "bones": bones}
