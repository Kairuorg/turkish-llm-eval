"""Turkish morphophonology and suffix inventory for TR-MORPH v1 layer A (EXPERIMENT_PROTOCOL §4.2).

This module is the single place where the segmentation rule (§4.1) is encoded:
  * root allomorphs belong to the root (``kitab|ı``, ``burn|u``, ``bekl|iyor``);
  * buffer consonants (y, n, s) belong to the following suffix (``araba|yı``, ``ev|i|nden``);
  * fused suffixes are one morpheme (``-(y)AmA``, ``-(y)IcI``, ``-mAlI``).

Sound changes counted for difficulty (decided before any data): root voicing, root vowel
drop, root doubling, suffix-final k → ğ, stem-vowel deletion before ``-(I)yor`` and D/C
devoicing. Vowel harmony and buffers are regular and not counted.
"""

from __future__ import annotations

from dataclasses import dataclass

VOWELS = set("aeıioöuü")
BACK = set("aıou")
ROUNDED = set("oöuü")
VOICELESS = set("çfhkpsşt")
VOICING = {"p": "b", "ç": "c", "t": "d", "k": "ğ"}


@dataclass(frozen=True)
class Root:
    """A lexicon root with the phonological attributes the generator needs."""

    lemma: str
    stem: str
    pos: str  # "noun", "adj" or "verb"
    voicing: bool = False
    vowel_drop: bool = False
    doubling: bool = False
    inverse: bool = False
    aorist: str | None = None  # "A", "I" or None (default rule)


@dataclass(frozen=True)
class Suffix:
    """One suffix of the inventory. ``template`` uses A, I, D, C and an optional (x) prefix."""

    sid: str
    template: str
    kind: str  # "inflectional" or "derivational"
    gloss: str
    feats: str = ""


_S = [
    Suffix("PL", "lAr", "inflectional", "A3pl", "Number=Plur"),
    Suffix("P1SG", "(I)m", "inflectional", "P1sg", "Number[psor]=Sing|Person[psor]=1"),
    Suffix("P2SG", "(I)n", "inflectional", "P2sg", "Number[psor]=Sing|Person[psor]=2"),
    Suffix("P3SG", "(s)I", "inflectional", "P3sg", "Number[psor]=Sing|Person[psor]=3"),
    Suffix("P1PL", "(I)mIz", "inflectional", "P1pl", "Number[psor]=Plur|Person[psor]=1"),
    Suffix("P2PL", "(I)nIz", "inflectional", "P2pl", "Number[psor]=Plur|Person[psor]=2"),
    Suffix("ACC", "(y)I", "inflectional", "Acc", "Case=Acc"),
    Suffix("DAT", "(y)A", "inflectional", "Dat", "Case=Dat"),
    Suffix("LOC", "DA", "inflectional", "Loc", "Case=Loc"),
    Suffix("ABL", "DAn", "inflectional", "Abl", "Case=Abl"),
    Suffix("GEN", "(n)In", "inflectional", "Gen", "Case=Gen"),
    Suffix("INS", "(y)lA", "inflectional", "Ins", "Case=Ins"),
    Suffix("KI", "ki", "derivational", "Rel"),
    Suffix("LIK", "lIk", "derivational", "Ness"),
    Suffix("LI", "lI", "derivational", "With"),
    Suffix("SIZ", "sIz", "derivational", "Without"),
    Suffix("CI", "CI", "derivational", "Agt"),
    Suffix("DIM", "CIk", "derivational", "Dim"),
    Suffix("LAS", "lAş", "derivational", "Become"),
    Suffix("NEG", "mA", "inflectional", "Neg", "Polarity=Neg"),
    Suffix("IMPOT", "(y)AmA", "inflectional", "Unable", "Polarity=Neg|Mood=Pot"),
    Suffix("PASS", "*", "derivational", "Pass", "Voice=Pass"),
    Suffix("CAUS", "*", "derivational", "Caus", "Voice=Cau"),
    Suffix("PAST", "DI", "inflectional", "Past", "Tense=Past"),
    Suffix("EVID", "mIş", "inflectional", "Narr", "Evident=Nfh"),
    Suffix("PROG", "(I)yor", "inflectional", "Prog1", "Aspect=Prog"),
    Suffix("FUT", "(y)AcAk", "inflectional", "Fut", "Tense=Fut"),
    Suffix("AOR", "*", "inflectional", "Aor", "Aspect=Hab"),
    Suffix("NECES", "mAlI", "inflectional", "Neces", "Mood=Nec"),
    Suffix("COND", "sA", "inflectional", "Desr", "Mood=Des"),
    Suffix("INF", "mAk", "derivational", "Inf1", "VerbForm=Vnoun"),
    Suffix("VN_IS", "(y)Iş", "derivational", "Inf3", "VerbForm=Vnoun"),
    Suffix("AGT", "(y)IcI", "derivational", "Agt"),
    Suffix("PART_DIK", "DIk", "derivational", "PastPart", "VerbForm=Part"),
    Suffix("PART_AN", "(y)An", "derivational", "PresPart", "VerbForm=Part"),
    Suffix("A1SG", "*", "inflectional", "A1sg", "Number=Sing|Person=1"),
    Suffix("A2SG", "*", "inflectional", "A2sg", "Number=Sing|Person=2"),
    Suffix("A1PL", "*", "inflectional", "A1pl", "Number=Plur|Person=1"),
    Suffix("A2PL", "*", "inflectional", "A2pl", "Number=Plur|Person=2"),
    Suffix("A3PL", "lAr", "inflectional", "A3pl", "Number=Plur|Person=3"),
]
SUFFIXES: dict[str, Suffix] = {s.sid: s for s in _S}

