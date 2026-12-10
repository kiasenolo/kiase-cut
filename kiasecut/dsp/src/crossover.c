/* A three way Linkwitz-Riley crossover (24 dB / octave), for the multiband compressor (and the
 * 分頻 node). Each cut is two second order Butterworths in a row (LR4): the low and high parts of
 * one are in phase and add up to an all-pass. The low band goes through the all-pass of the
 * second cut too, so the three of them add up to all-pass x all-pass: the sound as it was in
 * level at every frequency, only its phase turned. */
#include "kcdsp.h"

enum { LP1, HP1, LP2, HP2, AP2 };

void kc_xover_reset(kc_xover *x) { memset(x, 0, sizeof *x); }

void kc_xover_run(kc_xover *x, double sr, double f1, double f2, int fresh, const float *in, float *low, float *mid,
                  float *high, int n) {
    double top = sr * 0.45, q = kc_butter_q(0, 1);
    f1 = kc_clamp(f1, 10.0, top);
    f2 = kc_clamp(f2, f1, top);
    kc_coef to[5] = {kc_biquad(KC_BQ_HIGHCUT, sr, f1, q, 0.0), kc_biquad(KC_BQ_LOWCUT, sr, f1, q, 0.0),
                     kc_biquad(KC_BQ_HIGHCUT, sr, f2, q, 0.0), kc_biquad(KC_BQ_LOWCUT, sr, f2, q, 0.0),
                     kc_biquad(KC_BQ_ALLPASS, sr, f2, q, 0.0)};
    if (fresh)
        memcpy(x->c, to, sizeof to);
    /* the highs first: in is read once more, for the low band (so in may be low) */
    kc_biquad_run(&x->st[0], &x->c[HP1], &to[HP1], in, high, n);
    kc_biquad_run(&x->st[1], &x->c[HP1], &to[HP1], high, high, n);
    kc_biquad_run(&x->st[2], &x->c[LP2], &to[LP2], high, mid, n);
    kc_biquad_run(&x->st[3], &x->c[LP2], &to[LP2], mid, mid, n);
    kc_biquad_run(&x->st[4], &x->c[HP2], &to[HP2], high, high, n);
    kc_biquad_run(&x->st[5], &x->c[HP2], &to[HP2], high, high, n);
    kc_biquad_run(&x->st[6], &x->c[LP1], &to[LP1], in, low, n);
    kc_biquad_run(&x->st[7], &x->c[LP1], &to[LP1], low, low, n);
    kc_biquad_run(&x->st[8], &x->c[AP2], &to[AP2], low, low, n);
    memcpy(x->c, to, sizeof to);
}
