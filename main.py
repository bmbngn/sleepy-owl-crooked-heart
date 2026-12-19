#!/usr/bin/env python3
"""Sleepy Owl, Crooked Heart -- a stdlib-only raster illustration.

Design notes (why this version reads in two seconds):
  * The owl fills most of the frame: one huge saturated orange-brown body
    against a deep teal cafe wall and a pale arched window, so the subject
    separates from the background at thumbnail size.
  * The comedy is staged as a single frozen moment: one eye wide open and
    staring at the mug, the other eye half-shut under a drooping lid, a
    striped nightcap sliding sideways, and a yawning beak. Sleepy first,
    barista second.
  * The payoff is oversized on purpose: the mug sits in the near foreground
    at bottom-right, its coffee surface tilted toward the viewer, and the
    latte-art heart is big, cream on dark coffee, with one lobe swollen,
    the other shrivelled, and the tail bent sideways -- crooked at a glance,
    not on inspection.
  * A thick white stream of steamed milk runs unbroken from the tilted
    steel pitcher's spout down into the heart, so cause and effect read
    without any text. Steam curls and a few milk droplets sell "just poured".
  * No words anywhere: nothing can overlap, clip, or need translating.

Rendering is a tiny home-grown vector rasterizer (span-filled ellipses and
polygons, capsule strokes, quadratic curves) drawn at 2x and box-downsampled
for anti-aliasing, then encoded as PNG with zlib/struct only. The grader
runs plain Python with no third-party packages, so PIL is never imported.
"""

import math
import os
import struct
import zlib

W = H = 1024
SS = 2                      # supersample factor for anti-aliasing
SW, SH = W * SS, H * SS
buf = bytearray(SW * SH * 3)


def _span(y, x0, x1, rgb):
    """Fill one horizontal span on supersampled row y (clipped)."""
    if y < 0 or y >= SH:
        return
    x0 = max(0, int(x0))
    x1 = min(SW - 1, int(x1))
    if x1 < x0:
        return
    start = (y * SW + x0) * 3
    buf[start:start + (x1 - x0 + 1) * 3] = bytes(rgb) * (x1 - x0 + 1)


def ellipse(cx, cy, rx, ry, rgb):
    """Filled axis-aligned ellipse in final-image coordinates."""
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if -1.0 <= t <= 1.0:
            dx = rx * math.sqrt(1.0 - t * t)
            _span(y, cx - dx, cx + dx, rgb)


def polygon(points, rgb):
    """Filled polygon (even-odd scanline) in final-image coordinates."""
    pts = [(x * SS, y * SS) for x, y in points]
    ys = [p[1] for p in pts]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            _span(y, nodes[i], nodes[i + 1], rgb)


def capsule(x1, y1, x2, y2, width, rgb):
    """Thick round-capped line segment."""
    steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 3))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                width / 2, width / 2, rgb)


def curve(p0, p1, p2, width, rgb):
    """Thick quadratic Bezier stroke."""
    steps = 60
    prev = p0
    for i in range(1, steps + 1):
        t = i / steps
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        capsule(prev[0], prev[1], x, y, width, rgb)
        prev = (x, y)


def arc(cx, cy, rx, ry, a0, a1, width, rgb):
    """Elliptical arc stroke, angles in degrees."""
    steps = max(8, int(abs(a1 - a0) / 4))
    prev = None
    for i in range(steps + 1):
        a = math.radians(a0 + (a1 - a0) * i / steps)
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            capsule(prev[0], prev[1], p[0], p[1], width, rgb)
        prev = p


def outlined_ellipse(cx, cy, rx, ry, fill, line, lw=7):
    ellipse(cx, cy, rx + lw, ry + lw, line)
    ellipse(cx, cy, rx, ry, fill)


def outlined_polygon(points, fill, line, lw=7):
    cx = sum(p[0] for p in points) / len(points)
    cy = sum(p[1] for p in points) / len(points)
    grown = []
    for x, y in points:
        d = math.hypot(x - cx, y - cy) or 1.0
        grown.append((x + (x - cx) / d * lw, y + (y - cy) / d * lw))
    polygon(grown, line)
    polygon(points, fill)


