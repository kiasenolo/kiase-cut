/* KiaseCut's sound effects (聲音效果), loaded by kiasecut/dsp/__init__.py with ctypes.
 *
 * Sound is float32 stereo, interleaved (frames * 2 numbers), 1.0 = full scale. An effect is a
 * kc_type (its parameters by name, and what it does) and any number of instances (kc_fx).
 * The host hands over blocks; parameters set between two blocks are reached smoothly over the
 * next one, except on the first block after a reset, which starts at them.
 * Anything that runs on its own (an LFO, noise) takes its place from pos, the block's first
 * sample on the mixed timeline, so a render does not depend on where it began.
 */
#ifndef KCDSP_H
#define KCDSP_H

#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#ifdef _WIN32
#define KC_API __declspec(dllexport)
#else
#define KC_API __attribute__((visibility("default")))
#endif

#define KC_ABI 3
#define KC_MAXP 64
#define KC_METERS 8
#define KC_MAXBLOCK 8192
#define KC_PI 3.14159265358979323846

typedef struct kc_fx kc_fx;

typedef struct {
    const char *name;
    int nparams;
    const char *const *params;      /* their names, in the order of kc_fx.p */
    const double *defaults;
    size_t state_size;
    int (*init)(kc_fx *);           /* optional: allocate buffers; 0 when out of memory */
    void (*reset)(kc_fx *);         /* forget the sound heard so far */
    /* in, side (the side-chain, or NULL) and out hold n frames; out may be in */
    void (*process)(kc_fx *, const float *in, const float *side, float *out, int n, int64_t pos);
    int (*latency)(const kc_fx *);  /* optional: samples the output is late by */
    double (*tail)(const kc_fx *);  /* optional: seconds it keeps sounding after its input stops */
    void (*destroy)(kc_fx *);       /* optional: free what init allocated */
    /* optional: the gain in dB a sine of hz gets from the parameters as they are (to draw
     * them); part: one band of an equaliser, or -1 for all of it */
    double (*response)(const kc_fx *, int part, double hz);
    /* optional: data of its own given from outside (a convolver's impulse response: frames of
     * stereo); 0 when it cannot take it */
    int (*load)(kc_fx *, const float *data, int frames);
} kc_type;

struct kc_fx {
    const kc_type *type;
    double sr;
    double p[KC_MAXP];
    int fresh;                      /* the next block is the first since a reset */
    float meters[KC_METERS];        /* what the last block showed (gain reduction, levels...) */
    void *state;
};

static inline double kc_db_lin(double db) { return pow(10.0, db / 20.0); }
static inline double kc_lin_db(double v) { return v > 1e-9 ? 20.0 * log10(v) : -180.0; }
static inline double kc_clamp(double v, double lo, double hi) { return v < lo ? lo : v > hi ? hi : v; }
/* a recursive value that has all but died out is zeroed: denormals are very slow to work with */
static inline double kc_flush(double v) { return fabs(v) < 1e-20 ? 0.0 : v; }

/* -- biquads (RBJ cookbook), transposed direct form II, stereo -------------------------------- */
typedef struct { double b0, b1, b2, a1, a2; } kc_coef;
typedef struct { double z1[2], z2[2]; } kc_bqstate;

enum { KC_BQ_BELL, KC_BQ_LOWSHELF, KC_BQ_HIGHSHELF, KC_BQ_LOWCUT, KC_BQ_HIGHCUT, KC_BQ_NOTCH,
       KC_BQ_BANDPASS, KC_BQ_ALLPASS, KC_BQ_OFF };

kc_coef kc_biquad(int kind, double sr, double freq, double q, double gain_db);
/* n frames through the filter, its coefficients going from *from to *to across them */
void kc_biquad_run(kc_bqstate *s, const kc_coef *from, const kc_coef *to, const float *in, float *out, int n);
/* the filter's gain (not in dB) for a sine of hz */
double kc_biquad_gain(const kc_coef *c, double sr, double hz);
/* the Q of stage k of the n second order ones that make a Butterworth filter */
static inline double kc_butter_q(int k, int n) { return 1.0 / (2.0 * cos(KC_PI * (2 * k + 1) / (4.0 * n))); }

/* -- a three way crossover (crossover.c): Linkwitz-Riley 24 dB / octave at f1 and f2, the three
 * bands adding up to the sound in level (an all-pass in phase) ------------------------------------ */
typedef struct { kc_bqstate st[9]; kc_coef c[5]; } kc_xover;
void kc_xover_reset(kc_xover *x);
/* n frames of in into low, mid, high (in may be low); fresh: start at f1, f2 instead of sliding there */
void kc_xover_run(kc_xover *x, double sr, double f1, double f2, int fresh, const float *in, float *low, float *mid,
                  float *high, int n);

/* -- a radix-2 FFT (fft.c): complex, in place; n a power of two; inverse divides by n ---------------- */
typedef struct { int n; double *cos, *sin; int *rev; } kc_fft;
int kc_fft_init(kc_fft *p, int n);             /* 0 when out of memory (or n is no power of two) */
void kc_fft_free(kc_fft *p);
void kc_fft_run(const kc_fft *p, double *re, double *im, int inverse);

extern const kc_type kc_gain_type, kc_highpass_type, kc_lowpass_type, kc_eq_type, kc_filter_type, kc_analyzer_type,
    kc_dcblock_type;
extern const kc_type kc_compressor_type, kc_expander_type, kc_gate_type, kc_limiter_type, kc_clip_type;
extern const kc_type kc_deesser_type, kc_transient_type, kc_dyneq_type, kc_multiband_type;
extern const kc_type kc_pitch_type, kc_denoise_type;
extern const kc_type kc_reverb_type, kc_delay_type, kc_width_type, kc_balance_type, kc_swap_type, kc_invert_type,
    kc_mono_type, kc_pingpong_type, kc_convolver_type;
extern const kc_type kc_chorus_type, kc_flanger_type, kc_phaser_type, kc_pulsator_type, kc_saturator_type, kc_bass_type,
    kc_exciter_type, kc_tape_type, kc_crusher_type;

#endif
