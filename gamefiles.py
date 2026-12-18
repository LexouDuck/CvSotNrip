"""
Access to the game's files, from any of:
  - a disc image: .cue, raw .bin (2352-byte sectors), .iso, .bin.ecm (riplib.discimage)
  - a folder with the disc's files copied out of it (DRA.BIN, BIN/F_GAME.BIN, ST/LIB/LIB.BIN...)
  - the .zip made by tools/pack_game_files.py
Paths are the disc's own, upper case, '/'-separated: "ST/LIB/LIB.BIN".
"""
import hashlib
import os
import zipfile

from riplib import discimage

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


class _Disc:
    def __init__(self, disc):
        self.disc = disc
        self.index = disc.files()

    def names(self):
        return list(self.index)

    def read(self, name):
        return self.disc.read(*self.index[name])

    def close(self):
        self.disc.close()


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
    def __init__(self, path, tmpdir=None, log=print):
        self.path = path
        self._cache = {}
        if os.path.isdir(path):
            self.src = _Folder(path)
        elif zipfile.is_zipfile(path):
            self.src = _Zip(path)
        else:
            try:
                self.src = _Disc(discimage.open_image(path, tmpdir, log))
            except (OSError, discimage.DiscError) as e:
                raise SystemExit(f"error: {e} (supported: .cue, .bin, .iso, .bin.ecm, a folder of "
                                 f"extracted files, or the zip from pack_game_files.py)")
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
        if hasattr(self.src, "close"):
            self.src.close()


def open_game(path, tmpdir=None, log=print):
    """The game's files from a disc image (.cue/.bin/.iso/.bin.ecm, through
    riplib.discimage), a folder of extracted files or the zip from pack_game_files.py."""
    return GameFiles(path, tmpdir, log)
