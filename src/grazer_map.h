// grazer_map.h - defaults, the plain-value -> engine settings map (with the expression treadle) and the factory
// programs. Shared by the plugin and the tests.
//
// SPDX-License-Identifier: MIT

#pragma once

#include "grazer_engine.h"
#include "grazer_params.h"

#include <algorithm>
#include <cmath>
#include <initializer_list>

namespace gz {

constexpr float kDef[kNumParams] = {
    100,                    // Volume: 0 dB
    80, 1, 0,               // Grab (AGR rate, clockwise = faster), AGR on, Hold off
    64, 0,                  // Mix (equal loudness), XPD = Pitch
    0,                      // Pitch: unison
    70, 0, 1,               // Size (~10 ms), F/R forward, Engage on (a working pedal with no footswitch)
    64, 18, 0, 0, 0,        // Expression noon (no sweep), a short edge, Width, Sync, Trails
    0, 0, 0, 0, 0, 0, 0, 0  // BENT, Bend down
};

// Expression treadle: noon leaves the face knob alone, toe (127) takes the target to max, heel (0) to min.
inline float treadle(float knob, float expr)
{
    knob = std::clamp(knob, 0.0f, 127.0f);
    expr = std::clamp(expr, 0.0f, 127.0f);
    if (expr >= 64.0f) return knob + (127.0f - knob) * ((expr - 64.0f) / 63.0f);
    return knob * (1.0f - (64.0f - expr) / 64.0f);
}

inline grz::Settings toSettings(const float* v)
{
    auto b = [&](int k) { return v[k] >= 0.5f; };
    auto i = [&](int k) { return (int)std::lround(v[k]); };
    grz::Settings s;
    s.volume = v[kVolume];
    s.grab = v[kGrab];
    s.mix = v[kMix];
    s.agr = b(kAgr);
    s.hold = b(kHold);
    s.rev = b(kRev);
    s.engage = b(kEngage);
    s.expression = v[kExpression];
    s.edge = v[kEdge];
    s.width = v[kWidth];
    s.sync = b(kSync);
    s.trails = b(kTrails);
    float pitch = v[kPitch];
    float size = v[kSize];
    if (b(kXpd)) size = treadle(size, v[kExpression]);
    else pitch = treadle(pitch, v[kExpression]);
    s.pitch = std::clamp(pitch, 0.0f, 127.0f);
    s.size = std::clamp(size, 0.0f, 127.0f);
    s.bend = b(kBend);
    s.bBitRot = v[kBBitRot];
    s.bCrystal = v[kBCrystal];
    s.bScatter = v[kBScatter];
    s.bLoopback = v[kBLoopback];
    s.bSag = v[kBSag];
    s.bGhost = v[kBGhost];
    s.bChew = std::clamp(i(kBChew), 0, 2);
    return s;
}

struct KV { int p; float v; };
struct ProgDef { const char* name; std::initializer_list<KV> kv; };

inline const std::initializer_list<ProgDef>& programs()
{
    static const std::initializer_list<ProgDef> p = {
        { "Init", {} },
        { "Free Graze", { { kAgr, 0 }, { kSize, 88 }, { kMix, 58 }, { kEdge, 28 } } },
        { "Perfect Fifth", { { kPitch, 8 }, { kSize, 62 }, { kMix, 70 } } },
        { "Octave Ladder", { { kPitch, 14 }, { kSize, 48 }, { kMix, 72 } } },
        { "Two Octave Buzz", { { kPitch, 20 }, { kSize, 28 }, { kEdge, 4 }, { kMix, 66 } } },
        { "Machine Gun", { { kGrab, 118 }, { kSize, 40 }, { kEdge, 0 }, { kMix, 74 } } },
        { "Slow Mouthful", { { kGrab, 18 }, { kSize, 96 }, { kMix, 80 }, { kEdge, 36 } } },
        { "Reverse Slap", { { kRev, 1 }, { kSize, 100 }, { kGrab, 40 }, { kMix, 68 }, { kEdge, 22 } } },
        { "Freeze Frame", { { kHold, 1 }, { kSize, 84 }, { kAgr, 0 }, { kMix, 90 }, { kEdge, 10 } } },
        { "Clang Garden", { { kPitch, 96 }, { kSize, 22 }, { kEdge, 0 }, { kMix, 60 }, { kGrab, 100 } } },
        { "Wide Crumbs", { { kWidth, 90 }, { kSize, 74 }, { kGrab, 90 }, { kMix, 64 } } },
        { "Soft Join", { { kEdge, 120 }, { kAgr, 0 }, { kSize, 80 }, { kMix, 62 } } },
        { "Insect Choir", { { kPitch, 4 }, { kSize, 18 }, { kGrab, 110 }, { kMix, 78 }, { kEdge, 0 } } },
        { "Synced Eighths", { { kSync, 1 }, { kGrab, 24 }, { kSize, 60 }, { kMix, 66 } } },
        { "Treadle Climb", { { kExpression, 112 }, { kPitch, 0 }, { kSize, 66 }, { kMix, 70 } } },
        { "Heel to Size", { { kXpd, 1 }, { kExpression, 12 }, { kSize, 90 }, { kMix, 64 }, { kGrab, 70 } } },
        { "Bent: Loose Address", { { kBend, 1 }, { kBScatter, 110 }, { kSize, 80 }, { kGrab, 50 }, { kMix, 64 }, { kEdge, 20 } } },
        { "Bent: Crystal Finger", { { kBend, 1 }, { kBCrystal, 100 }, { kPitch, 14 }, { kSize, 70 }, { kMix, 62 } } },
        { "Bent: Hall of Crumbs", { { kBend, 1 }, { kBLoopback, 78 }, { kGrab, 60 }, { kSize, 64 }, { kMix, 52 }, { kVolume, 88 } } },
        { "Bent: Ghost Note", { { kBend, 1 }, { kBGhost, 100 }, { kPitch, 8 }, { kSize, 56 }, { kMix, 58 }, { kVolume, 92 } } },
        { "Bent: Bit Crumbs", { { kBend, 1 }, { kBBitRot, 100 }, { kBChew, 1 }, { kSize, 50 }, { kEdge, 0 }, { kMix, 60 } } },
        { "Bent: Swarm", { { kBend, 1 }, { kBChew, 2 }, { kPitch, 14 }, { kSize, 44 }, { kMix, 56 }, { kVolume, 90 } } },
        { "Bent: Brownout", { { kBend, 1 }, { kBSag, 110 }, { kGrab, 30 }, { kSize, 86 }, { kMix, 64 } } },
    };
    return p;
}

}  // namespace gz
