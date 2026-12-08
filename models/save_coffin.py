"""
The save-room coffin (DRA.BIN, sotn-decomp src/dra/62DEC.c).

When Alucard saves, a red crystal (an icosahedron, D_800A3210) appears around him and
turns into a coffin (14 vertices, D_800A33A0). Both are drawn with GT3s on texture page
0x1B. The coffin's outside uses a UV triplet per triangle (D_800A3728, + 0x80); faces seen
from behind are drawn with a plain patch of the texture (the inside). The crystal uses one
UV triplet for every face, on both sides.

Variant B is the one the game uses once, in the Underground Caverns room where Alucard
sleeps before the Succubus fight (func_801042C4(1)): palettes 0x1F2 instead of 0x1F0/0x1F1.

Animations, replayed from the save-room state machine (func_80105428, D_801379BC steps):
  Save_Crystal    idle         the slow spin and heartbeat pulse while waiting (step 0)
  Save_Coffin     shatter      after saving, each triangle flies off outward and upward, one
                               after the other (func_80104790(2, ...), step 9)
  Save_Coffin_Sequence (crystal + coffin + the morph mesh, coffin shown at rest):
                  save         the crystal grows and spins up (steps 2-3), fades out (4), the
                               coffin fades in while slowing to a stop (5), spins up again (8)
                               and shatters (9). glTF can't animate transparency, so the
                               crystal is swapped for the coffin where the two fades meet.
                  save_failed  the coffin morphs back into the crystal (func_80104790(3, ...),
                               D_800A3598 -> D_800A35D0 vertex lerp, steps 0x20/0x30); the game
                               draws it with the crystal's texture
The node scale is the game's size factor (D_80137EE4 / 0x100); a hidden part has scale 0.
"""
import numpy as np

from model import Clip, Model
from psx import rot_y
from sotngfx import VramBuilder

CRYSTAL_TRIS = 0x800A3210      # SVECTOR* [24][3]
COFFIN_TRIS = 0x800A33A0       # SVECTOR* [24][3]
COFFIN_UV = 0x800A3728         # u8 [24][6]
MORPH_FROM = 0x800A3598        # SVECTOR* [14]: crystal vertices
MORPH_TO = 0x800A35D0          # SVECTOR* [14]: coffin vertices
MORPH_TRIS = 0x800A3608        # SVECTOR* [24][3] into D_80137E70[14] (BSS)
MORPH_BUF = 0x80137E70
TPAGE = 0x1B
CRYSTAL_UV = [(0xDB, 0xA8), (0xBC, 0xDE), (0xFA, 0xDE)]
INSIDE_UV = [(0xD1, 0xF1), (0xDE, 0xFE), (0xD1, 0xFE)]


def _vec(img, p):
    return (img.s16(p), img.s16(p + 2), img.s16(p + 4))


def _tris(img, addr, n):
    return [[_vec(img, img.u32(addr + 12 * i + 4 * j)) for j in range(3)] for i in range(n)]


def _shatter_dirs(tris):
    """Per triangle: where it flies at full distance (arg2 offset 0x7F): x and z away from the
    middle (sign of the normalised vertex sum D_80137D40), y up four times as far."""
    out = []
    for t in tris:
        sx, _sy, sz = np.sum(t, axis=0)
        out.append(np.array([-0x7F if sx < 0 else 0x7F, -4 * 0x7F, -0x7F if sz < 0 else 0x7F], float))
    return out


def _shatter_weights(frames):
    """Weight of triangle i's target at shatter frame f (arg2 = f): clamp(4i - 0x5C + f, 0, 0x7F) / 0x7F."""
    return np.array([[min(max(4 * i - 0x5C + f, 0), 0x7F) / 0x7F for i in range(24)] for f in frames])


def _add_coffin(m, dra, clut, shatter=True):
    tris = _tris(dra, COFFIN_TRIS, 24)
    dirs = _shatter_dirs(tris)
    for i, t in enumerate(tris):
        uvb = dra.bytes(COFFIN_UV + 6 * i, 6)
        uv = [(uvb[0] + 0x80, uvb[1] + 0x80), (uvb[2] + 0x80, uvb[3] + 0x80), (uvb[4] + 0x80, uvb[5] + 0x80)]
        targets = None
        if shatter:
            targets = [[tuple(np.add(p, dirs[i])) for p in t] if j == i else t for j in range(24)]
        m.tri("coffin_outside", t, uv, tpage=TPAGE, clut=clut, targets=targets)
        m.tri("coffin_inside", [t[0], t[2], t[1]], [INSIDE_UV[0], INSIDE_UV[2], INSIDE_UV[1]],
              tpage=TPAGE, clut=clut, targets=targets and [[x[0], x[2], x[1]] for x in targets])


def _add_crystal(m, dra, clut, part="crystal"):
    for t in _tris(dra, CRYSTAL_TRIS, 24):
        if len(set(t)) < 3:
            continue          # the last 4 entries are degenerate padding
        m.tri(part, t, CRYSTAL_UV, tpage=TPAGE, clut=clut, two_sided=True)


