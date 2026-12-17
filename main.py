#!/usr/bin/env python3
"""Sleepy Owl Barista: Brewed to Perfection.

Original procedural illustration, Python standard library only.
A small, very sleepy owl barista in a sage apron pours steamed milk
into an oversized terracotta mug; the latte heart comes out charmingly
crooked. Renders a 1024x1024 PNG (2x supersampled, box-downsampled)
to $MAKEFUN_OUTPUT_DIR/entry.png (default /output). Deterministic.
"""
import math
import os
import struct
import zlib

S = 2                 # supersampling factor
W = H = 1024
CW = CH = W * S       # canvas size
buf = bytearray(CW * CH * 3)


# ---------------------------------------------------------------- raster
def _span(y, x0, x1, col):
    if y < 0 or y >= CH:
        return
    x0 = max(0, int(round(x0 * S)))
    x1 = min(CW, int(round(x1 * S)))
    if x1 <= x0:
        return
    i = (y * CW + x0) * 3
    buf[i:i + (x1 - x0) * 3] = bytes(col) * (x1 - x0)


def rect(x0, y0, x1, y1, col):
    for yy in range(int(y0 * S), int(y1 * S)):
        _span(yy, x0, x1, col)


def ellipse(cx, cy, rx, ry, col):
    for yy in range(int((cy - ry) * S), int((cy + ry) * S) + 1):
        t = ((yy / S) - cy) / ry
        if abs(t) >= 1.0:
            continue
        dx = rx * math.sqrt(1.0 - t * t)
        _span(yy, cx - dx, cx + dx, col)


def polygon(pts, col):
    ys = [p[1] for p in pts]
    n = len(pts)
    for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
        y = yy / S
        xs = []
        for i in range(n):
            ax, ay = pts[i]
            bx, by = pts[(i + 1) % n]
            if (ay <= y < by) or (by <= y < ay):
                xs.append(ax + (y - ay) * (bx - ax) / (by - ay))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, xs[i], xs[i + 1], col)


def rot(cx, cy, deg):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return lambda x, y: (cx + x * ca - y * sa, cy + x * sa + y * ca)


def rot_ellipse(cx, cy, rx, ry, deg, col):
    r = rot(cx, cy, deg)
    polygon([r(rx * math.cos(t), ry * math.sin(t))
             for t in (i * math.pi / 48 for i in range(96))], col)


def thick_line(p, q, w, col):
    dx, dy = q[0] - p[0], q[1] - p[1]
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln * w / 2, dx / ln * w / 2
    polygon([(p[0] + nx, p[1] + ny), (q[0] + nx, q[1] + ny),
             (q[0] - nx, q[1] - ny), (p[0] - nx, p[1] - ny)], col)
    ellipse(p[0], p[1], w / 2, w / 2, col)
    ellipse(q[0], q[1], w / 2, w / 2, col)


def polyline(pts, w, col):
    for i in range(len(pts) - 1):
        thick_line(pts[i], pts[i + 1], w, col)


def bezier(p0, p1, p2, steps=40):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1.0 - t
        pts.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                    u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
    return pts


def arc_band(cx, cy, rx, ry, a0, a1, w, col, deg=0):
    r = rot(cx, cy, deg)
    steps = 56
    outer = [r((rx + w / 2) * math.cos(a0 + (a1 - a0) * i / steps),
               (ry + w / 2) * math.sin(a0 + (a1 - a0) * i / steps))
             for i in range(steps + 1)]
    inner = [r((rx - w / 2) * math.cos(a0 + (a1 - a0) * i / steps),
               (ry - w / 2) * math.sin(a0 + (a1 - a0) * i / steps))
             for i in range(steps, -1, -1)]
    polygon(outer + inner, col)


