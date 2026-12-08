"""
Copy the files CvSotNrip needs out of a Castlevania: Symphony of the Night (PS1) disc image
into one small .zip (about 10 MB), so they can be shared without uploading the whole disc.

    python pack_game_files.py "Castlevania - Symphony of the Night (USA) (Track 1).bin"
    python pack_game_files.py game.cue -o sotn_files.zip
    python pack_game_files.py game.bin --all          # every .BIN file on the disc (~45 MB)

Accepts .cue, raw .bin (2352-byte sectors) or .iso. Plain Python 3, no extra packages.
"""
import argparse
import hashlib
import os
import re
import struct
import sys
import zipfile

SYNC = b"\x00\xff\xff\xff\xff\xff\xff\xff\xff\xff\xff\x00"

STAGES = ["LIB", "RLIB", "TOP", "RTOP", "ST0", "DAI", "RDAI", "NO3", "NP3", "RNO3", "NO2",
          "RNO2", "DRE", "CAT", "RCAT", "CEN", "RCEN", "NO1", "RNO1", "NO4", "RNO4", "RARE",
          "ARE", "NZ0", "NZ1", "RNZ0", "RNZ1", "NO0", "RNO0", "CHI", "RCHI"]
BOSSES = ["BO0", "BO3", "BO5", "RBO0", "RBO3", "RBO5"]
WANTED = (["SYSTEM.CNF", "DRA.BIN", "BIN/F_GAME.BIN", "BIN/F_GAME2.BIN", "BIN/RIC.BIN",
           "SERVANT/TT_004.BIN", "SERVANT/FT_004.BIN"]
          + [f"ST/{s}/{s}.BIN" for s in STAGES] + [f"ST/{s}/F_{s}.BIN" for s in STAGES]
          + [f"BOSS/{s}/{s}.BIN" for s in BOSSES] + [f"BOSS/{s}/F_{s}.BIN" for s in BOSSES])


def bin_from_cue(cue):
    with open(cue, encoding="utf-8", errors="replace") as f:
        for line in f:
            m = re.match(r'\s*FILE\s+"?(.+?)"?\s+BINARY', line, re.I)
            if m:
                return os.path.join(os.path.dirname(cue), m.group(1))
    raise ValueError(f"{cue}: no BINARY FILE entry")


class Disc:
    def __init__(self, path):
        if path.lower().endswith(".cue"):
            path = bin_from_cue(path)
        self.f = open(path, "rb")
        size = os.path.getsize(path)
        head = self.f.read(16)
        if head[:12] == SYNC and size % 2352 == 0:
            self.ss, self.off = 2352, (16 if head[15] == 1 else 24)
        elif size % 2048 == 0:
            self.ss, self.off = 2048, 0
        else:
            raise ValueError(f"{path}: not a .bin/.iso disc image (convert .chd/.pbp/.ecm to .bin/.cue first)")

    def read(self, lba, n):
        out = bytearray()
        for i in range(n):
            self.f.seek((lba + i) * self.ss + self.off)
            out += self.f.read(2048)
        return bytes(out)

    def files(self):
        pvd = self.read(16, 1)
        if pvd[1:6] != b"CD001":
            raise ValueError("no ISO9660 file system found")
        stack = [("", struct.unpack_from("<I", pvd, 156 + 2)[0], struct.unpack_from("<I", pvd, 156 + 10)[0])]
        seen = set()
        while stack:
            prefix, lba, size = stack.pop()
            if lba in seen:
                continue
            seen.add(lba)
            data = self.read(lba, (size + 2047) // 2048)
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
                    stack.append((prefix + name + "/", l, s))
                else:
                    yield prefix + name, l, s

    def extract(self, lba, size):
        return self.read(lba, (size + 2047) // 2048)[:size]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("disc", help=".cue, .bin or .iso")
    ap.add_argument("-o", "--output", default="sotn_files.zip")
    ap.add_argument("--all", action="store_true", help="take every .BIN file and the main executable")
    a = ap.parse_args()
    disc = Disc(a.disc)
    entries = {name.upper(): (lba, size) for name, lba, size in disc.files()}
    exe = [n for n in entries if re.match(r"S[CL][UEP]S_\d{3}\.\d{2}$", n)]
    want = sorted(n for n in entries if n.endswith(".BIN")) if a.all else WANTED
    want = list(dict.fromkeys(["SYSTEM.CNF"] + exe + want))
    lines = []
    total = 0
    with zipfile.ZipFile(a.output, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in want:
            if name not in entries:
                lines.append(f"missing\t{name}")
                continue
            data = disc.extract(*entries[name])
            total += len(data)
            z.writestr(name, data)
            lines.append(f"{hashlib.sha1(data).hexdigest()}\t{len(data)}\t{name}")
        z.writestr("manifest.tsv", "\n".join(lines) + "\n")
    print(f"{len(want)} files, {total / 1e6:.1f} MB -> {a.output} ({os.path.getsize(a.output) / 1e6:.1f} MB)")
    print("executable:", ", ".join(exe) or "not found")


if __name__ == "__main__":
    sys.exit(main())
