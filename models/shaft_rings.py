"""
The three rings spinning around Shaft's crystal ball (BOSS fight in the Reverse Center,
ST/RCEN; sotn-decomp src/st/rcen/e_shaft_meridian_rings.c).

Each ring is one textured square (ring_vertices: 96, 112 and 128 units across, UVs from
ring_textures) on page 0x15 with palette 0x201, turned every frame by RotMatrix of an angle
that grows by ring_rotation_speeds. The game cuts each square in two through its centre only
so that the near half can be drawn in front of the ball and the far half behind it; exported
whole, one part per ring, double-sided (the game doesn't cull them).

Animation 'spin': the rings' rotations from the start of the fight. The three angles of all
three rings come back to their start together after 2048 frames, so the clip loops. (Once
Shaft is beaten they turn at half speed.)
"""
import numpy as np

from model import Clip, Model, quad_uv
from psx import rot_matrix
from sotngfx import VramBuilder

SEG = 0x801815D4                    # RCEN e_shaft_meridian_rings data
TEXTURES = SEG                      # RingTexture[3]: u0 v0 u1 v1, s16 uCenter vCenter halfSize prio
VERTICES = SEG + 0x24               # SVECTOR[3][4]
SPEEDS = SEG + 0xB4                 # SVECTOR[3]
LOOP = 2048


def rip(files, opts):
    vb = VramBuilder(files)
    vb.init_game()
    ovl = vb.load_stage("ST", "RCEN", **opts.get("RCEN", {}))
    vb.finish()
    m = Model("Shaft_Rings", "Shaft_Rings", "the rings around Shaft's crystal ball (Reverse Center)")
    c = Clip("spin", LOOP)
    for i in range(3):
        t = ovl.bytes(TEXTURES + 12 * i, 4)
        q = [tuple(v) for v in ovl.svectors(VERTICES + 32 * i, 4)]
        part = f"ring{i}"
        m.quad(part, q, quad_uv(t[0], t[1], t[2], t[3]), tpage=0x15, clut=0x201, two_sided=True)
        sp = ovl.svectors(SPEEDS + 8 * i, 1)[0]
        c.track(part, r=[rot_matrix(*(sp * f)) for f in range(LOOP)])
    m.clips.append(c)
    return [(m, vb)]
