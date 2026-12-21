"""Single-rule violations of a realized word for TR-MORPH Faz 2 G1 (PHASE2_PROTOCOL.md §2).

Each function switches off exactly one rule of ``trmorph_phon.realize`` and returns the
violated surface form, or None if the rule did not apply to this word. Validity (not attested,
no Zemberek analysis) is checked by the builder, not here.

  UU  backness harmony: vowels of the last harmonizing suffix get the wrong backness
  YU  rounding harmony: I-vowels of the last suffix containing I get the wrong rounding
  SB  D/C assimilation: the last devoiced t/ç of a suffix stays voiced (kitapda)
  YM  root-final voicing not applied (kitapı)
  KH  first buffer consonant (y, n, s) dropped (arabaı)
  UD  root vowel drop not applied (burunu)
  ES  first pair of adjacent inflectional suffixes swapped, then realized regularly
"""

from __future__ import annotations

from trmorph_phon import SUFFIXES, Realization, Root, realize

TYPES = ("UU", "YU", "SB", "YM", "KH", "UD", "ES")
_BACKNESS = str.maketrans("aeıioöuü", "eaiıöoüu")
_ROUNDING = str.maketrans("ıuiü", "uıüi")
_DEVOICED = {"t": "d", "ç": "c"}


def _with(real: Realization, i: int, surface: str) -> str:
    parts = list(real.surfaces)
    parts[i] = surface
    return "".join(parts)


def _last_with(real: Realization, chars: str) -> int | None:
    idx = [i for i in range(1, len(real.surfaces)) if any(c in real.templates[i] for c in chars)]
    return idx[-1] if idx else None


def _flip(real: Realization, chars: str, table: dict) -> str | None:
    i = _last_with(real, chars)
    if i is None:
        return None
    tmpl, surf = real.templates[i], real.surfaces[i]
    new = "".join(s.translate(table) if t in chars else s for t, s in zip(tmpl, surf,
                                                                        strict=True))
    return _with(real, i, new) if new != surf else None


def uu(root: Root, chain: list[str], real: Realization) -> str | None:
    """Wrong backness on the last suffix with A or I."""
    return _flip(real, "AI", _BACKNESS)


def yu(root: Root, chain: list[str], real: Realization) -> str | None:
    """Wrong rounding on the I-vowels of the last suffix with I."""
    return _flip(real, "I", _ROUNDING)


def sb(root: Root, chain: list[str], real: Realization) -> str | None:
    """Last suffix whose D/C was devoiced keeps the voiced consonant."""
    for i in range(len(real.surfaces) - 1, 0, -1):
        tmpl, surf = real.templates[i], real.surfaces[i]
        hits = [k for k, t in enumerate(tmpl) if t in "DC" and surf[k] in _DEVOICED]
        if hits:
            k = hits[-1]
            return _with(real, i, surf[:k] + _DEVOICED[surf[k]] + surf[k + 1:])
    return None


def ym(root: Root, chain: list[str], real: Realization) -> str | None:
    """Root voicing not applied (only roots whose surface differs by the final consonant)."""
    if not root.voicing or root.doubling or root.vowel_drop or real.surfaces[0] == root.stem:
        return None
    return _with(real, 0, root.stem)


def kh(root: Root, chain: list[str], real: Realization) -> str | None:
    """First buffer consonant dropped."""
    for i in range(1, len(real.surfaces)):
        if real.buffers[i] and len(real.surfaces[i]) > 1:
            return _with(real, i, real.surfaces[i][1:])
    return None


def ud(root: Root, chain: list[str], real: Realization) -> str | None:
    """Root vowel drop not applied."""
    if not root.vowel_drop or real.surfaces[0] == root.stem:
        return None
    return _with(real, 0, root.stem)


def es(root: Root, chain: list[str], real: Realization) -> str | None:
    """First adjacent pair of inflectional suffixes in swapped order."""
    for i in range(len(chain) - 1):
        a, b = SUFFIXES[chain[i]], SUFFIXES[chain[i + 1]]
        if a.kind == b.kind == "inflectional":
            swapped = chain[:i] + [chain[i + 1], chain[i]] + chain[i + 2:]
            word = realize(root, swapped).word
            return word if word != real.word else None
    return None


VIOLATE = {"UU": uu, "YU": yu, "SB": sb, "YM": ym, "KH": kh, "UD": ud, "ES": es}


def violations(root: Root, chain: list[str]) -> tuple[Realization, dict[str, str]]:
    """The correct realization and every applicable violated form, by type."""
    real = realize(root, chain)
    out = {}
    for t, fn in VIOLATE.items():
        w = fn(root, chain, real)
        if w is not None and w != real.word:
            out[t] = w
    return real, out
