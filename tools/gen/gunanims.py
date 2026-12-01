"""The guns' animations, in the manner of TaCZ: draw, fire, tactical and empty reloads, inspect, fire-mode switch,
jam and malfunction clearing, with the first-person hands doing the work (the support hand fetches the magazine,
racks the charging handle or slide, the shooting hand works a bolt).

How they are triggered: the scripts set two player properties that every client can read.
    frontline:act    the action under way: 0 none, 1 draw, 2 reload, 3 empty reload, 4 inspect, 5 jam, 6 malfunction,
                     7 fire-mode switch (the scripts set it for the action's length, then back to 0)
    frontline:shot   a counter (0-7) bumped by every shot
The gun's controllers (shared by every gun) play the matching animation when `act` changes, and the fire animation
whenever `shot` changes. Lengths are in TIMING (ticks); the scripts read them from gundata.js.

Positions are in the gun's units in model space: forward is +Y, up is -Z (so z > 0 moves down), x is the gun's left.
Rotations: x tilts the muzzle (negative = muzzle up), y rolls the gun about the barrel, z yaws it.
"""
from __future__ import annotations

import numpy as np

ACTIONS = {"draw": 1, "reload": 2, "reload_empty": 3, "inspect": 4, "jam": 5, "malfunction": 6, "mode": 7}
SHOT_STATES = 8

# Ticks of each action, per gun (the scripts read them from gundata.js).
_P = {"draw": 10, "inspect": 50, "jam": 22, "malfunction": 48, "mode": 8}
_S = {"draw": 12, "inspect": 60, "jam": 26, "malfunction": 60, "mode": 10}
_R = {"draw": 14, "inspect": 64, "jam": 28, "malfunction": 64, "mode": 10}
_L = {"draw": 20, "inspect": 70, "jam": 30, "malfunction": 72, "mode": 10}
TIMING = {
    "glock17": {**_P, "fire": 3, "reload": 30, "reload_empty": 36},
    "m1911": {**_P, "fire": 4, "reload": 34, "reload_empty": 40},
    "deagle": {**_P, "fire": 4, "reload": 36, "reload_empty": 44},
    "mp5": {**_S, "fire": 2, "reload": 40, "reload_empty": 50},
    "ump45": {**_S, "fire": 3, "reload": 40, "reload_empty": 50},
    "p90": {**_S, "fire": 2, "reload": 52, "reload_empty": 60},
    "m4a1": {**_R, "fire": 3, "reload": 44, "reload_empty": 54},
    "ak47": {**_R, "fire": 4, "reload": 48, "reload_empty": 58},
    "scar_h": {**_R, "fire": 4, "reload": 48, "reload_empty": 58},
    "svd": {**_R, "draw": 16, "fire": 5, "reload": 52, "reload_empty": 62},
    "m249": {**_L, "fire": 2, "reload": 100, "reload_empty": 110},
    "pkm": {**_L, "fire": 2, "reload": 104, "reload_empty": 114},
    "rem870": {**_R, "fire": 16, "reload": 72, "reload_empty": 84, "jam": 32, "malfunction": 58},
    "awm": {**_R, "draw": 16, "fire": 30, "reload": 66, "reload_empty": 76, "jam": 34, "malfunction": 76},
    "barrett": {**_L, "fire": 8, "reload": 64, "reload_empty": 76},
    "carl_gustaf": {**_L, "fire": 8, "reload": 80, "reload_empty": 80, "jam": 36, "malfunction": 84},
    "rpg7": {**_L, "fire": 8, "reload": 70, "reload_empty": 70, "jam": 37, "malfunction": 81},
    "ak74": {**_R, "fire": 4, "reload": 48, "reload_empty": 58},
    "hk416": {**_R, "fire": 3, "reload": 44, "reload_empty": 54},
    "vector": {**_S, "fire": 2, "reload": 40, "reload_empty": 50},
    "m24": {**_R, "draw": 16, "fire": 30, "reload": 66, "reload_empty": 76, "jam": 34, "malfunction": 76},
    "saiga12": {**_R, "fire": 5, "reload": 50, "reload_empty": 60},
    "m110": {**_R, "draw": 16, "fire": 5, "reload": 50, "reload_empty": 60},
    "fal": {**_R, "fire": 4, "reload": 52, "reload_empty": 62},
    "bizon": {**_S, "fire": 2, "reload": 52, "reload_empty": 62},
    "m32": {**_L, "fire": 12, "reload": 120, "reload_empty": 120, "jam": 40, "malfunction": 80},
}


class Anim:
    """Keyframes per bone and channel; values are lerped linearly between keys."""

    def __init__(self, length, bones=None):
        self.length = length
        self.bones = bones  # the model's bones: tracks for any other bone are left out
        self.tracks: dict[str, dict[str, dict[float, list[float]]]] = {}
        self.cues: list[tuple[int, str]] = []  # (tick, sound) the scripts play in step with the animation

    def cue(self, t, sound):
        """A sound at time t (seconds) of the animation; 'eject' throws a spent casing out of the port."""
        self.cues.append((max(0, round(min(t, self.length) * 20)), sound))
        return self

    def key(self, bone, channel, t, value):
        t = round(min(max(t, 0.0), self.length), 3)
        self.tracks.setdefault(bone, {}).setdefault(channel, {})[t] = [round(float(v), 3) for v in value]
        return self

    def move(self, bone, channel, t0, t1, a, b):
        self.key(bone, channel, t0, a).key(bone, channel, t1, b)
        return self

    def rest(self, bone, channel, *times):
        zero = [1, 1, 1] if channel == "scale" else [0, 0, 0]
        for t in times:
            self.key(bone, channel, t, zero)
        return self

    def json(self):
        bones = {}
        for bone, channels in self.tracks.items():
            if self.bones is not None and bone not in self.bones:
                continue
            bones[bone] = {}
            for channel, keys in channels.items():
                zero = [1, 1, 1] if channel == "scale" else [0, 0, 0]
                if 0.0 not in keys:
                    keys[0.0] = zero
                if self.length not in keys:
                    keys[self.length] = zero
                bones[bone][channel] = {f"{t:.3f}".rstrip("0").rstrip(".") if t else "0.0": v for t, v in sorted(keys.items())}
        return {"loop": False, "animation_length": self.length, "bones": bones}


