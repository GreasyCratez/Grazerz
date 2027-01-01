#!/usr/bin/env python3
"""Grazerz skin. The pedal upright, an EXP treadle page, and the BENT board.

PEDAL  A straight-on orange enclosure: four jacks on the top lip, volume over the row, grab / mix / pitch / size
       as white fluted knobs, three chrome bat toggles, two round chrome footswitches. The slate blotch and the
       line art are the same kind of drawing as the real face. The spin: the body of the animal is a record, and
       the goat has its head in a crate, eating another. "grazerz" is our wordmark. "greasycratez" sits where the
       maker's script sat. The right-hand panel is ours (it says so).
EXP    The expression treadle, plus Edge, Width, Sync and Trails.
BENT   REV GC-75, ink-blue mask, the grazing goat.

Q-Links are vertical columns. A Grab. B Mix / AGR. C Pitch / XPD. D Size / F/R. Volume sits in the gap
between Mix and Pitch, as on the pedal, so it is touch on this page and the first program-mode knob.
The footswitches sit under the wordmark, so a frame down to them would cut it: they are touch here.
Expression is column A on EXP.

0.2.1: both pedal pages lie on the butcher-block desk (tools/chassis/desk.png, tools/desk_wood.py) with wood showing
round the deck; the pedal is at 95 %. BENT is untouched.

Usage: make_skin.py <build/params.json> <out skins dir> [--preview <dir>]
MIT, (c) 2026 GreasyCratez.
"""
import argparse
import colorsys
import json
import math
import os
import shutil
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
import gc_mark  # noqa: E402
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, menu_overlay_data, overlay_component)
import bent_board  # noqa: E402
import bent_spec  # noqa: E402

MARK_W = 168
CHASSIS = os.path.join(HERE, "chassis")
with open(os.path.join(CHASSIS, "anchors.json"), encoding="utf-8") as _f:
    ANCH = json.load(_f)
FONT_SCRIPT = os.path.join(HERE, "fonts", "SedgwickAve-Regular.ttf")
FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_JURA = os.path.join(HERE, "fonts", "Jura-VF.ttf")

PARAMS = ["Volume", "Grab", "AGR", "Hold", "Mix", "XPD", "Pitch", "Size", "F/R", "Engage",
          "Expression", "Edge", "Width", "Sync", "Trails",
          "Bit Rot", "Crystal", "Scatter", "Loopback", "Sag", "Ghost", "Chew", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
CHOICES = {"Chew": ["Whole", "Chew", "Swarm"]}
BOOLS = {
    "AGR": ("Off", "On"), "Hold": ("Off", "On"), "XPD": ("Pitch", "Size"), "F/R": ("Fwd", "Rev"),
    "Engage": ("Bypass", "On"), "Sync": ("Off", "On"), "Trails": ("Off", "On"), "Bend": ("Off", "On"),
}


def H(name):
    return "Parameter %d" % P[name]


def mute(rgb, sat=0.78, val=0.94):
    h, s, v = colorsys.rgb_to_hsv(*[c / 255 for c in rgb])
    r, g, b = colorsys.hsv_to_rgb(h, s * sat, min(1.0, v * val))
    return (int(r * 255), int(g * 255), int(b * 255))


# The enamel, sampled from briefs/Grazerz-ref/photo_front.jpg (lower-right wall, away from the
# highlight). The top of the photo is washed toward (250, 205, 121); the paint itself is this orange.
ORANGE = (236, 132, 40)
ORANGE_HI = (252, 188, 108)
ORANGE_LO = (188, 92, 26)
BLOTCH = (58, 74, 90)
PAPER = (244, 236, 222)
INK = (32, 24, 28)
AMBER = (232, 146, 48)
RED = (214, 36, 32)
METAL = (148, 142, 128)
FLAKE = (224, 218, 202)
SLOT = (42, 26, 22)
# Terracotta ink on the taupe panel: the family's panel, this pedal's colour.
PANEL_INK = (112, 34, 12)                 # rust, dark enough to read on the stone panel
PANEL_SOFT = (104, 44, 24)
INK_DARK = (48, 32, 26)
BG_TOP, BG_BOT = (36, 28, 24), (14, 12, 11)
W, HT = 1280, 628
SS = 3
SWEEP = 280.0

# Pedal plate. The arithmetic below is the clearance budget: jack labels end above the volume frame, the
# row clears volume, the toggles clear the row, the script clears the toggle frames, the feet clear the word.
PED_X, PED_Y, PED_W, PED_H = 16, 6, 500, 616
KX = (116, 216, 316, 416)          # grab, mix, pitch, size, symmetric on the plate
VOL_X = (KX[1] + KX[2]) // 2       # volume sits in the gap, above mix and pitch, as on the pedal
VOL_Y, KY = 106, 226
KNOB = 64
CW, GAP, VAL_H = 78, 26, 16
FRAME = 7
TOG_Y, TOG_W, TOG_H = 316, 64, 74
FOOT, FOOT_Y = 66, 560
LED, LED_Y = 26, 348
LED_HOLD = (142, LED_Y)            # left of AGR, below Grab's short frame
LED_ENG = (486, LED_Y)             # right of F/R, inside the plate, clear of the column frame
SCRIPT_Y, WORD_CY, WORD_H = 420, 468, 50
OB_X, OB_Y, OB_W, OB_H = 530, 6, 736, 616
OBK = 58
OB_CX = (660, 860, 1060)
OB_CY = 196
KEY_W, KEY_H = 156, 48
SYNC_XY = (620, 318)
TRAILS_XY = (820, 318)


# The deck (right of the rendered pedal): four Q-Link columns. Volume, the footswitches and every face control are touch.
MARGIN = 26                       # wood showing round the deck
GAP_DECK = 22                     # wood between the pedal and the deck


def _pedal_right():
    """The pedal's right-most solid pixel on the screen (its side wall), read off the plate."""
    a = np.asarray(Image.open(os.path.join(CHASSIS, "pedal.png")).convert("RGBA"))[..., 3]
    return int(np.where((a > 200).any(axis=0))[0].max())


DECK_X = _pedal_right() + GAP_DECK
DECK = (DECK_X, MARGIN, W - MARGIN - DECK_X, HT - 2 * MARGIN)
_MID = DECK_X + DECK[2] // 2
DCX = (_MID - 315, _MID - 105, _MID + 105, _MID + 315)
DK, DCW, DPW = 76, 120, 92        # deck knob, its cell width, its value window
DK_TOP = 140                      # knob top
DT_Y = 300                        # toggle row top
VOL_TOP = 290                     # Volume knob top (column A, second row)
D_FOOT_Y = 452
FACE_S = 72
LEDP = 22


def font(path, size):
    return ImageFont.truetype(path, size)


def jura(size, weight="Bold"):
    f = ImageFont.truetype(FONT_JURA, size)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


def rgba(rgb, a=255):
    return (rgb[0], rgb[1], rgb[2], a)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(a + (b - a) * t) for a, b in zip(c1, c2))


def comp(dst, src, pos=(0, 0)):
    if src.mode != "RGBA":
        src = src.convert("RGBA")
    if dst.mode == "RGB":
        dst.paste(src, pos, src)
    else:
        dst.alpha_composite(src, pos)


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def linear(w, h, c1, c2):
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    arr = np.array(c1, np.float32) * (1 - t)[..., None] + np.array(c2, np.float32) * t[..., None]
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB").resize((w, h))   # arr is 1 px wide


def blur_arr(a, r):
    im = Image.fromarray(np.clip(a * 255, 0, 255).astype(np.uint8), "L").filter(ImageFilter.GaussianBlur(r))
    return np.asarray(im, np.float32) / 255.0


def rr_mask(w, h, r, k=1):
    m = Image.new("L", (w * k, h * k), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=int(r * k), fill=255)
    return m


def lit(height, albedo, light=(-0.48, -0.62, 0.62), amb=0.55, diff=0.55, spec=0.16, shin=22.0):
    gy, gx = np.gradient(height.astype(np.float32))
    n = np.dstack([-gx, -gy, np.ones_like(height)])
    n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-8
    L = np.array(light, np.float32)
    L /= np.linalg.norm(L)
    dif = np.clip((n * L).sum(2), 0, 1)
    Hv = L + np.array([0, 0, 1], np.float32)
    Hv /= np.linalg.norm(Hv)
    sp = np.clip((n * Hv).sum(2), 0, 1) ** shin
    return albedo * (amb + diff * dif)[..., None] + 255.0 * spec * sp[..., None]


def chrome(height, base=200.0):
    gy, gx = np.gradient(height.astype(np.float32))
    n = np.dstack([-gx, -gy, np.ones_like(height)])
    n /= np.linalg.norm(n, axis=2, keepdims=True) + 1e-8
    ny, nx = n[..., 1], n[..., 0]
    env = 0.55 + 0.45 * np.tanh(-ny * 4.0)
    env = env - 0.55 * np.exp(-((ny - 0.18) / 0.10) ** 2)
    env = env + 0.25 * np.exp(-((nx + 0.45) / 0.25) ** 2)
    v = np.clip(env, 0.05, 1.0) * base + 40
    return np.dstack([v, v * 0.99, v * 0.96])


