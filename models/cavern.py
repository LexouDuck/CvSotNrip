"""
The sloped cave walls behind the Catacombs' lava (ST/CAT) and their icy counterpart in the
inverted castle's Floating Catacombs (ST/RCAT); sotn-decomp src/st/cat/e_cavern_background.c
(EntityCavernBackgroundLossoth) and src/st/rcat/e_cavern_background.c (EntityCavernBackgroundIce).

Each frame the game builds a strip 7 segments wide, 64 units each, of three GT4s: a ceiling
slope, the back wall and a floor slope (4 SVECTORs turned +-0x2AA about X, moved to
(64 i - 256, y, 0xC8)), shaded darker towards the middle. It scrolls by wrapping every 64
units, so the strip tiles seamlessly. Exported in camera space, page 0xF.

Catacombs_Cavern      CAT: palette PAL_CAVERN_A (0x214; the game flickers between it and 0x215
                      for the lava's glow)
Catacombs_Cavern_Ice  RCAT: the same strip built upside down (as the whole inverted castle is),
                      lit more brightly, with the ice's opaque palette (0x224, PAL_LAVA_OPAQUE,
                      a sea green). The light blue those rooms show comes from the translucent ice
                      the game draws in front with PAL_LAVA_TRANSPARENT (0x223), not part of this.
"""
import numpy as np

from model import Model, quad_uv
from psx import rot_x
from sotngfx import VramBuilder

TPAGE = 0xF
VARIANTS = [
    # name, stage, SVECTOR a..d, (turn, y) of points a/b, of points c/d, palette, extra palettes,
    # rows (v0, v1, grey near the top edge, grey at the bottom edge)
    ("Catacombs_Cavern", "CAT", 0x801821E4, (0x2AA, -0x78), (-0x2AA, 0x30), 0x214, (0, 1),
     [(0xC0, 0xFF, 0x40, 0x10), (0x81, 0xBF, 0x10, 0x20), (0xC0, 0xFF, 0x20, 0x30)],
     "Catacombs lava cave background strip (camera space)"),
    ("Catacombs_Cavern_Ice", "RCAT", 0x80181314, (-0x2AA, 0x68), (0x2AA, -0x40), 0x224, (0,),
     [(0xC0, 0xFE, 0x60, 0x40), (0x81, 0xBF, 0x40, 0x60), (0xC0, 0xFF, 0x60, 0x80)],
     "Floating Catacombs (inverted castle) ice cave background strip, upside down as in game (camera space)"),
]


def rip(files, opts):
    out = []
    for name, stage, vecs, (r1, y1), (r2, y2), clut, cluts, rows, info in VARIANTS:
        if not files.exists(f"ST/{stage}/{stage}.BIN"):
            continue
        vb = VramBuilder(files)
        vb.init_game()
        ovl = vb.load_stage("ST", stage, **opts.get(stage, dict(gfx_banks=(0,), cluts=cluts)))
        vb.finish()
        a, b, c, d = [np.array(ovl.svectors(vecs + 8 * k, 1)[0], float) for k in range(4)]
        pts = []
        for i in range(8):
            x = i * 64 - 0x80 - 0x80
            t1, t2 = np.array([x, y1, 0xC8]), np.array([x, y2, 0xC8])
            pts.append([rot_x(r1) @ a + t1, rot_x(r1) @ b + t1, rot_x(r2) @ c + t2, rot_x(r2) @ d + t2])
        m = Model(name, "Catacombs_Cavern", info)
        for i in range(7):
            for r, (v0, v1, g0, g1) in enumerate(rows):
                q = [pts[i][r], pts[i + 1][r], pts[i][r + 1], pts[i + 1][r + 1]]
                m.quad("cave", q, quad_uv(0x85, v0, 0xC3, v1), tpage=TPAGE, clut=clut,
                       col=[(g0,) * 3, (g0,) * 3, (g1,) * 3, (g1,) * 3], two_sided=True)
        out.append((m, vb))
    return out