def blob(cx, cy, rx, ry, col, wobble=0.08, phase=0.0):
    pts = []
    for i in range(72):
        t = i * 2 * math.pi / 72
        f = 1.0 + wobble * math.sin(3 * t + phase) + 0.04 * math.sin(5 * t + 1.7)
        pts.append((cx + rx * f * math.cos(t), cy + ry * f * math.sin(t)))
    polygon(pts, col)


def teardrop(cx, cy, r, col, deg=0):
    """Drop with tip up, rotated by deg."""
    rr = rot(cx, cy, deg)
    pts = []
    for i in range(41):
        t = i / 40 * 2 * math.pi
        f = 1.0 - 0.55 * max(0.0, -math.sin(t)) ** 2
        pts.append(rr(r * f * math.cos(t), r * 1.45 * math.sin(t)))
    polygon(pts, col)


def lerp_col(c0, c1, t):
    return tuple(int(c0[i] + (c1[i] - c0[i]) * t) for i in range(3))


def vgrad(y0, y1, c0, c1):
    for yy in range(int(y0 * S), int(y1 * S)):
        t = (yy / S - y0) / max(1.0, (y1 - y0))
        _span(yy, 0, W, lerp_col(c0, c1, t))


# ---------------------------------------------------------------- palette
OUT = (66, 40, 26)            # warm dark-brown outline
WALL_T, WALL_B = (250, 233, 199), (238, 205, 158)
SKY, SUN = (255, 240, 196), (255, 205, 92)
WOOD, WOOD_D, WOOD_L = (158, 102, 60), (122, 74, 42), (188, 132, 84)
OWL, OWL_D, OWL_L = (154, 100, 60), (116, 70, 42), (184, 130, 84)
FACE, BELLY = (248, 228, 188), (246, 224, 182)
AMBER, PUPIL = (238, 156, 44), (42, 26, 20)
BEAK, BEAK_D, MOUTH = (244, 140, 40), (214, 104, 26), (122, 52, 40)
CHEEK = (244, 158, 138)
APRON, APRON_D, APRON_L = (72, 142, 128), (50, 110, 100), (104, 172, 156)
TERRA, TERRA_D, TERRA_L = (198, 94, 58), (158, 64, 40), (226, 132, 88)
FOAM, CARAMEL, COFFEE = (250, 232, 196), (214, 164, 104), (96, 50, 28)
MILK = (255, 250, 236)
STEEL, STEEL_D, STEEL_L = (202, 214, 224), (138, 156, 172), (240, 246, 250)
BOARD, BOARD_LN = (118, 90, 68), (238, 220, 186)
LAMP = (238, 164, 72)


def draw_background():
    vgrad(0, 855, WALL_T, WALL_B)
    # arched morning window, upper left
    wx, wy = 138, 208
    ellipse(wx, wy - 62, 104, 104, OUT)
    rect(wx - 104, wy - 62, wx + 104, wy + 150, OUT)
    ellipse(wx, wy - 62, 94, 94, SKY)
    rect(wx - 94, wy - 62, wx + 94, wy + 140, SKY)
    ellipse(wx - 34, wy - 96, 40, 40, SUN)          # pale morning sun
    ellipse(wx - 34, wy - 96, 30, 30, (255, 224, 132))
    for (cx, cy, rx) in [(wx + 38, wy - 40, 46), (wx - 8, wy + 52, 56)]:
        ellipse(cx, cy, rx, 15, (255, 250, 232))
    thick_line((wx, wy - 156), (wx, wy + 140), 10, WOOD_D)   # muntins
    thick_line((wx - 94, wy + 18), (wx + 94, wy + 18), 10, WOOD_D)
    rect(wx - 116, wy + 140, wx + 116, wy + 158, WOOD)       # sill
    # small shelf with cups, mid left (partly behind the owl)
    rect(28, 452, 168, 466, WOOD_D)
    for (cx, col) in [(62, TERRA_L), (112, APRON_L), (152, CARAMEL)]:
        polygon([(cx - 20, 416), (cx + 20, 416), (cx + 15, 452),
                 (cx - 15, 452)], col)
        ellipse(cx, 416, 20, 6, MILK)
    # menu board with plain cream lines (no text), upper centre-right
    rect(548, 64, 726, 214, OUT)
    rect(558, 74, 716, 204, BOARD)
    for i, ln in enumerate((118, 92, 128, 76)):
        thick_line((582, 102 + i * 28), (582 + ln, 102 + i * 28), 9, BOARD_LN)
    ellipse(637, 88, 12, 8, LAMP)
    # hanging lamp, upper right
    thick_line((912, 0), (912, 78), 7, OUT)
    polygon([(862, 140), (962, 140), (932, 76), (892, 76)], OUT)
    polygon([(870, 134), (954, 134), (928, 82), (896, 82)], LAMP)
    ellipse(912, 146, 34, 13, (255, 226, 150))
    ellipse(912, 168, 62, 30, (252, 226, 170))      # soft light pool
    draw_counter()


