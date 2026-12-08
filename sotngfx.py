"""
Rebuilds what Symphony of the Night has in VRAM while a given stage/room is loaded:

  1. BIN/F_GAME.BIN  -> VRAM (0x200..0x3FF, 0x100..0x1FF) + palette row 0..0xFF x 0xF0..0xFF
                        (shared graphics: HUD, items, save rooms...)       = g_Clut[1]
  2. F_<STAGE>.BIN   -> VRAM (0x200..0x3FF, 0..0xFF), whose palette rows
                        (0x200..0x2FF, 0xF0..0xFF) the game copies to     = g_Clut[0]
  3. the stage overlay's graphics banks (gfxBanks[], often compressed) -> VRAM
  4. palette definitions (DRA's and the overlay's cluts[]) -> g_Clut
  5. g_Clut is uploaded back to the three palette strips of VRAM

A primitive's `clut` field in SotN is a palette *number* 0..0x2FF, i.e. colours
g_Clut[n * 16 :]: 0x000-0x0FF stage tiles, 0x100-0x1FF shared (F_GAME), 0x200-0x2FF stage entities.
All of this follows the sotn-decomp project's reverse engineering of DRA.BIN (cd.c, 4AEA4.c, 4A538.c).
"""
import numpy as np

from psx import VRAM, u16, u32, s32

STAGE_BASE = 0x80180000
DRA_BASE = 0x800A0000
SERVANT_BASE = 0x80170000
G_CLUT_ADDR = 0x8006CBCC           # u16 g_Clut[3][0x1000] in the main executable's BSS

# x positions of the 32 chunks (32x128 words each) F_GAME / F_<stage> are cut into (cd.c D_800AC958)
CHUNK_X = [0x200, 0x220, 0x200, 0x220, 0x240, 0x260, 0x240, 0x260, 0x280, 0x2A0, 0x280, 0x2A0,
           0x2C0, 0x2E0, 0x2C0, 0x2E0, 0x300, 0x320, 0x300, 0x320, 0x340, 0x360, 0x340, 0x360,
           0x380, 0x3A0, 0x380, 0x3A0, 0x3C0, 0x3E0, 0x3C0, 0x3E0]

GFX_NONE, GFX_4BPP, GFX_8BPP, GFX_16BPP, GFX_COMPRESSED = range(5)
_WARNED = set()


def decompress(src, off=0):
    """SotN's nibble-based image compression (DRA DecompressData). Returns the bytes."""
    dic = src[off:off + 8]
    pos = off + 8
    hi = True
    out = bytearray()
    half = [False]

    def rd():
        nonlocal pos, hi
        if hi:
            hi = False
            return src[pos] >> 4
        hi = True
        pos += 1
        return src[pos - 1] & 15

    def wr(n):
        if not half[0]:
            out.append(n)
            half[0] = True
        else:
            out[-1] |= n << 4
            half[0] = False

    while True:
        op = rd()
        if op == 0:
            n = rd() * 16 + rd() + 0x13
            for _ in range(n):
                wr(0)
        elif op == 1:
            wr(rd())
        elif op == 2:
            c = rd()
            wr(c)
            wr(c)
        elif op == 3:
            wr(rd())
            wr(rd())
        elif op == 4:
            wr(rd())
            wr(rd())
            wr(rd())
        elif op == 5:
            c = rd()
            for _ in range(rd() + 3):
                wr(c)
        elif op == 6:
            for _ in range(rd() + 3):
                wr(0)
        elif op == 15:
            return bytes(out)
        else:
            c = dic[op - 7]
            k = c & 0xF0
            if k == 0x20:
                wr(c & 15)
                wr(c & 15)
            elif k == 0x10:
                wr(c & 15)
            elif k == 0x60:
                for _ in range((c & 15) + 3):
                    wr(0)
        if len(out) > 0x40000:
            raise ValueError("runaway decompression")


