// DSP tests for src/grazer_engine.h. Build + run: python tools/run_tests.py
//
// Measures the slice period against SIZE, the pitch steps (unison and +1 oct), forward vs reverse, AGR replacing
// a frozen slice, bypass exactness and Bend Off bit-exactness. Renders every factory program and stress-runs the
// engine.

#include "grazer_map.h"

#include <chrono>
#include <cmath>
#include <cstring>
#include <cstdio>
#include <functional>
#include <vector>

using namespace grz;
using gz::kDef;
static int fails = 0;
#define CHECK(c, ...) do { if (!(c)) { ++fails; std::printf("FAIL line %d: ", __LINE__); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

static const float FS = 48000.0f;
static const int B = 128;

struct Run
{
    Engine e;
    std::vector<float> L, R;
    explicit Run(const Settings& s) { e.prepare(FS); e.set(s); e.reset(); }
    void feed(int n, const std::function<float(int)>& f, const std::function<Settings(int)>& g)
    {
        L.assign((size_t)n, 0.0f);
        R.assign((size_t)n, 0.0f);
        std::vector<float> a(B), b(B), oa(B), ob(B);
        for (int i = 0; i < n; i += B)
        {
            const int m = std::min(B, n - i);
            for (int k = 0; k < m; ++k) { a[k] = f(i + k); b[k] = a[k]; }
            e.set(g(i));
            e.process(a.data(), b.data(), oa.data(), ob.data(), m);
            for (int k = 0; k < m; ++k) { L[i + k] = oa[k]; R[i + k] = ob[k]; }
        }
    }
    float peak() const
    {
        float p = 0;
        for (size_t i = 0; i < L.size(); ++i) p = std::max(p, std::max(std::fabs(L[i]), std::fabs(R[i])));
        return p;
    }
    float rms(int from, int to) const
    {
        double s = 0; int c = 0;
        for (int i = std::max(0, from); i < to && i < (int)L.size(); ++i)
        { s += (double)L[i] * L[i] + (double)R[i] * R[i]; c += 2; }
        return (float)std::sqrt(s / std::max(1, c));
    }
    bool finite() const
    {
        for (size_t i = 0; i < L.size(); ++i) if (!std::isfinite(L[i]) || !std::isfinite(R[i])) return false;
        return true;
    }
};

static Settings base()
{
    Settings s = gz::toSettings(kDef);
    s.mix = 127; s.volume = 100; s.edge = 0; s.width = 0; s.agr = false; s.hold = true;
    return s;
}
static int sec(float t) { return (int)(t * FS); }

static std::vector<int> peaks(const std::vector<float>& x, int from, float th, int minGap)
{
    std::vector<int> pk;
    for (int i = from; i < (int)x.size(); ++i)
        if (std::fabs(x[i]) > th && (pk.empty() || i - pk.back() >= minGap)) pk.push_back(i);
    return pk;
}

