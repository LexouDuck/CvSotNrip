# CvSotNrip — 3D model ripper for Castlevania: Symphony of the Night (PS1)

Rips the 3D models of the PlayStation version of *Castlevania: Symphony of the Night*
(US release, SLUS-00067) into ready-to-upload folders, one per model, each containing

| file | contents |
|---|---|
| `<name>.gltf` + `<name>.bin` | glTF 2.0, one node per part, unlit materials, vertex colours |
| `<name>.glb` | with `--formats glb`: the same in one binary glTF file |
| `<name>.dae` | with `--formats dae`: COLLADA 1.4.1 |
| `<name>.obj` / `.mtl` | with `--formats obj`: Wavefront OBJ (vertex colours as `v x y z r g b`) |
| `<name>.blend` | with `--formats blend`: the glTF imported into Blender, saved (needs Blender: `--blender PATH`, on the PATH, or through `BLENDER`) |
| `<name>_texNN.png` | textures, shared by all the formats |

and a `manifest.tsv` listing every model (folder, name, description, part / polygon / texture counts).

The glTF references its textures as the PNG files beside it rather than containing them,
since The Models Resource wants textures as separate files. Keep the PNGs next to the
`.gltf`/`.bin` when moving them. `--embed-textures` puts them inside the `.bin` instead.

No GUI and no Blender needed (except for `.blend` files): plain Python 3.9+ with `numpy` and
`Pillow`.

## What it rips

