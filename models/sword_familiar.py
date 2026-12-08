"""
The Sword familiar's 3D sword (SERVANT/TT_004.BIN + FT_004.BIN; sotn-decomp
src/servant/tt_004/sword.c and sword_data.h).

Two meshes of SVECTORs and triangles (GT4s with the third vertex doubled): the game switches to
the bigger one from level 50 (D_us_801700A0[level / 10].unk4). Each triangle has its own UVs
on page 0x1B (the familiar's pictures, FT_004.BIN at (0x2C0, 0x100)), palette 0x140 (the
familiar's g_ServantClut); opaque and one-sided (hidden when NormalClip < 0).

Each mesh has two UV sets; the game always picks the second (the familiar's unk82 is set to 1
and never changed), so the first is unused:

Sword_Familiar          below level 50: 38 vertices, 72 triangles
Sword_Familiar_Lv50     from level 50:  50 vertices, 96 triangles
Sword_Familiar_UnusedUV, Sword_Familiar_Lv50_UnusedUV   the same meshes with the unused UV sets

Point up = -y in game space; the blade points down (y = 274 is the tip), as the game holds it
before turning it. No animation: the familiar's movement is its AI.
"""
from model import Model
from sotngfx import VramBuilder

TPAGE, CLUT = 0x1B, 0x140
MESHES = [
    # name, vertices, count, faces, count, UV set used in game, unused UV set
    ("Sword_Familiar", 0x80170224, 0x26, 0x80170354, 0x48, 0x801708F4, 0x80170594,
     "Sword familiar's sword (below level 50)"),
    ("Sword_Familiar_Lv50", 0x80170C54, 0x32, 0x80170DE4, 0x60, 0x80171564, 0x801710E4,
     "Sword familiar's sword (level 50 and up)"),
]


def rip(files, opts):
    if not files.exists("SERVANT/TT_004.BIN") or not files.exists("SERVANT/FT_004.BIN"):
        return []
    out = []
    for name, verts, nv, faces, nf, uv_used, uv_unused, info in MESHES:
        for suffix, uvs, extra in (("", uv_used, ""), ("_UnusedUV", uv_unused, " - unused UV set")):
            vb = VramBuilder(files)
            vb.init_game()
            tt = vb.load_servant(4)
            vb.finish()
            v = tt.svectors(verts, nv)
            idx = tt.svectors(faces, nf)
            m = Model(name + suffix, name + suffix, info + extra)
            for i in range(nf):
                uv = [(tt.u16(uvs + 12 * i + 4 * k), tt.u16(uvs + 12 * i + 4 * k + 2)) for k in range(3)]
                m.tri("sword", [v[j] for j in idx[i]], uv, tpage=TPAGE, clut=CLUT)
            out.append((m, vb))
    return out
