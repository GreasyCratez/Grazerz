// Grazerz.cpp - a granular sample-slice repeater for standalone MPCs.
//
// SPDX-License-Identifier: MIT
//
// The DSP lives in src/grazer_engine.h (signal flow at its top), the parameter list in src/grazer_params.h, the
// defaults and factory programs in src/grazer_map.h. This file turns parameters into engine settings, follows the
// MPC's tempo when SYNC is on, and formats the values for the screen.
//
// Modelled on a granular sample-slice repeater: it grazes tiny slices off what you play and repeats them.
//   VOLUME     overall loudness (0 dB at 100). Parameter 0, so a host nudge only changes gain.
//   GRAB       how fast AGR takes a new slice (clockwise = faster). With SYNC, a note length.
//   AGR        the auto-grab clock. Off = free graze (a new slice every time the current one finishes).
//   HOLD       the GRAB footswitch, latched: freeze the current slice until you tap it again.
//   MIX        dry / wet, equal loudness across the throw.
//   XPD        where the expression treadle goes. Off = Pitch (the pedal's left position), On = Size (right).
//   PITCH      upward only, in steps: unison to +4 octaves on the first quarter, then clangorous ratios.
//   SIZE       slice length, about 0.45 ms to 120 ms.
//   F/R        forward / reverse playback of the slice.
//   ENGAGE     the bypass footswitch. On = the effect is in the chain (lamp lit).
// Ours, on the outboard panel and the EXP page: EXPRESSION (the treadle), EDGE (how hard the splice clicks),
// WIDTH, SYNC, TRAILS. Then the BENT page.
//
// Threads: no worker threads, no host calls from process() except the preset report in gc_preset_report.h.
// prepare() / reset() only raise a flag; the engine resets at the start of the next audio block.

#include "mpc_plugin.h"
#include "gc_preset_report.h"
#include "grazer_engine.h"
#include "grazer_map.h"
#include "grazer_params.h"

#include <algorithm>
#include <atomic>
#include <cmath>
#include <cstdio>
#include <string>
#include <vector>

using namespace gz;

class Grazerz : public mpc::Plugin
{
public:
    Grazerz() : mpc::Plugin(makeInfo())
    {
        using namespace mpc;
        auto knob = [&](const char* id, const char* name, int idx) { addParam(floatParam(id, name, 0.0f, 127.0f, kDef[idx], "", 0)); };
        auto choice = [&](const char* id, const char* name, std::vector<std::string> c, int idx) { addParam(choiceParam(id, name, std::move(c), (int)kDef[idx])); };
        auto sw = [&](const char* id, const char* name, int idx) { addParam(boolParam(id, name, kDef[idx] >= 0.5f)); };
        knob("volume", "Volume", kVolume);
        knob("grab", "Grab", kGrab);
        sw("agr", "AGR", kAgr);
        sw("hold", "Hold", kHold);
        knob("mix", "Mix", kMix);
        sw("xpd", "XPD", kXpd);
        knob("pitch", "Pitch", kPitch);
        knob("size", "Size", kSize);
        sw("rev", "F/R", kRev);
        sw("engage", "Engage", kEngage);
        knob("expr", "Expression", kExpression);
        knob("edge", "Edge", kEdge);
        knob("width", "Width", kWidth);
        sw("sync", "Sync", kSync);
        sw("trails", "Trails", kTrails);
        knob("b_bitrot", "Bit Rot", kBBitRot);
        knob("b_crystal", "Crystal", kBCrystal);
        knob("b_scatter", "Scatter", kBScatter);
        knob("b_loopback", "Loopback", kBLoopback);
        knob("b_sag", "Sag", kBSag);
        knob("b_ghost", "Ghost", kBGhost);
        choice("b_chew", "Chew", { "Whole", "Chew", "Swarm" }, kBChew);
        addParam(boolParam("b_bend", "Bend", false));
        if (numParams() != kNumParams) mpc::log("Grazerz: parameter count mismatch");

        for (const ProgDef& pd : programs())
        {
            std::vector<float> v((size_t)numParams());
            for (int i = 0; i < numParams(); ++i) v[(size_t)i] = param(i).def;
            for (const KV& x : pd.kv) v[(size_t)x.p] = x.v;
            addProgram(pd.name, v);
        }
    }

    void prepare(double sampleRate, int /*maxBlockSize*/) override
    {
        pendingFs_.store(sampleRate > 1000.0 ? sampleRate : 48000.0, std::memory_order_release);
        resetPending_.store(true, std::memory_order_release);
    }

    void reset() override { resetPending_.store(true, std::memory_order_release); }

