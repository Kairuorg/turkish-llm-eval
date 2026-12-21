"""TR-MORPH v1 metrics: tokenizer boundaries vs gold morpheme boundaries.

Pure functions over boundary sets; no tokenizer, no model. Definitions follow
docs/morphology/METRIC_DEFINITIONS.md (pre-registered). A boundary i lies between w[i-1] and w[i]
(NFC code points), 0 < i < n.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

Boundaries = frozenset[int]
NAN = float("nan")


@dataclass(frozen=True)
class WordInput:
    """Gold side of one word.

    Attributes:
        text: Surface form, NFC.
        golds: Valid gold boundary sets; index 0 is the primary segmentation.
        root_len: Surface length of the root in this word (allomorph included).
        category: Main category (RESEARCH_DESIGN.md §4).
        family: Family id (same root); statistical cluster unit.
        root_form: Surface of the root in this word (e.g. "kitab"); RSC-identity subgroup key.
    """

    text: str
    golds: tuple[Boundaries, ...]
    root_len: int
    category: str
    family: str
    root_form: str = ""

    @property
    def n(self) -> int:
        """Word length in code points."""
        return len(self.text)


@dataclass
class WordScore:
    """Per-word counts; aggregation happens in :func:`aggregate`."""

    category: str
    gold_index: int
    tp: int
    n_t: int
    n_g: int
    f1: float
    esm: bool
    esm_primary: bool
    root_intact: bool
    root_sig: tuple[str, ...]
    n_tokens: int
    n_morphemes: int
    merging_tokens: int
    merged_boundaries: int
    frag_root: list[int] = field(default_factory=list)
    frag_suffix: list[int] = field(default_factory=list)

    @property
    def no_split(self) -> bool:
        """True when the tokenizer keeps the word as one token."""
        return self.n_t == 0


def segments(bounds: Boundaries, n: int) -> list[tuple[int, int]]:
    """Split [0, n) at the given internal boundaries.

    Example:
        >>> segments(frozenset({5, 8}), 10)
        [(0, 5), (5, 8), (8, 10)]
    """
    cuts = [0, *sorted(b for b in bounds if 0 < b < n), n]
    return list(zip(cuts[:-1], cuts[1:], strict=False))


def word_f1(t: Boundaries, g: Boundaries) -> float:
    """Word-level boundary F1 with the conventions of METRIC_DEFINITIONS.md §3.3."""
    if not t and not g:
        return 1.0
    if not t or not g:
        return 0.0
    return 2 * len(t & g) / (len(t) + len(g))


def select_gold(t: Boundaries, golds: Sequence[Boundaries]) -> tuple[int, Boundaries]:
    """Return (index, gold) with the highest word F1; ties go to the lower index (primary)."""
    best = max(range(len(golds)), key=lambda i: (word_f1(t, golds[i]), -i))
    return best, golds[best]


def root_signature(t: Boundaries, text: str, root_len: int) -> tuple[str, ...]:
    """Texts of the tokens that overlap the root span [0, root_len) (RSC-identity key)."""
    return tuple(text[s:e] for s, e in segments(t, len(text)) if s < root_len)


def root_intact(t: Boundaries, n: int, root_len: int) -> bool:
    """RI(w): no boundary inside the root and the root ends on a boundary (or at word end)."""
    return not any(0 < b < root_len for b in t) and (root_len in t or root_len == n)


def _fragmentation(t: Boundaries, g: Boundaries, n: int) -> list[int]:
    toks = segments(t, n)
    return [sum(1 for s, e in toks if s < me and e > ms) for ms, me in segments(g, n)]


def _merging(t: Boundaries, g: Boundaries, n: int) -> tuple[int, int]:
    inner = [sum(1 for b in g if s < b < e) for s, e in segments(t, n)]
    return sum(1 for k in inner if k), sum(inner)


def score_word(t: Boundaries, w: WordInput, primary_only: bool = False) -> WordScore:
    """Score one tokenized word against its gold segmentations.

    Args:
        t: Internal tokenizer boundaries of the word (see trmorph_boundaries).
        w: Gold side of the word.
        primary_only: Score against G1 only (the "G1 version" of METRIC_DEFINITIONS.md §1).

    Returns:
        Per-word counts used by :func:`aggregate` and :func:`rsc`.
    """
    idx, g = (0, w.golds[0]) if primary_only else select_gold(t, w.golds)
    frag = _fragmentation(t, g, w.n)
    merging, merged = _merging(t, g, w.n)
    return WordScore(
        category=w.category,
        gold_index=idx,
        tp=len(t & g),
        n_t=len(t),
        n_g=len(g),
        f1=word_f1(t, g),
        esm=t in set(w.golds),
        esm_primary=t == w.golds[0],
        root_intact=root_intact(t, w.n, w.root_len),
        root_sig=root_signature(t, w.text, w.root_len),
        n_tokens=len(t) + 1,
        n_morphemes=len(g) + 1,
        merging_tokens=merging,
        merged_boundaries=merged,
        frag_root=frag[:1],
        frag_suffix=frag[1:],
    )


def ratio(a: float, b: float) -> float:
    return a / b if b else NAN


def f_beta(p: float, r: float, beta: float = 1.0) -> float:
    # Reason: a tokenizer that never splits has P undefined and R = 0; F must be 0, not NaN,
    # or a coarse tokenizer would drop the category from the macro mean (§3.3 word convention).
    if math.isnan(r):
        return NAN
    if r == 0:
        return 0.0
    b2 = beta * beta
    return (1 + b2) * p * r / (b2 * p + r)


def nanmean(xs: Iterable[float]) -> float:
    vals = [x for x in xs if not math.isnan(x)]
    return sum(vals) / len(vals) if vals else NAN


def _boundary_micro(scores: Sequence[WordScore]) -> dict[str, float]:
    tp = sum(s.tp for s in scores)
    p = ratio(tp, sum(s.n_t for s in scores))
    r = ratio(tp, sum(s.n_g for s in scores))
    return {"bp": p, "br": r, "bf1": f_beta(p, r), "bf05": f_beta(p, r, 0.5)}


def _token_stats(scores: Sequence[WordScore]) -> dict[str, float]:
    frag = [f for s in scores for f in (*s.frag_root, *s.frag_suffix)]
    tokens = sum(s.n_tokens for s in scores)
    controls = [s for s in scores if s.n_g == 0 and s.category == "control"]
    return {
        "esm": nanmean(float(s.esm) for s in scores),
        "esm_primary": nanmean(float(s.esm_primary) for s in scores),
        "no_split_rate": nanmean(float(s.no_split) for s in scores),
        "tf_word": ratio(tokens, len(scores)),
        "tf_morpheme": ratio(tokens, sum(s.n_morphemes for s in scores)),
        "cmr": ratio(sum(s.merging_tokens for s in scores), tokens),
        "merged_per_merging_token": ratio(
            sum(s.merged_boundaries for s in scores), sum(s.merging_tokens for s in scores)
        ),
        "mf": ratio(sum(frag), len(frag)),
        "split_morpheme_rate": ratio(sum(1 for f in frag if f > 1), len(frag)),
        "mf_root": nanmean(float(f) for s in scores for f in s.frag_root),
        "mf_suffix": nanmean(float(f) for s in scores for f in s.frag_suffix),
        "root_integrity": nanmean(float(s.root_intact) for s in scores),
        "over_split_rate_control": nanmean(float(not s.no_split) for s in controls),
        "alt_gold_used_rate": nanmean(float(s.gold_index != 0) for s in scores),
    }


def aggregate(scores: Sequence[WordScore]) -> dict:
    """Micro, macro and category-macro summaries (METRIC_DEFINITIONS.md §3).

    Undefined values are NaN (e.g. precision when no word has an internal token boundary).
    """
    micro = _boundary_micro(scores)
    out: dict = {f"{k}_micro": v for k, v in micro.items()}
    out["bp_macro"] = nanmean(s.tp / s.n_t for s in scores if s.n_t)
    out["br_macro"] = nanmean(s.tp / s.n_g for s in scores if s.n_g)
    out["bf1_macro"] = nanmean(s.f1 for s in scores)
    out.update(_token_stats(scores))
    by_cat: dict[str, list[WordScore]] = defaultdict(list)
    for s in scores:
        by_cat[s.category].append(s)
    per_cat = {c: _boundary_micro(v) for c, v in sorted(by_cat.items())}
    defined = [v for v in per_cat.values() if not math.isnan(v["bf1"])]
    out["category_macro"] = {
        **{k: nanmean(v[k] for v in defined) for k in ("bp", "br", "bf1", "bf05")},
        "n_categories": len(defined),
    }
    out["per_category"] = per_cat
    out["n_words"] = len(scores)
    return out


def rsc(rows: Sequence[tuple[WordInput, WordScore]]) -> dict[str, float]:
    """Root Segmentation Consistency (METRIC_DEFINITIONS.md §3.5).

    RSC-integrity is computed per family; RSC-identity per (family, root_form) subgroup so that a
    root allomorph change (kitap / kitab-) is not counted as a tokenizer inconsistency.
    """
    fam: dict[str, list[bool]] = defaultdict(list)
    grp: dict[tuple[str, str], set] = defaultdict(set)
    for w, s in rows:
        fam[w.family].append(s.root_intact)
        grp[(w.family, w.root_form)].add(s.root_sig)
    return {
        "rsc_integrity": nanmean(float(all(v)) for v in fam.values()),
        "rsc_identity": nanmean(float(len(v) == 1) for v in grp.values()),
        "n_families": len(fam),
        "n_groups": len(grp),
    }
