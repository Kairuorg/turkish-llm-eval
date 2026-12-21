"""Tests for the Faz 2 single-rule violations (trmorph_violate)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trmorph_generate import chains_for  # noqa: E402
from trmorph_phon import Root, realize  # noqa: E402
from trmorph_violate import TYPES, violations  # noqa: E402

EV = Root("ev", "ev", "noun")
GOZ = Root("göz", "göz", "noun")
KITAP = Root("kitap", "kitap", "noun", voicing=True)
ARABA = Root("araba", "araba", "noun")
BURUN = Root("burun", "burun", "noun", vowel_drop=True)
GEL = Root("gelmek", "gel", "verb", aorist="I")


@pytest.mark.parametrize(
    ("root", "chain", "vtype", "correct", "wrong"),
    [
        (EV, ["PL", "LOC"], "UU", "evlerde", "evlerda"),
        (GOZ, ["P1SG", "ACC"], "YU", "gözümü", "gözümi"),
        (KITAP, ["LOC"], "SB", "kitapta", "kitapda"),
        (KITAP, ["ACC"], "YM", "kitabı", "kitapı"),
        (ARABA, ["ACC"], "KH", "arabayı", "arabaı"),
        (BURUN, ["P3SG"], "UD", "burnu", "burunu"),
        (EV, ["PL", "P1SG", "LOC"], "ES", "evlerimde", "evimlerde"),
        (GEL, ["PAST", "A1SG"], "UU", "geldim", "geldım"),
        (Root("ağaç", "ağaç", "noun", voicing=True), ["ABL"], "SB", "ağaçtan", "ağaçdan"),
    ],
)
def test_violation_examples(root, chain, vtype, correct, wrong):
    real, out = violations(root, chain)
    assert real.word == correct
    assert out[vtype] == wrong


def test_violation_absent_when_rule_does_not_apply():
    _, out = violations(EV, ["LOC"])
    assert "SB" not in out and "YM" not in out and "UD" not in out and "KH" not in out
    assert "ES" not in out  # one suffix only


def test_correct_form_is_unchanged_faz1_rule():
    # Reason: the Faz 2 extension must not change any Faz 1 realization.
    assert "-".join(realize(KITAP, ["P1SG", "ABL"]).surfaces) == "kitab-ım-dan"


@pytest.mark.parametrize("pos", ["noun", "adj", "verb"])
def test_single_position_types_differ_locally(pos):
    """UU, YU, SB change exactly one character; KH removes one; YM/UD change only the root."""
    roots = {"noun": [EV, GOZ, KITAP, ARABA, BURUN], "adj": [Root("güzel", "güzel", "adj")],
             "verb": [GEL, Root("okumak", "oku", "verb")]}[pos]
    for root in roots:
        for chain in chains_for(pos):
            real, out = violations(root, chain)
            for t, w in out.items():
                assert t in TYPES and w != real.word
                if t in ("UU", "YU"):
                    assert len(w) == len(real.word)
                    assert 1 <= sum(a != b for a, b in zip(w, real.word, strict=True)) <= 3
                if t == "SB":
                    assert sum(a != b for a, b in zip(w, real.word, strict=True)) == 1
                if t == "KH":
                    assert len(w) == len(real.word) - 1
                if t in ("YM", "UD"):
                    assert w.endswith("".join(real.surfaces[1:]))
