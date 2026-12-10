/* A radix-2 FFT (complex, in place) for the effects that work on spectra: 降噪, 捲積混響. */
#include "kcdsp.h"

int kc_fft_init(kc_fft *p, int n) {
    memset(p, 0, sizeof *p);
    if (n < 2 || (n & (n - 1)))
        return 0;
    p->n = n;
    p->cos = malloc(n / 2 * sizeof(double));
    p->sin = malloc(n / 2 * sizeof(double));
    p->rev = malloc(n * sizeof(int));
    if (!p->cos || !p->sin || !p->rev) {
        kc_fft_free(p);
        return 0;
    }
    for (int i = 0; i < n / 2; i++) {
        p->cos[i] = cos(2.0 * KC_PI * i / n);
        p->sin[i] = sin(2.0 * KC_PI * i / n);
    }
    int bits = 0;
    while ((1 << bits) < n)
        bits++;
    for (int i = 0; i < n; i++) {
        int r = 0;
        for (int b = 0; b < bits; b++)
            r |= ((i >> b) & 1) << (bits - 1 - b);
        p->rev[i] = r;
    }
    return 1;
}

void kc_fft_free(kc_fft *p) {
    free(p->cos);
    free(p->sin);
    free(p->rev);
    p->cos = p->sin = 0;
    p->rev = 0;
}

void kc_fft_run(const kc_fft *p, double *re, double *im, int inverse) {
    int n = p->n;
    for (int i = 0; i < n; i++) {
        int j = p->rev[i];
        if (j > i) {
            double t = re[i]; re[i] = re[j]; re[j] = t;
            t = im[i]; im[i] = im[j]; im[j] = t;
        }
    }
    double sign = inverse ? 1.0 : -1.0;
    for (int size = 2; size <= n; size <<= 1) {
        int half = size / 2, step = n / size;
        for (int start = 0; start < n; start += size)
            for (int k = 0; k < half; k++) {
                double wr = p->cos[k * step], wi = sign * p->sin[k * step];
                int a = start + k, b = a + half;
                double tr = re[b] * wr - im[b] * wi, ti = re[b] * wi + im[b] * wr;
                re[b] = re[a] - tr; im[b] = im[a] - ti;
                re[a] += tr; im[a] += ti;
            }
    }
    if (inverse)
        for (int i = 0; i < n; i++) {
            re[i] /= n;
            im[i] /= n;
        }
}
