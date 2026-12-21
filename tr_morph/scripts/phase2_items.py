"""Item records, G2 labels and the fixed few-shot block for TR-MORPH Faz 2 (PHASE2_PROTOCOL §2)."""

from __future__ import annotations

from trmorph_layers import band

LABELS = {
    "PL": "çoğul", "P1SG": "1. tekil iyelik", "P2SG": "2. tekil iyelik",
    "P3SG": "3. tekil iyelik", "P1PL": "1. çoğul iyelik", "P2PL": "2. çoğul iyelik",
    "ACC": "belirtme", "DAT": "yönelme", "LOC": "bulunma", "ABL": "ayrılma", "GEN": "ilgi",
    "INS": "vasıta", "NEG": "olumsuz", "IMPOT": "yetersizlik", "PAST": "görülen geçmiş",
    "EVID": "öğrenilen geçmiş", "PROG": "şimdiki zaman", "FUT": "gelecek zaman",
    "AOR": "geniş zaman", "NECES": "gereklilik", "COND": "şart", "A1SG": "1. tekil kişi",
    "A2SG": "2. tekil kişi", "A1PL": "1. çoğul kişi", "A2PL": "2. çoğul kişi",
    "A3PL": "3. çoğul kişi",
}
# Fixed before any data (Ek 2): four real words, nominal and verbal; their roots are excluded.
SHOTS = [("ev", ["PL", "LOC"], "evlerde"), ("kitap", ["P1SG", "ABL"], "kitabımdan"),
         ("gel", ["PAST", "A1PL"], "geldik"), ("okul", ["P3SG", "DAT"], "okuluna")]
G2_SHOT_ROOTS = {"ev", "kitap", "gelmek", "okul"}


def labels_for(chain: list[str]) -> list[str] | None:
    """Turkish labels of an all-inflectional chain, else None."""
    if not all(s in LABELS for s in chain):
        return None
    return [LABELS[s] for s in chain]


def g2_line(stem: str, chain: list[str]) -> str:
    """``stem + label + label = `` (the prompt line before the answer)."""
    return " + ".join([stem, *labels_for(chain)]) + " ="


def shots_text() -> str:
    """The fixed 4-shot block, one example per line."""
    return "".join(f"{g2_line(s, c)} {w}\n" for s, c, w in SHOTS)


def g1_item(split: str, i: int, kind: str, c, family: str, pm) -> dict:
    """G1 record from a (root, chain, real, vtype, wrong) candidate."""
    root, chain, real, vtype, wrong = c
    return {"id": f"p2-{split}-g1-{i:04d}", "family_id": family, "vtype": vtype,
            "root_type": kind, "lemma": root.lemma, "stem": root.stem, "pos": root.pos,
            "chain": chain, "correct": real.word, "wrong": wrong,
            "correct_seg": "-".join(real.surfaces),
            "frequency_band": band(pm(real.word)) if kind == "real" else "absent"}


def g2_item(split: str, i: int, kind: str, c, family: str) -> dict:
    """G2 record: prompt line and target."""
    root, chain, real, _, _ = c
    return {"id": f"p2-{split}-g2-{i:04d}", "family_id": family, "root_type": kind,
            "stem": root.stem, "pos": root.pos, "chain": chain, "line": g2_line(root.stem, chain),
            "target": real.word}
