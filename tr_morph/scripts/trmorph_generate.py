"""Suffix chains, category rule and item fields for TR-MORPH v1 layer A.

Category rule (fixed before data; first match wins, the others go to secondary_categories):
  complex_chain   ≥ 4 suffixes
  morphophonemic  ≥ 1 counted sound change (trmorph_phon module docstring)
  derivational    contains a derivational suffix
  vowel_harmony   exactly one suffix and it contains A or I
  inflectional    otherwise
Difficulty (RESEARCH_DESIGN.md §4): easy = 2 morphemes and no change; medium = 3–4 morphemes or
one change; hard = ≥ 5 morphemes or ≥ 2 changes or ambiguity.
"""

from __future__ import annotations

from trmorph_phon import SUFFIXES, Realization

NOMINAL = [
    ["PL"], ["GEN"], ["P1SG"], ["LOC"], ["ABL"], ["ACC"], ["DAT"], ["INS"], ["P3SG"],
    ["PL", "LOC"], ["PL", "ACC"], ["PL", "DAT"], ["P1SG", "ABL"], ["P1SG", "LOC"],
    ["P3SG", "ACC"], ["P2SG", "DAT"], ["P1PL", "GEN"], ["P2PL", "INS"], ["P3SG", "LOC"],
    ["LIK"], ["LI"], ["SIZ"], ["CI"], ["DIM"], ["LIK", "PL"], ["LI", "PL"], ["SIZ", "LIK"],
    ["CI", "PL"], ["LOC", "KI"], ["LIK", "ACC"], ["DIM", "P1SG"],
    ["LIK", "PL", "P1PL", "ABL"], ["CI", "PL", "P1SG", "DAT"], ["PL", "P1PL", "LOC", "KI"],
    ["LI", "LIK", "PL", "ACC"], ["DIM", "PL", "P1SG", "LOC"], ["SIZ", "LIK", "PL", "ABL"],
    ["PL", "P2PL", "LOC", "KI"], ["CI", "LIK", "P3SG", "ACC"],
]
ADJ_ONLY = [["LAS", "PAST"], ["LAS", "EVID", "A3PL"], ["LIK", "P1PL", "LOC", "KI"]]
VERBAL = [
    ["PAST"], ["EVID"], ["FUT"], ["PROG"], ["AOR"], ["NECES"], ["COND"],
    ["NEG", "PAST"], ["PAST", "A1SG"], ["PAST", "A1PL"], ["PAST", "A3PL"], ["EVID", "A1SG"],
    ["EVID", "A2PL"], ["FUT", "A1PL"], ["PROG", "A1SG"], ["AOR", "A1PL"], ["NEG", "AOR"],
    ["NEG", "EVID"], ["IMPOT", "PAST"], ["COND", "A1SG"], ["NECES", "A1SG"], ["NEG", "PROG"],
    ["INF"], ["VN_IS"], ["AGT"], ["CAUS", "PAST"], ["PASS", "PAST"], ["PASS", "EVID"],
    ["PART_AN"], ["PART_DIK", "P1SG"], ["AGT", "PL"],
    ["CAUS", "PASS", "PAST", "A3PL"], ["CAUS", "NEG", "PAST", "A1PL"],
    ["PASS", "NEG", "EVID", "A3PL"], ["IMPOT", "FUT", "PL", "P3SG", "ACC"],
    ["PART_DIK", "PL", "P1PL", "ACC"], ["NEG", "PART_DIK", "P1PL", "ABL"],
    ["AGT", "PL", "P1PL", "DAT"], ["PASS", "PART_AN", "PL", "ABL"],
    ["CAUS", "NEG", "PROG", "A1PL"], ["CAUS", "PASS", "NEG", "FUT", "A3PL"],
]


def chains_for(pos: str) -> list[list[str]]:
    """Candidate suffix chains for a root of part of speech ``pos``."""
    if pos == "verb":
        return VERBAL
    return NOMINAL + (ADJ_ONLY if pos == "adj" else [])


def categorize(real: Realization) -> tuple[str, list[str]]:
    """Primary and secondary categories by the module rule."""
    chain = real.sids[1:]
    hits = []
    if len(chain) >= 4:
        hits.append("complex_chain")
    if real.changes >= 1:
        hits.append("morphophonemic")
    if any(SUFFIXES[s].kind == "derivational" for s in chain):
        hits.append("derivational")
    if len(chain) == 1 and any(c in SUFFIXES[chain[0]].template for c in "AI*"):
        hits.append("vowel_harmony")
    if not hits or any(SUFFIXES[s].kind == "inflectional" for s in chain):
        hits.append("inflectional")
    return hits[0], hits[1:]


def difficulty(n_morphemes: int, changes: int, ambiguous: bool) -> str:
    """Difficulty by the RESEARCH_DESIGN.md §4 rule."""
    if n_morphemes >= 5 or changes >= 2 or ambiguous:
        return "hard"
    if n_morphemes >= 3 or changes == 1:
        return "medium"
    return "easy"


def features(chain: tuple[str, ...]) -> str:
    """UD FEATS of the inflection after the last derivational suffix (keys sorted)."""
    last_der = max((i for i, s in enumerate(chain) if SUFFIXES[s].kind == "derivational"),
                   default=-1)
    feats: dict[str, str] = {}
    for sid in chain[last_der:] if last_der >= 0 else chain:
        for kv in filter(None, SUFFIXES[sid].feats.split("|")):
            k, _, v = kv.partition("=")
            feats[k] = v
    return "|".join(f"{k}={v}" for k, v in sorted(feats.items())) or "_"


def morphemes(real: Realization) -> list[dict]:
    """Schema ``morphemes`` list for a realization."""
    out = [{"surface": real.surfaces[0], "type": "root"}]
    for surface, sid in zip(real.surfaces[1:], real.sids[1:], strict=True):
        suf = SUFFIXES[sid]
        out.append({"surface": surface, "type": suf.kind, "canonical": f"-{suf.template}"
                    if suf.template != "*" else sid, "gloss": suf.gloss})
    return out
