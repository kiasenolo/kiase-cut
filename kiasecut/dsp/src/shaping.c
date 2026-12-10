/* De-esser 齒音消除, 瞬態塑形, 動態 EQ, 多頻段壓縮.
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

/* -- dynamic EQ (one band): frequency, Q, threshold, ratio, range, attack, release ----------------
 * A bell whose gain moves with the level the detector hears (a band-pass at the same frequency,
 * of the side-chain or of the sound): over the threshold as a compressor of that ratio would
 * turn it down, but no further than range, down (range < 0) or up (range > 0). The bell is
 * worked out again every DEQ_STEP samples (of the timeline) and slid to across them. Its response: the bell at
 * its range (the most it can do); meters: [0] the gain it was at (dB), [1] the loudest the
 * detector heard. */
#define DEQ_STEP 32
typedef struct {
    kc_bqstate band, eq;
    kc_coef cband, ceq;
    double det, gain_db;
    float hear[2 * KC_MAXBLOCK];
} deq_state;
static const char *const deq_params[] = {"freq", "q", "thr", "ratio", "range", "at", "rt"};
static const double deq_defaults[] = {1000, 1, -24, 3, -6, 5, 100};

static void deq_reset(kc_fx *f) {
    deq_state *s = f->state;
    memset(&s->band, 0, sizeof s->band);
    memset(&s->eq, 0, sizeof s->eq);
    s->det = s->gain_db = 0.0;
}

static void deq_process(kc_fx *f, const float *in, const float *side, float *out, int n, int64_t pos) {
    deq_state *s = f->state;
    double freq = f->p[0], q = f->p[1], thr = f->p[2], slope = 1.0 - 1.0 / kc_clamp(f->p[3], 1.0, 100.0);
    double range = kc_clamp(f->p[4], -48.0, 48.0), most = fabs(range), sign = range < 0 ? -1.0 : 1.0;
    double ka = pole(f->p[5], f->sr), kr = pole(f->p[6], f->sr), keep = pole(8.0, f->sr), loud = 0.0;
    kc_coef band = kc_biquad(KC_BQ_BANDPASS, f->sr, freq, q, 0.0);
    if (f->fresh) {
        s->cband = band;
        s->ceq = kc_biquad(KC_BQ_BELL, f->sr, freq, q, s->gain_db);
    }
    kc_biquad_run(&s->band, &s->cband, &band, side ? side : in, s->hear, n);
    s->cband = band;
    /* (steps on a grid of the timeline: blocks of another size come out nearly the same) */
    for (int i0 = 0, m; i0 < n; i0 += m) {
        m = DEQ_STEP - (int)((pos + i0) % DEQ_STEP);
        if (m > n - i0)
            m = n - i0;
        for (int i = i0; i < i0 + m; i++) {
            double a = fabsf(s->hear[2 * i]), b = fabsf(s->hear[2 * i + 1]), v = a > b ? a : b;
            s->det = v > s->det * keep ? v : kc_flush(s->det * keep);
            double over = kc_lin_db(s->det) - thr;
            double want = sign * (over > 0.0 ? (over * slope < most ? over * slope : most) : 0.0);
            s->gain_db = kc_flush(want + (s->gain_db - want) * (fabs(want) > fabs(s->gain_db) ? ka : kr));
            if (s->det > loud)
                loud = s->det;
        }
        kc_coef to = kc_biquad(KC_BQ_BELL, f->sr, freq, q, s->gain_db);
        kc_biquad_run(&s->eq, &s->ceq, &to, in + 2 * i0, out + 2 * i0, m);
        s->ceq = to;
    }
    f->meters[0] = (float)s->gain_db;
    f->meters[1] = (float)loud;
}

static double deq_response(const kc_fx *f, int part, double hz) {
    kc_coef c = kc_biquad(KC_BQ_BELL, f->sr, f->p[0], f->p[1], kc_clamp(f->p[4], -48.0, 48.0));
    (void)part;
    return kc_lin_db(kc_biquad_gain(&c, f->sr, hz));
}

const kc_type kc_dyneq_type = {"dyneq", 7, deq_params, deq_defaults, sizeof(deq_state), 0, deq_reset, deq_process,
                               0, 0, 0, deq_response};

