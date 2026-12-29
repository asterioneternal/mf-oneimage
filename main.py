#!/usr/bin/env python3
"""One Image: The Cat Who Definitely Didn't Touch the Sofa.

Pure-stdlib (zlib/struct) painter that renders a 1024x1024 PNG:
a ginger cat wearing total innocence beside a sofa that is screaming
the truth - claw tears, a cat-shaped dent, fur everywhere, and a
toppled cushion on the floor.
"""
import math
import struct
import zlib
from pathlib import Path

OUT = Path("/output/entry.png")
S = 2048          # supersampled canvas (final downsample to 1024)
W = H = S


def mix(c1, c2, t):
    return tuple(int(round(a + (b - a) * t)) for a, b in zip(c1, c2))


class Canvas:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.buf = bytearray(w * h * 3)

    def px(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.buf[i] = c[0]
            self.buf[i + 1] = c[1]
            self.buf[i + 2] = c[2]

    def get(self, x, y):
        i = (y * self.w + x) * 3
        return self.buf[i], self.buf[i + 1], self.buf[i + 2]

    def blend(self, x, y, c, a):
        if 0 <= x < self.w and 0 <= y < self.h and a > 0:
            i = (y * self.w + x) * 3
            self.buf[i] = int(self.buf[i] * (1 - a) + c[0] * a)
            self.buf[i + 1] = int(self.buf[i + 1] * (1 - a) + c[1] * a)
            self.buf[i + 2] = int(self.buf[i + 2] * (1 - a) + c[2] * a)

    # ---- primitives (all take colors, draw in painter order) ----
    def rect(self, x0, y0, x1, y1, c, r=0):
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        for y in range(max(0, y0), min(self.h, y1 + 1)):
            row = y * self.w * 3
            xs = max(0, x0)
            xe = min(self.w - 1, x1)
            seg = bytes(c) * (xe - xs + 1)
            self.buf[row + xs * 3: row + (xe + 1) * 3] = seg

    def ellipse(self, cx, cy, rx, ry, c):
        cx, cy, rx, ry = int(cx), int(cy), int(rx), int(ry)
        if rx <= 0 or ry <= 0:
            return
        for y in range(max(0, cy - ry), min(self.h, cy + ry + 1)):
            dy = (y - cy) / ry
            k = 1 - dy * dy
            if k <= 0:
                continue
            half = rx * math.sqrt(k)
            xs = max(0, int(cx - half))
            xe = min(self.w - 1, int(cx + half))
            row = y * self.w * 3
            self.buf[row + xs * 3: row + (xe + 1) * 3] = bytes(c) * (xe - xs + 1)

    def poly(self, pts, c):
        n = len(pts)
        ys = [p[1] for p in pts]
        y0 = max(0, int(math.floor(min(ys))))
        y1 = min(self.h - 1, int(math.ceil(max(ys))))
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                ax, ay = pts[i]
                bx, by = pts[(i + 1) % n]
                if (ay <= yc < by) or (by <= yc < ay):
                    xs.append(ax + (yc - ay) / (by - ay) * (bx - ax))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                a = max(0, int(math.ceil(xs[j] - 0.5)))
                b = min(self.w - 1, int(math.floor(xs[j + 1] - 0.5)))
                if b < a:
                    continue
                row = y * self.w * 3
                self.buf[row + a * 3: row + (b + 1) * 3] = bytes(c) * (b - a + 1)

    def glow(self, cx, cy, r, c, amax=0.5):
        x0 = max(0, int(cx - r)); x1 = min(self.w - 1, int(cx + r))
        y0 = max(0, int(cy - r)); y1 = min(self.h - 1, int(cy + r))
        r2 = r * r
        for y in range(y0, y1 + 1):
            dy2 = (y - cy) ** 2
            row = y * self.w * 3
            for x in range(x0, x1 + 1):
                d2 = (x - cx) ** 2 + dy2
                if d2 < r2:
                    a = amax * (1 - d2 / r2) ** 2
                    i = row + x * 3
                    self.buf[i] = int(self.buf[i] * (1 - a) + c[0] * a)
                    self.buf[i + 1] = int(self.buf[i + 1] * (1 - a) + c[1] * a)
                    self.buf[i + 2] = int(self.buf[i + 2] * (1 - a) + c[2] * a)

    def shadow(self, cx, cy, rx, ry, a=0.35):
        for y in range(max(0, int(cy - ry)), min(self.h, int(cy + ry) + 1)):
            dy = (y - cy) / ry
            k = 1 - dy * dy
            if k <= 0:
                continue
            half = rx * math.sqrt(k)
            for x in range(max(0, int(cx - half)), min(self.w - 1, int(cx + half)) + 1):
                self.blend(x, y, (110, 78, 52), a)

    def tuft(self, cx, cy, ln, ang, c, thick=3, alpha=1.0):
        """A drifting fur tuft: a curved stroke with a lighter core."""
        steps = int(ln / 2)
        for i in range(steps):
            t = i / max(1, steps - 1)
            a = ang + 0.9 * t
            x = cx + math.cos(a) * ln * t
            y = cy + math.sin(a) * ln * t * 0.6
            r = thick * (1 - 0.4 * t)
            for dx in range(-int(r), int(r) + 1):
                self.blend(int(x) + dx, int(y), c, alpha)
                if abs(dx) < r * 0.5:
                    self.blend(int(x) + dx, int(y), (252, 240, 214), alpha * 0.8)

    def save(self, path, final=1024):
        f = S // final
        ow, oh = final, final
        raw = bytearray()
        for y in range(oh):
            raw.append(0)
            for x in range(ow):
                r = g = b = 0
                for sy in range(f):
                    for sx in range(f):
                        i = ((y * f + sy) * self.w + x * f + sx) * 3
                        r += self.buf[i]; g += self.buf[i + 1]; b += self.buf[i + 2]
                n = f * f
                raw += bytes((r // n, g // n, b // n))
        def chunk(tag, data):
            c = tag + data
            return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c))
        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", struct.pack(">IIBBBBB", ow, oh, 8, 2, 0, 0, 0))
               + chunk(b"IDAT", zlib.compress(bytes(raw), 6))
               + chunk(b"IEND", b""))
        Path(path).write_bytes(png)