def draw_counter():
    rect(0, 848, 1024, 880, WOOD_L)
    vgrad(880, 1024, WOOD, WOOD_D)
    thick_line((0, 880), (1024, 880), 6, WOOD_D)
    for x in (120, 330, 540, 750, 940):
        thick_line((x, 892), (x - 14, 1024), 5, WOOD_D)
    for (x, y, ln) in [(80, 930, 90), (420, 962, 110), (700, 928, 84)]:
        thick_line((x, y), (x + ln, y), 5, WOOD_D)


def draw_owl():
    cx = 350
    # ear tufts: left upright, right flopped over (sleepy asymmetry)
    polygon([(196, 268), (158, 128), (292, 196)], OUT)
    polygon([(202, 254), (176, 152), (278, 202)], OWL)
    polygon([(196, 232), (184, 168), (244, 204)], OWL_D)
    polygon([(428, 192), (540, 158), (578, 292), (498, 248)], OUT)
    polygon([(438, 202), (530, 176), (556, 272), (496, 238)], OWL)
    polygon([(472, 208), (528, 190), (542, 252), (500, 232)], OWL_D)
    # ruffled feather spikes around the head
    for (bx, by, tx, ty, w) in [(238, 196, 216, 122, 34),
                                (322, 172, 330, 104, 36),
                                (398, 182, 436, 122, 32)]:
        polygon([(bx - w, by), (tx, ty), (bx + w, by)], OUT)
        polygon([(bx - w + 7, by - 2), (tx, ty + 14), (bx + w - 7, by - 2)],
                OWL_L)
    # body: one big egg, outline first
    ellipse(cx, 500, 222, 364, OUT)
    ellipse(cx, 500, 213, 355, OWL)
    ellipse(cx - 122, 470, 60, 175, OWL_L)          # soft left light
    # belly patch (mostly behind the apron)
    ellipse(cx, 668, 152, 168, BELLY)
    # apron neck straps (tops hidden behind the facial disc, drawn next)
    thick_line((cx - 94, 570), (cx - 132, 466), 15, APRON_D)
    thick_line((cx + 94, 570), (cx + 132, 466), 15, APRON_D)
    # facial disc: two overlapping cream lobes + chin
    ellipse(cx - 82, 372, 104, 118, FACE)
    ellipse(cx + 82, 372, 104, 118, FACE)
    ellipse(cx, 452, 118, 84, FACE)
    # brow V of the disc, drooping sleepily
    polyline(bezier((cx - 152, 312), (cx - 86, 282), (cx - 24, 300), 20),
             13, OWL_D)
    polyline(bezier((cx + 152, 312), (cx + 86, 282), (cx + 24, 300), 20),
             13, OWL_D)
    # cheeks + a stray milk drop on the right cheek
    ellipse(cx - 138, 470, 40, 26, CHEEK)
    ellipse(cx + 138, 470, 40, 26, CHEEK)
    teardrop(cx + 150, 448, 13, MILK, 18)
    ellipse(cx + 146, 442, 4, 6, (255, 255, 255))

    # ---- eyes -------------------------------------------------------
    # viewer-left eye: almost shut, only a sleepy amber sliver
    ex, ey, er = cx - 82, 382, 56
    ellipse(ex, ey, er + 6, er + 6, OUT)
    ellipse(ex, ey, er, er, (255, 252, 244))
    ellipse(ex, ey + 16, 34, 34, AMBER)
    ellipse(ex, ey + 24, 17, 17, PUPIL)
    # heavy lid covering ~70% of the eye, drooping curved edge
    dy = 30
    alpha = math.asin(dy / er)
    lid = [(ex + er * math.cos(t), ey + er * math.sin(t))
           for t in (math.pi - alpha + i * (math.pi + 2 * alpha) / 32
                     for i in range(33))]
    polygon(lid, OWL)
    hw = math.sqrt(er * er - dy * dy)
    polyline(bezier((ex - hw, ey + dy), (ex, ey + dy + 18),
                    (ex + hw, ey + dy), 24), 11, OUT)
    for dx in (-44, 44):                            # corner lashes only
        thick_line((ex + dx, ey + 36), (ex + dx + (6 if dx > 0 else -6),
                                        ey + 52), 7, OUT)
    # viewer-right eye: half open, pupil glancing down-right at the mug
    ex, ey = cx + 82, 382
    ellipse(ex, ey, er + 6, er + 6, OUT)
    ellipse(ex, ey, er, er, (255, 252, 244))
    ellipse(ex + 16, ey + 18, 36, 36, AMBER)
    ellipse(ex + 20, ey + 22, 19, 19, PUPIL)
    ellipse(ex + 27, ey + 14, 7, 7, (255, 255, 255))
    dy = -4
    alpha = math.asin(dy / er)
    lid = [(ex + er * math.cos(t), ey + er * math.sin(t))
           for t in (math.pi - alpha + i * (math.pi + 2 * alpha) / 32
                     for i in range(33))]
    polygon(lid, OWL)
    hw = math.sqrt(er * er - dy * dy)
    polyline(bezier((ex - hw, ey + dy), (ex, ey + dy + 16),
                    (ex + hw, ey + dy), 24), 11, OUT)
    for dx in (30, 48):                             # two tired lashes
        thick_line((ex + dx, ey + 2), (ex + dx + 6, ey + 18), 7, OUT)
    # under-eye tired arcs
    arc_band(cx - 82, 414, 44, 30, math.pi * 0.15, math.pi * 0.85, 7, OWL_D)
    arc_band(cx + 82, 414, 44, 30, math.pi * 0.15, math.pi * 0.85, 7, OWL_D)

    # ---- beak: small, slightly open in a yawn ------------------------
    ellipse(cx, 492, 24, 17, MOUTH)
    polygon([(cx - 34, 452), (cx + 34, 452), (cx, 488)], OUT)
    polygon([(cx - 27, 455), (cx + 27, 455), (cx, 482)], BEAK)
    polygon([(cx - 20, 502), (cx + 20, 502), (cx, 526)], BEAK_D)
    ellipse(cx, 504, 13, 7, (240, 150, 140))        # tongue tip

    # ---- apron --------------------------------------------------------
    # bib + skirt, one trapezoid with outline
    polygon([(cx - 108, 552), (cx + 108, 552), (cx + 172, 862),
             (cx - 172, 862)], OUT)
    polygon([(cx - 100, 560), (cx + 100, 560), (cx + 163, 854),
             (cx - 163, 854)], APRON)
    polygon([(cx - 100, 560), (cx - 34, 560), (cx - 68, 854),
             (cx - 163, 854)], APRON_L)             # light side
    polygon([(cx + 58, 560), (cx + 100, 560), (cx + 163, 854),
             (cx + 106, 854)], APRON_D)             # shade side
    # waist strap + bow knot at the side
    polygon([(cx - 124, 664), (cx + 124, 664), (cx + 130, 696),
             (cx - 130, 696)], APRON_D)
    ellipse(cx - 140, 680, 20, 15, APRON_D)
    polygon([(cx - 140, 680), (cx - 178, 656), (cx - 172, 700)], APRON_D)
    # pocket with a milk splash, and stray splashes on the skirt
    polygon([(cx - 62, 716), (cx + 40, 716), (cx + 34, 788),
             (cx - 56, 788)], OUT)
    polygon([(cx - 54, 723), (cx + 33, 723), (cx + 28, 781),
             (cx - 49, 781)], APRON_L)
    blob(cx - 8, 748, 26, 17, MILK, 0.22, 0.7)
    blob(cx + 96, 626, 20, 13, MILK, 0.25, 2.1)
    blob(cx - 104, 762, 15, 10, MILK, 0.25, 4.0)
    teardrop(cx + 118, 724, 10, MILK, 12)
    # stitched edge dashes
    for i in range(7):
        t = i / 6
        lx = cx - 88 + (cx - 140 - (cx - 88)) * t
        rx = cx + 88 + (cx + 140 - (cx + 88)) * t
        y = 584 + 238 * t
        thick_line((lx, y), (lx + 3, y + 13), 5, MILK)
        thick_line((rx, y), (rx - 3, y + 13), 5, MILK)


