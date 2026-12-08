"""
The magically sealed blue doors that need the Jewel of Open (here the Marble Gallery's, ST/NO0;
sotn-decomp src/st/e_sealed_door.h, EntitySealedDoor).

REBUILT, NOT RIPPED AS SUCH: the game doesn't draw this door with the GTE. It draws flat strips
whose widths are 32 cos(angle) (the face) and 6 sin(angle) (the edge), the parallel projection
of a door 32 units wide and 6 thick turning about its hinge, 62 units tall. CvSotNrip builds
that door in 3D from those numbers, with the game's UVs (g_eBlueDoorUV): face u 0x13-0x3D,
edge u 3-13, v 3-0x45, page 0x15, palette 0x244 (SEALED_DOOR_PALETTE - 1). The back face uses
the mirrored face UVs the game uses for doors that open the other way; the hinge edge uses the
edge texture. The top and bottom are never seen in game and have no texture: they're left open.
The seal's glow (the 16 x 72 additive sprite the game draws over the closed door, palette 0x245)
is the part 'seal_glow', facing the camera at the middle of the closed door.

Rest pose: closed (angle 0xC00: the door lies across the corridor, seen edge-on).
Animation 'open_close': opens to 0x1000 by 0x20 a frame (steps 1-2), stays open while Alucard
walks through (time varies), shuts again by 0x20 a frame (step 5). The glow shows while shut.
"""
import numpy as np

from model import Clip, Model, quad_uv
from psx import rot_y
from sotngfx import VramBuilder

UV_TABLE = 0x80182770              # NO0 g_eBlueDoorUV[3][8]
DOOR_CLUT, GLOW_CLUT = 0x244, 0x245
W, T, H = 32, 6, 62
CLOSED = 0xC00


def rip(files, opts):
    vb = VramBuilder(files)
    vb.init_game()
    ovl = vb.load_stage("ST", "NO0", **opts.get("NO0", {}))
    vb.finish()
    uv = [ovl.bytes(UV_TABLE + 8 * i, 8) for i in range(3)]
    m = Model("Sealed_Door", "Sealed_Door", "magically sealed door (rebuilt in 3D from its 2D drawing code)")
    # door frame: L (length) = +x, Y down, T (thickness) = +z; turned to an angle a by rot_y(-a)
    closed = rot_y(-CLOSED)
    y0, y1 = -H // 2, H - H // 2
    P = lambda l, y, t: tuple(closed @ np.array([l, y, t], float))
    edge_uv = lambda r: [(r[0], r[4]), (r[1], r[5]), (r[2], r[6]), (r[3], r[7])]
    # face seen from the camera when open (T = 0 side): hinge at u0
    m.quad("door", [P(0, y0, 0), P(W, y0, 0), P(0, y1, 0), P(W, y1, 0)], edge_uv(uv[1]),
           tpage=0x15, clut=DOOR_CLUT)
    # back face (T = 6), the mirrored face UVs
    m.quad("door", [P(W, y0, T), P(0, y0, T), P(W, y1, T), P(0, y1, T)],
           [edge_uv(uv[2])[k] for k in (1, 0, 3, 2)], tpage=0x15, clut=DOOR_CLUT)
    # free end (L = 32), T = 0 at u0, and the hinge end (L = 0)
    m.quad("door", [P(W, y0, 0), P(W, y0, T), P(W, y1, 0), P(W, y1, T)], edge_uv(uv[0]),
           tpage=0x15, clut=DOOR_CLUT)
    m.quad("door", [P(0, y0, T), P(0, y0, 0), P(0, y1, T), P(0, y1, 0)], edge_uv(uv[0]),
           tpage=0x15, clut=DOOR_CLUT)
    # the glow, over the middle of the closed door
    mid = closed @ np.array([W / 2, 0, T / 2])
    gx, gz = mid[0], mid[2] - 0.5
    m.quad("seal_glow", [(gx - 8, -36, gz), (gx + 8, -36, gz), (gx - 8, 36, gz), (gx + 8, 36, gz)],
           quad_uv(0x40, 0, 0x50, 0x48), tpage=0x15, clut=GLOW_CLUT, blend="add", two_sided=True)
    angles = list(range(CLOSED, 0x1001, 0x20))
    angles += [0x1000] * 40 + list(range(0x1000, CLOSED - 1, -0x20))
    c = Clip("open_close", len(angles))
    c.track("door", r=[rot_y(-(a - CLOSED)) for a in angles])
    c.track("seal_glow", s=[1.0 if a == CLOSED else 0.0 for a in angles])
    m.clips.append(c)
    return [(m, vb)]