# ------------------------------------------------------------------ building blocks

def _value(keys, t, zero, length):
    """A channel's value at time t, lerped between its keys (zero at the start and the end when not keyed)."""
    ks = dict(keys)
    ks.setdefault(0.0, list(zero))
    ks.setdefault(round(length, 3), list(zero))
    times = sorted(ks)
    if t <= times[0]:
        return list(ks[times[0]])
    for t0, t1 in zip(times, times[1:]):
        if t0 <= t <= t1:
            k = 0.0 if t1 == t0 else (t - t0) / (t1 - t0)
            return [x + (y - x) * k for x, y in zip(ks[t0], ks[t1])]
    return list(ks[times[-1]])


def follow_gun(a, pts, pump=False):
    """Moves each hand with the part of the gun it holds. The hands hang from the steady viewmodel, so a turn of the
    gun (a reload cant, an inspection, recoil) does not swing the forearms through the view; instead each hand is
    keyed to where its grip or handguard goes (turned about the gun's pivot and moved with it), and its glove turns
    with the gun. On the 870 the support hand also rides the pump."""
    from viewer import rot_matrix
    zero = (0.0, 0.0, 0.0)
    gun = a.tracks.get("gun", {})
    rot_k, pos_k = gun.get("rotation", {}), gun.get("position", {})
    pump_k = a.tracks.get("pump", {}).get("position", {}) if pump else {}
    for hand, glove, home in (("hand_l", "glove_l", pts.get("support")), ("hand_r", "glove_r", pts.get("grip"))):
        if home is None or (a.bones is not None and hand not in a.bones):
            continue
        own = dict(a.tracks.get(hand, {}).get("position", {}))
        times = {0.0, round(a.length, 3), *rot_k, *pos_k, *own, *(pump_k if hand == "hand_l" else {})}
        rt = sorted(set(rot_k) | {0.0, round(a.length, 3)})
        for t0, t1 in zip(rt, rt[1:]):  # through a turn the hand follows an arc: key it in steps
            if _value(rot_k, t0, zero, a.length) != _value(rot_k, t1, zero, a.length):
                times.update(round(t0 + (t1 - t0) * i / 4, 3) for i in range(1, 4))
        if not rot_k and not pos_k and not (pump_k and hand == "hand_l"):
            continue
        rest = np.array([home[2], home[0], -home[1]], float)  # the hand's place in model axes (x = s, y = f, z = -u)
        for t in sorted(times):
            rot = _value(rot_k, t, zero, a.length)
            h = np.array(_value(own, t, zero, a.length), float)
            if hand == "hand_l" and pump_k:
                h = h + np.array(_value(pump_k, t, zero, a.length), float)
            at = rot_matrix(*rot) @ (rest + h) + np.array(_value(pos_k, t, zero, a.length), float) - rest
            a.key(hand, "position", t, tuple(at))
            if rot_k:
                a.key(glove, "rotation", t, tuple(rot))


def steady_arms(a, keys):
    """(Kept for the animations that call it: the arms no longer hang from the gun, so nothing needs undoing.)"""
    return a


def tilt(a, t_in, t_out, rot, pos=(0, 0, 0), settle=0.2):
    """Cant the gun towards the eye for the length of a manipulation, then bring it back."""
    a.rest("gun", "rotation", 0.0)
    a.key("gun", "rotation", t_in, rot)
    a.key("gun", "rotation", t_out, rot)
    a.rest("gun", "rotation", min(a.length, t_out + settle))
    steady_arms(a, [(0.0, (0, 0, 0)), (t_in, rot), (t_out, rot), (min(a.length, t_out + settle), (0, 0, 0))])
    a.rest("gun", "position", 0.0)
    a.key("gun", "position", t_in, pos)
    a.key("gun", "position", t_out, pos)
    a.rest("gun", "position", min(a.length, t_out + settle))


RACK_SOUNDS = {"slide": ("slide_back", "slide_forward"), "pump": ("pump", None)}


def rack(a, bone, t, dist, back=0.1, hold=0.05, forward=0.08, sound=True):
    """Pull a part back by `dist` units and let it go."""
    if sound:
        back_snd, fwd_snd = RACK_SOUNDS.get(bone, ("bolt_back", "bolt_forward"))
        a.cue(t + back * 0.5, back_snd)
        if fwd_snd:
            a.cue(t + back + hold + forward * 0.5, fwd_snd)
    a.rest(bone, "position", t)
    a.key(bone, "position", t + back, (0, -dist, 0))
    a.key(bone, "position", t + back + hold, (0, -dist, 0))
    a.rest(bone, "position", t + back + hold + forward)


