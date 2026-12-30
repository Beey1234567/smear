// The score of ViSQOL v3 in audio mode for two mono files that already lie on top of each other. For trying things out:
// the search for shifted pieces, which takes most of the time of the real program, is left out. Final numbers come from
// the real program. The method is the one of github.com/google/visqol (Apache 2.0): gammatone filters over windows of 80 ms,
// decibels above a floor, similarity in patches of 30 windows, a support vector machine over the means of the 32 bands.
//   cc -O3 -march=native -ffast-math -o near_visqol near_visqol.c -lm
//   near_visqol MODEL N < 2 N floats (the original, then the copy)
#include <complex.h>
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define B 32
#define W 3840
#define H 960
#define P 30
static double c1[4][B], g[B], b1[B], b2[B];
static void filters(double fs) {
    double q = 9.26449, m = 24.7, lo = 50, hi = fs / 2, T = 1 / fs;
    double e = (-log(hi + q * m) + log(lo + q * m)) / B;
    for (int i = 0; i < B; i++) {
        double cf = -q * m + exp((i + 1) * e) * (hi + q * m), bw = 1.019 * 2 * M_PI * (cf / q + m), x = exp(bw * T);
        int k = B - 1 - i;
        b1[k] = -2 * cos(2 * cf * M_PI * T) / x;
        b2[k] = exp(-2 * bw * T);
        double s = sin(2 * cf * M_PI * T) * T, c = 2 * T * cos(2 * cf * M_PI * T);
        double r[4] = {sqrt(3 + pow(2, 1.5)), -sqrt(3 + pow(2, 1.5)), sqrt(3 - pow(2, 1.5)), -sqrt(3 - pow(2, 1.5))};
        double complex z = cexp(4 * I * cf * M_PI * T), y = 2 * cexp(-bw * T + 2 * I * cf * M_PI * T) * T, p = 1;
        for (int j = 0; j < 4; j++) {
            c1[j][k] = -(c / x + 2 * s * r[j] / x) / 2;
            p *= -2 * z * T + y * (cos(2 * cf * M_PI * T) - r[j] * sin(2 * cf * M_PI * T));
        }
        double complex d = -2 / exp(2 * bw * T) - 2 * z + 2 * (1 + z) / exp(bw * T);
        g[k] = cabs(p / (d * d * d * d));
    }
    for (int k = 0; k < B; k++) c1[0][k] /= g[k];
}
static void spectrum(const double *x, double *out) {
    static double hann[W];
    if (hann[1] == 0) for (int i = 0; i < W; i++) hann[i] = .5 - .5 * cos(2 * M_PI * i / (W - 1));
    double T = 1. / 48000, z[4][2][B], sum[B];
    memset(z, 0, sizeof z);
    memset(sum, 0, sizeof sum);
    for (int i = 0; i < W; i++) {
        double v[B];
        for (int k = 0; k < B; k++) v[k] = x[i] * hann[i];
        for (int j = 0; j < 4; j++)
            for (int k = 0; k < B; k++) {
                double y = (j ? T : T / g[k]) * v[k] + z[j][0][k];
                z[j][0][k] = c1[j][k] * v[k] + z[j][1][k] - b1[k] * y;
                z[j][1][k] = -b2[k] * y;
                v[k] = y;
            }
        for (int k = 0; k < B; k++) sum[k] += v[k] * v[k];
    }
    for (int k = 0; k < B; k++) {
        double a = sqrt(sum[k] / W);
        out[k] = fmax(-45, 10 * log10(a == 0 ? 2.220446049250313e-16 : a));
    }
}
static const double F[3] = {0.0838251475442633, 0.619485845753726, 0.0838251475442633};
static const double E3 = 0.0113033910173052;
static void blur(double x[P][B], double y[P][B]) {
#define AT(t, k) x[(t) < 0 ? 0 : (t) >= P ? P - 1 : (t)][(k) < 0 ? 0 : (k) >= B ? B - 1 : (k)]
    for (int t = 0; t < P; t++)
        for (int k = 0; k < B; k++)
            y[t][k] = F[1] * AT(t, k) + F[0] * (AT(t - 1, k) + AT(t + 1, k) + AT(t, k - 1) + AT(t, k + 1)) +
                      E3 * (AT(t - 1, k - 1) + AT(t - 1, k + 1) + AT(t + 1, k - 1) + AT(t + 1, k + 1));
}
int main(int argc, char **argv) {
    long n = atol(argv[2]);
    if (n < W + H * 3 * P) return 1;
    float *in = malloc(8 * n);
    if (fread(in, 4, 2 * n, stdin) != (size_t)(2 * n)) return 1;
    double *x[2], e[2] = {0, 0};
    for (int s = 0; s < 2; s++) {
        x[s] = malloc(8 * n);
        for (long i = 0; i < n; i++) x[s][i] = in[s * n + i], e[s] += x[s][i] * x[s][i];
    }
    double k0 = sqrt(e[0] / e[1]);
    for (long i = 0; i < n; i++) x[1][i] *= k0;
    filters(48000);
    long cols = 1 + (n - W) / H;
    double(*q[2])[B] = {malloc(8 * B * cols), malloc(8 * B * cols)}, low = 1e9;
    for (long t = 0; t < cols; t++) {
        double top = -1e9;
        for (int s = 0; s < 2; s++) {
            spectrum(x[s] + t * H, q[s][t]);
            for (int k = 0; k < B; k++) top = fmax(top, q[s][t][k]);
        }
        for (int s = 0; s < 2; s++) for (int k = 0; k < B; k++) q[s][t][k] = fmax(q[s][t][k], top - 45), low = fmin(low, q[s][t][k]);
    }
    double mean[B] = {0};
    int patches = 0;
    for (long at = P / 2; at < cols - P; at += P, patches++) {
        double a[P][B], b[P][B], aa[P][B], bb[P][B], ab[P][B], ma[P][B], mb[P][B], saa[P][B], sbb[P][B], sab[P][B];
        for (int t = 0; t < P; t++)
            for (int k = 0; k < B; k++) {
                double u = a[t][k] = q[0][at - 1 + t][k] - low, v = b[t][k] = q[1][at - 1 + t][k] - low;
                aa[t][k] = u * u, bb[t][k] = v * v, ab[t][k] = u * v;
            }
        blur(a, ma), blur(b, mb), blur(aa, saa), blur(bb, sbb), blur(ab, sab);
        for (int t = 0; t < P; t++)
            for (int k = 0; k < B; k++) {
                double u = ma[t][k], v = mb[t][k], C1 = .0001, C3 = .00045;
                double d = (saa[t][k] - u * u) * (sbb[t][k] - v * v);
                mean[k] += (2 * u * v + C1) / (u * u + v * v + C1) * (sab[t][k] - u * v + C3) / (d < 0 ? C3 : sqrt(d) + C3) / P;
            }
    }
    FILE *f = fopen(argv[1], "r");
    char line[4096];
    double rho = 0, gamma = 0, y = 0;
    while (f && fgets(line, sizeof line, f) && strncmp(line, "SV", 2)) sscanf(line, "rho %lf", &rho), sscanf(line, "gamma %lf", &gamma);
    while (f && fgets(line, sizeof line, f)) {
        char *p = line;
        double w = strtod(p, &p), d = 0;
        for (int k = 0; k < B; k++) {
            while (*p && *p != ':') p++;
            if (*p) p++;
            double v = strtod(p, &p) - mean[k] / patches;
            d += v * v;
        }
        y += w * exp(-gamma * d);
    }
    y = fmin(5, fmax(1, y - rho));
    printf("%.5f", y);
    for (int k = 0; k < B; k++) printf(" %.4f", mean[k] / patches);
    printf("\n");
}
