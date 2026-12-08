"""
The 3D clock tower seen in the background of the Castle Keep (ST/TOP) and of the prologue
(ST/ST0), sotn-decomp src/st/e_clock_tower.h / src/st/st0/3AB08.c.

Two little "draw scripts" build it from 12 (TOP) or 9 (ST0) vertex sets: 0x80 n selects
vertex set n, then each polygon is a texture index followed by 3 (roof, GT3) or 4 (tower,
GT4) vertex indices and a priority; 0xFF ends the script. Texture page 0xF, palettes from
the texture tables. The game draws every face without culling (sorted by priority), so the
faces are exported double-sided. ST0's tower is shorter (2 fewer storeys) and lacks one quad.
The inverted castle (ST/RTOP) uses the same data as TOP, turned upside down.
"""
from model import Model, quad_uv
from sotngfx import VramBuilder

TPAGE = 0xF
# stage: (roof texture table, tower texture table, roof script, tower script, vertex sets, count)
TABLES = {
    "TOP": (0x80181CFC, 0x80181D14, 0x80181FD0, 0x80182008, 0x8018207C, 12),
    "ST0": (0x80182184, 0x8018219C, 0x80182398, 0x801823D0, 0x80182414, 9),
}


def build(ovl, tables, name, folder, info):
    roof_tex, tower_tex, roof_script, tower_script, vsets_addr, nsets = tables
    sets = [ovl.u32(vsets_addr + 4 * i) for i in range(nsets)]
    m = Model(name, folder, info)
    for script, nv, part in ((roof_script, 3, "roof"), (tower_script, 4, "tower")):
        a = script
        vs = None
        while ovl.u8(a) != 0xFF:
            if ovl.u8(a) & 0x80:
                vs = sets[ovl.u8(a + 1)]
                a += 2
            tex = ovl.u8(a)
            idx = [ovl.u8(a + 1 + k) for k in range(nv)]
            a += 2 + nv
            pts = [tuple(ovl.svectors(vs + 8 * k, 1)[0]) for k in idx]
            if nv == 3:
                t = ovl.bytes(roof_tex + 8 * tex, 8)
                uv = [(t[0], t[1]), (t[2], t[3]), (t[4], t[5])]
                clut = t[6] | (t[7] << 8)
                m.tri(part, pts, uv, tpage=TPAGE, clut=clut, two_sided=True)
            else:
                t = ovl.bytes(tower_tex + 6 * tex, 6)
                uv = quad_uv(t[0], t[1], t[0] + t[2], t[1] + t[3])
                clut = t[4] | (t[5] << 8)
                m.quad(part, pts, uv, tpage=TPAGE, clut=clut, two_sided=True)
    return m


def rip(files, opts):
    out = []
    for stage, name, info in (("TOP", "Clock_Tower", "Castle Keep background"),
                              ("ST0", "Clock_Tower_Prologue", "prologue (Richter vs Dracula) background")):
        if not files.exists(f"ST/{stage}/{stage}.BIN"):
            continue
        vb = VramBuilder(files)
        vb.init_game()
        ovl = vb.load_stage("ST", stage, **opts.get(stage, {}))
        vb.finish()
        out.append((build(ovl, TABLES[stage], name, "Clock_Tower", info), vb))
    return out
