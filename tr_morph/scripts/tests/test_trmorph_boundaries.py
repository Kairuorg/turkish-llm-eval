"""Synthetic tests for tokenizer boundary extraction (METRIC_DEFINITIONS.md §2).

Offsets are hand-written as a fast tokenizer would return them (code points); no tokenizer runs.
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts" / "morphology"))
from trmorph_boundaries import word_boundaries  # noqa: E402

# Context "Bu kitaplarımdan." : word "kitaplarımdan" at [3, 16)
S, END = 3, 16


def test_internal_starts_become_boundaries_relative_to_word():
    offs = [(0, 2), (2, 8), (8, 11), (11, 16), (16, 17)]  # "Bu", " kitap", "lar", "ımdan", "."
    r = word_boundaries(offs, [False] * 5, S, END)
    assert r.boundaries == frozenset({5, 8})
    assert not r.byte_split and not r.excluded_special


def test_leading_space_token_does_not_create_boundary():
    offs = [(0, 2), (2, 3), (3, 16), (16, 17)]  # separate " " token, then whole word
    assert word_boundaries(offs, [False] * 4, S, END).boundaries == frozenset()


def test_trailing_punctuation_merged_into_last_token_is_ignored():
    offs = [(0, 2), (2, 8), (8, 17)]  # "...ımdan." one token
    assert word_boundaries(offs, [False] * 3, S, END).boundaries == frozenset({5})


def test_byte_split_maps_to_character_start_and_is_flagged():
    # "aş" in " baş": b-a-ş1 | ş2 ; second token shares the character ş = [2, 3)
    offs = [(0, 3), (2, 3)]
    r = word_boundaries(offs, [False, False], 0, 3)
    assert r.boundaries == frozenset({2})
    assert r.byte_split


def test_byte_split_on_existing_boundary_is_not_duplicated():
    offs = [(0, 1), (1, 2), (1, 2)]  # "a" | ş1 | ş2
    r = word_boundaries(offs, [False] * 3, 0, 2)
    assert r.boundaries == frozenset({1}) and r.byte_split


def test_special_token_inside_word_marks_exclusion():
    offs = [(0, 2), (2, 5), (5, 6)]
    r = word_boundaries(offs, [False, True, False], 0, 6)
    assert r.excluded_special


def test_special_token_outside_word_is_ignored():
    offs = [(0, 0), (0, 2), (2, 4)]  # BOS-like zero-width token, then word tokens
    r = word_boundaries(offs, [True, False, False], 0, 4)
    assert not r.excluded_special and r.boundaries == frozenset({2})
