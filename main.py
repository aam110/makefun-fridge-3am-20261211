#!/usr/bin/env python3
"""The Yogurt Funeral (He's Still Waving) - one 1024x1024 PNG, stdlib only.

Inside a fridge at 3 a.m., the expired yogurt lies in an open takeout-box
coffin while the milk carton preaches, the pickle and eggs mourn, and the
cake in the back quietly eats itself. The yogurt, lid half-lifted, waves.

Everything is drawn with a small scanline rasteriser (gradients, alpha
glows, thick strokes) and encoded with a hand-rolled PNG writer.
No network, no randomness, no clock: two runs are byte-identical.
"""
import math
import os
import struct
import zlib

W = H = 1024
buf = bytearray(W * H * 3)


def clamp(v):
    return 0 if v < 0 else 255 if v > 255 else int(v)


def mix(a, b, t):
    return tuple(clamp(a[i] + (b[i] - a[i]) * t) for i in range(3))


def shade(c, f):
    return tuple(clamp(v * f) for v in c)


def put(x, y, c):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i:i + 3] = bytes(c)


def blend(x, y, c, a):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        buf[i] = clamp(buf[i] * (1 - a) + c[0] * a)
        buf[i + 1] = clamp(buf[i + 1] * (1 - a) + c[1] * a)
        buf[i + 2] = clamp(buf[i + 2] * (1 - a) + c[2] * a)


def hline(x0, x1, y, c):
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0)); x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    buf[i:i + (x1 - x0 + 1) * 3] = bytes(c) * (x1 - x0 + 1)


def rect(x0, y0, x1, y1, c):
    for y in range(int(y0), int(y1) + 1):
        hline(x0, x1, y, c)


def vgrad(x0, y0, x1, y1, top, bot):
    n = max(1, int(y1) - int(y0))
    for y in range(int(y0), int(y1) + 1):
        hline(x0, x1, y, mix(top, bot, (y - y0) / n))


def ellipse(cx, cy, rx, ry, c):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        hline(cx - dx, cx + dx, y, c)


def ellipse_grad(cx, cy, rx, ry, left, right, top_light=0.0):
    """Ellipse with a left->right gradient plus optional top lightening."""
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        x0, x1 = int(cx - dx), int(cx + dx)
        span = max(1, x1 - x0)
        lift = top_light * max(0.0, -t)
        for x in range(x0, x1 + 1):
            c = mix(left, right, (x - x0) / span)
            if lift:
                c = mix(c, (255, 255, 255), lift)
            put(x, y, c)


def ellipse_alpha(cx, cy, rx, ry, c, a):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        for x in range(int(cx - dx), int(cx + dx) + 1):
            blend(x, y, c, a)


def poly(points, c):
    ys = [p[1] for p in points]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        n = len(points)
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            hline(nodes[i], nodes[i + 1], y, c)


def poly_grad(points, left, right):
    xs = [p[0] for p in points]
    x_lo, x_hi = min(xs), max(xs)
    ys = [p[1] for p in points]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        n = len(points)
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            for x in range(int(nodes[i]), int(nodes[i + 1]) + 1):
                put(x, y, mix(left, right, (x - x_lo) / max(1, x_hi - x_lo)))


def poly_alpha(points, c, a):
    ys = [p[1] for p in points]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        n = len(points)
        for i in range(n):
            x0, y0 = points[i]
            x1, y1 = points[(i + 1) % n]
            if (y0 <= y < y1) or (y1 <= y < y0):
                nodes.append(x0 + (y - y0) * (x1 - x0) / (y1 - y0))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            for x in range(int(nodes[i]), int(nodes[i + 1]) + 1):
                blend(x, y, c, a)


def scaled(points, cx, cy, f):
    return [(cx + (x - cx) * f, cy + (y - cy) * f) for x, y in points]


def stroke(points, width, c):
    r = width / 2.0
    for i in range(len(points) - 1):
        x0, y0 = points[i]
        x1, y1 = points[i + 1]
        steps = max(1, int(math.hypot(x1 - x0, y1 - y0)))
        for s in range(steps + 1):
            ellipse(x0 + (x1 - x0) * s / steps, y0 + (y1 - y0) * s / steps, r, r, c)


def arc(cx, cy, rx, ry, a0, a1, width, c):
    pts = []
    steps = 40
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
    stroke(pts, width, c)


