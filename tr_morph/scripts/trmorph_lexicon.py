"""Root lexicon for TR-MORPH v1 layer A, read from Zemberek's master dictionary (Apache-2.0).

Only plain roots are kept: lower-case Turkish letters without circumflex, noun/adjective or
verb, and no attribute outside ``_ALLOWED``. Voicing defaults follow Zemberek: a polysyllabic
noun/adjective ending in p, ç, t or k voices unless marked NoVoicing; a monosyllabic one voices
only if marked Voicing; a verb voices only if marked Voicing.
"""

from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

from trmorph_phon import VOICING, Root, vowel_count

_ALLOWED = {
    "Voicing", "NoVoicing", "LastVowelDrop", "Doubling", "InverseHarmony", "Aorist_A", "Aorist_I",
}
_WORD = re.compile(r"^[abcçdefgğhıijklmnoöprsştuüvyz]+$")
_LINE = re.compile(r"^(\S+)\s*(?:\[(.*)\])?\s*$")


def parse_line(line: str) -> tuple[str, str | None, set[str]] | None:
    """Parse ``word [P:Pos; A:Attr1, Attr2]``; None for comments or unparsable lines."""
    line = line.strip()
    if not line or line.startswith("#"):
        return None
    m = _LINE.match(line)
    if not m:
        return None
    pos, attrs = None, set()
    for part in (m.group(2) or "").split(";"):
        key, _, val = part.strip().partition(":")
        if key == "P":
            pos = val.strip()
        elif key == "A":
            attrs |= {a.strip() for a in val.split(",") if a.strip()}
        elif key:
            attrs.add("_" + key)  # Reason: any other key (Pr, S, R...) disqualifies the root.
    return m.group(1), pos, attrs


def make_root(word: str, pos: str | None, attrs: set[str]) -> Root | None:
    """Build a Root, or None if the entry is outside the plain-root scope."""
    if not _WORD.match(word) or not attrs <= _ALLOWED:
        return None
    if pos is None and word.endswith(("mek", "mak")):
        stem = word[:-3]
        if len(stem) < 2 or vowel_count(stem) == 0:
            return None
        aor = "A" if "Aorist_A" in attrs else ("I" if "Aorist_I" in attrs else None)
        return Root(word, stem, "verb", voicing="Voicing" in attrs, aorist=aor)
    kind = {None: "noun", "Noun": "noun", "Adj": "adj"}.get(pos)
    if kind is None or len(word) < 2 or vowel_count(word) == 0:
        return None
    default = vowel_count(word) > 1 and word[-1] in VOICING
    voicing = "Voicing" in attrs or (default and "NoVoicing" not in attrs)
    return Root(
        word, word, kind,
        voicing=voicing,
        vowel_drop="LastVowelDrop" in attrs,
        doubling="Doubling" in attrs,
        inverse="InverseHarmony" in attrs,
    )


def is_compound(word: str, nominal: set[str]) -> bool:
    """True if ``word`` splits into two nominal lemmas of ≥ 3 letters each (conservative)."""
    return any(word[:i] in nominal and word[i:] in nominal for i in range(3, len(word) - 2))


def load_roots(path: Path) -> list[Root]:
    """Load plain roots; homographs and nominal compounds (``is_compound``) are dropped."""
    entries = [e for e in (parse_line(x) for x in path.read_text(encoding="utf-8").splitlines())
               if e is not None]
    seen = Counter(w for w, _, _ in entries)
    roots = []
    for word, pos, attrs in entries:
        if seen[word] > 1:
            continue
        root = make_root(word, pos, attrs)
        if root is not None:
            roots.append(root)
    nominal = {r.lemma for r in roots if r.pos != "verb"}
    # Reason: compounds stored as one lexicon entry (büyükbaş) are out of scope (§4.1).
    return [r for r in roots if r.pos == "verb" or not is_compound(r.lemma, nominal)]
