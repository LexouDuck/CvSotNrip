"""
A ripped model (Ripped) as a riplib.model.Model (to_model), which riplib.export writes:
  .gltf + .bin   glTF 2.0, one node per part, unlit materials, vertex colours
  .obj + .mtl    vertex colours as 'v x y z r g b'
  .dae           COLLADA 1.4.1
  .png           textures, shared by all three

Semi-transparent faces get blended materials. glTF can only alpha-blend, so the PS1's blend
modes are approximated: half (0.5 back + 0.5 front) -> alpha 0.5; add / sub (back +/- front)
-> alpha 0.5; quarter (back + 0.25 front) -> alpha 0.25. The material name keeps the original
mode (e.g. tex03_add) so it can be fixed up by hand. Faces the game draws from both sides get
double-sided materials (name ending in _2s).
"""
import numpy as np

from model import quat, rot_to_export, to_export
from riplib import model as rm

BLEND_ALPHA = {"half": 0.5, "add": 0.5, "sub": 0.5, "quarter": 0.25}
GENERATOR = "CvSotNrip"


class Ripped:
    """What the writers need: name, materials {key: dict}, objects [(part, prims)], and the
    Model itself for the parts' pivots and the animation clips."""

    def __init__(self, name, materials, objects, model=None):
        self.name, self.materials, self.objects = name, materials, objects
        self.model = model

    def node_t(self, part):
        return to_export(self.model.pivot(part)) if self.model else np.zeros(3)

    @property
    def clips(self):
        return self.model.clips if self.model else []


def _clip_trs(clip, part):
    """Export-space (translations (N,3), quaternions (N,4) xyzw, scales (N,) or None)."""
    tr = clip.tracks[part]
    t = to_export(tr["t"])
    q = np.array([quat(rot_to_export(r)) for r in tr["r"]])
    for i in range(1, len(q)):          # keep neighbouring keys on the same hemisphere
        if np.dot(q[i], q[i - 1]) < 0:
            q[i] = -q[i]
    return t, q, tr["s"]


def _tex_file(model, mat):
    return f"{model.name}_tex{mat['slot']:02d}.png"


def _sorted_keys(model):
    return sorted(model.materials, key=lambda k: model.materials[k]["name"])


def first_frame(model):
    """A copy of `model` (Ripped) posed at the first frame of its first clip (or the frame its
    Model names as preview_frame), without clips: node transforms and morph weights baked into
    the vertices, parts hidden then (and triangles collapsed to nothing) left out."""
    clip = model.clips[0] if model.clips else None
    fi = getattr(model.model, "preview_frame", 0) if model.model else 0
    if clip is not None:
        fi = min(fi, clip.frames - 1)
    objects = []
    for oname, prims in model.objects:
        t, r, sc, w = model.node_t(oname), np.eye(3), 1.0, None
        if model.model and oname in model.model.hidden:
            sc = 0.0
        if clip is not None and oname in clip.tracks:
            tt, q, s = _clip_trs(clip, oname)
            t, r, sc = tt[fi], _q2m(q[fi]), (1.0 if s is None else float(s[fi]))
        if clip is not None and oname in clip.weights:
            w = np.asarray(clip.weights[oname], float)[fi]
        if sc == 0.0:
            continue
        baked = []
        for p in prims:
            pos = p["pos"].astype(float)
            if w is not None and p.get("targets"):
                for wi, d in zip(w, p["targets"]):
                    if wi:
                        pos = pos + wi * d
            pos = (pos * sc) @ r.T + t
            nrm = p["nrm"].astype(float) @ r.T
            if w is not None and p.get("targets"):          # the shape changed: recompute normals
                tri = pos.reshape(-1, 3, 3)
                n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
                ln = np.linalg.norm(n, axis=1)
                keep = ln > 1e-9                            # collapsed triangles are left out
                n = n[keep] / ln[keep, None]
                rows = np.repeat(keep, 3)
                p = dict(p, col=p["col"][rows], uv=p["uv"][rows],
                         tris=np.arange(3 * int(keep.sum()), dtype=np.uint32).reshape(-1, 3))
                pos, nrm = pos[rows], np.repeat(n, 3, axis=0)
                if not len(pos):
                    continue
            q = dict(p, pos=pos.astype(np.float32), nrm=nrm.astype(np.float32), targets=[])
            baked.append(q)
        if baked:
            objects.append((oname, baked))
    return Ripped(model.name, model.materials, objects)


def _q2m(q):
    x, y, z, w = q
    return np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                     [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                     [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])


def to_model(model, extras=None):
    """The riplib.model.Model of a Ripped: one node per part, at its pivot (scaled to nothing
    while hidden), morph targets, and the clips; riplib.export writes it."""
    out = rm.Model(model.name, source="Castlevania: Symphony of the Night (PS1)", generator=GENERATOR,
                   extras=extras)
    used = {p["material"] for _o, prims in model.objects for p in prims}
    images, mats = {}, {}
    for k in _sorted_keys(model):
        if k not in used:
            continue
        m = model.materials[k]
        tex = None
        if m["texture"] is not None:
            if m["slot"] not in images:
                images[m["slot"]] = rm.Image(_tex_file(model, m)[:-4], m["texture"])
            tex = rm.Texture(images[m["slot"]], wrap="clamp", filter="nearest")
        if m["blend"]:
            mode, alpha = "BLEND", BLEND_ALPHA[m["blend"]]
        else:
            mode, alpha = ("MASK" if tex is not None else "OPAQUE"), 1.0
        mats[k] = out.add_material(rm.Material(m["name"], tex, color=(1.0, 1.0, 1.0, alpha), alpha_mode=mode,
                                               double_sided=bool(m["two_sided"]), blend=m["blend"]))
    hidden = model.model.hidden if model.model else set()
    node_of = {}
    for oname, prims in model.objects:
        if not prims:
            continue
        rp = [rm.Primitive(mats[p["material"]], p["pos"], p["tris"], nrm=p["nrm"], col=p["col"],
                           uv=p["uv"] if model.materials[p["material"]]["texture"] is not None else None,
                           targets=p.get("targets") or None) for p in prims]
        nt = len(prims[0].get("targets") or [])
        mesh = rm.Mesh(oname, rp, weights=[0.0] * nt if nt else None)
        node_of[oname] = out.add_mesh(mesh, t=model.node_t(oname), s=(0.0, 0.0, 0.0) if oname in hidden else None)
    for clip in model.clips:
        times = np.arange(clip.frames, dtype=np.float32) / clip.fps
        chans = []
        for part in clip.tracks:
            if part not in node_of:
                continue
            t, q, sc = _clip_trs(clip, part)
            chans += [rm.Channel(node_of[part], "translation", times, t),
                      rm.Channel(node_of[part], "rotation", times, q)]
            if sc is not None:
                chans.append(rm.Channel(node_of[part], "scale", times, np.repeat(sc[:, None], 3, 1), "STEP"))
        for part, w in clip.weights.items():
            if part in node_of:
                chans.append(rm.Channel(node_of[part], "weights", times, np.asarray(w, np.float32)))
        out.animations.append(rm.Animation(clip.name, chans, fps=clip.fps, frames=clip.frames))
    return out