def flake_metal(w, h, base, seed, flake=0.006, grain=3.0):
    rng = np.random.default_rng(seed)
    a = np.zeros((h, w, 3), np.float32) + np.array(base, np.float32)
    mott = rng.normal(0, 1, (h // 8 + 2, w // 8 + 2)).astype(np.float32)
    mott = np.asarray(Image.fromarray(np.clip(mott * 40 + 128, 0, 255).astype(np.uint8), "L").resize((w, h), Image.BICUBIC),
                      np.float32) / 40 - 3.2
    a += mott[..., None] * 1.6
    a += rng.normal(0, grain, (h, w))[..., None]
    sp = rng.random((h, w))
    a[sp < flake] = a[sp < flake] * 0.35 + np.array(FLAKE, np.float32) * 0.65
    a[sp > 1 - flake * 0.6] *= 0.86
    return a


def frac_to_angle(f, sweep=SWEEP):
    return math.radians(-90 - sweep / 2 + sweep * f)


def tracked(d, xy, text, fnt, fill, track=1.4, anchor="mm"):
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (max(0, len(text) - 1))
    x = xy[0] - (total / 2 if anchor[0] == "m" else total if anchor[0] == "r" else 0)
    y = xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill, anchor="lm")
        x += w_ + track
    return total


def text_width(text, fnt, track):
    d = ImageDraw.Draw(Image.new("L", (8, 8)))
    return sum(d.textlength(ch, font=fnt) for ch in text) + track * max(0, len(text) - 1)


def fit_label(dst, xy, text, fnt, fill, max_w, track=0.6):
    w = text_width(text, fnt, track)
    hgt = int(fnt.size * 1.8)
    t = Image.new("RGBA", (max(1, int(w + fnt.size)), hgt), (0, 0, 0, 0))
    tracked(ImageDraw.Draw(t), (t.width / 2, hgt / 2), text, fnt, fill, track=track)
    if w > max_w:
        t = t.resize((max(1, int(t.width * max_w / w)), hgt), Image.LANCZOS)
    comp(dst, t, (int(round(xy[0] - t.width / 2)), int(round(xy[1] - hgt / 2))))


def halo_text(d, xy, text, fnt, fill, anchor="mm"):
    x, y = xy
    for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1), (0, 1), (0, -1)):
        d.text((x + dx, y + dy), text, font=fnt, fill=(28, 16, 14, 200), anchor=anchor)
    d.text(xy, text, font=fnt, fill=fill, anchor=anchor)


# ------------------------------------------------------------------------------------------------------------------
# Hardware
# ------------------------------------------------------------------------------------------------------------------
_knob_cache = {}


def knob_base(size, albedo):
    key = (size, albedo)
    if key in _knob_cache:
        return _knob_cache[key]
    big = size * SS
    c = big / 2.0
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx + 0.5 - c, yy + 0.5 - c
    r = np.hypot(dx, dy)
    th = np.arctan2(dy, dx)
    R0 = big * 0.455
    groove = (0.5 - 0.5 * np.cos(20 * th)) ** 2
    Rs = R0 * (1 - 0.032 * groove)
    inside = np.clip((Rs - r) / 1.5 + 0.5, 0, 1)
    Rt = R0 * 0.70
    skirt = np.clip((Rs - r) / (Rs - Rt + 1e-3), 0, 1)
    h = 0.20 * big * (1 - (1 - skirt) ** 1.55)
    band = (r > Rt * 0.96) * skirt
    h = h - 0.024 * big * groove * band
    lip = np.exp(-((r - Rt) / (0.032 * big)) ** 2)
    h = h + 0.012 * big * lip
    h = h + 0.012 * big * np.sqrt(np.clip(1 - (r / (Rt * 0.98)) ** 2, 0, 1))
    k3 = np.array((0.25, 0.5, 0.25), np.float32)
    for ax in (0, 1):
        h = np.apply_along_axis(lambda v: np.convolve(v, k3, mode="same"), ax, h)
    alb = np.zeros((big, big, 3), np.float32) + np.array(albedo, np.float32)
    rgb = lit(h, alb, amb=0.50, diff=0.78, spec=0.14, shin=16.0)
    sheen = np.exp(-(((dx + 0.14 * big) / (0.22 * big)) ** 2 + ((dy + 0.16 * big) / (0.13 * big)) ** 2))
    rgb += 16 * sheen[..., None] * (r < Rt)[..., None]
    rim = np.clip(1 - np.abs(r - Rs * 0.98) / (0.012 * big), 0, 1) * (1 - groove) * np.clip(-(dx + dy) / (r + 1), 0, 1)
    rgb += 28 * rim[..., None]
    im = np.dstack([np.clip(rgb, 0, 255), inside * 255]).astype(np.uint8)
    knob = Image.fromarray(im, "RGBA")
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - R0 + big * 0.03, c - R0 + big * 0.05, c + R0 + big * 0.05, c + R0 + big * 0.08],
                               fill=(0, 0, 0, 150))
    sh = sh.filter(ImageFilter.GaussianBlur(big * 0.028))
    out = Image.alpha_composite(sh, knob)
    _knob_cache[key] = out
    return out


def _pointer(d, c, ang, r0, r1, pw, col):
    ux, uy = math.cos(ang), math.sin(ang)
    p0 = (c + ux * r0, c + uy * r0)
    p1 = (c + ux * r1, c + uy * r1)
    off = (SS * 0.45, SS * 0.7)
    shadow = (0, 0, 0, 90)
    d.line([(p0[0] + off[0], p0[1] + off[1]), (p1[0] + off[0], p1[1] + off[1])], fill=shadow, width=int(pw))
    d.line([p0, p1], fill=col, width=int(pw))
    for x, y in (p0, p1):
        d.ellipse([x - pw / 2, y - pw / 2, x + pw / 2, y + pw / 2], fill=col)


def knob_strip(size, frames=127, albedo=(232, 230, 224), pointer=(28, 22, 20, 255), ring=None):
    cap = size if ring is None else int(round(size * 0.78))
    base = knob_base(cap, albedo)
    big = size * SS
    c = big / 2.0
    co = (big - cap * SS) // 2
    capc = cap * SS / 2.0
    R0 = cap * SS * 0.455
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    pw = max(2.2 * SS, big * 0.034)
    ra = big * 0.46
    rw = max(2.2 * SS, big * 0.048)
    box = [c - ra, c - ra, c + ra, c + ra]
    a_lo = -90 - SWEEP / 2
    for fi in range(frames):
        f = fi / (frames - 1) if frames > 1 else 0
        ang = frac_to_angle(f)
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        if ring is not None:
            d = ImageDraw.Draw(im)
            d.arc(box, a_lo, a_lo + SWEEP, fill=(48, 40, 34, 210), width=int(rw))
            if f > 0.012:
                glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
                ImageDraw.Draw(glow).arc(box, a_lo, a_lo + SWEEP * f, fill=rgba(ORANGE_HI, 140), width=int(rw * 2.0))
                im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(rw * 0.55)))
                ImageDraw.Draw(im).arc(box, a_lo, a_lo + SWEEP * f, fill=rgba(ORANGE), width=int(rw))
        im.alpha_composite(base, (co, co))
        d = ImageDraw.Draw(im)
        _pointer(d, co + capc, ang, R0 * 0.14, R0 * 0.90, pw, pointer)
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def lamp_led(size, colour, frames_lit):
    out = Image.new("RGBA", (size, size * len(frames_lit)), (0, 0, 0, 0))
    big = size * SS
    c = big / 2
    for fi, on in enumerate(frames_lit):
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.ellipse([c - big * 0.40, c - big * 0.40, c + big * 0.40, c + big * 0.40], fill=(28, 22, 20, 255))
        d.ellipse([c - big * 0.40, c - big * 0.40, c + big * 0.40, c + big * 0.40], outline=(96, 84, 72, 255), width=max(1, SS))
        yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
        rr = np.hypot(xx + 0.5 - c, yy + 0.5 - c) / (big * 0.28)
        lo = np.array(colour if on else mix(colour, (18, 14, 12), 0.86), np.float32)
        hi = np.array(mix(colour, (255, 244, 220), 0.55) if on else mix(colour, (36, 26, 22), 0.72), np.float32)
        t = np.clip(np.hypot(xx + 0.5 - c * 0.82, yy + 0.5 - c * 0.78) / (big * 0.26), 0, 1)[..., None]
        lens = hi * (1 - t) + lo * t
        a = np.clip(1 - rr, 0, 1) * 255
        im = Image.alpha_composite(im, Image.fromarray(np.dstack([np.clip(lens, 0, 255), a]).astype(np.uint8), "RGBA"))
        if on:
            hl = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(hl).ellipse([c - big * 0.14, c - big * 0.16, c - big * 0.02, c - big * 0.05], fill=(255, 255, 255, 170))
            im = Image.alpha_composite(im, hl.filter(ImageFilter.GaussianBlur(SS * 0.6)))
        out.paste(downsample(im, size, size), (0, fi * size))
    return out


