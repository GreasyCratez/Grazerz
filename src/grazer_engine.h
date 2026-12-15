// grazer_engine.h - Grazerz DSP: a granular sample-slice repeater.
//
// SPDX-License-Identifier: MIT  (all code here is ours; no code from the pedal's maker)
//
// What it does, in one pass per sample:
//
//   in --> ring (always recording, both channels, even while bypassed)
//            |
//            +-- a grain of SIZE samples, played back at a stepped rate (PITCH, upward only)
//            |     forward, or backward when F/R is on
//            |     * AGR off, Hold off: when the grain finishes, grab the newest SIZE samples (free graze:
//            |       you can keep playing; short sizes buzz, longer ones slap like a tiny echo)
//            |     * AGR on: an internal clock (the GRAB knob, or a note length when SYNC is on) grabs a new
//            |       slice, and the current one loops until that clock fires
//            |     * Hold on: the slice freezes. The loop period locks at the moment of the grab. Shorten SIZE
//            |       or raise PITCH after that and the slice ends early: the rest of the period is silence (a gap)
//            |
//            +-- EDGE is a short fade at the splice (0 = a hard cut, the pedal's click; higher = a softer join)
//            +-- WIDTH reads the right channel from slightly older audio
//            +-- BENT, only while Bend is up: bit rot, a wandering clock, a scattered grab point, feedback into
//                the ring, a sagging lowpass, an octave-up ghost, and the Chew switch
//
//   dry * in + wet * grain, then VOLUME. Bypass (Engage off, Trails off) copies the input exactly. Engage is
//   crossfaded over ~10 ms (no pop). Engage off with Trails on lets the slice that is sounding finish its pass on
//   top of the dry signal and then goes dry (no new grabs). Engaging again grabs a fresh slice, so nothing from
//   before the bypass is replayed.
//
// Ranges are our reading: the manual and the reviews give no milliseconds. Premier Guitar (June 2018) measured the
// pitch knob as four octaves of steps in the first quarter of its travel, nothing downward, and increasingly
// clangorous after that, and described the longest slices as still very short. SIZE is 0.45 ms .. 120 ms. PITCH is
// a table: unison through +4 octaves on CC 0..31 (octaves and fifths sit on plateaus), then inharmonic ratios up
// to about 50x. GRAB, with AGR on, runs from 1.6 s down to 18 ms.
//
// Realtime: the ring, the pitch table and the fade window are allocated in the constructor. process() allocates
// nothing, locks nothing, and calls no transcendental per sample.

#pragma once

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

