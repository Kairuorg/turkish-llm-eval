"""Schema item construction for TR-MORPH v1 (schema/tr_morph_v1.schema.json)."""

from __future__ import annotations

import datetime as dt

from trmorph_analyzers import ZemAnalysis, seg_to_offsets
from trmorph_generate import difficulty, features, morphemes
from trmorph_layers import (
    band,
    category_from_morphemes,
    matching_analysis,
    seg_alternatives,
    zem_morphemes,
)
from trmorph_phon import SUFFIXES, buffer_alternative

GUIDELINE = "EXPERIMENT_PROTOCOL.md §4.1 @ 0dfd704"
FREQ_SOURCE = "trwiki-20261201 pages-articles, own count (trmorph_freq.py)"
LICENSES = {"constructed": "CC BY-SA 4.0 (set)", "nonce_generator": "CC BY-SA 4.0 (set)",
            "ecerkmen_270": "MIT"}
_GLOSS_FEATS = {s.gloss: s.feats for s in SUFFIXES.values() if s.feats}


def lemma_of(zem: list[ZemAnalysis], seg: str) -> str:
    """Dictionary lemma of the analysis matching ``seg`` (else the first analysis, else seg)."""
    a = matching_analysis(zem, seg) or (zem[0] if zem else None)
    return a.lemma.lower() if a and a.lemma else seg.split("-")[0]


def _freq(word: str, ctx: dict) -> dict:
    pm = round(ctx["pm"](word), 4)
    return {"frequency": pm, "frequency_band": band(pm), "frequency_source": FREQ_SOURCE}


def _zem_feats(morphs: list[dict]) -> str:
    last_der = max((i for i, m in enumerate(morphs) if m["type"] == "derivational"), default=0)
    feats: dict[str, str] = {}
    for m in morphs[last_der:]:
        for kv in filter(None, _GLOSS_FEATS.get(m.get("gloss", ""), "").split("|")):
            k, _, v = kv.partition("=")
            feats[k] = v
    return "|".join(f"{k}={v}" for k, v in sorted(feats.items())) or "_"


def item_a(form, ctx: dict, nonce: tuple | None = None) -> dict:
    """Layer A item from (root, realization, category, secondary, agreed) or a nonce triple."""
    root, real, cat, sec, agreed = form
    if nonce is not None:
        root, surfaces = nonce
        real = type(real)(surfaces, real.sids, real.changes, real.buffers)
        cat, sec, agreed = "nonce", [form[2]], ["-".join(surfaces)]
    seg = "-".join(real.surfaces)
    alts = seg_alternatives(seg, agreed)
    buf = buffer_alternative(real)
    if buf is not None:
        alts.append({"offsets": buf, "reason": "buffer_attachment"})
    ambiguous = len(agreed) > 1
    n = len(real.surfaces)
    item = {
        "surface_form": real.word, "lemma": root.lemma,
        "family_id": ("nonce-" if nonce else "fam-") + root.lemma,
        "morphemes": morphemes(real), "surface_boundary_offsets": seg_to_offsets(seg),
        "root_surface_length": len(real.surfaces[0]),
        "morphological_features": features(real.sids[1:]),
        "category": cat, "secondary_categories": sec,
        "difficulty": difficulty(n, real.changes, ambiguous), "n_morphemes": n,
        "reference_source": {"origin": "nonce_generator" if nonce else "constructed",
                             "license": LICENSES["constructed"],
                             "trmorph_segmentation": None if nonce else seg,
                             "zemberek_segmentation": None if nonce else seg,
                             "analyzers_agree": None if nonce else True},
        "annotation_status": "constructed", "ambiguity": ambiguous, "lexicalized": False,
        "alternative_valid_segmentations": alts, "gold_tier": "A_constructed",
        "nonce_pair_id": None,
    }
    item.update({"frequency": 0.0, "frequency_band": "absent", "frequency_source": FREQ_SOURCE}
                if nonce else _freq(real.word, ctx))
    return item


