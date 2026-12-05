#!/usr/bin/env python3
"""Draw the Cutest Puppy — make.fun entry.

A golden puppy drawn entirely with code: big sparkling eyes, floppy ears,
tongue out, a red collar with a gold tag, sitting in a sunny garden.
Pure Python standard library only (math, struct, zlib, os, hashlib):
the program paints every pixel itself at 2048x2048, box-downsamples to
1024x1024, encodes a PNG by hand, and writes it to /output/entry.png.

Usage: python3 main.py
Output: /output/entry.png (1024x1024 PNG, well under 1 MiB)
"""
import hashlib
import math
import os
import struct
import sys
import zlib

S = 2048  # render size (supersampled 2x; downsampled to 1024x1024)
OUT_DIR = "/output"
OUT_PATH = os.path.join(OUT_DIR, "entry.png")
MAX_BYTES = 1_048_576
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class Canvas:
    """An RGB canvas backed by a bytearray; shapes are span-filled per row."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def _row_off(self, y):
        return y * self.w * 3

    def vgrad(self, top, bot):
        """Vertical gradient, one slice assignment per row."""
        for y in range(self.h):
            t = y / (self.h - 1)
            c = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
            off = self._row_off(y)
            self.px[off:off + self.w * 3] = bytes(c) * self.w

    def hline(self, y, x0, x1, color, alpha=1.0):
        if y < 0 or y >= self.h:
            return
        x0 = clamp(int(x0), 0, self.w - 1)
        x1 = clamp(int(x1), 0, self.w - 1)
        if x1 < x0:
            return
        off = self._row_off(y) + x0 * 3
        n = x1 - x0 + 1
        if alpha >= 1.0:
            self.px[off:off + n * 3] = bytes(color) * n
        else:
            ia = 1.0 - alpha
            for i in range(n):
                o = off + i * 3
                self.px[o] = int(color[0] * alpha + self.px[o] * ia)
                self.px[o + 1] = int(color[1] * alpha + self.px[o + 1] * ia)
                self.px[o + 2] = int(color[2] * alpha + self.px[o + 2] * ia)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        """Span-filled ellipse."""
        y0 = clamp(int(cy - ry), 0, self.h - 1)
        y1 = clamp(int(cy + ry), 0, self.h - 1)
        for y in range(y0, y1 + 1):
            dy = (y - cy) / ry
            d2 = 1.0 - dy * dy
            if d2 <= 0:
                continue
            dx = rx * math.sqrt(d2)
            self.hline(y, cx - dx, cx + dx, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def thick_line(self, pts, width, color, alpha=1.0):
        """Round-capped thick polyline: circles stamped along the path."""
        r = width / 2.0
        step = max(3.0, r / 2.0)
        for i in range(len(pts) - 1):
            (x0, y0), (x1, y1) = pts[i], pts[i + 1]
            dist = math.hypot(x1 - x0, y1 - y0)
            n = max(1, int(dist / step))
            for j in range(n + 1):
                t = j / n
                self.circle(int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t),
                            int(r), color, alpha)

    def bezier(self, p0, p1, p2, width, color, alpha=1.0, n=48):
        pts = []
        for i in range(n + 1):
            t = i / n
            u = 1 - t
            x = u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0]
            y = u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]
            pts.append((x, y))
        self.thick_line(pts, width, color, alpha)

    def arc(self, cx, cy, rx, ry, a0, a1, width, color, alpha=1.0, n=48):
        pts = []
        for i in range(n + 1):
            a = a0 + (a1 - a0) * i / n
            pts.append((cx + rx * math.cos(a), cy + ry * math.sin(a)))
        self.thick_line(pts, width, color, alpha)

    def downsample2(self):
        """Box-average 2x2 blocks -> half-size canvas (anti-aliasing)."""
        w2, h2 = self.w // 2, self.h // 2
        out = Canvas(w2, h2)
        src = self.px
        dst = out.px
        W = self.w
        for y in range(h2):
            ro0 = (2 * y) * W * 3
            ro1 = (2 * y + 1) * W * 3
            do = y * w2 * 3
            for x in range(w2):
                so = ro0 + x * 6
                so2 = ro1 + x * 6
                o = do + x * 3
                dst[o] = (src[so] + src[so + 3] + src[so2] + src[so2 + 3]) >> 2
                dst[o + 1] = (src[so + 1] + src[so + 4] + src[so2 + 1] + src[so2 + 4]) >> 2
                dst[o + 2] = (src[so + 2] + src[so + 5] + src[so2 + 2] + src[so2 + 5]) >> 2
        return out

    def to_png_bytes(self):
        raw = bytearray()
        stride = self.w * 3
        for y in range(self.h):
            raw.append(0)
            raw += self.px[y * stride:(y + 1) * stride]
        comp = zlib.compress(bytes(raw), 6)

        def chunk(typ, data):
            c = struct.pack(">I", len(data)) + typ + data
            c += struct.pack(">I", zlib.crc32(typ + data) & 0xFFFFFFFF)
            return c

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        data = PNG_MAGIC
        data += chunk(b"IHDR", ihdr)
        data += chunk(b"IDAT", comp)
        data += chunk(b"IEND", b"")
        return data


# ---------------- palette: golden puppy in a sunny garden ----------------
PALETTE = {
    "FUR": (232, 178, 100),
    "FUR_DARK": (169, 116, 58),
    "FUR_MID": (192, 138, 74),
    "CREAM": (249, 231, 196),
    "CREAM2": (246, 220, 174),
    "DARK": (46, 26, 14),
    "NOSE": (74, 44, 24),
    "TONGUE": (242, 125, 146),
    "TONGUE_LINE": (214, 90, 110),
    "COLLAR": (214, 69, 69),
    "TAG": (232, 184, 74),
    "BLUSH": (245, 163, 163),
    "SKY_TOP": (255, 233, 201),
    "SKY_BOT": (255, 214, 168),
    "GRASS_TOP": (150, 200, 120),
    "GRASS_BOT": (118, 172, 92),
    "BROW": (242, 205, 146),
    "WHITE": (255, 255, 255),
}


def flower(c, x, y, r, petal, center):
    """Five-petal flower: petals around a center disc."""
    for a in range(5):
        ang = -math.pi / 2 + a * 2 * math.pi / 5
        c.circle(x + int(r * 0.62 * math.cos(ang)),
                 y + int(r * 0.62 * math.sin(ang)),
                 int(r * 0.55), petal)
    c.circle(x, y, int(r * 0.45), center)


def draw_background(c):
    p = PALETTE
    c.vgrad(p["SKY_TOP"], p["SKY_BOT"])
    # soft sun glow, top-left
    for r, a in [(760, 0.10), (620, 0.12), (480, 0.14), (340, 0.16)]:
        c.circle(430, 380, r, (255, 244, 200), a)
    # clouds
    c.ellipse(330, 330, 240, 90, p["WHITE"], 0.55)
    c.ellipse(480, 300, 180, 75, p["WHITE"], 0.55)
    c.ellipse(1650, 430, 260, 95, p["WHITE"], 0.5)
    c.ellipse(1800, 390, 170, 70, p["WHITE"], 0.5)
    c.ellipse(1420, 240, 170, 65, p["WHITE"], 0.45)
    # grass band
    for y in range(1780, S):
        t = (y - 1780) / (S - 1780)
        col = tuple(int(p["GRASS_TOP"][i] + (p["GRASS_BOT"][i] - p["GRASS_TOP"][i]) * t)
                    for i in range(3))
        c.hline(y, 0, S - 1, col)
    # grass blades
    for x in range(60, S, 170):
        c.thick_line([(x, 1795), (x + 18, 1735)], 12, p["GRASS_BOT"], 0.9)
    # flowers on the grass
    flower(c, 210, 1900, 42, p["WHITE"], (255, 205, 60))
    flower(c, 1780, 1930, 46, (255, 170, 200), (255, 205, 60))
    flower(c, 330, 1970, 36, (255, 205, 60), (255, 140, 90))
    flower(c, 1620, 1870, 34, p["WHITE"], (255, 205, 60))


def draw_puppy(c):
    p = PALETTE
    cx = 1024
    # tail peeking on the right
    c.bezier((1500, 1560), (1620, 1420), (1560, 1300), 90, p["FUR_DARK"])
    c.bezier((1500, 1560), (1620, 1420), (1560, 1300), 55, p["FUR"])
    # body
    c.ellipse(cx, 1620, 560, 420, p["FUR"])
    c.ellipse(cx, 1700, 380, 280, p["CREAM2"])
    # floppy ears (behind the head)
    c.bezier((660, 600), (520, 850), (540, 1260), 270, p["FUR_DARK"])
    c.bezier((680, 640), (580, 860), (600, 1180), 170, p["FUR_MID"])
    c.bezier((1388, 600), (1528, 850), (1508, 1260), 270, p["FUR_DARK"])
    c.bezier((1368, 640), (1468, 860), (1448, 1180), 170, p["FUR_MID"])
    # head
    c.circle(cx, 950, 500, p["FUR"])
    # forehead blaze
    c.ellipse(cx, 690, 150, 230, p["CREAM"], 0.95)
    # cheeks
    c.ellipse(760, 1120, 170, 130, p["CREAM"], 0.9)
    c.ellipse(1288, 1120, 170, 130, p["CREAM"], 0.9)
    # blush
    c.ellipse(690, 1060, 95, 55, p["BLUSH"], 0.45)
    c.ellipse(1358, 1060, 95, 55, p["BLUSH"], 0.45)
    # muzzle
    c.ellipse(cx, 1230, 250, 165, p["CREAM"])
    # tongue, sticking out happily
    c.ellipse(cx, 1380, 105, 120, p["TONGUE"])
    c.thick_line([(cx, 1320), (cx, 1450)], 9, p["TONGUE_LINE"])
    # nose
    c.ellipse(cx, 1130, 95, 70, p["NOSE"])
    c.ellipse(995, 1105, 26, 18, p["WHITE"], 0.85)
    # mouth: down from the nose, then a happy curve each way
    c.thick_line([(cx, 1200), (cx, 1270)], 15, p["NOSE"])
    c.bezier((cx, 1270), (970, 1330), (920, 1305), 15, p["NOSE"])
    c.bezier((cx, 1270), (1078, 1330), (1128, 1305), 15, p["NOSE"])
    # big sparkling eyes
    for ex in (800, 1248):
        c.circle(ex, 880, 108, (122, 74, 34), 0.55)  # warm ring
        c.circle(ex, 880, 98, p["DARK"])
        c.circle(ex - 30, 845, 30, p["WHITE"])
        c.circle(ex + 34, 912, 14, p["WHITE"], 0.9)
    # eyebrows
    c.bezier((700, 745), (800, 712), (900, 745), 24, p["BROW"])
    c.bezier((1148, 745), (1248, 712), (1348, 745), 24, p["BROW"])
    # red collar with a gold tag
    c.arc(cx, 1380, 440, 300, math.radians(25), math.radians(155), 72, p["COLLAR"])
    c.circle(cx, 1560, 50, p["TAG"])
    c.circle(cx, 1560, 14, (120, 90, 20))
    # front paws with toe lines
    c.ellipse(800, 1870, 150, 100, p["CREAM"])
    c.ellipse(1248, 1870, 150, 100, p["CREAM"])
    for px in (800, 1248):
        c.thick_line([(px - 45, 1810), (px - 45, 1910)], 7, (200, 170, 130))
        c.thick_line([(px + 45, 1810), (px + 45, 1910)], 7, (200, 170, 130))


def check_png(data):
    """Self-check: decode the PNG header (IHDR) and verify the written file."""
    assert data[:8] == PNG_MAGIC, "not a PNG"
    assert len(data) <= MAX_BYTES, "entry over 1 MiB: %d bytes" % len(data)
    ihdr_len, ihdr_type = struct.unpack(">I4s", data[8:16])
    assert ihdr_type == b"IHDR" and ihdr_len == 13, "bad IHDR chunk"
    w, h = struct.unpack(">II", data[16:24])
    assert (w, h) == (1024, 1024), "wrong size: %dx%d" % (w, h)


def main():
    canvas = Canvas(S, S)
    draw_background(canvas)
    draw_puppy(canvas)
    img = canvas.downsample2()
    png = img.to_png_bytes()
    if len(png) > MAX_BYTES:
        print("entry too large: %d bytes" % len(png), file=sys.stderr)
        return 1
    os.makedirs(OUT_DIR, exist_ok=True)
    tmp = OUT_PATH + ".tmp"
    with open(tmp, "wb") as f:
        f.write(png)
    os.chmod(tmp, 0o644)
    os.replace(tmp, OUT_PATH)
    with open(OUT_PATH, "rb") as f:
        data = f.read()
    assert len(data) == len(png), "size changed after write"
    check_png(data)
    print("wrote %s (%dx%d, %d bytes, sha256 %s)"
          % (OUT_PATH, img.w, img.h, len(data),
             hashlib.sha256(data).hexdigest()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
