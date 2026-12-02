#!/usr/bin/env python3
"""Cutest Kitten Picture Showdown - procedural kitten picture.

Draws a ginger kitten curled in a sunlit wicker basket, reaching a paw
toward a tiny butterfly. Pure Python stdlib: the PNG is encoded by hand
with struct + zlib (no Pillow). Fully deterministic: fixed seed, no clock,
no environment dependence. Writes /output/entry.png (or $OUTPUT_DIR).
"""

import math
import os
import random
import struct
import zlib

W, H = 1024, 1024
RNG = random.Random(20261202)

# ---------------------------------------------------------------- canvas
buf = bytearray(W * H * 3)


def blend(x, y, r, g, b, a=1.0):
    if x < 0 or x >= W or y < 0 or y >= H:
        return
    i = (y * W + x) * 3
    if a >= 1.0:
        buf[i] = r
        buf[i + 1] = g
        buf[i + 2] = b
    else:
        buf[i] = int(buf[i] + (r - buf[i]) * a)
        buf[i + 1] = int(buf[i + 1] + (g - buf[i + 1]) * a)
        buf[i + 2] = int(buf[i + 2] + (b - buf[i + 2]) * a)


def vline(x, y0, y1, col, a=1.0):
    for y in range(max(0, y0), min(H, y1 + 1)):
        blend(x, y, *col, a)


def hline(x0, x1, y, col, a=1.0):
    for x in range(max(0, x0), min(W, x1 + 1)):
        blend(x, y, *col, a)


def disc(cx, cy, r, col, a=1.0, feather=0.0):
    """Filled circle, optionally with a soft feathered edge."""
    r0 = int(r + feather + 1)
    for y in range(int(cy - r0), int(cy + r0) + 1):
        for x in range(int(cx - r0), int(cx + r0) + 1):
            d = math.hypot(x - cx, y - cy)
            if d <= r:
                blend(x, y, *col, a)
            elif feather > 0 and d <= r + feather:
                blend(x, y, *col, a * (1.0 - (d - r) / feather) * 0.9)


def ellipse(cx, cy, rx, ry, col, a=1.0, feather=0.0, rot=0.0):
    """Filled ellipse, optionally rotated (degrees) and feathered."""
    th = math.radians(rot)
    ct, st = math.cos(th), math.sin(th)
    ext = int(max(rx, ry) + feather + 2)
    for y in range(int(cy - ext), int(cy + ext) + 1):
        for x in range(int(cx - ext), int(cx + ext) + 1):
            dx, dy = x - cx, y - cy
            lx = dx * ct + dy * st
            ly = -dx * st + dy * ct
            d = (lx / rx) ** 2 + (ly / ry) ** 2
            if d <= 1.0:
                blend(x, y, *col, a)
            elif feather > 0 and d <= (1.0 + feather / min(rx, ry)) ** 2:
                blend(x, y, *col, a * max(0.0, 1.0 - (math.sqrt(d) - 1.0)
                                          * min(rx, ry) / feather) * 0.85)


def poly(points, col, a=1.0):
    """Scanline-filled polygon."""
    ys = [p[1] for p in points]
    for y in range(max(0, int(min(ys))), min(H, int(max(ys)) + 1)):
        xs = []
        n = len(points)
        for i in range(n):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            hline(int(xs[i]), int(xs[i + 1]), y, col, a)


def thick_line(x0, y0, x1, y1, wdt, col, a=1.0):
    steps = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
    for i in range(steps + 1):
        t = i / steps
        x = x0 + (x1 - x0) * t
        y = y0 + (y1 - y0) * t
        disc(x, y, wdt / 2.0, col, a)


def curve(points, wdt, col, a=1.0):
    """Smooth polyline through points (Catmull-Rom)."""
    pts = [points[0]] + points + [points[-1]]
    for i in range(len(pts) - 3):
        p0, p1, p2, p3 = pts[i], pts[i + 1], pts[i + 2], pts[i + 3]
        prev = None
        for j in range(21):
            t = j / 20.0
            x = 0.5 * ((2 * p1[0]) + (-p0[0] + p2[0]) * t
                       + (2 * p0[0] - 5 * p1[0] + 4 * p2[0] - p3[0]) * t * t
                       + (-p0[0] + 3 * p1[0] - 3 * p2[0] + p3[0]) * t * t * t)
            y = 0.5 * ((2 * p1[1]) + (-p0[1] + p2[1]) * t
                       + (2 * p0[1] - 5 * p1[1] + 4 * p2[1] - p3[1]) * t * t
                       + (-p0[1] + 3 * p1[1] - 3 * p2[1] + p3[1]) * t * t * t)
            if prev is not None:
                thick_line(prev[0], prev[1], x, y, wdt, col, a)
            prev = (x, y)


