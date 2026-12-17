#!/usr/bin/env python3
"""Deny Everything: a cat caught on the keyboard, drawn with the stdlib only.

The scene is painted into a 2048x2048 framebuffer with scanline spans, then
box-downsampled to 1024x1024 so every edge gets cheap anti-aliasing. No
third-party imaging library is touched; the PNG writer below is plain zlib.
"""
import hashlib
import math
import os
import struct
import zlib

SS = 2                      # supersample factor
W = 1024 * SS
H = 1024 * SS
px = bytearray(W * H * 3)


def C(hexs):
    return bytes((int(hexs[1:3], 16), int(hexs[3:5], 16), int(hexs[5:7], 16)))


INK = C("#23202b")
WALL_TOP = C("#173f4d")
WALL_BOT = C("#0d2733")
DESK = C("#5b3a2e")
DESK_HI = C("#75503c")
SCREEN = C("#c9f2e4")
SCREEN_BAR = C("#2e7d6b")
GLOW = C("#8fe3c8")
CAT = C("#f29a3c")
CAT_DARK = C("#d97a24")
CAT_STRIPE = C("#b95f16")
CREAM = C("#fff1d6")
PINK = C("#f28ba8")
PINK_D = C("#d95f86")
KEY = C("#e8e4da")
KEY_SH = C("#b9b2a4")
BOARD = C("#35313f")
BOARD_HI = C("#4a4557")
RED = C("#e23b3b")
RED_D = C("#b32424")
WHITE = C("#ffffff")
YELLOW = C("#ffd94d")
TEAL_TXT = C("#14532d")


def span(y, x0, x1, col):
    y = int(y)
    if y < 0 or y >= H:
        return
    x0 = max(0, int(x0))
    x1 = min(W - 1, int(x1))
    if x1 < x0:
        return
    i = (y * W + x0) * 3
    px[i:i + (x1 - x0 + 1) * 3] = col * (x1 - x0 + 1)


def rect(x, y, w, h, col):
    for yy in range(int(y * SS), int((y + h) * SS)):
        span(yy, x * SS, (x + w) * SS - 1, col)


def ellipse(cx, cy, rx, ry, col):
    for yy in range(int((cy - ry) * SS), int((cy + ry) * SS) + 1):
        t = ((yy / SS) - cy) / ry
        if abs(t) >= 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        span(yy, (cx - dx) * SS, (cx + dx) * SS, col)


def disc(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def line(x0, y0, x1, y1, thick, col):
    steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * SS))
    for i in range(steps + 1):
        t = i / steps
        disc(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, thick / 2, col)


def poly(points, col):
    ys = [p[1] for p in points]
    for yy in range(int(min(ys) * SS), int(max(ys) * SS) + 1):
        y = yy / SS
        nodes = []
        n = len(points)
        for i in range(n):
            xa, ya = points[i]
            xb, yb = points[(i + 1) % n]
            if (ya <= y < yb) or (yb <= y < ya):
                nodes.append(xa + (y - ya) * (xb - xa) / (yb - ya))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            span(yy, nodes[i] * SS, nodes[i + 1] * SS, col)


def rrect(x, y, w, h, r, col):
    rect(x + r, y, w - 2 * r, h, col)
    rect(x, y + r, w, h - 2 * r, col)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        disc(cx, cy, r, col)


def arc(cx, cy, rx, ry, a0, a1, thick, col):
    steps = max(8, int(abs(a1 - a0) * max(rx, ry) * SS / 6))
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        disc(cx + rx * math.cos(a), cy + ry * math.sin(a), thick / 2, col)