_CASE_AFTER_P3 = {"ACC": "nI", "DAT": "nA", "LOC": "nDA", "ABL": "nDAn"}
_PERSON_SHORT = {"A1SG": "m", "A2SG": "n", "A1PL": "k", "A2PL": "nIz"}
_PERSON_LONG = {"A1SG": "(y)Im", "A2SG": "sIn", "A1PL": "(y)Iz", "A2PL": "sInIz"}
_K_SOFTENING = {"LIK", "DIM", "FUT", "PART_DIK"}


def last_vowel(text: str) -> str | None:
    """Return the last vowel of ``text`` or None."""
    for ch in reversed(text):
        if ch in VOWELS:
            return ch
    return None


def vowel_count(text: str) -> int:
    """Number of vowels (syllables) in ``text``."""
    return sum(ch in VOWELS for ch in text)


def harmonize(template: str, base: str | None, front: bool | None = None) -> str:
    """Resolve A and I left to right; each harmonizes with the vowel before it.

    ``front`` overrides the backness of ``base`` (inverse-harmony roots) for the first
    archiphoneme only; later ones follow the suffix's own vowels.
    """
    out = []
    for ch in template:
        if ch in "AI":
            back = (base in BACK) if front is None else not front
            if ch == "A":
                ch = "a" if back else "e"
            else:
                rounded = base in ROUNDED
                ch = ("u" if rounded else "ı") if back else ("ü" if rounded else "i")
            front = None
        if ch in VOWELS:
            base = ch
        out.append(ch)
    return "".join(out)


def _template(sid: str, prev_sid: str | None, stem: str, root: Root) -> str:
    """Pick the template of ``sid`` given its left context."""
    if sid in _CASE_AFTER_P3 and prev_sid == "P3SG":
        return _CASE_AFTER_P3[sid]
    if sid in _PERSON_SHORT:
        return _PERSON_SHORT[sid] if prev_sid in {"PAST", "COND"} else _PERSON_LONG[sid]
    if sid == "PASS":
        return "n" if stem[-1] in VOWELS else ("In" if stem[-1] == "l" else "Il")
    if sid == "CAUS":
        poly = vowel_count(stem) > 1
        return "t" if stem[-1] in VOWELS or (poly and stem[-1] in "lr") else "DIr"
    if sid == "AOR":
        if prev_sid == "NEG":
            return "z"
        if stem[-1] in VOWELS:
            return "r"
        if prev_sid is None and vowel_count(stem) == 1:
            return "Ir" if root.aorist == "I" else "Ar"
        return "Ar" if (prev_sid is None and root.aorist == "A") else "Ir"
    return SUFFIXES[sid].template


