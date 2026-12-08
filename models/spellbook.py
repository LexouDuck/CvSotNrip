"""
Spellbook and Magic Tome, the flying book enemies of the Long Library (ST/LIB/LIB.BIN,
sotn-decomp src/st/lib/e_spellbook_magic_tome.c).

Each book is two boxes (the covers, 4 x 28 x 32 units, hinged along x = 0) of 6 GT4s each:
D_us_80182FCC lists 4 SVECTOR pointers per quad, D_us_801830DC / D_us_8018310C one UV
rectangle per quad. The first two quads of each cover use the entity's palette, the rest
palette + 1. In game the covers open by turning about Z on the spine; exported closed, one
part per cover. The 6th quad of each cover (the inside face) is only drawn while open.
A third UV set (D_us_8018313C) is never used by the game.

Animations (the opening angle w is ext.spellbookMagicTome.unk82; the right cover is turned
by -w/2 about Z, the left one by +w/2, stepped as func_801CDC80 does):
  attack  opens to 0x300 by 0x20 a frame, holds while the pages fly, closes by 0x10 a frame
  death   opens to 0x200 by 0x10, holds for the rest of the 0x80-frame explosion, then falls
          open to 0x700 by 8 a frame
"""
import numpy as np

from model import Clip, Model, quad_uv
from psx import rot_z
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
        _clips(m)
        out.append((m, vb))
    return out


def _approach(w, target, step):
    out = []
    while w != target:
        w = min(w + step, target) if w < target else max(w - step, target)
        out.append(w)
    return out


def _clip(m, name, angles):
    c = Clip(name, len(angles))
    c.track("cover_right", r=[rot_z(-a // 2) for a in angles])
    c.track("cover_left", r=[rot_z(a - a // 2) for a in angles])
    m.clips.append(c)


def _clips(m):
    attack = [0] + _approach(0, 0x300, 0x20)
    attack += [0x300] * 32 + _approach(0x300, 0, 0x10)
    _clip(m, "attack", attack)
    death = [0] + _approach(0, 0x200, 0x10)
    death += [0x200] * (0x80 - len(death)) + _approach(0x200, 0x700, 8)
    _clip(m, "death", death)
