"""
Darkwing Bat's wings (the boss of the Reverse Colosseum's tower, ST/RNZ1; sotn-decomp
src/st/rnz1/e_dw_batwings.c). The body is a sprite; each wing is 3D: an inner and an outer
panel (8 SVECTORs, positive_vecs / negative_vecs, 128 units of chord), with the membrane's
front on texture page 0x13 and its back, drawn darker (grey 0x40), on page 0x12 (palette 0x200).

Each wing has a small spring simulation (batWingStruct, func_us_801AB198): the inner panel
turns by (0, unkE, unk10 / 0x100), the outer one by (0, unk24, unk28 / 0x100), the panels'
trailing corners without the Y turn (so the membrane twists). The game places the outer panel
at the projected joint rather than chaining it to the inner one; here it sits at the joint in
3D. Exported in the wings' own frame (x span, z chord); the game then turns the whole thing
to face the camera (RotMatrixY 0x400, RotMatrixX -0x100).

Animations (the simulation replayed; morph targets, glTF only, one key every 2 frames):
  fly    func_us_801AB768, the flapping flight; one ~103-frame beat once it has settled
  hover  func_us_801ABA38; one 126-frame cycle
  swoop  func_us_801ABB58, the dive; repeats exactly every 160 frames
Rest pose: wings spread flat.
"""
import math

import numpy as np

from model import Clip, Model
from psx import rot_y, rot_z
from sotngfx import VramBuilder

POS_VECS, NEG_VECS = 0x80181260, 0x801812B8      # SVECTOR* [6] each (RNZ1 data 0x1220)
FRONT_UV = [[(0x80, 4), (0x80, 0x20), (0xF0, 4), (0xF0, 0x10)],
            [(0x80, 0x20), (0x80, 0x48), (0xF0, 0x10), (0xF0, 0x48)]]
BACK_UV = [[(0x80, 0x44), (0x80, 0x24), (0xF0, 0x44), (0xF0, 0x34)],
           [(0x80, 0x24), (0x80, 0), (0xF0, 0x34), (0xF0, 0)]]
FIX = 0x10000


def _rcos(a):
    return int(round(4096 * math.cos((a & 0xFFF) * 2 * math.pi / 4096)))


def _div(a, b):
    q = abs(a) // abs(b)
    return q if (a >= 0) == (b >= 0) else -q


def _s16(v):
    v &= 0xFFFF
    return v - 0x10000 if v & 0x8000 else v


