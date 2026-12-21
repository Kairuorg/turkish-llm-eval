"""Faz 1 word BF1 (context C4 = Faz 2 frame F1) of every Faz 2 G1 correct form.

Descriptive input for the Faz 1 ↔ Faz 2 relation (PHASE2_PROTOCOL.md §3); never merged into
a score. Uses the frozen Faz 1 code unchanged (score_tokenizers.score, trmorph_metrics.word_f1).
Runs offline with the ``tokenizers`` package.

Usage: python3 phase2_bf1.py OUT.json DATA.json NAME=tokenizer.json [...]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from tokenizers import Tokenizer

sys.path.insert(0, str(Path(__file__).resolve().parent))
from score_tokenizers import score  # noqa: E402
from trmorph_metrics import word_f1  # noqa: E402


def gold(seg: str) -> frozenset[int]:
    """Internal boundary offsets of a '-'-joined segmentation."""
    out, pos = set(), 0
    for part in seg.split("-")[:-1]:
        pos += len(part)
        out.add(pos)
    return frozenset(out)


def main(argv: list[str]) -> int:
    out, data, *toks = argv
    items = json.loads(Path(data).read_text(encoding="utf-8"))["g1"]
    res: dict = {it["id"]: {} for it in items}
    for spec in toks:
        name, path = spec.split("=", 1)
        tk = Tokenizer.from_file(path)
        for it in items:
            rows = score(tk, name, {"sample_id": it["id"], "surface_form": it["correct"]})
            c4 = next(r for r in rows if r["condition"] == "C4")
            res[it["id"]][name] = word_f1(frozenset(c4["boundaries"]), gold(it["correct_seg"]))
    Path(out).write_text(json.dumps(res, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