# 5x7 bitmap glyphs, rows top to bottom, '#' is ink.
FONT = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
    "C": [".####", "#....", "#....", "#....", "#....", "#....", ".####"],
    "D": ["###..", "#..#.", "#...#", "#...#", "#...#", "#..#.", "###.."],
    "E": ["#####", "#....", "#....", "####.", "#....", "#....", "#####"],
    "F": ["#####", "#....", "#....", "####.", "#....", "#....", "#...."],
    "G": [".####", "#....", "#....", "#.###", "#...#", "#...#", ".###."],
    "H": ["#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "I": [".###.", "..#..", "..#..", "..#..", "..#..", "..#..", ".###."],
    "J": ["..###", "...#.", "...#.", "...#.", "...#.", "#..#.", ".##.."],
    "K": ["#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"],
    "L": ["#....", "#....", "#....", "#....", "#....", "#....", "#####"],
    "M": ["#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"],
    "N": ["#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"],
    "O": [".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "P": ["####.", "#...#", "#...#", "####.", "#....", "#....", "#...."],
    "Q": [".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"],
    "R": ["####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"],
    "S": [".####", "#....", "#....", ".###.", "....#", "....#", "####."],
    "T": ["#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."],
    "U": ["#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."],
    "V": ["#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."],
    "W": ["#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"],
    "Y": ["#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."],
    "Z": ["#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"],
    ";": [".....", "..#..", "..#..", ".....", "..#..", "..#..", ".#..."],
    ":": [".....", "..#..", "..#..", ".....", "..#..", "..#..", "....."],
    "!": ["..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."],
    "?": [".###.", "#...#", "....#", "...#.", "..#..", ".....", "..#.."],
    "4": ["...#.", "..##.", ".#.#.", "#..#.", "#####", "...#.", "...#."],
    "7": ["#####", "....#", "...#.", "..#..", "..#..", "..#..", "..#.."],
    " ": ["....."] * 7,
}


def text(x, y, s, size, col):
    """size = height of one glyph cell row block in design pixels."""
    cell = size / 7.0
    cx = x
    for ch in s.upper():
        glyph = FONT.get(ch, FONT[" "])
        for r, row in enumerate(glyph):
            for c, bit in enumerate(row):
                if bit == "#":
                    rect(cx + c * cell, y + r * cell, cell + 0.6, cell + 0.6, col)
        cx += 6 * cell
    return cx - x


def text_w(s, size):
    return len(s) * 6 * size / 7.0


def background():
    for yy in range(H):
        t = yy / H
        col = bytes(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t)
                    for i in range(3))
        span(yy, 0, W - 1, col)
    # warm pool of light behind the cat
    ellipse(430, 470, 430, 430, C("#1d5266"))
    ellipse(430, 470, 330, 330, C("#25657c"))
    # desk
    poly([(0, 800), (1024, 760), (1024, 1024), (0, 1024)], DESK)
    poly([(0, 800), (1024, 760), (1024, 792), (0, 834)], DESK_HI)


def monitor():
    # frame pushed right so the cat's head never eats the joke on screen
    poly([(776, 452), (838, 452), (868, 540), (746, 540)], INK)
    rrect(540, 44, 464, 420, 26, INK)
    rrect(558, 62, 428, 384, 14, SCREEN)
    rect(558, 62, 428, 50, SCREEN_BAR)
    for i, col in enumerate((RED, YELLOW, GLOW)):
        disc(590 + i * 40, 87, 12, col)
    text(806, 72, "MAIL", 32, WHITE)
    # gibberish starts clear of the ears and stays thumbnail-big
    text(640, 132, "ASDF;LKJ", 46, TEAL_TXT)
    text(640, 196, "QWERTY;;", 46, TEAL_TXT)
    text(640, 260, "ZZZZ!!!!", 46, TEAL_TXT)
    # who it went to, then the stamp that seals the denial
    text(648, 326, "TO: BOSS", 34, RED_D)
    rrect(806, 368, 168, 64, 12, RED)
    rrect(815, 376, 150, 48, 8, C("#f6f0e6"))
    text(834, 383, "SENT", 36, RED_D)


