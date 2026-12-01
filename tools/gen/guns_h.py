"""M24 SWS (7.62x51mm, bolt action) and Saiga-12K (12 gauge, box magazine)."""
from __future__ import annotations

from gunbase import *  # noqa: F401,F403
from gunbase import curved_mag, gun, mag_bones


def m24():
    g = gun("m24", "rifle", "bolt")
    g.bevel(-8, 30, 8, 18, -4, 4, OD, 1)
    g.box(-6, 20, 2, 9, -4, 4, OD)
    g.pistol_grip(-6, 2, 3, 15, 6, POLY, angle=18)
    g.part("bolt", 9, 13)
    g.box(5, 13, 11.5, 14.5, -4, -3, STEEL, 2, bone="bolt")
    g.rod(30, 72, 13.5, 0, 2.2, STEEL)
    g.muzzle = (78.0, 13.5)
    mag_bones(g, 13, 2)
    curved_mag(g, 8, 6, 2, [(0, 8), (1, 6), (3, 6)], BLACK)
    g.mag_profile = dict(f0=8, top=2, width=6, segs=[(0, 8), (1, 6), (3, 6)], color=BLACK, kind="rifle")
    g.mount("optic", 8, 19, length=24)
    g.mount("muzzle", 72, 13.5, bore=2.2)
    g.mount("underbarrel", 40, 8, length=14, default=False)
    g.mount("side", 40, 13.5, 4.5, length=10, default=False)
    g.mount("stock", -8, 13)
    g.use("def_stock")
    g.bevel(-40, -8, 4, 18, -4, 4, OD, 1)
    g.use("frame")
    return g


def saiga12():
    g = gun("saiga12", "rifle", "ar")
    g.bevel(-8, 30, 8, 18, -4, 4, BLUED, 1)
    g.box(-6, 20, 2, 9, -4, 4, BLUED)
    g.pistol_grip(-6, 2, 3, 15, 6, POLY, angle=18)
    g.part("bolt", 9, 13)
    g.box(5, 13, 11.5, 14.5, -4, -3, STEEL, 2, bone="bolt")
    g.part("charging_handle", 20, 15, -5)
    g.box(18, 22, 14, 16, -7, -4, BLACK, bone="charging_handle")
    g.rod(30, 72, 13.5, 0, 2.2, STEEL)
    g.muzzle = (78.0, 13.5)
    mag_bones(g, 13, 2)
    curved_mag(g, 8, 6, 2, [(0, 8), (1, 6), (3, 6)], BLACK)
    g.mag_profile = dict(f0=8, top=2, width=6, segs=[(0, 8), (1, 6), (3, 6)], color=BLACK, kind="rifle")
    g.mount("optic", 8, 19, length=24)
    g.mount("muzzle", 72, 13.5, bore=2.2)
    g.mount("underbarrel", 40, 8, length=14, default=False)
    g.mount("side", 40, 13.5, 4.5, length=10, default=False)
    g.mount("stock", -8, 13)
    g.use("def_stock")
    g.bevel(-40, -8, 4, 18, -4, 4, BLUED, 1)
    g.use("frame")
    return g
