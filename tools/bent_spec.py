"""bent_spec.py - Grazerz's BENT page: the grain board after a circuit bender got to it.

The board of a sample-slice repeater: the DSP (U1), the grain SRAM (U2), the codec (U3), the grab-clock crystal
(Y1), the engage LED (D2), the 3.3 V regulator (U4) and the expression jack (J3). The bends:
  BIT ROT    low data lines lifted, a flying wire on the sign bit     -> crumbly, crackling slices
  CRYSTAL    a finger on the grab clock                                -> the pitch steps wander
  SCATTER    a loose address line                                      -> each grab starts somewhere older
  LOOPBACK   the codec output bodged back into the ADC                 -> slices of slices
  SAG        a trimpot starving the regulator                          -> the wet browns out
  GHOST      a second read at twice the clock                          -> an octave-up copy under the slice
  CHEW       three jumpers: WHOLE (stock) / CHEW (held samples) / SWARM (two extra reads)
  BEND       the toggle that switches all of it in (down = the stock pedal)
Ink-blue solder mask, a goat with its head in a crate of records, REV GC-75.

Q-Links in columns: left Bit Rot, Crystal, Scatter, Loopback; right Sag, Ghost, Chew, Bend.
"""

import math

import bent_board as bb

bb.MASKS.setdefault("ink", dict(
    sub=(22, 30, 40), pour=(48, 64, 78), hi=(64, 84, 100), hi2=(88, 110, 128),
    hatch=(96, 118, 136), panel=(14, 18, 24), line=(226, 230, 234), dim=(190, 202, 214),
    edge=(12, 16, 22), bevel=(78, 98, 116)))

_mascot_mask = bb.mascot_mask


def _goat_mask(kind, x, y, s=1.0):
    """A goat, head down in a crate, grazing. Horns, a beard, a record under the muzzle."""
    if kind != "grazing goat":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def ell(cx, cy, rx, ry, fill=255):
        ax, ay = T(cx, cy)
        bb._ell(d, ax, ay, rx * s, ry * s, fill)

    def poly(points, fill=255):
        d.polygon(bb.pts([T(*q) for q in points]), fill=fill)

    # body, haunch, chest
    ell(118, 150, 52, 36)
    ell(78, 168, 28, 22)
    ell(156, 132, 26, 22)
    # neck down to the crate
    poly([(138, 118), (168, 108), (176, 150), (150, 156)])
    # head, muzzle in the crate, beard
    ell(186, 118, 22, 16)
    poly([(196, 112), (236, 128), (228, 142), (190, 132)])
    ell(214, 146, 8, 12)
    # horns
    poly([(176, 104), (162, 62), (174, 58), (188, 100)])
    poly([(190, 102), (214, 48), (224, 56), (200, 108)])
    # eye cut out
    ell(196, 114, 3.2, 3.2, 0)
    # legs
    poly([(86, 176), (74, 230), (88, 232), (100, 180)])
    poly([(108, 180), (112, 234), (126, 232), (118, 178)])
    poly([(140, 176), (150, 228), (164, 224), (152, 172)])
    poly([(158, 168), (186, 220), (198, 212), (170, 160)])
    # the crate under the muzzle
    poly([(210, 156), (268, 156), (276, 196), (202, 196)])
    poly([(210, 156), (202, 196), (196, 188), (206, 148)])
    # a record, the hole cut out
    ell(236, 176, 16, 16)
    ell(236, 176, 4, 4, 0)
    # tail
    for k in range(5):
        t = k / 4
        ell(62 - 16 * t, 140 - 22 * t, 8 - t, 7)
    return m, extras, dots


bb.mascot_mask = _goat_mask

COL_X = (40, 962)
ROW_Y = (44, 186, 328, 470)


def _slot_box(row, col):
    return COL_X[row], ROW_Y[col], bb.SLOT_W, bb.SLOT_H


def _qlink_rects():
    return ["%d %d %d %d" % (x - 6, ROW_Y[0] - 6, bb.SLOT_W + 12, ROW_Y[3] + bb.SLOT_H - ROW_Y[0] + 12) for x in COL_X]


