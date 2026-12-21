"""Run Zemberek and TRmorph on word lists and compare their surface segmentations.

Both run in the ``tr-morph-tools:v1`` image (``tools/Dockerfile``) with ``--network none``
and read-only mounts (PREREGISTRATION.md Ek 1 #5). Segmentations are '-'-joined surface morphemes.

TRmorph normalization (fixed before data, PREREGISTRATION.md Ek 2): its output is kept only if
removing '-' gives the word back (TRmorph README advice), and each kept segmentation is also
offered with its split abilitive+negative/future pieces merged (``a-ma`` → ``ama``,
``ya-cak`` → ``yacak``), because Zemberek and our rule treat those as single morphemes, and
with the high vowel before ``yor`` moved onto it (``bekli-yor`` → ``bekl-iyor``,
``gel-mi-yor`` → ``gel-m-iyor``), the stem-vowel deletion convention of Zemberek and our rule.
"""

from __future__ import annotations

import os
import subprocess
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

DATA = Path(os.environ.get("TRMORPH_DATA", "data/tr_morph_v1"))
IMAGE = os.environ.get("TRMORPH_IMAGE", "tr-morph-tools:v1")
_MERGE = {("a", "ma"), ("e", "me"), ("ya", "ma"), ("ye", "me"), ("ya", "cak"), ("ye", "cek")}
_FILTER_AWK = '{s=$2; gsub("-","",s); if (s==$1) print $1"\\t"$2}'


@dataclass(frozen=True)
class ZemAnalysis:
    """One Zemberek analysis: segmentation, dictionary lemma and the long-format string."""

    seg: str
    lemma: str
    long: str


def _docker(args: list[str], stdin: str) -> str:
    cmd = ["docker", "run", "--rm", "-i", "--network", "none", *args]
    # Reason: fixed argv built here (no shell, no user input); words go through stdin.
    res = subprocess.run(cmd, input=stdin, capture_output=True, text=True, check=True)  # noqa: S603
    return res.stdout


def run_zemberek(words: list[str]) -> dict[str, list[ZemAnalysis]]:
    """Zemberek analyses per word (empty list when unanalyzable)."""
    out = _docker(
        ["-v", f"{DATA}/build/zemseg:/work:ro", "-v", f"{DATA}/raw/zemberek-0.22.0:/z:ro",
         IMAGE, "java", "-cp", "/z/zemberek-full.jar:/work", "ZemSeg"],
        "\n".join(words) + "\n",
    )
    res: dict[str, list[ZemAnalysis]] = {w: [] for w in words}
    for line in out.splitlines():
        cols = line.split("\t")
        if len(cols) == 3 and cols[0] in res:
            lemma = cols[2][1:cols[2].index(":")] if cols[2].startswith("[") else ""
            res[cols[0]].append(ZemAnalysis(cols[1], lemma, cols[2]))
    return res


def run_trmorph(words: list[str]) -> dict[str, set[str]]:
    """TRmorph segmentations per word that rebuild the word (before normalization)."""
    out = _docker(
        ["-v", f"{DATA}/build/trmorph:/w:ro", IMAGE, "sh", "-c",
         f"flookup /w/segment.fst | awk -F'\\t' '{_FILTER_AWK}' | sort -u"],
        "\n".join(words) + "\n",
    )
    res: dict[str, set[str]] = defaultdict(set)
    for line in out.splitlines():
        w, _, seg = line.partition("\t")
        res[w].add(seg)
    return {w: res.get(w, set()) for w in words}


def merge_pieces(seg: str) -> str:
    """Merge TRmorph's split pieces (``_MERGE``) left to right."""
    parts = seg.split("-")
    out: list[str] = []
    for p in parts:
        if out and len(out) > 1 and (out[-1], p) in _MERGE:
            out[-1] += p
        else:
            out.append(p)
    return "-".join(out)


def shift_yor(seg: str) -> str:
    """Move the high vowel ending the piece before ``yor`` onto it (gel-mi-yor -> gel-m-iyor)."""
    parts = seg.split("-")
    for i in range(1, len(parts)):
        prev = parts[i - 1]
        if parts[i] == "yor" and len(prev) > 1 and prev[-1] in "ıiuü":
            parts[i - 1], parts[i] = prev[:-1], prev[-1] + "yor"
    return "-".join(parts)


def normalize_trmorph(segs: set[str]) -> set[str]:
    """TRmorph segmentations plus their normalized variants (module docstring)."""
    return segs | {shift_yor(merge_pieces(s)) for s in segs}


def agreement(zem: list[ZemAnalysis], trm: set[str]) -> list[str]:
    """Segmentations both analyzers produce, sorted (most boundaries first, then text)."""
    common = {a.seg for a in zem} & normalize_trmorph(trm)
    return sorted(common, key=lambda s: (-s.count("-"), s))


def seg_to_offsets(seg: str) -> list[int]:
    """'kitab-ım-dan' -> [5, 7]."""
    pos, out = 0, []
    for part in seg.split("-")[:-1]:
        pos += len(part)
        out.append(pos)
    return out