def _add_morph(m, dra, clut):
    start = [_vec(dra, dra.u32(MORPH_FROM + 4 * k)) for k in range(14)]
    end = [_vec(dra, dra.u32(MORPH_TO + 4 * k)) for k in range(14)]
    for i in range(24):
        idx = [(dra.u32(MORPH_TRIS + 12 * i + 4 * j) - MORPH_BUF) // 8 for j in range(3)]
        m.tri("morph", [start[k] for k in idx], CRYSTAL_UV, tpage=TPAGE, clut=clut, two_sided=True,
              targets=[[end[k] for k in idx]])


def _spin(vys):
    return [rot_y(v) for v in vys]


def _save_sequence():
    """Steps 2..9 of the save: (part shown, size, angle, shatter frame or None) per frame."""
    out = []
    ee4, vy, ee8 = 0xC0, 0, 8
    while True:                                   # step 2: grow
        vy += ee8
        ee4 = min(ee4 + 4, 0x100)
        out.append(("crystal", ee4, vy, None))
        if ee4 == 0x100:
            break
    while ee8 != 0x80:                            # step 3: spin up
        vy += ee8
        ee8 = min(ee8 + 1, 0x80)
        out.append(("crystal", ee4, vy, None))
    eec = 0
    while True:                                   # step 4: crystal fades out
        vy += ee8
        eec = min(eec + 2, 0x7F)
        out.append(("crystal", ee4, vy, None))
        if eec == 0x7F and 0x100 <= (vy & 0xFFF) < 0x180:
            break
    while True:                                   # step 5: coffin fades in, slows to a stop
        if ee8 > 0x40:
            ee8 -= 1
        elif (vy & 0x7FF) >= 0x400:
            ee8 = (0x800 - (vy & 0x7FF)) // 16
        ee8 = max(ee8, 0x10)
        vy += ee8
        eec = max(eec - 2, 0)
        if ee8 == 0x10 and (vy & 0x7FF) >= 0x7F0:
            vy = 0
            out.append(("coffin", ee4, vy, None))
            break
        out.append(("coffin", ee4, vy, None))
    out += [("coffin", ee4, vy, None)] * 60       # step 6: the save menu (time varies)
    while ee8 != 0x40:                            # step 8: spin up again
        vy += ee8
        ee8 = min(ee8 + 2, 0x40)
        out.append(("coffin", ee4, vy, None))
    base = vy
    for eec in range(1, 0x80):                    # step 9: shatter
        out.append(("coffin", ee4, base + ee8, eec))
        base += ee8
    return out


def rip(files, opts):
    out = []
    for variant, special in (("A", 0), ("B", 1)):
        vb = VramBuilder(files)
        vb.init_game()
        vb.dra_palette(0x18)
        if special:
            vb.dra_palette(0x19)
        vb.finish()
        dra = vb.dra
        sfx = "_B" if special else ""
        info = " (Underground Caverns variant)" if special else ""
        coffin_clut, crystal_clut = 0x1F0 + 2 * special, 0x1F1 + special

        m = Model(f"Save_Coffin{sfx}", "Save_Coffin", "save room coffin" + info)
        _add_coffin(m, dra, coffin_clut)
        frames = list(range(0x80))
        c = Clip("shatter", len(frames))
        for part in ("coffin_outside", "coffin_inside"):
            c.track(part, r=_spin([0x40 * f for f in frames]))
            c.weights[part] = _shatter_weights(frames)
        m.clips.append(c)
        out.append((m, vb))

        cr = Model(f"Save_Crystal{sfx}", "Save_Coffin", "the crystal the save coffin forms from" + info)
        _add_crystal(cr, dra, crystal_clut)
        c = Clip("idle", 0x80)
        sizes = []
        for f in range(0x80):
            t = 0x7F - f if f & 0x40 else f
            sizes.append((0xC0 if t >= 8 else t * 4 + 0xA0) / 0x100)
        c.track("crystal", r=_spin([6 * f for f in range(0x80)]), s=sizes)
        cr.clips.append(c)
        out.append((cr, vb))

        sq = Model(f"Save_Coffin_Sequence{sfx}", "Save_Coffin",
                   "save coffin with its crystal, for the save animation" + info)
        _add_coffin(sq, dra, coffin_clut)
        _add_crystal(sq, dra, crystal_clut)
        _add_morph(sq, dra, crystal_clut)
        sq.hidden |= {"crystal", "morph"}
        seq = _save_sequence()
        n = len(seq)
        c = Clip("save", n)
        rot = _spin([vy for _p, _s, vy, _e in seq])
        for part, shown in (("crystal", "crystal"), ("coffin_outside", "coffin"), ("coffin_inside", "coffin")):
            c.track(part, r=rot, s=[sz / 0x100 if p == shown else 0.0 for p, sz, _v, _e in seq])
        w = _shatter_weights([e or 0 for _p, _s, _v, e in seq])
        c.weights["coffin_outside"] = c.weights["coffin_inside"] = w
        c.track("morph", s=np.zeros(n))
        c.weights["morph"] = np.zeros((n, 1))
        sq.clips.append(c)
        # save failed / cancelled: morph weight 0x60 -> 0 by 2, size 0x100 -> 0xC0 by 2, spin 6
        eecs = list(range(0x60, -1, -2))
        n = len(eecs)
        sizes = [max(0x100 - 2 * (i + 1), 0xC0) / 0x100 for i in range(n)]
        c = Clip("save_failed", n)
        c.track("morph", r=_spin([6 * i for i in range(n)]), s=sizes)
        c.weights["morph"] = np.array([[e / 0x60] for e in eecs])
        for part in ("crystal", "coffin_outside", "coffin_inside"):
            c.track(part, s=np.zeros(n))
        c.weights["coffin_outside"] = c.weights["coffin_inside"] = np.zeros((n, 24))
        sq.clips.append(c)
        out.append((sq, vb))
    return out