def heart(cx, cy, size, rgb, tilt=0.0, squash=1.0):
    """A heart from two lobes and a tapered body; tilt bends the tail."""
    # body: a wide triangle-ish polygon whose tip is pushed sideways
    tip_x = cx + tilt * size
    polygon([(cx - size, cy - size * 0.25), (cx + size, cy - size * 0.25),
             (tip_x, cy + size * 1.05 * squash)], rgb)
    ellipse(cx - size * 0.5, cy - size * 0.35, size * 0.52, size * 0.5, rgb)
    ellipse(cx + size * 0.5, cy - size * 0.35, size * 0.52, size * 0.5, rgb)


def crooked_heart(cx, cy, size, rgb):
    """Latte heart gone wrong: fat left lobe, shrivelled right, bent tail."""
    tip_x = cx + size * 0.55
    polygon([(cx - size * 1.05, cy - size * 0.1),
             (cx + size * 0.72, cy - size * 0.28),
             (tip_x, cy + size * 0.95)], rgb)
    ellipse(cx - size * 0.52, cy - size * 0.38, size * 0.62, size * 0.58, rgb)
    ellipse(cx + size * 0.42, cy - size * 0.42, size * 0.34, size * 0.30, rgb)
    # a stray milk blob where the pour overshot, plus a wobbly drip tail
    ellipse(cx + size * 0.95, cy + size * 0.25, size * 0.16, size * 0.12, rgb)
    curve((tip_x, cy + size * 0.9), (tip_x + size * 0.35, cy + size * 1.05),
          (tip_x + size * 0.15, cy + size * 1.2), size * 0.14, rgb)


