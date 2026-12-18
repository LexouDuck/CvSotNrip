"""
CvSotNrip - rips the 3D models of Castlevania: Symphony of the Night (PS1, US release)
into one folder per model, each with .gltf/.bin, .dae, .obj/.mtl and .png textures.

    python cvsotnrip.py "Castlevania - Symphony of the Night (USA) (Track 1).bin" -o sotn_models
    python cvsotnrip.py game.cue -o out --only Spellbook,Clock_Tower
    python cvsotnrip.py sotn_files.zip -o out        # the zip from tools/pack_game_files.py
    python cvsotnrip.py extracted_disc_folder/ -o out

Needs Python 3.9+ with numpy and Pillow.
"""
import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import export                     # noqa: E402
import model as modelmod          # noqa: E402
from gamefiles import open_game   # noqa: E402
from models import REGISTRY       # noqa: E402
from riplib import export as riplib_export  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))


def load_layout(path):
    """output_layout.tsv: model name -> folder (None: automatic folders only)."""
    if path is None or path.lower() == "none":
        return {}
    layout = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\r\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            name, folder = line.split("\t")[:2]
            layout[name.strip()] = folder.strip().replace("\\", "/").strip("/")
    return layout


# Which graphics banks / palette sets each stage needs loaded besides the defaults
# (gfxBanks[0], cluts[0]): the ones the rooms showing the models load.
STAGE_OPTS = {
    "LIB": dict(gfx_banks=(0,), cluts=(0,)),
}


def rip(args):
    files = open_game(args.input)
    if files.version != "us":
        print("warning: DRA.BIN isn't the one from the US release (SLUS-00067) this tool's offsets are for;"
              " carrying on, but expect garbage" if files.exists("DRA.BIN") else "error: no DRA.BIN found")
        if not files.exists("DRA.BIN"):
            return 1
    only = {s.strip().lower() for s in args.only.split(",")} if args.only else None
    layout = load_layout(args.layout)
    # --preview: one preview.glb per folder, of the folder's first model in the layout file
    preview_of = {}
    for name, sub in layout.items():
        preview_of.setdefault(sub, name)
    os.makedirs(args.output, exist_ok=True)
    manifest = ["folder\tfile\tdescription\tparts\tfaces\ttextures"]
    t0 = time.time()
    for key, fn in REGISTRY:
        try:
            results = fn(files, STAGE_OPTS)
        except FileNotFoundError as e:
            print(f"  {key}: skipped, {e} isn't there")
            continue
        except Exception as e:          # a bad offset in one model shouldn't stop the others
            print(f"  {key}: FAILED ({type(e).__name__}: {e})")
            if args.debug:
                raise
            continue
        for m, vb in results:
            sub = layout.get(m.name, m.folder)
            if only and not ({m.name.lower(), key.lower(), m.folder.lower(), sub.lower()} & only):
                continue
            if layout and m.name not in layout:
                print(f"  ({m.name} isn't in the layout file: it goes to {m.folder}/)")
            materials, objects = modelmod.build(m, vb)
            r = export.Ripped(m.name, materials, objects, m)
            folder = os.path.join(args.output, *sub.split("/"))
            os.makedirs(folder, exist_ok=True)
            model = export.to_model(r, extras=dict(description=m.info))
            formats = [f for f in ("gltf", "dae", "obj") if not getattr(args, "no_" + f)]
            riplib_export.write_model(folder, model, formats, embed_textures=args.embed_textures,
                                      comment=m.info)
            if args.preview and preview_of.setdefault(sub, m.name) == m.name:
                riplib_export.write_glb(folder, export.to_model(export.first_frame(r), extras=dict(description=m.info)),
                                        embed_textures=True, name="preview")
            ntex = len({mm["slot"] for mm in materials.values() if mm["texture"] is not None})
            manifest.append(f"{sub}\t{m.name}\t{m.info}\t{len(m.parts)}\t{m.face_count()}\t{ntex}")
            extra = f" (also loaded {', '.join(dict.fromkeys(m.loaded))})" if m.loaded else ""
            print(f"  {sub}/{m.name}: {m.face_count()} polygons, {ntex} textures{extra}")
            if args.dump_vram:
                from PIL import Image
                from psx import rgba5551
                Image.fromarray(rgba5551(vb.vram.mem, False)).save(os.path.join(folder, f"{m.name}_vram.png"))
    with open(os.path.join(args.output, "manifest.tsv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(manifest) + "\n")
    print(f"{len(manifest) - 1} models in {time.time() - t0:.1f} s -> {args.output}")
    files.close()
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("input", help="disc image (.cue/.bin/.iso/.bin.ecm), folder of extracted files, "
                                  "or the zip from tools/pack_game_files.py")
    ap.add_argument("-o", "--output", default="sotn_models")
    ap.add_argument("--only", help="comma-separated model / folder names (see manifest.tsv)")
    ap.add_argument("--layout", default=os.path.join(HERE, "output_layout.tsv"),
                    help="file saying which folder each model goes to (default output_layout.tsv; "
                         "'none' = automatic folders)")
    ap.add_argument("--no-gltf", action="store_true")
    ap.add_argument("--no-dae", action="store_true")
    ap.add_argument("--no-obj", action="store_true")
    ap.add_argument("--preview", action="store_true",
                    help="also write a preview.glb in each folder (for The Models Resource): its first model "
                         "in the layout file, textures inside, posed at the first frame of its first animation, "
                         "without animations")
    ap.add_argument("--embed-textures", action="store_true",
                    help="put the PNGs inside the .bin instead of referencing the files next to it")
    ap.add_argument("--dump-vram", action="store_true", help="also save the rebuilt VRAM (debugging)")
    ap.add_argument("--debug", action="store_true", help="stop with a traceback on the first error")
    return rip(ap.parse_args())


if __name__ == "__main__":
    sys.exit(main())
