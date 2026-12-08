"""
An unfinished orb attack of the prologue's final Dracula (ST/ST0; sotn-decomp src/st/st0/3C5C0.c,
func_801BC5C0, spawned in step 5 of EntityDraculaFinalForm, 2DAC8.c, with a muted sound effect).
The entity still prints a debug line (FntPrint "d_step") and its textures point at unrelated
pictures of the shared page 0x1A: the orb's triangle is a corner of the damage-number font
("3 4 5" / "CRITICAL!!"), the streams are the "Now Loading" caption. Exported as the game data
has it, textures included.

The beast form gathers energy into an orb before throwing it:

orb      an icosahedron, 12 SVECTORs (radius ~40; the same points as DRA's save crystal) and 20 GT3s (the pointer table D_80182568),
         every face with the same little triangle of picture (page 0x1A, palette 0x194, F_GAME2)
streams  four ribbons, each 9 points (2 vertices, 24 apart) along a spiral that turns about Y
         by the stream's angle a and winds in from radius 0x70 to 0x12 as a grows; each stream is
         also turned by its own fixed orientation (D_801824E8[i] x/y/z, used as the GTE colour
         matrix). The 8 quads show slices of a black-to-white strip (palette 0x19F, page 0x1A,
         u 0x7F..0xFE, v 0xE7..0xFF), the tail fading out additively.

Timeline (60 fps): the streams start at angles -64, -768, -1536, -2304 and gain 0x38 a frame,
appearing once their angle passes 0. After 64 frames the orb appears 0x500 in front of the camera
and comes to 0x180 at 8 units a frame (112 frames), turning (+0x18, +0x50, +8) a frame about
(x, y, z); 64 frames later it is thrown (left out: the game slides the whole picture sideways on
screen and peels the triangles off one by one).

Exported in camera space (camera at the origin, the game's projection distance 0x100), with one
animation, gather (240 frames): the orb's node is scaled 0 until it appears, then moves and turns;
the streams are morph targets (glTF only), one every 2 frames. At rest, the last frame: the orb at
0x180 and the streams wound in.
"""
import math

import numpy as np

from model import Clip, Model
from psx import rot_matrix, rot_y
from sotngfx import VramBuilder

ORIENT = 0x801824E8         # SVECTOR[4]: stream orientation x, y, z; pad = start angle
FACES = 0x80182568          # SVECTOR*[60]
TPAGE, PAL_ORB, PAL_STREAM = 0x1A, 0x194, 0x19F
ORB_UV = [(0x30, 0x40), (0x48, 0x40), (0x3C, 0x58)]
STEP1, APPROACH, HOLD = 64, 112, 64
FRAMES = STEP1 + APPROACH + HOLD


def _ratan2(y, x):
    return int(round(math.atan2(y, x) * 4096 / (2 * math.pi)))


def _stream(orient, angle):
    """The 9 point pairs and 9 greys of one stream at `angle` (None when not shown)."""
    if angle < 0:
        return None
    rs = rot_matrix(*orient)
    pts, greys, fade = [], [], 0
    for _j in range(9):
        r = 0x70 - int((angle * 0x5E) / 0x1800)          # C division truncates towards 0
        r = max(r, 0x12)
        m = rs @ rot_y(angle)
        pts.append((m @ (0, -12, -r) + (0, 0, 0x100), m @ (0, 12, -r) + (0, 0, 0x100)))
        if angle < 0:
            fade = min(fade + 1, 4)
            g = 0x80 - fade * 0x20
        else:
            fade, g = 0, 0x80
        angle -= _ratan2(0x10, r)
        greys.append(0x60 if angle > 0x1800 else g)
    return pts, greys


def rip(files, opts):
    if not files.exists("ST/ST0/ST0.BIN"):
        return []
    vb = VramBuilder(files)
    vb.init_game(richter=True)
    ovl = vb.load_stage("ST", "ST0", **opts.get("ST0", {}))
    vb.finish()
    m = Model("Unused_Orb", "Unused_Orb",
              "prologue: final Dracula's unfinished energy orb and its gathering streams (camera space)")

    # the orb, around its own centre (its node carries it to z = 0x180 .. 0x500)
    ptrs = [ovl.u32(FACES + 4 * i) for i in range(60)]
    rest_z = np.array([0, 0, 0x500 - 8 * APPROACH])
    for f in range(20):
        p = [ovl.svectors(a, 1)[0] + rest_z for a in ptrs[3 * f:3 * f + 3]]
        n = np.cross(np.subtract(p[1], p[0]), np.subtract(p[2], p[0]))
        order = [0, 1, 2] if np.dot(n, np.mean(p, 0) - rest_z) < 0 else [0, 2, 1]
        m.tri("orb", [p[k] for k in order], [ORB_UV[k] for k in order], tpage=TPAGE, clut=PAL_ORB)

    # the streams: angle of stream i at frame t (counting from 0) = start + 0x38 (t + 1)
    orient = [tuple(int(x) for x in v) for v in ovl.svectors(ORIENT, 4)]
    start = [ovl.s16(ORIENT + 8 * i + 6) for i in range(4)]
    keys = list(range(0, FRAMES, 2)) + [FRAMES - 1]
    centre = np.array([0.0, 0.0, 0x100])

    def quads(i, t):
        s = _stream(orient[i], start[i] + 0x38 * (t + 1))
        if s is None:
            return [[centre] * 4] * 8, [0] * 9
        pts, greys = s
        return [[pts[j][0], pts[j + 1][0], pts[j][1], pts[j + 1][1]] for j in range(8)], greys

    for i in range(4):
        rest, greys = quads(i, FRAMES - 1)
        tg = [quads(i, t)[0] for t in keys]
        for j in range(8):
            u = j * 0x10 + 0x7F
            uv = [(u, 0xE7), (u + 0xF, 0xE7), (u, 0xFF), (u + 0xF, 0xFF)]
            col = [(greys[j],) * 3, (greys[j + 1],) * 3, (greys[j],) * 3, (greys[j + 1],) * 3]
            m.quad(f"stream{i}", rest[j], uv, tpage=TPAGE, clut=PAL_STREAM, col=col, blend="add",
                   two_sided=True, targets=[t[j] for t in tg])

    c = Clip("gather", FRAMES)
    tr, rot, sc = [], [], []
    a = np.zeros(3, int)
    for t in range(FRAMES):
        if t < STEP1:
            tr.append((0, 0, 0x500)), rot.append(np.eye(3)), sc.append(0.0)
            continue
        a += (0x18, 0x50, 8)
        k = min(t - STEP1, APPROACH)
        tr.append((0, 0, 0x500 - 8 * k)), rot.append(rot_matrix(*a)), sc.append(1.0)
    c.track("orb", t=tr, r=rot, s=sc)
    m.pivots["orb"] = tr[-1]
    w = np.zeros((FRAMES, len(keys)))
    for t in range(FRAMES):
        if t in keys:
            w[t, keys.index(t)] = 1.0
        else:                                   # halfway between two keys
            k = keys.index(t - 1)
            w[t, k] = w[t, k + 1] = 0.5
    for i in range(4):
        c.weights[f"stream{i}"] = w
    m.clips.append(c)
    m.preview_frame = FRAMES - 1         # frame 0 shows nothing yet
    return [(m, vb)]
