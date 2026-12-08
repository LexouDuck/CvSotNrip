"""
Spellbook and Magic Tome, the flying book enemies of the Long Library (ST/LIB/LIB.BIN,
sotn-decomp src/st/lib/e_spellbook_magic_tome.c).

Each book is two boxes (the covers, 4 x 28 x 32 units, hinged along x = 0) of 6 GT4s each:
D_us_80182FCC lists 4 SVECTOR pointers per quad, D_us_801830DC / D_us_8018310C one UV
rectangle per quad. The first two quads of each cover use the entity's palette, the rest
palette + 1. In game the covers open by turning about Z on the spine; exported closed, one
part per cover. The 6th quad of each cover (the inside face) is only drawn while open.
A third UV set (D_us_8018313C) is never used by the game.
"""
from model import Model, quad_uv
from sotngfx import VramBuilder, STAGE_BASE

QUADS = 0x80182FCC
BOOKS = [("Spellbook", 0x801830DC, 0x25A), ("Magic_Tome", 0x8018310C, 0x25E),
         ("Unused_Book", 0x8018313C, 0x25A)]
TPAGE = 0x15


def rip(files, opts):
    vb = VramBuilder(files)
    vb.init_game()
    ovl = vb.load_stage("ST", "LIB", **opts.get("LIB", {}))
    vb.finish()
    out = []
    for name, uvtab, pal in BOOKS:
        m = Model(name, "Spellbook" if name != "Magic_Tome" else "Magic_Tome",
                  "Long Library flying book enemy" + (" (UV set unused by the game)" if name.startswith("Unused") else ""))
        for i in range(12):
            pts = []
            for j in range(4):
                p = ovl.u32(QUADS + 16 * i + 4 * j)
                pts.append(tuple(ovl.svectors(p, 1)[0]))
            r = ovl.bytes(ovl.u32(uvtab + 4 * i), 4)
            clut = pal + (0 if i % 6 < 2 else 1)
            m.quad("cover_right" if i < 6 else "cover_left", pts, quad_uv(r[0], r[1], r[2], r[3]),
                   tpage=TPAGE, clut=clut)
        out.append((m, vb))
    return out