def screw(size=16):
    big = size * SS
    c = big / 2.0
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    r = np.hypot(xx + 0.5 - c, yy + 0.5 - c)
    R = big * 0.42
    h = np.sqrt(np.clip(1 - (r / R) ** 2, 0, 1)) * big * 0.16
    col = chrome(h, 165.0)
    a = np.clip((R - r) / 1.4 + 0.5, 0, 1) * 255
    im = Image.fromarray(np.dstack([np.clip(col, 0, 255), a]).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    d.line([(c - R * 0.55, c), (c + R * 0.55, c)], fill=(50, 48, 46, 255), width=max(1, int(big * 0.08)))
    return downsample(im, size, size)


def jack_nut(size=22):
    """A top-mounted jack seen straight on: a chrome nut and a dark hole."""
    big = size * SS
    c = big / 2.0
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    r = np.hypot(xx + 0.5 - c, yy + 0.5 - c)
    R = big * 0.46
    h = np.clip((R - r) / (0.18 * R), 0, 1) * big * 0.08
    h = np.where(r < R * 0.42, h * 0.3, h)
    col = chrome(h, 185.0)
    a = np.clip((R - r) / 1.3 + 0.5, 0, 1)
    col = np.where((r < R * 0.34)[..., None], np.array((28, 24, 22), np.float32), col)
    im = Image.fromarray(np.dstack([np.clip(col, 0, 255), a * 255]).astype(np.uint8), "RGBA")
    return downsample(im, size, size)


def foot_image(on, jewel):
    """A round chrome footswitch. The chrome is the same either way; a small lamp in the dome shows the state."""
    s = FOOT + 8
    big = s * SS
    c = big / 2.0
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    r = np.hypot(xx + 0.5 - c, yy + 0.5 - c)
    R = big * 0.44
    nut = r < R
    washer = r < R * 0.72
    dome_r = R * 0.50
    dome = r < dome_r
    h = np.clip((R - r) / (0.12 * R), 0, 1) ** 0.65 * 0.10 * R
    h = np.where(washer, 0.12 * R, h)
    h = np.where(dome, 0.16 * R + 0.10 * R * np.sqrt(np.clip(1 - (r / dome_r) ** 2, 0, 1)), h)
    col = chrome(h, 198.0)
    seam = (np.abs(r - R * 0.72) < SS * 0.8) | (np.abs(r - dome_r) < SS * 0.9)
    col = np.where(seam[..., None], col * 0.45, col)
    if on:
        lamp = r < dome_r * 0.28
        col = np.where(lamp[..., None], np.array(jewel, np.float32), col)
    a = np.clip((R - r) / 1.4 + 0.5, 0, 1) * nut
    im = Image.fromarray(np.dstack([np.clip(col, 0, 255), a * 255]).astype(np.uint8), "RGBA")
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([c - R + 4, c - R + 8, c + R + 8, c + R + 14], fill=(0, 0, 0, 140))
    return downsample(Image.alpha_composite(sh.filter(ImageFilter.GaussianBlur(big * 0.035)), im), s, s)


def toggle_image(right, w, h):
    """A mini bat toggle. Both positions are bright chrome; left is off, right is on. The lower band is clear
    so the script name, painted on the enamel, shows through."""
    bw, bh = w * SS, h * SS
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    # the nut lives in the top square
    side = w * SS
    yy, xx = np.mgrid[0:side, 0:side].astype(np.float32)
    c = side / 2.0
    r = np.hypot(xx + 0.5 - c, yy + 0.5 - c)
    R = side * 0.40
    hgt = np.clip((R - r) / (0.16 * R), 0, 1) * side * 0.06
    bush = r < R * 0.38
    hgt = np.where(bush, hgt * 0.25, hgt)
    col = chrome(hgt, 190.0)
    col = np.where(bush[..., None], np.array((36, 32, 30), np.float32), col)
    a = np.clip((R - r) / 1.3 + 0.5, 0, 1)
    nut = Image.fromarray(np.dstack([np.clip(col, 0, 255), a * 255]).astype(np.uint8), "RGBA")
    im.alpha_composite(nut, (0, 0))
    d = ImageDraw.Draw(im)
    ang = math.radians(58 if right else -58)
    length = side * 0.46
    x1 = c + math.sin(ang) * length
    y1 = c - math.cos(ang) * length * 0.92
    d.line([(c, c), (x1, y1)], fill=(214, 210, 202, 255), width=int(SS * 3.4))
    d.ellipse([x1 - SS * 3.6, y1 - SS * 2.4, x1 + SS * 3.6, y1 + SS * 2.4], fill=(232, 228, 218, 255))
    d.ellipse([c - SS * 2.2, c - SS * 2.2, c + SS * 2.2, c + SS * 2.2], fill=(150, 146, 140, 255))
    return downsample(im, w, h)


def key_cap(w, h, text, on, lamp):
    bw, bh = w * SS, h * SS
    im = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    sh = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([SS * 2, SS * 4, bw - SS, bh - SS], radius=SS * 8, fill=(0, 0, 0, 110))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(SS * 2)))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, bw - SS * 2, bh - SS * 4], radius=SS * 8, fill=(52, 46, 40, 255))
    cap = linear(bw - SS * 8, bh - SS * 12, (186, 178, 164) if not on else (168, 150, 132),
                 (140, 132, 118) if not on else (124, 108, 92)).convert("RGBA")
    # linear() is vertical; crop-paste the cap
    m = Image.new("L", cap.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, cap.width - 1, cap.height - 1], radius=SS * 6, fill=255)
    im.paste(cap, (SS * 3, SS * 3), m)
    d = ImageDraw.Draw(im)
    d.line([(SS * 10, SS * 4), (bw - SS * 12, SS * 4)], fill=(236, 230, 216, 130), width=SS)
    lx, ly, lr = SS * 16, (bh - SS * 4) / 2, SS * 5
    if on:
        g = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([lx - lr * 2.6, ly - lr * 2.6, lx + lr * 2.6, ly + lr * 2.6], fill=rgba(lamp, 150))
        im = Image.alpha_composite(im, g.filter(ImageFilter.GaussianBlur(SS * 2.5)))
        d = ImageDraw.Draw(im)
    d.ellipse([lx - lr, ly - lr, lx + lr, ly + lr], fill=rgba(mix(lamp, (255, 236, 210), 0.35) if on else mix(lamp, (30, 22, 18), 0.75)))
    tracked(d, ((bw - SS * 2) / 2 + SS * 6, (bh - SS * 4) / 2), text, jura(int(15 * SS)), rgba(INK_DARK), track=SS * 1.2)
    return downsample(im, w, h)


def treadle_strip(frames=48):
    w, h = 230, 150
    strip = Image.new("RGBA", (w, h * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(big)
        bx0, by = 16 * SS, (h - 28) * SS
        d.rounded_rectangle([bx0, by - 18 * SS, (w - 16) * SS, by + 4 * SS], radius=SS * 5, fill=(44, 38, 34, 255))
        d.line([(bx0 + 8 * SS, by - 16 * SS), ((w - 24) * SS, by - 16 * SS)], fill=(120, 100, 82, 255), width=SS)
        ang = math.radians(14 - 16 * v)
        hx, hy = bx0 + 14 * SS, by - 20 * SS
        L = (w - 52) * SS
        ux, uy = math.cos(ang), -math.sin(ang)
        nx, ny = -uy, ux
        th = 12 * SS
        poly = [(hx, hy), (hx + ux * L, hy + uy * L),
                (hx + ux * L - nx * th, hy + uy * L - ny * th), (hx - nx * th, hy - ny * th)]
        d.polygon(poly, fill=(62, 48, 40, 255))
        top = [(hx - nx * th, hy - ny * th), (hx + ux * L - nx * th, hy + uy * L - ny * th),
               (hx + ux * L - nx * (th + 5 * SS), hy + uy * L - ny * (th + 5 * SS)),
               (hx - nx * (th + 5 * SS), hy - ny * (th + 5 * SS))]
        d.polygon(top, fill=rgba(mix(ORANGE, (40, 22, 16), 0.35)))
        for i in range(1, 11):
            t = i / 11
            px = hx + ux * L * t - nx * (th + 5 * SS)
            py = hy + uy * L * t - ny * (th + 5 * SS)
            d.line([(px, py), (px + nx * 3 * SS, py + ny * 3 * SS)], fill=rgba(ORANGE_LO), width=max(1, SS // 2))
        d.ellipse([hx - 6 * SS, hy - 6 * SS, hx + 6 * SS, hy + 6 * SS], fill=(168, 164, 156, 255))
        tx, ty = hx + ux * L, hy + uy * L
        d.ellipse([tx - 4 * SS, ty - 4 * SS, tx + 4 * SS, ty + 4 * SS], fill=rgba(ORANGE_HI))
        strip.paste(downsample(big, w, h), (0, fi * h))
    return strip


def desk():
    """Behind everything: the butcher-block desk, lit like the pedal (tools/chassis/desk.png, render_pedal.py --desk)."""
    im = Image.open(os.path.join(CHASSIS, "desk.png")).convert("RGBA")
    if im.size != (W, HT):
        sys.exit("make_skin: tools/chassis/desk.png must be %dx%d" % (W, HT))
    return im


def lay_panel(im, pan, x, y):
    """Lay the deck on the desk: a tight contact shadow and a wider soft one, thrown right and down like the pedal's."""
    a = pan.getchannel("A")
    for dx, dy, blur, alpha in ((2, 3, 2.5, 150), (7, 10, 13, 115)):
        sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
        sh.paste((18, 10, 4, alpha), (x + dx, y + dy), a)
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur)))
    im.alpha_composite(pan, (x, y))


def plate(page, x, y, w, h, seed):
    k = 2
    bm = np.asarray(rr_mask(w, h, 16, k), np.float32) / 255.0
    hgt = blur_arr(bm, 3.5 * k) * 7 * k
    alb = flake_metal(w * k, h * k, METAL, seed)
    rgb = lit(hgt, alb, amb=0.64, diff=0.42, spec=0.07, shin=18.0)
    im = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), bm * 255]).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([1, 1, w * k - 2, h * k - 2], radius=16 * k, outline=(78, 62, 48, 230), width=k + 1)
    d.rounded_rectangle([8 * k, 8 * k, (w - 8) * k, (h - 8) * k], radius=12 * k, outline=rgba(PANEL_INK, 80), width=k)
    pan = downsample(im, w, h)
    sc = screw(16)
    for sx, sy in ((12, 12), (w - 28, 12), (12, h - 28), (w - 28, h - 28)):
        comp(pan, sc, (sx, sy))
    lay_panel(page, pan, x, y)


