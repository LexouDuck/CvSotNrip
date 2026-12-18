"""
Copy the files CvSotNrip needs out of a Castlevania: Symphony of the Night (PS1) disc image
into one small .zip (about 10 MB), so they can be shared without uploading the whole disc.
The same as `cvsotnrip.py DISC --dump sample` (which writes it to <out>/_dump/sample/).

    python pack_game_files.py "Castlevania - Symphony of the Night (USA) (Track 1).bin"
    python pack_game_files.py game.cue -o sotn_files.zip
    python pack_game_files.py game.bin --all          # every .BIN file on the disc (~45 MB)

Accepts .cue, raw .bin (2352-byte sectors), .iso or .bin.ecm (read through riplib.discimage).
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from gamefiles import open_game, pack_files  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("disc", help=".cue, .bin, .iso or .bin.ecm")
    ap.add_argument("-o", "--output", default="sotn_files.zip")
    ap.add_argument("--all", action="store_true", help="take every .BIN file and the main executable")
    a = ap.parse_args()
    files = open_game(a.disc)
    try:
        pack_files(files, a.output, a.all)
    finally:
        files.close()


if __name__ == "__main__":
    sys.exit(main())