def mag_swap(a, t_out, t_in, depth, drop_tilt=(0, 0, 0)):
    """Old magazine out and away (it vanishes as it falls), a new one up from below and seated with a slap."""
    a.cue(t_out, "mag_out")
    a.cue(t_in, "mag_in")
    a.rest("mag", "position", 0.0, t_out)
    a.key("mag", "position", t_out + 0.2, (0, -2, depth))
    a.key("mag", "position", t_out + 0.3, (0, -4, depth * 1.8))
    a.rest("mag", "scale", 0.0, t_out + 0.27)
    a.key("mag", "scale", t_out + 0.3, (0, 0, 0))
    a.key("mag", "scale", t_in - 0.4, (0, 0, 0))
    a.rest("mag", "scale", t_in - 0.37)
    a.key("mag", "position", t_in - 0.37, (0, -2, depth * 1.2))
    a.key("mag", "position", t_in, (0, 0, 2))
    a.key("mag", "position", t_in + 0.05, (0, 0, -1.5))
    a.rest("mag", "position", t_in + 0.1)
    if any(drop_tilt):
        a.rest("mag", "rotation", t_out)
        a.key("mag", "rotation", t_out + 0.3, drop_tilt)
        a.key("mag", "rotation", t_in - 0.37, drop_tilt)
        a.rest("mag", "rotation", t_in)


def recoil(a, kick, push, bone=None, travel=0.0):
    a.rest("gun", "rotation", 0.0)
    a.key("gun", "rotation", 0.03, (-kick, 0, 0))
    a.rest("gun", "rotation", min(a.length, 0.03 + max(0.1, a.length * 0.6)))
    a.rest("gun", "position", 0.0)
    a.key("gun", "position", 0.03, (0, -push, 0))
    a.rest("gun", "position", min(a.length, 0.03 + max(0.1, a.length * 0.6)))
    if bone:
        a.rest(bone, "position", 0.0)
        a.key(bone, "position", 0.04, (0, -travel, 0))
        a.rest(bone, "position", min(a.length, 0.13))


def delta(frm, to):
    """Animation position that moves a bone from gun point `frm` to gun point `to` (both f, u, s)."""
    return (to[2] - frm[2], to[0] - frm[0], -(to[1] - frm[1]))


def hand_mag(a, pts, t_out, t_in, depth, hand="hand_l"):
    """The support hand fetches the magazine: to it, down with it, away, back with a fresh one, seats it, back."""
    d = delta(pts["support"], pts["mag"])
    down = (d[0], d[1] - 4, d[2] + depth * 1.8)
    a.rest(hand, "position", 0.0, max(0.0, t_out - 0.25))
    a.key(hand, "position", t_out - 0.05, d)
    a.key(hand, "position", t_out + 0.3, down)
    a.key(hand, "position", t_out + 0.55, (down[0], down[1], down[2] + 20))
    a.key(hand, "position", t_in - 0.55, (down[0], down[1], down[2] + 20))
    a.key(hand, "position", t_in - 0.37, (d[0], d[1] - 2, d[2] + depth * 1.2))
    a.key(hand, "position", t_in, (d[0], d[1], d[2] + 2))
    a.key(hand, "position", t_in + 0.08, (d[0], d[1], d[2] - 1.5))
    a.rest(hand, "position", t_in + 0.35)


def hand_rack(a, pts, part, t, dist, hand="hand_l", back=0.1, hold=0.05, forward=0.08):
    """A hand goes to a part (charging handle, slide, bolt), pulls it back with it and returns."""
    home = pts["support"] if hand == "hand_l" else pts["grip"]
    d = delta(home, pts[part])
    a.rest(hand, "position", max(0.0, t - 0.3))
    a.key(hand, "position", t, d)
    a.key(hand, "position", t + back, (d[0], d[1] - dist, d[2]))
    a.key(hand, "position", t + back + hold, (d[0], d[1] - dist, d[2]))
    a.key(hand, "position", t + back + hold + forward, d)
    a.rest(hand, "position", min(a.length, t + back + hold + forward + 0.25))


def draw_anim(a, pistol=False):
    """The gun rises into view from below (the sway layer, so the arms come with it)."""
    a.cue(0.0, "draw")
    a.key("sway", "rotation", 0.0, (40 if not pistol else 50, 0, -15))
    a.key("sway", "position", 0.0, (0, -8, 26))
    a.key("sway", "rotation", a.length * 0.7, (-4, 0, 2))
    a.key("sway", "position", a.length * 0.7, (0, 1, -1))
    a.rest("sway", "rotation", a.length)
    a.rest("sway", "position", a.length)


def inspect_anim(a, pts, family):
    """Turn the gun to look along its side, roll it the other way, then back (the TaCZ flourish)."""
    L = a.length
    a.cue(0.05, "ads")
    a.cue(L * 0.55, "ads")
    turns = [(0.0, (0, 0, 0)), (L * 0.18, (-8, -26, 20)), (L * 0.45, (-10, -30, 24)), (L * 0.6, (6, 22, -16)),
             (L * 0.8, (5, 20, -14)), (L, (0, 0, 0))]
    for t, rot in turns:
        a.key("gun", "rotation", t, rot)
    steady_arms(a, turns)
    a.rest("gun", "position", 0.0)
    a.key("gun", "position", L * 0.18, (2, -2, -4))
    a.key("gun", "position", L * 0.6, (-2, -2, -3))
    a.rest("gun", "position", L)
    if family in ("ar", "lmg") and "mag" in pts:  # a press-check: tap the magazine
        d = delta(pts["support"], pts["mag"])
        a.rest("hand_l", "position", L * 0.62)
        a.key("hand_l", "position", L * 0.7, d)
        a.key("hand_l", "position", L * 0.74, (d[0], d[1], d[2] - 1.5))
        a.rest("hand_l", "position", L * 0.86)


