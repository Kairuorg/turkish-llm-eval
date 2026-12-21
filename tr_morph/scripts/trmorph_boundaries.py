"""Tokenizer boundary extraction for TR-MORPH v1 (METRIC_DEFINITIONS.md §2).

Works on character offsets as returned by a fast tokenizer (``return_offsets_mapping=True``,
code points). No tokenizer is imported here, so the rules can be tested on synthetic offsets.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class BoundaryResult:
    """Internal tokenizer boundaries of one word plus §2 diagnostics.

    Attributes:
        boundaries: Internal boundary offsets relative to the word start (0 < b < n).
        byte_split: A multi-byte character was split across tokens (§2 step 4).
        excluded_special: A special or added token fell inside the word (§2 step 5).
    """

    boundaries: frozenset[int]
    byte_split: bool
    excluded_special: bool


def word_boundaries(
    offsets: Sequence[tuple[int, int]],
    special: Sequence[bool],
    start: int,
    end: int,
) -> BoundaryResult:
    """Extract the internal boundaries of the word span [start, end).

    Args:
        offsets: (start, end) code-point offsets of every token of the context text.
        special: Same length; True for special or added tokens.
        start: Word start in the context text.
        end: Word end (exclusive).

    Returns:
        BoundaryResult with boundaries relative to ``start``.

    Raises:
        ValueError: If the two sequences differ in length or the span is empty.
    """
    if len(offsets) != len(special):
        raise ValueError("offsets and special must have the same length")
    if end <= start:
        raise ValueError("empty word span")
    inside = [
        (s, e, sp) for (s, e), sp in zip(offsets, special, strict=True) if s < end and e > start
    ]
    bounds: set[int] = set()
    byte_split = False
    prev_end = None
    for s, e, _ in inside:
        # Reason: byte-level BPE gives both halves of a split character the same character span;
        # a token starting before the previous one ended marks such a split (§2 step 4). Its start
        # is already the character start, so the same rule below places the boundary correctly.
        if prev_end is not None and s < prev_end:
            byte_split = True
        if start < s < end:
            bounds.add(s - start)
        prev_end = e
    return BoundaryResult(
        boundaries=frozenset(bounds),
        byte_split=byte_split,
        excluded_special=any(sp for _, _, sp in inside),
    )
