"""Paired family cluster bootstrap for TR-MORPH v1 (METRIC_DEFINITIONS.md §5).

Primary endpoint: category-macro BF1 difference (tokenizer A − tokenizer B) on the same words.
Families (same root) are the resampling unit; both tokenizers use the same resampled families.
Pure Python, no numpy: counts are summed per family once, so each replicate is cheap.
"""

from __future__ import annotations

import math
import random
from collections import Counter, defaultdict
from collections.abc import Sequence

from trmorph_metrics import WordScore, f_beta, nanmean, ratio

N_BOOT = 10_000
SEED = 2026
FamilyCounts = dict[str, tuple[int, int, int]]  # category -> (tp, n_t, n_g)


def percentile(sorted_vals: Sequence[float], q: float) -> float:
    """Linear-interpolated percentile of an ascending list (numpy 'linear' method)."""
    pos = q * (len(sorted_vals) - 1)
    lo = math.floor(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (pos - lo)


def _family_counts(scores: Sequence[WordScore], families: Sequence[str]) -> dict[str, FamilyCounts]:
    acc: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0, 0]))
    for s, fam in zip(scores, families, strict=True):
        c = acc[fam][s.category]
        c[0] += s.tp
        c[1] += s.n_t
        c[2] += s.n_g
    return {f: {k: (v[0], v[1], v[2]) for k, v in cats.items()} for f, cats in acc.items()}


def _category_macro_bf1(counts: dict[str, FamilyCounts], weights: Counter) -> float:
    tot: dict[str, list[int]] = defaultdict(lambda: [0, 0, 0])
    for fam, k in weights.items():
        for cat, (tp, nt, ng) in counts[fam].items():
            t = tot[cat]
            t[0] += k * tp
            t[1] += k * nt
            t[2] += k * ng
    return nanmean(f_beta(ratio(tp, nt), ratio(tp, ng)) for tp, nt, ng in tot.values())


def _summary(point: float, reps: list[float]) -> dict[str, float]:
    vals = sorted(x for x in reps if not math.isnan(x))
    return {
        "point": point,
        "lo": percentile(vals, 0.025) if vals else math.nan,
        "hi": percentile(vals, 0.975) if vals else math.nan,
        "n_valid": float(len(vals)),
    }


def paired_bootstrap(
    scores_a: Sequence[WordScore],
    scores_b: Sequence[WordScore],
    families: Sequence[str],
    n_boot: int = N_BOOT,
    seed: int = SEED,
) -> dict[str, dict[str, float]]:
    """Category-macro BF1 for A, B and A − B with 95% percentile family-bootstrap intervals.

    Args:
        scores_a: Per-word scores of tokenizer A (same word order as B).
        scores_b: Per-word scores of tokenizer B.
        families: Family id of each word.
        n_boot: Number of replicates (pre-registered: 10 000).
        seed: RNG seed (pre-registered: 2026).

    Raises:
        ValueError: If the three sequences differ in length.
    """
    if not len(scores_a) == len(scores_b) == len(families):
        raise ValueError("scores_a, scores_b and families must have the same length")
    ca, cb = _family_counts(scores_a, families), _family_counts(scores_b, families)
    fams = sorted(ca)
    full = Counter(fams)
    pa, pb = _category_macro_bf1(ca, full), _category_macro_bf1(cb, full)
    rng = random.Random(seed)  # noqa: S311 - statistical resampling, not security
    ra, rb, rd = [], [], []
    for _ in range(n_boot):
        w = Counter(rng.choices(fams, k=len(fams)))
        a, b = _category_macro_bf1(ca, w), _category_macro_bf1(cb, w)
        ra.append(a)
        rb.append(b)
        rd.append(a - b)
    return {"a": _summary(pa, ra), "b": _summary(pb, rb), "diff": _summary(pa - pb, rd)}
