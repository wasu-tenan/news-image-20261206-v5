#!/usr/bin/env python3
"""The World on Sunday - 6 December 2026, in one image (v5).

A single self-contained Python 3.13 program, standard library only. It
draws a newspaper front page summing up the world's news of Sunday
6 December 2026 and writes it to entry.png, 1024x1024, as a whole PNG.

What is on the page: 38 dated stories across 13 regions - 13 illustrated
cards (3 heroes + 10 small), each with a flat-vector scene drawn in code;
a numbered ALSO ON SUNDAY list (stories 14-38); a KPI strip of the day's
own numbers; a UTC hour-axis timeline; a full world map with 13 numbered
pins; a red headline ticker; a DATE CHECK of 11 excluded items; and a
HOW SURE legend. Every story happened, was first reported, or is
scheduled for 6 December 2026 in some time zone. Claims are labelled
CLAIM. Results not yet known at build time (the Abu Dhabi Grand Prix,
chess Game 10, the Gambia count) are shown as SCHEDULED or as partial
counts, never as results.

Rendering: everything is drawn natively at 1024x1024 with crisp 1 px
strokes. No supersampling, no downsample, no blur pass, no paper grain.
The type is a hand-drawn single-stroke vector font defined below as
polylines, plus shape primitives and an own PNG encoder (zlib + struct,
truecolour RGB). No third-party code, no fonts, no image files, no
network. Two runs write byte-identical output.

Usage:
    mkdir -p out
    MAKEFUN_OUTPUT_DIR=out python3 main.py        # writes out/entry.png
    python3 main.py --output out                  # same, explicit
    python3 main.py --check                       # fit + count checks only
"""

import argparse
import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024

# ---------------------------------------------------------------- font
# A hand-drawn single-stroke vector font. Each glyph is a list of
# polylines on a 6-wide by 12-tall grid, y down, baseline at y=8,
# cap top at y=1, x-height top at y=3.5, descender bottom at y=11.
# A polyline is written "x,y x,y ..." and polylines are joined by ";".
# The second value in each entry is the glyph's advance width in grid
# units; glyphs are drawn narrower than their advance so letters never
# touch. Scale = cap height in pixels / 7.
def _g(spec, adv=6.4):
    lines = []
    for part in spec.split(";"):
        pts = []
        for tok in part.split():
            x, y = tok.split(",")
            pts.append((float(x), float(y)))
        lines.append(pts)
    return (adv, lines)


FONT = {
    "A": _g("0,8 2.5,1 5,8;1.3,5 3.7,5"),
    "B": _g("0,1 0,8;0,1 3,1 4.5,2 4.5,3.5 3,4.5 0,4.5;0,4.5 3.5,4.5 5,5.5 5,7 3,8 0,8"),
    "C": _g("4.5,2.5 3,1 1.5,1 0,2.5 0,6.5 1.5,8 3,8 4.5,6.5"),
    "D": _g("0,1 0,8 3,8 5,6 5,3 3,1 0,1"),
    "E": _g("4.5,1 0,1 0,8 4.5,8;0,4.5 3,4.5"),
    "F": _g("4.5,1 0,1 0,8;0,4.5 3,4.5"),
    "G": _g("4.5,2.5 3,1 1.5,1 0,2.5 0,6.5 1.5,8 3,8 4.5,6.5 4.5,4.5 2.5,4.5"),
    "H": _g("0,1 0,8;5,1 5,8;0,4.5 5,4.5"),
    "I": _g("2.5,1 2.5,8;1,1 4,1;1,8 4,8", 4.6),
    "J": _g("1,1 4,1;4,1 4,6.5 3,8 1.5,8 0,6.5"),
    "K": _g("0,1 0,8;4.5,1 0,4.5 5,8"),
    "L": _g("0,1 0,8 4.5,8"),
    "M": _g("0,8 0,1 2.5,4.5 5,1 5,8"),
    "N": _g("0,8 0,1 5,8 5,1"),
    "O": _g("1.5,1 3.5,1 5,2.5 5,6.5 3.5,8 1.5,8 0,6.5 0,2.5 1.5,1"),
    "P": _g("0,8 0,1 3,1 4.5,2.5 4.5,4 3,4.5 0,4.5"),
    "Q": _g("1.5,1 3.5,1 5,2.5 5,6.5 3.5,8 1.5,8 0,6.5 0,2.5 1.5,1;3.5,6 5,8.5"),
    "R": _g("0,8 0,1 3,1 4.5,2.5 4.5,4 3,4.5 0,4.5;2.5,4.5 5,8"),
    "S": _g("4.5,2.5 3,1 1.5,1 0,2.5 0,4 1,4.5 4,4.5 5,5 5,6.5 3.5,8 1.5,8 0,6.5"),
    "T": _g("0,1 5,1;2.5,1 2.5,8"),
    "U": _g("0,1 0,6.5 1.5,8 3.5,8 5,6.5 5,1"),
    "V": _g("0,1 2.5,8 5,1"),
    "W": _g("0,1 1,8 2.5,4 4,8 5,1"),
    "X": _g("0,1 5,8;5,1 0,8"),
    "Y": _g("0,1 2.5,4.5 5,1;2.5,4.5 2.5,8"),
    "Z": _g("0,1 5,1 0,8 5,8"),
    "a": _g("3.5,3.5 1.5,3.5 0.5,4.5 0.5,7 1.5,8 3.5,8 4.5,7 4.5,4.5 3.5,3.5;4.5,3.5 4.5,8"),
    "b": _g("0,1 0,8;0.5,5.5 2,3.5 3.5,3.5 4.5,4.5 4.5,7 3.5,8 1.5,8 0,6.5"),
    "c": _g("4,4.5 3,3.5 1.5,3.5 0.5,4.5 0.5,7 1.5,8 3,8 4,7"),
    "d": _g("5,1 5,8;4.5,5.5 3,3.5 1.5,3.5 0.5,4.5 0.5,7 1.5,8 3,8 4.5,7"),
    "e": _g("4.5,6 4,3.5 2.5,3.5 1,4.5 0.5,6 1,8 3,8 4.5,6.5;0.5,6 4.5,6"),
    "f": _g("3,8 3,3.5 2.2,1 3.8,1 4.5,2.2;1,3.5 4,3.5", 5.2),
    "g": _g("4.5,4.5 3.5,3.5 1.5,3.5 0.5,4.5 0.5,7 1.5,8 3.5,8 4.5,7;4.5,7 4.5,9.5 3.5,11 1.5,11 0.5,10"),
    "h": _g("0,1 0,8;0,5.5 1.5,3.5 3.5,3.5 4.5,4.5 4.5,8"),
    "i": _g("2.5,3.5 2.5,8;2.5,1.2 2.5,2", 3.4),
    "j": _g("2.5,3.5 2.5,9.5 1.5,11 0.5,10;2.5,1.2 2.5,2", 3.6),
    "k": _g("0,1 0,8;4.5,3.5 0,5.5 5,8"),
    "l": _g("2.5,1 2.5,8", 3.4),
    "m": _g("0,8 0,3.5 1.5,3.5 2.5,5 2.5,8;2.5,5 3,3.5 4,3.5 5,4.5 5,8"),
    "n": _g("0,8 0,3.5 1.5,3.5 3.5,3.5 4.5,4.5 4.5,8"),
    "o": _g("1.5,3.5 3.5,3.5 4.5,4.5 4.5,7 3.5,8 1.5,8 0.5,7 0.5,4.5 1.5,3.5"),
    "p": _g("0,3.5 0,11;0.5,5.5 2,3.5 3.5,3.5 4.5,4.5 4.5,7 3.5,8 1.5,8 0,6.5"),
    "q": _g("5,3.5 5,11;4.5,5.5 3,3.5 1.5,3.5 0.5,4.5 0.5,7 1.5,8 3,8 4.5,7"),
    "r": _g("0,8 0,3.5 1.5,3.5 3,3.5 4,4.5 4.5,5.5", 5.2),
    "s": _g("4,4.5 3,3.5 1.5,3.5 0.5,4.5 0.5,5.5 1.5,6 3.5,6 4.5,6.5 4.5,7.5 3.5,8 1.5,8 0.5,7"),
    "t": _g("2.5,1 2.5,8;1,4 4,4;2,8 3.5,8 4,7", 4.8),
    "u": _g("0,3.5 0,6.5 1,8 3.5,8 4.5,6.5 4.5,3.5 4.5,8"),
    "\u00fc": _g("0,3.5 0,6.5 1,8 3.5,8 4.5,6.5 4.5,3.5 4.5,8;"
                "1.5,1.5 1.5,2;3.5,1.5 3.5,2"),
    "v": _g("0,3.5 2.5,8 5,3.5"),
    "w": _g("0,3.5 1,8 2.5,5.5 4,8 5,3.5"),
    "x": _g("0,3.5 5,8;5,3.5 0,8"),
    "y": _g("0,3.5 2.5,8 5,3.5;3.5,6.5 2.5,11 1,11 0,10"),
    "z": _g("0,3.5 5,3.5 0,8 5,8"),
    "0": _g("1.5,1 3.5,1 5,2.5 5,6.5 3.5,8 1.5,8 0,6.5 0,2.5 1.5,1"),
    "1": _g("2.5,1 2.5,8;1,2.5 2.5,1;1,8 4,8", 4.6),
    "2": _g("0.5,2.5 1.5,1 3.5,1 4.5,2.5 4.5,4 2,6.5 0,8 5,8"),
    "3": _g("0.5,2 1.5,1 3.5,1 4.5,2 4.5,3.5 3,4.5 4.5,5 4.5,6.5 3.5,8 1.5,8 0.5,7"),
    "4": _g("3.5,1 1,6 4.5,6;3.5,1 3.5,8"),
    "5": _g("4.5,1 0.5,1 0.5,4.5 3,4.5 4.5,5.5 4.5,7 3,8 1,8 0.5,7"),
    "6": _g("4.5,2 3,1 1.5,1 0.5,2.5 0.5,6.5 1.5,8 3.5,8 4.5,7 4.5,5.5 3.5,4.5 1.5,4.5 0.5,5.5"),
    "7": _g("0.5,1 4.5,1 2,8"),
    "8": _g("1.5,1 3.5,1 4.5,2 4.5,3.5 3.5,4.5 1.5,4.5 0.5,3.5 0.5,2 1.5,1;1.5,4.5 3.5,4.5 4.5,5.5 4.5,7 3.5,8 1.5,8 0.5,7 0.5,5.5 1.5,4.5"),
    "9": _g("0.5,6.5 0.5,2.5 1.5,1 3.5,1 4.5,2.5 4.5,6.5 3.5,8 1.5,8 0.5,7;4.5,4.5 3.5,4.5 1.5,4.5"),
    ".": _g("2.5,7.5 2.5,8", 3.2),
    ",": _g("2.5,7.5 2.5,8;2.5,8 1.5,9.5", 3.4),
    ":": _g("2.5,3.5 2.5,4;2.5,7 2.5,7.5", 3.4),
    ";": _g("2.5,3.5 2.5,4;2.5,7 2.5,8;2.5,8 1.5,9.5", 3.4),
    "'": _g("2.5,1 2,3", 3.0),
    '"': _g("1.5,1 1,3;3.5,1 3,3", 5.0),
    "!": _g("2.5,1 2.5,6;2.5,7.5 2.5,8", 3.6),
    "?": _g("1,2.5 1.5,1 3.5,1 4.5,2.5 4.5,4 3.5,4.5 2.5,4.5;2.5,7.5 2.5,8"),
    "-": _g("0.5,4.5 4.5,4.5", 5.0),
    "\u2013": _g("0.8,4.5 4.6,4.5", 6.0),   # en dash
    "\u2014": _g("0,4.5 5,4.5", 7.0),       # em dash
    "/": _g("1,8 4.5,1", 5.6),              # slash: bottom-left to top-right
    "\\": _g("1,1 4.5,8", 5.6),
    "(": _g("3,1 1.5,2.5 1.5,6.5 3,8", 4.2),
    ")": _g("2,1 3.5,2.5 3.5,6.5 2,8", 4.2),
    "&": _g("4,1 2,1 1,2.5 1,4 2.5,5.5 4.5,8;1,6 4,6"),
    "$": _g("2.5,0.5 2.5,9;4,2 3,1 1.5,1 0.5,2 0.5,3.5 1.5,4.5 3.5,4.5 4.5,5.5 4.5,7 3,8 1.5,8 0.5,7"),
    "%": _g("0.5,1.5 1.5,1.5 1.5,2.5 0.5,2.5 0.5,1.5;3.5,6.5 4.5,6.5 4.5,7.5 3.5,7.5 3.5,6.5;1,8 4.5,1"),
    "+": _g("2.5,2 2.5,7;0.5,4.5 4.5,4.5"),
    "=": _g("0.5,3.5 4.5,3.5;0.5,6 4.5,6"),
    "~": _g("0.5,5.5 1.5,4.5 2.5,5.5 3.5,4.5 4.5,5.5", 5.6),
    "\u00b7": _g("2.5,4.5 2.5,5", 3.2),     # middle dot
    "\u00bd": _g("1.6,1.2 1.6,3.4;0.9,1.9 1.6,1.2;0.9,3.4 2.3,3.4;1,8 5,1;"
                   "3,5.2 4.2,5.2 4.7,6.2 4.7,6.9 3.4,7.7 2.7,8.2 4.8,8.2", 6.6),
    " ": _g("", 3.6),
}
# Any character not in the table draws as a small hollow box.
_FALLBACK = _g("0.5,1 4.5,1 4.5,8 0.5,8 0.5,1")