def item_b(row, category: str, ctx: dict) -> dict:
    """Layer B item from (word, origin, zem analyses, agreed segmentations, trmorph set)."""
    word, origin, zem, agreed, trm = row
    seg = agreed[0]
    a = matching_analysis(zem, seg)
    morphs = zem_morphemes(a) if a else [{"surface": word, "type": "root"}]
    if "-".join(m["surface"] for m in morphs) != seg:
        morphs = [{"surface": p, "type": "root" if i == 0 else "inflectional"}
                  for i, p in enumerate(seg.split("-"))]
    n = len(morphs)
    item = {
        "surface_form": word, "lemma": lemma_of(zem, seg),
        "family_id": "fam-" + lemma_of(zem, seg), "morphemes": morphs,
        "surface_boundary_offsets": seg_to_offsets(seg),
        "root_surface_length": len(seg.split("-")[0]),
        "morphological_features": _zem_feats(morphs), "category": category,
        "secondary_categories": [], "difficulty": difficulty(n, 0, len(agreed) > 1),
        "n_morphemes": n,
        "reference_source": {"origin": origin, "license": "CC BY-SA 4.0",
                             "trmorph_segmentation": seg, "zemberek_segmentation": seg,
                             "analyzers_agree": True},
        "annotation_status": "analyzers_agree", "ambiguity": len(agreed) > 1,
        "lexicalized": False, "alternative_valid_segmentations": seg_alternatives(seg, agreed),
        "gold_tier": "B_analyzer_agreement", "nonce_pair_id": None,
    }
    item.update(_freq(word, ctx))
    return item


def _doc(split: str, rows: list[dict], prefix: str) -> dict:
    for i, row in enumerate(rows, 1):
        row["sample_id"] = f"trm-{prefix}-{i:04d}"
    return {"dataset": "tr_morph", "version": "v1", "split": split,
            "guideline_version": GUIDELINE, "created_at": dt.date.today().isoformat(),
            "items": rows}


def assemble(split, chosen, nonce, b_low, b_ctl, ctx) -> dict:
    """One split document; nonce items are linked to their real pairs both ways."""
    rows = [item_a(f, ctx) for f in chosen]
    index = {id(f): i for i, f in enumerate(chosen)}
    pairs = []
    for form, nroot, surfaces in nonce:
        rows.append(item_a(form, ctx, nonce=(nroot, surfaces)))
        pairs.append((index[id(form)], len(rows) - 1))
    rows += [item_b(r, "low_frequency", ctx) for r in b_low]
    rows += [item_b(r, "control", ctx) for r in b_ctl]
    doc = _doc(split, rows, split)
    for real_i, nonce_i in pairs:
        rows[real_i]["nonce_pair_id"] = rows[nonce_i]["sample_id"]
        rows[nonce_i]["nonce_pair_id"] = rows[real_i]["sample_id"]
    return doc


def assemble_c(ext, zem, trm, ctx) -> dict:
    """Layer C document (ecerkmen 270); gold unchanged, analyzer outputs recorded."""
    rows = []
    for word, seg in ext:
        agreed = sorted({a.seg for a in zem[word]} & trm[word], key=lambda s: (-s.count("-"), s))
        morphs = [{"surface": p, "type": "root" if i == 0 else "inflectional"}
                  for i, p in enumerate(seg.split("-"))]
        a = matching_analysis(zem[word], seg)
        if a:
            zm = zem_morphemes(a)
            if [m["surface"] for m in zm] == seg.split("-"):
                morphs = zm
        row = {
            "surface_form": word, "lemma": lemma_of(zem[word], seg),
            "family_id": "ext-" + lemma_of(zem[word], seg), "morphemes": morphs,
            "surface_boundary_offsets": seg_to_offsets(seg),
            "root_surface_length": len(seg.split("-")[0]),
            "morphological_features": _zem_feats(morphs),
            "category": category_from_morphemes(morphs), "secondary_categories": [],
            "difficulty": difficulty(len(morphs), 0, False), "n_morphemes": len(morphs),
            "reference_source": {"origin": "ecerkmen_270", "license": "MIT",
                                 "trmorph_segmentation": agreed[0] if agreed else None,
                                 "zemberek_segmentation": agreed[0] if agreed else None,
                                 "analyzers_agree": bool(agreed)},
            "annotation_status": "human_external", "ambiguity": False, "lexicalized": False,
            "alternative_valid_segmentations": [], "gold_tier": "C_human",
            "nonce_pair_id": None, "adjudication_note": "pipeline: " + " | ".join(agreed),
        }
        row.update(_freq(word, ctx))
        rows.append(row)
    return _doc("main", rows, "ext")