namespace grz {

constexpr float kPi = 3.14159265358979f;
constexpr int kRingBits = 17;
constexpr int kRing = 1 << kRingBits;          // 131072 frames: 2.7 s at 48 kHz, still > 120 ms at 192 kHz
constexpr int kMask = kRing - 1;

inline float dbToGain(float db) { return std::pow(10.0f, db * 0.05f); }

// VOLUME: 0 = silence, 100 = 0 dB exactly, 127 = +6 dB. Overall loudness of the mix (not the bypassed input).
inline float volumeGain(float v)
{
    v = std::clamp(v, 0.0f, 127.0f);
    if (v <= 100.0f) return v / 100.0f;
    return dbToGain((v - 100.0f) / 27.0f * 6.0f);
}

// SIZE: 0.45 ms .. 120 ms, log. Our reading (see the file header).
inline float sizeSec(float v)
{
    const float t = std::clamp(v, 0.0f, 127.0f) / 127.0f;
    return 0.00045f * std::pow(0.120f / 0.00045f, t);
}
inline int sizeFrames(float v, float fs)
{
    const int n = (int)std::lround(sizeSec(v) * fs);
    const int cap = std::max(32, kRing / 4);
    return std::clamp(n, 8, cap);
}

// GRAB, AGR on, free running: 1.6 s at CC 0 down to 18 ms at CC 127 (clockwise = faster).
inline float grabSec(float v)
{
    const float t = std::clamp(v, 0.0f, 127.0f) / 127.0f;
    return 1.6f * std::pow(0.018f / 1.6f, t);
}

// SYNC divisions of a quarter note, across the GRAB knob.
constexpr int kSyncSteps = 8;
constexpr float kSyncBeats[kSyncSteps] = { 0.25f, 0.5f, 0.75f, 1.0f, 2.0f, 4.0f, 8.0f, 16.0f };
constexpr const char* kSyncName[kSyncSteps] = { "1/16", "1/8", "1/8.", "1/4", "1/2", "1 bar", "2 bars", "4 bars" };
inline int syncStep(float v)
{
    return std::clamp((int)(std::clamp(v, 0.0f, 127.0f) / 127.0f * (kSyncSteps - 0.001f)), 0, kSyncSteps - 1);
}

// WIDTH: 0 .. 40 ms of extra age on the right channel's grab.
inline float widthSec(float v) { return std::clamp(v, 0.0f, 127.0f) / 127.0f * 0.040f; }

// EDGE: 0 = hard splice. Above that, a fade of up to ~28 % of the slice.
inline int edgeFrames(float edge, int playLen)
{
    if (edge <= 0.5f || playLen < 4) return 0;
    const float t = std::clamp(edge, 0.0f, 127.0f) / 127.0f;
    const int n = (int)std::lround(4.0f + t * t * 0.28f * (float)playLen);
    return std::clamp(n, 0, std::max(0, playLen / 2));
}

// Pitch table. CC 0..31: musical steps, four octaves, plateaus on the consonant ones (our reading of "four octaves
// in the first quarter, step by step, octave and fifth easy to find"). CC 32..127: clangorous, inharmonic, faster.
struct PitchStep { float ratio; const char* name; };

inline const PitchStep& pitchOf(int cc)
{
    static PitchStep table[128];
    static bool ready = false;
    if (!ready)
    {
        struct Mark { int cc; float ratio; const char* name; };
        const Mark marks[] = {
            { 0, 1.0f, "unison" },
            { 2, 1.122462f, "M2" },
            { 4, 1.259921f, "M3" },
            { 6, 1.334840f, "P4" },
            { 8, 1.498307f, "P5" },
            { 10, 1.681793f, "M6" },
            { 12, 1.887749f, "M7" },
            { 14, 2.0f, "+1 oct" },
            { 16, 2.519842f, "+oct M3" },
            { 18, 2.996614f, "+oct P5" },
            { 20, 4.0f, "+2 oct" },
            { 22, 5.039684f, "+2 M3" },
            { 24, 5.993228f, "+2 P5" },
            { 26, 8.0f, "+3 oct" },
            { 28, 12.0f, "+3 P5" },
            { 30, 16.0f, "+4 oct" },
        };
        int m = 0;
        for (int c = 0; c < 32; ++c)
        {
            while (m + 1 < (int)(sizeof marks / sizeof marks[0]) && marks[m + 1].cc <= c) ++m;
            table[c] = { marks[m].ratio, marks[m].name };
        }
        for (int c = 32; c < 128; ++c)
        {
            const float t = (float)(c - 32) / 95.0f;
            const float base = 16.2f * std::pow(3.1f, t);                 // just past +4 oct, up to ~50x
            const float wob = 1.0f + 0.04f * (float)((c * 3) % 5) / 4.0f;  // a few percent sharp, never back under 16x
            table[c] = { base * wob, "clang" };
        }
        ready = true;
    }
    return table[std::clamp(cc, 0, 127)];
}

struct Settings
{
    float volume = 100, grab = 80, mix = 64, pitch = 0, size = 70;
    float expression = 64, edge = 24, width = 0;
    bool agr = true, hold = false, xpd = false, rev = false, engage = true;
    bool sync = false, trails = false;
    double bpm = 0;
    bool bend = false;
    float bBitRot = 0, bCrystal = 0, bScatter = 0, bLoopback = 0, bSag = 0, bGhost = 0;
    int bChew = 0;          // 0 whole, 1 chew (sample-hold inside the slice), 2 swarm (two extra reads)
};

struct Rng
{
    uint32_t s = 0xA341316Cu;
    uint32_t next() { s ^= s << 13; s ^= s >> 17; s ^= s << 5; return s; }
    float uni() { return (float)(next() >> 8) * (1.0f / 16777216.0f); }
};

class Engine
{
public:
    Engine()
    {
        ringL_.assign(kRing, 0.0f);
        ringR_.assign(kRing, 0.0f);
        fade_.assign(2048, 1.0f);
        for (int i = 0; i < 2048; ++i)
        {
            const float t = (float)i / 2047.0f;
            fade_[i] = std::sin(t * kPi * 0.5f);          // equal-power rise, looked up per sample
        }
        reset();
    }

    void prepare(float fs) { fs_ = fs > 1000.0f ? fs : 48000.0f; }

