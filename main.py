#!/usr/bin/env python3
"""First latte art, poured half-asleep: a sleepy owl barista.

One original square 1024x1024 family-friendly picture, drawn
procedurally with the Python standard library only and written to
/output/entry.png (an optional first argument overrides the path for
local testing). Gate: whole PNG, 1024x1024, at most 1 MiB.

The frozen moment, readable in one glance:
  * A tiny round owl in a teal cafe apron stands on the counter,
    feathers ruffled, one eye half-shut under a heavy lid, the
    other barely open, little Z's drifting from its ear tuft.
  * One wing tips a steel milk jug with enormous concentration --
    tongue-tip beak, leaning-in posture -- and a thin white stream
    of steamed milk lands in an oversized coral mug.
  * The payoff is on the coffee: a big cream heart that is
    hilariously crooked, one lobe fat, one lobe thin, tilted like
    it is sliding off the surface. The owl has not noticed yet.
  * Morning cafe set dressing supports without competing: sunrise
    window, string lights, a CAFE board, croissant on a plate,
    steam curls, and a dusting of cocoa on the counter.

Presentation: one large saturated subject (amber owl, coral mug)
against a warm peach-cream ground with teal accents, ink outlines
on every main shape so the crooked heart and half-shut eye survive
thumbnail size. No pale wash, no near-black field.

Rendering: RGB buffer at 2x supersampling, scanline span fills,
circle-stamped thick lines, 2x2 box downsample, hand-written PNG
encoder (zlib + struct). Deterministic bytes on every run; the
only pseudo-randomness is a seeded LCG for cocoa speckles.
"""

import math
import os
import struct
import sys
import zlib

W = H = 1024
SS = 2
BW, BH = W * SS, H * SS

INK = (62, 40, 34)
WALL_TOP = (255, 214, 170)
WALL_LOW = (255, 236, 205)
PEACH = (255, 178, 128)
TEAL = (0, 150, 150)
TEAL_D = (0, 110, 116)
CORAL = (255, 96, 84)
CORAL_D = (224, 62, 72)
CREAM = (255, 246, 224)
OWL = (196, 122, 62)
OWL_D = (156, 88, 42)
OWL_L = (232, 170, 104)
BELLY = (255, 230, 196)
COFFEE = (122, 72, 40)
COFFEE_L = (160, 102, 58)
MILK = (255, 252, 244)
STEEL = (196, 214, 222)
STEEL_D = (140, 168, 182)
GOLD = (255, 196, 64)
WOOD = (172, 104, 60)
WOOD_D = (134, 76, 42)
PINK = (255, 158, 148)
SUN = (255, 205, 64)
SKY = (168, 226, 240)

buf = bytearray(BW * BH * 3)


def _span(y, x0, x1, col):
    if y < 0 or y >= BH:
        return
    x0 = max(0, int(x0))
    x1 = min(BW - 1, int(x1))
    if x1 < x0:
        return
    row = (y * BW + x0) * 3
    buf[row:row + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, col):
    for y in range(int(y0 * SS), int(y1 * SS) + 1):
        _span(y, x0 * SS, x1 * SS, col)


def ell(cx, cy, rx, ry, col, outline=0):
    if outline:
        ell(cx, cy, rx + outline, ry + outline, INK)
    for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        t = (yy / SS - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        _span(yy, (cx - dx) * SS, (cx + dx) * SS, col)


def poly(points, col, outline=0):
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys)), int(max(ys)) + 1):
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                xs.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, xs[i], xs[i + 1], col)
    if outline:
        for i in range(len(points)):
            line(points[i], points[(i + 1) % len(points)], outline, INK)


def line(p, q, width, col):
    steps = max(2, int(math.hypot(q[0] - p[0], q[1] - p[1]) * SS))
    for i in range(steps + 1):
        t = i / steps
        ell(p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t,
            width / 2, width / 2, col)


def rrect(x0, y0, x1, y1, r, col, outline=0):
    if outline:
        rrect(x0 - outline, y0 - outline, x1 + outline, y1 + outline,
              r + outline, INK)
    rect(x0 + r, y0, x1 - r, y1, col)
    rect(x0, y0 + r, x1, y1 - r, col)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ell(cx, cy, r, r, col)


def arc(cx, cy, rx, ry, a0, a1, width, col):
    steps = 48
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev, p, width, col)
        prev = p


