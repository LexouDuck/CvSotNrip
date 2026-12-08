"""
The save-room coffin (DRA.BIN, sotn-decomp src/dra/62DEC.c).

When Alucard saves, a red crystal (an icosahedron, D_800A3210) appears around him and
turns into a coffin (14 vertices, D_800A33A0). Both are drawn with GT3s on texture page
0x1B. The coffin's outside uses a UV triplet per triangle (D_800A3728, + 0x80); faces seen
from behind are drawn with a plain patch of the texture (the inside). The crystal uses one
UV triplet for every face, on both sides.

Variant B is the one the game uses once, in the Underground Caverns room where Alucard
sleeps before the Succubus fight (func_801042C4(1)): palettes 0x1F2 instead of 0x1F0/0x1F1.
"""
from model import Model
from sotngfx import VramBuilder

CRYSTAL_TRIS = 0x800A3210      # SVECTOR* [24][3]
COFFIN_TRIS = 0x800A33A0       # SVECTOR* [24][3]
COFFIN_UV = 0x800A3728         # u8 [24][6]
TPAGE = 0x1B
CRYSTAL_UV = [(0xDB, 0xA8), (0xBC, 0xDE), (0xFA, 0xDE)]
INSIDE_UV = [(0xD1, 0xF1), (0xDE, 0xFE), (0xD1, 0xFE)]


def _tris(img, addr, n):
    out = []
    for i in range(n):
        pts = []
        for j in range(3):
            p = img.u32(addr + 12 * i + 4 * j)
            pts.append((img.s16(p), img.s16(p + 2), img.s16(p + 4)))
        out.append(pts)
    return out


def rip(files, opts):
    out = []
    for variant, special in (("A", 0), ("B", 1)):
        vb = VramBuilder(files)
        vb.init_game()
        vb.dra_palette(0x18)
        if special:
            vb.dra_palette(0x19)
        vb.finish()
        dra = vb.dra
        m = Model(f"Save_Coffin_{variant}" if special else "Save_Coffin", "Save_Coffin",
                  "save room coffin" + (" (Underground Caverns variant)" if special else ""))
        clut = 0x1F0 + 2 * special
        for i, t in enumerate(_tris(dra, COFFIN_TRIS, 24)):
            uvb = dra.bytes(COFFIN_UV + 6 * i, 6)
            uv = [(uvb[0] + 0x80, uvb[1] + 0x80), (uvb[2] + 0x80, uvb[3] + 0x80), (uvb[4] + 0x80, uvb[5] + 0x80)]
            m.tri("coffin_outside", t, uv, tpage=TPAGE, clut=clut)
            m.tri("coffin_inside", [t[0], t[2], t[1]], [INSIDE_UV[0], INSIDE_UV[2], INSIDE_UV[1]],
                  tpage=TPAGE, clut=clut)
        out.append((m, vb))
        c = Model(f"Save_Crystal_{variant}" if special else "Save_Crystal", "Save_Coffin",
                  "the crystal the save coffin forms from")
        for t in _tris(dra, CRYSTAL_TRIS, 24):
            if len(set(t)) < 3:
                continue          # the last 4 entries are degenerate padding
            c.tri("crystal", t, CRYSTAL_UV, tpage=TPAGE, clut=0x1F1 + special, two_sided=True)
        out.append((c, vb))
    return out
