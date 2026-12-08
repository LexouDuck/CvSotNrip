"""
Writers for static models (adapted from FF9rip's static_export.py):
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
import io
import json
import os
import struct
from xml.sax.saxutils import escape

import numpy as np
from PIL import Image

from model import quat, rot_to_export, to_export

BLEND_ALPHA = {"half": 0.5, "add": 0.5, "sub": 0.5, "quarter": 0.25}
UNLIT = "KHR_materials_unlit"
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


class _Buf:
    def __init__(self):
        self.data = bytearray()
        self.views = []
        self.accessors = []

    def view(self, raw, target=None):
        while len(self.data) % 4:
            self.data.append(0)
        v = dict(buffer=0, byteOffset=len(self.data), byteLength=len(raw))
        if target:
            v["target"] = target
        self.data += raw
        self.views.append(v)
        return len(self.views) - 1

    def accessor(self, arr, ctype, typ, target=None, minmax=False):
        arr = np.ascontiguousarray(arr)
        a = dict(bufferView=self.view(arr.tobytes(), target), componentType=ctype,
                 count=int(arr.shape[0]), type=typ)
        if minmax:
            flat = arr.reshape(arr.shape[0], -1)
            a["min"] = [float(x) for x in flat.min(axis=0)]
            a["max"] = [float(x) for x in flat.max(axis=0)]
        self.accessors.append(a)
        return len(self.accessors) - 1


def png_bytes(rgba):
    b = io.BytesIO()
    Image.fromarray(rgba, "RGBA").save(b, "PNG", optimize=True)
    return b.getvalue()


def _tex_file(model, mat):
    return f"{model.name}_tex{mat['slot']:02d}.png"


def _sorted_keys(model):
    return sorted(model.materials, key=lambda k: model.materials[k]["name"])


def write_textures(folder, model):
    done = set()
    for mat in model.materials.values():
        if mat["texture"] is None:
            continue
        fn = _tex_file(model, mat)
        if fn not in done:
            Image.fromarray(mat["texture"], "RGBA").save(os.path.join(folder, fn), optimize=True)
            done.add(fn)


def write_gltf(folder, model, extras=None, embed_textures=False):
    """<name>.gltf + <name>.bin. Textures are referenced as the PNGs write_textures writes
    next to them (The Models Resource wants them as separate files), unless embed_textures."""
    gltf, data = _gltf_doc(model, extras, embed_textures)
    gltf["buffers"][0]["uri"] = f"{model.name}.bin"
    with open(os.path.join(folder, f"{model.name}.gltf"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(gltf, f, indent=1)
    with open(os.path.join(folder, f"{model.name}.bin"), "wb") as f:
        f.write(data)


def write_glb(path, model, extras=None):
    """Binary glTF with the textures inside."""
    gltf, data = _gltf_doc(model, extras, True)
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(data)))
        f.write(struct.pack("<II", len(js), 0x4E4F534A))
        f.write(js)
        f.write(struct.pack("<II", len(data), 0x004E4942))
        f.write(data)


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


def _gltf_doc(model, extras=None, embed_textures=False):
    buf = _Buf()
    mat_index, materials, images, textures, img_of_slot = {}, [], [], [], {}
    for k in _sorted_keys(model):
        m = model.materials[k]
        mat = dict(name=m["name"], extensions={UNLIT: {}},
                   pbrMetallicRoughness=dict(metallicFactor=0.0, roughnessFactor=1.0))
        if m["texture"] is not None:
            if m["slot"] not in img_of_slot:
                if embed_textures:
                    images.append(dict(name=_tex_file(model, m)[:-4], mimeType="image/png",
                                       bufferView=buf.view(png_bytes(m["texture"]))))
                else:
                    images.append(dict(name=_tex_file(model, m)[:-4], uri=_tex_file(model, m)))
                textures.append(dict(sampler=0, source=len(images) - 1))
                img_of_slot[m["slot"]] = len(textures) - 1
            mat["pbrMetallicRoughness"]["baseColorTexture"] = dict(index=img_of_slot[m["slot"]])
        if m["blend"]:
            mat["alphaMode"] = "BLEND"
            f = mat["pbrMetallicRoughness"].setdefault("baseColorFactor", [1.0, 1.0, 1.0, 1.0])
            f[3] = BLEND_ALPHA[m["blend"]]
        elif m["texture"] is not None:
            mat.update(alphaMode="MASK", alphaCutoff=0.5)
        if m["two_sided"]:
            mat["doubleSided"] = True
        materials.append(mat)
        mat_index[k] = len(materials) - 1

    nodes = [dict(name=model.name, children=[])]
    meshes = []
    node_of = {}
    for oname, prims in model.objects:
        if not prims:
            continue
        gprims = []
        for p in prims:
            attrs = dict(POSITION=buf.accessor(p["pos"], 5126, "VEC3", 34962, True),
                         NORMAL=buf.accessor(p["nrm"], 5126, "VEC3", 34962))
            if not np.all(p["col"] == 1.0):   # omit all-white vertex colours
                attrs["COLOR_0"] = buf.accessor(p["col"], 5126, "VEC4", 34962)
            if model.materials[p["material"]]["texture"] is not None:
                attrs["TEXCOORD_0"] = buf.accessor(p["uv"], 5126, "VEC2", 34962)
            gp = dict(attributes=attrs, material=mat_index[p["material"]],
                      indices=buf.accessor(p["tris"].reshape(-1), 5125, "SCALAR", 34963))
            if p.get("targets"):
                gp["targets"] = [dict(POSITION=buf.accessor(d, 5126, "VEC3", 34962, True)) for d in p["targets"]]
            gprims.append(gp)
        mesh = dict(name=oname, primitives=gprims)
        nt = len(prims[0].get("targets") or [])
        if nt:
            mesh["weights"] = [0.0] * nt
        meshes.append(mesh)
        node = dict(name=oname, mesh=len(meshes) - 1)
        t = model.node_t(oname)
        if np.any(t):
            node["translation"] = [float(x) for x in t]
        if model.model and oname in model.model.hidden:
            node["scale"] = [0.0, 0.0, 0.0]
        nodes.append(node)
        node_of[oname] = len(nodes) - 1
        nodes[0]["children"].append(len(nodes) - 1)
    animations = []
    for clip in model.clips:
        times = buf.accessor(np.arange(clip.frames, dtype=np.float32) / clip.fps, 5126, "SCALAR", None, True)
        samplers, channels = [], []

        def chan(node, path, data, typ, interp="LINEAR"):
            samplers.append(dict(input=times, output=buf.accessor(np.asarray(data, np.float32), 5126, typ),
                                 interpolation=interp))
            channels.append(dict(sampler=len(samplers) - 1, target=dict(node=node, path=path)))

        for part in clip.tracks:
            if part not in node_of:
                continue
            t, q, sc = _clip_trs(clip, part)
            chan(node_of[part], "translation", t, "VEC3")
            chan(node_of[part], "rotation", q, "VEC4")
            if sc is not None:
                chan(node_of[part], "scale", np.repeat(sc[:, None], 3, 1), "VEC3", "STEP")
        for part, w in clip.weights.items():
            if part in node_of:
                chan(node_of[part], "weights", np.asarray(w, np.float32).reshape(-1), "SCALAR")
        animations.append(dict(name=clip.name, samplers=samplers, channels=channels))
    while len(buf.data) % 4:
        buf.data.append(0)
    gltf = dict(asset=dict(version="2.0", generator=GENERATOR), scene=0,
                scenes=[dict(name=model.name, nodes=[0])], nodes=nodes, meshes=meshes,
                materials=materials, bufferViews=buf.views, accessors=buf.accessors,
                buffers=[dict(byteLength=len(buf.data))], extensionsUsed=[UNLIT])
    if animations:
        gltf["animations"] = animations
    if images:
        gltf.update(images=images, textures=textures,
                    samplers=[dict(magFilter=9728, minFilter=9728, wrapS=33071, wrapT=33071)])
    if extras:
        gltf["asset"]["extras"] = extras
    return gltf, bytes(buf.data)


def write_obj(folder, model, comment=""):
    name = model.name
    L = [f"# {name} - ripped from Castlevania: Symphony of the Night (PS1) with CvSotNrip"]
    if comment:
        L.append(f"# {comment}")
    L += ["# vertex colours: v x y z r g b (they tint the texture, as on the PS1)", f"mtllib {name}.mtl"]
    base = 1
    for oname, prims in model.objects:
        if not prims or (model.model and oname in model.model.hidden):
            continue
        L.append(f"o {oname}")
        node_t = model.node_t(oname)
        for p in prims:
            for q, c in zip(p["pos"] + node_t, p["col"]):
                L.append(f"v {q[0]:.5f} {q[1]:.5f} {q[2]:.5f} {c[0]:.4f} {c[1]:.4f} {c[2]:.4f}")
            for uv in p["uv"]:
                L.append(f"vt {uv[0]:.6f} {1.0 - uv[1]:.6f}")
            for n in p["nrm"]:
                L.append(f"vn {n[0]:.4f} {n[1]:.4f} {n[2]:.4f}")
            L.append(f"usemtl {model.materials[p['material']]['name']}")
            for t in p["tris"]:
                a, b, c = (int(i) + base for i in t)
                L.append(f"f {a}/{a}/{a} {b}/{b}/{b} {c}/{c}/{c}")
            base += len(p["pos"])
    M = [f"# {name}"]
    for k in _sorted_keys(model):
        m = model.materials[k]
        M += ["", f"newmtl {m['name']}", "Ka 1.000 1.000 1.000",
              "Kd 1.000 1.000 1.000" if m["texture"] is not None else "Kd 0.500 0.500 0.500",
              "Ks 0.000 0.000 0.000", f"d {BLEND_ALPHA.get(m['blend'], 1.0)}", "illum 0"]
        if m["texture"] is not None:
            M.append(f"map_Kd {_tex_file(model, m)}")
            if not m["blend"]:
                M.append(f"map_d {_tex_file(model, m)}")
    with open(os.path.join(folder, f"{name}.obj"), "w", newline="\n") as f:
        f.write("\n".join(L) + "\n")
    with open(os.path.join(folder, f"{name}.mtl"), "w", newline="\n") as f:
        f.write("\n".join(M) + "\n")


def _fl(a):
    return " ".join(f"{float(x):.6g}" for x in np.asarray(a).reshape(-1))


def write_dae(folder, model):
    name = model.name
    keys = _sorted_keys(model)
    mid = {k: f"{name}_{model.materials[k]['name']}" for k in keys}
    X = ['<?xml version="1.0" encoding="utf-8"?>',
         '<COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema" version="1.4.1">',
         f'<asset><contributor><authoring_tool>{GENERATOR}</authoring_tool></contributor>'
         '<created>2000-01-01T00:00:00</created><modified>2000-01-01T00:00:00</modified>'
         '<unit name="meter" meter="1"/><up_axis>Y_UP</up_axis></asset>', "<library_images>"]
    imgs = {}
    for k in keys:
        m = model.materials[k]
        if m["texture"] is not None and m["slot"] not in imgs:
            imgs[m["slot"]] = f"{name}_img{m['slot']:02d}"
            X.append(f'<image id="{imgs[m["slot"]]}"><init_from>{escape(_tex_file(model, m))}</init_from></image>')
    X.append("</library_images><library_effects>")
    for k in keys:
        m = model.materials[k]
        X.append(f'<effect id="{mid[k]}_fx"><profile_COMMON>')
        if m["texture"] is not None:
            X.append(f'<newparam sid="surf"><surface type="2D"><init_from>{imgs[m["slot"]]}</init_from></surface></newparam>'
                     '<newparam sid="samp"><sampler2D><source>surf</source><minfilter>NEAREST</minfilter>'
                     '<magfilter>NEAREST</magfilter></sampler2D></newparam>')
            diffuse = '<texture texture="samp" texcoord="UVMap"/>'
        else:
            diffuse = "<color>0.5 0.5 0.5 1</color>"
        tr = (f"<transparency><float>{BLEND_ALPHA[m['blend']]}</float></transparency>" if m["blend"] else "")
        ds = ('<extra><technique profile="GOOGLEEARTH"><double_sided>1</double_sided></technique></extra>'
              if m["two_sided"] else "")
        X.append(f'<technique sid="common"><lambert><diffuse>{diffuse}</diffuse>{tr}</lambert></technique>'
                 f"{ds}</profile_COMMON></effect>")
    X.append("</library_effects><library_materials>")
    for k in keys:
        X.append(f'<material id="{mid[k]}" name="{model.materials[k]["name"]}"><instance_effect url="#{mid[k]}_fx"/></material>')
    X.append("</library_materials><library_geometries>")
    nodes = []
    for oname, prims in model.objects:
        if not prims:
            continue
        gid = f"{name}_{oname}"
        pos = np.vstack([p["pos"] for p in prims])
        nrm = np.vstack([p["nrm"] for p in prims])
        col = np.vstack([p["col"] for p in prims])[:, :3]
        uv = np.vstack([p["uv"] for p in prims]).copy()
        uv[:, 1] = 1.0 - uv[:, 1]
        X.append(f'<geometry id="{gid}" name="{oname}"><mesh>')
        for sid, arr, params in (("pos", pos, "XYZ"), ("nrm", nrm, "XYZ"), ("uv", uv, "ST"), ("col", col, "RGB")):
            X.append(f'<source id="{gid}_{sid}"><float_array id="{gid}_{sid}_a" count="{arr.size}">{_fl(arr)}</float_array>'
                     f'<technique_common><accessor source="#{gid}_{sid}_a" count="{len(arr)}" stride="{len(params)}">'
                     + "".join(f'<param name="{c}" type="float"/>' for c in params) + "</accessor></technique_common></source>")
        X.append(f'<vertices id="{gid}_v"><input semantic="POSITION" source="#{gid}_pos"/></vertices>')
        base = 0
        for p in prims:
            X.append(f'<triangles material="{model.materials[p["material"]]["name"]}" count="{len(p["tris"])}">'
                     f'<input semantic="VERTEX" source="#{gid}_v" offset="0"/>'
                     f'<input semantic="NORMAL" source="#{gid}_nrm" offset="0"/>'
                     f'<input semantic="TEXCOORD" source="#{gid}_uv" offset="0" set="0"/>'
                     f'<input semantic="COLOR" source="#{gid}_col" offset="0" set="0"/>'
                     f'<p>{" ".join(str(int(i) + base) for i in p["tris"].reshape(-1))}</p></triangles>')
            base += len(p["pos"])
        X.append("</mesh></geometry>")
        used = sorted({p["material"] for p in prims}, key=lambda k: model.materials[k]["name"])
        rest = np.eye(4)
        if model.model and oname in model.model.hidden:
            rest[:3, :3] = 0
        rest[:3, 3] = model.node_t(oname)
        nodes.append(f'<node id="{gid}_node" name="{oname}" type="NODE"><matrix sid="transform">{_fl(rest)}</matrix>'
                     f'<instance_geometry url="#{gid}">'
                     "<bind_material><technique_common>"
                     + "".join(f'<instance_material symbol="{model.materials[k]["name"]}" target="#{mid[k]}">'
                               '<bind_vertex_input semantic="UVMap" input_semantic="TEXCOORD" input_set="0"/>'
                               "</instance_material>" for k in used)
                     + "</technique_common></bind_material></instance_geometry></node>")
    X.append("</library_geometries>")
    X += _dae_animations(model)
    X.append(f'<library_visual_scenes><visual_scene id="{name}_scene" name="{name}">'
             f'<node id="{name}_root" name="{name}" type="NODE">' + "".join(nodes) + "</node>"
             f'</visual_scene></library_visual_scenes><scene><instance_visual_scene url="#{name}_scene"/></scene>')
    X.append("</COLLADA>")
    with open(os.path.join(folder, f"{name}.dae"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(X) + "\n")


def _dae_animations(model):
    """Node animations (sampled matrices), every clip one after the other on one timeline, each
    also given as an <animation_clip>. Morph-target animation has no counterpart here (Blender's
    COLLADA importer ignores <morph>): it is only in the glTF."""
    clips = [c for c in model.clips if c.tracks]
    if not clips:
        return []
    name = model.name
    parts = [p for p, _ in model.objects if any(p in c.tracks for c in clips)]
    gap = 1.0 / 60
    spans, start = [], 0.0
    for c in clips:
        end = start + (c.frames - 1) / c.fps
        spans.append((c, start, end))
        start = end + gap
    X = ["<library_animations>"]
    for part in parts:
        aid = f"{name}_{part}_anim"
        times, mats, interp = [], [], []
        for c, st, _en in spans:
            if part in c.tracks:
                t, q, sc = _clip_trs(c, part)
            else:
                n = c.frames
                t, q, sc = np.tile(model.node_t(part), (n, 1)), np.tile([0, 0, 0, 1.0], (n, 1)), None
                if part in model.model.hidden:
                    sc = np.zeros(n)
            for i in range(c.frames):
                m = np.eye(4)
                x, y, z, w = q[i]
                m[:3, :3] = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                             [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                             [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
                if sc is not None:
                    m[:3, :3] *= sc[i]
                m[:3, 3] = t[i]
                times.append(st + i / c.fps)
                mats.append(m)
                interp.append("STEP" if sc is not None else "LINEAR")
        n = len(times)
        X.append(f'<animation id="{aid}">'
                 f'<source id="{aid}_in"><float_array id="{aid}_in_a" count="{n}">{_fl(times)}</float_array>'
                 f'<technique_common><accessor source="#{aid}_in_a" count="{n}" stride="1">'
                 '<param name="TIME" type="float"/></accessor></technique_common></source>'
                 f'<source id="{aid}_out"><float_array id="{aid}_out_a" count="{16 * n}">{_fl(np.array(mats))}</float_array>'
                 f'<technique_common><accessor source="#{aid}_out_a" count="{n}" stride="16">'
                 '<param name="TRANSFORM" type="float4x4"/></accessor></technique_common></source>'
                 f'<source id="{aid}_interp"><Name_array id="{aid}_interp_a" count="{n}">{" ".join(interp)}</Name_array>'
                 f'<technique_common><accessor source="#{aid}_interp_a" count="{n}" stride="1">'
                 '<param name="INTERPOLATION" type="name"/></accessor></technique_common></source>'
                 f'<sampler id="{aid}_s"><input semantic="INPUT" source="#{aid}_in"/>'
                 f'<input semantic="OUTPUT" source="#{aid}_out"/>'
                 f'<input semantic="INTERPOLATION" source="#{aid}_interp"/></sampler>'
                 f'<channel source="#{aid}_s" target="{name}_{part}_node/transform"/></animation>')
    X.append("</library_animations><library_animation_clips>")
    for i, (c, st, en) in enumerate(spans):
        X.append(f'<animation_clip id="{name}_clip{i:02d}" name="{escape(c.name)}" start="{st:.6g}" end="{en:.6g}">'
                 + "".join(f'<instance_animation url="#{name}_{p}_anim"/>' for p in parts)
                 + "</animation_clip>")
    X.append("</library_animation_clips>")
    return X
