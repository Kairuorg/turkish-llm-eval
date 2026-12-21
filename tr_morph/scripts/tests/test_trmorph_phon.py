"""Tests for the layer-A generator rules (trmorph_phon, trmorph_generate, trmorph_analyzers).

Expected segmentations are the ones Zemberek 0.22.0 returned for these words (step 4 probe).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from trmorph_analyzers import merge_pieces, seg_to_offsets, shift_yor  # noqa: E402
from trmorph_generate import categorize, chains_for, difficulty  # noqa: E402
from trmorph_phon import SUFFIXES, Root, buffer_alternative, realize  # noqa: E402

KITAP = Root("kitap", "kitap", "noun", voicing=True)
GEL = Root("gelmek", "gel", "verb", aorist="I")
OKU = Root("okumak", "oku", "verb")


@pytest.mark.parametrize(
    ("root", "chain", "seg"),
    [
        (KITAP, ["P1SG", "ABL"], "kitab-ım-dan"),
        (KITAP, ["PL", "P1PL", "ABL"], "kitap-lar-ımız-dan"),
        (KITAP, ["LIK", "ACC"], "kitap-lığ-ı"),
        (Root("ev", "ev", "noun"), ["P3SG", "ABL"], "ev-i-nden"),
        (Root("araba", "araba", "noun"), ["ACC"], "araba-yı"),
        (Root("burun", "burun", "noun", vowel_drop=True), ["P3SG"], "burn-u"),
        (Root("hak", "hak", "noun", doubling=True), ["ACC"], "hakk-ı"),
        (Root("saat", "saat", "noun", inverse=True), ["PL", "P1PL"], "saat-ler-imiz"),
        (Root("renk", "renk", "noun", voicing=True), ["ACC"], "reng-i"),
        (GEL, ["IMPOT", "FUT", "PL", "P3SG", "ACC"], "gel-eme-yecek-ler-i-ni"),
        (GEL, ["NEG", "PROG"], "gel-m-iyor"),
        (GEL, ["NEG", "AOR"], "gel-me-z"),
        (GEL, ["FUT", "A1SG"], "gel-eceğ-im"),
        (GEL, ["EVID", "A2PL"], "gel-miş-siniz"),
        (GEL, ["PART_DIK", "P1PL"], "gel-diğ-imiz"),
        (GEL, ["NEG", "PAST", "A3PL"], "gel-me-di-ler"),
        (Root("beklemek", "bekle", "verb"), ["PROG"], "bekl-iyor"),
        (OKU, ["PROG"], "ok-uyor"),
        (OKU, ["PASS", "PAST"], "oku-n-du"),
        (OKU, ["AGT"], "oku-yucu"),
        (OKU, ["NECES", "A1SG"], "oku-malı-yım"),
        (Root("yapmak", "yap", "verb"), ["CAUS", "PAST"], "yap-tır-dı"),
        (Root("yapmak", "yap", "verb"), ["AOR"], "yap-ar"),
        (Root("almak", "al", "verb", aorist="I"), ["AOR"], "al-ır"),
        (Root("gitmek", "git", "verb", voicing=True), ["PROG"], "gid-iyor"),
        (Root("güzel", "güzel", "adj"), ["LAS", "PAST"], "güzel-leş-ti"),
    ],
)
def test_realize_matches_zemberek(root, chain, seg):
    assert "-".join(realize(root, chain).surfaces) == seg


def test_every_chain_uses_known_suffixes():
    for pos in ("noun", "adj", "verb"):
        for chain in chains_for(pos):
            assert all(s in SUFFIXES for s in chain), chain


def test_buffer_alternative_moves_buffer_left():
    real = realize(Root("ev", "ev", "noun"), ["P3SG", "ABL"])  # ev-i-nden
    assert buffer_alternative(real) == [2, 4]
    assert buffer_alternative(realize(KITAP, ["PL"])) is None


def test_sound_changes_counted():
    assert realize(KITAP, ["P1SG", "ABL"]).changes == 1  # voicing only (d after m is voiced)
    assert realize(KITAP, ["LOC"]).changes == 1  # D -> t
    assert realize(Root("ev", "ev", "noun"), ["PL"]).changes == 0


def test_categorize_priority():
    assert categorize(realize(KITAP, ["PL", "P1PL", "LOC", "KI"]))[0] == "complex_chain"
    assert categorize(realize(KITAP, ["P1SG", "ABL"]))[0] == "morphophonemic"
    assert categorize(realize(Root("ev", "ev", "noun"), ["LI"]))[0] == "derivational"
    assert categorize(realize(Root("ev", "ev", "noun"), ["PL"]))[0] == "vowel_harmony"
    assert categorize(realize(Root("ev", "ev", "noun"), ["PL", "DAT"]))[0] == "inflectional"


def test_difficulty_rule():
    assert difficulty(2, 0, False) == "easy"
    assert difficulty(3, 0, False) == "medium"
    assert difficulty(2, 1, False) == "medium"
    assert difficulty(5, 0, False) == "hard"
    assert difficulty(2, 0, True) == "hard"


def test_trmorph_normalization():
    assert merge_pieces("gel-e-me-yecek") == "gel-eme-yecek"
    assert merge_pieces("ye-me-di") == "ye-me-di"  # root is never merged
    assert shift_yor("gel-mi-yor") == "gel-m-iyor"
    assert shift_yor("bekli-yor") == "bekl-iyor"
    assert seg_to_offsets("kitab-ım-dan") == [5, 7]