bb.slot_box = _slot_box
bb.qlink_rects = _qlink_rects
bb.SLOT_X = list(COL_X)


def qlink_columns(spec):
    return [[c["param"] for c in spec["top"]], [c["param"] for c in spec["bottom"]]]


LPAD = bb.SLOT_W + 14
RPAD = -14


def lpad(k):
    return (COL_X[0] + LPAD, ROW_Y[k] + bb.SLOT_H + 14)


def rpad(k):
    return (COL_X[1] + RPAD, ROW_Y[k] - 14)


Y1 = (430, 104)          # grab-clock crystal
U1 = (600, 104)          # DSP
U4 = (850, 104)          # regulator
D2 = (420, 236)          # engage LED
U2 = (640, 300)          # grain SRAM
JMP = (820, 300)         # chew jumpers
U3 = (520, 452)          # codec
J3 = (820, 452)          # expression jack
SAGPOT = (850, 196)


def parts(d, lyr):
    _ = lyr
    bb.crystal(d, Y1[0], Y1[1], "12.288", w=64, h=24)
    bb.silk_text(d, (Y1[0] - 40, Y1[1] + 18), "Y1  GRAB CLK", 12)
    bb.dip(d, U1[0], U1[1], 16, 170, 58, ["DSP", "SLICE"], print_size=14)
    bb.silk_text(d, (U1[0] - 86, U1[1] - 50), "U1", 14)
    bb.film_box(d, U4[0], U4[1], 48, 30, "3V3", col=(38, 38, 42))
    bb.silk_text(d, (U4[0] - 30, U4[1] + 22), "U4  REG 3V3", 12)
    bb.trimpot(d, SAGPOT[0], SAGPOT[1], 26, 150)
    bb.silk_text(d, (SAGPOT[0] - 16, SAGPOT[1] + 20), "VR1", 12)
    bb.led(d, D2[0], D2[1], 9, (210, 48, 36))
    bb.silk_text(d, (D2[0] - 28, D2[1] + 16), "D2  ENGAGE", 12)
    bb.dip(d, U2[0], U2[1], 20, 210, 62, ["SRAM", "GRAIN"], print_size=14)
    bb.silk_text(d, (U2[0] - 106, U2[1] - 52), "U2", 14)
    for k in range(3):
        bb.silk_rect(d, (JMP[0] - 34 + k * 34 - 12, JMP[1] - 10, JMP[0] - 34 + k * 34 + 12, JMP[1] + 10), r=3)
    bb.silk_text(d, (JMP[0] - 70, JMP[1] + 16), "JP1  WHOLE CHEW SWARM", 12)
    bb.dip(d, U3[0], U3[1], 16, 150, 54, ["CODEC", "24/48"], print_size=14)
    bb.silk_text(d, (U3[0] - 76, U3[1] - 48), "U3", 14)
    bb.silk_rect(d, (J3[0] - 30, J3[1] - 22, J3[0] + 30, J3[1] + 22), r=6)
    for k in (-16, 0, 16):
        bb.solder_joint(d, J3[0] + k, J3[1], 5.0)
    bb.silk_text(d, (J3[0] - 36, J3[1] + 28), "J3  TREADLE", 12)
    bb.electrolytic(d, 740, 440, 15, "C9 100u")
    bb.film_box(d, 770, 58, 34, 18, "100n")
    bb.silk_text(d, (762, 76), "C4", 12)
    bb.resistor(d, 360, 430, 548)
    bb.silk_text(d, (388, 520), "R7", 13)


