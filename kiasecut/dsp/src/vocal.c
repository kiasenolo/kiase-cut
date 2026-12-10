/* 音高變換, 降噪. */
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

/* -- denoise: how far it turns the noise down (dB), sensitivity, smoothing (%) -----------------------
 * Short-time spectra (DN_N samples, Hann, a new one every DN_HOP: 75 % overlap) on a grid of the
 * timeline. The noise floor is found by itself (minimum statistics): each bin's power, smoothed,
 * has its lowest of the last ~1.5 s taken as the noise there (times a bias, the minimum of a
 * noisy power being under its mean). A bin then keeps 1 - over x noise / power of itself
 * (spectral subtraction; sensitivity: over 1 - 4), no less than the floor `amount` sets; the gains
 * are smoothed over neighbouring bins and over time so that what is left of the noise does not
 * twinkle ("musical noise"). Left and right are worked out together (one gain for both: the
 * picture of the sound stays), as one complex FFT: L the real part, R the imaginary. The output
 * is DN_N samples late. */
#define DN_N 2048
#define DN_HOP 512
#define DN_BINS (DN_N / 2 + 1)
#define DN_SUB 8                    /* the minimum's window: DN_SUB pieces of DN_SUBLEN frames */
#define DN_SUBLEN 18
#define DN_BIAS 1.8
typedef struct {
    kc_fft fft;
    float in[2][DN_N];              /* the last DN_N samples (a ring) */
    float out[2][2 * DN_N];         /* overlap-added output (a ring, by absolute sample) */
    double re[DN_N], im[DN_N], win[DN_N];
    double power[DN_BINS], least[DN_BINS], mins[DN_SUB][DN_BINS], noise[DN_BINS], gain[DN_BINS], g[DN_BINS];
    int have;
    int64_t t;                      /* the absolute sample about to come in */
} dn_state;
static const char *const dn_params[] = {"amount", "sens", "smooth"};
static const double dn_defaults[] = {15, 50, 50};

static int dn_init(kc_fx *f) {
    dn_state *s = f->state;
    for (int i = 0; i < DN_N; i++)
        s->win[i] = 0.5 - 0.5 * cos(2.0 * KC_PI * i / DN_N);
    return kc_fft_init(&s->fft, DN_N);
}

static void dn_destroy(kc_fx *f) { kc_fft_free(&((dn_state *)f->state)->fft); }

static void dn_reset(kc_fx *f) {
    dn_state *s = f->state;
    memset(s->in, 0, sizeof s->in);
    memset(s->out, 0, sizeof s->out);
    for (int k = 0; k < DN_BINS; k++) {
        s->power[k] = s->noise[k] = 0.0;
        s->gain[k] = 1.0;
        s->least[k] = HUGE_VAL;
        for (int u = 0; u < DN_SUB; u++)
            s->mins[u][k] = HUGE_VAL;
    }
    s->have = 0;
    s->t = INT64_MIN;
}

