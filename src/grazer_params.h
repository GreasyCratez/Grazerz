// grazer_params.h - Grazerz parameter list.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin, Q-Links and the MPC Sample Knob FX map depend on
// it). Only ever append, after BENT.
//
// The pedal has no MIDI, so knobs use the family's 0..127 scale. Toggles are bools (a two-position bat switch).

#pragma once

namespace gz {

enum P
{
    kVolume,                                  // overall loudness. Parameter 0 is nudged by the host on load: gain only.
    // --- face, strip by strip, top to bottom (the upright pedal's columns) -----------------------------------------
    kGrab, kAgr, kHold,                       // left strip:   GRAB rate, AGR toggle, GRAB footswitch (latch)
    kMix, kXpd,                               // next strip:   MIX, XPD (off = expression drives Pitch, on = Size)
    kPitch,                                   // next:         PITCH (Volume sits above it; Volume is parameter 0)
    kSize, kRev, kEngage,                     // right strip:  SIZE, F/R, the bypass footswitch (on = effect in the chain)
    // --- ours: not on the pedal ------------------------------------------------------------------------------------
    kExpression, kEdge, kWidth, kSync, kTrails,
    // --- BENT (appended): inert while Bend is down ------------------------------------------------------------------
    kBBitRot, kBCrystal, kBScatter, kBLoopback, kBSag, kBGhost, kBChew, kBend,
    kNumParams
};

}  // namespace gz
