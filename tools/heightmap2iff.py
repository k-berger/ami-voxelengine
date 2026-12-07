#!/usr/bin/env python3
"""Convert a picture into a heightmap IFF for the engine (eng_heightmap.ab3).

The picture is turned into grey (brighter = higher), scaled to the map size
and saved as an uncompressed 8 plane IFF ILBM with a grey ramp palette:
colour index = height 0..255.

    python3 tools/heightmap2iff.py map.png assets/heightmap.iff
    python3 tools/heightmap2iff.py --sample assets/heightmap.png

--sample writes an example island picture (PNG) to start painting from.
Needs Pillow (python3 -m pip install pillow).
"""
import argparse
import math
import random
import struct

from PIL import Image

MAP_SIZE = 128  # must match #HMAP_SIZE


def chunk(cid, data):
    pad = b'\0' if len(data) & 1 else b''
    return cid + struct.pack('>I', len(data)) + data + pad


def write_iff(img, path):
    w, h = img.size
    px = img.load()
    bmhd = struct.pack('>HHhhBBBBHBBhh', w, h, 0, 0, 8, 0, 0, 0, 0, 1, 1, w, h)
    cmap = bytes(v for i in range(256) for v in (i, i, i))
    bpr = ((w + 15) // 16) * 2
    body = bytearray()
    for y in range(h):
        for plane in range(8):
            row = bytearray(bpr)
            for x in range(w):
                if (px[x, y] >> plane) & 1:
                    row[x >> 3] |= 0x80 >> (x & 7)
            body += row
    form = b'ILBM' + chunk(b'BMHD', bmhd) + chunk(b'CMAP', cmap) + chunk(b'BODY', bytes(body))
    with open(path, 'wb') as f:
        f.write(chunk(b'FORM', form))


def value_noise(n, grid, rnd):
    """Smoothly interpolated random values, grid x grid across the map, wrapping."""
    lat = [[rnd.random() for _ in range(grid)] for _ in range(grid)]
    cell = n / grid
    out = [[0.0] * n for _ in range(n)]
    for y in range(n):
        gy = y / cell; iy = int(gy); fy = gy - iy; fy = fy * fy * (3 - 2 * fy)
        for x in range(n):
            gx = x / cell; ix = int(gx); fx = gx - ix; fx = fx * fx * (3 - 2 * fx)
            a, b = lat[iy % grid][ix % grid], lat[iy % grid][(ix + 1) % grid]
            c, d = lat[(iy + 1) % grid][ix % grid], lat[(iy + 1) % grid][(ix + 1) % grid]
            top, bot = a + (b - a) * fx, c + (d - c) * fx
            out[y][x] = top + (bot - top) * fy
    return out


def sample(path, seed=7):
    """An island: fractal noise, raised in the middle, sinking into the sea at the edges."""
    rnd = random.Random(seed)
    n = MAP_SIZE
    octaves = [(value_noise(n, g, rnd), 0.5 ** i) for i, g in enumerate((4, 8, 16, 32))]
    raw = [[0.0] * n for _ in range(n)]
    for y in range(n):
        for x in range(n):
            noise = sum(o[y][x] * a for o, a in octaves) / 1.875     # 0..1
            dx, dy = (x - n / 2) / (n / 2), (y - n / 2) / (n / 2)
            r = min(1.0, math.hypot(dx, dy * 1.15))
            land = 1 - r * r                                          # 1 centre .. 0 edge
            raw[y][x] = 0.6 * land + 0.8 * (noise - 0.5) * (0.3 + land)
    lo = min(map(min, raw)); hi = max(map(max, raw))
    img = Image.new('L', (n, n))
    px = img.load()
    for y in range(n):
        for x in range(n):
            v = (raw[y][x] - lo) / (hi - lo)                         # 0..1
            px[x, y] = int(v * 255)
    img.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--sample', action='store_true', help='write an example island picture to OUTPUT')
    ap.add_argument('input', nargs='?')
    ap.add_argument('output')
    a = ap.parse_args()
    if a.sample:
        sample(a.output)
        return
    if not a.input:
        ap.error('INPUT picture needed')
    img = Image.open(a.input).convert('L')
    if img.size != (MAP_SIZE, MAP_SIZE):
        img = img.resize((MAP_SIZE, MAP_SIZE), Image.BILINEAR)
    write_iff(img, a.output)


if __name__ == '__main__':
    main()
