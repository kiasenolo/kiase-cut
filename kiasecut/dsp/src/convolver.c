/* 捲積混響: a room (or anything) recorded as its impulse response, laid over the sound.
 *
 * Uniform partitioned convolution: the impulse response (kc_load: stereo, at most CV_MAX_S) is
 * cut into pieces of CV_B samples, each kept as a spectrum (FFT of 2 CV_B). Every CV_B samples of
 * sound (on a grid of the timeline) become a spectrum too, kept in a line of as many; the output's
 * next CV_B samples are the inverse FFT of the sum of each piece times the sound's spectrum that many
 * blocks back (overlap-save). Left and right are worked out as one complex FFT (L the real part, R
 * the imaginary) and taken apart, each with its own side of the impulse. So the output is CV_B
 * samples late, whatever the impulse's length; the dry sound is taken as late.
 * The impulse is scaled so that its energy (the louder side's) is 1: noise comes out as loud as it
 * went in. Before the convolution a pre-delay, after it a high and a low pass on the wet sound. */
#include "kcdsp.h"

#define CV_B 512
#define CV_N (2 * CV_B)
#define CV_BINS (CV_B + 1)
#define CV_MAX_S 10.0
#define CV_PRE 32768                        /* the pre-delay's line (0.68 s at 48 kHz) */

typedef struct {
    kc_fft fft;
    int parts;                              /* pieces of the impulse (0: none loaded) */
    float *h;                               /* parts x 2 sides x (re, im) x CV_BINS */
    float *x;                               /* the line of the sound's spectra, as many */
    int newest;                             /* where in it the newest is */
    double seconds;                         /* the impulse's length */
    float prev[2][CV_B], cur[2][CV_B];      /* the sound into the convolution: the last block, this one */
    float wet[2][CV_B];                     /* the output of the last block, given out over this one */
    float dry[2][CV_B];                     /* the dry sound, CV_B late */
    float *pre[2];
    int fill;
    int64_t t;
    double pre_s, wetg, dryg;
    kc_bqstate hp, lp;
    kc_coef chp, clp;
    double re[CV_N], im[CV_N];
    double y[4][CV_BINS];                   /* the sums: L's real and imaginary parts, R's */
    float tmp[2 * KC_MAXBLOCK];
} cv_state;
static const char *const cv_params[] = {"ir", "wet", "dry", "pre", "hp", "lp"};
static const double cv_defaults[] = {0, 30, 100, 0, 20, 20000};

static int cv_init(kc_fx *f) {
    cv_state *s = f->state;
    for (int c = 0; c < 2; c++)
        if (!(s->pre[c] = calloc(CV_PRE, sizeof(float))))
            return 0;
    return kc_fft_init(&s->fft, CV_N);
}

static void cv_destroy(kc_fx *f) {
    cv_state *s = f->state;
    kc_fft_free(&s->fft);
    free(s->h);
    free(s->x);
    free(s->pre[0]);
    free(s->pre[1]);
}

static void cv_reset(kc_fx *f) {
    cv_state *s = f->state;
    if (s->x)
        memset(s->x, 0, (size_t)s->parts * 4 * CV_BINS * sizeof(float));
    memset(s->prev, 0, sizeof s->prev);
    memset(s->cur, 0, sizeof s->cur);
    memset(s->wet, 0, sizeof s->wet);
    memset(s->dry, 0, sizeof s->dry);
    for (int c = 0; c < 2; c++)
        if (s->pre[c])
            memset(s->pre[c], 0, CV_PRE * sizeof(float));
    memset(&s->hp, 0, sizeof s->hp);
    memset(&s->lp, 0, sizeof s->lp);
    s->newest = 0;
    s->t = INT64_MIN;
}

/* the FFT of re + i im (2 CV_B) taken apart into its two real signals' spectra (bins 0 .. CV_B) */
static void apart(const double *re, const double *im, float *lr, float *li, float *rr, float *ri) {
    for (int k = 0; k < CV_BINS; k++) {
        int m = (CV_N - k) & (CV_N - 1);
        lr[k] = (float)(0.5 * (re[k] + re[m]));
        li[k] = (float)(0.5 * (im[k] - im[m]));
        rr[k] = (float)(0.5 * (im[k] + im[m]));
        ri[k] = (float)(-0.5 * (re[k] - re[m]));
    }
}