int main()
{
    // ---- bypass is the exact input -------------------------------------------------------------------------------
    {
        Settings s = gz::toSettings(kDef);
        s.engage = false;
        Run r(s);
        const int n = sec(0.5f);
        r.feed(n, [](int i) { return 0.25f * std::sin(2.0f * kPi * 220.0f * (float)i / FS); }, [&](int) { return s; });
        bool exact = true;
        for (int i = 0; i < n; ++i)
        {
            const float in = 0.25f * std::sin(2.0f * kPi * 220.0f * (float)i / FS);
            if (r.L[i] != in || r.R[i] != in) { exact = false; break; }
        }
        CHECK(exact, "bypass is not the exact input");
    }

    // ---- mix 0 at unity volume is the exact input ----------------------------------------------------------------
    {
        Settings s = gz::toSettings(kDef);
        s.mix = 0; s.volume = 100; s.engage = true;
        Run r(s);
        const int n = sec(0.3f);
        r.feed(n, [](int i) { return (i & 1) ? 0.3f : -0.2f; }, [&](int) { return s; });
        bool exact = true;
        for (int i = 0; i < n; ++i)
        {
            const float in = (i & 1) ? 0.3f : -0.2f;
            if (r.L[i] != in || r.R[i] != in) { exact = false; break; }
        }
        CHECK(exact, "mix 0 is not the exact input");
    }

    // ---- Bend Off is bit-identical whatever the bend knobs say ---------------------------------------------------
    {
        Settings a = gz::toSettings(kDef), b = a;
        b.bBitRot = b.bCrystal = b.bScatter = b.bLoopback = b.bSag = b.bGhost = 127;
        b.bChew = 2;
        Run ra(a), rb(b);
        auto phrase = [](int i) { return 0.4f * std::sin(2.0f * kPi * 180.0f * (float)i / FS) * std::exp(-(float)(i % 4000) / 3000.0f); };
        ra.feed(sec(1.5f), phrase, [&](int) { return a; });
        rb.feed(sec(1.5f), phrase, [&](int) { return b; });
        bool same = true;
        for (size_t i = 0; i < ra.L.size(); ++i)
            if (ra.L[i] != rb.L[i] || ra.R[i] != rb.R[i]) { same = false; break; }
        CHECK(same, "Bend Off is not bit-identical");
    }

    // ---- held slice: an impulse repeats every SIZE at unison, and every SIZE/2 at +1 oct -------------------------
    {
        Settings s = base();
        s.pitch = 0;
        const int N = sizeFrames(s.size, FS);
        Run r(s);
        r.feed(sec(0.6f), [&](int i) { return i == 0 ? 0.8f : 0.0f; }, [&](int) { return s; });
        auto pk = peaks(r.L, 0, 0.4f, N / 4);
        CHECK(pk.size() >= 4, "unison hold produced %d peaks, wanted >= 4", (int)pk.size());
        if (pk.size() >= 3)
        {
            const int d0 = pk[1] - pk[0], d1 = pk[2] - pk[1];
            CHECK(std::abs(d0 - N) <= 1 && std::abs(d1 - N) <= 1, "unison period %d/%d, SIZE is %d samples", d0, d1, N);
            CHECK(std::fabs(r.L[pk[1]] - 0.8f) < 0.02f, "held impulse level %f", r.L[pk[1]]);
        }
        bool mono = true;
        for (size_t i = 0; i < r.L.size(); ++i) if (r.L[i] != r.R[i]) { mono = false; break; }
        CHECK(mono, "width 0 should keep L and R identical on a mono input");
    }
    {
        Settings s = base();
        s.pitch = 14;                 // +1 oct, ratio 2
        const int N = sizeFrames(s.size, FS);
        const int half = std::max(1, (int)std::lround((float)N / 2.0f));
        Run r(s);
        r.feed(sec(0.4f), [&](int i) { return i == 0 ? 0.8f : 0.0f; }, [&](int) { return s; });
        auto pk = peaks(r.L, 0, 0.3f, half / 3);
        CHECK(pk.size() >= 4, "octave hold produced %d peaks", (int)pk.size());
        if (pk.size() >= 3)
        {
            const int d0 = pk[1] - pk[0];
            CHECK(std::abs(d0 - half) <= 1, "octave period %d, SIZE/2 is %d", d0, half);
        }
    }

    // ---- reverse plays the impulse from the other end of the slice ----------------------------------------------
    {
        Settings fwd = base(), rev = base();
        rev.rev = true;
        const int N = sizeFrames(fwd.size, FS);
        Run a(fwd), b(rev);
        a.feed(N * 3, [&](int i) { return i == 0 ? 0.8f : 0.0f; }, [&](int) { return fwd; });
        b.feed(N * 3, [&](int i) { return i == 0 ? 0.8f : 0.0f; }, [&](int) { return rev; });
        auto pa = peaks(a.L, 0, 0.4f, N / 4);
        auto pb = peaks(b.L, 0, 0.4f, N / 4);
        CHECK(!pa.empty() && !pb.empty(), "reverse test found no peaks");
        if (!pa.empty() && !pb.empty())
        {
            const int shift = (pb[0] - pa[0] + N) % N;
            CHECK(shift > N / 4, "reverse impulse should land away from the forward one (shift %d of %d)", shift, N);
        }
    }

    // ---- AGR replaces the held slice: after one grab period the impulse is gone ---------------------------------
    {
        Settings s = gz::toSettings(kDef);
        s.mix = 127; s.volume = 100; s.edge = 0; s.width = 0;
        s.hold = false; s.agr = true; s.pitch = 0; s.grab = 0;     // slowest clock, 1.6 s
        s.size = 40;
        const int N = sizeFrames(s.size, FS);
        const int grabN = (int)std::lround(grabSec(0) * FS);
        Run r(s);
        r.feed(grabN + N * 4, [&](int i) { return i == 0 ? 0.9f : 0.0f; }, [&](int) { return s; });
        int late = 0;
        for (int i = grabN + N; i < (int)r.L.size(); ++i) if (std::fabs(r.L[i]) > 0.2f) ++late;
        CHECK(late == 0, "AGR should have grabbed silence, but %d loud samples remain", late);
        auto pk = peaks(r.L, 0, 0.4f, N / 4);
        CHECK(!pk.empty(), "AGR never played the impulse");
    }

    // ---- free graze plays an impulse once, then moves on --------------------------------------------------------
    {
        Settings s = gz::toSettings(kDef);
        s.mix = 127; s.volume = 100; s.edge = 0; s.agr = false; s.hold = false; s.pitch = 0;
        const int N = sizeFrames(s.size, FS);
        Run r(s);
        r.feed(N * 6, [&](int i) { return i == 10 ? 0.8f : 0.0f; }, [&](int) { return s; });
        auto pk = peaks(r.L, 0, 0.4f, 4);
        CHECK(pk.size() == 1, "free graze should play the impulse once, got %d", (int)pk.size());
    }

    // ---- Trails: the sounding slice finishes, then it is the exact dry input (0.1.1 fix: it used to play forever) ----
    for (int mode = 0; mode < 3; ++mode)
    {
        Settings s = gz::toSettings(kDef);
        s.mix = 100; s.trails = true; s.size = 110; s.agr = (mode == 1); s.hold = (mode == 2);
        Run r(s);
        auto tone = [](int i) { return 0.3f * std::sin(2.0f * kPi * 220.0f * (float)i / FS); };
        r.feed(sec(3.0f), tone, [&](int i) { Settings t = s; t.engage = i < sec(1.0f); return t; });
        double early = 0, late = 0;
        for (int i = sec(1.0f) + 600; i < sec(1.0f) + 1600; ++i) { const double d = r.L[i] - tone(i); early += d * d; }
        for (int i = sec(2.0f); i < sec(3.0f); ++i) { const double d = r.L[i] - tone(i); late += d * d; }
        CHECK(early > 1.0e-4, "trails mode %d: no trail was heard after Engage went off", mode);
        CHECK(late == 0.0, "trails mode %d: still wet after 1 s (residue %g)", mode, late);
    }
    // ---- Trails off: bypass is the exact input once the 10 ms crossfade is done ------------------------------------
    {
        Settings s = gz::toSettings(kDef);
        s.mix = 127; s.trails = false;
        Run r(s);
        auto tone = [](int i) { return 0.3f * std::sin(2.0f * kPi * 220.0f * (float)i / FS); };
        r.feed(sec(2.0f), tone, [&](int i) { Settings t = s; t.engage = i < sec(1.0f); return t; });
        bool exact = true;
        for (int i = sec(1.0f) + 700; i < sec(2.0f); ++i) if (r.L[i] != tone(i)) { exact = false; break; }
        CHECK(exact, "bypass after the crossfade is not the exact input");
    }
    // ---- Engage in and out does not pop -----------------------------------------------------------------------------
    {
        Settings s = gz::toSettings(kDef);
        s.mix = 127; s.agr = false; s.edge = 0;       // free graze at unison, no edge: contiguous, no splice steps
        Run r(s);
        auto tone = [](int i) { return 0.3f * std::sin(2.0f * kPi * 220.0f * (float)i / FS); };
        r.feed(sec(3.0f), tone, [&](int i) { Settings t = s; t.engage = (i < sec(1.0f)) || (i >= sec(2.0f)); return t; });
        float mx = 0;
        for (int i = sec(1.0f) - 8; i < sec(1.0f) + 1000; ++i) mx = std::max(mx, std::fabs(r.L[i] - r.L[i - 1]));
        for (int i = sec(2.0f) - 8; i < sec(2.0f) + 1000; ++i) mx = std::max(mx, std::fabs(r.L[i] - r.L[i - 1]));
        CHECK(mx < 0.03f, "Engage pops: largest sample step %f", mx);
    }
    // ---- Re-engage grabs fresh audio: nothing from before the bypass is replayed -----------------------------------
    for (int mode = 0; mode < 3; ++mode)
    {
        Settings s = gz::toSettings(kDef);
        s.mix = 127; s.size = 90; s.grab = 0; s.agr = (mode != 0); s.hold = (mode == 2);
        Run r(s);
        r.feed(sec(5.0f), [](int i) { return i < sec(1.0f) ? 0.3f * std::sin(2.0f * kPi * 220.0f * (float)i / FS) : 0.0f; },
               [&](int i) { Settings t = s; t.engage = !(i >= sec(1.0f) && i < sec(3.0f)); return t; });
        CHECK(r.rms(sec(3.0f) + 1000, sec(4.0f)) < 1.0e-4f, "mode %d: old audio replayed after re-engage (rms %g)", mode,
              r.rms(sec(3.0f) + 1000, sec(4.0f)));
    }

    // ---- pitch table: the landmarks the screen and the ear share ------------------------------------------------
    CHECK(pitchOf(0).ratio == 1.0f, "unison");
    CHECK(pitchOf(8).ratio > 1.49f && pitchOf(8).ratio < 1.51f, "P5");
    CHECK(pitchOf(14).ratio == 2.0f, "+1 oct");
    CHECK(pitchOf(20).ratio == 4.0f, "+2 oct");
    CHECK(pitchOf(30).ratio == 16.0f, "+4 oct");
    CHECK(pitchOf(31).ratio == 16.0f, "end of the first quarter still +4 oct");
    CHECK(pitchOf(32).ratio > 16.0f, "clang starts above 16x");
    CHECK(std::strcmp(pitchOf(14).name, "+1 oct") == 0, "octave name");

    // ---- every factory program: finite, not silent, not slamming the ceiling ------------------------------------
    {
        for (const gz::ProgDef& pd : gz::programs())
        {
            float plain[gz::kNumParams];
            for (int i = 0; i < gz::kNumParams; ++i) plain[i] = kDef[i];
            for (const gz::KV& x : pd.kv) plain[x.p] = x.v;
            Settings s = gz::toSettings(plain);
            s.bpm = 120;
            Run r(s);
            r.feed(sec(1.2f), [](int i) {
                const float e = std::exp(-(float)(i % 2400) / 1800.0f);
                return 0.45f * e * std::sin(2.0f * kPi * (110.0f + (float)((i / 2400) % 5) * 20.0f) * (float)i / FS);
            }, [&](int) { return s; });
            CHECK(r.finite(), "%s produced a non-finite sample", pd.name);
            CHECK(r.peak() < 1.05f, "%s peaked at %f", pd.name, r.peak());
            CHECK(r.rms(sec(0.2f), sec(1.1f)) > 1.0e-4f, "%s looks silent (rms %g)", pd.name, r.rms(sec(0.2f), sec(1.1f)));
        }
    }

    // ---- stress: random settings every block, 8 seconds ----------------------------------------------------------
    {
        Settings s = gz::toSettings(kDef);
        Run r(s);
        uint32_t rng = 0x1234567u;
        auto nxt = [&]() { rng = rng * 1664525u + 1013904223u; return rng; };
        r.feed(sec(8.0f), [](int i) { return 0.3f * std::sin(2.0f * kPi * 130.0f * (float)i / FS); }, [&](int) {
            Settings t = s;
            t.pitch = (float)(nxt() % 128);
            t.size = (float)(nxt() % 128);
            t.grab = (float)(nxt() % 128);
            t.mix = (float)(nxt() % 128);
            t.edge = (float)(nxt() % 128);
            t.volume = 40.0f + (float)(nxt() % 70);
            t.agr = (nxt() & 1u) != 0;
            t.hold = (nxt() & 3u) == 0;
            t.rev = (nxt() & 1u) != 0;
            t.bend = (nxt() & 3u) == 0;
            t.bBitRot = (float)(nxt() % 128);
            t.bScatter = (float)(nxt() % 80);
            t.bLoopback = (float)(nxt() % 60);
            t.bChew = (int)(nxt() % 3);
            t.bGhost = (float)(nxt() % 40);
            t.bSag = (float)(nxt() % 40);
            t.bCrystal = (float)(nxt() % 40);
            return t;
        });
        CHECK(r.finite(), "stress produced a non-finite sample");
        CHECK(r.peak() < 4.0f, "stress peaked at %f", r.peak());
    }

    // ---- CPU on the PC (not the MPC's number) --------------------------------------------------------------------
    {
        Settings s = gz::toSettings(kDef);
        s.bend = true; s.bChew = 2; s.bGhost = 80; s.bBitRot = 40;
        Engine e;
        e.prepare(FS);
        e.set(s);
        e.reset();
        std::vector<float> a(B), b(B), oa(B), ob(B);
        const int blocks = (int)(FS * 5 / B);
        auto t0 = std::chrono::steady_clock::now();
        for (int i = 0; i < blocks; ++i)
        {
            for (int k = 0; k < B; ++k) a[k] = b[k] = 0.2f * std::sin(0.07f * (float)(i * B + k));
            e.process(a.data(), b.data(), oa.data(), ob.data(), B);
        }
        const double secSpent = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
        const double audio = (double)blocks * B / FS;
        std::printf("CPU: %.2f %% of one PC core (%.0f x real time), bends on\n", 100.0 * secSpent / audio, audio / secSpent);
    }

    if (fails) { std::printf("%d FAILED\n", fails); return 1; }
    std::printf("all checks passed\n");
    return 0;
}