class Image:
    """One loaded executable image (DRA.BIN or a stage/boss overlay) mapped at its RAM base."""

    def __init__(self, data, base, name=""):
        self.data = data
        self.base = base
        self.name = name

    def has(self, addr, n=1):
        return self.base <= addr and addr + n <= self.base + len(self.data)

    def off(self, addr):
        if not self.has(addr):
            raise ValueError(f"{self.name}: address {addr:08X} outside the file")
        return addr - self.base

    def u8(self, a):
        return self.data[self.off(a)]

    def s8(self, a):
        v = self.data[self.off(a)]
        return v - 256 if v & 0x80 else v

    def u16(self, a):
        return u16(self.data, self.off(a))

    def s16(self, a):
        v = self.u16(a)
        return v - 0x10000 if v & 0x8000 else v

    def u32(self, a):
        return u32(self.data, self.off(a))

    def s32(self, a):
        return s32(self.data, self.off(a))

    def bytes(self, a, n):
        o = self.off(a)
        return self.data[o:o + n]

    def svectors(self, a, n):
        """n SVECTORs (x, y, z, pad as s16) -> (n, 3) int array."""
        raw = np.frombuffer(self.bytes(a, n * 8), "<i2").reshape(n, 4)
        return raw[:, :3].astype(int)