def mode_anim(a):
    """Thumb the selector: a quick roll towards the shooter and back."""
    a.cue(a.length * 0.4, "click")
    a.rest("gun", "rotation", 0.0)
    a.key("gun", "rotation", a.length * 0.4, (-2, -12, 0))
    a.rest("gun", "rotation", a.length)
    a.rest("hand_r", "position", 0.0)
    a.key("hand_r", "position", a.length * 0.4, (0, 1, -2))
    a.rest("hand_r", "position", a.length)


# ------------------------------------------------------------------ per gun

def seconds(gun, action):
    return TIMING[gun][action] / 20


def build(gun, family=None, bones=None, pts=None):
    """{action: Anim} for one gun. `family` is how the gun works (pistol, ar, lmg, pump, bolt, launcher_rear,
    launcher_front); `bones` the model's bones; `pts` key points on the gun (grip, support, mag, parts)."""
    if family is None or bones is None:
        import held as H
        g = H.build_gun(gun)
        family, bones, pts = g.anim, set(g.bones), points(g)
    pts = pts or {}
    family = FAMILY.get(gun, family)
    t = {k: seconds(gun, k) for k in TIMING[gun]}
    out = {}
    cant, lift = (-20, -50, -10), (0, 0, -12)  # rolled over and lifted: the magwell faces the eye

    def mk(length):
        return Anim(length, bones)

    lmg = family == "lmg"
    depth = -24 if gun == "p90" else 32  # the P90's magazine lies on top: it lifts off instead of dropping
    handle = "charging_handle" if "charging_handle" in bones else ("bolt" if "bolt" in bones else None)

    d = mk(t["draw"])
    draw_anim(d, family == "pistol")
    out["draw"] = d
    i = mk(t["inspect"])
    inspect_anim(i, pts, family)
    out["inspect"] = i
    m = mk(t["mode"])
    mode_anim(m)
    out["mode"] = m

    if family in ("ar", "lmg"):
        fire = mk(t["fire"])
        recoil(fire, {"m249": 3.5, "pkm": 3.8, "ak47": 5.5, "svd": 7.0, "mp5": 3.5, "barrett": 10.0, "scar_h": 6.0}.get(gun, 4.5),
               2.5 if gun != "barrett" else 6, None if lmg or "bolt" not in bones else "bolt", 8)
        fire.cue(0.0, "eject")
        if "bolt" not in bones and handle:  # carriers with a reciprocating handle (AK, SVD, SCAR)
            fire.rest(handle, "position", 0.0)
            fire.key(handle, "position", 0.04, (0, -8, 0))
            fire.rest(handle, "position", min(fire.length, 0.13))
        out["fire"] = fire

        for empty in (False, True):
            r = mk(t["reload_empty" if empty else "reload"])
            L = r.length
            if lmg:
                tilt(r, 0.35, L - 0.7, (-10, -40, -8), (0, 0, -10))
                r.cue(0.6, "cover")
                r.cue(L - 1.4, "cover")
                r.rest("cover", "rotation", 0.5)
                r.key("cover", "rotation", 0.8, (-70, 0, 0))
                r.key("cover", "rotation", L - 1.6, (-70, 0, 0))
                r.rest("cover", "rotation", L - 1.35)
                mag_swap(r, 1.0, L * 0.55, 30, (12, 0, 0))
                hand_mag(r, pts, 1.0, L * 0.55, 30)
                if empty and handle:
                    rack(r, handle, L - 1.1, 12, 0.15, 0.1, 0.12)
                    hand_rack(r, pts, "handle", L - 1.1, 12, back=0.15, hold=0.1, forward=0.12)
            else:
                tilt(r, 0.25, L - 0.45, cant, lift)
                t_in = min(1.35, L * 0.55) if not empty else min(1.35, L * 0.48)
                mag_swap(r, 0.3, t_in, depth, (8, 0, 0))
                hand_mag(r, pts, 0.3, t_in, depth)
                if empty and handle:  # the bolt was locked back: release it
                    rack(r, handle, L - 0.75, 10)
                    hand_rack(r, pts, "handle", L - 0.75, 10)
                    if "bolt" in bones and handle != "bolt":
                        rack(r, "bolt", L - 0.75, 8)
            out["reload_empty" if empty else "reload"] = r

        j = mk(t["jam"])  # tap, rack, bang
        tilt(j, 0.15, t["jam"] - 0.3, (-10, -35, -6), (0, 0, -6))
        j.rest("mag", "position", 0.3)
        j.key("mag", "position", 0.36, (0, 0, -2))
        j.rest("mag", "position", 0.42)
        if handle:
            rack(j, handle, 0.55, 12)
            hand_rack(j, pts, "handle", 0.55, 12)
        if not lmg and "bolt" in bones and handle != "bolt":
            rack(j, "bolt", 0.55, 8)
        out["jam"] = j

        mf = mk(t["malfunction"])  # double feed: lock back, strip the mag, rack three times, reload, rack
        L = mf.length
        tilt(mf, 0.2, L - 0.35, cant, lift)
        if lmg:
            mf.rest("cover", "rotation", 0.7)
            mf.key("cover", "rotation", 0.95, (-70, 0, 0))
            mf.key("cover", "rotation", L - 1.0, (-70, 0, 0))
            mf.rest("cover", "rotation", L - 0.75)
            mag_swap(mf, 1.0, L * 0.6, 30, (12, 0, 0))
            hand_mag(mf, pts, 1.0, L * 0.6, 30)
        else:
            mag_swap(mf, 0.75, L * 0.66, depth, (8, 0, 0))
            hand_mag(mf, pts, 0.75, L * 0.66, depth)
            if handle:
                rack(mf, handle, L - 0.7, 10)
                hand_rack(mf, pts, "handle", L - 0.7, 10)
        out["malfunction"] = mf

    elif family == "pistol":
        fire = mk(t["fire"])
        recoil(fire, {"m1911": 9, "deagle": 14}.get(gun, 7), 2 if gun != "deagle" else 3, "slide" if "slide" in bones else None, 7)
        fire.cue(0.0, "eject")
        if "hammer" in bones:
            fire.rest("hammer", "rotation", 0.0)
            fire.key("hammer", "rotation", 0.04, (-20, 0, 0))
            fire.rest("hammer", "rotation", min(fire.length, 0.12))
        out["fire"] = fire
        for empty in (False, True):
            r = mk(t["reload_empty" if empty else "reload"])
            L = r.length
            tilt(r, 0.15, L - 0.25, (-15, -45, -10), (0, 0, -8))
            if empty and "slide" in bones:  # empty: the slide is locked back until the new magazine is in
                r.key("slide", "position", 0.0, (0, -7, 0))
                r.key("slide", "position", L - 0.45, (0, -7, 0))
                r.rest("slide", "position", L - 0.38)
            t_in = L * (0.55 if empty else 0.62)
            mag_swap(r, 0.12, t_in, 26)
            hand_mag(r, pts, 0.12, t_in, 26)
            if empty and "slide" in pts:
                hand_rack(r, pts, "slide", L - 0.5, 6, back=0.06, hold=0.02, forward=0.05)
            out["reload_empty" if empty else "reload"] = r
        j = mk(t["jam"])
        tilt(j, 0.1, t["jam"] - 0.2, (-10, -35, -6), (0, 0, -5))
        if "slide" in bones:
            rack(j, "slide", 0.4, 7)
            hand_rack(j, pts, "slide", 0.4, 7)
        out["jam"] = j
        mf = mk(t["malfunction"])
        L = mf.length
        tilt(mf, 0.15, L - 0.25, (-15, -45, -10), (0, 0, -8))
        if "slide" in bones:
            mf.rest("slide", "position", 0.25)
            mf.key("slide", "position", 0.4, (0, -7, 0))
            mf.key("slide", "position", L * 0.65, (0, -7, 0))
        mag_swap(mf, 0.45, L * 0.62, 26)
        hand_mag(mf, pts, 0.45, L * 0.62, 26)
        if "slide" in bones:
            rack(mf, "slide", L * 0.78, 7)
        out["malfunction"] = mf

    elif family == "pump":
        fire = mk(t["fire"])
        recoil(fire, 12, 4)
        rack(fire, "pump", 0.28, 11, 0.1, 0.06, 0.1)  # the support hand rides the pump
        fire.cue(0.36, "eject")
        out["fire"] = fire
        for empty in (False, True):
            r = mk(t["reload_empty" if empty else "reload"])
            L = r.length
            tilt(r, 0.3, L - 0.5, (-20, -80, -10), (0, 0, -12))
            shells = 4
            for k in range(shells):
                s0 = 0.45 + k * ((L - 1.4 - (0.6 if empty else 0)) / shells)
                r.cue(s0 + 0.3, "shell_in")
                r.rest("shell", "position", s0)
                r.key("shell", "position", s0 + 0.02, (0, -2, 16))
                r.key("shell", "position", s0 + 0.3, (0, -2, 8))
                r.rest("shell", "position", s0 + 0.45)
                # the shooting hand thumbs each shell into the loading port
                r.rest("hand_r", "position", s0)
                r.key("hand_r", "position", s0 + 0.15, (0, 6, 4))
                r.rest("hand_r", "position", s0 + 0.4)
            rack(r, "pump", L - 0.8, 11, 0.12, 0.06, 0.12)
            out["reload_empty" if empty else "reload"] = r
        j = mk(t["jam"])
        tilt(j, 0.12, t["jam"] - 0.25, (-10, -30, -6), (0, 0, -6))
        rack(j, "pump", 0.35, 11, 0.12, 0.1, 0.12)
        rack(j, "pump", 0.85, 11, 0.1, 0.05, 0.1)
        out["jam"] = j
        mf = mk(t["malfunction"])
        tilt(mf, 0.2, t["malfunction"] - 0.35, (-20, -80, -10), (0, 0, -12))
        rack(mf, "pump", 0.35, 11, 0.12, 0.6, 0.12)
        mf.rest("shell", "position", 0.4)
        mf.key("shell", "position", 0.6, (0, 2, -6))
        mf.key("shell", "position", 0.8, (0, 0, -16))
        mf.rest("shell", "position", 0.82)
        mf.key("shell", "position", 1.4, (0, -2, 16))
        mf.key("shell", "position", 1.7, (0, -2, 8))
        mf.rest("shell", "position", 1.9)
        rack(mf, "pump", 2.2, 11)
        out["malfunction"] = mf

    elif family == "bolt":
        def bolt_cycle(a, t0, eject=True):
            a.cue(t0 + 0.04, "bolt_open")
            if eject:
                a.cue(t0 + 0.28, "eject")
            a.cue(t0 + 0.46, "bolt_close")
            a.rest("bolt", "rotation", t0)
            a.key("bolt", "rotation", t0 + 0.12, (0, -65, 0))
            a.rest("bolt", "position", t0 + 0.14)
            a.key("bolt", "position", t0 + 0.28, (0, -12, 0))
            a.key("bolt", "position", t0 + 0.34, (0, -12, 0))
            a.rest("bolt", "position", t0 + 0.48)
            a.key("bolt", "rotation", t0 + 0.5, (0, -65, 0))
            a.rest("bolt", "rotation", t0 + 0.6)
            # the shooting hand leaves the grip for the bolt knob and comes back
            if "knob" in pts:
                k = delta(pts["grip"], pts["knob"])
                a.rest("hand_r", "position", t0 - 0.12)
                a.key("hand_r", "position", t0, k)
                a.key("hand_r", "position", t0 + 0.12, (k[0], k[1], k[2] - 3))
                a.key("hand_r", "position", t0 + 0.28, (k[0], k[1] - 12, k[2] - 3))
                a.key("hand_r", "position", t0 + 0.48, (k[0], k[1], k[2] - 3))
                a.key("hand_r", "position", t0 + 0.6, k)
                a.rest("hand_r", "position", t0 + 0.75)

        fire = mk(t["fire"])
        recoil(fire, 14, 5)
        bolt_cycle(fire, 0.4)
        out["fire"] = fire
        for empty in (False, True):
            r = mk(t["reload_empty" if empty else "reload"])
            L = r.length
            tilt(r, 0.25, L - 0.4, cant, lift)
            r.rest("bolt", "rotation", 0.3)
            r.key("bolt", "rotation", 0.42, (0, -65, 0))
            r.key("bolt", "rotation", L - 0.9, (0, -65, 0))
            r.rest("bolt", "rotation", L - 0.8)
            r.rest("bolt", "position", 0.45)
            r.key("bolt", "position", 0.6, (0, -12, 0))
            r.key("bolt", "position", L - 1.1, (0, -12, 0))
            r.rest("bolt", "position", L - 0.95)
            mag_swap(r, 0.8, L * 0.55, 22)
            hand_mag(r, pts, 0.8, L * 0.55, 22)
            out["reload_empty" if empty else "reload"] = r
        j = mk(t["jam"])
        tilt(j, 0.15, t["jam"] - 0.3, (-10, -35, -6), (0, 0, -6))
        bolt_cycle(j, 0.35)
        bolt_cycle(j, 0.95)
        out["jam"] = j
        mf = mk(t["malfunction"])
        L = mf.length
        tilt(mf, 0.2, L - 0.35, cant, lift)
        mf.rest("bolt", "rotation", 0.3)
        mf.key("bolt", "rotation", 0.42, (0, -65, 0))
        mf.key("bolt", "rotation", L - 0.85, (0, -65, 0))
        mf.rest("bolt", "rotation", L - 0.75)
        mf.rest("bolt", "position", 0.45)
        mf.key("bolt", "position", 0.6, (0, -12, 0))
        mf.key("bolt", "position", L - 1.0, (0, -12, 0))
        mf.rest("bolt", "position", L - 0.85)
        mag_swap(mf, 1.0, L * 0.62, 22)
        hand_mag(mf, pts, 1.0, L * 0.62, 22)
        out["malfunction"] = mf

    elif family == "launcher_rear":  # Carl Gustaf: swing the venturi open, a round in from behind, close it
        fire = mk(t["fire"])
        recoil(fire, 7, 6)
        out["fire"] = fire
        for empty in (False, True):
            r = mk(t["reload_empty" if empty else "reload"])
            L = r.length
            tilt(r, 0.3, L - 0.5, (12, -20, -8), (0, 6, -4))
            r.cue(0.45, "bolt_open")
            r.cue(2.1, "rocket_load")
            r.cue(L - 0.9, "bolt_close")
            r.rest("breech", "rotation", 0.4)
            r.key("breech", "rotation", 0.75, (0, 0, -95))
            r.key("breech", "rotation", L - 1.0, (0, 0, -95))
            r.rest("breech", "rotation", L - 0.65)
            r.rest("rocket", "scale", 0.0, 0.8)
            r.key("rocket", "scale", 0.85, (0, 0, 0))
            r.key("rocket", "scale", 1.5, (0, 0, 0))
            r.rest("rocket", "scale", 1.55)
            r.rest("rocket", "position", 0.0, 0.8)
            r.key("rocket", "position", 0.85, (0, -60, 0))
            r.key("rocket", "position", 1.55, (0, -60, 0))
            r.key("rocket", "position", 2.1, (0, -24, 0))
            r.rest("rocket", "position", 2.6)
            # the support hand carries the round in from behind
            back = delta(pts["support"], (-40, 22, 0))
            r.rest("hand_l", "position", 0.6)
            r.key("hand_l", "position", 0.9, (back[0], back[1], back[2] + 24))
            r.key("hand_l", "position", 1.55, (back[0], back[1] - 20, back[2]))
            r.key("hand_l", "position", 2.6, back)
            r.rest("hand_l", "position", L - 0.5)
            out["reload_empty" if empty else "reload"] = r
        for action in ("jam", "malfunction"):
            a = mk(t[action])
            L = a.length
            tilt(a, 0.3, L - 0.5, (10, -18, -6), (0, 5, -3))
            a.rest("breech", "rotation", 0.5)
            a.key("breech", "rotation", 0.8, (0, 0, -95))
            a.key("breech", "rotation", L - 1.0, (0, 0, -95))
            a.rest("breech", "rotation", L - 0.7)
            a.rest("rocket", "position", 0.9)
            a.key("rocket", "position", 1.2, (0, -14, 0))
            a.key("rocket", "position", L - 1.4, (0, -14, 0))
            a.rest("rocket", "position", L - 1.1)
            out[action] = a

    elif family == "revolver_gl":  # M32 MGL: the cylinder turns a chamber per shot; reloads open the breech, six rounds in
        opened = BREECH_OPEN.get(gun, (0, 0, -40))
        fire = mk(t["fire"])
        recoil(fire, 6, 4)
        fire.rest("cylinder", "rotation", 0.05)
        fire.key("cylinder", "rotation", min(fire.length, 0.35), (0, 60, 0))  # six-fold: 60 degrees looks like rest
        out["fire"] = fire
        for empty in (False, True):
            r = mk(t["reload_empty" if empty else "reload"])
            L = r.length
            tilt(r, 0.3, L - 0.5, (10, -24, -10), (0, 6, -6))
            r.cue(0.45, "bolt_open")
            r.rest("breech", "rotation", 0.4)
            r.key("breech", "rotation", 0.8, opened)
            r.key("breech", "rotation", L - 1.0, opened)
            r.rest("breech", "rotation", L - 0.7)
            # spent cases out, then six rounds in, the cylinder turned a chamber after each
            r.cue(0.9, "casing_shell")
            for i in range(6):
                tt = 1.3 + i * (L - 2.6) / 6
                r.cue(tt + 0.15, "shell_in")
                r.key("cylinder", "rotation", tt, (0, 60 * i, 0))
                r.key("cylinder", "rotation", tt + 0.2, (0, 60 * (i + 1), 0))
            r.rest("cylinder", "rotation", L - 0.95)
            r.cue(L - 0.75, "bolt_close")
            near = delta(pts["support"], (-30, 10, 6))
            r.rest("hand_l", "position", 0.9)
            for i in range(6):
                tt = 1.3 + i * (L - 2.6) / 6
                r.key("hand_l", "position", tt - 0.15, (near[0], near[1] - 10, near[2] + 10))
                r.key("hand_l", "position", tt + 0.1, near)
            r.rest("hand_l", "position", L - 0.9)
            out["reload_empty" if empty else "reload"] = r
        for action in ("jam", "malfunction"):  # a misfire: open, turn the cylinder past the bad round, close
            a = mk(t[action])
            L = a.length
            tilt(a, 0.3, L - 0.5, (8, -18, -6), (0, 4, -4))
            a.rest("breech", "rotation", 0.4)
            a.key("breech", "rotation", 0.7, opened)
            a.key("breech", "rotation", L - 0.9, opened)
            a.rest("breech", "rotation", L - 0.65)
            a.rest("cylinder", "rotation", 0.8)
            a.key("cylinder", "rotation", 1.1, (0, 60, 0))
            a.cue(0.4, "bolt_open")
            a.cue(L - 0.7, "bolt_close")
            out[action] = a

    elif family == "launcher_front":  # RPG-7: a new rocket pushed into the muzzle
        fire = mk(t["fire"])
        recoil(fire, 8, 5)
        out["fire"] = fire
        for empty in (False, True):
            r = mk(t["reload_empty" if empty else "reload"])
            L = r.length
            tilt(r, 0.3, L - 0.5, (10, -30, -10), (0, 8, -6))
            r.cue(1.9, "rocket_load")
            r.rest("rocket", "scale", 0.0, 0.45)
            r.key("rocket", "scale", 0.5, (0, 0, 0))
            r.key("rocket", "scale", 1.35, (0, 0, 0))
            r.rest("rocket", "scale", 1.4)
            r.key("rocket", "position", 0.0, (0, 0, 0))
            r.key("rocket", "position", 0.5, (0, 0, 0))
            r.key("rocket", "position", 1.4, (0, 40, 6))
            r.key("rocket", "position", 2.0, (0, 16, 0))
            r.rest("rocket", "position", 2.5)
            front = delta(pts["support"], (44, 20, 0))
            r.rest("hand_l", "position", 0.4)
            r.key("hand_l", "position", 0.8, (front[0], front[1], front[2] + 24))
            r.key("hand_l", "position", 1.4, (front[0], front[1] + 40, front[2] + 6))
            r.key("hand_l", "position", 2.0, (front[0], front[1] + 16, front[2]))
            r.key("hand_l", "position", 2.5, front)
            r.rest("hand_l", "position", L - 0.5)
            out["reload_empty" if empty else "reload"] = r
        for action in ("jam", "malfunction"):
            a = mk(t[action])
            L = a.length
            tilt(a, 0.3, L - 0.5, (8, -25, -8), (0, 6, -4))
            a.rest("rocket", "position", 0.6)
            a.key("rocket", "position", 0.9, (0, 10, 0))
            a.key("rocket", "position", L * 0.6, (0, 10, 0))
            a.rest("rocket", "position", L * 0.6 + 0.3)
            out[action] = a
    for anim in out.values():
        follow_gun(anim, pts, pump="pump" in bones)
    return out


