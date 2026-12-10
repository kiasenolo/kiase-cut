"""Pictures of numbers worked out once on the CPU that a filter's shader reads (a filter asks with `// @data name`).

SPDX-FileCopyrightText: KiaseCut
SPDX-License-Identifier: GPL-3.0-or-later
"""
import functools

import numpy as np

BLUE_CELLS = 64                  # the blue noise tile: this many cells each way (it repeats after them)
BLUE_POINTS = 2048               # points in it: half a point to a cell, at most one in any cell
_CANDIDATES = 48
_PLACES = 8                      # places tried in a cell


@functools.lru_cache(maxsize=None)
def blue_noise_tile():
    """(BLUE_CELLS, BLUE_CELLS, 4) float32, a texel to a cell: where in the cell its point is (x, y: 0 - 1), the point's
    place in the order they were made (0 - 1) and 1 when the cell has a point.

    Mitchell's best candidate on a torus (the tile repeats without a seam): each point is the one of a few random ones
    that is farthest from all before it. So the first so many points are spread out too - a density is that many of them."""
    rng = np.random.default_rng(20261126)
    n = BLUE_CELLS
    # the places a point may go: a few random ones in every cell, each with how near the nearest point is (squared)
    cell = np.repeat(np.arange(n * n), _PLACES)
    px = (cell % n + rng.random(len(cell))).astype(np.float32)
    py = (cell // n + rng.random(len(cell))).astype(np.float32)
    near = np.full(len(cell), np.inf, np.float32)
    open_cells = np.arange(n * n)                    # the cells without a point: open_cells[:left]
    left = n * n
    tile = np.zeros((n, n, 4), np.float32)
    for i in range(BLUE_POINTS):
        slots = rng.integers(0, left, _CANDIDATES)
        picked = open_cells[slots] * _PLACES + rng.integers(0, _PLACES, _CANDIDATES)
        best = int(near[picked].argmax())
        k = int(picked[best])
        x, y = int(cell[k] % n), int(cell[k] // n)
        tile[y, x] = (px[k] - x, py[k] - y, (i + 0.5) / BLUE_POINTS, 1.0)
        dx, dy = np.abs(px - px[k]), np.abs(py - py[k])
        np.minimum(dx, n - dx, out=dx)
        np.minimum(dy, n - dy, out=dy)
        np.minimum(near, dx * dx + dy * dy, out=near)
        left -= 1
        open_cells[slots[best]] = open_cells[left]
    tile.setflags(write=False)
    return tile


BLUE_SIZE = 64                   # the blue noise threshold picture: this many pixels each way (it repeats after them)


@functools.lru_cache(maxsize=None)
def blue_noise_threshold():
    """(BLUE_SIZE, BLUE_SIZE, 4) float32: red is each pixel's place 0 - 1 in the order void-and-cluster (Ulichney 1993) turned it on, so
    every threshold of it is a blue noise pattern (the pixels on are spread out, with no clumps and no grid); the tile repeats without a
    seam. Green, blue and alpha are 0."""
    n = BLUE_SIZE
    rng = np.random.default_rng(20261211)
    y, x = np.mgrid[0:n, 0:n]
    dx, dy = np.minimum(x, n - x), np.minimum(y, n - y)
    gauss = np.exp(-(dx * dx + dy * dy) / (2 * 1.9 ** 2))
    spectrum = np.fft.rfft2(gauss)

    def energy(on):
        return np.fft.irfft2(np.fft.rfft2(on) * spectrum, s=(n, n))

    def shifted(k):                                       # (gauss centred on pixel k)
        return np.roll(np.roll(gauss, k // n, 0), k % n, 1).ravel()

    # a first pattern: a tenth of the pixels on, then the tightest clump moved into the largest hole until that changes nothing
    on = np.zeros(n * n, bool)
    on[rng.choice(n * n, n * n // 10, replace=False)] = True
    e = energy(on.reshape(n, n).astype(np.float64)).ravel()
    for _ in range(n * n):
        tight = int(np.where(on, e, -np.inf).argmax())
        on[tight] = False
        e -= shifted(tight)
        void = int(np.where(on, np.inf, e).argmin())
        on[void] = True
        e += shifted(void)
        if void == tight:
            break
    rank = np.zeros(n * n)
    # the pixels on are given the places below them, the tightest clump last; then the rest, the largest hole first
    ones = int(on.sum())
    first, fe = on.copy(), e.copy()
    for r in range(ones - 1, -1, -1):
        tight = int(np.where(first, fe, -np.inf).argmax())
        first[tight] = False
        fe -= shifted(tight)
        rank[tight] = r
    for r in range(ones, n * n):
        void = int(np.where(on, np.inf, e).argmin())
        on[void] = True
        e += shifted(void)
        rank[void] = r
    out = np.zeros((n, n, 4), np.float32)
    out[..., 0] = ((rank + 0.5) / (n * n)).reshape(n, n)
    out.setflags(write=False)
    return out


WAVELET_SIZE = 128
# Cook & DeRose, "Wavelet Noise" (SIGGRAPH 2005): the down-sampling filter of their paper's code and the quadratic B-spline up-sampling one
_DOWN = np.array([0.000334, -0.001528, 0.000410, 0.003545, -0.000938, -0.008233, 0.002172, 0.017232, -0.004550, -0.035338, 0.009323, 0.076540,
                  -0.020239, -0.193771, 0.050892, 0.612785, 0.612785, 0.050892, -0.193771, -0.020239, 0.076540, 0.009323, -0.035338,
                  -0.004550, 0.017232, 0.002172, -0.008233, -0.000938, 0.003545, 0.000410, -0.001528, 0.000334])
_UP = np.array([0.25, 0.75, 0.75, 0.25])


def _down_up(a, axis):
    """a with only its coarse half along `axis` left: down-sampled to half and up-sampled back (the paper's Downsample, Upsample)."""
    a = np.moveaxis(a, axis, -1)
    n = a.shape[-1]
    i = np.arange(n // 2)
    half = np.zeros(a.shape[:-1] + (n // 2,))
    for j, c in enumerate(_DOWN):                         # to[i] = sum_k a[k - 2i + 16] from[k], k = 2i - 16 .. 2i + 15
        half += c * a[..., (2 * i - 16 + j) % n]
    out = np.zeros_like(a)
    i = np.arange(n)
    for k0 in (0, 1):                                     # to[i] = sum_{k = i/2 .. i/2 + 1} p[i - 2k + 2] from[k]
        k = i // 2 + k0
        out += _UP[i - 2 * k + 2] * half[..., k % (n // 2)]
    return np.moveaxis(out, -1, axis)


@functools.lru_cache(maxsize=None)
def wavelet_noise_tile():
    """(WAVELET_SIZE, WAVELET_SIZE, 4) float32: four tiles of 2D wavelet noise (Cook & DeRose), one in each channel: random numbers with their
    coarse half taken away, so each tile only has detail of one size - layers of it added up stay sharp and are not greyed out. Read with a
    quadratic B-spline (3 x 3 texels); the tiles repeat without a seam."""
    n = WAVELET_SIZE
    rng = np.random.default_rng(20261212)
    out = np.zeros((n, n, 4), np.float32)
    for ch in range(4):
        r = rng.standard_normal((n, n))
        coarse = _down_up(_down_up(r, 0), 1)
        noise = r - coarse
        # the paper's fix for even and odd texels being spread differently: add a copy moved by an odd number of texels
        off = n // 2 + 1
        noise = noise + np.roll(np.roll(noise, -off, 0), -off, 1)
        out[..., ch] = noise / noise.std()
    out.setflags(write=False)
    return out


TABLES = {"blue_noise": blue_noise_tile, "blue_threshold": blue_noise_threshold, "wavelet": wavelet_noise_tile}