class VramBuilder:
    def __init__(self, files):
        self.files = files
        self.dra = Image(files.read("DRA.BIN"), DRA_BASE, "DRA.BIN")
        self.vram = VRAM()
        self.clut = np.zeros(0x3000, np.uint16)       # g_Clut[3][0x1000], flat
        self.images = [self.dra]

    # ---- whole files streamed into VRAM by the CD code
    def load_f_game(self, path="BIN/F_GAME.BIN"):
        """F_GAME.BIN (Alucard) or F_GAME2.BIN (Richter, and the prologue stage ST0)."""
        data = self.files.read(path)
        for i in range(33):
            chunk = data[i * 0x2000:(i + 1) * 0x2000]
            if not chunk:
                break
            if i == 0x20:
                self.vram.load_image(0, 0xF0, 0x100, 0x10, chunk)
            elif i == 0x1A:
                self.vram.load_image(CHUNK_X[i], 0x181, 0x20, 0x7F, chunk)
            else:
                self.vram.load_image(CHUNK_X[i], ((i << 6) & 0x80) + 0x100, 0x20, 0x80, chunk)
        # the game then copies the palette strip into g_Clut[1]
        self.clut[0x1000:0x2000] = self.vram.mem[0xF0:0x100, 0:0x100].reshape(-1)

    def load_stage_chr(self, path):
        data = self.files.read(path)
        for i in range(len(data) // 0x2000):
            y = (i << 6) & 0x80
            if i >= 0x20:
                y += 0x100
            self.vram.load_image(CHUNK_X[i & 0x1F], y, 0x20, 0x80, data[i * 0x2000:(i + 1) * 0x2000])
        self.clut[0:0x1000] = self.vram.mem[0xF0:0x100, 0x200:0x300].reshape(-1)

    # ---- overlays
    def add_image(self, img):
        self.images.insert(0, img)

    def image_at(self, addr):
        for img in self.images:
            if img.has(addr):
                return img
        return None

    def read_u16s(self, addr, n):
        if G_CLUT_ADDR <= addr < G_CLUT_ADDR + 0x6000:
            i = (addr - G_CLUT_ADDR) // 2
            return self.clut[i:i + n].copy()
        img = self.image_at(addr)
        if img is None:
            raise ValueError(f"palette data at {addr:08X} is in no loaded file")
        return np.frombuffer(img.bytes(addr, n * 2), "<u2").copy()

    def load_gfx_bank(self, img, bank_addr):
        """Every entry of one GfxBank -> VRAM (LoadPendingGfx)."""
        if not img.has(bank_addr, 4):
            return
        kind = img.u32(bank_addr)
        if kind in (GFX_NONE, 0xFFFFFFFF):
            return
        a = bank_addr + 4
        while True:
            xy = img.u32(a)
            if xy == 0xFFFFFFFF:
                break
            wh, ptr = img.u32(a + 4), img.u32(a + 8)
            a += 12
            x, y, w, h = xy >> 16, xy & 0xFFFF, wh >> 16, wh & 0xFFFF
            if w == 0 or h == 0 or ptr == 0:
                continue
            src = self.image_at(ptr)
            if src is None:
                continue
            if kind == GFX_COMPRESSED:
                pix = decompress(src.data, src.off(ptr))
                self.vram.load_tpage(pix, 0, x, y, w, h)
            else:
                depth = kind - 1
                n = {0: w // 2, 1: w, 2: w * 2}[depth] * h
                self.vram.load_tpage(src.bytes(ptr, n), depth, x, y, w, h)

    # ---- finding what a model needs when the defaults don't provide it
    def _table(self, img, addr):
        """Pointers of a gfxBanks[] / cluts[] table: they all point below the table."""
        out = []
        a = addr
        while img.has(a, 4):
            p = img.u32(a)
            if p == 0:
                out.append(0)
            elif img.base <= p < addr:
                out.append(p)
            else:
                break
            a += 4
        return out

    def _bank_rects(self, img, bank_addr):
        rects = []
        if not img.has(bank_addr, 4) or img.u32(bank_addr) not in (1, 2, 3, 4):
            return rects
        kind = img.u32(bank_addr)
        a = bank_addr + 4
        while img.has(a, 12) and img.u32(a) != 0xFFFFFFFF:
            xy, wh = img.u32(a), img.u32(a + 4)
            x, y, w, h = xy >> 16, xy & 0xFFFF, wh >> 16, wh & 0xFFFF
            ww = {1: w // 4, 2: w // 2, 3: w, 4: w // 4}[kind]
            rects.append((x, y, x + ww, y + h))
            a += 12
        return rects

    def ensure_texture(self, tpage, u0, v0, u1, v1, log=None):
        """If the texels a model uses weren't loaded by the defaults, load the stage graphics
        bank that covers most of them (what the room showing the model would have loaded)."""
        x0, y0, x1, y1 = self.vram.texel_rect(tpage, u0, v0, u1, v1)
        img = getattr(self, "stage", None)
        tried = set()
        while not self.vram.written[y0:y1, x0:x1].all() and img is not None:
            best, best_cov = None, 0
            for i, b in enumerate(self._table(img, self.stage_gfx)):
                if i in tried or not b:
                    continue
                cov = 0
                for rx0, ry0, rx1, ry1 in self._bank_rects(img, b):
                    w = min(x1, rx1) - max(x0, rx0)
                    h = min(y1, ry1) - max(y0, ry0)
                    if w > 0 and h > 0:
                        sub = ~self.vram.written[max(y0, ry0):min(y1, ry1), max(x0, rx0):min(x1, rx1)]
                        cov += int(sub.sum())
                if cov > best_cov:
                    best, best_cov = i, cov
            if best is None:
                break
            tried.add(best)
            self.load_gfx_bank(img, self._table(img, self.stage_gfx)[best])
            if log is not None:
                log.append(f"gfxBanks[{best}]")

    def ensure_palette(self, n, count=16, log=None):
        """Same for a palette that is still all black: apply the stage palette definition
        that writes it."""
        if self.clut[n * 16:n * 16 + count].any():
            return
        img = getattr(self, "stage", None)
        if img is None:
            return
        want = range(n * 16, n * 16 + count)
        for i, d in enumerate(self._table(img, self.stage_cluts)):
            if not d or not img.has(d, 16):
                continue
            kind = img.u32(d) & 0xFF
            spans = []
            if kind == 5:
                a = d + 4
                while img.has(a, 12) and img.u32(a) != 0xFFFFFFFF:
                    spans.append((img.u32(a), img.u32(a + 4)))
                    a += 12
            elif kind in (1, 2, 3, 4):
                spans.append((img.u32(d + 4), img.u32(d + 8)))
            if any(s <= want.start < s + c for s, c in spans):
                self.apply_palette_def(img, d)
                if log is not None:
                    log.append(f"cluts[{i}]")
                if self.clut[n * 16:n * 16 + count].any():
                    return

    def apply_palette_def(self, img, addr):
        """One palette definition (DRA func_800EA5E4 + func_800EA7CC), applied once.
        Animated ones (glow, rotation, fades) take their first frame."""
        if not img.has(addr, 16):
            return
        op = img.u32(addr)
        if op in (0, 0xFFFFFFFF):
            return
        kind = op & 0xFF
        if kind == 5:                                   # PAL_BULK_COPY: (dst, len, ptr) ... -1
            a = addr + 4
            while img.u32(a) != 0xFFFFFFFF:
                dst, n, ptr = img.u32(a), img.u32(a + 4), img.u32(a + 8)
                self._copy(dst, ptr, n)
                a += 12
                if not img.has(a, 4):
                    break
        else:                                           # COPY / anims: dst, count, ptr[0]...
            dst, n, ptr = img.u32(addr + 4), img.u32(addr + 8), img.u32(addr + 12)
            if ptr != 0xFFFFFFFF:
                self._copy(dst, ptr, n)

    def _copy(self, dst, ptr, n):
        if n <= 0 or n > 0x3000 or dst >= 0x3000:
            return
        n = min(n, 0x3000 - dst)
        try:
            self.clut[dst:dst + n] = self.read_u16s(ptr, n)
        except ValueError:
            pass

    def dra_palette(self, idx):
        table = 0x800A3BB8
        self.apply_palette_def(self.dra, self.dra.u32(table + 4 * idx))

    def dra_gfx(self, idx):
        bank = self.dra.u32(0x800A3B5C + 4 * idx)       # g_GfxSharedBank
        self.load_gfx_bank(self.dra, bank)

    def init_game(self, richter=False):
        """What every stage starts with: F_GAME (F_GAME2 when playing Richter, as in the prologue
        ST0; DRA cd.c) and DRA's default palettes (func_800EAD0C)."""
        self.load_f_game("BIN/F_GAME2.BIN" if richter else "BIN/F_GAME.BIN")
        for i in (4, 5, 6, 7, 8, 0x17):
            self.dra_palette(i)

    # ---- familiars
    def load_servant(self, n):
        """Familiar n (SERVANT/TT_00n.BIN, its program at 0x80170000, and FT_00n.BIN, its
        pictures): FT_ goes to (0x2C0, 0x100) 256 x 128 and (0x2C0, 0x180) 128 x 128, 4 bpp
        (DRA cd.c, CopySupportOvlCallback); g_ServantClut (16 colours at 0x80170040) to
        g_Clut[1][0x400], i.e. palette 0x140 (the servant's Init)."""
        tt = Image(self.files.read(f"SERVANT/TT_{n:03d}.BIN"), SERVANT_BASE, f"TT_{n:03d}")
        self.add_image(tt)
        ft = self.files.read(f"SERVANT/FT_{n:03d}.BIN")
        self.vram.load_tpage(ft[:0x4000], 0, 0x2C0, 0x100, 0x100, 0x80)
        self.vram.load_tpage(ft[0x4000:0x6000], 0, 0x2C0, 0x180, 0x80, 0x80)
        self.clut[0x1400:0x1410] = np.frombuffer(tt.bytes(SERVANT_BASE + 0x40, 32), "<u2")
        return tt

    # ---- stage overlays
    def load_stage(self, folder, name, gfx_banks=(0,), cluts=(0,), chr_file=None):
        """Stage `name` (e.g. 'LIB' in ST/LIB/): its F_ file, the given entries of its
        gfxBanks[] and cluts[] (0 is what the game loads on entering the stage; rooms add their
        own: RoomLoadDef.objGfxId - 1 and .tilesetId - 1)."""
        path = f"{folder}/{name}/{name}.BIN"
        if self.files.check(path) is False and path not in _WARNED:
            _WARNED.add(path)
            print(f"  warning: {path} differs from the US release's; its models may come out wrong")
        ovl = Image(self.files.read(path), STAGE_BASE, name)
        self.add_image(ovl)
        self.load_stage_chr(chr_file or f"{folder}/{name}/F_{name}.BIN")
        hdr = [ovl.u32(STAGE_BASE + 4 * i) for i in range(16)]
        self.stage = ovl
        self.stage_cluts, self.stage_gfx = hdr[6], hdr[9]
        for b in gfx_banks:
            if ovl.has(self.stage_gfx + 4 * b, 4):
                self.load_gfx_bank(ovl, ovl.u32(self.stage_gfx + 4 * b))
        for c in cluts:
            if ovl.has(self.stage_cluts + 4 * c, 4):
                self.apply_palette_def(ovl, ovl.u32(self.stage_cluts + 4 * c))
        return ovl

    def stage_rooms(self):
        """[(left, top, right, bottom, tileLayout, tileset, objGfx, objLayout), ...]"""
        ovl = self.stage
        a = ovl.u32(STAGE_BASE + 0x10)
        rooms = []
        while ovl.has(a, 8) and ovl.u8(a) != 0x40:
            rooms.append(tuple(ovl.bytes(a, 8)))
            a += 8
        return rooms

    def finish(self):
        """Upload g_Clut to the three palette strips (func_800EA7CC)."""
        c = self.clut.reshape(3, 16, 256)
        self.vram.mem[0xF0:0x100, 0x200:0x300] = c[0]
        self.vram.mem[0xF0:0x100, 0x000:0x100] = c[1]
        self.vram.mem[0xF0:0x100, 0x100:0x200] = c[2]
        return self.vram

    def palette(self, n, colours=16):
        return self.clut[n * 16:n * 16 + colours]