SotN is a 2D game. Its few 3D objects are hand-written vertex tables and little draw routines
inside the code overlays, each drawn through the GTE in its own way. There is no common
model format. CvSotNrip has one extractor per object. Each reads that object's data from your
disc at offsets worked out from the [sotn-decomp](https://github.com/Xeeynamo/sotn-decomp)
project's decompilation, and repeats the object's draw code in 3D instead of on screen.

| automatic folder | models | from | notes |
|---|---|---|---|
| `Save_Coffin` | `Save_Coffin`, `Save_Crystal`, `Save_Coffin_Sequence` (+ `_B`) | `DRA.BIN` | the coffin that closes around Alucard when saving, and the crystal it forms from. `_Sequence` holds both (coffin shown at rest) for the save animation. `_B`: the palette used once, in the Underground Caverns room before the Succubus |
| `Spellbook`, `Magic_Tome` | `Spellbook`, `Magic_Tome`, `Unused_Book` | `ST/LIB` | Long Library flying books: two hinged covers (parts `cover_left` / `cover_right`), closed at rest. `Unused_Book` is a third UV set the game never uses |
| `Library_Bookcase` | `Library_Bookcase` | `ST/LIB` | the bookcase that spins round to open a passage |
| `Clock_Tower` | `Clock_Tower`, `Clock_Tower_Prologue` | `ST/TOP`, `ST/ST0` | the background clock tower of the Castle Keep, and the shorter one in the prologue |
| `Royal_Chapel_Hall` | `Royal_Chapel_Hall` | `ST/DAI` | the hall of stained-glass windows behind the Royal Chapel: windows, the rays of light from the right-hand windows and the patches they cast on the floor, ceiling ribs, far doorway and the strip of light down the middle, as one scene. The rays are **rebuilt** (the game places them in screen space) |
| `Royal_Chapel_Clouds` | `Royal_Chapel_Clouds` | `ST/DAI` | the cloud layers above and below the Royal Chapel's outdoor rooms (tile seamlessly sideways) |
| `Castle_Keep_Clouds` | `Castle_Keep_Clouds` | `ST/TOP` | the Castle Keep's sky: sparse clouds above, a sea of clouds below (tile seamlessly sideways) |
| `Background_House` | `House_A`, `House_B`, `House_Nightmare_A/B` | `ST/NO2`, `ST/DRE` | the 3D houses behind Olrox's Quarters and in Alucard's nightmare (two palette sets each) |
| `Castle_Door` | `Castle_Door` | `ST/NO3` | a leaf of the castle's front door that slams shut in the intro |
| `Sealed_Door` | `Sealed_Door` | `ST/NO0` | a magically sealed door (Jewel of Open) with its glow. **Rebuilt**: the game draws it as flat strips sized by sine and cosine, not with the GTE; CvSotNrip builds the 3D door those strips are a projection of (see `models/sealed_door.py`) |
| `Coffin_Fake_Trio` | `Coffin_Fake_Trio` | `BOSS/RBO0` | the coffin the fake Trevor, Grant and Sypha come out of (parts `door_left`, `door_right`, `body`) |
| `Catacombs_Cavern` | `Catacombs_Cavern`, `Catacombs_Cavern_Ice` | `ST/CAT`, `ST/RCAT` | the sloped cave walls behind the lava in the Catacombs, and the icy ones of the inverted castle's Floating Catacombs (built upside down, as in game). Both tile seamlessly sideways |
| `Shaft_Rings` | `Shaft_Rings` | `ST/RCEN` | the three rings spinning around Shaft's crystal ball |
| `Darkwing_Bat_Wings` | `Darkwing_Bat_Wings` | `ST/RNZ1` | Darkwing Bat's wings (the body is a sprite), spread flat at rest |
| `Unused_Orb` | `Unused_Orb` | `ST/ST0` | an unfinished attack of the prologue's final Dracula: a spinning icosahedron and four ribbons spiralling in. Its textures point at unrelated pictures (part of the damage-number font, the "Now Loading" caption), exported as they are |
| `Giant_Cross` | `Giant_Cross` | `DRA.BIN` | the giant spinning cross of the Cross's item crash, upright. Richter's copy (`RIC.BIN`) has the same geometry and, in `F_GAME2.BIN`, the same pictures, so it only comes out (as `Giant_Cross_Richter`) if they ever differ |
| `Sword_Familiar` | `Sword_Familiar`, `Sword_Familiar_Lv50`, `..._UnusedUV` | `SERVANT/TT_004`, `FT_004` | the Sword familiar: the sword it is below level 50 and the bigger one from level 50. Each mesh has a second UV set the game never picks (`_UnusedUV`) |
| `Death_Sky_Swirl` | `Death_Sky_Swirl` | `ST/NO3` | the sky swirling over the castle entrance while Death takes Alucard's equipment: a flat square split into 8 x 8, depth-cued |
| `Outer_Wall_Brick` | `Outer_Wall_Brick`, `Outer_Wall_Brick_Small` | `ST/NO1` | the stone blocks tumbling out of the Outer Wall's crumbling wall, and the small pieces they break into, GTE-lit as at rest |
| `Frozen_Shade` | `Frozen_Shade_Crystal`, `Frozen_Shade_Icicle` | `ST/NO4` | Frozen Shade's crystal form and the icicles she throws: untextured, GTE-lit, additive |
| `Shutting_Window` | `Shutting_Window` | `ST/NO3` | the pair of shutters at the castle entrance that the wind blows open and slams shut |
| `Azaghal_Sword` | `Azaghal_Sword` | `ST/RARE` (also `ST/RNO2`) | Azaghal's giant sword: two textured planes crossed along the blade, hanging from the hilt. RNO2's copy only comes out (as `Azaghal_Sword_RNO2`) if its pictures differ |
| `Prologue_Vortex` | `Prologue_Vortex` | `ST/ST0` | the twisting tunnel behind Dracula's final form in the prologue (built in code: 16 rings of 16 points), depth-cued |

The inverted castle's copies (`RTOP`, `RNO2`, `RDAI`, `RLIB`, `RBO3`...) use the same data turned
upside down, so they aren't ripped separately. Not 3D, so not here: the castle drawbridge that rises
in the intro (flat sprites turned in the screen plane) and Shaft's crystal ball (a sprite).

Every other piece of code in the decompilation that projects points with the GTE was checked too.
What it draws is single flat cards or effects built from scratch each frame, left out: the bell
(DAI, flat), the 3D stage-name cards (NZ0, CHI), the lava surfaces (CAT, RCAT), Frozen Half's
blizzard and Scylla's water blade (one spinning square each), the Armor Lord's and Plate Lord's
death flames (a ring of fire sized each frame), the diamond tunnel of the Doppleganger rooms
(BO4), Dracula's dematerializing background tiles (ST0), particles (Life Max Up, the Hellfire
Beast's pillars, the Spectral Sword's ring of swords, which are sprites), and the Long Library's
background layers (sprites placed by depth).

