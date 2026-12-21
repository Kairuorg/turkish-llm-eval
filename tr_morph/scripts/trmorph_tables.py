"""Descriptive tables with family-bootstrap intervals for the TR-MORPH v1 main report.

Implements the parts of EXPERIMENT_PROTOCOL.md §5/§8 and METRIC_DEFINITIONS.md §3.9/§5 that the
frozen code does not: 95% intervals in every cell, controlled analyses (length, morpheme count,
frequency band, ambiguity), the word-F1 linear model, real/nonce pair differences, a
MorphScore-compatible stem measure and the BPE merge-rank proxy. All per-word numbers come from
the frozen ``trmorph_metrics.score_word``; nothing here redefines a metric.

Bootstrap: families resampled with replacement, B = 10 000; resampling indices drawn with
``random.Random(2026).choices`` (the pre-registered RNG), sums weighted with numpy.
MorphScore-compatible: among words with a suffix (r(w) < n) and ≥ 2 tokens, the share whose
token boundaries include r(w) (Arnett & Bergen 2025 count only multi-token words).

Usage (offline container with numpy):
  python3 trmorph_tables.py OUT.json ROWS.jsonl BILGE_TOKENIZER.json QWEN3_TOKENIZER.json
          DATASET.json [DATASET.json ...]
"""

from __future__ import annotations

import json
import random
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from trmorph_metrics import score_word
from trmorph_report import TOKENIZERS, load_rows, word_input

B, SEED = 10_000, 2026
SUMS = ("tp", "nt", "ng", "esm", "words", "tokens", "morphemes", "merging", "frag_sum",
        "frag_n", "f1_sum", "ms_elig", "ms_hit", "nosplit")


def length_bin(n: int) -> str:
    return "≤5" if n <= 5 else "6–9" if n <= 9 else "10–14" if n <= 14 else "≥15"


def morph_bin(k: int) -> str:
    return str(k) if k < 5 else "≥5"


def word_sums(score, item: dict, bounds: frozenset[int]) -> np.ndarray:
    """Additive per-word counts (``SUMS`` order)."""
    frag = [*score.frag_root, *score.frag_suffix]
    r, n = item["root_surface_length"], len(item["surface_form"])
    elig = r < n and score.n_tokens >= 2
    return np.array([score.tp, score.n_t, score.n_g, score.esm, 1, score.n_tokens,
                     score.n_morphemes, score.merging_tokens, sum(frag), len(frag), score.f1,
                     elig, elig and r in bounds, score.n_t == 0], dtype=float)


def metrics(v: np.ndarray) -> dict[str, float]:
    """Ratios from summed counts (NaN when undefined)."""
    s = dict(zip(SUMS, v, strict=True))

    def r(a, b):
        return s[a] / s[b] if s[b] else float("nan")

    bp, br = r("tp", "nt"), r("tp", "ng")
    bf1 = 0.0 if br == 0 else (2 * bp * br / (bp + br) if bp == bp and br == br else float("nan"))
    return {"bp": bp, "br": br, "bf1": bf1, "bf1_macro": r("f1_sum", "words"),
            "esm": r("esm", "words"), "tf_morpheme": r("tokens", "morphemes"),
            "cmr": r("merging", "tokens"), "mf": r("frag_sum", "frag_n"),
            "morphscore": r("ms_hit", "ms_elig"), "no_split": r("nosplit", "words"),
            "n_words": s["words"]}


def groups_of(item: dict) -> list[str]:
    """Group keys an item contributes to."""
    tier = item["gold_tier"][0]
    keys = ["ALL", f"cat={item['category']}", f"len={length_bin(len(item['surface_form']))}",
            f"morph={morph_bin(item['n_morphemes'])}", f"freq={item['frequency_band']}",
            f"ambig={item['ambiguity']}"]
    return [f"{tier}|{k}" for k in keys]


def resample_weights(n_fam: int) -> np.ndarray:
    """B × n_fam family multiplicities from the pre-registered RNG."""
    rng = random.Random(SEED)  # noqa: S311 - statistical resampling, not security
    w = np.zeros((B, n_fam), dtype=np.float32)
    for b in range(B):
        w[b] = np.bincount(rng.choices(range(n_fam), k=n_fam), minlength=n_fam)
    return w


def cells(items, rows, cond: str = "C2") -> dict:
    """Point and 95% interval of every metric for every (tier|group, tokenizer)."""
    fams = sorted({i["family_id"] for i in items})
    fidx = {f: k for k, f in enumerate(fams)}
    keys = sorted({g for i in items for g in groups_of(i)})
    kidx = {k: j for j, k in enumerate(keys)}
    tensor = np.zeros((len(TOKENIZERS), len(fams), len(keys), len(SUMS)))
    for t, tok in enumerate(TOKENIZERS):
        for it in items:
            bounds = frozenset(rows[(it["sample_id"], tok, cond)]["boundaries"])
            v = word_sums(score_word(bounds, word_input(it)), it, bounds)
            for g in groups_of(it):
                tensor[t, fidx[it["family_id"]], kidx[g]] += v
    w = resample_weights(len(fams))
    out: dict = {}
    for t, tok in enumerate(TOKENIZERS):
        flat = tensor[t].reshape(len(fams), -1)
        reps = (w @ flat).reshape(B, len(keys), len(SUMS))
        point = flat.sum(axis=0).reshape(len(keys), len(SUMS))
        for j, key in enumerate(keys):
            pm = metrics(point[j])
            rep = [metrics(reps[b, j]) for b in range(0, B)]
            out.setdefault(key, {})[tok] = {m: _ci(pm[m], [x[m] for x in rep]) for m in pm}
    return out