KNOB = {"m24": (-7.3, 9.7, -9.3)}  # bolt knobs measured on the models (f, u, s)
# How the M32's breech swings open for reloading (bone rotation), from its model.
BREECH_OPEN = {"m32": (0, 65, 0)}  # the M32's front frame turns 65 degrees about the top strut
# Guns whose animation family is not the one their model names.
FAMILY = {"m32": "revolver_gl"}


def points(g):
    """Key points of a held gun (f, u, s): grip, support hand, magazine bottom, charging handle, slide, bolt knob."""
    from kit import GRIP

    def gf(p):
        return (p[1] - GRIP[1], GRIP[2] - p[2], p[0] - GRIP[0])

    pts = {"grip": (-1.0, -3.0, 0.0)}
    if "hand_l" in g.bones:
        pts["support"] = gf(g.bones["hand_l"].pivot)
    else:
        pts["support"] = (30.0, 6.0, 0.0)
    mag = [c for b in g.model.bones if b.name == "def_mag" for c in b.cubes if getattr(c, "ext", None)]
    if mag:
        pts["mag"] = (sum((c.ext[0] + c.ext[1]) / 2 for c in mag) / len(mag), min(c.ext[2] for c in mag) + 1, 0.0)
    else:
        pts["mag"] = (pts["support"][0] - 20, pts["support"][1] - 6, 0.0)
    for part, key in (("charging_handle", "handle"), ("slide", "slide"), ("bolt", "knob")):
        if part in g.bones:
            p = gf(g.bones[part].pivot)
            pts[key] = p if part != "slide" else (p[0] - 8, p[1] + 2, p[2])
    if "handle" not in pts and "bolt" in g.bones:
        pts["handle"] = gf(g.bones["bolt"].pivot)
    if g.key in KNOB:
        pts["knob"] = KNOB[g.key]
    elif "knob" in pts:
        k = pts["knob"]
        pts["knob"] = (k[0] + 2, k[1], k[2] - 8)  # the knob stands out to the right
    return pts


