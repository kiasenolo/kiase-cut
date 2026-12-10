/* 音高變換. */
#include "kcdsp.h"

/* -- pitch shift: semitones, cents, mix ------------------------------------------------------------
 * Two taps read a delay line, their delays sliding through a window of PS_WIN_S as the pitch
 * asks (shorter and shorter to go up, longer to go down); when one jumps back across the window
 * it is silent, the two crossfading by Hann (sin² and cos², adding up to 1). Where the taps are
 * is taken from pos at a start, so (the pitch held) a render does not depend on where it began. At no shift one tap sits in
 * the middle of the window with all the weight: the sound half a window late, which is the
 * latency; the dry sound of the mix is taken as late. */
#define PS_WIN_S 0.05
typedef struct {
    float *buf[2];
    int len, win;                   /* the line (a power of two), the window (samples) */
    int64_t w;
    double phase, step, mix;        /* the first tap's place in the window (0 - 1), its step a sample */
} ps_state;
static const char *const ps_params[] = {"semi", "cents", "mix"};
static const double ps_defaults[] = {0, 0, 100};

static int ps_init(kc_fx *f) {
    ps_state *s = f->state;
    s->win = (int)floor(PS_WIN_S * f->sr + 0.5);
    s->len = 1;
    while (s->len < s->win + 4)
        s->len <<= 1;
    for (int c = 0; c < 2; c++)
        if (!(s->buf[c] = calloc(s->len, sizeof(float))))
            return 0;
    return 1;
}

static void ps_destroy(kc_fx *f) {
    ps_state *s = f->state;
    free(s->buf[0]);
    free(s->buf[1]);
}

static void ps_reset(kc_fx *f) {
    ps_state *s = f->state;
    for (int c = 0; c < 2; c++)
        if (s->buf[c])
            memset(s->buf[c], 0, s->len * sizeof(float));
    s->w = s->len;
}

/* how far the first tap moves a sample, as a share of the window */
static double ps_step(const kc_fx *f, const ps_state *s) {
    double ratio = pow(2.0, kc_clamp(f->p[0], -24, 24) / 12.0 + kc_clamp(f->p[1], -100, 100) / 1200.0);
    return (1.0 - ratio) / s->win;
}

/* the line `back` samples ago, between samples by 4-point Hermite (a straight line would dull the highs) */
static inline double tap(const ps_state *s, int c, double back) {
    double at = (double)s->w - back;
    int64_t i = (int64_t)floor(at);
    double t = at - (double)i;
    int mask = s->len - 1;
    const float *b = s->buf[c];
    double y0 = b[(i - 1) & mask], y1 = b[i & mask], y2 = b[(i + 1) & mask], y3 = b[(i + 2) & mask];
    double c1 = 0.5 * (y2 - y0), c2 = y0 - 2.5 * y1 + 2.0 * y2 - 0.5 * y3, c3 = 0.5 * (y3 - y0) + 1.5 * (y1 - y2);
    return ((c3 * t + c2) * t + c1) * t + y1;
}

static void ps_process(kc_fx *f, const float *in, const float *side, float *out, int n, int64_t pos) {
    ps_state *s = f->state;
    double step = ps_step(f, s), mix = kc_clamp(f->p[2], 0, 100) / 100.0, half = s->win / 2;
    (void)side;
    if (f->fresh) {                 /* (a pitch that changes goes on from where the taps are: no click) */
        double x = (double)pos * step + half / s->win;
        s->phase = x - floor(x);
        s->mix = mix;
    }
    s->step = step;
    double dmix = (mix - s->mix) / n;
    for (int i = 0; i < n; i++) {
        int mask = s->len - 1;
        s->buf[0][s->w & mask] = in[2 * i];
        s->buf[1][s->w & mask] = in[2 * i + 1];
        double p1 = s->phase, p2 = p1 + 0.5 - (p1 >= 0.5 ? 1.0 : 0.0);
        double g1 = sin(KC_PI * p1), g2 = sin(KC_PI * p2);
        g1 *= g1;
        g2 *= g2;
        s->mix += dmix;
        for (int c = 0; c < 2; c++) {
            double wet = g1 * tap(s, c, p1 * s->win) + g2 * tap(s, c, p2 * s->win);
            double dry = tap(s, c, half);
            out[2 * i + c] = (float)(dry + (wet - dry) * s->mix);
        }
        s->phase += s->step;
        s->phase -= floor(s->phase);
        s->w++;
    }
    s->mix = mix;
}

static int ps_latency(const kc_fx *f) { return (int)floor(PS_WIN_S * f->sr + 0.5) / 2; }

static double ps_tail(const kc_fx *f) {
    (void)f;
    return PS_WIN_S;
}

const kc_type kc_pitch_type = {"pitch", 3, ps_params, ps_defaults, sizeof(ps_state), ps_init, ps_reset, ps_process,
                               ps_latency, ps_tail, ps_destroy, 0};
