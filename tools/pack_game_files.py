"""
Copy the files CvSotNrip needs out of a Castlevania: Symphony of the Night (PS1) disc image
into one small .zip (about 10 MB), so they can be shared without uploading the whole disc.

    python pack_game_files.py "Castlevania - Symphony of the Night (USA) (Track 1).bin"
    python pack_game_files.py game.cue -o sotn_files.zip
    python pack_game_files.py game.bin --all          # every .BIN file on the disc (~45 MB)

Accepts .cue, raw .bin (2352-byte sectors), .iso or .bin.ecm (read through riplib.discimage).
"""
import argparse
import hashlib
import os
import sys
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from riplib import discimage  # noqa: E402

STAGES = ["LIB", "RLIB", "TOP", "RTOP", "ST0", "DAI", "RDAI", "NO3", "NP3", "RNO3", "NO2",
          "RNO2", "DRE", "CAT", "RCAT", "CEN", "RCEN", "NO1", "RNO1", "NO4", "RNO4", "RARE",
          "ARE", "NZ0", "NZ1", "RNZ0", "RNZ1", "NO0", "RNO0", "CHI", "RCHI"]
BOSSES = ["BO0", "BO3", "BO5", "RBO0", "RBO3", "RBO5"]
WANTED = (["SYSTEM.CNF", "DRA.BIN", "BIN/F_GAME.BIN", "BIN/F_GAME2.BIN", "BIN/RIC.BIN",
           "SERVANT/TT_004.BIN", "SERVANT/FT_004.BIN"]
          + [f"ST/{s}/{s}.BIN" for s in STAGES] + [f"ST/{s}/F_{s}.BIN" for s in STAGES]
          + [f"BOSS/{s}/{s}.BIN" for s in BOSSES] + [f"BOSS/{s}/F_{s}.BIN" for s in BOSSES])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("disc", help=".cue, .bin, .iso or .bin.ecm")
    ap.add_argument("-o", "--output", default="sotn_files.zip")
    ap.add_argument("--all", action="store_true", help="take every .BIN file and the main executable")
    a = ap.parse_args()
    disc = discimage.open_image(a.disc)
    entries = disc.files()
    boot = disc.boot_exe()
    exe = [boot[0]] if boot else []
    want = sorted(n for n in entries if n.endswith(".BIN")) if a.all else WANTED
    want = list(dict.fromkeys(["SYSTEM.CNF"] + exe + want))
    lines = []
    total = 0
    with zipfile.ZipFile(a.output, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in want:
            if name not in entries:
                lines.append(f"missing\t{name}")
                continue
            data = disc.read(*entries[name])
            total += len(data)
            z.writestr(name, data)
            lines.append(f"{hashlib.sha1(data).hexdigest()}\t{len(data)}\t{name}")
        z.writestr("manifest.tsv", "\n".join(lines) + "\n")
    print(f"{len(want)} files, {total / 1e6:.1f} MB -> {a.output} ({os.path.getsize(a.output) / 1e6:.1f} MB)")
    print("executable:", ", ".join(exe) or "not found")
    disc.close()


if __name__ == "__main__":
    sys.exit(main())
