"""
The swirling sky over the castle entrance while Death takes Alucard's equipment (ST/NO3;
sotn-decomp src/st/no3/e_death_sky_swirl.c, EntityDeathSkySwirl).

One GT4, a square 512 x 512 (vec_negneg .. vec_pospos) lying flat 0xC0 above the camera and
0x200 in front of it, showing the whole swirl picture (page 0x12, u 0..0xFF, v 0x80..0xFF,
palette 0x1F, from the stage's gfxBanks[1]). SkySwirlHelper splits it 3 times into 8 x 8 quads
(halving positions and UVs with the game's rounding) so each corner can get its own depth cue:
the tint (0x80, 0xC0, 0xF0) fades towards grey (96, 96, 96) from 256 to 1280 units away
(SetFogNear(256, 256), SetFarColor, DpqColor). The tint is computed for the square at rest;
in game it follows the corners as the square turns.

It turns about its centre, -32 a frame about Y: exported in camera space with one looping
animation, swirl (128 frames).
"""
import numpy as np

from model import Clip, Model
from psx import rot_y
from sotngfx import VramBuilder

VECS = 0x8018134C           # SVECTOR x 4
TINT = 0x8018136C           # CVECTOR
TPAGE, CLUT = 0x12, 0x1F
CENTRE = np.array([0, -0xC0, 0x200])
H, FOG_A, FAR = 256, 256, (96, 96, 96)


def _split(pts, uvs, depth, out):
    """SkySwirlHelper: 3 x 3 points (and UVs) from the 4 corners, then 4 quads."""
    p = [None] * 9
    t = [None] * 9
    p[0], p[2], p[6], p[8] = pts
    t[0], t[2], t[6], t[8] = uvs

    def mid(a, b):
        return tuple((x + y + 1) >> 1 for x, y in zip(a, b))
    for arr in (p, t):
        arr[1] = mid(arr[0], arr[2])
        arr[7] = mid(arr[6], arr[8])
        arr[3] = mid(arr[0], arr[6])
        arr[5] = mid(arr[2], arr[8])
        arr[4] = mid(arr[3], arr[5])
    for q in ((0, 1, 3, 4), (1, 2, 4, 5), (3, 4, 6, 7), (4, 5, 7, 8)):
        if depth == 1:
            out.append(([p[i] for i in q], [t[i] for i in q]))
        else:
            _split([p[i] for i in q], [t[i] for i in q], depth - 1, out)


def _fog(sz, tint):
    dqa = -(FOG_A * 0x140) // H
    div = min(H * 0x10000 / max(sz, 1), 0x1FFFF)
    ir0 = int(np.clip((0x1400000 + dqa * div) / 4096, 0, 0x1000))
    return tuple(int(c + ir0 * (f - c) / 4096) for c, f in zip(tint, FAR))


def rip(files, opts):
    vb = VramBuilder(files)
    vb.init_game()
    ovl = vb.load_stage("ST", "NO3", **opts.get("NO3", {}))
    vb.finish()
    m = Model("Death_Sky_Swirl", "Death_Sky_Swirl",
              "the sky swirling over the castle entrance in Death's cutscene (camera space)")
    corners = [tuple(int(x) for x in v) for v in ovl.svectors(VECS, 4)]
    tint = tuple(ovl.bytes(TINT, 3))
    quads = []
    _split(corners, [(0, 0x80), (0xFF, 0x80), (0, 0xFF), (0xFF, 0xFF)], 3, quads)
    for pts, uv in quads:
        world = [np.array(q, float) + CENTRE for q in pts]
        col = [_fog(w[2], tint) for w in world]
        m.quad("sky", world, uv, tpage=TPAGE, clut=CLUT, col=col, two_sided=True)
    m.pivots["sky"] = CENTRE
    c = Clip("swirl", 128)
    c.track("sky", t=np.tile(CENTRE, (128, 1)), r=[rot_y(-32 * (t + 1)) for t in range(128)])
    m.clips.append(c)
    return [(m, vb)]
