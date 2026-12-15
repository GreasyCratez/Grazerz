"""The Grazerz face print (0.2.0): the flat artwork laid on the 3D box by tools/render_pedal.py.

    python tools/face_paint.py            writes tools/chassis/face.png (the texture)
    python tools/face_paint.py --show     also writes tools/chassis/face_check.png (half size, for looking)

The real pedal's face is a full-bleed screen print in two inks on orange enamel: big slate-navy silhouettes of animals,
white skeletons inside and over them with navy contour lines, thin navy echo lines on the orange, and white
lowercase lettering outlined in navy. This painter works in that medium, with our own picture (2026-12-14 redo):

  The spin: a herd of skeletal goats (grazers). The big one leans in from the top right, its horns are record
  grooves and it is biting a 45; a second one tumbles down the left side; flies, because grazers draw flies.

Everything is drawn from code with fixed seeds. Nothing traced or copied. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from scipy import ndimage as ndi

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_geom as G  # noqa: E402
import gc_mark  # noqa: E402

K = 5                                                # texture pixels per face unit
W, H = G.FW * K, G.FH * K
ORANGE = (236, 132, 40)                              # same sRGB as render_pedal.ORANGE
NAVY = (12, 44, 72)
WHITE = (242, 240, 232)
FONT = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")


# ----------------------------------------------------------------------------------------------------------- geometry
def P(p):
    return (p[0] * K, p[1] * K)


def catmull(pts, n=12):
    """A smooth path through the points (face units)."""
    if len(pts) < 3:
        return list(pts)
    q = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(q) - 2):
        p0, p1, p2, p3 = q[i - 1], q[i], q[i + 1], q[i + 2]
        for j in range(n):
            t = j / n
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                                    + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3) for k in (0, 1)))
    out.append(pts[-1])
    return out


def resample(path, step):
    """Points every `step` face units along a polyline, with the direction at each."""
    out = []
    acc = 0.0
    for (x0, y0), (x1, y1) in zip(path, path[1:]):
        seg = math.hypot(x1 - x0, y1 - y0)
        if seg == 0:
            continue
        a = math.atan2(y1 - y0, x1 - x0)
        d = step - acc if out else 0.0
        while d <= seg:
            t = d / seg
            out.append((x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, a))
            d += step
        acc = seg - (d - step)
    return out


def stroke(d, pts, w, fill=255):
    """Round-capped polyline, width w face units."""
    px = [P(p) for p in pts]
    wp = max(1, int(round(w * K)))
    if len(px) > 1:
        d.line(px, fill=fill, width=wp, joint="curve")
    r = wp / 2.0
    for x, y in (px[0], px[-1]):
        d.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def taper(d, pts, w0, w1, fill=255):
    """A stroke whose width runs from w0 to w1 (horns, ribs, wing veins)."""
    n = len(pts)
    for i, p in enumerate(pts):
        w = w0 + (w1 - w0) * (i / max(1, n - 1))
        r = w * K / 2.0
        x, y = P(p)
        d.ellipse([x - r, y - r, x + r, y + r], fill=fill)
        if i:
            d.line([P(pts[i - 1]), (x, y)], fill=fill, width=max(1, int(w * K)))


def ellipse_pts(cx, cy, rx, ry, a=0.0, n=40):
    ca, sa = math.cos(a), math.sin(a)
    return [(cx + rx * math.cos(t) * ca - ry * math.sin(t) * sa, cy + rx * math.cos(t) * sa + ry * math.sin(t) * ca)
            for t in (i * math.tau / n for i in range(n))]


def poly(d, pts, fill=255):
    d.polygon([P(p) for p in pts], fill=fill)


class Frame:
    """Local drawing coordinates (x toward the nose, y down) placed on the face: centre, scale, angle, mirror."""

    def __init__(self, cx, cy, s, ang_deg, flip=False):
        self.cx, self.cy, self.s, self.a, self.f = cx, cy, s, math.radians(ang_deg), -1 if flip else 1

    def __call__(self, x, y):
        y *= self.f
        ca, sa = math.cos(self.a), math.sin(self.a)
        return (self.cx + self.s * (x * ca - y * sa), self.cy + self.s * (x * sa + y * ca))

    def pts(self, lst):
        return [self(x, y) for x, y in lst]


# -------------------------------------------------------------------------------------------------------- the layers
class Art:
    def __init__(self):
        self.mass = Image.new("L", (W, H), 0)        # navy silhouettes
        self.bone = Image.new("L", (W, H), 0)        # white bone fills (outlined in navy later)
        self.ink = Image.new("L", (W, H), 0)         # navy detail lines, drawn over everything
        self.wl = Image.new("L", (W, H), 0)          # white lines, shown only on navy
        self.m, self.b = ImageDraw.Draw(self.mass), ImageDraw.Draw(self.bone)
        self.i, self.w = ImageDraw.Draw(self.ink), ImageDraw.Draw(self.wl)

    # -- bones ---------------------------------------------------------------------------------------------------------
    def long_bone(self, p0, p1, w, rng):
        """A femur-like bone: a shaft with knobbed ends, a shading line along one side, a crease at each knob."""
        (x0, y0), (x1, y1) = p0, p1
        L = math.hypot(x1 - x0, y1 - y0)
        ux, uy = (x1 - x0) / L, (y1 - y0) / L
        nx, ny = -uy, ux
        hw = w * 0.26
        poly(self.b, [(x0 + nx * hw, y0 + ny * hw), (x1 + nx * hw, y1 + ny * hw), (x1 - nx * hw, y1 - ny * hw), (x0 - nx * hw, y0 - ny * hw)])
        for (ex, ey), sgn in (((x0, y0), 1), ((x1, y1), -1)):
            for side in (-1, 1):
                r = w * (0.36 if side > 0 else 0.30)
                cx, cy = ex + nx * side * w * 0.22 - ux * sgn * w * 0.1, ey + ny * side * w * 0.22 - uy * sgn * w * 0.1
                poly(self.b, ellipse_pts(cx, cy, r, r))
            # the crease between the two condyles
            stroke(self.i, [(ex - ux * sgn * w * 0.45, ey - uy * sgn * w * 0.45), (ex + ux * sgn * w * 0.05, ey + uy * sgn * w * 0.05)], 1.2)
        # shading along the shaft
        o = hw * 0.45
        stroke(self.i, [(x0 + ux * w * 0.9 - nx * o, y0 + uy * w * 0.9 - ny * o), (x1 - ux * w * 0.9 - nx * o, y1 - uy * w * 0.9 - ny * o)], 1.1)
        for _ in range(int(L / 9)):
            t = rng.uniform(0.25, 0.75)
            px, py = x0 + (x1 - x0) * t - nx * hw * 0.6, y0 + (y1 - y0) * t - ny * hw * 0.6
            stroke(self.i, [(px, py), (px + ux * 3 + nx * 1.5, py + uy * 3 + ny * 1.5)], 0.9)

    def spine(self, path, s0, s1, rng, side=1):
        """A chain of vertebrae along a smooth path, shrinking from s0 to s1. Returns the sampled centres."""
        pts = resample(catmull(path, 16), 1.0)
        total = len(pts)
        out = []
        i = 0.0
        while i < total - 1:
            t = i / total
            s = s0 + (s1 - s0) * t
            x, y, a = pts[int(i)]
            out.append((x, y, a, s))
            i += s * 1.25
        for x, y, a, s in out:
            body = ellipse_pts(x, y, s * 0.55, s * 0.42, a, 24)
            poly(self.b, body)
            nx, ny = -math.sin(a) * side, math.cos(a) * side
            # the spinous process (back) and a transverse stub
            taper(self.b, [(x, y), (x - nx * s * 1.05 - math.cos(a) * s * 0.3, y - ny * s * 1.05 - math.sin(a) * s * 0.3)], s * 0.34, s * 0.16)
            taper(self.b, [(x, y), (x + nx * s * 0.6, y + ny * s * 0.6)], s * 0.26, s * 0.14)
            # the canal and the joint line
            poly(self.i, ellipse_pts(x + nx * s * 0.05, y + ny * s * 0.05, s * 0.14, s * 0.11, a, 12))
            stroke(self.i, [(x + math.cos(a) * s * 0.55 - nx * s * 0.3, y + math.sin(a) * s * 0.55 - ny * s * 0.3),
                            (x + math.cos(a) * s * 0.55 + nx * s * 0.3, y + math.sin(a) * s * 0.55 + ny * s * 0.3)], 0.9)
        return out

    def ribs(self, verts, idx, length, curl, w, rng, side=1):
        """Ribs hanging off the chosen vertebrae, curving toward the belly."""
        for k, j in enumerate(idx):
            x, y, a, s = verts[j]
            nx, ny = -math.sin(a) * side, math.cos(a) * side
            Lr = length * (1.0 - 0.06 * abs(k - len(idx) * 0.45))
            ctrl = [(x, y)]
            for t in (0.3, 0.6, 0.85, 1.0):
                bend = curl * t * t
                ctrl.append((x + nx * Lr * t - math.cos(a) * Lr * bend, y + ny * Lr * t - math.sin(a) * Lr * bend))
            path = catmull(ctrl, 8)
            taper(self.b, path, w, w * 0.45)
            stroke(self.i, path[2:-3], 0.8)

    def skull(self, F, rng, record=False):
        """A goat skull in profile. Horns are record grooves; with record=True it bites a 45."""
        cran = [(-30, -8), (-24, -20), (-8, -27), (8, -22), (24, -13), (42, -6), (56, -1), (62, 6), (58, 12), (44, 11),
                (28, 14), (12, 20), (-6, 22), (-20, 18), (-30, 8)]
        jaw = [(-14, 18), (6, 23), (30, 17), (52, 14), (60, 18), (54, 24), (30, 30), (4, 36), (-12, 34), (-20, 26)]
        poly(self.m, [(x + dx, y + dy) for x, y in F.pts(cran + jaw) for dx, dy in ((0, 0),)])
        poly(self.b, F.pts(cran))
        poly(self.b, F.pts(jaw))
        # the jaw seam, the eye socket, the nostril, cheek ridge, teeth
        stroke(self.i, F.pts([(-18, 19), (6, 21), (32, 15), (56, 12)]), 1.4)
        poly(self.i, F.pts(ellipse_pts(-2, -7, 9, 8, 0.2, 28)))
        poly(self.i, F.pts(ellipse_pts(42, 1, 9, 3.2, 0.1, 20)))
        stroke(self.i, F.pts(catmull([(-22, 6), (-6, 9), (14, 6), (30, 3)], 6)), 1.2)
        stroke(self.i, F.pts(catmull([(-16, -14), (2, -19), (20, -12)], 6)), 1.0)
        for t in range(6):
            x = 30 + t * 4.4
            stroke(self.i, F.pts([(x, 14.5 - t * 0.4), (x + 0.8, 19.5 - t * 0.3)]), 0.9)
        # horn: a tapering spiral swept back over the neck, ribbed like a groove
        cx, cy = -30, -18
        horn = []
        for k in range(90):
            t = k / 89.0
            a = math.radians(-70 - t * 400)
            r = 30 * (1 - 0.82 * t)
            horn.append((cx + 12 * (1 - t) + math.cos(a) * r, cy + math.sin(a) * r))
        hp = F.pts(horn)
        taper(self.m, hp, 18 * F.s, 6 * F.s)
        taper(self.b, hp, 13 * F.s, 3.2 * F.s)
        for k in range(4, 84, 5):                  # ridges across the horn
            (x0, y0), (x1, y1) = hp[k], hp[k + 1]
            a = math.atan2(y1 - y0, x1 - x0) + math.pi / 2
            hw = (13 - 9.8 * k / 89.0) * F.s * 0.42
            stroke(self.i, [(x0 - math.cos(a) * hw, y0 - math.sin(a) * hw), (x0 + math.cos(a) * hw, y0 + math.sin(a) * hw)], 0.9)
        stroke(self.i, hp[6:70], 0.8)              # the groove running along it
        if record:
            rx, ry, rr = F(66, 20)[0], F(66, 20)[1], 22 * F.s
            poly(self.m, ellipse_pts(rx, ry, rr + 2.4, rr + 2.4, 0, 60))
            for k, r in enumerate(np.linspace(rr - 2.5, rr * 0.42, 7)):
                pts = ellipse_pts(rx, ry, r, r, 0.3 * k, 60)
                stroke(self.w, pts[3 + k:52 - k], 0.8)
            poly(self.b, ellipse_pts(rx, ry, rr * 0.34, rr * 0.34, 0, 32))
            poly(self.i, ellipse_pts(rx, ry, 1.6, 1.6, 0, 12))
            stroke(self.i, ellipse_pts(rx, ry, rr * 0.25, rr * 0.25, 0, 24)[2:20], 0.8)
            # the bite: a notch out of the rim
            poly(self.m, [(rx + rr * 0.7, ry - rr * 0.2), (rx + rr * 1.15, ry - rr * 0.45), (rx + rr * 1.15, ry + rr * 0.05)], fill=0)

    def leg(self, pts, w, rng):
        """Bones end to end (upper leg, shin, cannon) with knuckles and a split hoof."""
        for a, b in zip(pts, pts[1:]):
            self.long_bone(a, b, w, rng)
            w *= 0.86
        (x0, y0), (x1, y1) = pts[-2], pts[-1]
        a = math.atan2(y1 - y0, x1 - x0)
        for off in (-0.35, 0.35):
            tip = (x1 + math.cos(a + off) * w * 1.6, y1 + math.sin(a + off) * w * 1.6)
            taper(self.b, [(x1, y1), tip], w * 0.55, w * 0.25)
            stroke(self.i, [(x1 + math.cos(a + off) * w * 0.5, y1 + math.sin(a + off) * w * 0.5), tip], 0.8)

    def fly(self, cx, cy, s, ang, rng):
        """A housefly from above: navy body, white veined wings, ink legs."""
        F = Frame(cx, cy, s, ang)
        for side in (-1, 1):
            wing = [(2, 0), (-6, -16 * side), (-22, -24 * side), (-36, -20 * side), (-40, -12 * side), (-28, -4 * side), (-6, 2 * side)]
            poly(self.b, F.pts(catmull(wing + [wing[0]], 6)))
            for v in range(4):
                ty = -(6 + v * 4.5) * side
                stroke(self.i, F.pts(catmull([(0, 0), (-14, ty * 1.2), (-30 - v * 2, ty * 1.0 - 2 * side), (-38, ty * 0.6 - 4 * side)], 6)), 1.1)
            for c in range(3):
                x = -14 - c * 8
                stroke(self.i, F.pts([(x, -(8 + c) * side), (x - 3, -(18 + c * 1.5) * side)]), 0.9)
        poly(self.m, F.pts(ellipse_pts(-10, 0, 12, 7, 0, 28)))           # abdomen
        poly(self.m, F.pts(ellipse_pts(4, 0, 7, 7.5, 0, 24)))             # thorax
        poly(self.m, F.pts(ellipse_pts(13, 0, 5, 6.5, 0, 20)))            # head
        for side in (-1, 1):
            poly(self.b, F.pts(ellipse_pts(14, 4 * side, 2.6, 3.2, 0, 14)))   # the eyes
            poly(self.i, F.pts(ellipse_pts(14.6, 4.4 * side, 1.0, 1.2, 0, 10)))
            for k, (bx, by) in enumerate(((6, 5), (2, 6), (-2, 6))):
                knee = (bx + 4 - k * 6, (by + 9) * side)
                foot = (bx + 10 - k * 12, (by + 16) * side)
                stroke(self.i, F.pts([(bx, by * side), knee, foot]), 1.2)
        for k in range(3):
            stroke(self.w, F.pts([(-4 - k * 6, -5), (-4 - k * 6, 5)]), 0.8)


def mask_np(im):
    return np.asarray(im, np.float32) / 255.0


def smooth(m, r, thr=0.5):
    """Round the corners of a mask, like a screen print's ink spread."""
    im = Image.fromarray((np.clip(m, 0, 1) * 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(r * K))
    a = mask_np(im)
    return np.clip((a - thr) * 8.0 + 0.5, 0, 1)


def noise_field(rng, cells):
    small = Image.fromarray((rng.random((cells[1], cells[0])) * 255).astype(np.uint8), "L")
    return mask_np(small.resize((W, H), Image.BICUBIC))


# ----------------------------------------------------------------------------------------------------- the picture
def paint_art():
    A = Art()
    rng = np.random.default_rng(1475)

    # ---- the big goat, leaning in from the top right: skull up there, spine sweeping down through the middle -------
    spine_path = [(262, 128), (236, 168), (214, 214), (196, 262), (170, 312), (138, 350), (104, 372), (70, 380)]
    # its body, in navy: neck, chest, belly, haunch, and the shadow it throws
    for p, rx, ry in (((246, 150), 34, 30), ((214, 236), 66, 54), ((196, 300), 70, 52), ((150, 352), 64, 44),
                      ((230, 382), 96, 40), ((118, 410), 52, 34)):
        poly(A.m, ellipse_pts(p[0], p[1], rx, ry, 0.4, 48))
    taper(A.m, catmull(spine_path, 10), 46, 30)
    verts = A.spine(spine_path, 17, 8, rng, side=1)
    A.ribs(verts, range(2, 10), 78, 0.55, 8.0, rng, side=1)
    A.ribs(verts, range(3, 9), 36, 0.35, 4.6, rng, side=-1)   # the far side, short
    # pelvis
    pel = [(126, 344), (150, 330), (168, 346), (160, 374), (134, 386), (112, 372)]
    poly(A.b, catmull(pel + [pel[0]], 5))
    poly(A.i, ellipse_pts(140, 360, 9, 7, 0.5, 20))
    stroke(A.i, catmull([(118, 352), (140, 346), (158, 352)], 5), 1.0)
    # legs: front pair forward to the right, hind pair kicking down to the left
    for pts, w in (([(240, 196), (284, 246), (322, 300), (346, 338)], 14),
                   ([(228, 206), (262, 262), (286, 322), (300, 356)], 11),
                   ([(146, 366), (104, 410), (70, 448), (42, 482)], 14),
                   ([(132, 378), (110, 428), (122, 470), (110, 506)], 11)):
        taper(A.m, pts, w * 2.4, w * 1.5)
        A.leg(pts, w, rng)
    # tail bones
    A.spine([(70, 380), (50, 372), (32, 352), (22, 330)], 6, 3.5, rng, side=1)
    # the skull, top right, biting a record
    A.skull(Frame(296, 92, 1.0, 22, flip=False), rng, record=True)

    # ---- the little goat tumbling head first down the left side -----------------------------------------------------
    poly(A.m, ellipse_pts(58, 150, 46, 70, 0.25, 48))
    taper(A.m, catmull([(78, 40), (60, 96), (48, 160), (40, 230)], 8), 30, 18)
    v2 = A.spine([(84, 56), (66, 104), (52, 156), (42, 214), (30, 262)], 12, 6, rng, side=-1)
    A.ribs(v2, range(1, 7), 46, 0.5, 5.6, rng, side=-1)
    A.skull(Frame(92, 40, 0.62, -118, flip=True), rng)
    for pts, w in (([(50, 150), (92, 150), (128, 132)], 9), ([(46, 172), (84, 190), (118, 176)], 8),
                   ([(38, 236), (14, 266), (8, 300)], 8)):
        taper(A.m, pts, w * 2.2, w * 1.4)
        A.leg(pts, w, rng)

    # ---- loose bones and flies, on the orange ------------------------------------------------------------------------
    A.long_bone((146, 26), (228, 50), 14, rng)
    A.long_bone((296, 462), (370, 420), 15, rng)
    A.long_bone((334, 226), (376, 252), 11, rng)
    A.long_bone((8, 330), (36, 410), 11, rng)
    A.long_bone((178, 470), (252, 500), 12, rng)
    A.fly(104, 300, 1.25, -60, rng)
    A.fly(262, 480, 1.2, 200, rng)
    A.fly(352, 372, 1.0, 120, rng)

    return A


def compose(A):
    rng = np.random.default_rng(2026)
    mass = smooth(mask_np(A.mass), 2.2)
    bone = smooth(mask_np(A.bone), 0.5)
    ink = np.clip(mask_np(A.ink.filter(ImageFilter.GaussianBlur(0.6))) * 1.2, 0, 1)
    wl = np.clip(mask_np(A.wl.filter(ImageFilter.GaussianBlur(0.6))) * 1.1, 0, 1)
    # distances in face units from the navy edge, outside and inside, and from the bones
    m_in = mass >= 0.5
    d_out = ndi.distance_transform_edt(~m_in) / K
    d_in = ndi.distance_transform_edt(m_in) / K
    d_bone = ndi.distance_transform_edt(bone < 0.5) / K

    def line(d, r, w):
        return np.clip((w * 0.5 - np.abs(d - r)) * K, 0, 1)

    n = [noise_field(rng, (9 + i, 12 + i)) for i in range(5)]

    def broken(m, nz, keep):
        return m * np.clip((nz - (1 - keep)) * 8.0, 0, 1)

    # echo lines on the orange: the print's thin navy contours, the nearer ones more complete
    echo = np.zeros_like(mass)
    for k, (r, w, keep) in enumerate(((4.5, 1.6, 0.78), (10.0, 1.3, 0.42), (16.0, 1.1, 0.18))):
        echo = np.maximum(echo, broken(line(d_out, r, w), n[k], keep))
    # white contour lines just inside the navy
    inner = np.maximum(broken(line(d_in, 3.6, 1.2), n[1], 0.62), broken(line(d_in, 7.0, 1.0), n[3], 0.35))
    outline = line(d_bone, 0.9, 2.0) * (bone < 0.99)

    rgb = np.empty((H, W, 3), np.float32)
    rgb[:] = ORANGE

    def lay(m, col):
        nonlocal rgb
        rgb = rgb * (1 - m)[..., None] + np.array(col, np.float32) * m[..., None]

    lay(mass, NAVY)
    lay(echo * (1 - mass), NAVY)
    lay(np.maximum(wl, inner) * mass * (1 - bone), WHITE)
    lay(outline, NAVY)
    lay(bone, WHITE)
    lay(ink * np.maximum(bone, 1 - mass), NAVY)       # ink details read on bone and orange, not on navy
    # the ink sits a touch unevenly, as screen ink does
    rgb += rng.normal(0, 1.4, rgb.shape).astype(np.float32)
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")


# ---------------------------------------------------------------------------------------------------------- lettering
def vfont(size, weight="Bold"):
    f = ImageFont.truetype(FONT, int(round(size * K)))
    f.set_variation_by_name(weight)
    return f


def rounded_text(text, size, weight="Bold", round_r=0.035):
    """Text as an L mask with its corners rounded (blur and threshold), like the print's soft lowercase."""
    f = vfont(size, weight)
    l, t, r, b = f.getbbox(text)
    pad = int(size * K * 0.5)
    im = Image.new("L", (r - l + 2 * pad, b - t + 2 * pad), 0)
    ImageDraw.Draw(im).text((pad - l, pad - t), text, font=f, fill=255)
    im = im.filter(ImageFilter.GaussianBlur(size * K * round_r))
    return im.point(lambda v: 255 if v > 118 else (0 if v < 100 else (v - 100) * 14))


def put_text(face, text, cx, cy, size, weight="Bold", edge=0.16, shadow=0.0, round_r=0.035):
    """White lowercase with a navy outline (and an optional navy drop shadow), centred at face units (cx, cy)."""
    m = rounded_text(text, size, weight, round_r)
    e = max(2, int(size * K * edge))
    big = Image.new("L", (m.width + 4 * e, m.height + 4 * e), 0)
    big.paste(m, (2 * e, 2 * e))
    out = big.filter(ImageFilter.MaxFilter(2 * (e // 2) + 1)).filter(ImageFilter.GaussianBlur(e * 0.5))
    out = out.point(lambda v: min(255, v * 3))
    x0, y0 = int(cx * K - big.width / 2), int(cy * K - big.height / 2)
    if shadow:
        sh = int(size * K * shadow)
        nav = Image.new("RGBA", big.size, NAVY + (255,))
        nav.putalpha(out)
        face.alpha_composite(nav, (x0 + sh, y0 + sh))
    nav = Image.new("RGBA", big.size, NAVY + (255,))
    nav.putalpha(out)
    face.alpha_composite(nav, (x0, y0))
    wh = Image.new("RGBA", big.size, WHITE + (255,))
    wh.putalpha(big)
    face.alpha_composite(wh, (x0, y0))


def letter(face):
    lab = 15.5
    for name, text in (("Grab", "grab"), ("Mix", "mix"), ("Pitch", "pitch"), ("Size", "size"), ("Volume", "volume")):
        u, v = G.KNOBS[name]
        put_text(face, text, u, v + G.KNOB_R + 13, lab, "SemiBold")
    for key, text in (("AGR", "AGR"), ("XPD", "XPD"), ("FR", "F/R")):
        u, v = G.TOGGLES[key]
        put_text(face, text, u, v + 27, 14, "SemiBold")
    for key, text in (("Hold", "grab"), ("Engage", "bypass")):
        u, v = G.FEET[key]
        put_text(face, text, u, v + 58, lab, "SemiBold")
    # the maker's place above the wordmark: the hand-lettered Greasy, white with a navy edge
    cx = G.FW / 2.0
    gm = gc_mark.greasy(int(23 * K))
    pad = 8
    big = Image.new("L", (gm.width + 2 * pad, gm.height + 2 * pad), 0)
    big.paste(gm, (pad, pad))
    edge = big.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(2))
    x0, y0 = int(cx * K - big.width / 2), int(340 * K - big.height / 2)
    for m, col in ((edge.point(lambda v: min(255, v * 3)), NAVY), (big, WHITE)):
        im = Image.new("RGBA", big.size, col + (255,))
        im.putalpha(m)
        face.alpha_composite(im, (x0, y0))
    put_text(face, "grazerz", cx, 371, 50, "Bold", edge=0.075, shadow=0.07, round_r=0.05)
    put_text(face, "micro slice repeater", cx + 30, 400, 13, "SemiBold", edge=0.18)


def main():
    face = compose(paint_art())
    letter(face)
    out = os.path.join(HERE, "chassis")
    os.makedirs(out, exist_ok=True)
    face.convert("RGB").save(os.path.join(out, "face.png"), optimize=True)
    if "--show" in sys.argv:
        face.convert("RGB").resize((W // 2, H // 2), Image.LANCZOS).save(os.path.join(out, "face_check.png"))
    print("face.png", face.size)


if __name__ == "__main__":
    main()
