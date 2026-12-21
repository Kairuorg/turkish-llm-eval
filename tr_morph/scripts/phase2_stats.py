"""Family cluster bootstrap for TR-MORPH Faz 2 (PHASE2_PROTOCOL.md §3).

Same resampling as Faz 1 (trmorph_stats): families are the unit, every model uses the same
resampled families, random.Random(2026).choices, B = 10 000, percentile 95% intervals.
A statistic is any function of per-group totals that returns named values.
"""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence

from trmorph_stats import N_BOOT, SEED, percentile

Totals = dict[str, list[float]]  # group -> [sum score model 1, ..., sum model k, n]
Stat = Callable[[Totals], dict[str, float]]


def _family_totals(rows: Sequence[tuple[str, str, Sequence[float]]]) -> dict[str, Totals]:
    acc: dict[str, Totals] = defaultdict(dict)
    for fam, group, scores in rows:
        t = acc[fam].setdefault(group, [0.0] * (len(scores) + 1))
        for i, s in enumerate(scores):
            t[i] += s
        t[-1] += 1
    return acc


def _weighted(fams: dict[str, Totals], weights: Counter) -> Totals:
    tot: Totals = {}
    for fam, k in weights.items():
        for g, v in fams[fam].items():
            t = tot.setdefault(g, [0.0] * len(v))
            for i, x in enumerate(v):
                t[i] += k * x
    return tot


def family_bootstrap(rows: Sequence[tuple[str, str, Sequence[float]]], stat: Stat,
                     n_boot: int = N_BOOT, seed: int = SEED) -> dict[str, dict[str, float]]:
    """Point value and 95% percentile interval of every value ``stat`` returns.

    Args:
        rows: (family id, group, per-model scores) per item.
        stat: Function of the group totals.
        n_boot: Replicates (pre-registered 10 000).
        seed: Seed (pre-registered 2026).
    """
    fams = _family_totals(rows)
    order = sorted(fams)
    point = stat(_weighted(fams, Counter(order)))
    rng = random.Random(seed)  # noqa: S311 - statistical resampling, not security
    reps: dict[str, list[float]] = {k: [] for k in point}
    for _ in range(n_boot):
        vals = stat(_weighted(fams, Counter(rng.choices(order, k=len(order)))))
        for k in point:
            v = vals.get(k, math.nan)
            if not math.isnan(v):
                reps[k].append(v)
    out = {}
    for k, p in point.items():
        r = sorted(reps[k])
        out[k] = {"point": p, "lo": percentile(r, 0.025) if r else math.nan,
                  "hi": percentile(r, 0.975) if r else math.nan, "n_valid": float(len(r))}
    return out


def acc(t: Totals, group: str, model: int) -> float:
    """Mean score of one model in one group (NaN if the group is absent)."""
    v = t.get(group)
    return v[model] / v[-1] if v and v[-1] else math.nan


def macro(t: Totals, groups: Sequence[str], model: int) -> float:
    """Unweighted mean over groups of the group accuracies (absent groups skipped)."""
    vals = [a for g in groups if not math.isnan(a := acc(t, g, model))]
    return sum(vals) / len(vals) if vals else math.nan


def spearman(x: Sequence[float], y: Sequence[float]) -> float:
    """Spearman rank correlation with average ranks for ties."""
    def ranks(v):
        order = sorted(range(len(v)), key=lambda i: v[i])
        r = [0.0] * len(v)
        i = 0
        while i < len(v):
            j = i
            while j + 1 < len(v) and v[order[j + 1]] == v[order[i]]:
                j += 1
            for k in range(i, j + 1):
                r[order[k]] = (i + j) / 2
            i = j + 1
        return r

    rx, ry = ranks(x), ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    cov = sum((a - mx) * (b - my) for a, b in zip(rx, ry, strict=True))
    sx = math.sqrt(sum((a - mx) ** 2 for a in rx))
    sy = math.sqrt(sum((b - my) ** 2 for b in ry))
    return cov / (sx * sy) if sx and sy else math.nan


def wilson(k: float, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval of a proportion k/n."""
    if n == 0:
        return (math.nan, math.nan)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))