SPEC = dict(
    mask="ink",
    title="GRAZERZ",
    rev="REV GC-75",
    mascot=("grazing goat", 500, 150, 0.92),
    seed=75,
    top=[
        dict(kind="knob", param="Bit Rot", name="Bit Rot", pad_dx=LPAD, to=(U3[0] - 60, U3[1] - 26),
             path=bb.route_hv(lpad(0), (U3[0] - 60, U3[1] - 26))),
        dict(kind="knob", param="Crystal", name="Crystal", pad_dx=LPAD, to=(Y1[0] - 30, Y1[1] + 8),
             path=bb.route_hv(lpad(1), (Y1[0] - 30, Y1[1] + 8))),
        dict(kind="knob", param="Scatter", name="Scatter", pad_dx=LPAD, to=(U2[0] - 100, U2[1] + 20),
             path=bb.route_hv(lpad(2), (U2[0] - 100, U2[1] + 20))),
        dict(kind="knob", param="Loopback", name="Loopback", pad_dx=LPAD, to=(U3[0] - 70, U3[1] + 20),
             path=bb.route_hv(lpad(3), (U3[0] - 70, U3[1] + 20))),
    ],
    bottom=[
        dict(kind="knob", param="Sag", name="Sag", pad_dx=RPAD, to=(SAGPOT[0] + 14, SAGPOT[1] + 10),
             path=bb.route_hv(rpad(0), (SAGPOT[0] + 14, SAGPOT[1] + 10))),
        dict(kind="knob", param="Ghost", name="Ghost", pad_dx=RPAD, to=(U2[0] + 104, U2[1] - 20),
             path=bb.route_hv(rpad(1), (U2[0] + 104, U2[1] - 20))),
        dict(kind="seg", param="Chew", name="Chew", options=["Whole", "Chew", "Swarm"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(Y1[0] + 34, Y1[1]), (U1[0] - 86, U1[1])],
        [(U1[0], U1[1] + 30), (U2[0], U2[1] - 32)],
        [(U1[0] + 86, U1[1]), (U4[0] - 26, U4[1])],
        [(U3[0] + 40, U3[1] - 28), (U2[0] - 40, U2[1] + 32)],
        [(U3[0] + 76, U3[1]), (J3[0] - 30, J3[1])],
        [(D2[0], D2[1] + 10), (U3[0] - 50, U3[1] - 28)],
        [(U4[0], U4[1] + 16), (SAGPOT[0], SAGPOT[1] - 14)],
    ],
    parts=parts,
    tape=[(372, 470, 70, 20, -8, 75)],
    wires=[
        ((SAGPOT[0] - 12, SAGPOT[1] - 6), (912, 170), (912, 92), (U4[0] + 22, U4[1] - 8), (196, 92, 48)),
        ((U2[0] + 60, U2[1] - 32), (690, 220), (580, 220), (U1[0] - 40, U1[1] + 30), (232, 186, 92)),
        ((U3[0] + 60, U3[1] + 28), (560, 540), (470, 540), (U3[0] - 60, U3[1] + 28), (72, 150, 210)),
    ],
    leads=[((U2[0] - 80, U2[1] + 32), (U2[0] + 60, U2[1] + 32), 20, 160, (210, 90, 48), 50)],
    glue=[(Y1[0], Y1[1], 40, 22)],
    kapton=[(U3[0] + 40, U3[1] + 38, 60, 14, -6, 21)],
    sticker=(880, 360),
    notes=[
        (400, 150, "finger here = CRYSTAL", 18, -3),
        (448, 368, "addr line loose -> SCATTER", 18, 2),
        (760, 236, "2x read = GHOST", 17, -2),
        (600, 534, "D0-D3 lifted", 17, -2),
        (600, 478, "out -> ADC bodge", 18, 2),
        (792, 28, "starve it", 19, 3),
    ],
    arrows=[],
    skulls=[],
    stars=[(360, 250), (980, 520)],
    tag=(860, 410),
    legend=(40, 588),
)

PRODUCT = "Grazerz"
TABS = ["PEDAL", "EXP", "BENT"]
ACTIVE = 2
DEMO = {"Bit Rot": (0.35, "35 %"), "Crystal": (0.15, "15 %"), "Scatter": (0.0, "Off"),
        "Loopback": (0.3, "30 %"), "Sag": (0.0, "Off"), "Ghost": (0.45, "45 %"),
        "Chew": (1, ""), "Bend": (1, "")}
