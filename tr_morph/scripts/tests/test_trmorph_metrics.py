"""Synthetic tests for TR-MORPH v1 metrics (METRIC_DEFINITIONS.md §3). No real gold data is used.

Reference word: "kitaplarımdan" (n = 13), gold kitap|lar|ım|dan = {5, 8, 10}.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts" / "morphology"))
import trmorph_metrics as m  # noqa: E402

GOLD = frozenset({5, 8, 10})
COARSE = frozenset({5})  # kitap | larımdan
FINE = frozenset({2, 5, 8, 11})  # ki | tap | lar | ımd | an
E: frozenset[int] = frozenset()


def wi(text, *golds, root_len, category="x", family=None, root_form=None):
    """Build a WordInput; golds given as sets, first one primary."""
    return m.WordInput(
        text=text,
        golds=tuple(frozenset(g) for g in golds),
        root_len=root_len,
        category=category,
        family=family or text[:root_len],
        root_form=root_form or text[:root_len],
    )


@pytest.fixture
def word() -> m.WordInput:
    """Single-gold reference word with a 5-letter root."""
    return wi("kitaplarımdan", GOLD, root_len=5, category="complex_chain", family="kitap")


@pytest.fixture
def control() -> m.WordInput:
    """Single-morpheme control word."""
    return wi("masa", set(), root_len=4, category="control")


def _bf1(p: float, r: float) -> float:
    return 2 * p * r / (p + r)


def test_segments_cover_the_word_in_order():
    assert m.segments(frozenset({5, 8}), 10) == [(0, 5), (5, 8), (8, 10)]
    assert m.segments(E, 4) == [(0, 4)]


def test_word_f1_conventions_for_empty_sets():
    assert m.word_f1(E, E) == 1.0
    assert m.word_f1(frozenset({2}), E) == 0.0
    assert m.word_f1(E, frozenset({2})) == 0.0
    assert m.word_f1(COARSE, GOLD) == pytest.approx(0.5)
    assert m.word_f1(FINE, GOLD) == pytest.approx(4 / 7)


def test_select_gold_prefers_best_f1_then_primary():
    assert m.select_gold(frozenset({6}), (frozenset({5}), frozenset({6}))) == (1, frozenset({6}))
    assert m.select_gold(E, (frozenset({5}), frozenset({6})))[0] == 0  # tie -> primary


def test_score_word_coarse_tokenizer(word):
    s = m.score_word(COARSE, word)
    assert (s.tp, s.n_t, s.n_g) == (1, 1, 3)
    assert not s.no_split and not s.esm and not s.esm_primary
    assert s.root_intact is True and s.root_sig == ("kitap",)
    assert (s.n_tokens, s.n_morphemes) == (2, 4)
    assert s.frag_root == [1] and s.frag_suffix == [1, 1, 1]
    assert (s.merging_tokens, s.merged_boundaries) == (1, 2)


def test_score_word_fine_tokenizer(word):
    s = m.score_word(FINE, word)
    assert (s.tp, s.n_t, s.n_g) == (2, 4, 3)
    assert s.root_intact is False and s.root_sig == ("ki", "tap")
    assert s.frag_root == [2] and s.frag_suffix == [1, 1, 2]
    assert (s.merging_tokens, s.merged_boundaries) == (1, 1)
    assert s.n_tokens == 5


def test_alternative_gold_and_primary_only_version():
    w = wi("arabayı", {5}, {6}, root_len=5, category="morphophonemic")  # araba|yı / arabay|ı
    s = m.score_word(frozenset({6}), w)
    assert s.esm and not s.esm_primary and s.gold_index == 1 and s.tp == 1
    p = m.score_word(frozenset({6}), w, primary_only=True)
    assert p.gold_index == 0 and p.tp == 0 and p.esm  # ESM still counts any valid gold


def test_root_intact_edge_cases(control, word):
    assert m.score_word(E, control).root_intact is True
    assert m.score_word(frozenset({2}), control).root_intact is False
    assert m.score_word(E, word).root_intact is False  # root not closed by a boundary


def test_root_signature_uses_token_text():
    # One-token "kitaplar" and one-token "kitaplarım" differ as text.
    assert m.root_signature(E, "kitaplar", 5) == ("kitaplar",)
    assert m.root_signature(E, "kitaplarım", 5) == ("kitaplarım",)
    assert m.root_signature(E, "kitap", 5) == m.root_signature(frozenset({5}), "kitaplar", 5)


def test_aggregate_micro_macro_and_tokens(word, control):
    s = [m.score_word(COARSE, word), m.score_word(FINE, word), m.score_word(E, control)]
    a = m.aggregate(s)
    p, r = 3 / 5, 3 / 6
    assert (a["bp_micro"], a["br_micro"]) == (pytest.approx(p), pytest.approx(r))
    assert a["bf1_micro"] == pytest.approx(_bf1(p, r))
    assert a["bf05_micro"] == pytest.approx(1.25 * p * r / (0.25 * p + r))
    assert a["bp_macro"] == pytest.approx((1.0 + 0.5) / 2)  # control excluded (|T| = 0)
    assert a["br_macro"] == pytest.approx((1 / 3 + 2 / 3) / 2)
    assert a["bf1_macro"] == pytest.approx((0.5 + 4 / 7 + 1.0) / 3)
    assert a["no_split_rate"] == pytest.approx(1 / 3)
    assert a["esm"] == pytest.approx(1 / 3)
    assert a["tf_word"] == pytest.approx(8 / 3)
    assert a["tf_morpheme"] == pytest.approx(8 / 9)
    assert a["cmr"] == pytest.approx(2 / 8)
    assert a["merged_per_merging_token"] == pytest.approx(3 / 2)
    assert a["mf"] == pytest.approx(11 / 9)
    assert a["split_morpheme_rate"] == pytest.approx(2 / 9)
    assert a["over_split_rate_control"] == pytest.approx(0.0)


def test_category_macro_skips_control_but_keeps_never_split_category(word, control):
    other = wi("evlerde", {2, 5}, root_len=2, category="inflectional")
    s = [m.score_word(COARSE, word), m.score_word(E, other), m.score_word(E, control)]
    a = m.aggregate(s)
    # inflectional: P undefined, R = 0 -> BF1 = 0 (kept); control: R undefined -> skipped.
    assert a["per_category"]["inflectional"]["bf1"] == 0.0
    assert math.isnan(a["per_category"]["control"]["bf1"])
    assert a["category_macro"]["n_categories"] == 2
    assert a["category_macro"]["bf1"] == pytest.approx((0.5 + 0.0) / 2)


def test_aggregate_undefined_values_are_nan(control):
    a = m.aggregate([m.score_word(E, control)])
    assert math.isnan(a["bp_micro"]) and math.isnan(a["br_micro"]) and math.isnan(a["bf1_micro"])


def test_rsc_family_level_and_allomorph_subgroups():
    k1 = wi("kitap", set(), root_len=5)
    k2 = wi("kitaplar", {5}, root_len=5)
    k3 = wi("kitabı", {5}, root_len=5, family="kitap", root_form="kitab")
    e1 = wi("evler", {2}, root_len=2)
    e2 = wi("evlerde", {2, 5}, root_len=2)
    tok = [E, frozenset({5}), frozenset({3, 5}), frozenset({2}), E]
    rows = [(w, m.score_word(t, w)) for w, t in zip([k1, k2, k3, e1, e2], tok, strict=True)]
    r = m.rsc(rows)
    assert (r["n_families"], r["n_groups"]) == (2, 3)
    assert r["rsc_integrity"] == pytest.approx(0.0)  # kitap broken by k3, ev broken by e2
    # kitap/kitap: ("kitap",) twice; kitap/kitab: single word; ev/ev: ("ev",) vs ("evlerde",)
    assert r["rsc_identity"] == pytest.approx(2 / 3)