    void process(mpc::ProcessContext& ctx) override
    {
        const double newFs = pendingFs_.exchange(0.0, std::memory_order_acq_rel);
        if (newFs > 0.0) { fs_ = newFs; engine_.prepare((float)fs_); resetPending_.store(true); }
        const bool doReset = resetPending_.exchange(false, std::memory_order_acq_rel);

        float v[kNumParams];
        for (int i = 0; i < kNumParams; ++i) v[i] = param(i).toPlain(getNormalised(i));
        grz::Settings s = toSettings(v);
        if (ctx.transport.playing && ctx.transport.tempoValid)
            s.bpm = std::clamp(ctx.transport.bpm, 20.0, 400.0);
        lastBpm_.store((float)s.bpm, std::memory_order_relaxed);
        lastSync_.store(s.sync, std::memory_order_relaxed);

        if (doReset) { engine_.set(s); engine_.reset(); }
        engine_.set(s);
        const float* inL = ctx.inputs[0];
        const float* inR = ctx.numInputs > 1 ? ctx.inputs[1] : ctx.inputs[0];
        float* outL = ctx.outputs[0];
        float* outR = ctx.numOutputs > 1 ? ctx.outputs[1] : ctx.outputs[0];
        engine_.process(inL, inR, outL, outR, ctx.numFrames);
    }

    bool formatValue(int index, float v, std::string& out) override
    {
        char buf[48];
        const int iv = (int)std::lround(v);
        const bool synced = lastSync_.load(std::memory_order_relaxed) && lastBpm_.load(std::memory_order_relaxed) > 0.0f;
        switch (index)
        {
            case kVolume:
            {
                const float g = grz::volumeGain(v);
                if (g <= 0.0001f) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%+.1f dB", 20.0 * std::log10((double)g));
                out = buf; return true;
            }
            case kGrab:
                if (synced) { out = grz::kSyncName[grz::syncStep(v)]; return true; }
                {
                    const float sec = grz::grabSec(v);
                    if (sec < 1.0f) std::snprintf(buf, sizeof buf, "%.0f ms", (double)sec * 1000.0);
                    else std::snprintf(buf, sizeof buf, "%.2f s", (double)sec);
                    out = buf; return true;
                }
            case kMix: case kEdge: case kWidth:
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(v / 127.0f * 100.0f));
                out = buf; return true;
            case kXpd: out = v >= 0.5f ? "Size" : "Pitch"; return true;
            case kPitch:
            {
                const grz::PitchStep& p = grz::pitchOf(iv);
                if (p.name[0] == 'c') std::snprintf(buf, sizeof buf, "x%.1f", (double)p.ratio);
                else std::snprintf(buf, sizeof buf, "%s", p.name);
                out = buf; return true;
            }
            case kSize:
            {
                const float ms = grz::sizeSec(v) * 1000.0f;
                if (ms < 10.0f) std::snprintf(buf, sizeof buf, "%.1f ms", (double)ms);
                else std::snprintf(buf, sizeof buf, "%.0f ms", (double)ms);
                out = buf; return true;
            }
            case kRev: out = v >= 0.5f ? "Rev" : "Fwd"; return true;
            case kEngage: out = v >= 0.5f ? "On" : "Bypass"; return true;
            case kExpression:
            {
                const int d = (int)std::lround((v - 64.0f) / 63.0f * 100.0f);
                if (std::abs(d) < 2) { out = "Knob"; return true; }
                std::snprintf(buf, sizeof buf, "%+d %%", std::clamp(d, -100, 100));
                out = buf; return true;
            }
            case kBBitRot: case kBCrystal: case kBScatter: case kBLoopback: case kBSag: case kBGhost:
                if (iv <= 0) { out = "Off"; return true; }
                std::snprintf(buf, sizeof buf, "%d %%", (int)std::lround(v / 127.0f * 100.0f));
                out = buf; return true;
            default: break;
        }
        return false;
    }

private:
    static mpc::PluginInfo makeInfo()
    {
        mpc::PluginInfo i;
        i.name = "Grazerz";
        i.vendor = "GreasyCratez";
        i.uniqueId = MPC_FOURCC('G', 'r', 'z', 'r');
        i.version = 101;
        i.isInstrument = false;
        i.numInputs = 2;
        i.numOutputs = 2;
        i.sendsMidi = false;
        i.wantsMidi = false;
        i.tailSamples = 0;
        return i;
    }

    grz::Engine engine_;
    double fs_ = 48000.0;
    std::atomic<float> lastBpm_{ 0.0f };
    std::atomic<bool> lastSync_{ false };
    std::atomic<double> pendingFs_{ 0.0 };
    std::atomic<bool> resetPending_{ true };
};

GC_PLUGIN_ENTRY(Grazerz)