def slot(page, cx, y, w, h=VAL_H):
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=h // 2, fill=rgba(SLOT, 235))
    d.arc([1, 0, w - 2, h], 200, 340, fill=(120, 78, 52, 160), width=1)
    comp(page, im, (int(cx - w / 2), int(y)))


def ticks(d, cx, cy, rad, col, ln=5):
    for f in (0.0, 0.5, 1.0):
        a = frac_to_angle(f)
        d.line([(cx + math.cos(a) * rad, cy + math.sin(a) * rad),
                (cx + math.cos(a) * (rad + ln), cy + math.sin(a) * (rad + ln))], fill=col, width=2)


# ------------------------------------------------------------------------------------------------------------------
# The goat: a record with horns, a beard and legs, its head in a crate, eating another record.
# ------------------------------------------------------------------------------------------------------------------
def _stroke(d, pts, width):
    if len(pts) < 2:
        return
    d.line(pts, fill=255, width=width)
    r = width / 2.0
    for x, y in (pts[0], pts[-1]):
        d.ellipse([x - r, y - r, x + r, y + r], fill=255)


def _arc(cx, cy, r, a0, a1, n=20):
    return [(cx + math.cos(math.radians(a)) * r, cy + math.sin(math.radians(a)) * r)
            for a in np.linspace(a0, a1, n)]


def goat_layers(w, h):
    """The spin, in the real print's medium: a slate silhouette and a lot of line.

    A skeletal goat whose ribcage is a milk crate, whose horns are record grooves, with its
    teeth in a vinyl disc. Coordinates are pedal pixels; the masks come back at (w, h).
    """
    line = Image.new("L", (w, h), 0)
    fill = Image.new("L", (w, h), 0)
    dl, df = ImageDraw.Draw(line), ImageDraw.Draw(fill)
    S = w / float(PED_W)

    def P(x, y):
        return (x * S, y * S)

    def stroke(pts, width, which="line"):
        dd = dl if which == "line" else df
        _stroke(dd, [P(x, y) for x, y in pts], max(2, int(round(width * S))))

    def arc(cx, cy, r, a0, a1, width, n=24, which="line"):
        stroke(_arc(cx, cy, r, a0, a1, n), width, which)

    def blob(cx, cy, rx, ry):
        df.ellipse([P(cx - rx, cy - ry)[0], P(cx - rx, cy - ry)[1], P(cx + rx, cy + ry)[0], P(cx + rx, cy + ry)[1]], fill=255)

    def poly(pts):
        df.polygon([P(x, y) for x, y in pts], fill=255)

    # silhouette: skull, neck, crate-ribcage, haunch. Softened by the caller.
    blob(292, 214, 46, 38)
    poly([(250, 200), (210, 120), (248, 168), (270, 150), (292, 176)])
    poly([(310, 188), (360, 108), (338, 170), (318, 196)])
    poly([(270, 246), (250, 310), (330, 320), (340, 250)])
    blob(300, 390, 92, 78)
    poly([(230, 360), (150, 430), (170, 470), (250, 420)])
    poly([(340, 380), (420, 450), (400, 490), (320, 430)])
    blob(188, 470, 36, 22)
    blob(390, 480, 34, 20)

    # skull, in three-quarter view, eye a spindle hole
    arc(292, 208, 40, 200, 520, 3.4, 28)
    arc(286, 214, 28, 210, 480, 2.2, 20)
    arc(278, 206, 11, 0, 360, 2.4, 16)
    for i in range(5):
        arc(278, 206, 3 + i * 1.6, 20, 330, 1.1, 12)
    # nasal bone and open jaw, biting
    stroke([(318, 198), (356, 214), (372, 236), (360, 248)], 2.6)
    stroke([(330, 236), (368, 252), (352, 268), (324, 256)], 2.4)
    stroke([(336, 248), (348, 262)], 1.6)
    for t in (0.2, 0.4, 0.6, 0.8):
        x = 332 + t * 28
        stroke([(x, 250 + t * 6), (x + 2, 262 + t * 4)], 1.3)
    # beard of a few bones
    stroke([(348, 266), (360, 292), (348, 300)], 2.0)
    stroke([(338, 270), (332, 298)], 1.6)

    # horns: two groove spirals. Each turn is a record groove, not a smooth tusk.
    def horn(cx, cy, a0, turns, r0, r1, w0):
        pts = []
        steps = int(turns * 28)
        for i in range(steps + 1):
            t = i / steps
            a = math.radians(a0 + t * turns * 360.0)
            r = r0 + (r1 - r0) * t
            pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        stroke(pts, w0)
        # a second groove, tighter, so the horn reads as vinyl
        pts2 = []
        for i in range(0, steps + 1, 2):
            t = i / steps
            a = math.radians(a0 + t * turns * 360.0 + 16)
            r = r0 * 0.72 + (r1 - r0) * t * 0.85
            pts2.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
        stroke(pts2, max(1.2, w0 * 0.55))

    horn(268, 176, 200, 1.65, 8, 62, 2.6)
    horn(318, 168, -20, 1.45, 8, 54, 2.6)
    # ear
    stroke([(246, 214), (214, 228), (228, 246), (252, 232)], 2.2)

    # neck vertebrae
    for i in range(6):
        y = 248 + i * 16
        x = 286 + i * 2
        arc(x, y, 8, 200, 480, 1.8, 10)
        stroke([(x - 6, y + 6), (x + 8, y + 10)], 1.4)

    # ribcage is a milk crate: slats, uprights, and the oval of a chest inside them
    x0, y0, x1, y1 = 214, 330, 392, 468
    stroke([(x0, y0), (x1, y0 - 8), (x1 + 6, y1), (x0 - 4, y1 + 6), (x0, y0)], 3.0)
    for i in range(5):
        t = (i + 1) / 6.0
        ya = y0 + t * (y1 - y0)
        yb = (y0 - 8) + t * ((y1) - (y0 - 8))
        stroke([(x0 - 2, ya), (x1 + 2, yb)], 1.7)
    for i in range(4):
        t = (i + 1) / 5.0
        xa = x0 + t * (x1 - x0)
        stroke([(xa, y0 - t * 6), (xa + 4, y1 + 4)], 1.7)
    # a sternum, and ribs that escape the crate on the left (the animal, not the box)
    stroke([(250, 348), (248, 450)], 2.2)
    for i in range(7):
        arc(236, 360 + i * 12, 28 + (i % 3) * 4, 100, 250, 1.3, 10)

    # the record in the teeth: grooves, a label, a bite taken out of the near edge
    rx, ry, rr = 360, 292, 36
    arc(rx, ry, rr, 30, 330, 2.6, 32)
    for i, rad in enumerate((8, 14, 20, 26, 31)):
        arc(rx, ry, rad, 40 + 8 * i, 320 - 6 * i, 1.2, 24)
    arc(rx, ry, 4, 0, 360, 1.6, 10)
    stroke([(rx + 22, ry - 8), (rx + 40, ry - 2), (rx + 34, ry + 14)], 1.8)  # the bitten chip

    # foreleg and hind leg, bone not meat, kept clear of the two footswitches
    stroke([(188, 448), (150, 500), (168, 508)], 3.0)
    stroke([(168, 508), (176, 534), (196, 528)], 2.4)
    stroke([(236, 456), (228, 512), (248, 520)], 2.6)
    stroke([(248, 520), (270, 536), (286, 524)], 2.2)
    stroke([(400, 460), (430, 508), (414, 518)], 2.8)
    stroke([(414, 518), (400, 536), (382, 526)], 2.2)
    # shoulder and hip joints
    arc(200, 440, 12, 0, 360, 2.0, 14)
    arc(400, 452, 11, 0, 360, 2.0, 14)
    # tail, a short groove
    arc(168, 400, 22, 70, 220, 2.2, 14)
    arc(160, 392, 12, 80, 200, 1.3, 10)

    # hatch inside the crate and along the skull, so the slate reads as a print, not a flat fill
    rng = np.random.default_rng(75)
    for i in range(70):
        x = 230 + rng.random() * 150
        y = 340 + rng.random() * 110
        a = rng.random() * math.pi
        L = 6 + rng.random() * 14
        stroke([(x, y), (x + math.cos(a) * L, y + math.sin(a) * L)], 1.0)
    for i in range(28):
        a0 = 210 + i * 8
        arc(292, 208, 18 + (i % 4) * 3, a0, a0 + 18, 1.0, 6)

    # loose contour in the open orange, the way the real print wanders off the animal
    arc(250, 340, 210, 200, 430, 2.0, 40)
    arc(270, 300, 240, 10, 140, 1.6, 28)
    arc(86, 168, 40, 190, 430, 1.8, 16)
    arc(92, 186, 18, 10, 200, 1.3, 12)
    arc(430, 160, 36, 110, 340, 1.8, 16)
    arc(424, 184, 16, 20, 210, 1.3, 10)
    arc(70, 300, 26, 250, 470, 1.5, 12)
    # a few groove ticks in the upper orange, deliberate and sparse
    for i in range(9):
        arc(120 + i * 28, 96, 10 + (i % 3) * 4, 200, 340, 1.1, 8)
    return line, fill