def keyboard():
    # board in perspective across the whole bottom of the frame
    poly([(36, 742), (988, 700), (1024, 1006), (0, 1024)], BOARD)
    poly([(36, 742), (988, 700), (996, 742), (44, 786)], BOARD_HI)
    rows = [(758, 800, 13), (812, 858, 13), (870, 922, 12), (934, 994, 9)]
    for r, (yt, yb, n) in enumerate(rows):
        for i in range(n):
            t0, t1 = i / n, (i + 1) / n
            # x span narrows toward the back edge
            def X(t, y):
                back = 70 + t * 884
                front = 16 + t * 992
                k = (y - 742) / 282
                return back + (front - back) * k
            gap = 7
            pts = [(X(t0, yt) + gap, yt + 4), (X(t1, yt) - gap, yt + 4),
                   (X(t1, yb) - gap, yb - 4), (X(t0, yb) + gap, yb - 4)]
            poly([(p[0], p[1] + 7) for p in pts], KEY_SH)
            poly(pts, KEY)
    # the big red ENTER key, wide enough that its label survives the paw
    pts = [(648, 856), (972, 838), (988, 932), (658, 952)]
    poly([(p[0], p[1] + 8) for p in pts], RED_D)
    poly(pts, RED)
    text(666, 884, "ENTER", 38, WHITE)
    # keys popped loose by the landing, flying clear of the cat
    poly([(66, 648), (138, 634), (150, 688), (76, 704)], KEY)
    text(90, 648, "A", 34, INK)
    poly([(876, 612), (940, 628), (928, 680), (866, 662)], KEY)
    text(892, 628, ";", 34, INK)


def cat():
    # tail curls out on the left, striped tip up like a question mark
    arc(238, 806, 150, 96, 2.6, 5.6, 54, INK)
    arc(238, 806, 150, 96, 2.6, 5.6, 42, CAT)
    arc(238, 806, 150, 96, 4.9, 5.6, 44, CAT_STRIPE)
    # body sitting squarely on the keys, ink outline for thumbnail pop
    ellipse(404, 700, 248, 206, INK)
    ellipse(404, 700, 238, 196, CAT)
    ellipse(404, 742, 150, 138, CREAM)
    # haunches
    ellipse(196, 806, 104, 84, CAT_DARK)
    ellipse(612, 806, 104, 84, CAT_DARK)
    # left front leg down to a paw on the board
    line(300, 760, 268, 884, 76, CAT)
    ellipse(262, 902, 62, 36, CREAM)
    for dx in (-30, 0, 30):
        line(262 + dx, 880, 262 + dx, 906, 6, CAT_STRIPE)
    # right arm reaching far right, paw planted on the end of ENTER
    line(540, 700, 872, 866, 84, INK)
    line(540, 700, 872, 866, 68, CAT)
    ellipse(912, 896, 76, 46, INK)
    ellipse(912, 896, 68, 39, CREAM)
    for dx in (-34, -2, 30):
        line(912 + dx, 872, 912 + dx, 902, 7, CAT_STRIPE)
    # impact starburst where paw meets ENTER
    for a in (0.2, 0.9, 1.7, 2.5, 3.4, 4.2, 5.1, 5.9):
        x0 = 912 + 90 * math.cos(a)
        y0 = 896 + 54 * math.sin(a)
        x1 = 912 + 126 * math.cos(a)
        y1 = 896 + 80 * math.sin(a)
        line(x0, y0, x1, y1, 11, YELLOW)
    # raised denying paw, pads to camera, left of the head
    line(232, 620, 128, 470, 80, INK)
    line(232, 620, 128, 470, 64, CAT)
    ellipse(116, 428, 74, 86, INK)
    ellipse(116, 428, 66, 78, CREAM)
    disc(116, 452, 30, PINK)
    for dx, dy in ((-40, 392), (-14, 374), (14, 374), (40, 392)):
        disc(116 + dx, dy, 15, PINK)
    # ears, ink-backed so they cut against the monitor glow
    poly([(188, 308), (212, 106), (364, 220)], INK)
    poly([(620, 308), (596, 106), (444, 220)], INK)
    poly([(196, 300), (216, 118), (356, 224)], CAT)
    poly([(612, 300), (592, 118), (452, 224)], CAT)
    poly([(228, 272), (240, 168), (326, 232)], PINK)
    poly([(580, 272), (568, 168), (482, 232)], PINK)
    # head, the biggest thing in the frame
    ellipse(404, 392, 248, 218, INK)
    ellipse(404, 392, 238, 208, CAT)
    ellipse(404, 470, 150, 104, CREAM)
    # forehead stripes
    for dx, ln in ((-96, 58), (-34, 74), (34, 74), (96, 58)):
        line(404 + dx, 202, 404 + dx * 0.82, 202 + ln, 20, CAT_STRIPE)
    # cheek stripes
    for s in (-1, 1):
        line(404 + s * 226, 420, 404 + s * 168, 436, 17, CAT_STRIPE)
        line(404 + s * 218, 478, 404 + s * 164, 484, 17, CAT_STRIPE)
    # raised innocent brows
    arc(306, 330, 62, 40, math.pi * 1.12, math.pi * 1.88, 15, CAT_STRIPE)
    arc(502, 330, 62, 40, math.pi * 1.12, math.pi * 1.88, 15, CAT_STRIPE)
    # huge eyes, pupils slid sideways toward the viewer: caught
    for cx in (306, 502):
        ellipse(cx, 392, 64, 76, WHITE)
        ellipse(cx - 26, 380, 30, 40, INK)
        disc(cx - 38, 362, 12, WHITE)
        disc(cx - 14, 404, 6, WHITE)
    # nose and the little "o" of denial
    poly([(376, 468), (432, 468), (404, 500)], PINK_D)
    ellipse(404, 548, 30, 36, INK)
    ellipse(404, 556, 18, 20, PINK_D)
    # whiskers, splayed in alarm
    for s in (-1, 1):
        for dy, tilt in ((-26, -34), (2, -4), (30, 28)):
            line(404 + s * 96, 492 + dy, 404 + s * 268, 492 + dy + tilt,
                 7, WHITE)
    # blush of guilt
    ellipse(238, 500, 44, 24, PINK)
    ellipse(570, 500, 44, 24, PINK)


