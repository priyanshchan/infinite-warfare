#!/usr/bin/env python3
"""Synthesises every sound effect of the add-on (numpy -> wav -> ogg via ffmpeg).

Nothing is sampled: each sound is built from noise, oscillators and filters below, so the
output is original and re-running gives the same files.
Usage:  python3 tools/gen/audio.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

from defs import LOUD_SOUNDS, NS, RP, SOUNDS

SR = 32000


def t_(dur):
    return np.arange(int(SR * dur)) / SR


def noise(n, seed):
    return np.random.default_rng(seed).uniform(-1.0, 1.0, n)


def filt(x, lo=None, hi=None, order=2):
    """Zero-phase band filter in the frequency domain."""
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    gain = np.ones_like(f)
    if hi:
        gain /= np.sqrt(1 + (f / hi) ** (2 * order))
    if lo:
        with np.errstate(divide="ignore"):
            gain /= np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** (2 * order))
    return np.fft.irfft(spec * gain, len(x))


def decay(n, seconds):
    return np.exp(-np.arange(n) / SR / seconds)


def swell(n, attack, release):
    t = np.arange(n) / SR
    total = n / SR
    return np.clip(t / max(attack, 1e-4), 0, 1) * np.clip((total - t) / max(release, 1e-4), 0, 1)


def osc(freq, n, kind="sine"):
    f = np.broadcast_to(np.asarray(freq, float), (n,))
    phase = np.cumsum(f) / SR
    if kind == "saw":
        return 2 * (phase % 1.0) - 1
    if kind == "square":
        return np.sign(np.sin(2 * np.pi * phase))
    return np.sin(2 * np.pi * phase)


def place(out, x, at):
    i = int(at * SR)
    end = min(len(out), i + len(x))
    out[i:end] += x[: end - i]
    return out


def echo(x, delays=((0.11, 0.35), (0.23, 0.2), (0.41, 0.1))):
    out = x.copy()
    for d, g in delays:
        i = int(d * SR)
        if i < len(x):
            out[i:] += x[: len(x) - i] * g
    return out


def pad(x, seconds):
    return np.concatenate([x, np.zeros(int(seconds * SR))])


def norm(x, peak=0.8):
    m = np.max(np.abs(x)) or 1.0
    return x / m * peak


# ---------------------------------------------------------------- weapons

def gunshot(seed, body_hz, crack_decay, boom_decay, tail, lowpass):
    n = int(SR * (0.25 + tail))
    crack = filt(noise(n, seed), 400, lowpass) * decay(n, crack_decay)
    boom = osc(body_hz * (1 + 2 * decay(n, 0.01)), n) * decay(n, boom_decay) * 0.9
    rumble = filt(noise(n, seed + 1), 30, 400) * decay(n, tail / 2.5) * 0.6
    x = crack + boom + rumble
    x[: int(0.002 * SR)] *= np.linspace(0, 1, int(0.002 * SR))
    return echo(np.tanh(x * 2.2), ((0.09, 0.3), (0.21, 0.18), (0.38, 0.1), (0.6, 0.05)))


def s_pistol():
    return gunshot(1, 150, 0.025, 0.05, 0.45, 7500)


def s_smg():
    return gunshot(11, 170, 0.02, 0.035, 0.3, 8000)


def s_assault_rifle():
    return gunshot(12, 120, 0.03, 0.06, 0.6, 7000)


def s_lmg():
    return gunshot(13, 100, 0.035, 0.08, 0.7, 6000)


def s_shotgun():
    shot = gunshot(2, 80, 0.06, 0.12, 0.7, 4000)
    out = pad(shot, 0.4)
    place(out, s_click(4, 2200) * 0.6, 0.62)
    place(out, filt(noise(int(0.08 * SR), 5), 800, 3000) * decay(int(0.08 * SR), 0.02) * 0.5, 0.66)
    place(out, s_click(6, 1800) * 0.7, 0.78)
    return out


def s_sniper():
    return gunshot(3, 95, 0.03, 0.1, 1.4, 8500)


def s_heavy_pistol():  # .45 ACP: a deeper, rounder thump
    return gunshot(21, 110, 0.03, 0.07, 0.55, 6000)


def s_ak47():  # 7.62x39: a harsher, lower bark than the 5.56
    return gunshot(22, 105, 0.034, 0.075, 0.65, 6200)


def s_dmr():  # 7.62x54R semi-auto: a loud crack with a long tail
    return gunshot(23, 100, 0.03, 0.09, 1.1, 8000)


def s_suppressed():  # through a suppressor: a muffled thud and the action cycling
    n = int(SR * 0.35)
    thud = filt(noise(n, 24), 80, 1400) * decay(n, 0.03)
    pop = osc(140, n) * decay(n, 0.02) * 0.6
    x = np.tanh((thud + pop) * 1.6)
    place(x, s_click(25, 2600) * 0.35, 0.03)
    return x


def s_attach():  # an attachment clicking onto a rail
    out = np.zeros(int(SR * 0.3))
    place(out, filt(noise(int(0.05 * SR), 26), 600, 4000) * decay(int(0.05 * SR), 0.01) * 0.6, 0.0)
    place(out, s_click(27, 2800), 0.09)
    place(out, s_click(28, 3400) * 0.8, 0.16)
    return out


def s_bullet_crack():  # a supersonic round passing close by
    n = int(SR * 0.12)
    x = filt(noise(n, 29), 1500, None) * decay(n, 0.006)
    return x + osc(4200, n) * decay(n, 0.004) * 0.3


def s_click(seed=7, ping=3200):
    n = int(0.06 * SR)
    tick = filt(noise(n, seed), 2000, None) * decay(n, 0.003)
    ring = osc(ping, n) * decay(n, 0.012) * 0.4
    return tick + ring


def s_dry_fire():
    return s_click(8, 2800)


def s_reload():
    out = np.zeros(int(0.95 * SR))
    place(out, s_click(9, 2600), 0.0)
    slide = filt(noise(int(0.14 * SR), 10), 1500, 5000) * swell(int(0.14 * SR), 0.02, 0.05) * 0.4
    place(out, slide, 0.12)
    clunk = osc(220, int(0.1 * SR)) * decay(int(0.1 * SR), 0.02) * 0.6
    place(out, clunk, 0.42)
    place(out, s_click(11, 1900), 0.42)
    place(out, s_click(12, 2400), 0.72)
    place(out, slide * 0.8, 0.75)
    place(out, s_click(13, 3000), 0.88)
    return out


def boom(seed, seconds, low, crack_hi):
    n = int(SR * seconds)
    body = filt(noise(n, seed), 20, low) * decay(n, seconds / 4) * 1.6
    thump = osc(45 * (1 + 3 * decay(n, 0.03)), n) * decay(n, 0.25)
    crack = filt(noise(n, seed + 1), 500, crack_hi) * decay(n, 0.05) * 0.8
    debris = filt(noise(n, seed + 2), 1500, 6000) * decay(n, seconds / 3) * 0.15 * (np.random.default_rng(seed).random(n) < 0.05)
    x = np.tanh((body + thump + crack + debris) * 2.4)
    x[: int(0.003 * SR)] *= np.linspace(0, 1, int(0.003 * SR))
    return echo(x, ((0.18, 0.3), (0.4, 0.18), (0.75, 0.1)))


def s_explosion():
    return boom(20, 2.4, 300, 4000)


def s_tank_fire():
    out = boom(21, 2.0, 220, 3000)
    place(out, s_click(22, 900) * 0.8, 1.2)
    place(out, osc(180, int(0.2 * SR)) * decay(int(0.2 * SR), 0.05) * 0.5, 1.25)
    return out


def s_autocannon():
    """A 30 mm round: a short, deep blast with a hard crack, and the breech cycling."""
    out = boom(23, 0.9, 380, 5200) * 0.9
    place(out, s_click(24, 1400) * 0.6, 0.11)
    return out


def s_gl_fire():
    """A 40 mm grenade launcher: the hollow 'thump' of the low-pressure round, and the breech."""
    out = boom(25, 0.6, 180, 1200) * 0.55
    place(out, s_click(26, 1100) * 0.5, 0.08)
    return out


def s_rocket_launch():
    n = int(SR * 1.6)
    t = np.arange(n) / SR
    whoosh = filt(noise(n, 23), 300, 2500) * swell(n, 0.02, 1.2) * (1 - 0.5 * t / 1.6)
    thump = osc(70, n) * decay(n, 0.08) * 1.2
    return np.tanh((whoosh * 1.4 + thump) * 1.5)


def s_grenade_pin():
    out = np.zeros(int(0.5 * SR))
    place(out, osc(4200, int(0.2 * SR)) * decay(int(0.2 * SR), 0.05) * 0.5, 0.0)
    place(out, s_click(24, 3600), 0.0)
    place(out, s_click(25, 2000) * 0.8, 0.25)
    return out


def tone(freq, seconds, kind="sine", bright=0.3):
    n = int(SR * seconds)
    x = osc(freq, n, kind) * (1 - bright) + osc(freq * 2, n) * bright
    return x * decay(n, seconds / 2.5) * swell(n, 0.005, 0.05)


def s_hitmarker():
    n = int(0.08 * SR)
    return (osc(1900, n) * 0.6 + filt(noise(n, 30), 3000, None) * 0.4) * decay(n, 0.015)


def s_kill():
    out = np.zeros(int(0.45 * SR))
    place(out, tone(1320, 0.18), 0.0)
    place(out, tone(1760, 0.3), 0.09)
    return out


def jingle(notes, step=0.12, kind="square"):
    out = np.zeros(int(SR * (step * len(notes) + 0.6)))
    for i, f in enumerate(notes):
        place(out, filt(tone(f, 0.45, kind, 0.2), None, 3500), i * step)
    return out


def s_capture():
    return jingle([523, 659, 784, 1046])


def s_capture_lost():
    return jingle([784, 622, 523, 392], 0.14)


def s_alarm():
    n = int(SR * 3.5)
    t = np.arange(n) / SR
    freq = 520 + 380 * (0.5 - 0.5 * np.cos(2 * np.pi * t / 1.75))
    x = osc(freq, n) + 0.35 * osc(freq * 2, n) + 0.15 * osc(freq * 3.01, n)
    return x * swell(n, 0.2, 0.6)


def s_battle_start():
    n = int(SR * 3.5)
    x = osc(110, n, "saw") + 0.7 * osc(165, n, "saw") + 0.4 * osc(220.5, n, "saw")
    x = filt(x, 60, 1400)
    return echo(np.tanh(x * 1.3) * swell(n, 0.4, 1.4), ((0.3, 0.3), (0.7, 0.15)))


def brass(freq, seconds):
    n = int(SR * seconds)
    x = osc(freq, n, "saw") + 0.5 * osc(freq * 1.005, n, "saw")
    return filt(x, 80, 2200) * swell(n, 0.04, seconds * 0.4)


def s_victory():
    out = np.zeros(int(SR * 2.6))
    for i, (f, d) in enumerate(((392, 0.2), (523, 0.2), (659, 0.2), (784, 1.3))):
        place(out, brass(f, d + 0.3), i * 0.2)
        if i == 3:
            place(out, brass(523, 1.6) * 0.6, 0.6)
            place(out, brass(659, 1.6) * 0.5, 0.6)
    return echo(out, ((0.25, 0.25),))


def s_defeat():
    out = np.zeros(int(SR * 2.8))
    for i, f in enumerate((392, 370, 349, 262)):
        place(out, brass(f, 0.9 if i < 3 else 1.6), i * 0.45)
    return echo(out, ((0.3, 0.25),))


def s_radio():
    n = int(SR * 1.4)
    t = np.arange(n) / SR
    static = filt(noise(n, 40), 500, 4500) * (0.6 + 0.4 * (filt(noise(n, 41), None, 12) > 0))
    beeps = osc(1000, n) * ((t > 0.5) & (t < 0.62) | (t > 0.75) & (t < 0.87)) * 0.5
    return (static * 0.7 + beeps) * swell(n, 0.03, 0.2)


def s_heal():
    out = np.zeros(int(SR * 1.0))
    for i, f in enumerate((880, 1109, 1319, 1760)):
        place(out, tone(f, 0.5, "sine", 0.1) * 0.5, i * 0.07)
    return out


def s_resupply():
    out = np.zeros(int(SR * 0.9))
    rng = np.random.default_rng(50)
    for i in range(7):
        m = int(rng.uniform(0.03, 0.08) * SR)
        part = filt(noise(m, 51 + i), rng.uniform(400, 1500), rng.uniform(2500, 6000)) * decay(m, 0.02)
        place(out, part * rng.uniform(0.4, 1.0), rng.uniform(0, 0.5))
    place(out, s_click(60, 1500), 0.6)
    place(out, s_click(61, 2100), 0.7)
    return out


def s_repair():
    out = np.zeros(int(SR * 0.8))
    for i in range(5):
        place(out, s_click(70 + i, 1200 + 300 * (i % 2)) * 0.9, i * 0.13)
    hiss = filt(noise(int(0.6 * SR), 79), 2500, 8000) * swell(int(0.6 * SR), 0.05, 0.2) * 0.25
    place(out, hiss, 0.1)
    return out


def s_click_ui():
    return s_click(90, 2400)


def s_engine():
    n = int(SR * 0.6)
    t = np.arange(n) / SR
    x = osc(48 * (1 + 0.05 * np.sin(2 * np.pi * 9 * t)), n, "saw") * (0.7 + 0.3 * osc(14, n))
    x = filt(x + 0.2 * noise(n, 95), 30, 500)
    return x * swell(n, 0.08, 0.15)


# ---------------------------------------------------------------- per-gun reports, actions, casings

# Each gun's report: (body Hz, crack decay, boom decay, tail seconds, lowpass Hz, action click), three takes each.
REPORTS = {
    "glock17": (160, 0.022, 0.045, 0.45, 8000, 3100), "m1911": (112, 0.03, 0.07, 0.55, 6200, 2500),
    "deagle": (88, 0.04, 0.12, 0.95, 6000, 2200), "mp5": (175, 0.02, 0.035, 0.3, 8000, 3300),
    "ump45": (140, 0.024, 0.042, 0.35, 7000, 2900), "p90": (205, 0.018, 0.03, 0.35, 9000, 3500),
    "vector": (150, 0.02, 0.036, 0.3, 7400, 3200), "m4a1": (120, 0.03, 0.06, 0.6, 7000, 2800),
    "hk416": (126, 0.028, 0.055, 0.6, 7300, 2850), "ak47": (105, 0.034, 0.075, 0.65, 6200, 2400),
    "ak74": (116, 0.03, 0.062, 0.6, 7600, 2650), "scar_h": (98, 0.036, 0.085, 0.8, 6600, 2300),
    "m249": (102, 0.035, 0.08, 0.7, 6000, 2500), "pkm": (94, 0.037, 0.088, 0.78, 5900, 2300),
    "svd": (100, 0.03, 0.09, 1.1, 8000, 2400), "m24": (98, 0.03, 0.1, 1.2, 8200, 0),
    "awm": (92, 0.032, 0.11, 1.4, 8400, 0), "barrett": (68, 0.05, 0.17, 1.9, 5800, 1900),
    "rem870": (80, 0.06, 0.12, 0.7, 4000, 0), "saiga12": (85, 0.055, 0.11, 0.6, 4300, 2000),
    "m110": (96, 0.032, 0.09, 1.0, 7600, 2350), "fal": (97, 0.035, 0.085, 0.8, 6500, 2300),
    "bizon": (168, 0.021, 0.037, 0.32, 7800, 3250),
}


def report(key):
    body, crack, boom_, tail, lp, click = REPORTS[key]
    takes = []
    for v in range(3):
        seed = sum(map(ord, key)) * 7 + v * 131
        x = gunshot(seed, body * (1 + (v - 1) * 0.04), crack, boom_, tail, lp * (1 + (v - 1) * 0.03))
        if click:  # the action cycling a moment after the shot
            x = pad(x, 0.05)
            place(x, s_click(seed + 3, click) * 0.25, 0.035 + v * 0.004)
        takes.append(x)
    return takes


def distant(body, tail, lp, seed):
    """A gunshot heard from far off: the crack gone, a low rolling boom with echoes."""
    n = int(SR * (0.3 + tail))
    thump = osc(body * 0.6, n) * decay(n, 0.12)
    roll = filt(noise(n, seed), 40, lp) * decay(n, tail / 2.2)
    x = np.tanh((thump * 0.8 + roll) * 1.5)
    return echo(x, ((0.25, 0.4), (0.55, 0.25), (0.9, 0.12)))


def metal(seed, hz, length=0.07, bright=3500):
    """A short metallic clack: a filtered noise burst and a ring."""
    n = int(length * SR)
    return filt(noise(n, seed), 800, bright) * decay(n, 0.012) + osc(hz, n) * decay(n, 0.02) * 0.4


def scrape(seed, length=0.12):
    n = int(length * SR)
    return filt(noise(n, seed), 1200, 5000) * swell(n, 0.02, 0.04) * 0.5


def s_mag_out():
    out = np.zeros(int(0.35 * SR))
    place(out, s_click(40, 2300), 0.0)  # the release button
    place(out, scrape(41, 0.15), 0.04)  # the magazine sliding out
    return out


def s_mag_in():
    out = np.zeros(int(0.3 * SR))
    place(out, scrape(42, 0.08), 0.0)
    place(out, metal(43, 260, 0.1, 3000) * 1.2, 0.07)  # seated
    place(out, s_click(44, 2700), 0.09)
    return out


def s_bolt_back():
    out = np.zeros(int(0.25 * SR))
    place(out, scrape(45, 0.1), 0.0)
    place(out, metal(46, 420, 0.08), 0.08)
    return out


def s_bolt_forward():
    out = np.zeros(int(0.3 * SR))
    place(out, scrape(47, 0.05), 0.0)
    place(out, metal(48, 330, 0.12, 4000) * 1.3, 0.05)  # slams home
    return out


def s_slide_back():
    out = np.zeros(int(0.2 * SR))
    place(out, scrape(49, 0.07), 0.0)
    place(out, metal(50, 600, 0.05), 0.06)
    return out


def s_slide_forward():
    out = np.zeros(int(0.25 * SR))
    place(out, metal(51, 520, 0.09, 4500) * 1.2, 0.0)
    return out


def s_pump():
    out = np.zeros(int(0.5 * SR))
    place(out, scrape(52, 0.12), 0.0)
    place(out, metal(53, 240, 0.09, 2600), 0.12)  # back
    place(out, scrape(54, 0.1), 0.22)
    place(out, metal(55, 280, 0.1, 2800) * 1.2, 0.32)  # forward
    return out


def s_bolt_open():
    out = np.zeros(int(0.3 * SR))
    place(out, metal(56, 700, 0.05, 5000), 0.0)  # handle lifts
    place(out, scrape(57, 0.14), 0.06)  # drawn back
    return out


def s_bolt_close():
    out = np.zeros(int(0.3 * SR))
    place(out, scrape(58, 0.1), 0.0)
    place(out, metal(59, 380, 0.08, 4200), 0.1)  # locked down
    return out


def s_shell_in():
    out = np.zeros(int(0.2 * SR))
    place(out, filt(noise(int(0.04 * SR), 60), 300, 2000) * decay(int(0.04 * SR), 0.01), 0.0)
    place(out, s_click(61, 1700) * 0.8, 0.05)
    return out


def s_draw():
    n = int(0.4 * SR)
    cloth = filt(noise(n, 62), 300, 3000) * swell(n, 0.08, 0.2) * 0.4
    out = cloth.copy()
    place(out, s_click(63, 2600) * 0.5, 0.25)
    return out


def s_ads():
    n = int(0.25 * SR)
    return filt(noise(n, 64), 250, 2500) * swell(n, 0.05, 0.15) * 0.5


def s_cover():
    out = np.zeros(int(0.35 * SR))
    place(out, metal(65, 300, 0.12, 3000), 0.0)
    place(out, scrape(66, 0.1), 0.1)
    return out


def s_rocket_load():
    out = np.zeros(int(0.6 * SR))
    place(out, filt(noise(int(0.3 * SR), 67), 200, 1500) * swell(int(0.3 * SR), 0.05, 0.1) * 0.6, 0.0)
    place(out, metal(68, 160, 0.15, 1800) * 1.4, 0.32)
    return out


def s_casing():
    takes = []
    for v in range(3):  # brass on hard ground: a bright tink and a bounce or two
        n = int(0.5 * SR)
        x = np.zeros(n)
        for i, (at, g) in enumerate(((0.0, 1.0), (0.11 + v * 0.02, 0.5), (0.2 + v * 0.03, 0.25))):
            hz = 4200 + v * 500 - i * 300
            place(x, (osc(hz, int(0.08 * SR)) + osc(hz * 1.51, int(0.08 * SR)) * 0.5) * decay(int(0.08 * SR), 0.018) * g, at)
        takes.append(x)
    return takes


def s_casing_shell():
    takes = []
    for v in range(3):  # a plastic hull: a dull tock
        n = int(0.35 * SR)
        x = np.zeros(n)
        place(x, filt(noise(int(0.05 * SR), 70 + v), 200, 1800) * decay(int(0.05 * SR), 0.01), 0.0)
        place(x, filt(noise(int(0.04 * SR), 73 + v), 200, 1600) * decay(int(0.04 * SR), 0.01) * 0.4, 0.12 + v * 0.02)
        takes.append(x)
    return takes


def s_distant_light():
    return [distant(160, 0.8, 900, 80 + v) for v in range(3)]


def s_distant_rifle():
    return [distant(110, 1.2, 700, 83 + v) for v in range(3)]


def s_distant_heavy():
    return [distant(70, 1.8, 500, 86 + v) for v in range(3)]


def s_molotov():
    n = int(1.2 * SR)
    glass = filt(noise(int(0.25 * SR), 90), 2500, None) * decay(int(0.25 * SR), 0.05)
    whoosh = filt(noise(n, 91), 80, 1200) * swell(n, 0.08, 0.6)
    x = whoosh * 0.9
    place(x, glass * 1.3, 0.0)
    for k in range(6):
        place(x, osc(3000 + k * 700, int(0.05 * SR)) * decay(int(0.05 * SR), 0.01) * 0.3, 0.01 + k * 0.03)
    return x


def s_fire_burn():
    n = int(1.0 * SR)
    crackle = np.zeros(n)
    rng = np.random.default_rng(92)
    for _ in range(40):
        place(crackle, filt(noise(int(0.01 * SR), int(rng.integers(1, 99999))), 1500, None) * decay(int(0.01 * SR), 0.002) * rng.uniform(0.2, 0.8), rng.uniform(0, 0.98))
    roar = filt(noise(n, 93), 60, 600) * 0.5
    return roar + crackle


def s_ied_beep():
    out = np.zeros(int(0.45 * SR))
    for k in range(3):
        place(out, osc(2200, int(0.06 * SR), "square") * 0.3, k * 0.13)
    return out


BUILDERS = {
    "pistol": s_pistol, "smg": s_smg, "assault_rifle": s_assault_rifle, "lmg": s_lmg, "shotgun": s_shotgun,
    "sniper": s_sniper, "rocket_launch": s_rocket_launch, "explosion": s_explosion, "tank_fire": s_tank_fire,
    "autocannon": s_autocannon, "gl_fire": s_gl_fire, "dry_fire": s_dry_fire, "reload": s_reload, "grenade_pin": s_grenade_pin, "hitmarker": s_hitmarker,
    "kill": s_kill, "capture": s_capture, "capture_lost": s_capture_lost, "alarm": s_alarm,
    "battle_start": s_battle_start, "victory": s_victory, "defeat": s_defeat, "radio": s_radio, "heal": s_heal,
    "resupply": s_resupply, "repair": s_repair, "click": s_click_ui, "engine": s_engine,
    "heavy_pistol": s_heavy_pistol, "ak47": s_ak47, "dmr": s_dmr, "suppressed": s_suppressed, "attach": s_attach,
    "bullet_crack": s_bullet_crack,
    "mag_out": s_mag_out, "mag_in": s_mag_in, "bolt_back": s_bolt_back, "bolt_forward": s_bolt_forward,
    "slide_back": s_slide_back, "slide_forward": s_slide_forward, "pump": s_pump, "bolt_open": s_bolt_open,
    "bolt_close": s_bolt_close, "shell_in": s_shell_in, "draw": s_draw, "ads": s_ads, "cover": s_cover,
    "rocket_load": s_rocket_load, "casing": s_casing, "casing_shell": s_casing_shell,
    "distant_light": s_distant_light, "distant_rifle": s_distant_rifle, "distant_heavy": s_distant_heavy,
    "molotov": s_molotov, "fire_burn": s_fire_burn, "ied_beep": s_ied_beep,
    **{f"fire_{k}": (lambda k=k: report(k)) for k in REPORTS},
}

CATEGORY = {"explosion": "weather", "tank_fire": "hostile", "alarm": "ambient", "battle_start": "ambient",
            "engine": "neutral"}
RANGE = {**{f"fire_{k}": (160.0 if k in ("awm", "barrett", "m24", "svd") else 96.0 if k in ("glock17", "m1911", "mp5", "ump45", "p90", "vector") else 128.0) for k in REPORTS},
         "mag_out": 16.0, "mag_in": 16.0, "bolt_back": 16.0, "bolt_forward": 16.0, "slide_back": 12.0, "slide_forward": 12.0,
         "pump": 20.0, "bolt_open": 16.0, "bolt_close": 16.0, "shell_in": 12.0, "draw": 10.0, "ads": 6.0, "cover": 16.0,
         "rocket_load": 16.0, "casing": 10.0, "casing_shell": 10.0, "distant_light": 16.0, "distant_rifle": 16.0,
         "distant_heavy": 16.0, "molotov": 40.0, "fire_burn": 16.0, "ied_beep": 12.0,
         "heavy_pistol": 80.0, "ak47": 112.0, "dmr": 140.0, "suppressed": 24.0, "bullet_crack": 6.0, "sniper": 160.0, "explosion": 160.0, "tank_fire": 160.0, "autocannon": 140.0, "gl_fire": 64.0, "lmg": 112.0, "assault_rifle": 112.0,
         "shotgun": 96.0, "pistol": 80.0, "smg": 80.0, "rocket_launch": 112.0, "alarm": 160.0,
         "battle_start": 200.0, "engine": 24.0}
VOLUME = {"casing": 0.5, "casing_shell": 0.5, "ads": 0.5, "draw": 0.6, "fire_burn": 0.7, "alarm": 0.6, "click": 0.6, "hitmarker": 0.8, "engine": 0.5, "victory": 0.9, "defeat": 0.9}


def write_wav(path, x):
    data = (np.clip(x, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())


def main():
    assert set(BUILDERS) == set(SOUNDS), set(BUILDERS) ^ set(SOUNDS)
    out = RP / "sounds" / NS
    out.mkdir(parents=True, exist_ok=True)
    have_ffmpeg = shutil.which("ffmpeg") is not None
    defs = {}
    with tempfile.TemporaryDirectory() as tmp:
        for name in SOUNDS:
            made = BUILDERS[name]()
            takes = made if isinstance(made, list) else [made]  # a list: takes picked at random each time
            files = [name] if len(takes) == 1 else [f"{name}_{i + 1}" for i in range(len(takes))]
            for take, fname in zip(takes, files):
                dst = out / f"{fname}.ogg"
                if have_ffmpeg:
                    x = norm(take, 0.9 if name in LOUD_SOUNDS or name.startswith("fire_") else 0.75)
                    wav = Path(tmp) / f"{fname}.wav"
                    write_wav(wav, x)
                    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-c:a", "libvorbis",
                                    "-q:a", "4", str(dst)], check=True)
                elif not dst.exists():
                    raise RuntimeError("ffmpeg is required to encode the sounds")
            defs[f"{NS}.{name}"] = {
                "category": CATEGORY.get(name, "player"),
                "min_distance": 1.0,
                "max_distance": RANGE.get(name, 32.0),
                "sounds": [{"name": f"sounds/{NS}/{f}", "volume": VOLUME.get(name, 1.0), "load_on_low_memory": True}
                           for f in files],
            }
    (RP / "sounds" / "sound_definitions.json").write_text(
        json.dumps({"format_version": "1.20.20", "sound_definitions": defs}, indent=2) + "\n", encoding="utf-8")
    print(f"audio: {len(defs)} sounds")


if __name__ == "__main__":
    main()
