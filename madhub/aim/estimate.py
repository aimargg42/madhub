"""Estima con qué sensibilidad se rinde mejor.

Adaptado a Python de src/js/estimator.js de XR SensLab (Copyright 2026 Xyron, Apache License 2.0;
ver AVISOS-DE-TERCEROS.md). Cambios: se añade el efecto de cada sesión para sumar pruebas de días
distintos, y se quita la elección adaptativa de la siguiente sensibilidad.

Modelo, con y = ln(puntaje) y x = ln(sensibilidad / sensibilidad actual):

    y = nivel del ejercicio + f(x) + propio(x) + cansancio(t) + bloque + sesión + ruido

f es una curva común a los ejercicios, con preferencia por las que tienen un máximo. Todo es un
proceso gaussiano, así que la solución es directa. Las rondas que se salen de lo normal pesan menos.
Como y es un logaritmo, 0,01 de diferencia equivale a cerca de un 1 % de rendimiento.
"""

from __future__ import annotations

import math
import random
from collections import Counter
from dataclasses import dataclass
from statistics import median

CURVE = -0.3                                     # curvatura esperada: negativa, hay un máximo
SHARED = (0.35, 0.25, 0.15, 0.03)                # pendiente, curvatura, cúbica, libre
OWN = (0.4, 0.3, 0.2, 0.05)
LENGTH = 0.4
LEVEL, TIME, BLOCK, SESSION = 2.0, 0.12, 0.025, 0.15
NOISE, NOISE_WEIGHT = 0.1, 4
STUDENT = 5
STEP = 0.025

MIN_GAIN = 0.01
MIN_CONFIDENCE = 0.8


@dataclass
class Row:
    x: float
    kind: str
    y: float
    t: float              # momento dentro de la sesión, de 0 a 1
    block: tuple
    session: int


@dataclass
class Estimate:
    x: float              # máximo de la curva
    low: float            # margen del 80 %
    high: float
    gain: float           # mejora esperada sobre x = 0
    confidence: float     # probabilidad de que mejore de verdad
    xs: list[float]
    mean: list[float]

    @property
    def change(self) -> bool:
        return self.gain >= MIN_GAIN and self.confidence >= MIN_CONFIDENCE

    @property
    def at_edge(self) -> bool:
        return min(self.x - self.xs[0], self.xs[-1] - self.x) < STEP * 1.5


def _dot(a, b):
    return sum(map(float.__mul__, a, b))


def _cholesky(matrix):
    n = len(matrix)
    scale = max(matrix[i][i] for i in range(n))
    for jitter in (0.0, 1e-12, 1e-10, 1e-8, 1e-6, 1e-4):
        lower = []
        for i in range(n):
            row = []
            for j in range(i):
                other = lower[j]
                row.append((matrix[i][j] - _dot(row, other[:j])) / other[j])
            rest = matrix[i][i] + jitter * scale - _dot(row, row)
            if rest <= 0:
                break
            row.append(math.sqrt(rest))
            lower.append(row)
        else:
            return lower
    raise ArithmeticError("matriz no válida")


def _forward(lower, b):
    out = []
    for row, value in zip(lower, b):
        out.append((value - _dot(row[:-1], out)) / row[-1])
    return out


def _backward(lower, b):
    out = list(b)
    for i in reversed(range(len(b))):
        out[i] /= lower[i][i]
        for k in range(i):
            out[k] -= lower[i][k] * out[i]
    return out


def _kernel(x, y, sd):
    p, d = x * y, (x - y) / LENGTH
    return (sd[0] ** 2 * p + sd[1] ** 2 * p * p + sd[2] ** 2 * p ** 3
            + sd[3] ** 2 * math.exp(-0.5 * d * d))