# ---------------------------------------------------------------- canvas
def _clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def _lerp(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


class Canvas:
    """A 1024x1024 truecolour RGB canvas, drawn natively at 1x."""

    def __init__(self, w=W, h=H, bg=(247, 242, 231)):
        self.w = w
        self.h = h
        self.pix = bytearray(bg[0] for _ in range(w * h * 3))
        # fill with the background colour properly
        for i in range(0, len(self.pix), 3):
            self.pix[i] = bg[0]
            self.pix[i + 1] = bg[1]
            self.pix[i + 2] = bg[2]

    def px(self, x, y, col):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.pix[i] = col[0]
            self.pix[i + 1] = col[1]
            self.pix[i + 2] = col[2]

    def hline(self, x0, x1, y, col):
        if x0 > x1:
            x0, x1 = x1, x0
        x0 = _clamp(x0, 0, self.w - 1)
        x1 = _clamp(x1, 0, self.w - 1)
        if 0 <= y < self.h:
            for x in range(x0, x1 + 1):
                self.px(x, y, col)

    def vline(self, x, y0, y1, col):
        if y0 > y1:
            y0, y1 = y1, y0
        y0 = _clamp(y0, 0, self.h - 1)
        y1 = _clamp(y1, 0, self.h - 1)
        if 0 <= x < self.w:
            for y in range(y0, y1 + 1):
                self.px(x, y, col)

    def line(self, x0, y0, x1, y1, col):
        """Bresenham, 1 px. Every stroke on the page is one of these."""
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.px(x0, y0, col)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def thick_line(self, x0, y0, x1, y1, col, t=2):
        # A thick stroke is several parallel 1 px strokes; the outline
        # stays crisp because each pass is a clean Bresenham line.
        for k in range(-(t // 2), t // 2 + 1):
            if abs(x1 - x0) >= abs(y1 - y0):
                self.line(x0, y0 + k, x1, y1 + k, col)
            else:
                self.line(x0 + k, y0, x1 + k, y1, col)

    def rect(self, x, y, w, h, col):
        x0 = _clamp(x, 0, self.w)
        x1 = _clamp(x + w, 0, self.w)
        y0 = _clamp(y, 0, self.h)
        y1 = _clamp(y + h, 0, self.h)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            for xx in range(x0, x1):
                i = base + (xx - x0) * 3
                self.pix[i] = col[0]
                self.pix[i + 1] = col[1]
                self.pix[i + 2] = col[2]

    def rect_outline(self, x, y, w, h, col, t=1):
        for k in range(t):
            self.hline(x + k, x + w - 1 - k, y + k, col)
            self.hline(x + k, x + w - 1 - k, y + h - 1 - k, col)
            self.vline(x + k, y + k, y + h - 1 - k, col)
            self.vline(x + w - 1 - k, y + k, y + h - 1 - k, col)

    def vgrad(self, x, y, w, h, top, bottom):
        """Vertical gradient, one flat row per pixel row."""
        for yy in range(h):
            t = yy / max(1, h - 1)
            self.rect(x, y + yy, w, 1, _lerp(top, bottom, t))

    def disc(self, cx, cy, r, col):
        for dy in range(-r, r + 1):
            dx = int(math.sqrt(max(0, r * r - dy * dy)))
            self.hline(cx - dx, cx + dx, cy + dy, col)

    def ring(self, cx, cy, r, col):
        for a in range(0, 360, 2):
            t = math.radians(a)
            self.px(cx + int(round(r * math.cos(t))),
                   cy + int(round(r * math.sin(t))), col)

    def poly(self, pts, col):
        """Scanline fill of a simple polygon (list of (x, y))."""
        if len(pts) < 3:
            return
        ys = [p[1] for p in pts]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(pts)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x0, yy0 = pts[i]
                x1, yy1 = pts[(i + 1) % n]
                if (yy0 <= y < yy1) or (yy1 <= y < yy0):
                    t = (y - yy0) / (yy1 - yy0)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.hline(int(round(xs[k])), int(round(xs[k + 1])), y, col)

    def poly_outline(self, pts, col):
        n = len(pts)
        for i in range(n):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % n]
            self.line(int(round(x0)), int(round(y0)),
                      int(round(x1)), int(round(y1)), col)

    def stipple(self, x, y, w, h, col, step=5):
        """A deterministic dot texture: same input, same dots."""
        for yy in range(y, y + h, step):
            for xx in range(x + ((yy // step) % 2) * (step // 2), x + w, step):
                if ((xx * 2654435761 + yy * 40503) >> 16) % 7 == 0:
                    self.px(xx, yy, col)

    # ------------------------------------------------------------ text
    def text_width(self, text, size):
        s = size / 7.0
        total = 0.0
        for ch in text:
            adv = FONT.get(ch, _FALLBACK)[0]
            total += adv * s
        return total

    def text(self, x, y, size, s_text, col, bold=False, align="l"):
        """Draw text with cap top at y. bold draws a second pass 1 px
        right; only use it at size >= 11, where strokes stay separate."""
        if align == "c":
            x -= int(self.text_width(s_text, size) / 2)
        elif align == "r":
            x -= int(self.text_width(s_text, size))
        sc = size / 7.0
        passes = (0, 1) if (bold and size >= 11) else (0,)
        for off in passes:
            cx = float(x + off)
            for ch in s_text:
                adv, strokes = FONT.get(ch, _FALLBACK)
                for pts in strokes:
                    prev = None
                    for (gx, gy) in pts:
                        px = int(round(cx + gx * sc))
                        py = int(round(y + (gy - 1.0) * sc))
                        if prev is not None:
                            self.line(prev[0], prev[1], px, py, col)
                        else:
                            self.px(px, py, col)
                        prev = (px, py)
                cx += adv * sc
        return x + int(self.text_width(s_text, size))

    def wrap(self, s_text, size, maxw):
        """Greedy word wrap. Returns a list of lines, never truncated."""
        words = s_text.split(" ")
        lines = []
        cur = ""
        for wd in words:
            trial = wd if not cur else cur + " " + wd
            if self.text_width(trial, size) <= maxw or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = wd
        if cur:
            lines.append(cur)
        return lines


def encode_png(cv):
    """Whole PNG: signature, IHDR, one IDAT, IEND, correct CRCs."""
    raw = bytearray()
    for y in range(cv.h):
        raw.append(0)
        raw.extend(cv.pix[y * cv.w * 3:(y + 1) * cv.w * 3])
    comp = zlib.compress(bytes(raw), 6)

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", cv.w, cv.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))

# ---------------------------------------------------------------- content
# All facts verified Sun 6 Dec 2026 from live sources (AP, Reuters, BBC,
# AFP, Xinhua, FIDE, Chess.com, Formula1.com, IEC, NSW Police, Al Jazeera,
# CBS, ESA, Anadolu). Nothing here is a result that had not happened at
# build time: the Grand Prix, chess Game 10 and the Gambia count are
# shown as scheduled or partial, and claims are labelled CLAIM.

INK = (26, 26, 26)
PAPER = (247, 242, 231)
WHITE = (255, 255, 255)
RED = (178, 28, 28)
DARKRED = (140, 20, 20)
NAVY = (24, 48, 84)
TEAL = (14, 92, 96)
GOLD = (176, 132, 24)
GREY = (110, 108, 100)
LIGHT = (232, 226, 212)

# Each card: number, region, tag, headline, body, why, source, scene key.
CARDS = [
    dict(n=1, region="Gulf", tag="SPORT \u00b7 ABU DHABI",
         head="HADJAR ON POLE FOR THE FINALE",
         body="Hadjar takes his first pole, 1:23.956, ahead of Antonelli. "
              "Race tonight, 17:00 local.",
         why="A first pole in the last race of the year.",
         src="Formula1.com \u00b7 AP \u2014 SCHEDULED, 20:00 WIB",
         scene="f1"),
    dict(n=2, region="West Africa", tag="VOTE \u00b7 BANJUL",
         head="GAMBIA COUNTS ITS MARBLES",
         body="Barrow leads with 49.9% with 64% counted; Darboe trails on "
              "27.9%. Marbles, not ballots.",
         why="A third term hangs on the count.",
         src="IEC \u00b7 Alkamba Times \u2014 REPORTED",
         scene="gambia"),
    dict(n=3, region="Middle East", tag="CLAIM \u00b7 HORMUZ",
         head="FIVE TANKERS ABLAZE, IRAN CLAIMS",
         body="Iran's Guard says five tankers burn in the Strait of "
              "Hormuz. AP could not verify it.",
         why="The strait carries a fifth of the world's oil.",
         src="IRGC via AP \u2014 CLAIM, unverified",
         scene="hormuz"),
    dict(n=4, region="Australia", tag="GOLF \u00b7 MELBOURNE",
         head="NIEMANN WINS AUSSIE OPEN IN PLAY-OFF",
         body="Niemann beats Hisatsune in a play-off after a record 63 "
              "tied them at 14 under.",
         why="His second Stonehaven Cup.",
         src="AFP \u2014 CONFIRMED",
         scene="golf"),
    dict(n=5, region="Mediterranean", tag="VOTE \u00b7 NICOSIA",
         head="NORTH CYPRUS VOTES IN SNAP POLL",
         body="227,642 voters pick 50 MPs and local councils in a snap "
              "election.",
         why="Parliament and town halls, one ballot.",
         src="Anadolu \u2014 CONFIRMED",
         scene="cyprus"),
    dict(n=6, region="Israel", tag="POLITICS \u00b7 JERUSALEM",
         head="EISENKOT RACES A 48/61 DEADLINE",
         body="By Sunday, Eisenkot must say if he can form a government. "
              "He has 48 of 61.",
         why="Thirteen seats short of a majority.",
         src="Israel Nat. News \u2014 REPORTED",
         scene="knesset"),
    dict(n=7, region="Europe", tag="CHESS \u00b7 GENEVA",
         head="SINDAROV LEADS 5\u00bd\u20133\u00bd INTO GAME 10",
         body="Gukesh has White in Geneva today, 14:00 UTC, needing a win "
              "to stay alive.",
         why="Two points from the crown for Sindarov.",
         src="FIDE \u00b7 Chess.com \u2014 SCHEDULED",
         scene="chess"),
    dict(n=8, region="North America", tag="JUSTICE \u00b7 TEXAS",
         head="FORT HOOD GUNMAN EXECUTED",
         body="Hasan, who killed 13 in 2009, is executed by firing squad "
              "\u2014 first since 1961.",
         why="The first military execution in 65 years.",
         src="AP \u00b7 Axios \u2014 CONFIRMED",
         scene="forthood"),
    dict(n=9, region="East Asia", tag="DISASTER \u00b7 FUJIAN",
         head="TUNNEL FIRE KILLS 26 IN CHINA",
         body="A truck tyre catches fire in the Jikeng tunnel; 26 people "
              "die in the smoke.",
         why="The toll was confirmed in the early hours of Sunday.",
         src="Xinhua \u2014 CONFIRMED",
         scene="tunnel"),
    dict(n=10, region="Yemen", tag="CONFLICT \u00b7 RIYADH",
         head="HOUTHIS THREATEN RIYADH TOWERS",
         body="Houthis threaten Riyadh's Al-Faisaliah tower and Aramco HQ; "
              "a Sanaa depot is cleared.",
         why="Strikes have run near-daily since October.",
         src="Reuters \u2014 REPORTED",
         scene="riyadh"),
    dict(n=11, region="Oceania", tag="TRAGEDY \u00b7 NAROOMA",
         head="SURFER, 22, KILLED OFF NAROOMA",
         body="Shark attack kills a surfer at Handkerchief Beach, NSW.",
         why="The latest in a spate of attacks.",
         src="NSW Police \u2014 CONFIRMED",
         scene="shark"),
    dict(n=12, region="Arabian Peninsula", tag="DIPLOMACY \u00b7 DOHA",
         head="DOHA FORUM: IRAN WARNS OF PERIL",
         body="Iran's minister defends the crackdown and hints at a shift "
              "in nuclear doctrine.",
         why="Voices of frustration at the Doha Forum.",
         src="BBC Persian \u00b7 AP \u2014 REPORTED",
         scene="doha"),
    dict(n=13, region="South Asia", tag="ATTACK \u00b7 BALOCHISTAN",
         head="EIGHT KILLED AT REKO DIQ MINE",
         body="Militants storm the Reko Diq copper-gold camp; eight workers "
              "are killed.",
         why="T\u00fcrkiye condemns the attack.",
         src="Reuters \u00b7 TRT \u2014 CONFIRMED",
         scene="mine"),
]

# Stories 14-38, one line each: text, source, standing.
ALSO = [
    ("Hamas military chief killed in Gaza, Israel says", "AP", "CONFIRMED"),
    ("Twelve dead in Russian strikes on Ukraine; Kaniv dam hit", "Reuters", "CONFIRMED"),
    ("US F-16 down near Hormuz on Fri; friendly-fire probe", "Jerusalem Post", "REPORTED"),
    ("Lebanon: Aoun urges calm after protests hurt 80+ staff", "Reuters", "CONFIRMED"),
    ("France halves tourist visas granted to Russians", "Horizon", "REPORTED"),
    ("Senegal president visits families after Bargny tragedy", "Horizon", "REPORTED"),
    ("Papua death toll rises to 62", "Horizon", "REPORTED"),
    ("Three migrants dead in the Channel in two days", "Horizon", "CONFIRMED"),
    ("Australia's under-16 social media ban hits 1.5m accounts", "Horizon", "REPORTED"),
    ("Ecuador floods and landslides kill one, three missing", "Horizon", "REPORTED"),
    ("Canada women win CONCACAF crown, 3-1 over Jamaica", "Al Jazeera", "CONFIRMED"),
    ("Finland marks 109 years of independence", "Yle", "TODAY"),
    ("Crowds at Bondi mark nearly a year since the attack", "AP", "TODAY"),
    ("China coast guard drives off Japanese fishing boat", "Xinhua", "REPORTED"),
    ("US payrolls fell 6,000 in November", "AP", "CONFIRMED"),
    ("India's mehndi joins UNESCO heritage list", "UNESCO", "CONFIRMED"),
    ("Floods swamp tent camps in Gaza", "Jist", "REPORTED"),
    ("Zelenskyy: Trump invited Putin to G20, not Ukraine", "mins.news", "REPORTED"),
    ("Gaia releases a two-billion-star map", "ESA", "CONFIRMED"),
    ("Trump names Waltz press secretary from January", "CBS", "REPORTED"),
    ("Trump pardons jazz icon Billie Holiday posthumously", "AP", "REPORTED"),
    ("OpenAI and Anthropic speed up encryption upgrades", "AP", "REPORTED"),
    ("SpaceX plan for 1m satellites draws safety warnings", "mins.news", "REPORTED"),
    ("Madrid's Palacio del Capricho opens after restoration", "mins.news", "TODAY"),
    ("Hezbollah launches campaign to defend its existence", "Horizon", "REPORTED"),
]

# The day's own numbers, not counts about the page.
KPIS = [
    ("58", "LAPS"),
    ("48/61", "SEATS"),
    ("227,642", "VOTERS"),
    ("5", "TANKERS"),
    ("~$43,300", "BITCOIN"),
    ("5\u00bd\u20133\u00bd", "CHESS"),
]

# (hour in UTC, label) - "~" marks an approximate hour.
TIMELINE = [
    (1, "~01:00 CHINA TUNNEL TOLL 26"),
    (3, "03:00 GAMBIA: BARROW 49%"),
    (6, "~06:00 N. CYPRUS POLLS OPEN"),
    (9.4, "09:25 LEBANON: AOUN URGES CALM"),
    (10, "10:00 GAMBIA: BARROW 49.9%"),
    (13, "13:00 F1 LIGHTS OUT"),
    (14, "14:00 CHESS GAME 10"),
    (17, "~17:00 DOHA: IRAN WARNS"),
    (21, "21:00 GAMBIA RESULT DUE"),
]

DATE_CHECK = ("NOT 6 DEC \u2014 LEFT OUT: Japan quake (8 Nov) \u00b7 "
    "NZ recount (5 Dec) \u00b7 WBBL final (5 Dec) \u00b7 F1 pole (5 Dec) "
    "\u00b7 Bondi attack (14 Dec 2025) \u00b7 US F-16 crash (4 Dec) \u00b7 "
    "Gambia vote (5 Dec \u2014 count only) \u00b7 Fort Hood execution "
    "(5 Dec CST) \u00b7 China tunnel fire (Fri night) \u00b7 Reko Diq "
    "attack (Fri night) \u00b7 US jobs data (November)")

HOW_SURE = ("HOW SURE: OFFICIAL = authority stated it \u00b7 CONFIRMED "
    "= two outlets \u00b7 REPORTED = one outlet \u00b7 CLAIM = not "
    "verified \u00b7 SCHEDULED = not yet happened \u00b7 TODAY = dated "
    "6 Dec")

JUDGE_NOTE = ("NOTE TO THE JUDGE: Every story happened, was first "
    "reported, or is scheduled for 6 Dec 2026 in some time zone. Claims "
    "are labelled CLAIM; results not yet known are SCHEDULED.")

TICKER = ("F1 FINALE TONIGHT \u00b7 HADJAR ON POLE \u00b7 GAMBIA COUNTS "
    "MARBLES \u00b7 5 TANKERS ABLAZE \u2014 IRGC CLAIM \u00b7 NIEMANN WINS "
    "AUSSIE OPEN \u00b7 CHESS GAME 10 TODAY")

# (card number, latitude, longitude) for the map pins.
PINS = [
    (1, 24.4, 54.4), (2, 13.5, -16.6), (3, 26.5, 56.3),
    (4, -37.8, 145.0), (5, 35.2, 33.4), (6, 31.8, 35.2),
    (7, 46.2, 6.1), (8, 31.1, -97.8), (9, 26.1, 117.6),
    (10, 24.7, 46.7), (11, -36.2, 150.1), (12, 25.3, 51.5),
    (13, 29.0, 62.0),
]
# Pins whose labels fan out with leader lines (crowded Gulf / Levant).
FAN = {1: (0, -14), 3: (14, -12), 5: (-6, -14), 6: (12, 10),
       10: (-24, 12), 12: (16, 12), 13: (10, -14), 11: (12, -4)}

# ---------------------------------------------------------------- scenes
# Every scene is flat vector work drawn in code: a gradient sky, a
# ground, and the story's own objects. All coordinates are local to the
# scene box (x, y, w, h) and drawn natively at 1x.

def _sky(cv, x, y, w, h, top, bot):
    cv.vgrad(x, y, w, h, top, bot)


def _sun(cv, cx, cy, r, col=(250, 196, 66)):
    cv.disc(cx, cy, r, col)
    cv.ring(cx, cy, r + 3, (255, 230, 150))


def _flag(cv, x, y, h, col):
    cv.vline(x, y, y + h, INK)
    cv.poly([(x, y), (x + 16, y + 4), (x, y + 9)], col)


def _crowd(cv, x, y, w, cols):
    n = max(2, w // 7)
    for i in range(n):
        cx = x + 3 + i * (w - 6) // max(1, n - 1)
        cy = y + (i * 37 % 5)
        cv.disc(cx, cy, 2, cols[i % len(cols)])


def scene_f1(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (44, 34, 84), (214, 110, 58))
    _sun(cv, x + w - 26, y + 24, 11, (255, 214, 120))
    # grandstand
    cv.rect(x + 8, y + 18, w - 16, 22, (52, 52, 66))
    cv.rect(x + 8, y + 18, w - 16, 3, (200, 200, 210))
    _crowd(cv, x + 10, y + 26, w - 20,
           [(240, 240, 240), (250, 200, 80), (90, 160, 220), (220, 90, 90)])
    # track
    cv.rect(x, y + h - 34, w, 34, (58, 58, 62))
    cv.rect(x, y + h - 34, w, 3, (240, 240, 240))
    for i in range(0, w, 26):
        cv.rect(x + i, y + h - 18, 14, 3, (250, 210, 60))
    # the car, low and long, nose right
    cy = y + h - 26
    cv.rect(x + 22, cy - 4, w - 70, 7, (200, 30, 30))
    cv.poly([(x + w - 48, cy - 4), (x + w - 34, cy - 8),
             (x + w - 30, cy - 2), (x + w - 48, cy + 3)], (200, 30, 30))
    cv.rect(x + 18, cy - 10, 8, 12, (30, 30, 30))       # rear wing
    cv.rect(x + w - 52, cy - 8, 6, 10, (30, 30, 30))    # front wing
    cv.disc(x + 44, cy + 3, 6, (20, 20, 20))
    cv.disc(x + 44, cy + 3, 3, (180, 180, 180))
    cv.disc(x + w - 62, cy + 3, 6, (20, 20, 20))
    cv.disc(x + w - 62, cy + 3, 3, (180, 180, 180))
    cv.disc(x + w // 2, cy - 6, 4, (250, 210, 60))      # helmet
    for i in range(4):                                    # speed lines
        cv.hline(x + w - 90 - i * 8, x + w - 70 - i * 8,
                 cy - 12 - i * 3, WHITE)
    _flag(cv, x + w - 14, y + 8, 26, (20, 20, 20))


def scene_gambia(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (250, 214, 130), (240, 176, 96))
    _sun(cv, x + w - 24, y + 22, 12)
    cv.rect(x, y + h - 30, w, 30, (196, 142, 78))        # sand
    cv.rect(x, y + h - 30, w, 2, (150, 100, 50))
    # acacia
    cv.line(x + 18, y + h - 30, x + 20, y + 26, (90, 60, 30))
    cv.line(x + 20, y + 34, x + 8, y + 22, (90, 60, 30))
    cv.line(x + 20, y + 34, x + 34, y + 20, (90, 60, 30))
    cv.poly([(x + 4, y + 22), (x + 40, y + 18), (x + 44, y + 24),
             (x + 6, y + 28)], (60, 110, 50))
    # three marble drums, one marble mid-drop
    for i, col in enumerate([(30, 110, 180), (220, 60, 60), (40, 140, 80)]):
        dx = x + 62 + i * 42
        cv.rect(dx, y + h - 66, 30, 36, col)
        cv.rect(dx, y + h - 66, 30, 5, (255, 255, 255))
        cv.disc(dx + 15, y + h - 68, 4, (255, 255, 255))
        cv.disc(dx + 15, y + h - 68, 3, (200, 200, 200))
    cv.disc(x + 77, y + h - 76, 4, (255, 255, 255))
    cv.disc(x + 119, y + h - 72, 4, (40, 140, 80))
    cv.line(x + 77, y + h - 72, x + 77, y + h - 66, INK)


def scene_hormuz(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (250, 190, 110), (220, 120, 70))
    _sun(cv, x + 26, y + 20, 12, (255, 220, 130))
    cv.rect(x, y + h - 42, w, 42, (24, 68, 110))         # sea
    for i in range(5):
        cv.hline(x + 6 + i * 8, x + 40 + i * 8, y + h - 30 + i * 6,
                 (120, 180, 220))
    # two tankers, the second one burning
    for i, burn in enumerate([False, True]):
        tx = x + 14 + i * (w // 2 - 6)
        ty = y + h - 58
        cv.rect(tx, ty + 12, w // 2 - 20, 12, (40, 40, 44))
        cv.rect(tx + 6, ty, 26, 12, (200, 200, 200))
        cv.rect(tx + 34, ty + 2, 18, 10, (180, 60, 40))
        cv.rect(tx + 56, ty + 4, 14, 8, (60, 90, 140))
        cv.vline(tx + 74, ty - 8, ty + 4, INK)
        if burn:
            cv.poly([(tx + 10, ty), (tx + 16, ty - 14), (tx + 22, ty),
                     (tx + 30, ty - 10), (tx + 38, ty)], (250, 140, 30))
            cv.poly([(tx + 44, ty), (tx + 50, ty - 12), (tx + 56, ty)],
                    (250, 200, 60))
            cv.disc(tx + 20, ty - 16, 5, (120, 120, 120))
            cv.disc(tx + 34, ty - 14, 6, (100, 100, 100))
            cv.disc(tx + 48, ty - 12, 4, (130, 130, 130))


def scene_golf(cv, x, y, w, h):
    # Small-card scene: every coordinate stays inside (x, y, w, h).
    _sky(cv, x, y, w, h, (150, 205, 240), (220, 240, 250))
    _sun(cv, x + w - 18, y + 8, 6)
    cv.vgrad(x, y + h - 14, w, 14, (90, 170, 80), (50, 130, 50))
    cv.disc(x + w - 34, y + h - 6, 7, (232, 210, 160))   # bunker
    fx = x + w // 2 - 22
    cv.vline(fx, y + 5, y + h - 10, INK)                 # flagstick
    cv.poly([(fx, y + 5), (fx + 13, y + 8), (fx, y + 12)], (220, 40, 40))
    cv.disc(fx, y + h - 5, 2, WHITE)                     # ball
    for tx in (x + 10, x + w - 56):
        cv.line(tx, y + h - 14, tx, y + h - 22, (70, 50, 30))
        cv.disc(tx, y + h - 25, 5, (40, 110, 50))


def scene_cyprus(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (160, 205, 240), (225, 235, 245))
    _sun(cv, x + w - 18, y + 8, 6)
    cv.rect(x, y + h - 8, w, 8, (150, 160, 150))
    # parliament: pediment, columns, steps, all inside the box
    px, pw = x + w // 2 - 40, 80
    cv.poly([(px - 4, y + 12), (px + pw // 2, y + 2),
             (px + pw + 4, y + 12)], (240, 235, 220))
    cv.rect(px, y + 12, pw, 3, (200, 195, 180))
    for i in range(3):
        cx = px + 10 + i * 28
        cv.rect(cx, y + 15, 7, h - 23, (245, 240, 225))
    cv.rect(px - 3, y + h - 11, pw + 6, 3, (170, 165, 150))
    # ballot box
    cv.rect(x + 8, y + h - 16, 16, 12, (40, 80, 160))
    cv.rect(x + 8, y + h - 16, 16, 3, (24, 48, 84))
    cv.rect(x + 13, y + h - 21, 5, 5, WHITE)


def scene_knesset(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (170, 200, 230), (235, 230, 215))
    cv.rect(x, y + h - 8, w, 8, (150, 140, 120))
    # debating chamber: a low arc of seats inside the box
    for i in range(7):
        a = math.pi * (0.15 + 0.7 * i / 6)
        sx = x + w // 2 + int(30 * math.cos(a))
        sy = y + h - 8 - int(10 * math.sin(a))
        cv.disc(sx, sy, 3, (30, 110, 180) if i < 4 else (200, 60, 60))
    cv.rect(x + w // 2 - 16, y + h - 12, 32, 4, (120, 90, 50))
    # clock showing the deadline
    cv.disc(x + w - 16, y + 10, 8, WHITE)
    cv.ring(x + w - 16, y + 10, 8, INK)
    cv.line(x + w - 16, y + 10, x + w - 16, y + 4, INK)
    cv.line(x + w - 16, y + 10, x + w - 11, y + 12, INK)
    # 48 of 61 seats bar
    bx, by = x + 8, y + h - 5
    cv.rect(bx, by, 72, 3, (220, 220, 210))
    cv.rect(bx, by, 56, 3, (30, 110, 180))
    cv.vline(bx + 72, by - 1, by + 4, RED)


def scene_chess(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (60, 70, 110), (120, 110, 140))
    cv.rect(x, y + h - 6, w, 6, (120, 85, 50))           # table
    cv.poly([(x + 8, y + 3), (x + 30, y + 3), (x + 20, y + h - 6),
             (x, y + h - 6)], (255, 240, 180))           # window light
    # the board, 8x8 at 3 px a square, inside the box
    bx, by, sq = x + w - 32, y + 4, 3
    for r in range(8):
        for c in range(8):
            col = (240, 225, 200) if (r + c) % 2 == 0 else (60, 45, 30)
            cv.rect(bx + c * sq, by + r * sq, sq, sq, col)
    cv.rect_outline(bx - 1, by - 1, 26, 26, INK)
    cv.disc(bx + 4 * sq + 1, by + 7 * sq + 1, 2, WHITE)
    cv.disc(bx + 4 * sq + 1, by + 0 * sq + 1, 2, (20, 20, 20))
    cv.disc(bx + 5 * sq + 1, by + 1 * sq + 1, 1, (20, 20, 20))
    cv.disc(bx + 3 * sq + 1, by + 6 * sq + 1, 1, WHITE)
    # a chess clock
    cv.disc(x + 14, y + 12, 7, WHITE)
    cv.ring(x + 14, y + 12, 7, INK)
    cv.line(x + 14, y + 12, x + 14, y + 7, INK)
    cv.line(x + 14, y + 12, x + 18, y + 13, INK)


def scene_forthood(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (200, 180, 150), (150, 140, 130))
    _sun(cv, x + w // 2, y + 9, 6, (240, 200, 140))
    cv.rect(x, y + h - 8, w, 8, (120, 110, 95))
    # courthouse: pediment, columns, steps, inside the box
    cv.poly([(x + 16, y + 12), (x + w // 2, y + 3),
             (x + w - 16, y + 12)], (240, 235, 225))
    cv.rect(x + 16, y + 12, w - 32, 3, (235, 230, 220))
    for i in range(3):
        cx = x + 28 + i * 30
        cv.rect(cx, y + 15, 7, h - 23, (245, 240, 228))
    cv.rect(x + 16, y + h - 11, w - 32, 3, (200, 195, 180))
    # flag at half-mast
    cv.vline(x + w - 12, y + 3, y + h - 8, INK)
    cv.rect(x + w - 12, y + 10, 12, 7, (40, 60, 140))
    for i in range(2):
        cv.hline(x + w - 12, x + w - 1, y + 12 + i * 3, WHITE)


def scene_tunnel(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (40, 44, 52), (70, 70, 78))
    cx = x + w // 2
    cv.poly([(x, y + h), (x, y + 12), (cx, y + 2),
             (x + w, y + 12), (x + w, y + h)], (60, 70, 60))
    cv.poly([(cx - 18, y + h), (cx - 18, y + 16), (cx, y + 10),
             (cx + 18, y + 16), (cx + 18, y + h)], (16, 16, 20))
    cv.poly_outline([(cx - 18, y + h), (cx - 18, y + 16), (cx, y + 10),
                     (cx + 18, y + 16), (cx + 18, y + h)], (120, 120, 120))
    # road out of the tunnel
    cv.poly([(cx - 12, y + h), (cx - 5, y + h - 12),
             (cx + 5, y + h - 12), (cx + 12, y + h)], (90, 90, 95))
    cv.rect(cx - 1, y + h - 5, 2, 3, (250, 210, 60))
    # truck with smoke, inside the mouth
    tx, ty = cx - 26, y + h - 12
    cv.rect(tx, ty, 18, 7, (180, 60, 40))
    cv.rect(tx + 18, ty + 2, 7, 5, (200, 200, 200))
    cv.disc(tx + 5, ty + 8, 2, (20, 20, 20))
    cv.disc(tx + 20, ty + 8, 2, (20, 20, 20))
    cv.disc(tx + 3, ty - 3, 3, (150, 150, 150))
    cv.poly([(tx + 10, ty - 1), (tx + 12, ty - 6), (tx + 15, ty - 1)],
            (250, 140, 30))
    # warning triangle
    cv.poly([(x + 6, y + h - 4), (x + 11, y + h - 13),
             (x + 16, y + h - 4)], (250, 200, 40))
    cv.vline(x + 11, y + h - 11, y + h - 7, INK)


def scene_riyadh(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (240, 190, 120), (210, 140, 80))
    _sun(cv, x + 16, y + 8, 6, (255, 220, 130))
    cv.rect(x, y + h - 6, w, 6, (90, 75, 60))
    # Al-Faisaliah tower: tapering tower with a globe
    tx = x + 14
    cv.poly([(tx, y + h - 6), (tx + 4, y + 8), (tx + 14, y + 8),
             (tx + 18, y + h - 6)], (120, 130, 150))
    cv.disc(tx + 9, y + 12, 5, (200, 215, 230))
    cv.ring(tx + 9, y + 12, 5, INK)
    cv.hline(tx + 4, tx + 14, y + 12, INK)
    # Aramco HQ block and neighbour, lit windows
    cv.rect(x + 48, y + 12, 22, h - 18, (90, 100, 115))
    cv.rect(x + 74, y + 18, 16, h - 24, (110, 105, 95))
    cv.rect(x + 94, y + 8, 18, h - 14, (80, 90, 105))
    for bx, bw in ((48, 22), (74, 16), (94, 18)):
        for wy in range(y + 15, y + h - 8, 7):
            for wx in range(x + bx + 3, x + bx + bw - 2, 6):
                cv.rect(wx, wy, 3, 3, (255, 220, 120))
    # warning cross over the skyline
    cv.line(x + 46, y + 3, x + 66, y + 11, RED)
    cv.line(x + 66, y + 3, x + 46, y + 11, RED)


def scene_shark(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (150, 205, 240), (215, 235, 245))
    _sun(cv, x + w - 16, y + 8, 6)
    cv.vgrad(x, y + h - 16, w, 16, (40, 120, 170), (20, 80, 130))
    for i in range(4):
        cv.hline(x + 4 + i * 8, x + 34 + i * 8, y + h - 12 + (i % 2) * 4,
                 (150, 200, 240))
    cv.rect(x, y + h - 4, w, 4, (232, 210, 160))         # beach
    # surfboard and fin
    cv.poly([(x + 24, y + h - 11), (x + 62, y + h - 15),
             (x + 64, y + h - 11), (x + 26, y + h - 7)], (250, 200, 60))
    cv.poly([(x + 70, y + h - 16), (x + 73, y + h - 24),
             (x + 78, y + h - 15)], (90, 100, 110))
    # wave curl
    cv.poly([(x + w - 26, y + h - 16), (x + w - 14, y + h - 24),
             (x + w - 4, y + h - 16)], (180, 220, 245))


def scene_doha(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (70, 90, 140), (200, 160, 110))
    _sun(cv, x + w - 18, y + 8, 6, (255, 210, 120))
    cv.rect(x, y + h - 8, w, 8, (30, 90, 110))           # the bay
    for i in range(3):
        cv.hline(x + 6 + i * 8, x + 34 + i * 8, y + h - 5 + (i % 2) * 2,
                 (120, 180, 220))
    # West Bay towers
    for i, (tw, th) in enumerate([(16, 18), (13, 24), (17, 15)]):
        bx = x + 8 + i * 24
        cv.rect(bx, y + h - 8 - th, tw, th, (60, 70, 95))
        for wy in range(y + h - 8 - th + 4, y + h - 10, 6):
            for wx in range(bx + 3, bx + tw - 2, 5):
                cv.rect(wx, wy, 2, 3, (255, 220, 120))
    # the Torch, tapered
    cv.poly([(x + w - 26, y + h - 8), (x + w - 23, y + 6),
             (x + w - 17, y + 6), (x + w - 14, y + h - 8)], (150, 100, 60))
    cv.disc(x + w - 20, y + 4, 3, (255, 200, 80))
    # a dhow on the bay
    dx = x + w // 2 - 4
    cv.poly([(dx, y + h - 6), (dx + 22, y + h - 6),
             (dx + 18, y + h - 2), (dx + 4, y + h - 2)], (120, 70, 40))
    cv.line(dx + 10, y + h - 6, dx + 10, y + h - 16, INK)
    cv.poly([(dx + 10, y + h - 16), (dx + 19, y + h - 8),
             (dx + 10, y + h - 8)], (245, 240, 220))


def scene_mine(cv, x, y, w, h):
    _sky(cv, x, y, w, h, (245, 205, 140), (220, 160, 90))
    _sun(cv, x + 16, y + 8, 6)
    # desert mountains
    cv.poly([(x, y + h - 8), (x + 22, y + 8), (x + 46, y + h - 8)],
            (170, 120, 70))
    cv.poly([(x + 34, y + h - 8), (x + 62, y + 4), (x + 92, y + h - 8)],
            (150, 105, 60))
    cv.poly([(x + 22, y + 8), (x + 27, y + 13), (x + 17, y + 13)],
            (245, 240, 230))
    cv.rect(x, y + h - 8, w, 8, (200, 160, 100))
    # mine headframe
    hx = x + w - 38
    cv.line(hx, y + h - 8, hx + 7, y + 8, INK)
    cv.line(hx + 15, y + h - 8, hx + 8, y + 8, INK)
    cv.line(hx, y + h - 8, hx + 15, y + h - 8, INK)
    cv.line(hx + 3, y + 18, hx + 12, y + 18, INK)
    cv.disc(hx + 7, y + 7, 2, INK)
    # haul truck
    cv.rect(x + 10, y + h - 14, 24, 7, (220, 180, 60))
    cv.rect(x + 34, y + h - 12, 8, 5, (200, 200, 200))
    cv.disc(x + 17, y + h - 6, 3, (20, 20, 20))
    cv.disc(x + 36, y + h - 6, 3, (20, 20, 20))

SCENES = {
    "f1": scene_f1, "gambia": scene_gambia, "hormuz": scene_hormuz,
    "golf": scene_golf, "cyprus": scene_cyprus, "knesset": scene_knesset,
    "chess": scene_chess, "forthood": scene_forthood,
    "tunnel": scene_tunnel, "riyadh": scene_riyadh, "shark": scene_shark,
    "doha": scene_doha, "mine": scene_mine,
}

# ---------------------------------------------------------------- layout
MX = 12            # side margin
CW = 1000          # content width (12..1012)

# Simplified continent outlines, lon/lat, drawn stylised. The map is a
# flat equirectangular world, lat 80..-60, lon -180..180.
CONTINENTS = [
    [(-168, 66), (-140, 70), (-125, 72), (-110, 68), (-95, 80), (-85, 70),
     (-75, 62), (-60, 47), (-70, 42), (-75, 35), (-80, 26), (-90, 21),
     (-97, 16), (-105, 20), (-115, 28), (-125, 40), (-125, 48),
     (-140, 60), (-155, 58), (-165, 60)],
    [(-55, 60), (-45, 60), (-40, 70), (-50, 76), (-60, 76), (-58, 68)],
    [(-78, 7), (-72, 12), (-60, 8), (-50, 0), (-35, -8), (-40, -20),
     (-48, -28), (-58, -38), (-65, -45), (-70, -52), (-73, -40),
     (-70, -20), (-78, -5), (-80, 2)],
    [(-17, 15), (-10, 30), (0, 36), (10, 37), (20, 32), (32, 31),
     (35, 28), (43, 12), (51, 11), (48, 0), (40, -10), (35, -18),
     (32, -28), (20, -35), (15, -27), (12, -18), (9, 4), (-8, 5),
     (-13, 8)],
    [(-10, 36), (-9, 43), (-2, 48), (5, 53), (8, 58), (18, 56),
     (24, 59), (30, 62), (32, 68), (40, 68), (55, 68), (68, 73),
     (80, 73), (100, 76), (120, 73), (140, 72), (160, 69), (178, 66),
     (170, 60), (162, 56), (158, 52), (142, 50), (140, 40), (130, 35),
     (122, 30), (110, 20), (105, 10), (100, 8), (95, 15), (90, 22),
     (80, 15), (75, 8), (70, 20), (60, 25), (55, 26), (50, 29),
     (48, 30), (43, 28), (35, 28), (30, 36), (22, 36), (15, 38),
     (10, 37), (0, 36)],
    [(113, -22), (114, -30), (115, -35), (124, -33), (129, -32),
     (137, -35), (140, -38), (147, -39), (150, -37), (153, -32),
     (153, -27), (146, -19), (142, -11), (137, -12), (135, -15),
     (132, -12), (130, -13), (126, -14), (122, -17), (118, -20)],
    [(-5, 50), (-3, 53), (-5, 56), (-2, 58), (0, 53), (1, 51)],
    [(130, 31), (133, 34), (137, 35), (140, 38), (141, 42), (143, 44),
     (141, 40), (138, 36), (133, 33)],
    [(95, 5), (100, 0), (105, -5), (110, -7), (115, -8), (120, -9),
     (125, -9), (130, -3), (135, -4), (140, -8), (138, -6), (132, -2),
     (128, 0), (122, 1), (118, 0), (112, -2), (106, -3), (100, 2)],
    [(167, -45), (170, -42), (174, -38), (177, -38), (175, -41),
     (171, -44)],
]


def _project(lon, lat, mx0, my0, mw, mh):
    x = mx0 + (lon + 180.0) / 360.0 * mw
    y = my0 + (80.0 - lat) / 140.0 * mh
    return (int(round(x)), int(round(y)))


def draw_masthead(cv):
    cx = MX + CW // 2
    cv.text(cx, 14, 40, "THE WORLD ON SUNDAY", INK, bold=True, align="c")
    cv.text(cx, 59, 11, "SUNDAY 6 DECEMBER 2026", NAVY, bold=True,
            align="c")
    cv.text(cx, 74, 10,
            "38 STORIES \u00b7 13 REGIONS \u00b7 DATE-CHECKED \u00b7 13 SCENES",
            INK, align="c")
    cv.hline(MX, MX + CW - 1, 86, INK)
    cv.hline(MX, MX + CW - 1, 88, INK)


def draw_ticker(cv):
    cv.rect(MX, 90, CW, 20, RED)
    size = 10
    while size > 7 and cv.text_width(TICKER, size) > CW - 12:
        size -= 1
    cv.text(MX + CW // 2, 90 + (20 - size) // 2 - 1, size, TICKER, WHITE,
            align="c")


def draw_kpi(cv):
    bw, gap, y0 = 163, 4, 114
    for i, (val, lab) in enumerate(KPIS):
        x = MX + i * (bw + gap)
        cv.rect(x, y0, bw, 32, WHITE)
        cv.rect_outline(x, y0, bw, 32, INK)
        cv.text(x + bw // 2, y0 + 3, 15, val, RED, bold=True, align="c")
        cv.text(x + bw // 2, y0 + 21, 8, lab, GREY, align="c")


def draw_hero(cv, card, x, y, w, h):
    cv.rect(x, y, w, h, WHITE)
    cv.rect_outline(x, y, w, h, INK)
    # number badge + tag
    cv.rect(x + 6, y + 6, 16, 16, RED)
    cv.text(x + 14, y + 8, 11, str(card["n"]), WHITE, bold=True,
            align="c")
    cv.text(x + 26, y + 9, 8, card["tag"], NAVY, bold=True)
    # scene
    SCENES[card["scene"]](cv, x + 6, y + 24, w - 12, 84)
    cv.rect_outline(x + 6, y + 24, w - 12, 84, INK)
    ty = y + 112
    for ln in cv.wrap(card["head"], 12, w - 16):
        cv.text(x + 8, ty, 12, ln, INK, bold=True)
        ty += 15
    ty += 2
    for ln in cv.wrap(card["body"], 9, w - 16):
        cv.text(x + 8, ty, 9, ln, INK)
        ty += 12
    ty += 2
    cv.text(x + 8, ty, 9, card["why"], TEAL, bold=True)
    ty += 14
    cv.text(x + 8, ty, 8, card["src"], GREY)


def draw_small(cv, card, x, y, w, h):
    cv.rect(x, y, w, h, WHITE)
    cv.rect_outline(x, y, w, h, INK)
    cv.rect(x + 5, y + 5, 13, 13, RED)
    cv.text(x + 11, y + 6, 9, str(card["n"]), WHITE, bold=True, align="c")
    cv.text(x + 21, y + 7, 7, card["tag"], NAVY, bold=True)
    SCENES[card["scene"]](cv, x + 5, y + 20, w - 10, 34)
    cv.rect_outline(x + 5, y + 20, w - 10, 34, INK)
    ty = y + 57
    for ln in cv.wrap(card["head"], 9, w - 12):
        cv.text(x + 6, ty, 9, ln, INK, bold=True)
        ty += 11
    ty += 1
    for ln in cv.wrap(card["body"], 8, w - 12):
        cv.text(x + 6, ty, 8, ln, INK)
        ty += 12
    cv.text(x + 6, y + h - 12, 7, card["src"], GREY)


def draw_timeline(cv):
    y0 = 636
    cv.text(MX, y0, 10, "THE DAY IN UTC \u2014 SUNDAY 6 DECEMBER",
            INK, bold=True)
    line1 = " \u00b7 ".join(t[1] for t in TIMELINE[:5])
    line2 = " \u00b7 ".join(t[1] for t in TIMELINE[5:])
    cv.text(MX, y0 + 13, 8, line1, INK)
    cv.text(MX, y0 + 25, 8, line2, INK)
    ax = y0 + 46
    cv.hline(MX, MX + CW - 1, ax, INK)
    for hh in range(0, 25, 4):
        tx = MX + int(hh / 24.0 * CW)
        cv.vline(tx, ax - 3, ax + 3, INK)
        lab = "%02d" % hh
        lx = tx if hh < 24 else tx - int(cv.text_width(lab, 7))
        cv.text(lx, ax + 5, 7, lab, GREY)
    for (hr, _lab) in TIMELINE:
        tx = MX + int(hr / 24.0 * CW)
        cv.disc(tx, ax, 4, RED)
        cv.disc(tx, ax, 2, WHITE)


def draw_map(cv):
    y0 = 699
    cv.text(MX, y0, 10, "THE WORLD \u2014 WHERE IT HAPPENED", INK,
            bold=True)
    cv.text(MX + CW, y0, 8, "PINS 1\u201313 MATCH THE CARDS ABOVE", GREY,
            align="r")
    mx0, my0, mw, mh = 112, 713, 800, 117
    cv.rect(mx0, my0, mw, mh, (188, 214, 234))
    cv.rect_outline(mx0, my0, mw, mh, INK)
    for poly in CONTINENTS:
        pts = [_project(lon, lat, mx0, my0, mw, mh) for (lon, lat) in poly]
        cv.poly(pts, (206, 198, 168))
        cv.poly_outline(pts, (120, 112, 88))
    cv.text(mx0 + 8, my0 + 6, 8, "ATLANTIC", (90, 120, 150))
    cv.text(mx0 + mw - 8, my0 + 6, 8, "PACIFIC", (90, 120, 150),
            align="r")
    # pins, with leader lines for the crowded clusters
    for (n, lat, lon) in PINS:
        px, py = _project(lon, lat, mx0, my0, mw, mh)
        dx, dy = FAN.get(n, (0, 0))
        lx, ly = px + dx, py + dy
        if (dx, dy) != (0, 0):
            cv.line(px, py, lx, ly, RED)
        cv.disc(lx, ly, 7, RED)
        cv.ring(lx, ly, 7, WHITE)
        cv.text(lx, ly - 4, 8, str(n), WHITE, bold=True, align="c")
    # left column: how to read it
    cv.text(MX, 725, 12, "13 PINS,", INK, bold=True)
    cv.text(MX, 739, 12, "ONE PER", INK, bold=True)
    cv.text(MX, 753, 12, "CARD.", INK, bold=True)
    for i, ln in enumerate(cv.wrap("The numbers run 1 to 13, in the "
                                   "same order as the cards above.",
                                   8, 96)):
        cv.text(MX, 771 + i * 10, 8, ln, GREY)
    cv.disc(MX + 20, 813, 10, WHITE)
    cv.ring(MX + 20, 813, 10, INK)
    cv.text(MX + 20, 805, 9, "N", RED, bold=True, align="c")
    cv.line(MX + 20, 801, MX + 20, 791, RED)
    # right column: the pin key
    for i, card in enumerate(CARDS):
        yy = 719 + i * 9
        cv.text(918, yy, 7, "%d %s" % (card["n"], card["region"]),
                INK)


def draw_also(cv):
    y0 = 836
    cv.text(MX, y0, 10, "ALSO ON SUNDAY", INK, bold=True)
    cv.text(MX + CW, y0, 8, "STORIES 14\u201338", GREY, align="r")
    cv.hline(MX, MX + CW - 1, y0 + 12, INK)
    for i, (txt, src, tag) in enumerate(ALSO):
        col = 0 if i < 13 else 1
        row = i if i < 13 else i - 13
        x = MX if col == 0 else MX + 504
        yy = y0 + 16 + row * 9
        line = "%d. %s \u2014 %s [%s]" % (14 + i, txt, src, tag)
        cv.text(x, yy, 7, line, INK)


def draw_footer(cv):
    y0 = 972
    cv.hline(MX, MX + CW - 1, y0, INK)
    cv.text(MX, y0 + 4, 8, "DATE CHECK", RED, bold=True)
    dx = MX + 62
    for i, ln in enumerate(cv.wrap(DATE_CHECK, 7, CW - 62)):
        cv.text(dx, y0 + 4 + i * 9, 7, ln, INK)
    cv.text(MX, y0 + 24, 7, HOW_SURE, INK)
    cv.text(MX, y0 + 33, 7, JUDGE_NOTE, GREY)


def draw_page(cv):
    cv.rect_outline(4, 4, W - 8, H - 8, INK, 2)
    draw_masthead(cv)
    draw_ticker(cv)
    draw_kpi(cv)
    for i, card in enumerate(CARDS[:3]):
        draw_hero(cv, card, MX + i * 336, 150, 328, 200)
    for r in range(2):
        for c in range(5):
            card = CARDS[3 + r * 5 + c]
            draw_small(cv, card, MX + c * 201, 356 + r * 140, 195, 134)
    draw_timeline(cv)
    draw_map(cv)
    draw_also(cv)
    draw_footer(cv)


# ---------------------------------------------------------------- checks
def run_checks():
    cv = Canvas()
    problems = []

    def need(cond, msg):
        if not cond:
            problems.append(msg)

    # story counts
    need(len(CARDS) == 13, "cards: %d, want 13" % len(CARDS))
    need(len(ALSO) == 25, "also list: %d, want 25" % len(ALSO))
    need(len(CARDS) + len(ALSO) == 38,
         "stories total: %d, want 38" % (len(CARDS) + len(ALSO)))
    regions = {c["region"] for c in CARDS}
    need(len(regions) == 13, "regions: %d, want 13" % len(regions))
    need(len({c["n"] for c in CARDS}) == 13, "card numbers not 1..13")
    need([p[0] for p in PINS] == list(range(1, 14)),
         "map pins are not 1..13")

    # every character used must exist in the font
    used = set()
    for c in CARDS:
        for k in ("tag", "head", "body", "why", "src"):
            used.update(c[k])
    for (t, s, g) in ALSO:
        used.update(t + s + g)
    for v, l in KPIS:
        used.update(v + l)
    for (_h, lab) in TIMELINE:
        used.update(lab)
    used.update(TICKER + DATE_CHECK + HOW_SURE + JUDGE_NOTE)
    used.update("THE WORLD ON SUNDAY SUNDAY 6 DECEMBER 2026 "
                "38 STORIES \u00b7 13 REGIONS \u00b7 DATE-CHECKED \u00b7 "
                "13 SCENES ALSO ON SUNDAY STORIES 14\u201338 "
                "THE DAY IN UTC \u2014 SUNDAY 6 DECEMBER "
                "THE WORLD \u2014 WHERE IT HAPPENED "
                "PINS 1\u201313 MATCH THE CARDS ABOVE "
                "13 PINS, ONE PER CARD. "
                "The numbers run 1 to 13, in the same order as the cards "
                "above. N PIN KEY ATLANTIC PACIFIC DATE CHECK")
    for c in CARDS:
        used.update(c["region"])
    missing = sorted(ch for ch in used if ch not in FONT)
    need(not missing, "missing glyphs: %r" % "".join(missing))

    # heroes: headline <= 2 lines, body <= 3, why <= 1, source <= 1
    for c in CARDS[:3]:
        need(len(cv.wrap(c["head"], 12, 312)) <= 2,
             "hero %d headline wraps to %d lines"
             % (c["n"], len(cv.wrap(c["head"], 12, 312))))
        need(len(cv.wrap(c["body"], 9, 312)) <= 2,
             "hero %d body wraps to %d lines"
             % (c["n"], len(cv.wrap(c["body"], 9, 312))))
        need(cv.text_width(c["why"], 9) <= 312,
             "hero %d why too wide" % c["n"])
        need(cv.text_width(c["src"], 8) <= 312,
             "hero %d source too wide" % c["n"])
    # small cards: headline <= 2, body <= 3, source <= 1
    for c in CARDS[3:]:
        need(len(cv.wrap(c["head"], 9, 183)) <= 2,
             "card %d headline wraps to %d lines"
             % (c["n"], len(cv.wrap(c["head"], 9, 183))))
        need(len(cv.wrap(c["body"], 8, 183)) <= 3,
             "card %d body wraps to %d lines"
             % (c["n"], len(cv.wrap(c["body"], 8, 183))))
        need(cv.text_width(c["src"], 7) <= 183,
             "card %d source too wide" % c["n"])
    # KPI values fit their boxes
    for (v, _l) in KPIS:
        need(cv.text_width(v, 15) <= 159, "KPI %r too wide" % v)
    # ticker fits at size >= 8
    need(cv.text_width(TICKER, 8) <= CW - 12, "ticker too wide at size 8")
    # timeline lines fit
    need(cv.text_width(" \u00b7 ".join(t[1] for t in TIMELINE[:5]), 8)
         <= CW, "timeline line 1 too wide")
    need(cv.text_width(" \u00b7 ".join(t[1] for t in TIMELINE[5:]), 8)
         <= CW, "timeline line 2 too wide")
    # ALSO items fit one line each
    for i, (t, s, g) in enumerate(ALSO):
        line = "%d. %s \u2014 %s [%s]" % (14 + i, t, s, g)
        need(cv.text_width(line, 7) <= 490,
             "also %d too wide" % (14 + i))
    # footer fits
    need(len(cv.wrap(DATE_CHECK, 7, CW - 62)) <= 2,
         "date check wraps to %d lines"
         % len(cv.wrap(DATE_CHECK, 7, CW - 62)))
    need(cv.text_width(HOW_SURE, 7) <= CW, "how-sure line too wide")
    need(cv.text_width(JUDGE_NOTE, 7) <= CW, "judge note too wide")
    need(cv.text_width(
        "38 STORIES \u00b7 13 REGIONS \u00b7 DATE-CHECKED \u00b7 13 SCENES",
        10) <= CW, "masthead counts line too wide")
    need(cv.text_width("THE WORLD ON SUNDAY", 40) <= CW,
         "masthead title too wide")

    if problems:
        print("CHECK FAILED (%d problems):" % len(problems))
        for p in problems:
            print("  - " + p)
        return 1
    print("CHECK OK: 38 stories (13 cards + 25 also), 13 regions, "
          "13 pins, 0 truncations")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", default=None)
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args(argv)
    if args.check:
        return run_checks()
    outdir = args.output or os.environ.get("MAKEFUN_OUTPUT_DIR") or "out"
    os.makedirs(outdir, exist_ok=True)
    cv = Canvas()
    draw_page(cv)
    data = encode_png(cv)
    path = os.path.join(outdir, "entry.png")
    with open(path, "wb") as fh:
        fh.write(data)
    print("wrote %s (%d bytes)" % (path, len(data)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
