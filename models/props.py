"""
Small 3D props, each a handful of GT4s built from SVECTOR tables:

Castle_Door        ST/NO3 (also NP3, RNO3), sotn-decomp src/st/e_castle_door.h: one leaf of the
                   castle's front door that slams shut in the intro: an edge and two faces
                   (castleDoorVectors), UVs from castleDoorUCoords, palette 0x41, page 0xF.
                   The game lights it with NormalColorCol; exported unshaded.
Library_Bookcase   ST/LIB, src/st/lib/first_c_file.c: the bookcase that spins round to open the
                   way (8 corners D_us_80180C88, 4 faces D_us_80180D48; palettes 0x32 / 0x33).
Coffin_Fake_Trio   BOSS/RBO0, src/boss/rbo0/e_coffin.c: the coffin that the fake Trevor, Grant
                   and Sypha come out of: a box with two doors (closed: D_us_80181AC8; the open
                   doors use D_us_80181B38 turned about their hinges). Page 0x15, palette 0x200.
"""
from model import Model, quad_uv
from sotngfx import VramBuilder, STAGE_BASE


def _quads(ovl, table, n):
    out = []
    for i in range(n):
        out.append([tuple(ovl.svectors(ovl.u32(table + 16 * i + 4 * j), 1)[0]) for j in range(4)])
    return out


def castle_door(files, opts):
    vb = VramBuilder(files)
    vb.init_game()
    ovl = vb.load_stage("ST", "NO3", **opts.get("NO3", {}))
    vb.finish()
    seg = STAGE_BASE + 0x1044
    m = Model("Castle_Door", "Castle_Door", "castle entrance door (intro)")
    us = ovl.bytes(seg + 0xD4, 8)       # castleDoorUCoords
    names = ["edge", "face_outer", "face_inner"]
    for i, q in enumerate(_quads(ovl, seg + 0x60, 3)):
        m.quad(names[i], q, quad_uv(us[2 * i], 1, us[2 * i + 1], 0x81), tpage=0xF, clut=0x41, two_sided=True)
    return [(m, vb)]


def library_bookcase(files, opts):
    vb = VramBuilder(files)
    vb.init_game()
    ovl = vb.load_stage("ST", "LIB", **opts.get("LIB", {}))
    vb.finish()
    corners = [tuple(ovl.svectors(ovl.u32(0x80180C88 + 4 * i), 1)[0]) for i in range(8)]
    idx = [ovl.u32(0x80180D48 + 4 * i) for i in range(16)]
    m = Model("Library_Bookcase", "Library_Bookcase", "Long Library spinning bookcase")
    for i in range(4):
        q = [corners[k] for k in idx[4 * i:4 * i + 4]]
        if i < 2:
            m.quad("bookcase", q, quad_uv(4, 0x84, 0x1C, 0xE4), tpage=0xF, clut=0x32)
        else:
            m.quad("bookcase", q, quad_uv(0x24, 0x84, 0x64, 0xE4), tpage=0xF, clut=0x33)
    return [(m, vb)]


def boss_coffin(files, opts):
    vb = VramBuilder(files)
    vb.init_game()
    ovl = vb.load_stage("BOSS", "RBO0", **opts.get("RBO0", {}))
    vb.finish()
    uvs = ovl.bytes(0x801819BC, 28)
    m = Model("Coffin_Fake_Trio", "Coffin_Fake_Trio",
              "coffin of the fake Trevor, Grant and Sypha (reverse Colosseum boss room)")
    names = ["door_left", "door_right"] + ["body"] * 5
    for i, q in enumerate(_quads(ovl, 0x80181AC8, 7)):
        u = uvs[4 * i:4 * i + 4]
        m.quad(names[i], q, quad_uv(u[0], u[1], u[2], u[3]), tpage=0x15, clut=0x200, two_sided=True)
    return [(m, vb)]
