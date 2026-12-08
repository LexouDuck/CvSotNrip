"""
The 3D houses in the background of Olrox's Quarters (ST/NO2, also the Olrox boss room
BOSS/BO0) and of Alucard's nightmare (ST/DRE). sotn-decomp src/st/e_background_house.h.

19 vertices (a box with a gable roof): 2 facades (a wall quad + the gable triangle, drawn
as a GT4 with a doubled vertex), 2 sides (each split in two quads), 2 roof sides of 4 quads.
Texture page 0xF. Each house "kind" (backgroundHouseModelData row) has its own palettes and
shading greys; in game kind 1 is also turned 90 degrees and set further back.
The roof data has overlapping quads (see _visible_roof); only what the game shows is kept.
"""
from model import Model, quad_uv
from sotngfx import VramBuilder, STAGE_BASE

TPAGE = 0xF
SEGMENTS = {"NO2": ("ST", 0xBB8, 2), "DRE": ("ST", 0x14AC, 2), "BO0": ("BOSS", 0x8B8, 2)}
WALL_UV = quad_uv(4, 3, 0x7C, 0x9E)
ROOF_UV = quad_uv(0x82, 0x6C, 0xBE, 0xA4)
GABLE_UV = [(0xFE, 0xAC), (0xC2, 0x6C), (0xC2, 0xAC), (0xFE, 0xAC)]


def _mid(a, b):
    return tuple((x + y) / 2 for x, y in zip(a, b))


def build(ovl, seg, kind, name, folder, info):
    base = STAGE_BASE + seg
    verts = [tuple(ovl.svectors(ovl.u32(base + 0x98 + 4 * i), 1)[0]) for i in range(19)]
    facade = ovl.bytes(base + 0xE4, 10)
    side = ovl.bytes(base + 0xF0, 8)
    roof = ovl.bytes(base + 0xF8, 40)
    md = [ovl.s16(base + 0x120 + 14 * kind + 2 * i) for i in range(7)]
    wclut, wgrey, sgrey, rclut, rgrey = md[2], md[3], md[4], md[5], md[6]
    m = Model(name, folder, info)
    g = lambda v: [(v, v, v)] * 4
    for i in range(2):
        p = [verts[k] for k in facade[5 * i:5 * i + 5]]
        m.quad("walls", p[:4], WALL_UV, tpage=TPAGE, clut=wclut, col=g(wgrey))
        mid = _mid(p[0], p[1])
        m.tri("walls", [p[0], p[4], mid], [GABLE_UV[0], GABLE_UV[1], GABLE_UV[2]], tpage=TPAGE, clut=wclut, col=g(wgrey)[:3])
        m.tri("walls", [p[4], p[1], mid], [GABLE_UV[1], GABLE_UV[3], GABLE_UV[2]], tpage=TPAGE, clut=wclut, col=g(wgrey)[:3])
    for i in range(2):
        p0, p1, p2, p3 = [verts[k] for k in side[4 * i:4 * i + 4]]
        a, b = _mid(p0, p1), _mid(p2, p3)
        m.quad("walls", [p0, a, p2, b], WALL_UV, tpage=TPAGE, clut=wclut, col=g(sgrey))
        m.quad("walls", [a, p1, b, p3], WALL_UV, tpage=TPAGE, clut=wclut, col=g(sgrey))
    for i in range(2):
        r = roof[20 * i + 4:20 * i + 20]
        quads = [[verts[k] for k in r[4 * q:4 * q + 4]] for q in range(4)]
        for q, t0, t1 in _visible_roof(quads):
            m.quad("roof", _sub(q, t0, t1), _sub(ROOF_UV, t0, t1), tpage=TPAGE, clut=rclut, col=g(rgrey))
    return m


def _lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def _sub(q, t0, t1):
    """Part t0..t1 of quad q (0 1 / 2 3) along its 0->1 / 2->3 edges."""
    return [_lerp(q[0], q[1], t0), _lerp(q[0], q[1], t1), _lerp(q[2], q[3], t0), _lerp(q[2], q[3], t1)]


def _visible_roof(quads):
    """The game's ridge vertices are out of order (v10 and v12 swapped), so a roof side's 4
    quads overlap, two of them facing the wrong way. All are drawn, unculled, at the same
    priority: the first one ends up on top. What shows is the first quad plus the part of the
    last one sticking out past it; that is what's exported."""
    first, last = quads[0], quads[3]
    lo, hi = sorted((first[0][2], first[1][2]))
    za, zb = last[0][2], last[1][2]
    out = [(first, 0.0, 1.0)]
    if zb != za:
        ts = sorted({0.0, 1.0, min(max((lo - za) / (zb - za), 0.0), 1.0), min(max((hi - za) / (zb - za), 0.0), 1.0)})
        for t0, t1 in zip(ts, ts[1:]):
            z = za + (zb - za) * (t0 + t1) / 2
            if t1 > t0 and not lo <= z <= hi:
                out.append((last, t0, t1))
    return out


def rip(files, opts):
    out = []
    for stage, label, info in (("NO2", "House", "Olrox's Quarters background"),
                               ("DRE", "House_Nightmare", "Nightmare (Succubus) background")):
        folder, seg, nkinds = SEGMENTS[stage]
        if not files.exists(f"{folder}/{stage}/{stage}.BIN"):
            continue
        vb = VramBuilder(files)
        vb.init_game()
        ovl = vb.load_stage(folder, stage, **opts.get(stage, {}))
        vb.finish()
        for kind in range(nkinds):
            out.append((build(ovl, seg, kind, f"{label}_{'AB'[kind]}", "Background_House", info), vb))
    return out
