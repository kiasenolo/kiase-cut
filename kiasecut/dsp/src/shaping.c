/* De-esser 齒音消除, 瞬態塑形.
 *
 * Linked in stereo like the other dynamics: one gain for both sides, from the louder one. */
#include "kcdsp.h"

/* a one-pole step per sample reaching 63 % in ms */
static double pole(double ms, double sr) { return exp(-1.0 / (kc_clamp(ms, 0.01, 60000.0) * 0.001 * sr)); }

/* -- de-esser: threshold, most it turns down, frequency, Q, mode (whole / its band only), listen ---
 * The detector hears a band-pass at freq of the side-chain (or of the sound itself). Over the
 * threshold the gain g goes down as far as the level is over it (no further than red): in 寬頻
 * the whole sound, in 分頻 only the band the detector hears, y = x + (g - 1) BP(x): with BP's
 * 0 dB and no phase at its centre that is g there, and never more than 1 anywhere (the wider
 * the band (lower Q), the more of the highs). listen: what the detector hears, to tune freq by. */
typedef struct {
    kc_bqstate band, split;
    kc_coef cband;
    double det, gain_db;
    float hear[2 * KC_MAXBLOCK], own[2 * KC_MAXBLOCK];     /* the band of the side-chain, of the sound */
} ds_state;
static const char *const ds_params[] = {"thr", "red", "freq", "q", "mode", "listen"};
static const double ds_defaults[] = {-30, 12, 6000, 1.5, 1, 0};

static void ds_reset(kc_fx *f) {
    ds_state *s = f->state;
    memset(&s->band, 0, sizeof s->band);
    memset(&s->split, 0, sizeof s->split);
    s->det = s->gain_db = 0.0;
}

static void ds_process(kc_fx *f, const float *in, const float *side, float *out, int n, int64_t pos) {
    ds_state *s = f->state;
    double freq = kc_clamp(f->p[2], 1000.0, 20000.0);
    kc_coef band = kc_biquad(KC_BQ_BANDPASS, f->sr, freq, f->p[3], 0.0);
    double thr = f->p[0], red = kc_clamp(f->p[1], 0.0, 60.0);
    double keep = pole(10.0, f->sr), ka = pole(0.5, f->sr), kr = pole(60.0, f->sr);
    int split_mode = f->p[4] > 0.5, listen = f->p[5] > 0.5;
    double down = 0.0;
    (void)pos;
    if (f->fresh)
        s->cband = band;
    kc_biquad_run(&s->band, &s->cband, &band, side ? side : in, s->hear, n);
    /* (the same filter on the sound, when the detector hears something else) */
    kc_biquad_run(&s->split, &s->cband, &band, in, s->own, n);
    s->cband = band;
    for (int i = 0; i < n; i++) {
        double a = fabsf(s->hear[2 * i]), b = fabsf(s->hear[2 * i + 1]), v = a > b ? a : b;
        s->det = v > s->det * keep ? v : kc_flush(s->det * keep);
        double want = -kc_clamp(kc_lin_db(s->det) - thr, 0.0, red);
        s->gain_db = kc_flush(want + (s->gain_db - want) * (want < s->gain_db ? ka : kr));
        double g = kc_db_lin(s->gain_db);
        for (int c = 0; c < 2; c++) {
            double x = in[2 * i + c], y;
            if (listen)
                y = s->hear[2 * i + c];
            else if (split_mode)
                y = x + (g - 1.0) * s->own[2 * i + c];
            else
                y = x * g;
            out[2 * i + c] = (float)y;
        }
        if (-s->gain_db > down)
            down = -s->gain_db;
    }
    f->meters[0] = (float)down;
}

const kc_type kc_deesser_type = {"deesser", 6, ds_params, ds_defaults, sizeof(ds_state), 0, ds_reset, ds_process,
                                 0, 0, 0, 0};

/* -- transient shaper: attack, sustain (-100 ... 100 %), output gain --------------------------------
 * Three followers of the level (linked in stereo): a fast one, one as fast to let go but slow to
 * rise, one as fast to rise but slow to let go. Where the fast one is above the slow riser a
 * note is starting; where the slow one to let go is above the fast one it is dying away. Those
 * differences (dB, up to 24) times attack and sustain are the gain: it hangs on the shape of
 * the sound, not how loud it is, so it needs no threshold. */
typedef struct { double fast, rise, fall, gain_db, post; } ts_state;
static const char *const ts_params[] = {"attack", "sustain", "out"};
static const double ts_defaults[] = {0, 0, 0};

static void ts_reset(kc_fx *f) { memset(f->state, 0, sizeof(ts_state)); }

static inline double follow(double env, double v, double up, double down) {
    return kc_flush(v + (env - v) * (v > env ? up : down));
}

static inline double floor_db(double v) { return v > 3.16e-5 ? 20.0 * log10(v) : -90.0; }

static void ts_process(kc_fx *f, const float *in, const float *side, float *out, int n, int64_t pos) {
    ts_state *s = f->state;
    double atk = kc_clamp(f->p[0], -100, 100) / 100.0, sus = kc_clamp(f->p[1], -100, 100) / 100.0;
    double post = kc_db_lin(kc_clamp(f->p[2], -60, 60));
    double quick = pole(0.3, f->sr), mid = pole(30.0, f->sr), slow = pole(300.0, f->sr), smooth = pole(0.5, f->sr);
    double most = 0.0;
    (void)side; (void)pos;
    if (f->fresh)
        s->post = post;
    double dpost = (post - s->post) / n;
    for (int i = 0; i < n; i++) {
        double a = fabsf(in[2 * i]), b = fabsf(in[2 * i + 1]), v = a > b ? a : b;
        s->fast = follow(s->fast, v, quick, mid);
        s->rise = follow(s->rise, v, mid, mid);
        s->fall = follow(s->fall, v, quick, slow);
        double fast = floor_db(s->fast);
        double want = atk * kc_clamp(fast - floor_db(s->rise), 0.0, 24.0) +
                      sus * kc_clamp(floor_db(s->fall) - fast, 0.0, 24.0);
        s->gain_db = kc_flush(want + (s->gain_db - want) * smooth);
        s->post += dpost;
        double g = kc_db_lin(s->gain_db) * s->post;
        out[2 * i] = (float)(in[2 * i] * g);
        out[2 * i + 1] = (float)(in[2 * i + 1] * g);
        if (fabs(s->gain_db) > fabs(most))
            most = s->gain_db;
    }
    s->post = post;
    f->meters[0] = (float)most;
}

const kc_type kc_transient_type = {"transient", 3, ts_params, ts_defaults, sizeof(ts_state), 0, ts_reset, ts_process,
                                   0, 0, 0, 0};
