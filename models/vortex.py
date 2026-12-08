"""
The vortex behind Dracula's final form in the prologue (ST/ST0; sotn-decomp
src/st/st0/e_bg_vortex.c, EntityBackgroundVortex).

A tunnel built in code: 16 rings of 16 points, ring j of radius 0x60 + 0x1C j at depth
4 SquareRoot0(0x120 j), each turned 0x80 j further (the twist). Between rings, 15 x 16 GT4s
show one 64 x 64 tile (page 0x16, palette 0x19E: the game sets a 64 x 64 texture window
over u 0x40..0x80, so the tile at the page's corner repeats; v scrolls 2 a frame), tinted by
ring: brightness 0x10 + 0x28 j up to 0xA0, blue = brightness, red = green = half of it, every
other ring a third as bright; then depth-cued to black (SetFogNear(0x128, 0xC0), DPCS), here as
the tunnel sits at rest.

The game looks into it from 0xC0 + 0xD0 in front of the camera, turned (0x5F0, 0xB0, 0) and
spinning -4 a frame about its own axis (later also wobbling). Exported in camera space, the
tunnel's node at its centre, with one looping animation, spin (1024 frames).
"""
import math

import numpy as np

from model import Clip, Model
from psx import rot_matrix
from sotngfx import VramBuilder

TPAGE, CLUT = 0x16, 0x19E
TRANS = np.array([0, 0, 0xC0 + 0xD0])
TILT = (0x5F0, 0xB0)
H = 0xC0


def _rc(a):
    return int(round(math.cos(a * 2 * math.pi / 4096) * 4096))


def _rs(a):
    return int(round(math.sin(a * 2 * math.pi / 4096) * 4096))


def rip(files, opts):
    if not files.exists("ST/ST0/ST0.BIN"):
        return []
    vb = VramBuilder(files)
    vb.init_game(richter=True)
    vb.load_stage("ST", "ST0", **opts.get("ST0", {}))
    vb.finish()
    m = Model("Prologue_Vortex", "Prologue_Vortex",
              "prologue: the vortex behind Dracula's final form (camera space)")
    pts, bright = [], []
    size, angle, b = 0x60, 0, 0x10
    for j in range(16):
        z = math.isqrt(j * 0x120) * 4
        pts.append([((size * _rc(angle + i * 0x100)) >> 12, (size * _rs(angle + i * 0x100)) >> 12, z)
                    for i in range(16)])
        bright.append(b)
        angle += 0x80
        size += 0x1C
        b = min(b + 0x28, 0xA0)
    tint = []
    for j in range(16):
        d = (j & 1) * 2 + 1
        tint.append(((bright[j] // 2) // d, (bright[j] // 2) // d, bright[j] // d))
    r0 = rot_matrix(TILT[0], TILT[1], 0)
    dqa = -((0x128 * 0x140) // H)                  # C division truncates towards 0

    def cued(p, c):
        sz = (r0 @ p + TRANS)[2]
        div = min(H * 0x10000 / max(sz, 1), 0x1FFFF)
        ir0 = int(np.clip((0x1400000 + dqa * div) / 4096, 0, 0x1000))
        return tuple(int(x - x * ir0 / 4096) for x in c)

    uv = [(0, 0), (64, 0), (0, 64), (64, 64)]
    for j in range(15):
        for i in range(16):
            q = [np.array(pts[j][i], float), np.array(pts[j][(i + 1) & 15], float),
                 np.array(pts[j + 1][i], float), np.array(pts[j + 1][(i + 1) & 15], float)]
            col = [cued(q[0], tint[j]), cued(q[1], tint[j]), cued(q[2], tint[j + 1]), cued(q[3], tint[j + 1])]
            m.quad("vortex", [r0 @ p + TRANS for p in q], uv, tpage=TPAGE, clut=CLUT, col=col,
                   two_sided=True)
    m.pivots["vortex"] = TRANS
    c = Clip("spin", 1024)
    inv = r0.T
    c.track("vortex", t=np.tile(TRANS, (1024, 1)),
            r=[rot_matrix(TILT[0], TILT[1], -4 * (t + 1)) @ inv for t in range(1024)])
    m.clips.append(c)
    return [(m, vb)]