def _devoice(template: str, left: str) -> tuple[str, int]:
    """Resolve D/C by the preceding sound; return the template and devoicings counted."""
    out, n = [], 0
    for ch in template:
        if ch in "DC":
            prev = out[-1] if out else left[-1]
            hard = prev in VOICELESS
            n += hard
            ch = ({"D": "t", "C": "ç"} if hard else {"D": "d", "C": "c"})[ch]
        out.append(ch)
    return "".join(out), n


def _resolve(template: str, left: str) -> str:
    """Drop or keep the optional (x) prefix by the left context."""
    if not template.startswith("("):
        return template
    opt, rest = template[1], template[3:]
    ends_vowel = left[-1] in VOWELS
    if opt in VOWELS or opt == "I":
        return rest if ends_vowel else opt + rest
    return opt + rest if ends_vowel else rest


@dataclass(frozen=True)
class Realization:
    """Surface morphemes of a generated word and its counted sound changes."""

    surfaces: tuple[str, ...]
    sids: tuple[str, ...]  # "ROOT" first
    changes: int
    buffers: tuple[bool, ...] = ()  # per morpheme: starts with a buffer consonant (y, n, s)
    templates: tuple[str, ...] = ()  # per morpheme: resolved template before D/C and harmony

    @property
    def word(self) -> str:
        """The surface form."""
        return "".join(self.surfaces)


def realize(root: Root, chain: list[str]) -> Realization:
    """Generate the surface morphemes of ``root`` + ``chain`` (suffix ids).

    Raises:
        KeyError: Unknown suffix id.
    """
    parts = [root.stem]
    buffers = [False]
    templates = [""]
    changes = 0
    prev: str | None = None
    for sid in chain:
        left = "".join(parts)
        raw = _template(sid, prev, left, root)
        tmpl = _resolve(raw, left)
        buffers.append(raw.startswith(("(y)", "(n)", "(s)")) and tmpl[0] == raw[1]
                       or (sid in _CASE_AFTER_P3 and prev == "P3SG"))
        if sid == "PROG" and left[-1] in VOWELS:
            parts[-1] = parts[-1][:-1]  # Reason: bekle+Iyor -> bekl|iyor (Zemberek convention)
            changes += 1
            left = "".join(parts)
            tmpl = "Iyor"
        base = last_vowel(left)
        front = True if (root.inverse and base is not None and last_vowel(root.stem) == base
                         and len(parts) == 1) else None
        templates.append(tmpl)
        tmpl, hard = _devoice(tmpl, left)
        changes += hard
        surface = harmonize(tmpl, base, front)
        if surface[0] in VOWELS:
            parts[-1], c = _soften_left(parts[-1], prev, root, len(parts) == 1)
            changes += c
        parts.append(surface)
        prev = sid
    return Realization(tuple(parts), ("ROOT", *chain), changes, tuple(buffers),
                       tuple(templates))


def _soften_left(left: str, prev: str | None, root: Root, is_root: bool) -> tuple[str, int]:
    """Apply root or suffix-final alternations before a vowel-initial suffix."""
    if is_root:
        if root.doubling:
            return left + left[-1], 1
        if root.vowel_drop and vowel_count(left) > 1:
            lv = max(i for i, ch in enumerate(left) if ch in VOWELS)
            return left[:lv] + left[lv + 1:], 1
        if root.voicing and left[-1] in VOICING:
            soft = "g" if (left[-1] == "k" and left[-2:-1] == "n") else VOICING[left[-1]]
            return left[:-1] + soft, 1
        return left, 0
    if prev in _K_SOFTENING and left.endswith("k"):
        return left[:-1] + "ğ", 1
    return left, 0


def buffer_alternative(real: Realization) -> list[int] | None:
    """Offsets with every buffer consonant attached to the preceding morpheme (§4.1).

    Returns None if the word has no suffix starting with a buffer consonant.
    """
    bounds, pos, moved = [], 0, False
    for i, s in enumerate(real.surfaces[:-1]):
        pos += len(s)
        is_buffer = real.buffers[i + 1] and len(real.surfaces[i + 1]) > 1
        bounds.append(pos + 1 if is_buffer else pos)
        moved |= is_buffer
    return bounds if moved else None
