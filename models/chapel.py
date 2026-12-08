"""
The 3D hall of stained-glass windows behind the Royal Chapel (ST/DAI; sotn-decomp
src/st/e_stained_glass.h). Two entities draw it with the GTE every frame:

EntityStainedGlass: 12 window panels (glass_points, 416 x 384 units) turned 90 degrees
  about Y (y_vals) and lined up along both walls (params: x = +-256, depth z), tinted darker
  with distance (colors). The right-hand windows are drawn additively over a white backing
  (palette PAL_FILL_WHITE) and each casts a patch of light on the floor (light_points, turned
  about Y and Z). Between each of those windows and its patch the game adds a ray of light, a
  quad it places in screen space, tinted purple to green: REBUILT in 3D here ('light_rays').
EntityStainedGlassBackground: the ribs of the vaulted ceiling (bg_points, 384 x 128, at
  trans_vectors) each drawn as two mirrored halves with palettes faded towards the dark grey
  background (StainedGlassBlendPalette), plus the doorway at the far end and the strip of
  light on the floor, which the game places in screen space: they are put back in 3D here
  at the depth the game projects them from.

The whole thing is exported as one scene, in the camera's space (the game's camera sits at
the origin, looking down +z; exported Y-up, looking down -z).
"""
import numpy as np

from model import Model, quad_uv
from psx import rot_matrix, rot_y, rot_z
from sotngfx import VramBuilder

TPAGE = 15
PAL_GLASS, PAL_BG, PAL_GLASS_LIGHT, PAL_BG_LIGHT, PAL_FILL_WHITE = 0xE, 0xF, 0x204, 0x205, 0x15F
GEOM_H = 1024
# DAI e_stained_glass data (segment 0x2564)
A = dict(glass=0x80182574, light=0x80182594, params=0x801825B4, yvals=0x80182674, colors=0x8018268C,
         bg=0x801826C4, trans=0x801826EC)