# ---------------------------------------------------------------- palette
CREAM_TOP = (250, 232, 196)
CREAM_BOT = (243, 205, 158)
SUNBEAM = (255, 244, 205)
FUR = (232, 163, 92)
FUR_LIGHT = (246, 198, 138)
FUR_DARK = (198, 124, 58)
FUR_DEEP = (172, 100, 44)
CREAM_FUR = (250, 222, 178)
BASKET = (176, 124, 66)
BASKET_DARK = (140, 94, 44)
BASKET_LIGHT = (205, 156, 96)
PINK = (240, 150, 150)
PINK_DARK = (214, 110, 120)
EYE_AMBER = (216, 138, 43)
EYE_DARK = (43, 26, 16)
WHITE = (255, 255, 255)
SHADOW = (120, 70, 30)

# ---------------------------------------------------------------- background
for y in range(H):
    t = y / (H - 1)
    r = int(CREAM_TOP[0] + (CREAM_BOT[0] - CREAM_TOP[0]) * t)
    g = int(CREAM_TOP[1] + (CREAM_BOT[1] - CREAM_TOP[1]) * t)
    b = int(CREAM_TOP[2] + (CREAM_BOT[2] - CREAM_TOP[2]) * t)
    hline(0, W - 1, y, (r, g, b))

# soft sunbeams from the top-left
poly([(60, 0), (330, 0), (700, 1024), (380, 1024)], SUNBEAM, 0.08)
poly([(420, 0), (560, 0), (1024, 1024), (880, 1024)], SUNBEAM, 0.05)

# warm glow behind the kitten
for r in range(430, 0, -6):
    a = 0.05 * (1.0 - r / 430.0) + 0.02
    disc(512, 520, r, (255, 236, 190), a)

# soft floor shadow under the basket
ellipse(512, 950, 360, 46, SHADOW, 0.20, feather=30)

# ---------------------------------------------------------------- basket
# back rim (behind kitten)
ellipse(512, 800, 340, 150, BASKET_DARK, 1.0, feather=4)
ellipse(512, 788, 340, 150, BASKET, 1.0, feather=4)
ellipse(512, 788, 300, 122, (120, 78, 36), 1.0, feather=4)
# weave bands on the back rim
for k in range(12):
    ang = math.pi * (0.08 + 0.84 * k / 11)
    x = 512 + 315 * math.cos(ang)
    y = 788 - 135 * math.sin(ang)
    disc(x, y, 9, BASKET_LIGHT, 0.55)

# ---------------------------------------------------------------- tail (curls out right, behind body)
curve([(700, 830), (800, 830), (860, 760), (840, 690), (770, 670)],
      46, FUR_DARK, 1.0)
curve([(700, 830), (800, 830), (860, 760), (840, 690), (770, 670)],
      34, FUR, 1.0)
for t in (0.15, 0.4, 0.65, 0.9):
    # darker tail rings
    x = 700 + 160 * t
    y = 830 - 150 * math.sin(t * math.pi * 0.9)
    disc(x, y, 20, FUR_DEEP, 0.35)

# ---------------------------------------------------------------- body
ellipse(512, 700, 215, 235, FUR_DARK, 1.0, feather=5)
ellipse(512, 700, 200, 220, FUR, 1.0, feather=5)
# cream chest / belly
ellipse(512, 760, 130, 150, CREAM_FUR, 1.0, feather=10)
ellipse(512, 700, 90, 120, FUR_LIGHT, 0.55, feather=12)

