"""
Frozen Shade's ice (ST/NO4, Underground Caverns; sotn-decomp src/st/no4/e_frozen_shade.c).
Both are untextured, flat-shaded G4s lit with the GTE (NormalColorCol: one normal per face,
light matrix = the object's own rotation, so the lit colours are those of the object at rest),
drawn additively (DRAW_TPAGE2 | DRAW_TRANSP), every face, so they are exported double-sided.

Frozen_Shade_Crystal  the crystal she turns into before her ice-wind attack (EntityFrozenShade
                      step 3): 18 points (D_us_801828B0), 16 quads (D_us_8018291C), normals
                      D_us_8018295C; colour (32, 48, 64) (where her fade-in stops), colour
                      matrix rows (-0x400, 0x1000, 0x1800), back colour 0x60. It spins +0x20 a
                      frame about Y.
Frozen_Shade_Icicle   the icicles she throws (EntityFrozenShadeIcicle, func_us_801DB1E8):
                      10 points (D_us_80182A64), 8 quads (D_us_80182AA0), normals D_us_80182AC0,
                      scaled (0x7F8, 0x980, 0x7F8) / 0x1000 and coloured (33, 67, 135) as they
                      are once grown (17 frames of +0x78 / -0x80 and +1 / +3 / +7); colour matrix
                      rows (-0x600, 0x600, 0x1000), back colour (0x60, 0x60, 0x80). They spin
                      +0x20 a frame about Y (then the game turns them about Z to aim).

Both have one looping animation, spin (128 frames).
"""
import numpy as np

from model import Clip, Model
from psx import rot_y
from sotngfx import VramBuilder

PARTS = [
    # name, points, count, quads, count, normals, primary colour, colour matrix row, back colour,
    # scale (x, y, z) / 0x1000
    ("Frozen_Shade_Crystal", 0x801828B0, 18, 0x8018291C, 16, 0x8018295C, (32, 48, 64),
     (-0x400, 0x1000, 0x1800), (0x60, 0x60, 0x60), (0x1000, 0x1000, 0x1000),
     "Frozen Shade's crystal form"),
    ("Frozen_Shade_Icicle", 0x80182A64, 10, 0x80182AA0, 8, 0x80182AC0, (33, 67, 135),
     (-0x600, 0x600, 0x1000), (0x60, 0x60, 0x80), (0x7F8, 0x980, 0x7F8),
     "Frozen Shade's icicle"),
]


def _s16x3(ovl, addr, n):
    return np.frombuffer(ovl.bytes(addr, 6 * n), "<i2").reshape(n, 3).astype(float)


def normal_colour_col(n, primary, lcm_row, back):
    """GTE NormalColorCol with the light matrix = identity, every colour-matrix row = lcm_row."""
    ir = np.clip(np.asarray(n, float), 0, 0x7FFF)
    lit = float(np.dot(lcm_row, ir)) / 4096
    return tuple(int(min(255, c * np.clip(b * 16 + lit, 0, 0x7FFF) / 4096)) for c, b in zip(primary, back))


def rip(files, opts):
    vb = VramBuilder(files)
    vb.init_game()
    ovl = vb.load_stage("ST", "NO4", **opts.get("NO4", {}))
    vb.finish()
    out = []
    for name, pts, npts, quads, nq, normals, primary, row, back, scale, info in PARTS:
        p = _s16x3(ovl, pts, npts) * np.array(scale) / 0x1000
        idx = ovl.bytes(quads, 4 * nq)
        nrm = _s16x3(ovl, normals, nq)
        m = Model(name, name, info)
        for q in range(nq):
            col = normal_colour_col(nrm[q], primary, row, back)
            m.quad("ice", [p[i] for i in idx[4 * q:4 * q + 4]], col=[col] * 4, blend="add", two_sided=True)
        c = Clip("spin", 128)
        c.track("ice", r=[rot_y(0x20 * (t + 1)) for t in range(128)])
        m.clips.append(c)
        out.append((m, vb))
    return out