def wordmark(h):
    """Original rounded 'grazerz'. Returns an RGBA image (paper fill, dark edge, clear counters)."""
    S = 4
    H = h * S
    sw = max(4, int(H * 0.20))
    gap = int(H * 0.10)
    # generous canvas; cropped at the end
    canvas = Image.new("L", (int(H * 8), int(H * 1.7)), 0)
    d = ImageDraw.Draw(canvas)

    def ring(cx, cy, r):
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
        d.ellipse([cx - r + sw, cy - r + sw, cx + r - sw, cy + r - sw], fill=0)

    def cap(x0, y0, x1, y1, width):
        d.line([(x0, y0), (x1, y1)], fill=255, width=width)
        r = width / 2.0
        d.ellipse([x0 - r, y0 - r, x0 + r, y0 + r], fill=255)
        d.ellipse([x1 - r, y1 - r, x1 + r, y1 + r], fill=255)

    x = sw
    top = int(H * 0.08)
    base = top + H

    def g():
        nonlocal x
        r = int(H * 0.34)
        cx, cy = x + r, top + int(H * 0.46)
        ring(cx, cy, r)
        cap(cx + r - sw * 0.7, cy, cx + r - sw * 0.7, cy + r + int(H * 0.28), sw)
        cap(cx + r - sw * 0.7, cy + r + int(H * 0.22), cx - int(r * 0.2), cy + int(r * 0.55), sw)
        x = cx + r + gap

    def r():
        nonlocal x
        cap(x + sw * 0.6, top + H * 0.08, x + sw * 0.6, base - H * 0.06, sw)
        r0 = int(H * 0.26)
        cx, cy = x + sw + r0 * 0.7, top + int(H * 0.34)
        ring(cx, cy, r0)
        d.rectangle([cx - r0, cy + sw * 0.2, cx + r0 + 2, cy + r0 + 4], fill=0)
        cap(x + sw * 0.6, top + H * 0.08, x + sw * 0.6, base - H * 0.06, sw)
        x = cx + r0 + gap

    def a():
        nonlocal x
        r0 = int(H * 0.32)
        cx, cy = x + r0, top + int(H * 0.58)
        ring(cx, cy, r0)
        cap(cx + r0 - sw * 0.45, top + H * 0.16, cx + r0 - sw * 0.45, base - H * 0.06, sw)
        x = cx + r0 + gap

    def zed():
        nonlocal x
        x1 = x + int(H * 0.62)
        cap(x, top + H * 0.18, x1, top + H * 0.18, sw)
        cap(x1, top + H * 0.18, x + sw * 0.3, base - H * 0.12, int(sw * 0.92))
        cap(x, base - H * 0.12, x1, base - H * 0.12, sw)
        x = x1 + gap

    def e():
        nonlocal x
        r0 = int(H * 0.34)
        cx, cy = x + r0, top + int(H * 0.50)
        ring(cx, cy, r0)
        d.rectangle([cx + sw * 0.15, cy - sw * 0.55, cx + r0 + 3, cy + sw * 0.55], fill=0)
        cap(cx - r0 * 0.35, cy, cx + r0 * 0.15, cy, sw)
        x = cx + r0 + gap

    for fn in (g, r, a, zed, e, r, zed):
        fn()
    bbox = canvas.getbbox()
    if not bbox:
        return Image.new("RGBA", (10, 10), (0, 0, 0, 0))
    canvas = canvas.crop(bbox)
    edge = canvas.filter(ImageFilter.MaxFilter(7))
    fill = Image.new("RGBA", canvas.size, rgba(PAPER))
    fill.putalpha(canvas)
    rim = Image.new("RGBA", canvas.size, rgba(INK))
    rim.putalpha(ImageChops.subtract(edge, canvas))
    out = Image.alpha_composite(rim, fill)
    # a short contact shadow
    sh = Image.new("RGBA", (out.width + 8, out.height + 8), (0, 0, 0, 0))
    ink = Image.new("RGBA", out.size, (0, 0, 0, 110))
    ink.putalpha(canvas.point(lambda v: v // 3))
    sh.alpha_composite(ink, (5, 6))
    sh.alpha_composite(out, (0, 0))
    return downsample(sh, max(1, sh.width // S), max(1, sh.height // S))


# ------------------------------------------------------------------------------------------------------------------
# Pages
# ------------------------------------------------------------------------------------------------------------------
def grain_corner(page, box):
    x0, y0, x1, y1 = box
    lay = Image.new("RGBA", (x1 - x0, y1 - y0), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    th, r, rmin, rmax = 0.0, 50.0, 50.0, 260.0
    ox, oy = x1 - x0 - 10, y1 - y0 - 8
    while r < rmax:
        x, y = ox + r * math.cos(th), oy + r * math.sin(th)
        if 8 < x < lay.width - 8 and 8 < y < lay.height - 8:
            g = 0.5 + 0.5 * math.sin(2 * math.pi * r / 42.0)
            if g > 0.45:
                ang = th + math.pi / 2
                a = 2.0 + 3.0 * g
                d.line([(x - math.cos(ang) * a, y - math.sin(ang) * a), (x + math.cos(ang) * a, y + math.sin(ang) * a)],
                       fill=rgba(PANEL_INK, 150), width=1)
        th += 7.0 / r
        r = rmin + 7.5 * th / (2 * math.pi)
    comp(page, lay, (x0, y0))


def draw_pedal_tab():
    pedal = Image.open(os.path.join(CHASSIS, "pedal.png")).convert("RGBA")
    if pedal.size != (W, HT):
        sys.exit("make_skin: tools/chassis/pedal.png must be %dx%d" % (W, HT))
    page = desk()
    page.alpha_composite(pedal)                  # before the deck: its shadow must not dim the deck's print
    x0, y0, dw, dh = DECK
    plate(page, x0, y0, dw, dh, 21)
    grain_corner(page, (x0 + dw - 220, y0 + dh - 230, x0 + dw - 8, y0 + dh - 8))
    d = ImageDraw.Draw(page)
    tracked(d, (x0 + 34, y0 + 28), "THE PEDAL", jura(20), rgba(PANEL_INK), track=1.8, anchor="lm")
    tracked(d, (x0 + 176, y0 + 28), "FOUR Q-LINK COLUMNS  ·  EXP TAB: TREADLE, EDGE, WIDTH", jura(15), rgba(PANEL_SOFT), track=1.6, anchor="lm")
    d.line([(x0 + 28, y0 + 47), (x0 + dw - 28, y0 + 47)], fill=rgba(PANEL_INK, 90), width=1)
    ink = rgba(PANEL_INK)
    for cx, name in zip(DCX, ("GRAB", "MIX", "PITCH", "SIZE")):
        fit_label(page, (cx, DK_TOP - 18), name, jura(16), ink, 110, track=1.4)
        slot(page, cx, DK_TOP + DK + 8, DPW)
    for cx, name in ((DCX[1], "AGR"), (DCX[2], "XPD"), (DCX[3], "F/R")):
        fit_label(page, (cx, DT_Y + TOG_H + 18), name, jura(15), ink, 90, track=1.4)
    fit_label(page, (DCX[0], VOL_TOP - 18), "VOLUME", jura(16), ink, 110, track=1.4)
    slot(page, DCX[0], VOL_TOP + DK + 8, DPW)
    fit_label(page, (DCX[0], D_FOOT_Y - 16), "GRAB HOLD", jura(15), ink, 120, track=1.2)
    fit_label(page, (DCX[3], D_FOOT_Y - 16), "BYPASS", jura(15), ink, 120, track=1.2)
    body = font(FONT_MED, 16)
    lines = ("GRAB makes a slice, hold keeps it.", "MIX blends it with the dry sound.", "PITCH steps each repeat up.",
             "SIZE is how long a slice is.", "", "AGR grabs on its own clock.", "XPD points the EXP jack at Pitch or Size.",
             "F/R plays the slice backward.")
    for i, t in enumerate(lines):
        d.text((x0 + dw // 2 - 181, 412 + i * 21), t, font=body, fill=rgba(INK_DARK))
    gc_mark.stamp(page, x0 + 34, y0 + dh - 78, MARK_W, rgba(PANEL_INK, 230))
    return page.convert("RGB")


def draw_exp_tab():
    page = desk()
    plate(page, MARGIN, MARGIN, W - 2 * MARGIN, HT - 2 * MARGIN, 33)
    grain_corner(page, (W - MARGIN - 202, HT - MARGIN - 212, W - MARGIN - 6, HT - MARGIN - 6))
    d = ImageDraw.Draw(page)
    tracked(d, (MARGIN + 38, MARGIN + 28), "EXPRESSION", jura(20), rgba(PANEL_INK), track=1.8, anchor="lm")
    tracked(d, (MARGIN + 228, MARGIN + 28), "THE JACK ON THE TOP LIP", jura(15), rgba(PANEL_SOFT), track=1.6, anchor="lm")
    d.line([(MARGIN + 28, MARGIN + 47), (W - MARGIN - 28, MARGIN + 47)], fill=rgba(PANEL_INK, 90), width=1)
    # heel / toe sit in the treadle cell's side margins
    tracked(d, (120, 250), "HEEL", jura(14), rgba(PANEL_SOFT), track=1.4)
    tracked(d, (300, 250), "TOE", jura(14), rgba(PANEL_SOFT), track=1.4)
    for cx, cy, name in ((560, 168, "EDGE"), (560, 300, "WIDTH")):
        fit_label(page, (cx, cy - OBK // 2 - 20), name, jura(15), rgba(PANEL_INK), 100, track=1.2)
        ticks(d, cx, cy, OBK // 2 + 6, rgba(PANEL_INK), 5)
        slot(page, cx, cy + OBK // 2 + 8, 72)
    body = font(FONT_MED, 17)
    lines = (
        "XPD, on the pedal, picks the target.",
        "Pitch is the left position.",
        "Size is the right position.",
        "",
        "This treadle is that jack.",
        "Park it at noon and the face",
        "knob is what you hear.",
        "Toe is the top of the range.",
        "Heel is the bottom.",
    )
    for i, t in enumerate(lines):
        d.text((860, 110 + i * 26), t, font=body, fill=rgba(INK_DARK))
    gc_mark.stamp(page, 860, 520, MARK_W, rgba(PANEL_INK, 230))
    return page.convert("RGB")


# ------------------------------------------------------------------------------------------------------------------
# Widgets
# ------------------------------------------------------------------------------------------------------------------
def knob_at(name, cx, cy, col, strip, qlink=True, size=KNOB, top=0, gap=GAP, cw=CW, pw=64):
    return dict(kind="knob", param=name, cx=cx, cy=cy, size=size, strip=strip, frames=127,
                top=top, gap=gap, cw=cw, pw=pw, vcol=PAPER, col=col, qlink=qlink)


# ------------------------------------------------------------------------------------------------------------------
# Live parts on the rendered pedal (positions from tools/chassis/anchors.json)
# ------------------------------------------------------------------------------------------------------------------
POINTER = (0.12, 0.86, 1.55)      # the line's span on the top (share of the anchor radius), how far down the side it runs


def face_pointer_strip(name, frames=127, sweep=280.0):
    """The dark line on a rendered white knob: along its top, then down its side where that side faces the camera. The
    knob's plane comes from projected points, so the line turns in the plate's own perspective."""
    a_ = ANCH["knobs"][name]
    c = np.array(a_["c"])
    ex, ey, ez = np.array(a_["ex"]) - c, np.array(a_["ey"]) - c, np.array(a_["ez"]) - c
    ox, oy = face_origin(name)
    r0, r1, drop = POINTER
    strip = Image.new("RGBA", (FACE_S, FACE_S * frames), (0, 0, 0, 0))
    col = (34, 26, 24, 255)
    wd = 3.2 * SS

    def px(rho, ang, down=0.0):
        v = c + ex * (rho * math.sin(ang)) + ey * (rho * math.cos(ang)) + ez * down
        return ((v[0] - ox) * SS, (v[1] - oy) * SS)

    for fi in range(frames):
        ang = math.radians(-sweep / 2 + sweep * fi / (frames - 1))
        im = Image.new("RGBA", (FACE_S * SS, FACE_S * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        top = [px(r0, ang), px(r1, ang)]
        d.line(top, fill=col, width=int(wd))
        for q in top:
            d.ellipse([q[0] - wd / 2, q[1] - wd / 2, q[0] + wd / 2, q[1] + wd / 2], fill=col)
        facing = -math.cos(ang)
        if facing > 0.02:
            al = int(255 * min(1.0, facing / 0.30))
            side = [px(1.0, ang, 0.06), px(1.02, ang, drop * 0.4), px(1.02, ang, drop)]
            lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
            ImageDraw.Draw(lay).line(side, fill=(70, 60, 56, al), width=int(wd * 0.85), joint="curve")
            im.alpha_composite(lay)
        strip.paste(downsample(im, FACE_S, FACE_S), (0, fi * FACE_S))
    return strip


TOG_CUT = 8      # rows of bare enamel cut off each toggle patch's top, so its key clears the knob cells above


def toggle_patch(name, pos):
    """One rendered toggle position, feathered into the plate at its edges."""
    x0, y0, w, h = ANCH["toggles"][name]["patch"]
    im = Image.open(os.path.join(CHASSIS, "tog_%s_%d.png" % (name.lower(), pos))).convert("RGBA")
    if im.size != (w, h):
        sys.exit("make_skin: tog_%s_%d.png is %s, anchors.json says %s" % (name.lower(), pos, im.size, (w, h)))
    im = im.crop((0, TOG_CUT, w, h))
    h -= TOG_CUT
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) + 0.5
    edge = np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy))
    im.putalpha(Image.fromarray((np.clip((edge - 1.0) / 6.0, 0, 1) * 255).astype(np.uint8), "L"))
    return im


def face_lamp(colour, on):
    """Both frames sit over the plate's own LED jewel: dark, or lit. led_glow.py adds the halo afterwards."""
    big = LEDP * SS
    c = big / 2.0
    r = ANCH["leds"]["Hold"]["r"] * SS
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if on:
        d.ellipse([c - r, c - r, c + r, c + r], fill=rgba(mix(colour, (255, 236, 200), 0.15)))
        d.ellipse([c - r * 0.6, c - r * 0.6, c + r * 0.6, c + r * 0.6], fill=rgba(mix(colour, (255, 244, 220), 0.6)))
        d.ellipse([c - r * 0.55, c - r * 0.62, c - r * 0.05, c - r * 0.22], fill=(255, 255, 255, 170))
    else:
        d.ellipse([c - r, c - r, c + r, c + r], fill=rgba(mix(colour, (20, 12, 8), 0.8), 200))
    return downsample(im, LEDP, LEDP)


def face_origin(name):
    c = ANCH["knobs"][name]["c"]
    return int(round(c[0] - FACE_S / 2.0)), int(round(c[1] - FACE_S / 2.0 + 6))


def pedal_widgets():
    wg = []
    # the rendered pedal's own controls first: the toggle patches are the widest, so the knob pointers land on top
    for nm, param in (("AGR", "AGR"), ("XPD", "XPD"), ("FR", "F/R")):
        x0, y0, w, h = ANCH["toggles"][nm]["patch"]
        y0, h = y0 + TOG_CUT, h - TOG_CUT
        wg.append(dict(kind="key", param=param, x=x0, y=y0, w=w, h=h, img="fp_" + nm.lower(), col="", face=True))
    for nm in ("Volume", "Grab", "Mix", "Pitch", "Size"):
        x, y = face_origin(nm)
        wg.append(dict(kind="face", param=nm, x=x, y=y, w=FACE_S, h=FACE_S, cw=FACE_S, ch=FACE_S,
                       strip="face_%s.png" % nm.lower(), qlink=nm != "Volume", col="", face=True))
    for nm in ("Hold", "Engage"):
        f = ANCH["feet"][nm]
        x0, x1 = int(f["left"][0]) - 2, int(f["right"][0]) + 3
        y0, y1 = int(f["top"][1]) - 2, int(f["bottom"][1]) + 3
        wg.append(dict(kind="key", param=nm, x=x0, y=y0, w=x1 - x0, h=y1 - y0, img="fclear_" + nm.lower(), col="", face=True))
    for nm in ("Hold", "Engage"):
        c = ANCH["leds"][nm]["c"]
        wg.append(dict(kind="led", param=nm, cx=int(round(c[0])), cy=int(round(c[1])), size=LEDP, strip="led_%s.png" % nm.lower(),
                       frames=2, col="", face=True))
    for name, cx, col in (("Grab", DCX[0], "A"), ("Mix", DCX[1], "B"), ("Pitch", DCX[2], "C"), ("Size", DCX[3], "D")):
        wg.append(knob_at(name, cx, DK_TOP + DK // 2, col, "knob_deck.png", size=DK, top=0, gap=8, cw=DCW, pw=DPW))
    wg.append(knob_at("Volume", DCX[0], VOL_TOP + DK // 2, "", "knob_deck.png", qlink=False, size=DK, top=0, gap=8, cw=DCW, pw=DPW))
    for name, cx, col in (("AGR", DCX[1], "B"), ("XPD", DCX[2], "C"), ("F/R", DCX[3], "D")):
        wg.append(dict(kind="key", param=name, x=cx - TOG_W // 2, y=DT_Y, w=TOG_W, h=TOG_H,
                       img="tgl_" + name.lower().replace("/", ""), col=col))
    s_ = FOOT + 8
    wg.append(dict(kind="key", param="Hold", x=DCX[0] - s_ // 2, y=D_FOOT_Y, w=s_, h=s_, img="foot_grab", col=""))
    wg.append(dict(kind="key", param="Engage", x=DCX[3] - s_ // 2, y=D_FOOT_Y, w=s_, h=s_, img="foot_bypass", col=""))
    return wg


def exp_widgets():
    wg = [dict(kind="knob", param="Expression", cx=210, cy=300, size=230, hsize=150, strip="treadle.png",
               frames=48, top=48, gap=18, cw=280, pw=80, vcol=PAPER, col="A", qlink=True)]
    wg.append(knob_at("Edge", 560, 168, "B", "knob_ours.png", size=OBK, top=28, gap=8, cw=116, pw=72))
    wg.append(knob_at("Width", 560, 300, "B", "knob_ours.png", size=OBK, top=28, gap=8, cw=116, pw=72))
    wg.append(dict(kind="key", param="Sync", x=490, y=420, w=KEY_W, h=KEY_H, img="key_sync", col="B"))
    wg.append(dict(kind="key", param="Trails", x=490, y=490, w=KEY_W, h=KEY_H, img="key_trails", col="B"))
    return wg


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold"):
    return Obj([("version", 1),
                ("textStyle", obj(("version", 1),
                                  ("font", obj(("version", 1), ("name", "Titillium Web"), ("style", style), ("height", float(height)))),
                                  ("colour", colour), ("justification", just), ("case", "Original"))),
                ("type", kind), ("handleName", "Data")])


def focus_child(w, h):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", "ffffffff"),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def acts(overlay, qlink=True):
    a = []
    if qlink:
        a.append(action("Mouse Down", "Q-Link", "Data", ""))
    a.append(action("Double Click", "Show Overlay", "Data", overlay))
    a.append(action("Enter Pressed", "Show Overlay", "Data", overlay))
    return a


def knob_dims(wd):
    kh = wd.get("hsize", wd["size"])
    return wd["cw"], wd["top"] + kh + wd["gap"] + VAL_H, kh


def cell_name(wd):
    if wd["kind"] == "face":
        return "face_%s_%s" % (wd["strip"].split(".")[0], "q" if wd.get("qlink", True) else "t")
    return "cell_%s_%d_%d_%d_%s" % (wd["strip"].split(".")[0], wd["cw"], wd["top"], wd["gap"],
                                    "q" if wd.get("qlink", True) else "t")


def knob_cell_def(wd):
    w, h, kh = knob_dims(wd)
    kx = (w - wd["size"]) // 2
    pw = wd["pw"]
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(wd["strip"], wd["frames"]),
                      "%d %d %d %d" % (kx, wd["top"], wd["size"], kh), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(wd["vcol"]), 15.0),
                      "%d %d %d %d" % ((w - pw) // 2, wd["top"] + kh + wd["gap"], pw, VAL_H), "No", "Show", "Always")]
    return component_definition(acts("knob overlay", qlink=wd.get("qlink", True)), children, "00000000"), w, h


def face_def(wd):
    """A live knob on the pedal itself: the pointer film strip only (its value shows on the deck)."""
    w, h = wd["w"], wd["h"]
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(wd["strip"], wd["frames"] if "frames" in wd else 127),
                      "0 0 %d %d" % (w, h), "No", "Show", "Always")]
    return component_definition(acts("knob overlay", qlink=wd.get("qlink", True)), children, "00000000"), w, h


def widget_box(wd):
    if wd["kind"] == "knob":
        w, h, kh = knob_dims(wd)
        return wd["cx"] - w // 2, wd["cy"] - kh // 2 - wd["top"], w, h
    if wd["kind"] == "led":
        s = wd["size"]
        return wd["cx"] - s // 2, wd["cy"] - s // 2, s, s
    return wd["x"], wd["y"], wd["w"], wd["h"]


def check_touch(tab, widgets):
    ws = [wd for wd in widgets if wd["kind"] != "led"]
    boxes = [(wd["param"], widget_box(wd)) for wd in ws]
    bad = []
    for i, (na, (ax, ay, aw, ah)) in enumerate(boxes):
        for j in range(i + 1, len(boxes)):
            nb, (bx, by, bw, bh) = boxes[j]
            if min(ax + aw, bx + bw) > max(ax, bx) and min(ay + ah, by + bh) > max(ay, by):
                if not (ws[i].get("face") and ws[j].get("face")):
                    bad.append("%s / %s" % (na, nb))
        if ax < 0 or ay < 0 or ax + aw > W or ay + ah > HT:
            bad.append("%s off screen" % na)
    if bad:
        sys.exit("make_skin: touch overlap on %s: %s" % (tab, "; ".join(bad)))


def column_qrect(widgets, col, gap=FRAME):
    boxes = [widget_box(wd) for wd in widgets if wd.get("col") == col]
    if not boxes:
        sys.exit("make_skin: column %s has no controls" % col)
    l = min(b[0] for b in boxes) - gap
    t = min(b[1] for b in boxes) - gap
    r = max(b[0] + b[2] for b in boxes) + gap
    btm = max(b[1] + b[3] for b in boxes) + gap
    return "%d %d %d %d" % (l, t, r - l, btm - t)


def overlaps(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return min(ax + aw, bx + bw) > max(ax, bx) and min(ay + ah, by + bh) > max(ay, by)


def audit():
    pw = pedal_widgets()
    rects = [column_qrect(pw, c) for c in "ABCD"]
    boxes = [tuple(map(int, r.split())) for r in rects]
    for i, a in enumerate(boxes):
        for j in range(i + 1, 4):
            if overlaps(a, boxes[j]):
                sys.exit("make_skin: Q-Link frames %s and %s overlap" % ("ABCD"[i], "ABCD"[j]))
    # every touch-only control stays out of every frame, every q-linked control sits inside its own
    for wd in pw:
        if wd["kind"] == "led":
            continue
        b = widget_box(wd)
        col = wd.get("col") or ""
        for i, fr in enumerate(boxes):
            if col == "ABCD"[i]:
                if b[0] < fr[0] - 1 or b[1] < fr[1] - 1 or b[0] + b[2] > fr[0] + fr[2] + 1 or b[1] + b[3] > fr[1] + fr[3] + 1:
                    sys.exit("make_skin: %s is outside its Q-Link frame" % wd["param"])
            elif overlaps(b, fr) and not wd.get("face"):
                sys.exit("make_skin: %s (touch) sits in Q-Link frame %s" % (wd["param"], "ABCD"[i]))


def tui_children(widgets):
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        if wd["kind"] == "knob":
            x, y, w, h = widget_box(wd)
            ch.append(entry(p, cell_name(wd), obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (x, y, w, h), "Yes", "Hide", "Always", remap=remap))
        elif wd["kind"] == "face":
            ch.append(entry(p + " pedal", cell_name(wd), obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "Yes", "Hide", "Always", remap=remap))
        elif wd["kind"] == "key":
            ch.append(entry(p + " key", "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", 1, 1),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif wd["kind"] == "led":
            s = wd["size"]
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", wd["frames"]), ("handleName", "Data"))
            ch.append(entry(p + " led", "Image", strip, "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s),
                            "No", "Hide", "Always", remap=remap))
    return [c for c, wd in zip(ch, widgets) if wd["kind"] == "led"] + [c for c, wd in zip(ch, widgets) if wd["kind"] != "led"]


def build_tui(cell_defs):
    defs = list(cell_defs.items())
    bgc = "ff12100e"
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs.append(("menu overlay", overlay_component("MenuOverlay", menu_overlay_data(), bgc)))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    pw, ew = pedal_widgets(), exp_widgets()
    tabs = [obj(("version", 1), ("tabName", "PEDAL"), ("fnKeyIndex", 0), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], tui_children(pw), "ff5e4330", bg_image="bg_pedal.png")),
                ("qlinkBoundsData", [column_qrect(pw, c) for c in "ABCD"])),
            obj(("version", 1), ("tabName", "EXP"), ("fnKeyIndex", 1), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], tui_children(ew), "ff5e4330", bg_image="bg_exp.png")),
                ("qlinkBoundsData", [column_qrect(ew, c, 8) for c in "AB"])),
            obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 2), ("fnKeySubIndex", 0),
                ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
                ("qlinkBoundsData", brects))]
    replacements = [obj(("key", H(n)), ("value", list(c))) for n, c in CHOICES.items()]
    for n, pair in BOOLS.items():
        replacements.append(obj(("key", H(n)), ("value", list(pair))))
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def qmap(groups):
    m = {}
    for c, params in enumerate(groups):
        for r, p in enumerate(params):
            if p:
                m[13 + c - 4 * r] = P[p]
    return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))


PEDAL_COLS = [["Grab", None, None, None], ["Mix", "AGR", None, None],
              ["Pitch", "XPD", None, None], ["Size", "F/R", None, None]]
EXP_COLS = [["Expression", None, None, None], ["Edge", "Width", "Sync", "Trails"], [None] * 4, [None] * 4]
PROGRAM_COLS = [["Volume", "Grab", "AGR", "Hold"], ["Mix", "Pitch", "Size", "Expression"],
                ["XPD", "F/R", "Edge", "Width"], ["Engage", "Sync", "Trails", None]]


def build_qlinks():
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap(PEDAL_COLS))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap(EXP_COLS))),
               obj(("Tab", 3), ("SubTab", 1), ("Bank Direction", "Column"),
                   ("Q-Links", qmap(bent_spec.qlink_columns(bent_spec.SPEC))))]
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", qmap(PROGRAM_COLS)))


DEMO = {"Volume": 100 / 127, "Grab": 80 / 127, "AGR": 1, "Hold": 0, "Mix": 64 / 127, "XPD": 0,
        "Pitch": 8 / 127, "Size": 70 / 127, "F/R": 0, "Engage": 1, "Expression": 0.5,
        "Edge": 18 / 127, "Width": 0, "Sync": 0, "Trails": 0}
DEMO_TEXT = {"Volume": "+0.0 dB", "Grab": "94 ms", "Mix": "50 %", "Pitch": "P5", "Size": "10 ms",
             "Expression": "Knob", "Edge": "14 %", "Width": "0 %"}


def frame_of(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, widgets, assets, qrects=None):
    im = bg.convert("RGBA")
    vf = font(FONT_SEMI, 13)
    for wd in widgets:
        p, knd = wd["param"], wd["kind"]
        v = DEMO.get(p, 0)
        if knd == "knob":
            fr = wd["frames"]
            fi = int(round(v * (fr - 1)))
            w, h, kh = knob_dims(wd)
            x, y, _, _ = widget_box(wd)
            comp(im, frame_of(assets[wd["strip"]], fi, fr), (wd["cx"] - wd["size"] // 2, y + wd["top"]))
            d = ImageDraw.Draw(im)
            d.text((wd["cx"], y + wd["top"] + kh + wd["gap"] + VAL_H / 2), DEMO_TEXT.get(p, ""),
                   font=vf, fill=rgba(wd["vcol"]), anchor="mm")
        elif knd == "face":
            comp(im, frame_of(assets[wd["strip"]], int(round(v * 126)), 127), (wd["x"], wd["y"]))
        elif knd == "key":
            comp(im, assets[wd["img"] + ("_on.png" if v >= 0.5 else "_off.png")], (wd["x"], wd["y"]))
        elif knd == "led":
            s = wd["size"]
            fr = wd["frames"]
            comp(im, frame_of(assets[wd["strip"]], int(round(v * (fr - 1))), fr), (wd["cx"] - s // 2, wd["cy"] - s // 2))
    if qrects:
        d = ImageDraw.Draw(im)
        for q in qrects:
            x, y, w, h = map(int, q.split())
            d.rounded_rectangle([x, y, x + w, y + h], radius=8, outline=(255, 162, 26, 255), width=3)
    return im.convert("RGB")


def check_params(path):
    with open(path, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", expected "%s"' % (i, a, b))
        sys.exit("make_skin: %d parameters, expected %d" % (len(names), len(PARAMS)))
    for p in params:
        if p["name"] in CHOICES and p.get("choices") and p["choices"] != CHOICES[p["name"]]:
            sys.exit("make_skin: choices of %s differ" % p["name"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    a = ap.parse_args()
    check_params(a.params)
    check_touch("PEDAL", pedal_widgets())
    check_touch("EXP", exp_widgets())
    audit()
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    for nm in ("Volume", "Grab", "Mix", "Pitch", "Size"):
        save("face_%s.png" % nm.lower(), face_pointer_strip(nm))
    for nm in ("AGR", "XPD", "FR"):
        save("fp_%s_off.png" % nm.lower(), toggle_patch(nm, 0))
        save("fp_%s_on.png" % nm.lower(), toggle_patch(nm, 1))
    for wd in pedal_widgets():
        if wd.get("img", "").startswith("fclear_"):
            for sfx in ("_on.png", "_off.png"):
                save(wd["img"] + sfx, Image.new("RGBA", (wd["w"], wd["h"]), (0, 0, 0, 0)))
    save("knob_deck.png", knob_strip(DK, albedo=(52, 44, 38), pointer=(244, 232, 214, 255), ring="uni"))
    save("knob_ours.png", knob_strip(OBK, albedo=(52, 44, 38), pointer=(244, 232, 214, 255), ring="uni"))
    save("treadle.png", treadle_strip())
    for nm, colr in (("hold", AMBER), ("engage", RED)):
        lamps = Image.new("RGBA", (LEDP, LEDP * 2), (0, 0, 0, 0))
        lamps.paste(face_lamp(colr, False), (0, 0))
        lamps.paste(face_lamp(colr, True), (0, LEDP))
        save("led_%s.png" % nm, lamps)
    for on in (False, True):
        sfx = "_on.png" if on else "_off.png"
        save("foot_grab" + sfx, foot_image(on, AMBER))
        save("foot_bypass" + sfx, foot_image(on, RED))
        save("key_sync" + sfx, key_cap(KEY_W, KEY_H, "SYNC", on, AMBER))
        save("key_trails" + sfx, key_cap(KEY_W, KEY_H, "TRAILS", on, RED))
        for name in ("agr", "xpd", "fr"):
            save("tgl_" + name + sfx, toggle_image(on, TOG_W, TOG_H))

    bg = draw_pedal_tab()
    bg.save(os.path.join(a.out, "bg_pedal.png"), optimize=True)
    bg_exp = draw_exp_tab()
    bg_exp.save(os.path.join(a.out, "bg_exp.png"), optimize=True)
    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs = {}
    for wd in pedal_widgets() + exp_widgets():
        if wd["kind"] in ("knob", "face"):
            name = cell_name(wd)
            if name not in cell_defs:
                cell_defs[name] = (knob_cell_def(wd) if wd["kind"] == "knob" else face_def(wd))[0]
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_tui(cell_defs)) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        for fn in os.listdir(a.preview):
            if fn.startswith("Grazerz - ") and fn.endswith(".png"):
                os.remove(os.path.join(a.preview, fn))
        pw = pedal_widgets()
        render_preview(bg, pw, assets, [column_qrect(pw, c) for c in "ABCD"]).save(
            os.path.join(a.preview, "Grazerz - PEDAL.png"))
        render_preview(bg, pw, assets, None).save(os.path.join(a.preview, "Grazerz - PEDAL (clean).png"))
        ew = exp_widgets()
        render_preview(bg_exp, ew, assets, [column_qrect(ew, c, 8) for c in "AB"]).save(
            os.path.join(a.preview, "Grazerz - EXP.png"))
        render_preview(bg_exp, ew, assets, None).save(os.path.join(a.preview, "Grazerz - EXP (clean).png"))
        bent = bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGBA")
        bd = ImageDraw.Draw(bent)
        for q in bent_board.qlink_rects():
            x, y, w, h = map(int, q.split())
            bd.rounded_rectangle([x, y, x + w, y + h], radius=8, outline=(255, 162, 26, 255), width=3)
        bent.convert("RGB").save(os.path.join(a.preview, "Grazerz - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()