# ------------------------------------------------------------------ controllers and wiring

def controllers(ns):
    """The controllers every gun shares: actions (from frontline:act) and fire (from frontline:shot)."""
    act = f"q.property('{ns}:act')"
    shot = f"q.property('{ns}:shot')"
    states = {"idle": {"transitions": [{name: f"{act} == {v}"} for name, v in ACTIONS.items()]}}
    for name, v in ACTIONS.items():
        states[name] = {"animations": [name],
                        "transitions": [{"idle": f"{act} == 0"}] + [{o: f"{act} == {ov}"} for o, ov in ACTIONS.items() if o != name],
                        "blend_transition": 0.12}
    fire_states = {"default": {"transitions": [{f"q{k}": f"{shot} == {k}"} for k in range(SHOT_STATES)]}}
    for k in range(SHOT_STATES):
        others = [{f"f{j}": f"{shot} == {j}"} for j in range(SHOT_STATES) if j != k]
        fire_states[f"q{k}"] = {"transitions": others}
        fire_states[f"f{k}"] = {"animations": ["fire"], "transitions": others}
    return {
        f"controller.animation.{ns}.gun.actions": {"initial_state": "idle", "states": states},
        f"controller.animation.{ns}.gun.fire": {"initial_state": "default", "states": fire_states},
    }


