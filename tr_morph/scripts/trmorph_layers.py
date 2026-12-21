"""Layer B (analyzer agreement) and layer C (ecerkmen, human) items for TR-MORPH v1.

Fixed before data (PREREGISTRATION.md Ek 2):
  * UD words: FORM of the six CC BY-SA treebanks (IMST excluded), Turkish lower-cased,
    letters only, length ≥ 3.
  * low_frequency: wiki band "low" (0 < f < 1 per million) and an agreed primary
    segmentation with ≥ 2 morphemes.
  * control: wiki band "high" or "mid"; every Zemberek analysis unsegmented, the word is
    among TRmorph's normalized outputs, and some Zemberek analysis is a Noun or Adj.
  * primary = the agreed segmentation with the most boundaries (ties: alphabetical); the
    other agreed ones are alternatives (structural_ambiguity).
  * Layer C keeps ecerkmen's segmentation as gold unchanged (conversion is identity; the
    differences from our rule are measured, not edited).
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

from trmorph_analyzers import ZemAnalysis, seg_to_offsets
from trmorph_freq import tr_lower

UD_TREEBANKS = {
    "ud_boun": "UD_Turkish-BOUN", "ud_kenet": "UD_Turkish-Kenet", "ud_penn": "UD_Turkish-Penn",
    "ud_atis": "UD_Turkish-Atis", "ud_tourism": "UD_Turkish-Tourism",
    "ud_framenet": "UD_Turkish-FrameNet",
}
_WORD = re.compile(r"^[abcçdefgğhıijklmnoöprsştuüvyz]{3,}$")
_PIECE = re.compile(r"([|+])?([^:|+]*):([^|+]+)")


def ud_words(raw: Path) -> dict[str, str]:
    """word -> first treebank origin (dict order = treebank order, then file order)."""
    out: dict[str, str] = {}
    for origin, name in UD_TREEBANKS.items():
        for f in sorted((raw / name).glob("*.conllu")):
            for line in f.read_text(encoding="utf-8").splitlines():
                cols = line.split("\t")
                if len(cols) < 2 or not cols[0].isdigit():
                    continue
                w = tr_lower(cols[1])
                if _WORD.match(w) and w not in out:
                    out[w] = origin
    return out


def band(per_million: float) -> str:
    """Frequency band (PREREGISTRATION.md Ek 1 #1)."""
    if per_million >= 10:
        return "high"
    if per_million >= 1:
        return "mid"
    return "low" if per_million > 0 else "absent"


def zem_morphemes(a: ZemAnalysis) -> list[dict]:
    """Schema morphemes from a Zemberek long analysis (empty surfaces skipped)."""
    body = a.long.split("] ", 1)[1] if "] " in a.long else a.long
    out = []
    for i, m in enumerate(_PIECE.finditer(body)):
        sep, surface, label = m.groups()
        if not surface:
            continue
        kind = "root" if i == 0 else ("derivational" if sep == "|" else "inflectional")
        out.append({"surface": surface, "type": kind, "gloss": label.split("→")[0]})
    return out


def matching_analysis(zem: list[ZemAnalysis], seg: str) -> ZemAnalysis | None:
    """First Zemberek analysis with segmentation ``seg``."""
    return next((a for a in zem if a.seg == seg), None)


def is_control(word: str, zem: list[ZemAnalysis], trm_norm: set[str]) -> bool:
    """Control rule from the module docstring."""
    return (bool(zem) and all(a.seg == word for a in zem) and word in trm_norm
            and any(":Noun" in a.long or ":Adj" in a.long for a in zem))


def read_ecerkmen(path: Path) -> list[tuple[str, str]]:
    """(word, '-'-joined segmentation) rows of boundary_dataset.csv."""
    with path.open(encoding="utf-8") as fh:
        return [(r["word"].strip(), r["segmentation"].strip()) for r in csv.DictReader(fh)]


def seg_alternatives(primary: str, agreed: list[str]) -> list[dict]:
    """Alternative segmentations (schema objects) other than ``primary``."""
    return [{"offsets": seg_to_offsets(s), "reason": "structural_ambiguity"}
            for s in agreed if s != primary]


def category_from_morphemes(morphs: list[dict]) -> str:
    """Category for layer C rows (schema needs one; layer C is reported as a whole)."""
    n = len(morphs)
    if n == 1:
        return "control"
    if n >= 5:
        return "complex_chain"
    kinds = Counter(m["type"] for m in morphs)
    return "derivational" if kinds["derivational"] else "inflectional"
