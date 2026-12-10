/* 增益, 高通, 低通, DC 偏移移除. */
#include "kcdsp.h"

/* -- gain -------------------------------------------------------------------------------------- */
typedef struct { double g; } gain_state;
static const char *const gain_params[] = {"gain"};
static const double gain_defaults[] = {0.0};

static void gain_process(kc_fx *f, const float *in, const float *side, float *out, int n, int64_t pos) {
    gain_state *s = f->state;
    double to = f->p[0] <= -60.0 ? 0.0 : kc_db_lin(f->p[0]);      /* the bottom of the scale is silence */
    if (f->fresh)
        s->g = to;
    double g = s->g, d = n > 0 ? (to - g) / n : 0.0;
    (void)side; (void)pos;
    for (int i = 0; i < n; i++) {
        g += d;
        out[2 * i] = (float)(in[2 * i] * g);
        out[2 * i + 1] = (float)(in[2 * i + 1] * g);
    }
    s->g = to;
}

static void gain_reset(kc_fx *f) { ((gain_state *)f->state)->g = 0.0; }

const kc_type kc_gain_type = {"gain", 1, gain_params, gain_defaults, sizeof(gain_state), 0, gain_reset, gain_process, 0, 0, 0};

/* -- high pass / low pass (12 dB / octave) ------------------------------------------------------ */
typedef struct { kc_bqstate bq; kc_coef c; } filt_state;
static const char *const filt_params[] = {"f", "q"};
static const double highpass_defaults[] = {80.0, 0.7071};
static const double lowpass_defaults[] = {12000.0, 0.7071};

static void filt_run(kc_fx *f, int kind, const float *in, float *out, int n) {
    filt_state *s = f->state;
    kc_coef to = kc_biquad(kind, f->sr, f->p[0], f->p[1], 0.0);
    if (f->fresh)
        s->c = to;
    kc_biquad_run(&s->bq, &s->c, &to, in, out, n);
    s->c = to;
}

static void highpass_process(kc_fx *f, const float *in, const float *side, float *out, int n, int64_t pos) {
    (void)side; (void)pos;
    filt_run(f, KC_BQ_LOWCUT, in, out, n);
}

static void lowpass_process(kc_fx *f, const float *in, const float *side, float *out, int n, int64_t pos) {
    (void)side; (void)pos;
    filt_run(f, KC_BQ_HIGHCUT, in, out, n);
}

static void filt_reset(kc_fx *f) { memset(f->state, 0, sizeof(filt_state)); }

/* ringing: the time a resonance takes to fall 90 dB */
static double filt_tail(const kc_fx *f) {
    return kc_clamp(3.3 * f->p[1] / kc_clamp(f->p[0], 10.0, 20000.0), 0.01, 2.0);
}

static double filt_response(const kc_fx *f, int kind, double hz) {
    kc_coef c = kc_biquad(kind, f->sr, f->p[0], f->p[1], 0.0);
    return kc_lin_db(kc_biquad_gain(&c, f->sr, hz));
}

static double highpass_response(const kc_fx *f, int part, double hz) {
    (void)part;
    return filt_response(f, KC_BQ_LOWCUT, hz);
}

static double lowpass_response(const kc_fx *f, int part, double hz) {
    (void)part;
    return filt_response(f, KC_BQ_HIGHCUT, hz);
}

const kc_type kc_highpass_type = {"highpass", 2, filt_params, highpass_defaults, sizeof(filt_state), 0, filt_reset,
                                  highpass_process, 0, filt_tail, 0, highpass_response};
const kc_type kc_lowpass_type = {"lowpass", 2, filt_params, lowpass_defaults, sizeof(filt_state), 0, filt_reset,
                                 lowpass_process, 0, filt_tail, 0, lowpass_response};

/* -- DC offset removal: a one-pole high pass, y = x - x1 + R * y1 ------------------------------- */
typedef struct { double x1[2], y1[2], r; } dc_state;
static const char *const dc_params[] = {"f"};
static const double dc_defaults[] = {5.0};

static double dc_r(const kc_fx *f) { return exp(-2.0 * KC_PI * kc_clamp(f->p[0], 0.5, 200.0) / f->sr); }

static void dc_process(kc_fx *f, const float *in, const float *side, float *out, int n, int64_t pos) {
    dc_state *s = f->state;
    double to = dc_r(f);
    (void)side; (void)pos;
    if (f->fresh)
        s->r = to;
    double r = s->r, d = n > 0 ? (to - r) / n : 0.0;
    for (int i = 0; i < n; i++) {
        r += d;
        for (int c = 0; c < 2; c++) {
            double x = in[2 * i + c], y = x - s->x1[c] + r * s->y1[c];
            s->x1[c] = x;
            s->y1[c] = y;
            out[2 * i + c] = (float)y;
        }
    }
    for (int c = 0; c < 2; c++)
        s->y1[c] = kc_flush(s->y1[c]);
    s->r = to;
}

static void dc_reset(kc_fx *f) { memset(f->state, 0, sizeof(dc_state)); }

/* what is left of an offset that stops falls 60 dB */
static double dc_tail(const kc_fx *f) { return 6.9 / (2.0 * KC_PI * kc_clamp(f->p[0], 0.5, 200.0)); }

static double dc_response(const kc_fx *f, int part, double hz) {
    double r = dc_r(f), w = 2.0 * KC_PI * hz / f->sr;
    (void)part;
    /* |1 - e^-jw| / |1 - r e^-jw| */
    double num = 2.0 - 2.0 * cos(w), den = 1.0 + r * r - 2.0 * r * cos(w);
    return kc_lin_db(sqrt(num / (den + 1e-30)));
}

const kc_type kc_dcblock_type = {"dcblock", 1, dc_params, dc_defaults, sizeof(dc_state), 0, dc_reset, dc_process, 0,
                                 dc_tail, 0, dc_response};
