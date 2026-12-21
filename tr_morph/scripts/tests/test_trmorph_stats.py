"""Synthetic tests for the paired family cluster bootstrap (METRIC_DEFINITIONS.md §5)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts" / "morphology"))
import trmorph_metrics as m  # noqa: E402
import trmorph_stats as st  # noqa: E402

E: frozenset[int] = frozenset()


def _w(text, gold, root_len, category):
    return m.WordInput(
        text=text,
        golds=(frozenset(gold),),
        root_len=root_len,
        category=category,
        family=text[:root_len],
        root_form=text[:root_len],
    )


WORDS = [
    _w("kitaplarımdan", {5, 8, 10}, 5, "complex_chain"),
    _w("evlerde", {2, 5}, 2, "inflectional"),
    _w("gözlükçü", {3, 6}, 3, "derivational"),
    _w("masa", set(), 4, "control"),
]
TOK_A = [frozenset({5}), frozenset({2}), frozenset({3, 6}), E]
TOK_B = [frozenset({2, 5, 8, 11}), E, frozenset({3}), frozenset({2})]


def _scores(toks):
    return [m.score_word(t, w) for t, w in zip(toks, WORDS, strict=True)]


def test_point_estimate_matches_aggregate():
    a, b = _scores(TOK_A), _scores(TOK_B)
    fams = [w.family for w in WORDS]
    res = st.paired_bootstrap(a, b, fams, n_boot=200, seed=2026)
    assert res["a"]["point"] == pytest.approx(m.aggregate(a)["category_macro"]["bf1"])
    assert res["b"]["point"] == pytest.approx(m.aggregate(b)["category_macro"]["bf1"])
    assert res["diff"]["point"] == pytest.approx(res["a"]["point"] - res["b"]["point"])


def test_identical_tokenizers_give_zero_difference_interval():
    a = _scores(TOK_A)
    res = st.paired_bootstrap(a, a, [w.family for w in WORDS], n_boot=300, seed=1)
    assert res["diff"]["lo"] == 0.0 and res["diff"]["hi"] == 0.0


def test_bootstrap_is_deterministic_for_a_seed():
    a, b, f = _scores(TOK_A), _scores(TOK_B), [w.family for w in WORDS]
    r1 = st.paired_bootstrap(a, b, f, n_boot=100, seed=2026)
    r2 = st.paired_bootstrap(a, b, f, n_boot=100, seed=2026)
    assert r1 == r2


def test_single_family_has_degenerate_interval():
    a, b = _scores(TOK_A), _scores(TOK_B)
    res = st.paired_bootstrap(a, b, ["k"] * 4, n_boot=50, seed=3)
    assert res["diff"]["lo"] == res["diff"]["hi"] == pytest.approx(res["diff"]["point"])


def test_percentile_linear_interpolation():
    assert st.percentile([0.0, 10.0], 0.5) == pytest.approx(5.0)
    assert st.percentile([1.0, 2.0, 3.0, 4.0, 5.0], 0.025) == pytest.approx(1.1)


def test_mismatched_lengths_fail_fast():
    a = _scores(TOK_A)
    with pytest.raises(ValueError):
        st.paired_bootstrap(a, a[:2], ["f"] * 4, n_boot=10, seed=0)