FONT = {
    "C": ["01110", "10001", "10000", "10000", "10000", "10001", "01110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    " ": ["00000"] * 7,
}


def text(cx, cy, s, scale, col):
    width = len(s) * 6 * scale - scale
    x = cx - width / 2
    for ch in s:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    rect(x + gx * scale, cy + gy * scale,
                         x + (gx + 1) * scale - 1,
                         cy + (gy + 1) * scale - 1, col)
        x += 6 * scale


def speckle(seed, n, x0, x1, y0, y1, col, rmax=3.0):
    state = seed
    for _ in range(n):
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        fx = x0 + (state % 10000) / 10000 * (x1 - x0)
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        fy = y0 + (state % 10000) / 10000 * (y1 - y0)
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        r = 1.0 + (state % 100) / 100 * rmax
        ell(fx, fy, r, r * 0.7, col)


def background():
    for y in range(0, 800):
        t = y / 800
        col = tuple(int(WALL_TOP[i] + (WALL_LOW[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        rect(0, y, 1024, y + 1, col)
    # Sunrise window, left.
    rrect(48, 120, 308, 520, 36, SKY, outline=8)
    ell(150, 420, 74, 74, SUN, outline=5)
    ell(150, 420, 52, 52, (255, 232, 130))
    poly([(48, 520), (140, 420), (230, 500), (308, 440), (308, 520)],
         TEAL)
    rect(170, 120, 186, 520, WOOD_D)
    rect(48, 308, 308, 324, WOOD_D)
    # CAFE board, top right.
    rrect(700, 84, 968, 216, 18, TEAL_D, outline=7)
    rrect(716, 100, 952, 200, 12, TEAL)
    text(834, 122, "CAFE", 8, CREAM)
    ell(748, 178, 10, 10, GOLD)
    ell(920, 178, 10, 10, GOLD)
    # String lights across the top.
    arc(512, -140, 620, 260, 25, 155, 5, INK)
    for i in range(9):
        a = math.radians(32 + i * 14.5)
        x = 512 + 620 * math.cos(a)
        y = -140 + 260 * math.sin(a)
        line((x, y), (x, y + 26), 4, INK)
        ell(x, y + 42, 15, 19, GOLD if i % 2 else CORAL, outline=4)
    # Counter.
    rect(0, 800, 1024, 1024, WOOD)
    rect(0, 800, 1024, 830, WOOD_D)
    for y in (884, 950):
        rect(0, y, 1024, y + 5, WOOD_D)
    speckle(31337, 50, 40, 990, 840, 1000, COFFEE, 2.4)


def owl():
    # Tail feathers peeking behind, left.
    for dx, dy in ((-150, 120), (-168, 70), (-140, 168)):
        ell(372 + dx, 560 + dy, 34, 74, OWL_D, outline=6)
    # Round body.
    ell(372, 540, 196, 252, OWL, outline=8)
    ell(372, 600, 140, 180, BELLY)
    # Belly feather scallops.
    for row, yy in enumerate((560, 624, 688)):
        for xx in (312, 372, 432):
            arc(xx + (18 if row % 2 else -6), yy, 26, 18, 15, 165, 6, OWL_L)
    # Teal apron over the belly, with pocket and heart pin.
    poly([(268, 540), (476, 540), (512, 806), (232, 806)], TEAL, outline=7)
    rect(268, 540, 476, 578, TEAL_D)
    rrect(322, 668, 422, 762, 14, TEAL_D, outline=5)
    ell(372, 712, 17, 15, CORAL)
    poly([(357, 716), (387, 716), (372, 742)], CORAL)
    line((292, 540), (322, 452), 20, TEAL_D)
    line((452, 540), (422, 452), 20, TEAL_D)
    # Head: big, ruffled ear tufts.
    for (x, y, rx, ry) in ((238, 262, 40, 84), (282, 232, 36, 72),
                           (506, 262, 40, 84), (462, 232, 36, 72)):
        ell(x, y, rx, ry, OWL_D, outline=6)
    ell(372, 392, 188, 168, OWL, outline=8)
    # Face discs.
    ell(300, 396, 84, 92, BELLY)
    ell(444, 396, 84, 92, BELLY)
    ell(372, 452, 70, 62, BELLY)
    # Ruffled forehead feathers.
    for (x, y) in ((318, 268), (372, 252), (426, 268)):
        arc(x, y, 30, 22, 190, 350, 8, OWL_D)
    # Left eye: half-shut under a heavy lid, lashes down.
    ell(300, 396, 40, 44, INK)
    ell(286, 380, 13, 15, CREAM)
    poly([(256, 352), (344, 352), (344, 402), (256, 388)], OWL_L)
    line((256, 388), (344, 402), 9, INK)
    for x in (272, 300, 328):
        line((x, 396), (x - 6, 416), 6, INK)
    # Right eye: barely open, looking down at the mug.
    ell(444, 402, 38, 34, INK)
    ell(458, 414, 12, 12, CREAM)
    poly([(402, 356), (486, 356), (486, 392), (402, 382)], OWL_L)
    line((402, 382), (486, 392), 9, INK)
    # Sleepy brows, tiny beak with tongue-tip concentration.
    arc(300, 336, 48, 26, 205, 330, 9, OWL_D)
    arc(444, 336, 48, 26, 210, 335, 9, OWL_D)
    poly([(348, 452), (396, 452), (372, 492)], GOLD, outline=5)
    ell(372, 496, 12, 9, PINK, outline=3)
    ell(258, 462, 30, 18, PINK)
    ell(486, 462, 30, 18, PINK)
    # Drifting Z's from the right ear tuft.
    text(586, 262, "Z", 5, TEAL_D)
    text(632, 196, "Z", 7, TEAL)
    # Left wing resting on the counter, droopy.
    ell(196, 640, 52, 130, OWL_D, outline=7)
    arc(196, 700, 34, 60, 20, 160, 7, OWL)
    # Feet on the counter.
    for cx in (300, 444):
        for dx in (-26, 0, 26):
            ell(cx + dx, 812, 17, 12, GOLD, outline=4)


def mug_and_pour():
    # Right wing reaching out, holding the jug handle.
    line((520, 580), (612, 470), 62, OWL_D)
    line((520, 580), (612, 470), 46, OWL)
    # Steel milk jug, tipped toward the mug.
    poly([(586, 420), (700, 372), (748, 452), (712, 566), (612, 566),
          (574, 486)], STEEL, outline=7)
    poly([(700, 372), (776, 420), (748, 452)], STEEL_D, outline=6)
    ell(664, 470, 44, 66, (226, 238, 244))
    arc(590, 486, 34, 52, 90, 270, 13, STEEL_D)
    ell(616, 462, 40, 34, OWL, outline=6)   # wing-tip grip
    for dx in (-20, 0, 20):
        line((616 + dx, 486), (616 + dx, 512), 9, OWL_D)
    # The thin, careful stream of steamed milk, falling from the
    # spout in a near-vertical curve into the mug.
    stream = [(772, 428), (780, 492), (778, 556), (768, 624), (758, 682)]
    for i in range(len(stream) - 1):
        line(stream[i], stream[i + 1], 11, MILK)
    for i in range(len(stream) - 1):
        line(stream[i], stream[i + 1], 5, CREAM)
    ell(758, 688, 16, 10, MILK)
    # Oversized coral mug in the foreground.
    arc(916, 792, 62, 84, -80, 80, 30, CORAL_D)
    arc(916, 792, 62, 84, -80, 80, 18, CORAL)
    poly([(592, 690), (912, 690), (876, 928), (628, 928)], CORAL, outline=8)
    poly([(592, 690), (668, 690), (652, 928), (628, 928)], CORAL_D)
    ell(752, 690, 160, 52, CORAL_D, outline=7)
    ell(752, 688, 142, 42, COFFEE)
    ell(752, 684, 128, 35, COFFEE_L)
    # The crooked heart: fat left lobe, thin right lobe, tilted,
    # its point sliding toward the rim. This is the whole joke.
    ell(700, 670, 48, 31, MILK)            # fat left lobe
    ell(790, 656, 26, 19, MILK)            # thin right lobe, higher
    poly([(656, 682), (816, 664), (792, 700), (742, 726), (700, 706)],
         MILK)
    poly([(712, 700), (792, 692), (748, 728)], MILK)   # off-centre point
    ell(744, 660, 17, 13, COFFEE_L)        # notch between the lobes
    ell(694, 662, 20, 11, CREAM)
    # Saucer and spoon.
    ell(752, 946, 196, 34, TEAL, outline=7)
    ell(752, 938, 150, 24, TEAL_D)
    line((880, 956), (972, 928), 12, STEEL_D)
    ell(982, 924, 22, 14, STEEL, outline=4)
    # Steam curls.
    for cx in (664, 752, 836):
        arc(cx, 612, 20, 34, 290, 110, 9, MILK)
    # Croissant on a plate, bottom left.
    ell(168, 934, 132, 30, TEAL, outline=6)
    ell(168, 926, 104, 22, CREAM)
    for (x, r) in ((96, 34), (140, 46), (190, 50), (238, 36)):
        ell(x, 896, r, r * 0.78, (232, 156, 70), outline=5)
    for x in (118, 166, 214):
        arc(x, 896, 16, 30, 250, 110, 6, WOOD_D)


def render():
    background()
    owl()
    mug_and_pour()


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        for x in range(W):
            acc = [0, 0, 0]
            for dy in range(SS):
                base = ((y * SS + dy) * BW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    acc[0] += buf[i]
                    acc[1] += buf[i + 1]
                    acc[2] += buf[i + 2]
            raw += bytes((acc[0] // 4, acc[1] // 4, acc[2] // 4))

    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    assert len(png) <= 1024 * 1024, len(png)
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(png)
    print(f"wrote {W}x{H} PNG, {len(png)} bytes to {path}")


def main():
    render()
    out = sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png"
    write_png(out)


if __name__ == "__main__":
    main()