def denial_bubble():
    # the whole defence, in one bubble, tail pointing at the accused
    poly([(196, 196), (268, 252), (176, 252)], INK)
    poly([(198, 202), (258, 248), (182, 248)], WHITE)
    rrect(34, 52, 238, 158, 52, INK)
    rrect(44, 62, 218, 138, 44, WHITE)
    text(66, 100, "ME?!", 62, INK)
    # one sweat drop flying off the left ear
    cx, cy = 96, 282
    poly([(cx, cy - 32), (cx + 19, cy + 11), (cx - 19, cy + 11)],
         C("#7fd4f2"))
    disc(cx, cy + 13, 19, C("#7fd4f2"))


def sparkles():
    for cx, cy, r in ((330, 84, 20), (96, 600, 15), (660, 560, 18)):
        poly([(cx, cy - r), (cx + r * 0.28, cy - r * 0.28),
              (cx + r, cy), (cx + r * 0.28, cy + r * 0.28),
              (cx, cy + r), (cx - r * 0.28, cy + r * 0.28),
              (cx - r, cy), (cx - r * 0.28, cy - r * 0.28)], YELLOW)


def downsample():
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        r0 = (2 * y) * W * 3
        r1 = (2 * y + 1) * W * 3
        o = y * 1024 * 3
        for x in range(1024):
            i0 = r0 + 6 * x
            i1 = r1 + 6 * x
            j = o + 3 * x
            out[j] = (px[i0] + px[i0 + 3] + px[i1] + px[i1 + 3]) >> 2
            out[j + 1] = (px[i0 + 1] + px[i0 + 4] + px[i1 + 1] + px[i1 + 4]) >> 2
            out[j + 2] = (px[i0 + 2] + px[i0 + 5] + px[i1 + 2] + px[i1 + 5]) >> 2
    return bytes(out)


def png_bytes(rgb):
    raw = bytearray()
    for y in range(1024):
        raw.append(0)
        raw += rgb[y * 3072:(y + 1) * 3072]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
            + chunk(b"IEND", b""))


def main():
    background()
    monitor()
    keyboard()
    cat()
    denial_bubble()
    sparkles()
    data = png_bytes(downsample())
    # pinned after the visual pass: any drift in the drawing fails loudly
    assert len(data) == 45015, len(data)
    digest = hashlib.sha256(data).hexdigest()
    assert digest == "98287a6eee277f9b44bf266f568125af1117362bc56171ec9f5a9daaad7888c1", digest
    out_dir = "/output" if os.path.isdir("/output") else "."
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(data)
    print(path, len(data), hashlib.sha256(data).hexdigest())


if __name__ == "__main__":
    main()