def rrect(x0, y0, x1, y1, r, c):
    rect(x0 + r, y0, x1 - r, y1, c)
    rect(x0, y0 + r, x1, y1 - r, c)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r), (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse(cx, cy, r, r, c)


# 5x7 bitmap font for the one small label that carries the punchline.
FONT = {
    "E": ["11111", "10000", "11110", "10000", "10000", "10000", "11111"],
    "X": ["10001", "01010", "00100", "00100", "00100", "01010", "10001"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    " ": ["00000"] * 7,
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
}


def text(s, x, y, scale, c):
    cx = x
    for ch in s:
        glyph = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    rect(cx + gx * scale, y + gy * scale,
                         cx + (gx + 1) * scale - 1, y + (gy + 1) * scale - 1, c)
        cx += 6 * scale


def eye(cx, cy, r, look_x=0, look_y=0, closed=False, sad=False):
    if closed:
        arc(cx, cy, r, r * 0.7, math.radians(15), math.radians(165), max(3, r // 3), INK)
        return
    ellipse(cx, cy, r, r * 1.15, (250, 252, 255))
    ellipse(cx + look_x, cy + look_y, r * 0.52, r * 0.6, INK)
    ellipse(cx + look_x - r * 0.18, cy + look_y - r * 0.22, r * 0.16, r * 0.16, (255, 255, 255))
    if sad:
        stroke([(cx - r, cy - r * 1.5), (cx + r * 0.7, cy - r * 1.05)], max(3, r // 3), INK)


def tear(cx, cy, s=1.0):
    ellipse(cx, cy, 7 * s, 10 * s, (130, 200, 255))
    poly([(cx - 6 * s, cy - 4 * s), (cx + 6 * s, cy - 4 * s), (cx, cy - 20 * s)], (130, 200, 255))
    ellipse(cx - 2 * s, cy + 2 * s, 2.5 * s, 4 * s, (220, 245, 255))


INK = (24, 26, 48)


def fridge():
    # Night-blue interior, brighter near the bulb at top centre.
    vgrad(0, 0, W - 1, H - 1, (38, 58, 105), (10, 16, 40))
    # Back wall panel + side walls in perspective.
    poly([(70, 60), (954, 60), (954, 964), (70, 964)], (44, 66, 118))
    poly([(0, 0), (70, 60), (70, 964), (0, 1024)], (26, 40, 78))
    poly([(1024, 0), (954, 60), (954, 964), (1024, 1024)], (22, 34, 70))
    poly([(0, 0), (1024, 0), (954, 60), (70, 60)], (30, 46, 88))
    # Frost / condensation specks (deterministic hash placement).
    for i in range(420):
        x = 80 + int((math.sin(i * 12.9898) * 43758.5453 % 1) * 864)
        y = 70 + int((math.sin(i * 78.233) * 12543.123 % 1) * 880)
        r = 1 + (i % 3)
        ellipse_alpha(x, y, r, r, (200, 225, 255), 0.20)
    # Cold light cone from the bulb.
    poly_alpha([(452, 96), (572, 96), (880, 760), (144, 760)], (190, 220, 255), 0.13)
    poly_alpha([(478, 96), (546, 96), (760, 720), (264, 720)], (210, 235, 255), 0.13)
    # Bulb housing + glowing bulb.
    rrect(452, 34, 572, 84, 14, (16, 22, 48))
    ellipse_alpha(512, 104, 92, 52, (255, 244, 190), 0.22)
    ellipse_alpha(512, 100, 54, 36, (255, 250, 215), 0.45)
    ellipse(512, 98, 34, 26, (255, 252, 230))
    ellipse(500, 88, 12, 8, (255, 255, 255))
    # Wall clock stuck at 3:00.
    ellipse(150, 150, 52, 52, (14, 20, 44))
    ellipse(150, 150, 45, 45, (232, 238, 250))
    for k in range(12):
        a = k * math.pi / 6
        stroke([(150 + 36 * math.cos(a), 150 + 36 * math.sin(a)),
                (150 + 42 * math.cos(a), 150 + 42 * math.sin(a))], 3, INK)
    stroke([(150, 150), (150, 116)], 6, INK)          # minute hand up
    stroke([(150, 150), (180, 150)], 7, (200, 40, 60))  # hour hand at 3
    ellipse(150, 150, 6, 6, INK)


def shelf(y, x0=70, x1=954):
    # Glass shelf: lit top edge, translucent body, long shadow below.
    poly_alpha([(x0, y + 14), (x1, y + 14), (x1 - 26, y + 74), (x0 + 26, y + 74)],
               (6, 10, 28), 0.45)
    rect(x0, y, x1, y + 13, (120, 160, 205))
    rect(x0, y, x1, y + 4, (215, 238, 255))
    rect(x0, y + 9, x1, y + 13, (70, 100, 150))


def shadow(cx, cy, rx, ry=16):
    ellipse_alpha(cx, cy, rx, ry, (4, 8, 24), 0.5)


def jar(cx, base, w, h, body, lid, sad=True):
    shadow(cx, base + 6, w * 0.55)
    rrect(cx - w // 2, base - h, cx + w // 2, base, 16, shade(body, 0.55))
    rrect(cx - w // 2 + 5, base - h + 5, cx + w // 2 - 5, base - 5, 13, body)
    ellipse_alpha(cx - w * 0.22, base - h * 0.55, w * 0.13, h * 0.32, (255, 255, 255), 0.35)
    rrect(cx - w // 2 - 3, base - h - 22, cx + w // 2 + 3, base - h + 4, 8, lid)
    eye(cx - w * 0.18, base - h * 0.52, 9, sad=sad)
    eye(cx + w * 0.18, base - h * 0.52, 9, sad=sad)
    arc(cx, base - h * 0.30, 13, 9, math.radians(200), math.radians(340), 4, INK)


def bottle(cx, base, w, h, body, cap):
    shadow(cx, base + 6, w * 0.55)
    pts = [(cx - w / 2, base), (cx - w / 2, base - h * 0.62),
           (cx - w * 0.18, base - h * 0.88), (cx - w * 0.18, base - h),
           (cx + w * 0.18, base - h), (cx + w * 0.18, base - h * 0.88),
           (cx + w / 2, base - h * 0.62), (cx + w / 2, base)]
    poly(scaled(pts, cx, base - h / 2, 1.05), shade(body, 0.5))
    poly_grad(pts, shade(body, 0.75), mix(body, (255, 255, 255), 0.25))
    rrect(cx - w * 0.2, base - h - 18, cx + w * 0.2, base - h + 4, 5, cap)
    ellipse_alpha(cx - w * 0.24, base - h * 0.42, w * 0.1, h * 0.26, (255, 255, 255), 0.4)
    eye(cx - 13, base - h * 0.45, 8, sad=True)
    eye(cx + 13, base - h * 0.45, 8, sad=True)
    arc(cx, base - h * 0.28, 11, 8, math.radians(200), math.radians(340), 4, INK)


def egg(cx, base, r, crying=False, bow=0):
    shadow(cx, base + 5, r * 0.9, 10)
    cy = base - r * 1.18 + bow
    ellipse(cx, cy, r + 4, r * 1.22 + 4, (120, 105, 90))
    ellipse_grad(cx, cy, r, r * 1.22, (238, 222, 198), (255, 250, 238), 0.25)
    if crying:
        eye(cx - r * 0.34, cy - r * 0.1, r * 0.24, closed=True)
        eye(cx + r * 0.34, cy - r * 0.1, r * 0.24, closed=True)
        tear(cx - r * 0.55, cy + r * 0.35, 0.9)
        tear(cx + r * 0.55, cy + r * 0.45, 0.75)
    else:
        eye(cx - r * 0.34, cy - r * 0.12, r * 0.22, sad=True)
        eye(cx + r * 0.34, cy - r * 0.12, r * 0.22, sad=True)
    arc(cx, cy + r * 0.42, r * 0.3, r * 0.2, math.radians(205), math.radians(335), 4, INK)
    ellipse_alpha(cx - r * 0.55, cy + r * 0.25, r * 0.2, r * 0.13, (255, 150, 150), 0.5)
    ellipse_alpha(cx + r * 0.55, cy + r * 0.25, r * 0.2, r * 0.13, (255, 150, 150), 0.5)


def candle(cx, base, h=86):
    ellipse_alpha(cx, base - h - 26, 58, 58, (255, 180, 80), 0.28)
    shadow(cx, base + 5, 34, 9)
    rrect(cx - 17, base - h, cx + 17, base, 7, (120, 110, 100))
    rrect(cx - 13, base - h + 4, cx + 13, base - 3, 6, (248, 240, 220))
    ellipse(cx, base - h - 20, 11, 22, (255, 150, 40))
    ellipse(cx, base - h - 14, 6, 13, (255, 220, 120))
    ellipse(cx, base - h - 6, 3, 6, (255, 252, 230))


def flower(cx, cy, petal, s=1.0):
    for k in range(6):
        a = k * math.pi / 3
        ellipse(cx + 13 * s * math.cos(a), cy + 13 * s * math.sin(a),
                11 * s, 11 * s, petal)
    ellipse(cx, cy, 8 * s, 8 * s, (255, 214, 90))


def cake(cx, base):
    """Back-shelf cake quietly eating itself: slice gone, fork to own mouth."""
    ellipse_alpha(cx, base - 90, 150, 120, (255, 170, 90), 0.20)  # warm glow
    shadow(cx, base + 8, 118, 14)
    # Plate + body with a wedge already missing on the left.
    ellipse(cx, base, 122, 20, (190, 205, 230))
    ellipse(cx, base - 4, 112, 16, (235, 242, 252))
    body = [(cx - 96, base - 8), (cx - 96, base - 96), (cx - 30, base - 128),
            (cx + 96, base - 128), (cx + 96, base - 8)]
    poly(scaled(body, cx, base - 66, 1.04), (110, 62, 40))
    poly_grad(body, (214, 140, 92), (246, 184, 128))
    # Exposed crumb where the slice was taken.
    poly([(cx - 96, base - 96), (cx - 30, base - 128), (cx - 30, base - 8),
          (cx - 96, base - 8)], (250, 222, 170))
    for i in range(14):
        x = cx - 88 + (i * 37) % 52
        y = base - 96 + (i * 23) % 78
        ellipse(x, y, 3, 3, (214, 170, 110))
    # Icing cap with drips + cherries.
    rrect(cx - 100, base - 152, cx + 100, base - 118, 16, (255, 240, 246))
    for dx in (-78, -38, 6, 48, 84):
        ellipse(cx + dx, base - 112, 13, 20, (255, 240, 246))
    for dx in (-58, 2, 62):
        ellipse(cx + dx, base - 156, 15, 15, (196, 30, 58))
        ellipse(cx + dx - 5, base - 162, 5, 5, (255, 170, 180))
    # Guilty sideways eyes, mouth full.
    eye(cx + 26, base - 84, 13, look_x=-6)
    eye(cx + 64, base - 84, 13, look_x=-6)
    ellipse(cx + 45, base - 48, 17, 12, (90, 40, 30))
    ellipse(cx + 45, base - 52, 13, 8, (250, 222, 170))  # mouthful of itself
    ellipse_alpha(cx + 8, base - 60, 13, 8, (255, 140, 140), 0.55)
    ellipse_alpha(cx + 84, base - 60, 13, 8, (255, 140, 140), 0.55)
    # Arm + fork carrying a big bite of itself to its own mouth.
    stroke([(cx + 96, base - 70), (cx + 142, base - 104), (cx + 108, base - 72)], 16, (214, 140, 92))
    stroke([(cx + 108, base - 72), (cx + 66, base - 56)], 7, (210, 220, 235))
    for t in (-8, 0, 8):
        stroke([(cx + 66, base - 56), (cx + 50, base - 60 + t)], 4, (210, 220, 235))
    bite = [(cx + 70, base - 96), (cx + 104, base - 80), (cx + 72, base - 58)]
    poly(scaled(bite, cx + 82, base - 78, 1.12), (150, 92, 52))
    poly(bite, (250, 222, 170))
    ellipse(cx + 80, base - 84, 11, 9, (255, 240, 246))
    ellipse(cx + 88, base - 74, 5, 5, (196, 30, 58))
    for dx, dy in ((30, -26), (44, -14), (18, -10)):  # crumb trail
        ellipse(cx + dx, base + dy, 4, 4, (250, 222, 170))


def milk_priest(cx, base):
    """Milk carton preaching: gable top, raised arms, little book."""
    shadow(cx, base + 8, 86, 15)
    body = [(cx - 68, base), (cx - 68, base - 238), (cx, base - 308),
            (cx + 68, base - 238), (cx + 68, base)]
    poly(scaled(body, cx, base - 150, 1.045), (70, 90, 140))
    poly_grad(body, (196, 220, 248), (248, 252, 255))
    # Gable fold + blue band + cross-like label stripe.
    poly([(cx - 68, base - 238), (cx, base - 308), (cx + 68, base - 238)], (150, 190, 235))
    stroke([(cx, base - 308), (cx, base - 238)], 5, (110, 150, 205))
    rect(cx - 68, base - 118, cx + 68, base - 66, (52, 110, 200))
    rect(cx - 68, base - 118, cx + 68, base - 108, (140, 190, 245))
    ellipse(cx, base - 92, 17, 17, (255, 255, 255))
    stroke([(cx, base - 104), (cx, base - 80)], 6, (52, 110, 200))
    stroke([(cx - 10, base - 96), (cx + 10, base - 96)], 6, (52, 110, 200))
    # Solemn closed eyes, open preaching mouth.
    eye(cx - 30, base - 196, 15, closed=True)
    eye(cx + 30, base - 196, 15, closed=True)
    stroke([(cx - 46, base - 228), (cx - 16, base - 218)], 6, INK)
    stroke([(cx + 46, base - 228), (cx + 16, base - 218)], 6, INK)
    ellipse(cx, base - 152, 15, 20, (90, 40, 50))
    ellipse(cx, base - 142, 9, 8, (220, 120, 130))
    ellipse_alpha(cx - 48, base - 166, 13, 8, (255, 150, 150), 0.5)
    ellipse_alpha(cx + 48, base - 166, 13, 8, (255, 150, 150), 0.5)
    # Raised arms; left hand holds the little book (kept inside the frame).
    stroke([(cx - 66, base - 150), (cx - 104, base - 222)], 17, (196, 220, 248))
    stroke([(cx + 66, base - 150), (cx + 112, base - 230)], 17, (220, 235, 252))
    ellipse(cx - 106, base - 226, 14, 14, (248, 252, 255))
    ellipse(cx + 114, base - 234, 14, 14, (248, 252, 255))
    book = [(cx - 140, base - 272), (cx - 98, base - 256), (cx - 98, base - 210),
            (cx - 140, base - 226)]
    poly(scaled(book, cx - 119, base - 241, 1.1), (90, 40, 60))
    poly(book, (150, 52, 78))
    poly([(cx - 133, base - 263), (cx - 105, base - 252), (cx - 105, base - 218),
          (cx - 133, base - 229)], (252, 246, 228))
    stroke([(cx - 119, base - 250), (cx - 119, base - 232)], 5, (180, 60, 80))
    stroke([(cx - 127, base - 244), (cx - 111, base - 244)], 5, (180, 60, 80))


def pickle_mourner(cx, base):
    """Tall pickle, head bowed, dabbing tears with a tissue, holding a flower."""
    shadow(cx, base + 8, 62, 13)
    # Body leaning toward the coffin (top shifted left = bowed).
    body = [(cx - 44, base), (cx - 58, base - 150), (cx - 66, base - 258),
            (cx - 34, base - 300), (cx + 22, base - 292), (cx + 46, base - 200),
            (cx + 44, base)]
    poly(scaled(body, cx - 6, base - 150, 1.05), (24, 80, 40))
    poly_grad(body, (52, 140, 66), (128, 196, 104))
    for i in range(16):  # pickle bumps
        x = cx - 38 + (i * 29) % 72
        y = base - 40 - (i * 47) % 230
        ellipse_alpha(x, y, 6, 9, (190, 230, 160), 0.55)
    ellipse_alpha(cx - 34, base - 170, 12, 110, (255, 255, 255), 0.22)
    # Bowed face low on the body, eyes shut, tears falling.
    eye(cx - 34, base - 238, 13, closed=True)
    eye(cx + 6, base - 244, 13, closed=True)
    arc(cx - 14, base - 196, 15, 10, math.radians(200), math.radians(340), 5, INK)
    tear(cx - 52, base - 206, 1.1)
    tear(cx + 24, base - 212, 0.9)
    ellipse_alpha(cx - 44, base - 216, 12, 8, (255, 150, 150), 0.45)
    # Arm up with tissue dabbing the right eye; other arm holds a flower.
    stroke([(cx + 42, base - 150), (cx + 66, base - 216)], 16, (96, 184, 96))
    poly([(cx + 38, base - 262), (cx + 82, base - 250), (cx + 72, base - 204),
          (cx + 34, base - 216)], (250, 252, 255))
    poly([(cx + 52, base - 254), (cx + 66, base - 228), (cx + 46, base - 216)], (214, 228, 245))
    stroke([(cx - 52, base - 140), (cx - 86, base - 92)], 16, (76, 168, 84))
    stroke([(cx - 86, base - 92), (cx - 94, base - 150)], 6, (40, 120, 60))
    flower(cx - 96, base - 164, (255, 150, 190), 1.1)


def coffin_and_yogurt(cx, base):
    """Hero: open takeout box as coffin, yogurt inside still waving."""
    shadow(cx, base + 14, 320, 26)
    ellipse_alpha(cx, base + 16, 300, 30, (190, 220, 255), 0.16)  # floor sheen
    # Open lid flaps standing up behind / beside the box.
    left_flap = [(cx - 268, base - 168), (cx - 348, base - 330),
                 (cx - 238, base - 356), (cx - 196, base - 196)]
    right_flap = [(cx + 268, base - 168), (cx + 348, base - 330),
                  (cx + 238, base - 356), (cx + 196, base - 196)]
    for flap in (left_flap, right_flap):
        poly(scaled(flap, cx, base - 240, 1.03), (96, 62, 44))
        poly_grad(flap, (232, 205, 168), (252, 236, 205))
    # Back inner wall of the box (dark interior behind the yogurt).
    back = [(cx - 268, base - 168), (cx + 268, base - 168),
            (cx + 226, base - 262), (cx - 226, base - 262)]
    poly(back, (88, 58, 44))
    poly([(cx - 240, base - 176), (cx + 240, base - 176),
          (cx + 208, base - 248), (cx - 208, base - 248)], (120, 84, 58))
    # Satin pillow inside.
    ellipse_grad(cx - 60, base - 196, 190, 52, (168, 120, 190), (226, 196, 244), 0.2)
    ellipse_alpha(cx - 120, base - 214, 90, 20, (255, 255, 255), 0.35)

    # --- The yogurt, lying in the coffin, very much not dead. ---
    yx, yy = cx - 58, base - 238  # cup centre
    # Waving arm first (behind cup rim, hand high with motion arcs).
    stroke([(yx + 96, yy - 6), (yx + 168, yy - 92), (yx + 196, yy - 168)], 26, (240, 190, 205))
    ellipse(yx + 200, yy - 182, 27, 27, (252, 220, 228))
    for dx, dy in ((-20, -26), (0, -34), (20, -26)):
        stroke([(yx + 200, yy - 196), (yx + 200 + dx, yy - 196 + dy)], 13, (252, 220, 228))
    arc(yx + 202, yy - 186, 58, 58, math.radians(-70), math.radians(30), 7, (255, 236, 160))
    arc(yx + 202, yy - 186, 84, 84, math.radians(-62), math.radians(22), 6, (255, 236, 160))
    # Cup body: tapered, strawberry-pink, tilted by the pillow.
    cup = [(yx - 128, yy - 84), (yx + 128, yy - 84), (yx + 96, yy + 118), (yx - 96, yy + 118)]
    poly(scaled(cup, yx, yy + 16, 1.035), (140, 60, 92))
    poly_grad(cup, (244, 150, 182), (255, 205, 222))
    # Label band + the punchline.
    band = [(yx - 118, yy + 6), (yx + 118, yy + 6), (yx + 106, yy + 74), (yx - 106, yy + 74)]
    poly(band, (255, 248, 240))
    text("EXP 3 A.M.", yx - 84, yy + 20, 3, (196, 40, 70))
    ellipse(yx, yy + 92, 26, 16, (230, 60, 90))       # strawberry on the label
    ellipse(yx - 8, yy + 86, 6, 6, (255, 180, 190))
    poly([(yx - 12, yy + 78), (yx + 12, yy + 78), (yx, yy + 66)], (70, 160, 80))
    # Cheeky wide-awake face.
    eye(yx - 46, yy - 34, 21, look_x=5, look_y=-4)
    eye(yx + 46, yy - 34, 21, look_x=5, look_y=-4)
    arc(yx, yy + 2, 34, 22, math.radians(18), math.radians(162), 8, INK)  # big grin
    ellipse_alpha(yx - 84, yy - 4, 20, 12, (255, 110, 140), 0.65)
    ellipse_alpha(yx + 84, yy - 4, 20, 12, (255, 110, 140), 0.65)
    # Foil lid half-lifted, peeled back over the top-left rim.
    ellipse(yx, yy - 88, 132, 30, (150, 160, 185))
    ellipse(yx, yy - 92, 124, 25, (255, 244, 238))   # yogurt surface
    ellipse_alpha(yx - 40, yy - 96, 52, 12, (255, 255, 255), 0.7)
    lid = [(yx - 128, yy - 92), (yx - 196, yy - 196), (yx - 108, yy - 232),
           (yx - 18, yy - 120)]
    poly(scaled(lid, yx - 100, yy - 160, 1.04), (110, 118, 145))
    poly_grad(lid, (196, 206, 228), (240, 246, 255))
    stroke([(yx - 170, yy - 196), (yx - 60, yy - 140)], 5, (160, 172, 200))
    # Little resting arm draped over the coffin edge.
    stroke([(yx - 112, yy + 40), (yx - 186, yy + 96), (yx - 196, yy + 150)], 24, (240, 190, 205))
    ellipse(yx - 196, yy + 158, 22, 22, (252, 220, 228))

    # Front wall of the takeout box (covers cup bottom = lying inside).
    front = [(cx - 268, base - 168), (cx + 268, base - 168),
             (cx + 228, base), (cx - 228, base)]
    poly(scaled(front, cx, base - 84, 1.02), (96, 62, 44))
    poly_grad(front, (226, 196, 156), (250, 232, 198))
    # Fold lines + red stripe + resting hand overlapping the front edge.
    stroke([(cx - 268, base - 168), (cx - 228, base)], 5, (196, 162, 120))
    stroke([(cx + 268, base - 168), (cx + 228, base)], 5, (196, 162, 120))
    poly([(cx - 252, base - 64), (cx + 252, base - 64),
          (cx + 242, base - 30), (cx - 242, base - 30)], (196, 52, 66))
    # Plank seams, brass handles and a little name plaque on the coffin.
    for dx in (-170, -86, 86, 170):
        stroke([(cx + dx, base - 160), (cx + dx * 0.92, base - 70)], 4, (206, 172, 128))
    for dx in (-196, 196):
        arc(cx + dx, base - 118, 26, 17, math.radians(0), math.radians(180), 8, (196, 150, 60))
        ellipse(cx + dx - 26, base - 118, 7, 7, (226, 182, 92))
        ellipse(cx + dx + 26, base - 118, 7, 7, (226, 182, 92))
    rrect(cx - 58, base - 140, cx + 58, base - 104, 8, (150, 108, 48))
    rrect(cx - 52, base - 134, cx + 52, base - 110, 6, (226, 182, 92))
    stroke([(cx, base - 130), (cx, base - 114)], 5, (120, 84, 36))
    stroke([(cx - 8, base - 125), (cx + 8, base - 125)], 5, (120, 84, 36))
    ellipse(yx - 196, base - 158, 24, 20, (252, 220, 228))
    # Bouquet laid on the coffin front.
    for dx, dy, petal in ((-52, 0, (255, 150, 190)), (0, -16, (255, 210, 120)),
                          (52, 0, (196, 170, 255)), (-26, 18, (255, 120, 140)),
                          (28, 18, (255, 180, 210))):
        flower(cx + 120 + dx, base - 108 + dy, petal, 1.15)
    for dx in (-40, 0, 40):
        ellipse(cx + 120 + dx, base - 66, 16, 9, (70, 160, 80))


def cheese(cx, base):
    shadow(cx, base + 6, 78, 12)
    wedge = [(cx - 84, base), (cx + 84, base), (cx + 84, base - 108)]
    poly(scaled(wedge, cx, base - 36, 1.05), (150, 100, 20))
    poly_grad(wedge, (246, 190, 60), (255, 222, 110))
    for dx, dy, r in ((-30, -22, 14), (34, -30, 18), (58, -74, 12), (6, -58, 10)):
        ellipse(cx + dx, base + dy, r, r * 0.8, (226, 164, 40))
    eye(cx + 22, base - 44, 11, closed=True)
    eye(cx + 58, base - 44, 11, closed=True)
    arc(cx + 40, base - 18, 13, 9, math.radians(200), math.radians(340), 4, INK)
    tear(cx + 8, base - 22, 0.9)


def carrot(cx, base):
    shadow(cx, base + 6, 44, 10)
    body = [(cx - 34, base - 150), (cx + 34, base - 150), (cx, base)]
    poly(scaled(body, cx, base - 75, 1.06), (140, 70, 20))
    poly_grad(body, (240, 120, 40), (255, 168, 84))
    for dy in (-116, -84, -52):
        stroke([(cx - 20, base + dy), (cx + 16, base + dy - 6)], 5, (200, 90, 30))
    for dx in (-22, 0, 22):
        stroke([(cx, base - 150), (cx + dx, base - 204)], 11, (60, 170, 80))
    eye(cx - 15, base - 126, 10, sad=True)
    eye(cx + 15, base - 126, 10, sad=True)
    arc(cx, base - 102, 11, 8, math.radians(200), math.radians(340), 4, INK)


def broccoli(cx, base):
    shadow(cx, base + 6, 62, 11)
    poly([(cx - 20, base), (cx - 14, base - 78), (cx + 14, base - 78), (cx + 20, base)],
         (168, 214, 150))
    for dx, dy, r in ((-46, -96, 38), (0, -128, 46), (46, -96, 38), (-24, -80, 32), (26, -80, 32)):
        ellipse(cx + dx, base + dy, r, r * 0.9, (34, 120, 58))
    for dx, dy, r in ((-40, -106, 26), (2, -140, 32), (44, -106, 26)):
        ellipse(cx + dx, base + dy, r, r * 0.9, (62, 168, 84))
    eye(cx - 16, base - 104, 10, closed=True)
    eye(cx + 16, base - 104, 10, closed=True)
    arc(cx, base - 82, 11, 8, math.radians(200), math.radians(340), 4, INK)
    tear(cx - 34, base - 84, 0.8)


def tomato(cx, base):
    shadow(cx, base + 6, 58, 11)
    ellipse(cx, base - 52, 60, 54, (130, 30, 34))
    ellipse_grad(cx, base - 54, 56, 50, (214, 52, 56), (248, 110, 96), 0.3)
    for dx in (-26, 0, 26):
        poly([(cx, base - 104), (cx + dx - 12, base - 92), (cx + dx + 12, base - 92)],
             (52, 150, 70))
    stroke([(cx, base - 102), (cx + 6, base - 124)], 7, (52, 150, 70))
    eye(cx - 20, base - 62, 11, sad=True)
    eye(cx + 20, base - 62, 11, sad=True)
    arc(cx, base - 34, 13, 9, math.radians(200), math.radians(340), 4, INK)


def compose():
    fridge()
    # Top shelf (y=318): mourners + the cake eating itself at back right.
    shelf(318)
    jar(268, 318, 92, 138, (196, 70, 80), (240, 200, 90))
    bottle(372, 318, 74, 196, (70, 150, 90), (220, 60, 60))
    cheese(492, 318)
    jar(618, 318, 84, 122, (120, 90, 190), (90, 200, 220))
    cake(812, 318)
    # Middle shelf (y=724): the funeral. Coffin first, mourners in front
    # of its flaps so the priest's book and pickle's tissue stay visible.
    shelf(724)
    coffin_and_yogurt(512, 724)
    # The priest stands on a stack of cookbooks to preach over the coffin.
    rrect(104, 700, 244, 724, 5, (120, 60, 90))
    rrect(116, 682, 232, 702, 5, (52, 110, 160))
    milk_priest(174, 684)
    pickle_mourner(884, 724)
    candle(282, 736, 64)
    candle(746, 736, 64)
    egg(120, 724, 40, crying=True)
    egg(806, 724, 38, crying=True)
    egg(688, 724, 30)
    # Bottom shelf (y=946): vegetables looking up, more mourners.
    shelf(946)
    carrot(168, 946)
    broccoli(316, 946)
    tomato(470, 946)
    bottle(600, 946, 70, 178, (220, 140, 40), (60, 90, 180))
    jar(716, 946, 88, 128, (70, 170, 190), (230, 90, 120))
    egg(828, 946, 42, crying=True)
    egg(912, 946, 36)
    # Door gasket vignette framing the scene.
    for i in range(26):
        a = 0.30 * (1 - i / 26)
        for x in range(W):
            if i < 26:
                blend(x, i, (6, 9, 24), a)
                blend(x, H - 1 - i, (6, 9, 24), a)
        for y in range(H):
            blend(i, y, (6, 9, 24), a)
            blend(W - 1 - i, y, (6, 9, 24), a)


def write_png(path):
    # Gentle posterise: stylised banding, much smaller PNG.
    table = bytes((v & 0xFC) for v in range(256))
    data = bytes(buf).translate(table)
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += data[y * stride:(y + 1) * stride]

    def chunk(tag, payload):
        return (struct.pack(">I", len(payload)) + tag + payload
                + struct.pack(">I", zlib.crc32(tag + payload) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def main():
    compose()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"))


if __name__ == "__main__":
    main()