# ---------------------------------------------------------------- ears (behind head)
poly([(360, 330), (330, 150), (470, 250)], FUR_DARK, 1.0)
poly([(664, 330), (694, 150), (554, 250)], FUR_DARK, 1.0)
poly([(368, 318), (348, 180), (452, 256)], FUR, 1.0)
poly([(656, 318), (676, 180), (572, 256)], FUR, 1.0)
poly([(378, 300), (362, 205), (436, 258)], PINK, 0.9)
poly([(646, 300), (662, 205), (588, 258)], PINK, 0.9)

# ---------------------------------------------------------------- head
disc(512, 440, 195, FUR_DARK, 1.0, feather=5)
disc(512, 440, 182, FUR, 1.0, feather=5)
# forehead stripes
for dx, wdt in ((-70, 16), (-25, 18), (25, 18), (70, 16)):
    poly([(512 + dx - wdt // 2, 285), (512 + dx + wdt // 2, 285),
          (512 + dx + wdt // 3, 350), (512 + dx - wdt // 3, 350)],
         FUR_DEEP, 0.45)
# cheeks: lighter muzzle area
ellipse(512, 520, 120, 78, CREAM_FUR, 1.0, feather=12)
ellipse(512, 545, 88, 52, (252, 232, 196), 1.0, feather=10)

# ---------------------------------------------------------------- eyes (big, glossy, amber)
def eye(cx, cy):
    ellipse(cx, cy, 46, 56, (255, 255, 255), 1.0, feather=4)
    ellipse(cx, cy + 2, 40, 50, EYE_AMBER, 1.0, feather=3)
    # radial shading in the iris
    for r in range(38, 0, -4):
        shade = 0.25 * (1.0 - r / 38.0)
        disc(cx, cy + 2, r, (120, 70, 10), shade)
    disc(cx, cy + 2, 22, EYE_DARK, 1.0, feather=2)
    disc(cx - 12, cy - 16, 13, WHITE, 0.95, feather=3)
    disc(cx + 10, cy + 12, 6, WHITE, 0.55, feather=2)
    # upper lid line
    curve([(cx - 46, cy - 18), (cx - 20, cy - 48), (cx + 20, cy - 48),
           (cx + 46, cy - 18)], 7, FUR_DEEP, 0.85)


eye(438, 428)
eye(586, 428)

# ---------------------------------------------------------------- nose + mouth
poly([(496, 498), (528, 498), (512, 522)], PINK_DARK, 1.0)
poly([(500, 500), (524, 500), (512, 518)], PINK, 1.0)
disc(512, 522, 5, PINK_DARK, 0.9)
curve([(512, 522), (492, 540), (474, 536)], 5, (120, 70, 40), 0.8)
curve([(512, 522), (532, 540), (550, 536)], 5, (120, 70, 40), 0.8)
# tiny tongue hint
ellipse(512, 552, 14, 10, (232, 120, 130), 0.85, feather=3)

# ---------------------------------------------------------------- whiskers
for (x0, y0, x1, y1) in [
        (400, 505, 280, 480), (400, 525, 278, 525), (402, 545, 292, 568),
        (624, 505, 744, 480), (624, 525, 746, 525), (622, 545, 732, 568)]:
    thick_line(x0, y0, x1, y1, 3, (255, 250, 235), 0.85)

# ---------------------------------------------------------------- fur strokes (layered, deterministic)
def fur_strokes(cx, cy, rx, ry, n, col_light, col_dark, alpha=0.22,
                max_len=14):
    for _ in range(n):
        ang = RNG.uniform(0, 2 * math.pi)
        rr = RNG.uniform(0.55, 1.0)
        x = cx + rx * rr * math.cos(ang)
        y = cy + ry * rr * math.sin(ang)
        ln = RNG.uniform(6, max_len)
        a2 = ang + math.pi / 2 + RNG.uniform(-0.4, 0.4)
        col = col_light if RNG.random() < 0.6 else col_dark
        thick_line(x, y, x + ln * math.cos(a2), y + ln * math.sin(a2),
                   2.5, col, alpha)


fur_strokes(512, 440, 175, 175, 320, FUR_LIGHT, FUR_DARK)
fur_strokes(512, 700, 195, 215, 350, FUR_LIGHT, FUR_DARK)
fur_strokes(512, 700, 120, 140, 200, CREAM_FUR, FUR_LIGHT)

# ---------------------------------------------------------------- front paws over the basket rim
ellipse(430, 800, 62, 48, FUR_DARK, 1.0, feather=4)
ellipse(430, 800, 55, 42, FUR, 1.0, feather=4)
ellipse(594, 800, 62, 48, FUR_DARK, 1.0, feather=4)
ellipse(594, 800, 55, 42, FUR, 1.0, feather=4)
for px in (430, 594):
    for dx in (-22, 0, 22):
        disc(px + dx, 812, 10, CREAM_FUR, 0.9, feather=2)

# basket front wall + weave
ellipse(512, 830, 340, 150, BASKET, 1.0, feather=4)
ellipse(512, 822, 340, 138, BASKET_LIGHT, 0.35, feather=6)
for row_y, rx in ((790, 330), (840, 335), (890, 315)):
    for k in range(16):
        x = 512 + (k - 7.5) * (rx * 2 / 15.0) * 0.94
        y = row_y + 8 * math.sin(k * 1.3)
        if ((x - 512) / 340) ** 2 + ((y - 830) / 150) ** 2 <= 0.98:
            disc(x, y, 7, BASKET_DARK, 0.5)
for k in range(15):
    x = 512 + (k - 7) * 44
    # clip the vertical weave to the basket's bottom curve
    q = 1.0 - ((x - 512) / 340) ** 2
    y_bot = 830 + 150 * math.sqrt(max(0.0, q)) - 6 if q > 0 else 810
    if y_bot > 812:
        thick_line(x, 812, x, int(y_bot), 5, BASKET_DARK, 0.4)
ellipse(512, 800, 340, 42, BASKET_DARK, 1.0, feather=4)
ellipse(512, 796, 340, 38, BASKET_LIGHT, 1.0, feather=4)
ellipse(512, 796, 300, 26, (110, 70, 32), 1.0, feather=4)

# paws redrawn on top of the rim edge so they rest on it
ellipse(430, 792, 55, 40, FUR, 1.0, feather=4)
ellipse(594, 792, 55, 40, FUR, 1.0, feather=4)
for px in (430, 594):
    for dx in (-22, 0, 22):
        disc(px + dx, 804, 9, CREAM_FUR, 0.9, feather=2)

# ---------------------------------------------------------------- butterfly (the fresh twist)
bx, by = 770, 250
curve([(bx, by - 18), (bx, by + 22)], 5, (90, 60, 40), 1.0)
ellipse(bx - 26, by - 10, 30, 20, (255, 170, 60), 0.95, feather=3, rot=-30)
ellipse(bx + 26, by - 10, 30, 20, (255, 170, 60), 0.95, feather=3, rot=30)
ellipse(bx - 22, by + 14, 20, 13, (255, 205, 110), 0.95, feather=3, rot=-20)
ellipse(bx + 22, by + 14, 20, 13, (255, 205, 110), 0.95, feather=3, rot=20)
disc(bx - 26, by - 10, 7, (255, 255, 255), 0.7, feather=2)
disc(bx + 26, by - 10, 7, (255, 255, 255), 0.7, feather=2)
# dotted flight path from butterfly toward the kitten
for i in range(7):
    t = i / 6.0
    x = 770 - 130 * t
    y = 250 + 60 * t + 18 * math.sin(t * math.pi * 2)
    disc(x, y, 4, (255, 255, 255), 0.55, feather=2)

# ---------------------------------------------------------------- vignette
for r in range(60):
    a = 0.10 * (r / 60.0) ** 2
    # darken a frame band
    for x in range(W):
        blend(x, r, 120, 70, 30, a * 0.4)
        blend(x, H - 1 - r, 120, 70, 30, a * 0.4)
    for y in range(H):
        blend(r, y, 120, 70, 30, a * 0.4)
        blend(W - 1 - r, y, 120, 70, 30, a * 0.4)


# ---------------------------------------------------------------- PNG encode
def chunk(typ, data):
    c = struct.pack(">I", len(data)) + typ + data
    c += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
    return c


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        raw += buf[y * W * 3:(y + 1) * W * 3]
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 6))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


if __name__ == "__main__":
    out_dir = os.environ.get("OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    size = write_png(os.path.join(out_dir, "entry.png"))
    print(f"wrote {os.path.join(out_dir, 'entry.png')} ({size} bytes)")
