"""
Access to the game's files, from any of:
  - a disc image: .cue, raw .bin (2352-byte sectors), .iso, .bin.ecm
  - a folder with the disc's files copied out of it (DRA.BIN, BIN/F_GAME.BIN, ST/LIB/LIB.BIN...)
  - the .zip made by tools/pack_game_files.py
Paths are the disc's own, upper case, '/'-separated: "ST/LIB/LIB.BIN".
"""
import hashlib
import os
import re
import struct
import tempfile
import zipfile

SYNC = b"\x00\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\x00"

# SHA-1s of the US release's files (SLUS-00067), which CvSotNrip's offsets are for
# (from sotn-decomp's config/check.us.sha).
US_SHA1 = {
    "BOSS/RBO0/F_RBO0.BIN": "99c55a487ec3c2ae4240f3c731fc6d2717579f73",
    "BOSS/RBO0/RBO0.BIN": "9a683be60acfb020f5fa61711464c6b447bc1a83",
    "DRA.BIN": "2eac5f7162e77416166c2511c787995488f01c37",
    "ST/CAT/CAT.BIN": "02ac6d5a2cd2db5a402aa9ceaab98574539c095d",
    "ST/CAT/F_CAT.BIN": "16ce51c87834404e617fb5d9dd55f062aa72c957",
    "ST/DAI/DAI.BIN": "4189c2f709ce229e48f5cd93a20af40579bda26b",
    "ST/DAI/F_DAI.BIN": "801337727ae0e431cf991ff052b46401e9ab7197",
    "ST/DRE/DRE.BIN": "e42976f45b47d1c4912a198ae486b77ee6d77c9c",
    "ST/DRE/F_DRE.BIN": "663da47afbc663548bfac8b838e3390f55ae6eaf",
    "ST/LIB/F_LIB.BIN": "70c4c7a50836333e8c72eadce5fbc024776f3624",
    "ST/LIB/LIB.BIN": "ddd108c3a9ec564d34063e5008685a9a41f8eabd",
    "ST/NO2/F_NO2.BIN": "82032d57a874ae58a39d94d5c469895777738af6",
    "ST/NO2/NO2.BIN": "b048fd4c7825130724c524c0d3e7304044502db4",
    "ST/NO3/F_NO3.BIN": "7ca2a473e87fbb7e5c18e72ea0c136c0e7b364f5",
    "ST/NO3/NO3.BIN": "5d06216b895ab5ff892c88b0d9eff67ff16e2bd1",
    "ST/ST0/F_ST0.BIN": "a4a20ec0d27dd93bd2e292b2111abf18723aaebc",
    "ST/ST0/ST0.BIN": "bc2fabbe5ef0d1288490b6f1ddbf11092a2c0c57",
    "ST/TOP/F_TOP.BIN": "81baa03ba3fa73a5447d73c532283e995308ec2a",
    "ST/TOP/TOP.BIN": "47bb15117558c88f516cf4fc72fb8c91445d135e",
}