static int cv_load(kc_fx *f, const float *data, int frames) {
    cv_state *s = f->state;
    int most = (int)(CV_MAX_S * f->sr);
    if (frames > most)
        frames = most;
    int parts = (frames + CV_B - 1) / CV_B;
    float *h = parts ? calloc((size_t)parts * 4 * CV_BINS, sizeof(float)) : 0;
    float *x = parts ? calloc((size_t)parts * 4 * CV_BINS, sizeof(float)) : 0;
    if (parts && (!h || !x)) {
        free(h);
        free(x);
        return 0;
    }
    double energy[2] = {0, 0};
    for (int i = 0; i < frames; i++)
        for (int c = 0; c < 2; c++) {
            double v = isfinite(data[2 * i + c]) ? data[2 * i + c] : 0.0;
            energy[c] += v * v;
        }
    double loud = energy[0] > energy[1] ? energy[0] : energy[1];
    double scale = loud > 1e-20 ? 1.0 / sqrt(loud) : 0.0;
    for (int p = 0; p < parts; p++) {
        for (int i = 0; i < CV_N; i++) {
            int at = p * CV_B + i;
            int in = i < CV_B && at < frames;
            double l = in ? data[2 * at] : 0.0, r = in ? data[2 * at + 1] : 0.0;
            s->re[i] = isfinite(l) ? l * scale : 0.0;
            s->im[i] = isfinite(r) ? r * scale : 0.0;
        }
        kc_fft_run(&s->fft, s->re, s->im, 0);
        float *one = h + (size_t)p * 4 * CV_BINS;
        apart(s->re, s->im, one, one + CV_BINS, one + 2 * CV_BINS, one + 3 * CV_BINS);
    }
    free(s->h);
    free(s->x);
    s->h = h;
    s->x = x;
    s->parts = parts;
    s->seconds = (double)frames / f->sr;
    cv_reset(f);
    return 1;
}

/* the block in s->cur (its CV_B samples after s->prev's) through the impulse, into s->wet */
static void cv_block(cv_state *s) {
    for (int i = 0; i < CV_B; i++) {
        s->re[i] = s->prev[0][i];
        s->im[i] = s->prev[1][i];
        s->re[CV_B + i] = s->cur[0][i];
        s->im[CV_B + i] = s->cur[1][i];
    }
    memcpy(s->prev, s->cur, sizeof s->cur);
    if (!s->parts) {
        memset(s->wet, 0, sizeof s->wet);
        return;
    }
    kc_fft_run(&s->fft, s->re, s->im, 0);
    s->newest = (s->newest + 1) % s->parts;
    float *now = s->x + (size_t)s->newest * 4 * CV_BINS;
    apart(s->re, s->im, now, now + CV_BINS, now + 2 * CV_BINS, now + 3 * CV_BINS);
    double *yl_r = s->y[0], *yl_i = s->y[1], *yr_r = s->y[2], *yr_i = s->y[3];
    memset(s->y, 0, sizeof s->y);
    for (int p = 0; p < s->parts; p++) {
        const float *hp = s->h + (size_t)p * 4 * CV_BINS;
        const float *xp = s->x + (size_t)((s->newest - p + s->parts) % s->parts) * 4 * CV_BINS;
        const float *hlr = hp, *hli = hp + CV_BINS, *hrr = hp + 2 * CV_BINS, *hri = hp + 3 * CV_BINS;
        const float *xlr = xp, *xli = xp + CV_BINS, *xrr = xp + 2 * CV_BINS, *xri = xp + 3 * CV_BINS;
        for (int k = 0; k < CV_BINS; k++) {
            yl_r[k] += xlr[k] * hlr[k] - xli[k] * hli[k];
            yl_i[k] += xlr[k] * hli[k] + xli[k] * hlr[k];
            yr_r[k] += xrr[k] * hrr[k] - xri[k] * hri[k];
            yr_i[k] += xrr[k] * hri[k] + xri[k] * hrr[k];
        }
    }
    /* back as one complex spectrum: L + i R (both real), for one inverse FFT */
    for (int k = 0; k < CV_N; k++) {
        double lr, li, rr, ri;
        if (k <= CV_B) {
            lr = yl_r[k]; li = yl_i[k]; rr = yr_r[k]; ri = yr_i[k];
        } else {
            int m = CV_N - k;
            lr = yl_r[m]; li = -yl_i[m]; rr = yr_r[m]; ri = -yr_i[m];
        }
        s->re[k] = lr - ri;
        s->im[k] = li + rr;
    }
    kc_fft_run(&s->fft, s->re, s->im, 1);
    for (int i = 0; i < CV_B; i++) {                /* (overlap-save: the second half is the block's) */
        s->wet[0][i] = (float)s->re[CV_B + i];
        s->wet[1][i] = (float)s->im[CV_B + i];
    }
}

