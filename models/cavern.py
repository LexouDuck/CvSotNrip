"""
The sloped cave walls behind the lava in the Catacombs' Lossoth rooms (ST/CAT,
sotn-decomp src/st/cat/e_cavern_background.c, EntityCavernBackgroundLossoth).

Each frame the game builds a strip 7 segments wide, 64 units each, of three GT4s: a ceiling
slope, the back wall and a floor slope (the SVECTORs D_us_801821E4..FC turned +-0x2AA about X,
moved to (64 i - 256, -0x78 / 0x30, 0xC8)), shaded darker towards the middle. It scrolls by
wrapping every 64 units, so the strip tiles seamlessly. Exported in camera space. Palette
PAL_CAVERN_A (0x214); the game flickers between it and 0x215.
"""
import numpy as np

from model import Model, quad_uv
from psx import rot_x
from sotngfx import VramBuilder

V = [0x801821E4, 0x801821EC, 0x801821F4, 0x801821FC]
TPAGE, PAL_A = 0xF, 0x214
ROWS = [  # v range, top grey, bottom grey
    (0xC0, 0xFF, 0x40, 0x10),
    (0x81, 0xBF, 0x10, 0x20),
    (0xC0, 0xFF, 0x20, 0x30),
]


def rip(files, opts):
    vb = VramBuilder(files)
    vb.init_game()
    ovl = vb.load_stage("ST", "CAT", **opts.get("CAT", dict(gfx_banks=(0,), cluts=(0, 1))))
    vb.finish()
    a, b, c, d = [np.array(ovl.svectors(x, 1)[0], float) for x in V]
    pts = []
    for i in range(8):
        x = i * 64 - 0x80 - 0x80
        t1, t2 = np.array([x, -0x78, 0xC8]), np.array([x, 0x30, 0xC8])
        pts.append([rot_x(0x2AA) @ a + t1, rot_x(0x2AA) @ b + t1, rot_x(-0x2AA) @ c + t2, rot_x(-0x2AA) @ d + t2])
    m = Model("Catacombs_Cavern", "Catacombs_Cavern", "Catacombs lava cave background strip (camera space)")
    for i in range(7):
        for r, (v0, v1, g0, g1) in enumerate(ROWS):
            q = [pts[i][r], pts[i + 1][r], pts[i][r + 1], pts[i + 1][r + 1]]
            m.quad("cave", q, quad_uv(0x85, v0, 0xC3, v1), tpage=TPAGE, clut=PAL_A,
                   col=[(g0,) * 3, (g0,) * 3, (g1,) * 3, (g1,) * 3], two_sided=True)
    return [(m, vb)]