def _ci(point: float, reps: list[float]) -> dict[str, float]:
    vals = np.array([x for x in reps if x == x])
    if not len(vals):
        return {"point": point, "lo": float("nan"), "hi": float("nan")}
    lo, hi = np.percentile(vals, [2.5, 97.5])  # numpy default = linear, as pre-registered
    return {"point": point, "lo": float(lo), "hi": float(hi)}


def nonce_pairs(items, rows, cond: str = "C2") -> dict:
    """Mean word-F1 difference real − nonce per tokenizer; clusters = the real word's family."""
    by_id = {i["sample_id"]: i for i in items}
    pairs = [(by_id[i["nonce_pair_id"]], i) for i in items
             if i["category"] == "nonce" and i.get("nonce_pair_id") in by_id]
    fams = sorted({r["family_id"] for r, _ in pairs})
    fidx = {f: k for k, f in enumerate(fams)}
    out = {"n_pairs": len(pairs)}
    w = resample_weights(len(fams))
    for tok in TOKENIZERS:
        d = np.zeros((len(fams), 2))
        for real, non in pairs:
            f = [score_word(frozenset(rows[(x["sample_id"], tok, cond)]["boundaries"]),
                            word_input(x)).f1 for x in (real, non)]
            d[fidx[real["family_id"]]] += (f[0] - f[1], 1)
        reps = w @ d
        out[tok] = _ci(d[:, 0].sum() / d[:, 1].sum(), list(reps[:, 0] / reps[:, 1]))
    return out


def linear_model(items, rows, cond: str = "C2") -> dict:
    """OLS of word F1 on tokenizer + length/morpheme/frequency bins; family-bootstrap CIs."""
    levels = {"len": ["≤5", "6–9", "10–14", "≥15"], "morph": ["2", "3", "4", "≥5"],
              "freq": ["high", "mid", "low", "absent"]}
    names = ["intercept", "tok=qwen3"] + [f"{k}={v}" for k, vs in levels.items() for v in vs[1:]]
    use = [i for i in items if i["n_morphemes"] >= 2]
    fams = sorted({i["family_id"] for i in use})
    fidx = {f: k for k, f in enumerate(fams)}
    k = len(names)
    xtx, xty = np.zeros((len(fams), k, k)), np.zeros((len(fams), k))
    for it in use:
        feats = {"len": length_bin(len(it["surface_form"])), "morph": morph_bin(
            it["n_morphemes"]), "freq": it["frequency_band"]}
        for tok in TOKENIZERS:
            x = np.zeros(k)
            x[0], x[1] = 1, tok == "qwen3"
            for key, val in feats.items():
                name = f"{key}={val}"
                if name in names:
                    x[names.index(name)] = 1
            y = score_word(frozenset(rows[(it["sample_id"], tok, cond)]["boundaries"]),
                           word_input(it)).f1
            f = fidx[it["family_id"]]
            xtx[f] += np.outer(x, x)
            xty[f] += x * y
    w = resample_weights(len(fams))
    point = np.linalg.lstsq(xtx.sum(0), xty.sum(0), rcond=None)[0]
    reps = np.array([np.linalg.lstsq(np.tensordot(wb, xtx, 1), wb @ xty, rcond=None)[0]
                     for wb in w])
    return {"n_words": len(use), "reference": "len=≤5, morph=2, freq=high, tok=bilge",
            "coef": {n: _ci(float(point[j]), list(reps[:, j])) for j, n in enumerate(names)}}


def merge_rank(items, rows, tok_paths: dict[str, str], cond: str = "C2") -> dict:
    """Median (IQR) of the highest BPE merge rank among a word's tokens, per category."""
    out = {}
    for tok, path in tok_paths.items():
        merges = json.loads(Path(path).read_text("utf-8"))["model"]["merges"]
        rank = {}
        for r, m in enumerate(merges):
            a, b = m.split(" ", 1) if isinstance(m, str) else m
            rank.setdefault(a + b, r)
        by_cat = defaultdict(list)
        for it in items:
            toks = [t[2] for t in rows[(it["sample_id"], tok, cond)]["word_tokens"]]
            by_cat[it["category"]].append(max(rank.get(t, -1) for t in toks))
        out[tok] = {c: {"median": float(np.median(v)), "q1": float(np.percentile(v, 25)),
                        "q3": float(np.percentile(v, 75)), "n": len(v)}
                    for c, v in sorted(by_cat.items())}
    return out


def main(argv: list[str]) -> int:
    """Write all descriptive tables as JSON."""
    out, rows_p, bilge_tok, qwen_tok, *datasets = argv
    rows = load_rows(Path(rows_p))
    items = [it for d in datasets for it in json.loads(Path(d).read_text("utf-8"))["items"]]
    main_items = [i for i in items if i["gold_tier"] != "C_human"]
    res = {
        "cells_C2": cells(items, rows),
        "nonce_pairs_C2": nonce_pairs(main_items, rows),
        "linear_model_tierA_C2": linear_model(
            [i for i in main_items if i["gold_tier"] == "A_constructed"], rows),
        "merge_rank_C2": merge_rank(main_items, rows, {"bilge": bilge_tok, "qwen3": qwen_tok}),
    }
    Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1) + "\n", "utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