class _Wing:
    """batWingStruct; field names after their offsets."""

    def __init__(self):
        self.u0 = self.u4 = self.u8 = self.uE = self.u10 = 0
        self.u14 = self.u18 = self.u1C = self.u28 = 0
        self.u24 = -0x80
        self.step = self.sub = 0

    def angles(self):
        return self.uE, _div(self.u10, 0x100), self.u24, _div(self.u28, 0x100)

    def physics(self):                                  # func_us_801AB198
        v2 = _div(self.u8 * 0x50, 0x100)
        self.u4 = _div(v2 * _rcos(self.uE), 0x1000) + _div(_div(self.u18 * _rcos(_div(self.u28, 0x100)), 0x1000) * 0x3E, 0x100)
        self.u8 += self.u0 - self.u4
        self.u10 += self.u8
        v2 = _div((self.u1C + self.u8) * 0x90, 0x100)
        self.u18 = _div(v2 * _rcos(self.u24), 0x1000)
        self.u1C += self.u14 - self.u18
        self.u28 += self.u1C
        if self.u10 > 7 * FIX // 2:
            self.u10, self.u8 = 7 * FIX // 2, 0
        if self.u10 < -5 * FIX // 2:
            self.u10, self.u8 = -5 * FIX // 2, 0
        if self.u28 - self.u10 > 5 * FIX:
            self.u28, self.u1C = self.u10 + 5 * FIX, 0
        if self.u28 - self.u10 < -5 * FIX // 2:
            self.u28, self.u1C = self.u10 - 5 * FIX // 2, 0

    def fly(self):                                      # func_us_801AB768
        if self.step == 0:
            if self.uE < 0x200:
                self.uE = _s16(self.uE + 0x10)
            if self.u24 > -0x100:
                self.u24 -= 0x18
            if self.sub == 0:
                if self.u8 > -0x3000:
                    self.u0 -= 0x80
                if self.u10 < 0:
                    self.u0 += 0x60
                    if self.u1C > -0x4000:
                        self.u14 -= 0x200
                if self.u10 < -3 * FIX // 2:
                    self.u0, self.sub = 0, 1
            elif self.sub == 1:
                if self.u1C > -0x4000:
                    self.u14 -= 0x180
                if self.u28 - self.u10 <= -FIX:
                    self.u14, self.sub, self.step = 0, 0, 1
        elif self.step == 1:
            if self.uE > -0x20:
                self.uE = _s16(self.uE - 0x10)
            if self.u24 < 0x20:
                self.u24 += 0x28
            if self.sub == 0:
                if self.u8 < 0x4000:
                    self.u0 += 0x60
                if self.u28 - self.u10 < -FIX // 2:
                    self.u14 += 0x180
                else:
                    self.sub = 1
            elif self.sub == 1:
                if self.u8 < 0x4000:
                    self.u0 += 0x60
                if self.u10 > 3 * FIX // 2:
                    self.u0, self.sub = 0, 2
            elif self.sub == 2:
                if self.u1C < 0x4000:
                    self.u14 += 0xE0
                if self.u28 - self.u10 >= 7 * FIX // 4:
                    self.u14, self.sub, self.step = 0, 0, 0

    def hover(self):                                    # func_us_801ABA38
        s1 = s0 = 0
        if self.step == 3:
            s1 += 0x80
            s0 += 0xC0
        if self.step in (1, 3):
            s0 -= 0xC0
        s1 = _s16(s1 + (-0x80 - self.uE))
        self.uE = _s16(self.uE + _div(s1, 16))
        self.u0 = _div(-FIX // 2 - self.u10, 16)
        s0 = _s16(s0 + (0x40 - self.u24))
        self.u24 += _div(s0, 16)
        self.u14 = _div(-FIX - self.u28, 32)
        if abs(s1 + s0) < 0x20:
            self.step = (self.step + 1) & 3

    def swoop(self):                                    # func_us_801ABB58
        if self.step == 0:
            self.uE = _s16(self.uE + _div(_s16(0x140 - self.uE), 8))
            self.u24 += _div(_s16(0x100 - self.u24), 8)
            if self.sub == 0:
                if self.u8 > -FIX // 2:
                    self.u0 -= 0x180
                if self.u10 < -2 * FIX:
                    self.u0, self.sub, self.u14 = 0, 1, -0x2000
            elif self.sub == 1:
                if self.u1C > -FIX // 2:
                    self.u14 -= 0x100
                if self.u28 < 0:
                    self.u14, self.sub, self.step = 0, 0, 1
        elif self.step == 1:
            self.uE = _s16(self.uE + _div(_s16(0x100 - self.uE), 8))
            self.u24 += _div(_s16(0x180 - self.u24), 8)
            if self.sub == 0:
                if self.u8 < FIX // 2:
                    self.u0 += 0xC0
                if self.u1C < FIX // 2:
                    self.u14 += 0xC0
                if self.u10 > 3 * FIX // 2:
                    self.u0, self.sub = 0, 1
            elif self.sub == 1:
                if self.u1C < FIX // 2:
                    self.u14 += 0xC0
                if self.u28 - self.u10 >= 2 * FIX:
                    self.u14, self.sub, self.step = 0, 0, 0


def _simulate(mode, start, length):
    w = _Wing()
    out = []
    for f in range(start + length):
        getattr(w, mode)()
        w.physics()
        if f >= start:
            out.append(w.angles())
    return out


def _wing_points(v, angles, sign):
    """The 6 corners (P_b, P_a = joint, P_c, Q_c, Q_a, Q_b) of a wing for one set of angles."""
    ry1, rz1, ry2, rz2 = [a * sign for a in angles]
    r1, r1t = rot_z(rz1) @ rot_y(ry1), rot_z(rz1)
    r2, r2t = rot_z(rz2) @ rot_y(ry2), rot_z(rz2)
    pa, pb, pc = r1 @ v[0], r1 @ v[1], r1t @ v[2]
    qa, qb, qc = pa + r2 @ v[3], pa + r2 @ v[4], pa + r2t @ v[5]
    return pb, pa, pc, qc, qa, qb


def _quads(pts):
    pb, pa, pc, qc, qa, qb = pts
    return [[pb, pa, pc, qc], [pa, qa, qc, qb]]


def rip(files, opts):
    vb = VramBuilder(files)
    vb.init_game()
    ovl = vb.load_stage("ST", "RNZ1", **opts.get("RNZ1", {}))
    vb.finish()
    clips = [("fly", _simulate("fly", 919, 104)), ("hover", _simulate("hover", 238, 127)),
             ("swoop", _simulate("swoop", 179, 161))]
    keys = []                        # (clip index, angles) of every morph target
    for ci, (_n, frames) in enumerate(clips):
        keys += [(ci, frames[f]) for f in range(0, len(frames), 2)]
    m = Model("Darkwing_Bat_Wings", "Darkwing_Bat_Wings", "Darkwing Bat's wings (Reverse Colosseum boss)")
    rev = [1, 0, 3, 2]
    for part, table, sign in (("wing_right", POS_VECS, 1), ("wing_left", NEG_VECS, -1)):
        v = [np.array(ovl.svectors(ovl.u32(table + 4 * i), 1)[0], float) for i in range(6)]
        rest = _quads(_wing_points(v, (0, 0, 0, 0), sign))
        tg = [_quads(_wing_points(v, a, sign)) for _ci, a in keys]
        for qi in range(2):
            # wing 0 shows its front when NCLIP <= 0, wing 1 (mirrored) when >= 0
            front, back = (rev, [0, 1, 2, 3]) if sign > 0 else ([0, 1, 2, 3], rev)
            for order, uv, page, grey in ((front, FRONT_UV[qi], 0x13, 0x80), (back, BACK_UV[qi], 0x12, 0x40)):
                m.quad(part, [rest[qi][k] for k in order], [uv[k] for k in order], tpage=page, clut=0x200,
                       col=[(grey,) * 3] * 4, targets=[[t[qi][k] for k in order] for t in tg])
    for ci, (name, frames) in enumerate(clips):
        idx = [k for k, (c, _a) in enumerate(keys) if c == ci]
        c = Clip(name, len(idx), fps=30)
        w = np.zeros((len(idx), len(keys)))
        for row, k in enumerate(idx):
            w[row, k] = 1.0
        c.weights["wing_right"] = c.weights["wing_left"] = w
        m.clips.append(c)
    return [(m, vb)]