def draw_wings():
    # left wing hanging relaxed along the body, tapered to a soft tip
    wing = (bezier((226, 512), (122, 572), (128, 712), 24)
            + bezier((128, 712), (136, 796), (182, 822), 16)
            + bezier((182, 822), (232, 720), (238, 580), 20)
            + bezier((238, 580), (242, 528), (226, 512), 10))
    polygon([(x - 5, y + 4) for (x, y) in wing], OUT)
    polygon(wing, OWL_D)
    inner = (bezier((210, 520), (146, 584), (152, 706), 20)
             + bezier((152, 706), (158, 776), (184, 796), 12)
             + bezier((184, 796), (218, 700), (220, 584), 16)
             + bezier((220, 584), (222, 540), (210, 520), 8))
    polygon(inner, OWL)
    for (x0, y0, x1, y1) in [(196, 566, 176, 700), (214, 590, 198, 726)]:
        polyline(bezier((x0, y0), (x0 - 22, (y0 + y1) // 2), (x1, y1), 16),
                 7, OWL_D)
    for y in (716, 756):
        arc_band(188, y, 30, 22, math.pi * 0.1, math.pi * 0.9, 7, OWL_D)
    # right wing stretched diagonally up to the pitcher, straining
    polygon([(468, 602), (726, 376), (806, 448), (556, 672)], OUT)
    polygon([(480, 602), (724, 390), (788, 444), (552, 654)], OWL_D)
    polygon([(496, 606), (714, 404), (758, 444), (556, 634)], OWL)
    for (x, y) in [(572, 540), (622, 492), (668, 450), (706, 416)]:
        arc_band(x, y, 34, 24, math.pi * 1.02, math.pi * 1.88, 8, OWL_D, -42)
    polyline(bezier((540, 612), (626, 512), (712, 420), 24), 7, OWL_D)


def draw_mug_and_coffee():
    mx, my = 682, 735
    # saucer + shadow on the counter
    ellipse(mx + 6, 884, 268, 40, WOOD_D)
    ellipse(mx, 876, 262, 42, OUT)
    ellipse(mx, 872, 252, 38, TERRA_D)
    ellipse(mx, 868, 222, 30, TERRA_L)
    # handle, big loop on the right
    arc_band(mx + 212, my + 6, 66, 96, -math.pi * 0.52, math.pi * 0.52,
             46, OUT)
    arc_band(mx + 212, my + 6, 66, 96, -math.pi * 0.52, math.pi * 0.52,
             34, TERRA)
    arc_band(mx + 212, my + 6, 66, 96, -math.pi * 0.4, math.pi * 0.1,
             12, TERRA_L)
    # mug body: wide top, narrower rounded base
    polygon([(mx - 222, 622), (mx + 222, 622), (mx + 186, 852),
             (mx - 186, 852)], OUT)
    ellipse(mx, 852, 186, 34, OUT)
    polygon([(mx - 213, 622), (mx + 213, 622), (mx + 178, 848),
             (mx - 178, 848)], TERRA)
    ellipse(mx, 848, 178, 30, TERRA)
    polygon([(mx - 213, 622), (mx - 120, 622), (mx - 108, 848),
             (mx - 178, 848)], TERRA_L)             # light side
    polygon([(mx + 118, 622), (mx + 213, 622), (mx + 178, 848),
             (mx + 96, 848)], TERRA_D)              # shade side
    # cream stripe + dots (no competing heart motif)
    polygon([(mx - 204, 724), (mx + 204, 724), (mx + 198, 762),
             (mx - 198, 762)], MILK)
    for dx in (-140, -70, 0, 70, 140):
        ellipse(mx + dx, 743, 13, 13, TERRA)
    rot_ellipse(mx - 158, 688, 20, 52, 6, (240, 168, 124))   # glaze shine
    # rim + coffee surface
    ellipse(mx, 622, 222, 82, OUT)
    ellipse(mx, 622, 213, 76, TERRA_L)
    ellipse(mx, 624, 198, 68, CARAMEL)
    ellipse(mx, 624, 186, 61, FOAM)
    for (dx, dy, r) in [(-160, 18, 11), (-128, 38, 8), (150, 30, 10),
                        (118, 46, 7), (-60, 52, 8), (64, 54, 7)]:
        ellipse(mx + dx, 624 + dy, r, r * 0.55, (255, 244, 214))
    # gentle steam wisps over the mug's left side
    for (sx, ph) in [(588, 0.0), (650, 1.6)]:
        pts = [(sx + 14 * math.sin(ph + i * 0.55), 546 - i * 15)
               for i in range(8)]
        polyline(pts, 8, (248, 232, 200))
    draw_heart()


def draw_heart():
    """Crooked latte heart: rotated, left lobe oversized, hooked tip."""
    cx, cy = 655, 630
    r = rot(cx, cy, 19)
    pts = []
    for i in range(120):
        t = i * 2 * math.pi / 120
        x = 16 * math.sin(t) ** 3
        y = (13 * math.cos(t) - 5 * math.cos(2 * t)
             - 2 * math.cos(3 * t) - math.cos(4 * t))
        # left lobe 1.4x the right, and lifted a little higher
        if x < 0:
            x *= 1.28
            y += 1.6
        else:
            x *= 0.88
        px = x * 4.9
        py = -y * 3.2 - 8
        # lower tip bends right like a hook
        bend = max(0.0, (py - 2) / 46.0)
        px += 32 * bend * bend
        pts.append(r(px, py))
    polygon(pts, COFFEE)
    # lighter caramel swirl inside, same crooked silhouette, shrunk
    inner = [(cx + (x - cx) * 0.62 - 6, cy + (y - cy) * 0.62 - 4)
             for (x, y) in pts]
    polygon(inner, (150, 92, 52))
    # one stray droplet flicked off the hooked tip
    tip = pts[60]
    ellipse(tip[0] + 34, tip[1] + 4, 11, 6, COFFEE)


def draw_milk_stream():
    # curved stream from the pitcher spout to the right edge of the foam,
    # landing clear of the heart
    pts = bezier((684, 384), (724, 516), (776, 618), 48)
    polyline(pts, 19, CARAMEL)                      # warm edge so it reads
    polyline(pts, 12, MILK)
    # splash ripple where it lands
    arc_band(776, 622, 34, 13, 0, math.pi * 2, 7, MILK)
    arc_band(776, 622, 54, 20, math.pi * 0.1, math.pi * 0.9, 6, CARAMEL)
    for (x, y, r) in [(742, 600, 7), (812, 606, 6), (796, 586, 5)]:
        ellipse(x, y, r, r * 0.7, MILK)


def draw_pitcher():
    # steel milk pitcher, tilted ~38 degrees, mouth pouring down-left
    cx, cy = 798, 318
    r = rot(cx, cy, -38)
    # handle loop on the upper-right side
    arc_band(*r(88, -6), 44, 62, -math.pi * 0.55, math.pi * 0.55, 24,
             OUT, -38)
    arc_band(*r(88, -6), 44, 62, -math.pi * 0.55, math.pi * 0.55, 15,
             STEEL_D, -38)
    # body: flared jug, outline then steel, shade, highlight
    body = [r(-84, -78), r(84, -78), r(72, 66), r(40, 96), r(-40, 96),
            r(-72, 66)]
    polygon([(x, y + 4) for (x, y) in body], OUT)
    polygon(body, STEEL)
    polygon([r(18, -78), r(84, -78), r(72, 66), r(40, 96), r(6, 96)],
            STEEL_D)
    polygon([r(-66, -70), r(-34, -70), r(-30, 70), r(-52, 84)], STEEL_L)
    # spout lip reaching toward the stream
    polygon([r(-84, -78), r(-134, -28), r(-76, -8)], OUT)
    polygon([r(-82, -72), r(-124, -30), r(-78, -16)], STEEL)
    # open mouth: dark interior, milk surface sloshing toward the spout
    rot_ellipse(*r(0, -78), 86, 24, -38, OUT)
    rot_ellipse(*r(0, -79), 78, 19, -38, (88, 104, 120))
    rot_ellipse(*r(-16, -80), 58, 14, -38, MILK)
    # a drip escaping at the spout + thin steam
    teardrop(690, 410, 9, MILK, -14)
    pts = [(852 + 13 * math.sin(i * 0.6), 196 - i * 15) for i in range(7)]
    polyline(pts, 7, (248, 232, 200))
    # two feather tips of the right wing curling up the jug's near side
    for (fx, fy, a) in [(742, 414, -34), (776, 436, -20)]:
        rot_ellipse(fx, fy, 34, 14, a, OWL_D)
        rot_ellipse(fx - 5, fy - 3, 25, 9, a, OWL)


def draw():
    draw_background()
    draw_owl()
    draw_wings()
    draw_counter()                                  # counter occludes torso
    ellipse(350, 864, 216, 19, WOOD)
    draw_mug_and_coffee()                           # mug, foam, heart
    draw_milk_stream()                              # stream over the foam
    draw_pitcher()                                  # pitcher on top


# ---------------------------------------------------------------- output
def downsample():
    """Box-downsample the supersampled canvas to 1024x1024 RGB bytes."""
    out = bytearray(W * H * 3)
    stride = CW * 3
    for y in range(H):
        r0 = (2 * y) * stride
        r1 = r0 + stride
        o = y * W * 3
        for x in range(W):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            j = o + x * 3
            out[j] = (buf[i0] + buf[i0 + 3] + buf[i1] + buf[i1 + 3]) >> 2
            out[j + 1] = (buf[i0 + 1] + buf[i0 + 4] +
                          buf[i1 + 1] + buf[i1 + 4]) >> 2
            out[j + 2] = (buf[i0 + 2] + buf[i0 + 5] +
                          buf[i1 + 2] + buf[i1 + 5]) >> 2
    return bytes(out)


def write_png(path, rgb):
    raw = bytearray()
    row = W * 3
    for y in range(H):
        raw.append(0)
        raw += rgb[y * row:(y + 1) * row]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)


def main():
    draw()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    write_png(os.path.join(out_dir, "entry.png"), downsample())


if __name__ == "__main__":
    main()
