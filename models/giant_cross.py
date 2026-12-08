"""
The giant spinning cross of the Cross's item crash (DRA.BIN, sotn-decomp src/dra/wolfForm.c,
EntityGiantSpinningCross; Richter's copy in RIC.BIN, src/ric/pl_crash_cross.c,
RicEntityCrashCrossBeam, has the same vertices, faces and UVs).

46 GT4s over 48 SVECTORs: a cross 96 wide and 144 tall, 8 thick, built with bevels. Every quad
has (u, v, w, h, flags) in D_800B0F94: palette 0x1A0 + (flags & 0xF), and (flags >> 4) picks
one of 8 ways of laying the rectangle on the quad (flipped / turned). Page 0x1C (F_GAME's area),
drawn opaque, one-sided (the game skips a quad when NCLIP < 0).

In game it rises from below the screen, spinning about its upright axis (+0x60 a frame from
0x400) with a fixed tilt of 0x40 about Z, while circling 0x60 around a point 0x180 in front of
the camera. Exported upright at the origin, with one looping animation, spin (128 frames: 0x60
a frame, tilt included; it starts face-on rather than at the game's quarter turn, which only
shifts where the loop begins).

Giant_Cross          Alucard's (F_GAME.BIN)
Giant_Cross_Richter  Richter's (F_GAME2.BIN), only when its pictures differ from Alucard's
"""
import numpy as np

from model import Clip, Model
from psx import rot_matrix
from sotngfx import VramBuilder

FACES = 0x800B0CB4          # SVECTOR*[46][4]
UVS = 0x800B0F94            # u8[46][5]
N_FACES = 46
TPAGE = 0x1C

# (flags >> 4) -> which corner of the rectangle (0 = u, 1 = u + w; 0 = v, 1 = v + h) each of the
# primitive's 4 vertices gets (EntityGiantSpinningCross's switch)
CORNERS = {
    0: [(0, 0), (1, 0), (0, 1), (1, 1)],
    1: [(1, 0), (0, 0), (1, 1), (0, 1)],
    2: [(0, 1), (1, 1), (0, 0), (1, 0)],
    3: [(1, 1), (0, 1), (1, 0), (0, 0)],
    4: [(1, 1), (1, 0), (0, 1), (0, 0)],
    5: [(0, 1), (0, 0), (1, 1), (1, 0)],
    6: [(1, 0), (1, 1), (0, 0), (0, 1)],
    7: [(0, 0), (0, 1), (1, 0), (1, 1)],
}


def _build(files, name, richter, info):
    vb = VramBuilder(files)
    vb.init_game(richter=richter)
    vb.finish()
    dra = vb.dra
    m = Model(name, name, info)
    for i in range(N_FACES):
        v = [dra.svectors(dra.u32(FACES + 16 * i + 4 * k), 1)[0] for k in range(4)]
        u0, v0, w, h, fl = dra.bytes(UVS + 5 * i, 5)
        uv = [(u0 + cu * w, v0 + cv * h) for cu, cv in CORNERS.get(fl >> 4, CORNERS[0])]
        # the primitive's vertices are v[0], v[1], v[3] (RTPT) and v[2] (RTPS -> x3)
        m.quad("cross", [v[0], v[1], v[3], v[2]], uv, tpage=TPAGE, clut=0x1A0 + (fl & 0xF))
    c = Clip("spin", 128)
    c.track("cross", r=[rot_matrix(0, (0x60 * t) & 0xFFF, 0x40) for t in range(128)])
    m.clips.append(c)
    return m, vb


def rip(files, opts):
    out = [_build(files, "Giant_Cross", False, "Cross item crash: the giant spinning cross (Alucard)")]
    if files.exists("BIN/F_GAME2.BIN"):
        rm, rvb = _build(files, "Giant_Cross_Richter", True, "Cross item crash: the giant spinning cross (Richter)")
        a = out[0][1].vram.mem[0x100:0x200, 0x300:0x340]
        b = rvb.vram.mem[0x100:0x200, 0x300:0x340]
        pa, pb = out[0][1].palette(0x1A0, 16 * 16), rvb.palette(0x1A0, 16 * 16)
        if not (np.array_equal(a, b) and np.array_equal(pa, pb)):
            out.append((rm, rvb))
    return out
