"""Tokenize TR-MORPH words under the pre-registered contexts and extract boundaries.

Runs offline with the ``tokenizers`` package; uses only the frozen
``trmorph_boundaries.word_boundaries``. Contexts (PREREGISTRATION.md §6.3):
  C1 ``w``, C2 ``" " + w``, C3 first letter upper-cased with Turkish rules,
  C4 ``Metinde w sözcüğü geçiyor.``; NFD (C2 with NFD input) for tokenizers without a
  normalizer only (§6.2). Special/added tokens are never added (add_special_tokens=False).

Usage: python3 score_tokenizers.py OUT.jsonl DATASET.json [...] -- NAME=tokenizer.json [...]
Writes one JSON row per (sample, tokenizer, condition), sorted; byte-identical on rerun.
"""

from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path

from tokenizers import Tokenizer

sys.path.insert(0, str(Path(__file__).resolve().parent))
from trmorph_boundaries import word_boundaries  # noqa: E402

C4_PREFIX, C4_SUFFIX = "Metinde ", " sözcüğü geçiyor."
_UPPER = {"i": "İ", "ı": "I"}


def tr_capitalize(word: str) -> str:
    """Upper-case the first letter with Turkish rules (i → İ, ı → I)."""
    first = _UPPER.get(word[0], word[0].upper())
    return first + word[1:]


def contexts(word: str, has_normalizer: bool) -> list[tuple[str, str, int]]:
    """(condition, text, word start) for one word."""
    out = [("C1", word, 0), ("C2", " " + word, 1), ("C3", tr_capitalize(word), 0),
           ("C4", C4_PREFIX + word + C4_SUFFIX, len(C4_PREFIX))]
    if not has_normalizer:
        out.append(("NFD", " " + unicodedata.normalize("NFD", word), 1))
    return out


def nfd_to_nfc(word: str, bounds: frozenset[int]) -> tuple[list[int], bool]:
    """Map NFD-offset boundaries to NFC offsets; flag boundaries inside a decomposed character.

    A boundary between a base letter and its combining mark maps to that character's start
    (as for byte splits, METRIC_DEFINITIONS.md §2 step 4).
    """
    starts, pos = {}, 0
    for k, ch in enumerate(word):
        width = len(unicodedata.normalize("NFD", ch))
        for j in range(width):
            starts[pos + j] = (k, j > 0)
        pos += width
    mapped, inside = set(), False
    for b in bounds:
        k, mid = starts[b]
        inside |= mid
        if 0 < k:
            mapped.add(k)
    return sorted(mapped), inside


def score(tk: Tokenizer, name: str, item: dict) -> list[dict]:
    """Rows for one item and tokenizer."""
    added = {t.content for t in tk.get_added_tokens_decoder().values()}
    rows = []
    for cond, text, start in contexts(item["surface_form"], tk.normalizer is not None):
        n = len(unicodedata.normalize("NFD", item["surface_form"])) if cond == "NFD" else len(
            item["surface_form"])
        enc = tk.encode(text, add_special_tokens=False)
        special = [t in added for t in enc.tokens]
        res = word_boundaries(enc.offsets, special, start, start + n)
        inside = [(s - start, e - start, t) for (s, e), t in zip(enc.offsets, enc.tokens,
                                                                 strict=True)
                  if s < start + n and e > start]
        bounds, in_char = sorted(res.boundaries), False
        if cond == "NFD":
            bounds, in_char = nfd_to_nfc(item["surface_form"], res.boundaries)
        rows.append({
            "sample_id": item["sample_id"], "tokenizer": name, "condition": cond,
            "boundaries": bounds, "byte_split": res.byte_split or in_char,
            "excluded_special": res.excluded_special, "n_word_tokens": len(inside),
            "word_tokens": [[s, e, t] for s, e, t in inside],
        })
    return rows


def main(argv: list[str]) -> int:
    """Score every dataset item with every tokenizer; write sorted JSONL."""
    sep = argv.index("--")
    out, datasets, toks = argv[0], argv[1:sep], argv[sep + 1:]
    items = [it for d in datasets
             for it in json.loads(Path(d).read_text(encoding="utf-8"))["items"]]
    rows = []
    for spec in toks:
        name, path = spec.split("=", 1)
        tk = Tokenizer.from_file(path)
        for it in items:
            rows += score(tk, name, it)
    rows.sort(key=lambda r: (r["sample_id"], r["tokenizer"], r["condition"]))
    with open(out, "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
