"""
PlayStation helpers: VRAM (1024x512 16-bit words), texture page decoding, and the
fixed-point GTE maths SotN's 3D code uses (angles: 4096 = 360 degrees, 1.0 = 4096).
"""
import math

import numpy as np


def u16(b, o):
    return b[o] | (b[o + 1] << 8)


def s16(b, o):
    v = u16(b, o)
    return v - 0x10000 if v & 0x8000 else v


def u32(b, o):
    return b[o] | (b[o + 1] << 8) | (b[o + 2] << 16) | (b[o + 3] << 24)


def s32(b, o):
    v = u32(b, o)
    return v - 0x100000000 if v & 0x80000000 else v


class VRAM:
    W, H = 1024, 512

    def __init__(self):
        self.mem = np.zeros((self.H, self.W), np.uint16)
        self.written = np.zeros((self.H, self.W), bool)

    def load_image(self, x, y, w, h, data):
        """LoadImage: w x h 16-bit words from bytes `data` to (x, y)."""
        n = w * h
        arr = np.frombuffer(bytes(data[:n * 2]).ljust(n * 2, b"\0"), "<u2").reshape(h, w)
        x0, y0 = x % self.W, y % self.H
        w2, h2 = min(w, self.W - x0), min(h, self.H - y0)
        self.mem[y0:y0 + h2, x0:x0 + w2] = arr[:h2, :w2]
        self.written[y0:y0 + h2, x0:x0 + w2] = True

    def load_tpage(self, data, depth, x, y, w, h):
        """LoadTPage: w x h *pixels* of depth 0 (4bpp) / 1 (8bpp) / 2 (16bpp)."""
        ww = {0: (w + 3) // 4, 1: (w + 1) // 2, 2: w}[depth]
        self.load_image(x, y, ww, h, data)

    @staticmethod
    def texel_rect(tpage, u0, v0, u1, v1):
        """VRAM words (x0, y0, x1, y1), end exclusive, holding texels u0..u1 x v0..v1 of a page."""
        depth = (tpage >> 7) & 3
        per = {0: 4, 1: 2}.get(depth, 1)
        tx, ty = (tpage & 0xF) * 64, ((tpage >> 4) & 1) * 256
        return tx + u0 // per, ty + v0, tx + u1 // per + 1, ty + v1 + 1

    def store_image(self, x, y, w, h):
        return self.mem[y:y + h, x:x + w].copy()

    # ---- texture decoding
    def page_indices(self, tpage, depth=None):
        """Palette indices (or raw 16-bit colours for 16bpp) of the 256x256 texture page."""
        tx, ty = (tpage & 0xF) * 64, ((tpage >> 4) & 1) * 256
        if depth is None:
            depth = (tpage >> 7) & 3
        if depth == 0:
            words = self._wrap(tx, ty, 64, 256)
            out = np.zeros((256, 256), np.uint16)
            for k in range(4):
                out[:, k::4] = (words >> (4 * k)) & 0xF
            return out
        if depth == 1:
            words = self._wrap(tx, ty, 128, 256)
            out = np.zeros((256, 256), np.uint16)
            out[:, 0::2] = words & 0xFF
            out[:, 1::2] = words >> 8
            return out
        return self._wrap(tx, ty, 256, 256)

    def _wrap(self, x, y, w, h):
        xs = (np.arange(w) + x) % self.W
        ys = (np.arange(h) + y) % self.H
        return self.mem[np.ix_(ys, xs)]

    def clut(self, clut_x, clut_y, n):
        return self._wrap(clut_x, clut_y, n, 1)[0]


def rgba5551(words, transparent_black=True):
    """16-bit PS1 colours -> (..., 4) uint8 RGBA. Colour 0x0000 is see-through on the PS1."""
    w = words.astype(np.uint32)
    r = (w & 31) * 255 // 31
    g = ((w >> 5) & 31) * 255 // 31
    b = ((w >> 10) & 31) * 255 // 31
    a = np.where((w == 0) & transparent_black, 0, 255)
    return np.stack([r, g, b, a], -1).astype(np.uint8)


def decode_page(vram, tpage, clut_words, depth=None):
    """256x256 RGBA image of a texture page, using palette `clut_words` (16 or 256 colours)."""
    idx = vram.page_indices(tpage, depth)
    if depth is None:
        depth = (tpage >> 7) & 3
    if depth == 2:
        return rgba5551(idx)
    pal = np.zeros(256, np.uint16)
    pal[:len(clut_words)] = clut_words
    return rgba5551(pal[idx])


# ----------------------------------------------------------------------------- GTE maths

ONE = 4096


def _sc(a):
    a = (a & 0xFFF) * 2 * math.pi / 4096
    return math.sin(a), math.cos(a)


def rot_x(a):
    s, c = _sc(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_y(a):
    s, c = _sc(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]])


def rot_z(a):
    s, c = _sc(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def rot_matrix(vx, vy, vz):
    """PsyQ RotMatrix: M = Rx(vx) . Ry(vy) . Rz(vz) (a vector is turned about Z, then Y, then X)."""
    return rot_x(vx) @ rot_y(vy) @ rot_z(vz)


def rot_matrix_yxz(vx, vy, vz):
    return rot_y(vy) @ rot_x(vx) @ rot_z(vz)


def rot_matrix_zyx(vx, vy, vz):
    return rot_z(vz) @ rot_y(vy) @ rot_x(vx)


class Xform:
    """A GTE rotation + translation: p' = R p + t (what RTPS applies before the perspective)."""

    def __init__(self, r=None, t=(0, 0, 0)):
        self.r = np.eye(3) if r is None else np.asarray(r, float)
        self.t = np.asarray(t, float)

    def apply(self, p):
        return self.r @ np.asarray(p, float) + self.t
