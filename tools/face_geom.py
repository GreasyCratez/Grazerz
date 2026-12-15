"""Grazerz face geometry, shared by the painter (face_paint.py) and the 3D bake (render_pedal.py). No dependencies.

Face units: 380 wide x 520 tall, origin top left, laid out from the reference photo (briefs/Grazerz-ref, never
shipped): the upright orange pedal seen straight down. Model space (Blender): inches, x to the right, y to the back
(top of the pedal), z up, origin under the box's centre.
"""
FW, FH = 380, 520
PED_W = 3.10                         # inches across
PED_L = PED_W * FH / FW              # 4.24 long
PED_H = 1.30                         # box height
UNIT = PED_W / FW                    # inches per face unit

KNOB_R = 27                          # the white fluted knobs, face units
KNOBS = {"Volume": (190, 112), "Grab": (57, 196), "Mix": (144, 196), "Pitch": (236, 196), "Size": (323, 196)}
TOGGLES = {"AGR": (110, 276), "XPD": (190, 276), "FR": (270, 276)}
LEDS = {"Hold": (46, 272), "Engage": (334, 272)}
LED_R = 6.5
FEET = {"Hold": (62, 438), "Engage": (318, 438)}
SCREWS = [(24, 26), (356, 26), (24, 494), (356, 494)]


def model_xy(u, v):
    """Face units -> model x, y."""
    return (u - FW / 2.0) * UNIT, (FH / 2.0 - v) * UNIT