### Animations

Replayed from the game's own code, at 60 frames a second:

| model | clips |
|---|---|
| `Spellbook`, `Magic_Tome` | `attack` (the covers open while the pages fly out, then close), `death` |
| `Save_Crystal` | `idle` (slow spin, heartbeat pulse) |
| `Save_Coffin` | `shatter` (each triangle flies off outward and upward in turn) |
| `Save_Coffin_Sequence` | `save` (crystal grows and spins up, turns into the coffin, which stops facing the camera, spins up again and shatters), `save_failed` (the coffin morphs back into the crystal) |
| `Library_Bookcase` | `push` (pushed for 2 s, then coasts, with the game's momentum and friction) |
| `Castle_Door` | `slam_shut` |
| `Coffin_Fake_Trio` | `fight_start` (doors shut, it spins, doors open) |
| `Sealed_Door` | `open_close` |
| `Shaft_Rings` | `spin` (2048 frames, loops) |
| `Darkwing_Bat_Wings` | `fly`, `hover`, `swoop` (one cycle each, loops) |
| `Unused_Orb` | `gather` (the streams wind in, the orb appears far away and comes closer, spinning; streams are morph targets, glTF only) |
| `Giant_Cross` | `spin` (128 frames, loops; with the game's tilt) |
| `Death_Sky_Swirl` | `swirl` (128 frames, loops) |
| `Frozen_Shade_Crystal`, `Frozen_Shade_Icicle` | `spin` (128 frames, loops) |
| `Prologue_Vortex` | `spin` (1024 frames, loops; the texture scroll is left out) |
| `Shutting_Window` | `blow` (open, slam shut, rest; loops) |

The glTF has every clip as a separate animation. The DAE has the clips that move whole parts
one after another on one timeline, each also given as an `<animation_clip>` (start/end
times).

Which programs read the DAE animations (tested): **Blender 4.3 and 4.4** import them, one
action per part holding all the clips back to back, at Blender's frame rate (the clips' timing
is kept). **Blender 4.2 LTS** imports no COLLADA animation at all, not even from DAE files it
exported itself. **Blender 5.0 and later** have no COLLADA importer any more. In any of them
the `.gltf` is the better choice: every clip becomes a named action (and morph clips become
shape-key animations). Clips that bend meshes (morph targets: the wings, the shatter, the failed save's
morph) are glTF-only, since Blender's COLLADA importer ignores `<morph>`; there the DAE has the
rest pose. The OBJ is always the rest pose. A part that only shows during an animation (the
crystal in `Save_Coffin_Sequence`) has scale 0 at rest and is left out of the OBJ. The game
fades the crystal into the coffin, but glTF can't animate transparency, so the `save` clip
swaps them where the two fades meet.

## Install

```
pip install numpy pillow
```

## Usage

```
python cvsotnrip.py "Castlevania - Symphony of the Night (USA) (Track 1).bin" -o sotn_models
python cvsotnrip.py game.cue -o sotn_models
python cvsotnrip.py game.cue -o out --only Spellbook,Clock_Tower     # model or folder names
python cvsotnrip.py sotn_files.zip -o out     # zip made by --dump sample
python cvsotnrip.py game.cue -o out --dump sample   # writes out/_dump/sample/sotn_files.zip
python cvsotnrip.py extracted/ -o out         # folder with DRA.BIN, BIN/F_GAME.BIN, ST/LIB/LIB.BIN...
```

Inputs can be `.cue`, raw `.bin` (2352-byte sectors), `.iso`, `.bin.ecm`, a folder of files copied
off the disc, or the zip from `--dump sample` or `tools/pack_game_files.py` (only the ~70 files CvSotNrip reads,
roughly 10 MB zipped). `.chd` / `.pbp` images must be converted to `.bin/.cue` first (`chdman extractcd`).

| option | effect |
|---|---|
| `--only LIST` | only these models / folders |
| `--layout FILE` | which folder each model goes to (default `output_layout.tsv`; `none` = the automatic folders) |
| `--formats LIST` | what to write for each model, comma-separated: `gltf` (`.gltf` + `.bin`), `glb`, `dae`, `obj`, `blend` (made by Blender from the glTF, see `--blender`); `none` for the textures only. Default: `gltf` (`--format` is the same option) |
| `--blender PATH` | the Blender program that makes the `.blend` files of `--formats blend` (default: `$BLENDER`, `blender` on the PATH, or the usual install folders) |
| `--tmp DIR` | folder for temporary files (decoded `.ecm` disc images, Blender's job lists...; default: the system's temporary folder) |
| `--no-anims` | no animations: the parts that move stay, still, in their rest pose |
| `--fps N` | play the animations at N frames per second (default: the game's, 60 for most) |
| `--embed-textures` | put the PNGs inside the `.bin` instead of next to it |
| `--dump KINDS` | instead of ripping, write these (comma-separated) to `<out>/_dump/<kind>/` and stop: `files` (the game's files), `sample` (`sotn_files.zip`, the ~70 files CvSotNrip reads), `vram` (each model's rebuilt VRAM, to check textures) |
| `--list` | list the models that would be ripped (folder and name, registry key), write nothing and stop |
| `--debug` | stop with a traceback on the first error instead of skipping that model |
| `-v`, `--verbose` | print more: what is being done, details, and a traceback for each model that fails |

Each file read is compared with the US release's SHA-1 (from sotn-decomp). Other releases
(Japanese, European, Greatest Hits revisions...) are reported, and their models will very likely
come out wrong, since the data sits at other offsets there.

## Output layout

`output_layout.tsv` says which folder (under `-o`) each model goes to, one `model<TAB>folder`
line per model. The default sorts them into `BG/`, `ENEMY/` and `OBJECT/`:

```
sotn_models/
  manifest.tsv
  BG/Catacombs_Cavern/  BG/Catacombs_Cavern_Ice/  BG/ClockTower/  BG/ClockTower_Prologue/
  BG/House/ (House_A, House_B)  BG/House_Nightmare/  BG/RoyalChapel_Clouds/  BG/RoyalChapel_Hall/
  BG/Save_Coffin/ (Save_Coffin, Save_Coffin_Sequence)  BG/Save_Coffin_Nightmare/ (the _B ones)
  BG/Save_Crystal/  BG/Save_Crystal_Nightmare/
  ENEMY/DarkwingBat_Wings/  ENEMY/MagicTome/  ENEMY/Shaft_Rings/  ENEMY/Spellbook/  ENEMY/UnusedBook/
  OBJECT/CastleGate/  OBJECT/Coffin_FakeTrio/  OBJECT/Library_Bookcase/  OBJECT/SealedDoor/
added since:
  BG/CastleKeep_Clouds/  BG/CastleEntrance_SkySwirl/  BG/Vortex_Prologue/
  ENEMY/Azaghal_Sword/  ENEMY/FrozenShade/ (crystal, icicle)  ENEMY/UnusedOrb/
  OBJECT/GiantCross/  OBJECT/OuterWall_Brick/ (+ _Small)  OBJECT/ShuttingWindow/
  OBJECT/SwordFamiliar/ (+ _Lv50)  OBJECT/SwordFamiliar_Unused/ (the unused UV sets)
```

Edit the file to move things around (`--layout other.tsv` to use another one). A model the file
doesn't list goes to its automatic folder (the first column of the table above), and the console
says so.

## Conventions

* **Axes and units:** the game's GTE space (x right, y down, z away from the camera) becomes Y-up,
  right-handed: (x, y, z) → (x, −y, −z). 1 game unit = 1 cm, so the save coffin is ~1 m tall.
  Objects are exported in their own model space, except the backgrounds the game builds in front
  of its camera (`Royal_Chapel_Hall`, `Royal_Chapel_Clouds`, `Castle_Keep_Clouds`, `Catacombs_Cavern`): those are in
  camera space, with the game's camera at the origin looking down −Z.
* **Winding / culling:** where the game culls back faces (NCLIP) the export is single-sided.
  Where it draws every face sorted by depth instead, the materials are double-sided
  (material names ending in `_2s`).
* **Colours:** the PS1 multiplies textures by vertex colours where 128 = unchanged. Exported
  vertex colours are that value / 128, so most models have plain white ones (left out of the glTF).
  Above 128 the PS1 brightens the texture, which a vertex colour can't: where a texture is tinted
  up to t > 128, its PNG is brightened by t / 128 and the vertex colours divided by as much
  (the Castle Keep clouds, the houses, a chapel window).
  Untextured polygons (the chapel's strip of floor light) get their colour as-is (value / 255).
* **Transparency:** semi-transparent polygons get blended materials named after the PS1 mode
  (`tex03_add`, `_half`, `_sub`, `_quarter`), approximated in glTF/OBJ/DAE with an alpha value.
  Palette colour 0 (0x0000) is see-through, as on the console.
* **Textures:** one PNG per (texture page, palette) pair, cropped to the texels the model uses.

## How textures are found

The textures are rebuilt from scratch, as the game loads them (sotn-decomp `cd.c`, `4AEA4.c`, `4A538.c`):

1. `BIN/F_GAME.BIN` → VRAM x 0x200–0x3FF, y 0x100–0x1FF (shared graphics), plus its palette strip
2. `F_<stage>.BIN` → VRAM x 0x200–0x3FF, y 0–0xFF (the stage's tiles), plus its palette strip
3. the stage overlay's graphics banks (`gfxBanks[]`, mostly compressed with SotN's nibble RLE)
4. palette definitions (DRA's and the stage's `cluts[]`) → the 0x300 palettes in `g_Clut`

A primitive's palette number n is colours `g_Clut[16 n …]`. If a model's texels or palette are
still empty after the stage's defaults, CvSotNrip loads the graphics bank / palette definition of
that stage that provides them, as the room showing the model would, and the console output says
which (`also loaded gfxBanks[3]`). Animated palettes (glows, colour cycling, fades) are taken at
their first frame.

## Files

| file | |
|---|---|
| `cvsotnrip.py` | command line |
| `output_layout.tsv` | output folder of each model |
| `gamefiles.py` | disc image / folder / zip access, US release checksums |
| `riplib/` | code shared by every *rip script (FF8rip, FF9rip, FFTrip, CvSotNrip, MGSrip, MPHDSrip, SotCrip, SC2rip; the same files in each): `discimage.py` + `ecm.py` read disc images (`.cue`/`.bin`/`.iso`/`.bin.ecm`), `ndsrom.py` DS ROMs; `model.py` is the model every ripper builds before writing files (nodes, meshes, skins, materials, animations), which `export.py` writes as glTF, GLB, COLLADA and OBJ |
| `psx.py` | VRAM, texture page decoding, GTE rotation matrices |
| `sotngfx.py` | SotN decompression, VRAM and palette rebuild |
| `model.py` | polygons → per-material triangle lists and cropped textures |
| `export.py` | turns a ripped model into the riplib model (`riplib/model.py`), which `riplib/export.py` writes as glTF+bin / OBJ+MTL / DAE |
| `models/*.py` | one extractor per object, each documented with the sotn-decomp source it follows |
| `tools/pack_game_files.py` | copies the files CvSotNrip needs off a disc image into a small zip (as `--dump sample` does) |
| `tools/render_gltf.py` | software renderer for checking exports (`.gltf` or `.glb`) (`--camera --fov 14.25` shows `Royal_Chapel_Hall` as the game does, `--camera --fov 67.4` `Catacombs_Cavern`; `--anim N --frames 0,30,60` renders frames of a clip) |

## Credits

All knowledge of the game's code and data comes from the
[sotn-decomp](https://github.com/Xeeynamo/sotn-decomp) contributors' decompilation.
Disc / ECM reading and the exporters come from [FF9rip](https://github.com/LexouDuck/FF9rip).