# ---------------- palette ----------------
WALL_T = (243, 229, 206)
WALL_B = (226, 203, 170)
FLOOR = (196, 149, 105)
FLOOR_D = (172, 124, 84)
SOFA = (86, 124, 118)          # deep teal sofa
SOFA_HI = (104, 146, 139)
SOFA_D = (66, 99, 94)
SOFA_DD = (52, 80, 76)
CUSHION = (222, 176, 96)       # mustard seat cushions
CUSHION_D = (198, 152, 78)
STUFF = (246, 241, 228)        # stuffing white
FUR = (240, 214, 172)          # ginger fur tufts
CAT = (222, 150, 84)           # ginger coat
CAT_D = (188, 118, 58)         # stripes / shade
CAT_S = (248, 226, 196)        # chest / muzzle cream
PINK = (232, 148, 138)
EYE = (60, 52, 48)
EYE_HI = (250, 250, 248)
RUG = (168, 96, 82)
PLANT = (94, 134, 88)
PLANT_D = (70, 106, 66)


def scene(cv):
    # --- wall with vertical gradient ---
    for y in range(int(H * 0.72)):
        t = y / (H * 0.72)
        cv.rect(0, y, W - 1, y, mix(WALL_T, WALL_B, t))
    # --- floor ---
    fy = int(H * 0.72)
    for y in range(fy, H):
        t = (y - fy) / (H - fy)
        cv.rect(0, y, W - 1, y, mix(FLOOR, FLOOR_D, t))
    # plank seams
    for y in range(fy + 60, H, 150):
        cv.rect(0, y, W - 1, y + 5, mix(FLOOR_D, (120, 84, 56), 0.4))
    for x, y in ((300, fy + 90), (900, fy + 210), (1500, fy + 130), (1750, fy + 260), (520, fy + 240)):
        cv.rect(x, y, x + 130, y + 5, mix(FLOOR_D, (120, 84, 56), 0.4))
    # baseboard
    cv.rect(0, fy - 26, W - 1, fy, (214, 196, 168))
    # warm window light from upper left
    cv.glow(260, 200, 620, (255, 244, 214), 0.45)

    # --- wall decor: frame + plant right corner (lived-in room) ---
    cv.rect(1420, 130, 1690, 320, (226, 214, 196))
    cv.rect(1444, 154, 1666, 296, (238, 228, 210))
    cv.poly([(1460, 280), (1560, 190), (1620, 240), (1650, 200), (1650, 285), (1460, 285)], (140, 160, 140))
    cv.rect(1470, 170, 1500, 200, (242, 176, 96))  # little sun in picture
    # plant
    cv.poly([(1830, 660), (1990, 660), (1960, 780), (1860, 780)], (196, 120, 80))
    for ang, ln in ((-2.4, 190), (-1.9, 230), (-1.2, 250), (-0.6, 220), (-0.15, 180)):
        x0, y0 = 1910, 662
        for t in range(0, ln, 6):
            a = ang + 0.5 * t / ln
            x = x0 + math.cos(a) * t
            y = y0 + math.sin(a) * t
            cv.ellipse(x, y, 16, 16, PLANT if t < ln * 0.6 else PLANT_D)

    # --- rug under the drama ---
    cv.ellipse(1024, 950, 760, 150, (178, 110, 94))
    cv.ellipse(1024, 950, 700, 130, (192, 126, 104))

    # ================= SOFA (right) =================
    SX0, SX1 = 980, 1950
    SY = 330
    # back
    cv.rect(SX0 + 80, SY, SX1 - 80, 780, SOFA)
    cv.ellipse(SX0 + 80 + (SX1 - SX0 - 160) // 2, SY + 10, (SX1 - SX0 - 160) // 2, 60, SOFA_HI)
    # back cushion split
    cv.rect(1450, SY + 20, 1466, 770, SOFA_D)
    # back cushions: rounded lighter panels with a top sheen
    for (a, b) in ((SX0 + 110, 1446), (1470, SX1 - 110)):
        cv.rect(a, SY + 70, b, 640, SOFA_HI)
        cv.ellipse(a + (b - a) // 2, SY + 80, (b - a) // 2 - 20, 46, (114, 156, 149))
        cv.ellipse(a + (b - a) // 2, 630, (b - a) // 2 - 30, 60, SOFA_HI)
    # arms
    cv.ellipse(SX0 + 110, 600, 140, 280, SOFA)
    cv.ellipse(SX0 + 110, 520, 140, 120, SOFA_HI)
    cv.ellipse(SX1 - 110, 600, 140, 280, SOFA)
    cv.ellipse(SX1 - 110, 520, 140, 120, SOFA_HI)
    # seat cushions (mustard) - left one holds the cat dent
    cv.rect(SX0 + 170, 660, 1448, 860, CUSHION)
    cv.rect(1478, 660, SX1 - 170, 860, CUSHION)
    cv.rect(SX0 + 170, 660, 1448, 680, (236, 194, 118))
    cv.rect(1478, 660, SX1 - 170, 680, (236, 194, 118))
    cv.rect(1450, 650, 1476, 870, SOFA_DD)          # gap
    cv.rect(SX0 + 150, 858, SX1 - 150, 900, SOFA_D)  # base under cushions
    cv.rect(SX0 + 140, 896, SX1 - 140, 952, SOFA_DD)  # sofa base
    # little wooden feet
    cv.rect(SX0 + 190, 948, SX0 + 230, 1000, (122, 84, 52))
    cv.rect(SX1 - 230, 948, SX1 - 190, 1000, (122, 84, 52))

    # ---- THE EVIDENCE ----
    # ginger fur smear wiped across the right backrest panel - who does that belong to?
    cv.ellipse(1600, 560, 180, 150, (208, 172, 116))
    cv.ellipse(1660, 520, 120, 100, FUR)
    cv.ellipse(1560, 610, 110, 80, (216, 182, 128))
    for i in range(6):
        cv.tuft(1520 + i * 45, 640 + (i % 2) * 30, 30, 2.2 + 0.3 * i, FUR, 5)

    def rotpoly(cx, cy, ln, th, ang, col):
        dx, dy = math.cos(ang), math.sin(ang)
        px, py = -dy, dx
        pts = [(cx - dx*ln/2 - px*th, cy - dy*ln/2 - py*th),
               (cx + dx*ln/2 - px*th, cy + dy*ln/2 - py*th),
               (cx + dx*ln/2 + px*th, cy + dy*ln/2 + py*th),
               (cx - dx*ln/2 + px*th, cy - dy*ln/2 + py*th)]
        cv.poly(pts, col)

    def rip(cx, cy, ln, ang, w):
        """A long jagged tear: dark slit with stuffing bulging out on both sides."""
        rotpoly(cx, cy, ln, w, ang, (58, 44, 36))
        dx, dy = math.cos(ang), math.sin(ang)
        px, py = -dy, dx
        n = 7
        for i in range(n):
            t = (i + 0.5) / n
            side = 1 if i % 2 == 0 else -1
            off = (w + 10 + 8 * ((i * 13) % 5)) * side
            x = cx - dx * ln / 2 + dx * ln * t + px * off
            y = cy - dy * ln / 2 + dy * ln * t + py * off
            rr = 16 + 10 * ((i * 7) % 3)
            cv.ellipse(x, y, rr, rr * 0.75, STUFF)
            cv.ellipse(x + rr * 0.3, y - rr * 0.2, rr * 0.5, rr * 0.4, (252, 248, 238))
        # hanging threads below the slit
        for k in (-0.3, 0.1, 0.45):
            x0 = cx + dx * ln * k + px * (w + 2)
            y0 = cy + dy * ln * k + py * (w + 2)
            for s in range(4):
                cv.blend(int(x0 + s * 2), int(y0 + s * 7), (240, 234, 216), 0.85)

    def hole(cx, cy, r, jag=8, col=(60, 46, 38)):
        """A torn-open hole with stuffing bursting out around the rim."""
        pts = []
        for i in range(jag * 2):
            a = math.pi * 2 * i / (jag * 2)
            rr = r * (0.75 if i % 2 else 1.0) * (1 + 0.15 * math.sin(i * 2.7))
            pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr * 0.7))
        cv.poly(pts, col)
        # stuffing puffs squeezed out through the hole
        for (ox, oy, rr) in ((-r*0.8, -r*0.35, r*0.5), (0, -r*0.5, r*0.42), (r*0.8, -r*0.3, r*0.5),
                             (r*0.5, r*0.4, r*0.38), (-r*0.4, r*0.45, r*0.4), (0, r*0.15, r*0.3)):
            cv.ellipse(cx + ox, cy + oy, rr, rr * 0.8, STUFF)
            cv.ellipse(cx + ox + rr * 0.25, cy + oy - rr * 0.2, rr * 0.45, rr * 0.35, (252, 248, 238))
        # fluff trailing below
        for k in (-1, 0, 1):
            x0 = cx + k * r * 0.5
            y0 = cy + r * 0.5
            for s in range(4):
                cv.blend(int(x0 + s * 2), int(y0 + s * 7), STUFF, 0.85)
                cv.blend(int(x0 + s * 2) + 2, int(y0 + s * 7), STUFF, 0.7)

    def claws(cx, cy, ln, ang, col=(96, 68, 34), hi=(160, 128, 74)):
        """Three parallel gouges, slightly curved - deep and unmistakable."""
        dx, dy = math.cos(ang), math.sin(ang)
        px, py = -dy, dx
        for k in (-1, 0, 1):
            ox, oy = px * k * 22, py * k * 22
            for s in range(int(ln / 4)):
                t = s / 4
                x = cx + ox + dx * t * 4 + px * 8 * math.sin(t / 4)
                y = cy + oy + dy * t * 4 + py * 8 * math.sin(t / 4)
                for w in range(-5, 6):
                    cv.blend(int(x) + w, int(y), col, 0.95)
                cv.blend(int(x) - 1, int(y) + 4, hi, 0.5)
                # little pulled-thread nicks at the end of each gouge
        for k in (-1, 0, 1):
            ex = cx + px * k * 22 + dx * ln
            ey = cy + py * k * 22 + dy * ln
            for s in range(3):
                cv.blend(int(ex + s * 3), int(ey + s * 6), (200, 168, 108), 0.85)

    # 1) cat-shaped dent pressed into the left seat cushion (readable silhouette)
    dn = (168, 118, 46)         # dent shade
    dd = (148, 100, 38)         # deepest shade
    cv.ellipse(1300, 782, 160, 54, dn)                       # body pressed in
    cv.ellipse(1300, 784, 110, 34, dd)                       # deeper middle
    cv.ellipse(1150, 736, 52, 40, dn)                        # head dent
    cv.ellipse(1150, 740, 30, 24, dd)
    cv.poly([(1108, 716), (1122, 682), (1138, 712)], dn)     # ear dent L
    cv.poly([(1162, 706), (1178, 674), (1194, 710)], dn)     # ear dent R
    # tail curl of the dent sweeping right
    for i in range(16):
        t = i / 15
        x = 1400 + math.cos(-1.5 + 2.2 * t) * 55
        y = 760 + math.sin(-1.5 + 2.2 * t) * 40
        cv.ellipse(x, y, 14 - 5 * t, 10 - 3 * t, dn)
    # crease pinch lines around the dent
    cv.rect(1120, 836, 1230, 852, CUSHION_D)
    cv.rect(1340, 840, 1440, 854, CUSHION_D)
    cv.rect(1200, 690, 1280, 704, CUSHION_D)
    cv.rect(1428, 762, 1446, 800, CUSHION_D)

    # 2) ripped seams with stuffing (backrest big one, both cushions, arm)
    rip(1560, 440, 300, 0.10, 8)     # big diagonal rip across the backrest
    rip(1700, 770, 170, 0.12, 7)     # right cushion torn open
    rip(1240, 395, 110, -0.08, 6)    # top of backrest
    hole(1868, 600, 34)              # arm chewed open
    hole(1390, 795, 30)              # left cushion rip

    # 3) triple claw gouges - big, bold, raking, on clean backrest panel
    def claws_big(cx, cy, ang, gap=34, wln=240):
        for k in (-1, 0, 1):
            claws(cx + (-math.sin(ang)) * k * gap, cy + math.cos(ang) * k * gap, wln, ang)
    claws_big(1260, 490, 0.42)
    claws(1770, 700, 190, -0.4)

    # 4) fur everywhere
    spots = [(1160, 700), (1300, 660), (1560, 700), (1650, 660), (1420, 520), (1620, 420),
             (1330, 430), (1780, 620), (1260, 830), (1620, 830), (1180, 580), (1700, 740),
             (1100, 540), (1860, 520), (1520, 660), (1380, 780), (1470, 350), (1900, 700)]
    for i, (x, y) in enumerate(spots):
        cv.tuft(x, y, 36 + (i % 3) * 10, 1.2 + 0.35 * i, FUR, 6)

    # ================= TOPPLED CUSHION on the rug =================
    def rotrect(cx, cy, w, h, ang, col, ch):
        dx, dy = math.cos(ang), math.sin(ang)
        px, py = -dy, dx
        def pt(sx, sy):
            return (cx + dx * sx + px * sy, cy + dy * sx + py * sy)
        pts = [pt(-w/2 + ch, -h/2), pt(w/2 - ch, -h/2), pt(w/2, -h/2 + ch), pt(w/2, h/2 - ch),
               pt(w/2 - ch, h/2), pt(-w/2 + ch, h/2), pt(-w/2, h/2 - ch), pt(-w/2, -h/2 + ch)]
        cv.poly(pts, col)
    rotrect(1430, 1060, 460, 170, 0.10, (186, 146, 84), 46)
    rotrect(1425, 1058, 400, 120, 0.10, (214, 178, 108), 40)
    # claw gouges on its face
    claws(1330, 1040, 95, 0.30, (140, 108, 56), (168, 136, 84))
    claws(1460, 1060, 90, 0.30, (140, 108, 56), (168, 136, 84))
    # stuffing bursting out of one corner + threads
    cv.ellipse(1636, 1026, 52, 34, STUFF)
    cv.ellipse(1664, 1046, 30, 19, (252, 248, 238))
    cv.ellipse(1606, 1014, 24, 15, STUFF)
    for s in range(5):
        cv.blend(int(1674 + s * 2), int(1052 + s * 8), STUFF, 0.9)
    cv.tuft(1700, 1040, 32, -0.5, FUR, 5)
    cv.tuft(1240, 1090, 28, 2.5, FUR, 4)

    # crumbs and tufts on the floor between cat and sofa
    for i, (x, y) in enumerate(((980, 1120), (1050, 1160), (1130, 1130), (870, 1180), (1720, 1180), (1780, 1210))):
        cv.ellipse(x, y, 10, 7, FUR)
    cv.rect(1095, 1145, 1114, 1163, STUFF)

    # ================= THE CAT (left of sofa) =================
    BX, BY = 560, 1160          # haunch centre at floor
    # tail curled around the feet, tip flicked up (a detail that sells the story)
    tail = [(440, 1160), (400, 1190), (380, 1230), (395, 1270), (440, 1290), (510, 1296)]
    for i in range(len(tail) - 1):
        x0, y0 = tail[i]; x1, y1 = tail[i + 1]
        steps = 8
        for s in range(steps):
            t = s / steps
            cv.ellipse(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, 26 - 6 * t, 22 - 5 * t, CAT_D)
    cv.ellipse(548, 1290, 30, 24, CAT)   # tail tip (light)
    # haunch / sitting body
    cv.ellipse(BX, BY - 190, 230, 240, CAT)
    # chest leaning up toward the head
    cv.ellipse(BX + 60, BY - 420, 150, 210, CAT)
    # chest cream bib
    cv.ellipse(BX + 55, BY - 380, 92, 150, CAT_S)
    # haunch shading
    cv.ellipse(BX - 90, BY - 140, 120, 150, CAT_D)
    cv.ellipse(BX - 60, BY - 130, 100, 130, CAT)
    # stripes on flank
    for i, dy in enumerate((60, 110, 160)):
        cv.rect(BX - 210 + i * 6, BY - 300 + dy, BX - 130 + i * 6, BY - 285 + dy, CAT_D)
    # front legs: together, prim and proper
    cv.rect(BX + 40, BY - 260, BX + 78, BY - 40, CAT)
    cv.rect(BX + 96, BY - 250, BX + 134, BY - 40, CAT)
    cv.ellipse(BX + 59, BY - 36, 40, 22, CAT_S)
    cv.ellipse(BX + 115, BY - 36, 40, 22, CAT_S)
    # one paw raised to its own chest - the "who, me?" gesture
    cv.ellipse(BX + 165, BY - 560, 34, 46, CAT)
    cv.ellipse(BX + 168, BY - 592, 30, 22, CAT_S)
    # toe lines on paws
    for x in (BX + 50, BX + 106):
        cv.rect(x, BY - 52, x + 4, BY - 30, CAT_D)
    # head
    HX, HY = BX + 105, BY - 700
    cv.ellipse(HX, HY, 190, 165, CAT)
    # ears
    cv.poly([(HX - 150, HY - 90), (HX - 115, HY - 220), (HX - 45, HY - 120)], CAT)
    cv.poly([(HX + 150, HY - 90), (HX + 115, HY - 220), (HX + 45, HY - 120)], CAT)
    cv.poly([(HX - 130, HY - 105), (HX - 108, HY - 185), (HX - 62, HY - 118)], PINK)
    cv.poly([(HX + 130, HY - 105), (HX + 108, HY - 185), (HX + 62, HY - 118)], PINK)
    # head stripes
    cv.rect(HX - 60, HY - 165, HX - 44, HY - 110, CAT_D)
    cv.rect(HX - 10, HY - 172, HX + 6, HY - 115, CAT_D)
    cv.rect(HX + 44, HY - 165, HX + 60, HY - 110, CAT_D)
    # muzzle cream
    cv.ellipse(HX, HY + 60, 120, 82, CAT_S)
    # HUGE innocent eyes looking up and away from the sofa
    for ex in (HX - 78, HX + 78):
        cv.ellipse(ex, HY - 18, 56, 62, (252, 250, 244))
        cv.ellipse(ex + 6, HY - 30, 34, 40, EYE)     # pupils up-left, away from evidence
        cv.ellipse(ex - 2, HY - 44, 10, 12, EYE_HI)
        cv.ellipse(ex + 12, HY - 16, 6, 8, EYE_HI)
        cv.rect(ex - 48, HY - 92, ex - 8, HY - 84, CAT_D)   # raised hopeful brows
        cv.rect(ex + 8, HY - 96, ex + 48, HY - 88, CAT_D)
    # tiny nose + the world's most polite little smile
    cv.poly([(HX - 14, HY + 36), (HX + 14, HY + 36), (HX, HY + 58)], PINK)
    for sx in (-1, 1):
        for i in range(11):
            x = HX + sx * (30 + i * 10)
            y = HY + 42 - i * 2.0
            cv.blend(int(x), int(y), (96, 74, 62), 0.85)
            cv.blend(int(x), int(y + 3), (96, 74, 62), 0.85)
            cv.blend(int(x), int(y + 6), (96, 74, 62), 0.7)
    # polite closed-mouth smile: two shallow arcs
    for sx in (-1, 1):
        for i in range(14):
            x = HX + sx * (10 + i * 3)
            y = HY + 80 - int(math.sin(i / 13 * 1.2) * 14)
            cv.blend(int(x), int(y), (158, 116, 98), 0.9)
            cv.blend(int(x), int(y + 3), (158, 116, 98), 0.9)
    # a puff of sofa stuffing still stuck to the corner of its mouth - it lies even about this
    cv.ellipse(HX + 128, HY + 86, 30, 24, STUFF)
    cv.ellipse(HX + 140, HY + 76, 15, 11, (252, 248, 238))
    cv.ellipse(HX + 118, HY + 100, 12, 9, (228, 220, 204))
    cv.tuft(HX + 126, HY + 108, 26, 2.4, FUR, 4)
    # second tuft stuck to its raised paw - contact evidence it pretends not to see
    cv.tuft(BX + 168, BY - 596, 30, -1.2, FUR, 4)

    # --- whistling-innocent music notes floating over the EMPTY wall above its head ---
    for (nx, ny, s) in ((HX - 320, HY - 250, 1.3), (HX - 195, HY - 340, 1.5), (HX - 80, HY - 290, 1.2)):
        cv.ellipse(nx - 18 * s, ny + 26 * s, 20 * s, 14 * s, (96, 86, 96))
        cv.rect(nx, ny - 34 * s, nx + 6 * s, ny + 26 * s, (96, 86, 96))
        cv.poly([(nx + 6 * s, ny - 34 * s), (nx + 40 * s, ny - 52 * s), (nx + 40 * s, ny - 30 * s), (nx + 6 * s, ny - 16 * s)], (96, 86, 96))
    # eighth-note pair (beamed), still over open wall
    cv.ellipse(HX - 420, HY - 130, 24, 17, (110, 100, 110))
    cv.ellipse(HX - 330, HY - 175, 24, 17, (110, 100, 110))
    cv.poly([(HX - 402, HY - 136), (HX - 306, HY - 181), (HX - 306, HY - 159), (HX - 402, HY - 114)], (110, 100, 110))

    # ginger paw prints stamped into the floor, sofa -> cat (the only honest witness)
    def pawprint(px, py, ang, col):
        dx, dy = math.cos(ang), math.sin(ang)
        cv.ellipse(px, py, 30, 24, col)
        for k in (-1.5, -0.5, 0.5, 1.5):
            cv.ellipse(px + dx * 46 - dy * k * 13, py + dy * 46 + dx * k * 13, 9, 8, col)
    pawprint(900, 1150, -0.25, CAT_D)
    pawprint(1030, 1220, 0.20, CAT_D)
    pawprint(760, 1240, -0.35, CAT_D)
    pawprint(620, 1300, 0.15, CAT_D)
    # --- fluff trail of stuffing leading from the sofa straight to its paws ---
    trail = ((958, 1012), (905, 1046), (848, 1070), (795, 1040), (742, 1068), (700, 1042), (668, 1076),
             (725, 1108), (785, 1146), (860, 1180))
    for i, (tx, ty) in enumerate(trail):
        r = 13 + (i % 3) * 5
        cv.ellipse(tx, ty, r, r - 3, STUFF)
        cv.ellipse(tx + r // 3, ty - r // 3, r // 2, r // 2 - 2, (228, 220, 204))
        cv.blend(tx + 6, ty + 5, (206, 196, 178), 0.9)

    # soft shadows
    cv.shadow(BX - 10, BY + 14, 260, 42, 0.30)
    cv.shadow(1460, 1006, 330, 46, 0.28)
    cv.shadow(1430, 1090, 260, 34, 0.22)   # toppled cushion shadow
    # dust motes in the window light
    for x, y in ((300, 380), (380, 300), (460, 460), (250, 520), (540, 360)):
        cv.blend(x, y, (255, 246, 222), 0.7)
        cv.blend(x + 4, y + 4, (255, 246, 222), 0.5)


def main():
    out = Path("/output")
    out.mkdir(parents=True, exist_ok=True)
    cv = Canvas(W, H)
    scene(cv)
    cv.save(OUT)


if __name__ == "__main__":
    main()