/* the frame that ends with sample s->t - 1 */
static void dn_frame(kc_fx *f) {
    dn_state *s = f->state;
    double floor_ = kc_db_lin(-kc_clamp(f->p[0], 0.0, 60.0));
    double over = 1.0 + 3.0 * kc_clamp(f->p[1], 0.0, 100.0) / 100.0;
    double keep = 0.9 * kc_clamp(f->p[2], 0.0, 100.0) / 100.0;
    int at = (int)(s->t & (DN_N - 1));             /* the oldest sample of the ring */
    for (int i = 0; i < DN_N; i++) {
        int j = (at + i) & (DN_N - 1);
        s->re[i] = s->in[0][j] * s->win[i];
        s->im[i] = s->in[1][j] * s->win[i];
    }
    kc_fft_run(&s->fft, s->re, s->im, 0);
    /* the power of both sides at each bin, followed; its least over the window, the noise */
    for (int k = 0; k < DN_BINS; k++) {
        int m = (DN_N - k) & (DN_N - 1);
        double pk = 0.5 * (s->re[k] * s->re[k] + s->im[k] * s->im[k] + s->re[m] * s->re[m] + s->im[m] * s->im[m]);
        if (!isfinite(pk))
            pk = 0.0;
        s->power[k] = s->have ? 0.85 * s->power[k] + 0.15 * pk : pk;
        if (s->power[k] < s->least[k])
            s->least[k] = s->power[k];
        double low = s->least[k];
        for (int u = 0; u < DN_SUB; u++)
            if (s->mins[u][k] < low)
                low = s->mins[u][k];
        s->noise[k] = DN_BIAS * low;
        double want = s->power[k] > 1e-30 ? 1.0 - over * s->noise[k] / s->power[k] : 0.0;
        s->g[k] = want > floor_ ? want : floor_;
    }
    s->have = 1;
    int64_t frame = s->t / DN_HOP;                  /* (the pieces of the window on a grid of the timeline too) */
    if (frame % DN_SUBLEN == 0) {                   /* a piece of the minimum's window is over */
        int sub = (int)((frame / DN_SUBLEN) % DN_SUB);
        memcpy(s->mins[sub], s->least, sizeof s->least);
        for (int k = 0; k < DN_BINS; k++)
            s->least[k] = HUGE_VAL;
    }
    /* smoothed across neighbours, then over time (faster down than up: a note's start is not dulled) */
    for (int k = 0; k < DN_BINS; k++) {
        double a = s->g[k > 0 ? k - 1 : k], b = s->g[k], c = s->g[k < DN_BINS - 1 ? k + 1 : k];
        double g = 0.25 * a + 0.5 * b + 0.25 * c;
        s->gain[k] = g > s->gain[k] ? g : keep * s->gain[k] + (1.0 - keep) * g;
    }
    for (int k = 0; k < DN_N; k++) {
        double g = s->gain[k < DN_BINS ? k : DN_N - k];
        s->re[k] *= g;
        s->im[k] *= g;
    }
    kc_fft_run(&s->fft, s->re, s->im, 1);
    /* overlap-added through the window again: Hann² at 75 % adds up to 1.5 */
    int64_t first = s->t - DN_N;
    for (int i = 0; i < DN_N; i++) {
        int j = (int)((first + i) & (2 * DN_N - 1));
        s->out[0][j] += (float)(s->re[i] * s->win[i] / 1.5);
        s->out[1][j] += (float)(s->im[i] * s->win[i] / 1.5);
    }
}

static void dn_process(kc_fx *f, const float *in, const float *side, float *out, int n, int64_t pos) {
    dn_state *s = f->state;
    (void)side;
    if (s->t != pos)                                /* (a start, or a jump: the grid goes by pos) */
        s->t = pos;
    for (int i = 0; i < n; i++) {
        int j = (int)(s->t & (DN_N - 1));
        for (int c = 0; c < 2; c++) {
            float x = in[2 * i + c];
            s->in[c][j] = isfinite(x) ? x : 0.0f;
        }
        s->t++;
        if ((s->t & (DN_HOP - 1)) == 0)
            dn_frame(f);
        int k = (int)((s->t - 1 - DN_N) & (2 * DN_N - 1));     /* DN_N samples ago: every frame of it is in */
        for (int c = 0; c < 2; c++) {
            out[2 * i + c] = s->out[c][k];
            s->out[c][k] = 0.0f;
        }
    }
}

static int dn_latency(const kc_fx *f) {
    (void)f;
    return DN_N;
}

static double dn_tail(const kc_fx *f) { return (double)DN_N / f->sr; }

const kc_type kc_denoise_type = {"denoise", 3, dn_params, dn_defaults, sizeof(dn_state), dn_init, dn_reset, dn_process,
                                 dn_latency, dn_tail, dn_destroy, 0};
