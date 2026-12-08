"""
The stone blocks that tumble out of the crumbling wall of the Outer Wall (ST/NO1; sotn-decomp
src/st/no1/unk_3FA34.c, func_us_801BFB40, spawned by func_us_801C05DC).

Boxes of 6 GT4s (vertices0 / vertices1: SVECTOR pointers), every face showing the same 14 x 14
square of stone (page 0xE, u 0xE9..0xF7, v 0x31..0x3F, palette 0), lit with the GTE
(NormalColorCol: corner normals n0..n7 at 1/sqrt(3), light matrix = the block's own rotation,
colour matrix rows (1/2, 1/3, 1/2), back colour 0x40). The lighting is computed for the block
at rest (no rotation). One-sided (drawn when NCLIP > 0).

Outer_Wall_Brick        params 0: 32 x 16 x 16, base colour 0xA0
Outer_Wall_Brick_Small  params 1..3 (the bits that break off when it lands): 16 x 16 x 16, 0x90
"""
import numpy as np

from model import Model
from sotngfx import VramBuilder

VERTS0, VERTS1 = 0x80181778, 0x801817D8      # SVEC4[6]: SVECTOR* x 4
NORMALS = 0x801818C0                        # SVEC4[6]
COLOUR_MATRIX = 0x80181920
TPAGE, CLUT = 0xE, 0
UV = [(0xE9, 0x31), (0xF7, 0x31), (0xE9, 0x3F), (0xF7, 0x3F)]
BACK = 0x40


def _light(ovl, n, base):
    """NormalColorCol with LLM = identity (rotation 0): IR = max(N, 0), C = BK + LCM . IR."""
    lcm = np.frombuffer(ovl.bytes(COLOUR_MATRIX, 18), "<i2").reshape(3, 3).astype(float)
    ir = np.maximum(np.asarray(n, float), 0)
    c = (BACK << 4) + (lcm @ ir) / 4096
    return tuple(int(min(255, base * min(x, 0xFFF) / 4096)) for x in c)


def rip(files, opts):
    vb = VramBuilder(files)
    vb.init_game()
    ovl = vb.load_stage("ST", "NO1", **opts.get("NO1", {}))
    vb.finish()
    out = []
    for name, table, base, info in (
            ("Outer_Wall_Brick", VERTS1, 0xA0, "Outer Wall: a stone block falling from the crumbling wall"),
            ("Outer_Wall_Brick_Small", VERTS0, 0x90, "Outer Wall: a small piece of the falling stone block")):
        m = Model(name, name, info)
        for f in range(6):
            v = [ovl.svectors(ovl.u32(table + 16 * f + 4 * k), 1)[0] for k in range(4)]
            n = [ovl.svectors(ovl.u32(NORMALS + 16 * f + 4 * k), 1)[0] for k in range(4)]
            m.quad("block", v, UV, tpage=TPAGE, clut=CLUT, col=[_light(ovl, x, base) for x in n])
        out.append((m, vb))
    return out