def bin_from_cue(cue):
    with open(cue, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = re.match(r'\s*FILE\s+"?(.+?)"?\s+BINARY', line, re.I)
            if m:
                return os.path.join(os.path.dirname(cue), m.group(1))
    raise ValueError(f"{cue}: no BINARY FILE entry")


class _Disc:
    def __init__(self, path):
        self.f = open(path, "rb")
        size = os.path.getsize(path)
        head = self.f.read(16)
        if head[:12] == SYNC and size % 2352 == 0:
            self.ss, self.off = 2352, (16 if head[15] == 1 else 24)
        elif size % 2048 == 0:
            self.ss, self.off = 2048, 0
        else:
            raise SystemExit(f"{path}: unrecognised disc image (supported: .cue, .bin, .iso, .bin.ecm, "
                             f"a folder of extracted files, or the zip from pack_game_files.py; "
                             f"convert .chd/.pbp to .bin/.cue first)")
        self.index = {}
        pvd = self._read(16, 1)
        if pvd[1:6] != b"CD001":
            raise SystemExit(f"{path}: no ISO9660 file system")
        stack = [("", struct.unpack_from("<I", pvd, 158)[0], struct.unpack_from("<I", pvd, 166)[0])]
        seen = set()
        while stack:
            prefix, lba, size = stack.pop()
            if lba in seen:
                continue
            seen.add(lba)
            data = self._read(lba, (size + 2047) // 2048)
            p = 0
            while p < len(data):
                n = data[p]
                if n == 0:
                    p = (p // 2048 + 1) * 2048
                    continue
                rec = data[p:p + n]
                p += n
                name = rec[33:33 + rec[32]].decode("ascii", "replace").split(";")[0]
                if name in ("\x00", "\x01", ""):
                    continue
                l, s = struct.unpack_from("<I", rec, 2)[0], struct.unpack_from("<I", rec, 10)[0]
                if rec[25] & 2:
                    stack.append((prefix + name.upper() + "/", l, s))
                else:
                    self.index[prefix + name.upper()] = (l, s)

    def _read(self, lba, n):
        out = bytearray()
        for i in range(n):
            self.f.seek((lba + i) * self.ss + self.off)
            out += self.f.read(2048)
        return bytes(out)

    def names(self):
        return list(self.index)

    def read(self, name):
        lba, size = self.index[name]
        return self._read(lba, (size + 2047) // 2048)[:size]


class _Folder:
    def __init__(self, root):
        self.index = {}
        for dp, _dn, fn in os.walk(root):
            for f in fn:
                full = os.path.join(dp, f)
                rel = os.path.relpath(full, root).replace(os.sep, "/").upper().split(";")[0]
                self.index[rel] = full
        # also accept a flat folder (all files side by side): index by base name too
        for rel, full in list(self.index.items()):
            self.index.setdefault(rel.rsplit("/", 1)[-1], full)

    def names(self):
        return list(self.index)

    def read(self, name):
        with open(self.index[name], "rb") as f:
            return f.read()


class _Zip:
    def __init__(self, path):
        self.z = zipfile.ZipFile(path)
        self.index = {}
        for n in self.z.namelist():
            if not n.endswith("/"):
                self.index[n.upper().split(";")[0]] = n
        for rel, n in list(self.index.items()):
            self.index.setdefault(rel.rsplit("/", 1)[-1], n)

    def names(self):
        return list(self.index)

    def read(self, name):
        return self.z.read(self.index[name])


class GameFiles:
    def __init__(self, path):
        self.path = path
        self._tmp = None
        self._cache = {}
        if os.path.isdir(path):
            self.src = _Folder(path)
        elif zipfile.is_zipfile(path):
            self.src = _Zip(path)
        else:
            src = path
            if path.lower().endswith(".cue"):
                src = bin_from_cue(path)
                if not os.path.exists(src) and os.path.exists(src + ".ecm"):
                    src += ".ecm"
                elif not os.path.exists(src):
                    raise SystemExit(f"{path} refers to {os.path.basename(src)}, which doesn't exist next to it")
            import ecm
            if ecm.is_ecm(src):
                self._tmp = tempfile.mkdtemp(prefix="cvsotnrip_")
                dec = os.path.join(self._tmp, "disc.bin")
                name = os.path.basename(src)

                def progress(done, total):
                    print(f"\r  decoding {name}: {100 * done // max(total, 1)}%", end="", flush=True)
                try:
                    ecm.decode(src, dec, progress=progress)
                except ecm.ECMError as e:
                    raise SystemExit(f"\n{e}")
                print(f"\r  decoding {name}: done, checksum OK", flush=True)
                src = dec
            self.src = _Disc(src)
        self.version = None
        if self.exists("DRA.BIN"):
            self.version = "us" if self.check("DRA.BIN") else "other"

    def check(self, name):
        """True if `name` is byte-identical to the US release's copy (None: not known)."""
        want = US_SHA1.get(name.upper())
        if want is None:
            return None
        return hashlib.sha1(self.read(name)).hexdigest() == want

    def exists(self, name):
        return name.upper() in self.src.index

    def read(self, name):
        name = name.upper()
        if name not in self._cache:
            if name not in self.src.index:
                raise FileNotFoundError(name)
            self._cache[name] = self.src.read(name)
        return self._cache[name]

    def close(self):
        if self._tmp:
            import shutil
            shutil.rmtree(self._tmp, ignore_errors=True)