static void cv_process(kc_fx *f, const float *in, const float *side, float *out, int n, int64_t pos) {
    cv_state *s = f->state;
    double pre = kc_clamp(f->p[3], 0, 500) * 0.001 * f->sr;
    double wetg = kc_clamp(f->p[1], 0, 100) / 100.0, dryg = kc_clamp(f->p[2], 0, 100) / 100.0;
    kc_coef hp = kc_biquad(KC_BQ_LOWCUT, f->sr, kc_clamp(f->p[4], 10, 20000), 0.7071, 0.0);
    kc_coef lp = f->p[5] >= 19999.0 ? kc_biquad(KC_BQ_OFF, f->sr, 1000, 1, 0)
                                    : kc_biquad(KC_BQ_HIGHCUT, f->sr, kc_clamp(f->p[5], 200, 20000), 0.7071, 0.0);
    if (f->p[4] <= 20.0)
        hp = kc_biquad(KC_BQ_OFF, f->sr, 1000, 1, 0);
    pre = kc_clamp(pre, 0, CV_PRE - 4);
    (void)side;
    if (s->t != pos) {                              /* (a start, or a jump: the blocks go by pos) */
        s->t = pos;
        s->fill = (int)(pos & (CV_B - 1));
    }
    if (f->fresh) {
        s->pre_s = pre;
        s->wetg = wetg;
        s->dryg = dryg;
        s->chp = hp;
        s->clp = lp;
    }
    double glide = 1.0 - exp(-1.0 / (0.05 * f->sr));
    for (int i = 0; i < n; i++) {
        int w = (int)(s->t & (CV_PRE - 1));
        s->pre_s += (pre - s->pre_s) * glide;
        if (fabs(pre - s->pre_s) < 1e-3)
            s->pre_s = pre;
        for (int c = 0; c < 2; c++) {
            float x = isfinite(in[2 * i + c]) ? in[2 * i + c] : 0.0f;
            s->pre[c][w] = x;
            double at = (double)s->t - s->pre_s;
            int64_t j = (int64_t)floor(at);
            double frac = at - (double)j;
            double v = s->pre[c][j & (CV_PRE - 1)] * (1 - frac) + s->pre[c][(j + 1) & (CV_PRE - 1)] * frac;
            s->cur[c][s->fill] = (float)v;
            s->tmp[2 * i + c] = s->wet[c][s->fill];
            float d = s->dry[c][s->fill];
            s->dry[c][s->fill] = x;
            out[2 * i + c] = d;                     /* (the dry sound for now: the wet is added below) */
        }
        s->t++;
        if (++s->fill == CV_B) {
            s->fill = 0;
            cv_block(s);
        }
    }
    kc_biquad_run(&s->hp, &s->chp, &hp, s->tmp, s->tmp, n);
    kc_biquad_run(&s->lp, &s->clp, &lp, s->tmp, s->tmp, n);
    s->chp = hp;
    s->clp = lp;
    double dw = (wetg - s->wetg) / n, dd = (dryg - s->dryg) / n;
    for (int i = 0; i < n; i++) {
        s->wetg += dw;
        s->dryg += dd;
        for (int c = 0; c < 2; c++)
            out[2 * i + c] = (float)(out[2 * i + c] * s->dryg + s->tmp[2 * i + c] * s->wetg);
    }
    s->wetg = wetg;
    s->dryg = dryg;
}

static int cv_latency(const kc_fx *f) {
    (void)f;
    return CV_B;
}

static double cv_tail(const kc_fx *f) {
    const cv_state *s = f->state;
    return s->seconds + kc_clamp(f->p[3], 0, 500) * 0.001 + (double)CV_B / f->sr;
}

const kc_type kc_convolver_type = {"convolver", 6, cv_params, cv_defaults, sizeof(cv_state), cv_init, cv_reset,
                                   cv_process, cv_latency, cv_tail, cv_destroy, 0, cv_load};