def blend_palette(vb, src, dst, steps, rgb):
    """StainedGlassBlendPalette: palettes dst.. dst+steps-1 fade palette src towards rgb."""
    pal = vb.clut[src * 16:src * 16 + 16].astype(int)
    tgt = [c // 8 for c in rgb]
    for step in range(steps):
        f = step * 4096 // steps
        for i, c in enumerate(pal):
            if not c & 0x7FFF:
                continue
            ch = [(c & 31), (c >> 5) & 31, (c >> 10) & 31]
            ch = [(ch[k] * (4096 - f) + tgt[k] * f) >> 12 for k in range(3)]
            vb.clut[(dst + step) * 16 + i] = (c & 0x8000) | ch[0] | (ch[1] << 5) | (ch[2] << 10)


def rip(files, opts):
    vb = VramBuilder(files)
    vb.init_game()
    ovl = vb.load_stage("ST", "DAI", **opts.get("DAI", {}))
    blend_palette(vb, PAL_BG, PAL_BG_LIGHT, 16, (24, 24, 24))
    vb.finish()
    m = Model("Royal_Chapel_Hall", "Royal_Chapel_Hall",
              "Royal Chapel stained-glass hall background (camera at the origin)")

    def sv(a, n):
        return [np.array(p, float) for p in ovl.svectors(a, n)]

    glass = sv(A["glass"], 4)
    light = sv(A["light"], 4)
    glass_uv = quad_uv(4, 1, 28, 174)
    for i in range(12):
        pa = A["params"] + 16 * i
        tx, ty, tz, depth = ovl.s32(pa), ovl.s32(pa + 4), ovl.s32(pa + 8), ovl.s32(pa + 12)
        yv = ovl.s16(A["yvals"] + 2 * i)
        r, g, b, cd = ovl.bytes(A["colors"] + 4 * i, 4)
        R = rot_y(yv)
        T = np.array([tx, ty, tz + 1024.0])
        pts = [R @ p + T for p in glass]
        col = [(r, g, b)] * 4
        if tx > 0:
            m.quad("windows_right", pts, glass_uv, tpage=TPAGE, clut=PAL_GLASS, col=col, blend="add", two_sided=True)
            # the white backing the additive glass is drawn over, nudged behind it
            push = np.array([4.0, 0, 0])
            m.quad("windows_right_backing", [p + push for p in pts], glass_uv, tpage=TPAGE, clut=PAL_FILL_WHITE,
                   col=[(cd, cd, cd)] * 2 + [(cd // 2, cd // 2, cd // 2)] * 2, two_sided=True)
            RL = rot_z(-1024) @ rot_y(yv)
            TL = np.array([96.0, 256.0, tz + 1024.0])
            beam = [RL @ p + TL for p in light]
            m.quad("light_beams", beam, glass_uv, tpage=TPAGE, clut=PAL_GLASS_LIGHT,
                   col=col, blend="quarter", two_sided=True)
            # the ray from the window to its patch of light (REBUILT: the game draws it in screen
            # space): window corners 1, 0, 3 and the screen point halfway along the patch (x from
            # its corners 0 and 2, y from 0 and 1), put back in 3D where the camera ray through
            # that point meets the patch's plane. The glass UVs and PAL_FILL_WHITE make it the
            # window's shape in white, tinted purple -> green -> black and added to the scene.
            scr = [q[:2] / q[2] for q in beam]
            sx, sy = (scr[0][0] + scr[2][0]) / 2, (scr[0][1] + scr[1][1]) / 2
            ray = np.array([sx, sy, 1.0])
            n = np.cross(beam[1] - beam[0], beam[2] - beam[0])
            floor_pt = ray * (n @ beam[0]) / (n @ ray)
            m.quad("light_rays", [pts[1], pts[0], pts[3], floor_pt], glass_uv, tpage=TPAGE, clut=PAL_FILL_WHITE,
                   col=[(24, 8, 32), (24, 8, 32), (8, 24, 8), (0, 0, 0)], blend="add", two_sided=True)
        else:
            m.quad("windows_left", pts, glass_uv, tpage=TPAGE, clut=PAL_GLASS, col=col, two_sided=True)

    # ceiling ribs: 7 layers (trans_vectors[1..7]; [0] is the doorway, [8] is unused) of two mirrored halves
    bg = sv(A["bg"], 4)
    rib_l = quad_uv(35, 1, 92, 62)
    for idx in range(1, 8):
        ta = A["trans"] + 16 * idx
        T = np.array([ovl.s32(ta), ovl.s32(ta + 4), ovl.s32(ta + 8) + 1024.0])
        p0, p1, p2, p3 = [q + T for q in bg]
        m01, m23 = (p0 + p1) / 2, (p2 + p3) / 2
        clut = PAL_BG_LIGHT + 2 * idx
        m.quad("ceiling_ribs", [p0, m01, p2, m23], rib_l, tpage=TPAGE, clut=clut, two_sided=True)
        m.quad("ceiling_ribs", [p1, m01, p3, m23], rib_l, tpage=TPAGE, clut=clut, two_sided=True)

    # the doorway at the far end: screen-space rectangles around the projection of the origin
    # at depth trans_vectors[0].z + 1024; put back in 3D at that depth
    ta = A["trans"]
    zd = ovl.s32(ta + 8) + 1024.0
    k = zd / GEOM_H
    door_uv = quad_uv(129, 1, 174, 126)
    L = lambda sx, sy: np.array([sx * k, sy * k, zd])
    m.quad("doorway", [L(-45, -62), L(0, -62), L(-45, 62), L(0, 62)], door_uv, tpage=TPAGE, clut=5,
           col=[(32,) * 3, (48,) * 3, (64,) * 3, (48,) * 3], two_sided=True)
    m.quad("doorway", [L(45, -62), L(0, -62), L(45, 62), L(0, 62)], door_uv, tpage=TPAGE, clut=5,
           col=[(80,) * 3, (48,) * 3, (160,) * 3, (48,) * 3], two_sided=True)
    # strip of light on the floor, from the doorway to the bottom of the screen: a G4 whose far
    # end is (64, 24, 72); the game sets the near end to (200, 24, 104) but then overwrites it
    # with vertex 3's colour, still the grey 128 every prim starts with (LOW(r2) = LOW(r3))
    y_floor = 56 * k
    z_near = y_floor * GEOM_H / 194
    kn = z_near / GEOM_H
    m.quad("floor_light", [L(-8, 56), L(8, 56), np.array([-24 * kn, y_floor, z_near]),
                           np.array([24 * kn, y_floor, z_near])], None,
           col=[(64, 24, 72), (64, 24, 72), (128, 128, 128), (128, 128, 128)], two_sided=True)
    return [(m, vb)]