    void reset()
    {
        std::fill(ringL_.begin(), ringL_.end(), 0.0f);
        std::fill(ringR_.begin(), ringR_.end(), 0.0f);
        w_ = 0;
        filled_ = 0;
        have_ = false;
        holding_ = false;
        tick_ = 0;
        period_ = 1;
        play_ = 1;
        capStartL_ = capStartR_ = 0;
        capLen_ = 8;
        lockLen_ = 8;
        lockRate_ = 1.0f;
        clock_ = 0;
        wetHeld_ = 0.0f;
        sagZ_ = 0.0f;
        trail_ = false;
        prevEngage_ = true;
        byp_ = -1.0f;                            // snaps to Engage on the next block
        drySm_ = wetSm_ = volSm_ = -1.0f;       // snap on the next block
        rng_.s = 0xA341316Cu;
        crystal_ = 0.0f;
    }

    void set(const Settings& s) { s_ = s; }

    void process(const float* inL, const float* inR, float* outL, float* outR, int n)
    {
        const float fs = fs_;
        const int sizeNow = sizeFrames(s_.size, fs);
        const float rateBase = pitchOf((int)std::lround(std::clamp(s_.pitch, 0.0f, 127.0f))).ratio;
        const bool reverse = s_.rev;
        const bool crystalOn = s_.bend && s_.bCrystal > 0.5f;
        const float crystalDepth = crystalOn ? std::clamp(s_.bCrystal, 0.0f, 127.0f) / 127.0f : 0.0f;
        const float crystalInc = crystalOn ? 0.17f / fs : 0.0f;

        float grabFrames = grabSec(s_.grab) * fs;
        if (s_.sync && s_.bpm >= 20.0)
            grabFrames = (float)(kSyncBeats[syncStep(s_.grab)] * 60.0 / s_.bpm * (double)fs);
        grabFrames = std::clamp(grabFrames, 8.0f, fs * 8.0f);
        const int clockPeriod = std::max(8, (int)std::lround(grabFrames));

        const int widthFr = (int)std::lround(widthSec(s_.width) * fs);
        const int fadeN = edgeFrames(s_.edge, sizeNow);

        // Block targets. Smoothed per sample, except right after reset (drySm_ < 0 snaps).
        const float mixT = std::clamp(s_.mix, 0.0f, 127.0f) / 127.0f;
        const float dryT = std::sqrt(std::max(0.0f, 1.0f - mixT));
        const float wetT = std::sqrt(std::max(0.0f, mixT));          // linear-in-power, no trig in the loop
        const float volT = volumeGain(s_.volume);
        if (drySm_ < 0.0f) { drySm_ = dryT; wetSm_ = wetT; volSm_ = volT; }
        const float coef = 1.0f - std::exp(-1.0f / (0.012f * fs));   // ~12 ms, once per block

        const bool bend = s_.bend;
        const float bitAmt = bend ? std::clamp(s_.bBitRot, 0.0f, 127.0f) / 127.0f : 0.0f;
        const float bitSteps = bitAmt > 0.0f ? std::max(2.0f, 256.0f * std::pow(0.5f, bitAmt * 8.0f)) : 256.0f;
        const float scatAmt = bend ? std::clamp(s_.bScatter, 0.0f, 127.0f) / 127.0f : 0.0f;
        const float loopG = bend ? std::clamp(s_.bLoopback, 0.0f, 127.0f) / 127.0f * 0.72f : 0.0f;
        const float sagAmt = bend ? std::clamp(s_.bSag, 0.0f, 127.0f) / 127.0f : 0.0f;
        const float ghostG = bend ? std::clamp(s_.bGhost, 0.0f, 127.0f) / 127.0f * 0.35f : 0.0f;
        const int chew = bend ? std::clamp(s_.bChew, 0, 2) : 0;
        const float sagA = sagAmt * sagAmt * 0.985f;                 // one-pole mix, no tan

        // Engage edges. Falling with Trails on: let the sounding slice finish. Rising: grab a fresh slice (the ring
        // kept recording while bypassed), unless a trail is still playing.
        const bool eng = s_.engage;
        if (eng != prevEngage_)
        {
            if (!eng) trail_ = s_.trails && have_;
            else
            {
                if (!trail_) { tick_ = std::max(tick_, play_); clock_ = 0; holding_ = false; }
                trail_ = false;
            }
            prevEngage_ = eng;
        }
        if (byp_ < 0.0f) byp_ = eng ? 1.0f : 0.0f;
        const float bypStep = 1.0f / std::max(8.0f, 0.010f * fs);

        if (!eng && !trail_ && byp_ <= 0.0f)
        {
            for (int i = 0; i < n; ++i) record(inL[i], inR ? inR[i] : inL[i], 0.0f);
            for (int i = 0; i < n; ++i) { outL[i] = inL[i]; outR[i] = inR ? inR[i] : inL[i]; }
            holding_ = false;
            return;
        }

        for (int i = 0; i < n; ++i)
        {
            byp_ = eng ? std::min(1.0f, byp_ + bypStep) : std::max(0.0f, byp_ - bypStep);
            drySm_ += (dryT - drySm_) * coef;
            wetSm_ += (wetT - wetSm_) * coef;
            volSm_ += (volT - volSm_) * coef;
            float rate = rateBase;
            if (crystalOn)
            {
                crystal_ += crystalInc;
                if (crystal_ >= 1.0f) crystal_ -= 1.0f;
                const float tri = crystal_ < 0.5f ? crystal_ * 4.0f - 1.0f : 3.0f - crystal_ * 4.0f;
                rate *= 1.0f + crystalDepth * 0.08f * tri;
            }
            rate = std::max(1.0f, rate);

            const float inSampleL = inL[i];
            const float inSampleR = inR ? inR[i] : inL[i];
            const float fb = loopG > 0.0f ? wetHeld_ * loopG : 0.0f;
            record(inSampleL + fb, inSampleR + fb, loopG);

            const bool noGrab = trail_ && !eng;      // a trail only finishes the slice it has
            if (!have_)
            {
                if (filled_ >= sizeNow) capture(sizeNow, widthFr, scatAmt, rate, clockPeriod);
            }
            else if (noGrab)
            {
            }
            else if (s_.hold)
            {
                if (!holding_) capture(sizeNow, widthFr, scatAmt, rate, clockPeriod);
                holding_ = true;
            }
            else
            {
                holding_ = false;
                if (s_.agr)
                {
                    if (--clock_ <= 0) capture(sizeNow, widthFr, scatAmt, rate, clockPeriod);
                }
                else if (tick_ >= play_)
                    capture(sizeNow, widthFr, scatAmt, rate, clockPeriod);
            }

            float gL = 0.0f, gR = 0.0f;
            bool trailOut = false;
            if (have_)
            {
                const int curLen = std::clamp(sizeNow, 8, capLen_);
                play_ = std::max(1, (int)std::lround((float)curLen / rate));
                if (!holding_)
                    period_ = play_;
                // Hold locks the period. A shorter slice or a faster rate opens a gap until the lock wraps.
                const bool sounding = tick_ < play_;
                if (sounding)
                {
                    float pos = (float)tick_ * rate;
                    if (chew == 1) pos = std::floor(pos / 8.0f) * 8.0f;
                    if (reverse) pos = (float)curLen - 1.0f - pos;
                    pos = std::clamp(pos, 0.0f, (float)curLen - 1.001f);
                    gL = readAt(ringL_, capStartL_, pos);
                    gR = readAt(ringR_, capStartR_, pos);
                    if (chew == 2)
                    {
                        const float p2 = std::clamp(pos * 0.75f, 0.0f, (float)curLen - 1.001f);
                        const float p3 = std::clamp(pos * 1.5f, 0.0f, (float)curLen - 1.001f);
                        gL = gL * 0.62f + readAt(ringL_, capStartL_, p2) * 0.22f + readAt(ringL_, capStartL_, p3) * 0.16f;
                        gR = gR * 0.62f + readAt(ringR_, capStartR_, p2) * 0.22f + readAt(ringR_, capStartR_, p3) * 0.16f;
                    }
                    if (ghostG > 0.0f)
                    {
                        const float pg = std::clamp(pos * 2.0f, 0.0f, (float)curLen - 1.001f);
                        gL += readAt(ringL_, capStartL_, pg) * ghostG;
                        gR += readAt(ringR_, capStartR_, pg) * ghostG;
                    }
                    if (fadeN > 0)
                    {
                        float env = 1.0f;
                        if (tick_ < fadeN) env = fade_[(int)((float)tick_ / (float)fadeN * 2047.0f)];
                        else if (tick_ > play_ - fadeN)
                            env = fade_[(int)((float)(play_ - 1 - tick_) / (float)fadeN * 2047.0f)];
                        gL *= env;
                        gR *= env;
                    }
                    if (bitAmt > 0.0f)
                    {
                        gL = bitRot(gL, bitAmt, bitSteps);
                        gR = bitRot(gR, bitAmt, bitSteps);
                    }
                    if (sagAmt > 0.0f)
                    {
                        const float m = gL + gR;
                        sagZ_ += (m - sagZ_) * (1.0f - sagA);
                        const float drop = (rng_.next() >> 28) == 0 ? 0.15f : 1.0f;   // occasional brownout
                        const float y = sagZ_ * 0.5f * (1.0f - 0.85f * sagAmt) * drop;
                        gL = gL * (1.0f - sagAmt) + y;
                        gR = gR * (1.0f - sagAmt) + y;
                    }
                }
                trailOut = trail_ && !eng;
                if (++tick_ >= period_)
                {
                    // AGR and Hold loop this slice. Free graze leaves tick at the end so the next sample grabs
                    // a new one instead of replaying the slice that just finished.
                    if (!holding_ && !s_.agr) tick_ = play_;
                    else tick_ = 0;
                    if (trail_ && !eng) trail_ = false;       // the trail's pass is done
                }
            }

            wetHeld_ = 0.5f * (gL + gR);
            // Engaged mix, and what the bypassed path gives: the dry input, plus the trail while it lasts.
            // byp_ crossfades the two (1 = engaged), so Engage never pops.
            const float eL = (inSampleL * drySm_ + gL * wetSm_) * volSm_;
            const float eR = (inSampleR * drySm_ + gR * wetSm_) * volSm_;
            if (byp_ >= 1.0f)
            {
                outL[i] = eL;
                outR[i] = eR;
            }
            else
            {
                const float tw = trailOut ? wetSm_ * volSm_ : 0.0f;
                outL[i] = eL * byp_ + (inSampleL + gL * tw) * (1.0f - byp_);
                outR[i] = eR * byp_ + (inSampleR + gR * tw) * (1.0f - byp_);
            }
        }
    }

private:
    static float soft(float x)
    {
        // Only used when feedback can push the write. Identity near 0, gentle above 1.
        const float a = std::fabs(x);
        if (a <= 1.0f) return x;
        return std::copysign(1.0f + (a - 1.0f) / (1.0f + (a - 1.0f)), x);
    }