CUES: dict[str, dict[str, list[tuple[int, str]]]] = {}  # gun -> action -> [(tick, sound)], for gundata.js


def attachable_animations(ns, models):
    """Animation JSON for every gun: {name: animation} and, per gun, {short name: animation name}. Also fills CUES."""
    anims, names = {}, {}
    for gun in TIMING:
        g = models[gun]
        built = build(gun, g.anim, set(g.bones), points(g))
        names[gun] = {}
        CUES[gun] = {}
        for action, a in built.items():
            name = f"animation.{ns}.gun.{gun}.{action}"
            anims[name] = a.json()
            names[gun][action] = name
            CUES[gun][action] = sorted(set(a.cues))
    return anims, names


def player_animations(ns):
    """Third-person arm motions the scripts play on the player (zero in first person)."""
    fp = "(1.0 - v.is_first_person)"

    def arms(length, keys):
        bones = {}
        for bone, frames in keys.items():
            bones[bone] = {"rotation": {str(t): [f"({v[0]}) * {fp}", f"({v[1]}) * {fp}", f"({v[2]}) * {fp}"]
                                        for t, v in frames.items()}}
        return {"loop": False, "animation_length": length, "bones": bones}

    return {
        f"animation.{ns}.player.reload": arms(2.0, {
            "leftArm": {0.0: (0, 0, 0), 0.3: (45, -25, 0), 0.9: (55, -30, 0), 1.3: (20, -10, 0), 1.6: (0, 15, 0), 2.0: (0, 0, 0)},
            "rightArm": {0.0: (0, 0, 0), 0.3: (-8, 6, 0), 1.6: (-8, 6, 0), 2.0: (0, 0, 0)},
        }),
        f"animation.{ns}.player.rack": arms(1.2, {
            "leftArm": {0.0: (0, 0, 0), 0.25: (-10, 30, 0), 0.5: (-5, 45, 0), 0.7: (-10, 30, 0), 1.2: (0, 0, 0)},
            "rightArm": {0.0: (0, 0, 0), 0.2: (-6, 8, 0), 1.0: (-6, 8, 0), 1.2: (0, 0, 0)},
        }),
    }
