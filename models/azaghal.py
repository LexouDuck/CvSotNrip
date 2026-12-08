"""
Azaghal's sword (ST/RARE, the Colosseum of the inverted castle; also ST/RNO2; sotn-decomp
src/st/e_azaghal.h).

Two flat quads crossed along the blade: the face (sword_face_*, 32 wide) and the edge
(sword_edge_*, 16 deep), both from y = 8 to 120 below the hilt, which is the point it turns about.
Page 0x14 (from the stage's gfxBanks[4]), palette PAL_AZAGHAL_BODY_A (RARE 0x211, RNO2 0x220): face u 0..0x28, edge
u 0x28..0x37, v 0x10..0x70. Each is split 3 times lengthwise into 8 strips (func_us_801B2C40,
halving positions and UVs with the game's rounding), drawn opaque on both sides.

Exported hanging straight down from the hilt at the origin, at rest (the game swings it with
RotMatrix from the lerp tables of its attacks).

Azaghal_Sword        RARE
Azaghal_Sword_RNO2   only if its pictures differ from RARE's
"""
import numpy as np

from model import Model
from sotngfx import VramBuilder

TPAGE = 0x14
# name, stage, sword_face_tl, palette, graphics bank of Azaghal's room
VARIANTS = [("Azaghal_Sword", "RARE", 0x801818F0, 0x211, 4), ("Azaghal_Sword_RNO2", "RNO2", 0x80182034, 0x220, 4)]
FACE_UV = [(0, 0x10), (0x28, 0x10), (0, 0x70), (0x28, 0x70)]
EDGE_UV = [(0x28, 0x10), (0x37, 0x10), (0x28, 0x70), (0x37, 0x70)]


def _strips(pts, uvs, depth, out):
    """func_us_801B2C40: points 0, 2, 6, 8 are the corners; 3 and 5 halve the long sides;
    quads (0, 2, 3, 5) and (3, 5, 6, 8)."""
    p = {0: pts[0], 2: pts[1], 6: pts[2], 8: pts[3]}
    t = {0: uvs[0], 2: uvs[1], 6: uvs[2], 8: uvs[3]}
    for d in (p, t):
        d[3] = tuple((a + b + 1) >> 1 for a, b in zip(d[0], d[6]))
        d[5] = tuple((a + b + 1) >> 1 for a, b in zip(d[2], d[8]))
    for q in ((0, 2, 3, 5), (3, 5, 6, 8)):
        if depth == 1:
            out.append(([p[i] for i in q], [t[i] for i in q]))
        else:
            _strips([p[i] for i in q], [t[i] for i in q], depth - 1, out)


def rip(files, opts):
    out = []
    for name, stage, vecs, clut, bank in VARIANTS:
        if not files.exists(f"ST/{stage}/{stage}.BIN"):
            continue
        vb = VramBuilder(files)
        vb.init_game()
        ovl = vb.load_stage("ST", stage, **opts.get(stage, dict(gfx_banks=(0, bank))))
        vb.finish()
        v = [tuple(int(x) for x in p) for p in ovl.svectors(vecs, 8)]
        m = Model(name, name, f"Azaghal's sword ({stage})")
        for part, corners, uv in (("face", v[0:4], FACE_UV), ("edge", v[4:8], EDGE_UV)):
            strips = []
            _strips(corners, uv, 3, strips)
            for q, t in strips:
                m.quad("sword", q, t, tpage=TPAGE, clut=clut, two_sided=True)
        out.append((m, vb))
    if len(out) == 2:
        from model import build
        a = [mat["texture"] for mat in build(out[0][0], out[0][1])[0].values()]
        b = [mat["texture"] for mat in build(out[1][0], out[1][1])[0].values()]
        if len(a) == len(b) and all(np.array_equal(x, y) for x, y in zip(a, b)):
            out.pop()
    return out
