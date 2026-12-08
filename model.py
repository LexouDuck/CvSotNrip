"""
A ripped model: named parts made of PS1-style textured polygons (in the game's own 3D
coordinates), turned into per-material triangle lists with cropped PNG textures.

The game's 3D space is the GTE's: x right, y down, z away from the camera. Exported models
are Y-up and right-handed: (x, y, z) -> (x, -y, -z) * SCALE, a 180-degree turn about X, so
the game's camera (at the origin looking down +z, screen y down) becomes a camera looking
down -Z with Y up and sees the same picture. The PS1 treats polygons that are clockwise on
screen as front faces, glTF the counter-clockwise ones, so every face's winding is reversed.
"""
import math

import numpy as np

from psx import decode_page

SCALE = 1.0 / 100          # 1 game unit = 1 cm


class Face:
    __slots__ = ("pos", "uv", "tpage", "clut", "col", "blend", "two_sided")

    def __init__(self, pos, uv=None, tpage=None, clut=None, col=None, blend=None, two_sided=False):
        self.pos = [tuple(float(c) for c in p) for p in pos]
        self.uv = uv
        self.tpage, self.clut = tpage, clut
        self.col = col              # per-vertex (r, g, b) 0..255, 128 = neutral, or None
        self.blend = blend          # None, 'half', 'add', 'sub', 'quarter'
        self.two_sided = two_sided


class Model:
    def __init__(self, name, folder, info=""):
        self.name = name            # file name base
        self.folder = folder        # output sub-folder
        self.info = info
        self.parts = []             # [(part name, [Face])]
        self.loaded = []            # extra graphics banks / palettes found for it (report)

    def part(self, name):
        for n, faces in self.parts:
            if n == name:
                return faces
        faces = []
        self.parts.append((name, faces))
        return faces

    def tri(self, part, p, uv=None, **kw):
        self.part(part).append(Face(p, uv, **kw))

    def quad(self, part, p, uv=None, **kw):
        """A GT4-style quad: vertices 0 1 / 2 3 (top row, bottom row), drawn as 0-1-2 and 1-3-2."""
        self.part(part).append(Face(p, uv, **kw))

    def face_count(self):
        return sum(len(f) for _n, f in self.parts)


def quad_uv(u0, v0, u1, v1):
    """UVs of a GT4 that maps the rectangle (u0, v0)-(u1, v1) in the usual 0 1 / 2 3 order."""
    return [(u0, v0), (u1, v0), (u0, v1), (u1, v1)]


def _tris(n):
    # The PS1 draws a polygon that is clockwise on screen (NCLIP > 0) as its front, glTF/OBJ/DAE
    # the counter-clockwise ones: every face is turned round. Quads are 0 1 / 2 3.
    return [(0, 2, 1)] if n == 3 else [(0, 2, 1), (1, 2, 3)]


def build(model, vram_builder, vram=None):
    """-> (materials {key: dict(name, texture RGBA array|None, slot, blend, two_sided)},
           objects [(part name, [dict(pos, nrm, col, uv, tris, material)])])"""
    vram = vram or vram_builder.vram
    # group faces by material
    keys = []
    for _n, faces in model.parts:
        for f in faces:
            k = (f.tpage, f.clut, f.blend, f.two_sided) if f.uv is not None else (None, None, f.blend, f.two_sided)
            if k not in keys:
                keys.append(k)
    # one texture per (tpage, clut): crop the page to the texels used
    tex_keys = []
    for k in keys:
        if k[0] is not None and k[:2] not in tex_keys:
            tex_keys.append(k[:2])
    textures = {}
    for slot, (tpage, clut) in enumerate(tex_keys):
        us, vs = [], []
        for _n, faces in model.parts:
            for f in faces:
                if f.uv is not None and (f.tpage, f.clut) == (tpage, clut):
                    us += [u for u, _v in f.uv]
                    vs += [v for _u, v in f.uv]
        u0, u1, v0, v1 = int(math.floor(min(us))), int(math.ceil(max(us))), int(math.floor(min(vs))), int(math.ceil(max(vs)))
        u1, v1 = min(u1, 255), min(v1, 255)
        depth = (tpage >> 7) & 3
        vram_builder.ensure_texture(tpage, u0, v0, u1, v1, model.loaded)
        if depth != 2:
            vram_builder.ensure_palette(clut, 256 if depth == 1 else 16, model.loaded)
        pal = vram_builder.palette(clut, 256 if depth == 1 else 16) if depth != 2 else None
        page = decode_page(vram, tpage, pal)
        crop = page[v0:v1 + 1, u0:u1 + 1]
        textures[(tpage, clut)] = dict(img=crop, u0=u0, v0=v0, w=u1 + 1 - u0, h=v1 + 1 - v0, slot=slot)
    materials = {}
    for k in keys:
        tpage, clut, blend, two = k
        t = textures.get((tpage, clut))
        name = f"tex{t['slot']:02d}" if t else "untextured"
        if blend:
            name += "_" + blend
        if two:
            name += "_2s"
        materials[k] = dict(name=name, texture=t["img"] if t else None, slot=t["slot"] if t else -1,
                            blend=blend, two_sided=two)
    objects = []
    for pname, faces in model.parts:
        groups = {}
        for f in faces:
            k = (f.tpage, f.clut, f.blend, f.two_sided) if f.uv is not None else (None, None, f.blend, f.two_sided)
            groups.setdefault(k, []).append(f)
        prims = []
        for k, fs in groups.items():
            pos, nrm, col, uv, tris = [], [], [], [], []
            t = textures.get(k[:2])
            for f in fs:
                p = np.array(f.pos) * [1, -1, -1] * SCALE
                n = len(p)
                for a, b, c in _tris(n):
                    nv = np.cross(p[b] - p[a], p[c] - p[a])
                    ln = np.linalg.norm(nv)
                    nv = nv / ln if ln > 0 else np.array([0.0, 1.0, 0.0])
                    base = len(pos)
                    for i in (a, b, c):
                        pos.append(p[i])
                        nrm.append(nv)
                        cc = f.col[i] if f.col is not None else (128, 128, 128)
                        # textured: the colour tints the texture, 128 = unchanged; untextured: it is the colour
                        scale = 128.0 if f.uv is not None else 255.0
                        col.append([min(cc[0] / scale, 1.0), min(cc[1] / scale, 1.0), min(cc[2] / scale, 1.0), 1.0])
                        if t:
                            u, v = f.uv[i]
                            uv.append([(u - t["u0"]) / t["w"], (v - t["v0"]) / t["h"]])
                        else:
                            uv.append([0.0, 0.0])
                    tris.append([base, base + 1, base + 2])
            prims.append(dict(pos=np.array(pos, np.float32), nrm=np.array(nrm, np.float32),
                              col=np.array(col, np.float32), uv=np.array(uv, np.float32),
                              tris=np.array(tris, np.uint32), material=k))
        objects.append((pname, prims))
    return materials, objects