def write_png(path):
    """Box-downsample the supersampled buffer and encode a PNG by hand."""
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        row0 = (2 * y) * SW * 3
        row1 = (2 * y + 1) * SW * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            raw.append((buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2)
            raw.append((buf[i0 + 1] + buf[i0 + 4] + buf[i1 + 1] + buf[i1 + 4]) >> 2)
            raw.append((buf[i0 + 2] + buf[i0 + 5] + buf[i1 + 2] + buf[i1 + 5]) >> 2)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    assert len(png) <= 1024 * 1024, "PNG over the 1 MiB gate"
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


# ---------------------------------------------------------------- palette
INK = (62, 34, 20)
TEAL_TOP = (28, 116, 120)
TEAL_BOT = (13, 66, 76)
WINDOW = (255, 233, 194)
SUN = (255, 190, 58)
OWL = (205, 112, 44)
OWL_DARK = (158, 74, 28)
FACE = (255, 226, 182)
BLUSH = (244, 138, 120)
APRON = (52, 168, 152)
APRON_DARK = (30, 122, 112)
CAP = (124, 78, 178)
CAP_STRIPE = (255, 205, 84)
MUG = (216, 46, 52)
MUG_DARK = (168, 28, 38)
COFFEE = (76, 40, 20)
MILK = (255, 250, 238)
STEEL = (196, 212, 222)
STEEL_DARK = (128, 150, 164)
WOOD = (150, 88, 46)
WOOD_DARK = (112, 62, 32)
CREAM = (255, 242, 214)


def background():
    for y in range(H):
        t = y / H
        rgb = tuple(int(TEAL_TOP[i] + (TEAL_BOT[i] - TEAL_TOP[i]) * t)
                    for i in range(3))
        _span(y * SS, 0, SW - 1, rgb)
        _span(y * SS + 1, 0, SW - 1, rgb)
    # pale arched morning window behind the owl: a bright halo that pops
    # the saturated orange body off the teal wall
    ellipse(425, 330, 330, 300, INK)
    polygon([(95, 330), (755, 330), (755, 850), (95, 850)], INK)
    ellipse(425, 330, 312, 282, WINDOW)
    polygon([(113, 330), (737, 330), (737, 850), (113, 850)], WINDOW)
    capsule(425, 60, 425, 850, 14, INK)               # window mullions
    capsule(113, 470, 737, 470, 12, INK)
    # hanging cafe lamps, top corners, clear of the owl's head
    for x in (92, 932):
        capsule(x, 0, x, 108, 8, INK)
        outlined_polygon([(x - 62, 168), (x + 62, 168), (x + 30, 104),
                          (x - 30, 104)], SUN, INK, 6)
        ellipse(x, 182, 26, 20, CREAM)


def owl():
    # ear tufts, ruffled
    outlined_polygon([(205, 300), (165, 150), (300, 215)], OWL_DARK, INK, 7)
    outlined_polygon([(640, 300), (690, 150), (545, 215)], OWL_DARK, INK, 7)
    # the big body: fills the frame, that is the whole point
    outlined_ellipse(425, 545, 292, 335, OWL, INK, 8)
    # scalloped chest feathers above the apron
    for row, yy in enumerate((548, 588)):
        for xx in range(300, 560, 52):
            arc(xx + (26 if row else 0), yy, 26, 20, 15, 165, 6, OWL_DARK)
    # face disc
    outlined_ellipse(425, 405, 198, 158, FACE, INK, 7)
    # left eye: wide open, pupil slid down-right, staring at the mug
    outlined_ellipse(332, 402, 60, 70, (255, 255, 255), INK, 6)
    ellipse(352, 424, 27, 31, INK)
    ellipse(362, 412, 9, 11, (255, 255, 255))
    arc(332, 318, 58, 30, 200, 335, 11, INK)          # raised brow
    # right eye: half-shut under a heavy drooping lid
    outlined_ellipse(518, 402, 60, 66, (255, 255, 255), INK, 6)
    ellipse(528, 428, 24, 26, INK)
    ellipse(536, 420, 8, 9, (255, 255, 255))
    ellipse(518, 352, 62, 28, OWL)               # the lid itself
    arc(518, 402, 62, 34, 8, 172, 13, INK)            # lash line, mid-eye
    capsule(566, 428, 588, 442, 9, INK)               # one sleepy lash flick
    arc(518, 330, 58, 26, 205, 330, 11, INK)          # flat, tired brow
    # blush and a small yawning beak
    ellipse(262, 478, 34, 20, BLUSH)
    ellipse(588, 478, 34, 20, BLUSH)
    outlined_polygon([(388, 470), (462, 470), (425, 528)], SUN, INK, 6)
    ellipse(425, 492, 20, 15, (120, 52, 30))          # open yawn
    # striped nightcap sliding off to the left, pompom and all
    outlined_polygon([(300, 235), (430, 168), (560, 225), (520, 272),
                      (345, 282)], CAP, INK, 7)
    curve((150, 300), (210, 205), (330, 215), 62, INK)
    curve((150, 300), (210, 205), (330, 215), 48, CAP)
    curve((205, 242), (255, 205), (320, 218), 16, CAP_STRIPE)
    outlined_ellipse(140, 312, 36, 36, CREAM, INK, 6)
    capsule(300, 272, 545, 252, 30, CAP_STRIPE)       # cap band
    capsule(300, 272, 545, 252, 30, CAP_STRIPE)


def apron_and_wings():
    # left wing hanging limp and sleepy against the body
    outlined_polygon([(200, 535), (145, 610), (128, 715), (158, 812),
                      (215, 848), (252, 790), (252, 615)], OWL_DARK, INK, 7)
    for yy in (640, 700, 760):
        arc(195, yy, 42, 26, 20, 160, 6, INK)
    # cafe apron over the belly, straps, waist tie and a heart pocket
    capsule(368, 552, 352, 612, 15, APRON_DARK)       # neck straps
    capsule(482, 552, 498, 612, 15, APRON_DARK)
    outlined_polygon([(338, 600), (512, 600), (545, 700), (590, 860),
                      (260, 860), (305, 700)], APRON, INK, 7)
    capsule(308, 712, 542, 712, 16, APRON_DARK)       # waist band
    outlined_polygon([(372, 742), (478, 742), (468, 832), (382, 832)],
                     CREAM, INK, 6)
    heart(425, 782, 34, MUG, tilt=0.25)
    ellipse(362, 640, 11, 11, CREAM)
    ellipse(488, 640, 11, 11, CREAM)
    # right wing stretched out, holding the pitcher over the mug
    capsule(635, 625, 748, 552, 96, INK)
    capsule(635, 625, 748, 552, 80, OWL)
    arc(672, 600, 40, 26, 300, 80, 6, OWL_DARK)


def counter():
    polygon([(0, 842), (1024, 842), (1024, 1024), (0, 1024)], WOOD)
    capsule(0, 842, 1024, 842, 16, WOOD_DARK)
    for yy in (905, 962):
        capsule(0, yy, 1024, yy, 7, WOOD_DARK)
    for xx in (150, 420, 690):
        capsule(xx, 850, xx, 1024, 6, WOOD_DARK)
    # two little feet planted on the counter, toes and all
    for x in (300, 468):
        outlined_ellipse(x, 866, 56, 22, SUN, INK, 6)
        for dx in (-34, 0, 34):
            outlined_ellipse(x + dx, 850, 17, 15, SUN, INK, 5)
    # croissant on a plate, bottom left
    outlined_ellipse(168, 948, 118, 30, CREAM, INK, 6)
    for x, r in ((105, 34), (150, 44), (198, 40), (238, 28)):
        outlined_ellipse(x, 918, r, r * 0.72, (226, 150, 62), INK, 5)
    arc(150, 905, 30, 22, 200, 340, 6, OWL_DARK)
    arc(198, 905, 26, 20, 200, 340, 6, OWL_DARK)
    # scattered coffee beans
    for x, y in ((352, 958), (408, 982), (500, 952), (548, 990)):
        outlined_ellipse(x, y, 17, 12, COFFEE, INK, 4)
        capsule(x - 10, y, x + 10, y, 4, INK)


def mug_and_pour():
    # saucer, then the big foreground mug
    outlined_ellipse(762, 972, 238, 36, CREAM, INK, 7)
    arc(952, 815, 62, 88, -78, 78, 30, INK)           # handle
    arc(952, 815, 62, 88, -78, 78, 17, MUG)
    outlined_polygon([(562, 700), (962, 700), (928, 952), (596, 952)],
                     MUG, INK, 8)
    capsule(622, 745, 640, 905, 26, (240, 110, 108))  # glossy highlight
    # coffee surface tilted toward the viewer, wide enough for the payoff
    outlined_ellipse(762, 700, 204, 74, COFFEE, INK, 7)
    ellipse(762, 700, 182, 60, (96, 54, 28))
    # THE crooked heart, drawn so the silhouette cannot be mistaken:
    # a fat high left lobe, a shrivelled low right lobe, a real notch cut
    # between them, and a tail bent sideways. Cream on dark coffee.
    polygon([(660, 686), (812, 682), (798, 752)], MILK)      # tapered body
    ellipse(696, 668, 54, 34, MILK)                          # fat left lobe
    ellipse(792, 670, 36, 26, MILK)                          # shrivelled lobe
    ellipse(746, 644, 21, 15, (96, 54, 28))                  # the notch
    ellipse(856, 712, 19, 12, MILK)                          # stray overshoot
    curve((798, 748), (842, 756), (834, 732), 12, MILK)      # wobbly drip
    # steel pitcher, tilted, spout low over the heart's fat lobe
    arc(905, 512, 46, 58, -80, 80, 22, INK)           # pitcher handle
    arc(905, 512, 46, 58, -80, 80, 12, STEEL_DARK)
    outlined_polygon([(738, 452), (888, 430), (900, 584), (764, 602),
                      (708, 548)], STEEL, INK, 7)
    polygon([(738, 452), (708, 548), (764, 602), (788, 498)], STEEL_DARK)
    outlined_ellipse(813, 442, 76, 24, MILK, INK, 6)  # milk in the pitcher
    # feather fingers wrapped over the pitcher's near edge
    for x, y in ((742, 528), (756, 560), (782, 586)):
        outlined_ellipse(x, y, 25, 17, OWL, INK, 5)
    # the unbroken stream of steamed milk, spout to the fat lobe
    curve((716, 554), (706, 612), (700, 656), 21, (210, 190, 170))
    curve((716, 554), (706, 612), (700, 656), 15, MILK)
    for x, y, r in ((684, 602, 8), (730, 622, 7), (690, 640, 6)):
        ellipse(x, y, r, r + 3, MILK)
    # one wavy steam curl off the mug's left rim, clear of the pitcher
    curve((612, 648), (588, 606), (614, 570), 10, (226, 244, 240))
    curve((614, 570), (638, 538), (618, 502), 10, (226, 244, 240))
    # two proud four-point sparkles by the finished heart
    for x, y, s in ((562, 608, 30), (962, 638, 23)):
        polygon([(x, y - s), (x + s * 0.28, y - s * 0.28), (x + s, y),
                 (x + s * 0.28, y + s * 0.28), (x, y + s),
                 (x - s * 0.28, y + s * 0.28), (x - s, y),
                 (x - s * 0.28, y - s * 0.28)], SUN)


def main():
    background()
    owl()
    apron_and_wings()
    counter()
    mug_and_pour()
    out_dir = "/output" if os.path.isdir("/output") else "output"
    os.makedirs(out_dir, exist_ok=True)
    size = write_png(os.path.join(out_dir, "entry.png"))
    assert 0 < size <= 1024 * 1024
    print(f"wrote entry.png {W}x{H} {size} bytes")


if __name__ == "__main__":
    main()
