"""
The clouds of the Royal Chapel's outdoor rooms (ST/DAI; sotn-decomp src/st/e_clouds.h,
EntityClouds).

Three horizontal layers in front of the camera (in DAI two above it, at y = -224 and -256,
and one below, at y = +96), each a grid of 256 x 256 tiles (cloudVector*) 8 wide and 8
deep, starting 0x1C0 in front of the camera. Each layer has an 8 x 8 pattern (data[].unkPtr):
0 is a gap, 1-6 pick one of the cloud pictures in cloudUVals (page 0xF, palette PAL_CLOUDS
0xC0). Every row is shaded darker with distance (from 128 down by 10 / 11 / 8 per row in red /
green / blue), so the far clouds melt into the dark purple sky (the game clears the screen to
(0x30, 0x28, 0x40)).

In game each layer also scrolls sideways and towards the camera, at its own speed, wrapping
every 8 tiles. Exported still, in camera space, one part per layer, x from -1024 to 1024: the
pattern repeats every 2048 units sideways, so copies placed side by side tile seamlessly.
"""
from model import Model
from sotngfx import VramBuilder

SEG = 0x8018242C                    # DAI e_clouds data
UVALS = SEG                         # MedusaCloudsUVal[7]: 4 x (u | v << 8)
VECS = SEG + 0x38                   # SVECTOR x 4
DATA = SEG + 0x118                  # cloudData[3]: u8* pattern, s16 y, s16 priority
TPAGE, PAL_CLOUDS = 0xF, 0xC0


def rip(files, opts):
    vb = VramBuilder(files)
    vb.init_game()
    ovl = vb.load_stage("ST", "DAI", **opts.get("DAI", {}))
    vb.finish()
    m = Model("Royal_Chapel_Clouds", "Royal_Chapel_Clouds",
              "Royal Chapel cloud layers (camera space, camera at the origin)")
    vec = [tuple(v) for v in ovl.svectors(VECS, 4)]
    uvs = []
    for i in range(7):
        w = [ovl.u16(UVALS + 8 * i + 2 * k) for k in range(4)]
        uvs.append([(x & 0xFF, x >> 8) for x in w])
    for layer in range(3):
        pattern = ovl.u32(DATA + 8 * layer)
        y = ovl.s16(DATA + 8 * layer + 4)
        for row in range(8):
            z = row * 0x100 + 0x1C0
            near = (128 - 10 * row, 128 - 11 * row, 128 - 8 * row)
            far = (118 - 10 * row, 117 - 11 * row, 120 - 8 * row)
            for k in range(-4, 4):
                cell = ovl.u8(pattern + row * 8 + (k & 7))
                if not cell:
                    continue
                x = k * 0x100
                pts = [(x + vx, y + vy, z + vz) for vx, vy, vz in vec]
                m.quad(f"layer{layer}", pts, uvs[cell], tpage=TPAGE, clut=PAL_CLOUDS,
                       col=[near, near, far, far], two_sided=True)
    return [(m, vb)]