def _covariance(a: Row, b: Row) -> float:
    k = _kernel(a.x, b.x, SHARED)
    if a.kind == b.kind:
        k += LEVEL ** 2 + _kernel(a.x, b.x, OWN)
    if a.session == b.session:
        ta, tb = a.t - 0.5, b.t - 0.5
        k += SESSION ** 2 + TIME ** 2 * (ta * tb + (ta * tb) ** 2)
        if a.block == b.block:
            k += BLOCK ** 2
    return k


def _quantile(values, q):
    ordered = sorted(values)
    position = q * (len(ordered) - 1)
    i = int(position)
    j = min(i + 1, len(ordered) - 1)
    return ordered[i] + (ordered[j] - ordered[i]) * (position - i)


def estimate(rows: list[Row], weights: dict[str, float], samples: int = 600) -> Estimate:
    """Los pesos dicen cuánto cuenta cada ejercicio; deben sumar 1."""
    n = len(rows)
    prior = [[_covariance(a, b) for b in rows] for a in rows]
    level = {k: median(r.y for r in rows if r.kind == k) for k in weights}
    rest = [r.y - level[r.kind] - CURVE * r.x ** 2 for r in rows]
    count = Counter(r.kind for r in rows)
    sigma = dict.fromkeys(weights, NOISE)
    trust = [1.0] * n
    for last in (False,) * 5 + (True,):
        noise = [sigma[r.kind] ** 2 / trust[i] for i, r in enumerate(rows)]
        lower = _cholesky([row[:i] + [row[i] + noise[i]] + row[i + 1:] for i, row in enumerate(prior)])
        alpha = _backward(lower, _forward(lower, rest))
        if last:
            break
        total = dict.fromkeys(weights, 0.0)
        for i, r in enumerate(rows):
            unit = _forward([row[i:] for row in lower[i:]], [1.0] + [0.0] * (n - i - 1))
            spread = max(0.0, noise[i] - noise[i] ** 2 * _dot(unit, unit))
            error = (noise[i] * alpha[i]) ** 2 + spread
            trust[i] = (STUDENT + 1) / (STUDENT + error / sigma[r.kind] ** 2)
            total[r.kind] += trust[i] * error
        sigma = {k: max(0.01, math.sqrt((NOISE_WEIGHT * NOISE ** 2 + total[k])
                                        / (NOISE_WEIGHT + count[k]))) for k in weights}

    low, high = min(r.x for r in rows), max(r.x for r in rows)
    points = max(2, round((high - low) / STEP)) + 1
    xs = [low + (high - low) * i / (points - 1) for i in range(points)]
    own = sum(w * w for w in weights.values())
    mean, solved = [], []
    for x in xs:
        k = [_kernel(x, r.x, SHARED) + weights[r.kind] * _kernel(x, r.x, OWN) for r in rows]
        mean.append(CURVE * x * x + _dot(k, alpha))
        solved.append(_forward(lower, k))
    spread = [[_kernel(a, b, SHARED) + own * _kernel(a, b, OWN) - _dot(solved[i], solved[j])
               for j, b in enumerate(xs)] for i, a in enumerate(xs)]

    best = max(range(points), key=mean.__getitem__)
    peak = xs[best]
    if 0 < best < points - 1:
        bend = mean[best - 1] - 2 * mean[best] + mean[best + 1]
        if bend < 0:
            peak += 0.5 * (mean[best - 1] - mean[best + 1]) * (xs[1] - xs[0]) / bend
    now = min(range(points), key=lambda i: abs(xs[i]))
    chance = random.Random(1)
    root = _cholesky(spread)
    peaks, better = [], 0
    for _ in range(samples):
        z = [chance.gauss(0, 1) for _ in xs]
        curve = [m + _dot(row, z) for m, row in zip(mean, root)]
        peaks.append(xs[max(range(points), key=curve.__getitem__)])
        better += curve[best] > curve[now]
    return Estimate(peak, min(peak, _quantile(peaks, 0.1)), max(peak, _quantile(peaks, 0.9)),
                    mean[best] - mean[now], better / samples, xs, mean)