    void record(float l, float r, float loopG)
    {
        if (loopG > 0.0f) { l = soft(l); r = soft(r); }
        ringL_[w_] = l;
        ringR_[w_] = r;
        w_ = (w_ + 1) & kMask;
        if (filled_ < kRing) ++filled_;
    }

    void capture(int len, int widthFr, float scatter, float rate, int clockPeriod)
    {
        len = std::clamp(len, 8, std::min(filled_ > 0 ? filled_ : 8, kRing / 4));
        int back = len;
        if (scatter > 0.0f && filled_ > len + 8)
        {
            const int extra = (int)(scatter * scatter * (float)std::min(filled_ - len, (int)(0.45f * fs_)));
            if (extra > 0) back += (int)(rng_.uni() * (float)extra);
        }
        back = std::clamp(back, len, std::max(len, filled_ - 1));
        capStartL_ = (w_ - back) & kMask;
        const int wr = std::min(widthFr, std::max(0, filled_ - back - 1));
        capStartR_ = (capStartL_ - wr) & kMask;
        capLen_ = len;
        lockLen_ = len;
        lockRate_ = std::max(1.0f, rate);
        period_ = std::max(1, (int)std::lround((float)lockLen_ / lockRate_));
        play_ = period_;
        tick_ = 0;
        have_ = true;
        holding_ = s_.hold;
        clock_ = std::max(8, clockPeriod);
    }