/* -- multiband compressor: two crossover points, then of each of three bands threshold, ratio,
 * make up gain, solo, bypass; attack and release for all ---------------------------------------
 * Each band is compressed on its own (linked in stereo, a 6 dB knee) and the three are added up
 * again. A band soloed: only the soloed ones are heard; bypassed: let through as it is. With
 * every band bypassed what comes out is the sound in level at every frequency (the crossover is
 * an all-pass, see crossover.c). meters [0..2]: the most each band was turned down (dB). */
#define MB_BANDS 3
#define MB_KNEE 6.0
typedef struct {
    kc_xover xo;
    double det[MB_BANDS], gain_db[MB_BANDS], mk[MB_BANDS], w[MB_BANDS];
    float band[MB_BANDS][2 * KC_MAXBLOCK];
} mb_state;
static const char *const mb_params[] = {"x1", "x2", "thr1", "ratio1", "gain1", "solo1", "byp1",
                                        "thr2", "ratio2", "gain2", "solo2", "byp2",
                                        "thr3", "ratio3", "gain3", "solo3", "byp3", "at", "rt"};
static const double mb_defaults[] = {200, 3000, -20, 3, 0, 0, 0, -20, 3, 0, 0, 0, -20, 3, 0, 0, 0, 10, 120};

static void mb_reset(kc_fx *f) {
    mb_state *s = f->state;
    kc_xover_reset(&s->xo);
    for (int b = 0; b < MB_BANDS; b++)
        s->det[b] = s->gain_db[b] = 0.0;
}

static double mb_curve(double over, double ratio) {
    double slope = 1.0 / kc_clamp(ratio, 1.0, 100.0) - 1.0;
    if (fabs(over) < MB_KNEE / 2)
        return slope * (over + MB_KNEE / 2) * (over + MB_KNEE / 2) / (2 * MB_KNEE);
    return over > 0.0 ? slope * over : 0.0;
}

static void mb_process(kc_fx *f, const float *in, const float *side, float *out, int n, int64_t pos) {
    mb_state *s = f->state;
    double ka = pole(f->p[17], f->sr), kr = pole(f->p[18], f->sr), keep = pole(8.0, f->sr);
    int solo = 0;
    (void)side; (void)pos;
    for (int b = 0; b < MB_BANDS; b++)
        solo |= f->p[5 + 5 * b] > 0.5;
    kc_xover_run(&s->xo, f->sr, f->p[0], f->p[1], f->fresh, in, s->band[0], s->band[1], s->band[2], n);
    for (int i = 0; i < 2 * n; i++)
        out[i] = 0.0f;
    for (int b = 0; b < MB_BANDS; b++) {
        const double *p = f->p + 2 + 5 * b;           /* thr, ratio, gain, solo, bypass */
        int bypass = p[4] > 0.5;
        double mk = bypass ? 1.0 : kc_db_lin(kc_clamp(p[2], -60.0, 60.0));
        double w = solo && p[3] <= 0.5 ? 0.0 : 1.0;
        if (f->fresh) {
            s->mk[b] = mk;
            s->w[b] = w;
        }
        double dmk = (mk - s->mk[b]) / n, dw = (w - s->w[b]) / n, down = 0.0;
        const float *x = s->band[b];
        for (int i = 0; i < n; i++) {
            double l = fabsf(x[2 * i]), r = fabsf(x[2 * i + 1]), v = l > r ? l : r;
            s->det[b] = v > s->det[b] * keep ? v : kc_flush(s->det[b] * keep);
            double want = bypass ? 0.0 : mb_curve(kc_lin_db(s->det[b]) - p[0], p[1]);
            s->gain_db[b] = kc_flush(want + (s->gain_db[b] - want) * (want < s->gain_db[b] ? ka : kr));
            s->mk[b] += dmk;
            s->w[b] += dw;
            double g = kc_db_lin(s->gain_db[b]) * s->mk[b] * s->w[b];
            out[2 * i] += (float)(x[2 * i] * g);
            out[2 * i + 1] += (float)(x[2 * i + 1] * g);
            if (-s->gain_db[b] > down)
                down = -s->gain_db[b];
        }
        s->mk[b] = mk;
        s->w[b] = w;
        f->meters[b] = (float)down;
    }
}

const kc_type kc_multiband_type = {"multiband", 19, mb_params, mb_defaults, sizeof(mb_state), 0, mb_reset, mb_process,
                                   0, 0, 0, 0};