    float readAt(const std::vector<float>& ring, int start, float pos) const
    {
        const int i0 = (int)pos;
        const float f = pos - (float)i0;
        const float a = ring[(start + i0) & kMask];
        const float b = ring[(start + i0 + 1) & kMask];
        return a + (b - a) * f;
    }

    float bitRot(float x, float amt, float steps)
    {
        float y = std::floor(x * steps + 0.5f) / steps;
        if (amt > 0.35f && (rng_.next() & 255u) < (uint32_t)(amt * 18.0f)) y = -y;
        return y;
    }

    float fs_ = 48000.0f;
    Settings s_{};
    std::vector<float> ringL_, ringR_, fade_;
    int w_ = 0, filled_ = 0;
    bool have_ = false, holding_ = false, trail_ = false, prevEngage_ = true;
    int capStartL_ = 0, capStartR_ = 0, capLen_ = 8;
    int lockLen_ = 8;
    float lockRate_ = 1.0f;
    int tick_ = 0, period_ = 1, play_ = 1, clock_ = 0;
    float wetHeld_ = 0.0f, sagZ_ = 0.0f;
    float drySm_ = -1.0f, wetSm_ = 0.0f, volSm_ = 1.0f;
    float crystal_ = 0.0f;
    float byp_ = -1.0f;
    Rng rng_{};
};

}  // namespace grz
