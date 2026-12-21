"""TR-MORPH v1 results from scored rows (EXPERIMENT_PROTOCOL.md §7–8).

Uses only the frozen metric/statistics code (trmorph_metrics, trmorph_stats). Results are kept
per gold tier and never pooled across tiers. The pilot gate (§7) is evaluated by
``pilot_checks``.

Usage: python3 trmorph_report.py OUT.json ROWS.jsonl ROWS_RERUN.jsonl BUILD_REPORT.json
       DATASET.json [DATASET.json ...]
"""

from __future__ import annotations

import hashlib
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

from trmorph_metrics import WordInput, aggregate, rsc, score_word
from trmorph_nonce import _byte_encoder
from trmorph_stats import paired_bootstrap

TOKENIZERS = ("bilge", "qwen3")
CONDITIONS = ("C1", "C2", "C3", "C4", "NFD")
_DECODE = {c: b for b, c in _byte_encoder().items()}


def word_input(item: dict, primary_only: bool = False) -> WordInput:
    """Gold side of one item for the metric code."""
    golds = [frozenset(item["surface_boundary_offsets"])]
    if not primary_only:
        golds += [frozenset(a["offsets"]) for a in item["alternative_valid_segmentations"]]
    return WordInput(text=item["surface_form"], golds=tuple(golds),
                     root_len=item["root_surface_length"], category=item["category"],
                     family=item["family_id"], root_form=item["morphemes"][0]["surface"])


def load_rows(path: Path) -> dict[tuple[str, str, str], dict]:
    """(sample_id, tokenizer, condition) -> row."""
    rows = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        rows[(r["sample_id"], r["tokenizer"], r["condition"])] = r
    return rows


def evaluate(items: list[dict], rows: dict, tok: str, cond: str, primary_only=False) -> dict:
    """Aggregate metrics, RSC and diagnostics for one tokenizer and condition."""
    pairs, diag = [], defaultdict(int)
    for it in items:
        r = rows.get((it["sample_id"], tok, cond))
        if r is None:
            continue
        w = word_input(it, primary_only)
        pairs.append((w, score_word(frozenset(r["boundaries"]), w, primary_only)))
        diag["byte_split"] += r["byte_split"]
        diag["excluded_special"] += r["excluded_special"]
        diag["whole_word_one_token"] += r["n_word_tokens"] == 1
    if not pairs:
        return {}
    out = aggregate([s for _, s in pairs])
    out.update(rsc(pairs))
    n = len(pairs)
    out["diagnostics"] = {k: v / n for k, v in diag.items()} | {"n": n}
    return out


def endpoint(items: list[dict], rows: dict, cond: str = "C2") -> dict:
    """Category-macro BF1 Bilge − Qwen3 with the paired family bootstrap (§4)."""
    sa, sb, fams = [], [], []
    for it in items:
        w = word_input(it)
        sa.append(score_word(frozenset(rows[(it["sample_id"], "bilge", cond)]["boundaries"]), w))
        sb.append(score_word(frozenset(rows[(it["sample_id"], "qwen3", cond)]["boundaries"]), w))
        fams.append(it["family_id"])
    return paired_bootstrap(sa, sb, fams)


def condition_agreement(items, rows, tok) -> dict[str, float]:
    """Share of words whose boundaries equal the C2 boundaries, per condition."""
    out = {}
    for cond in CONDITIONS:
        same = [rows[(i["sample_id"], tok, cond)]["boundaries"] ==
                rows[(i["sample_id"], tok, "C2")]["boundaries"]
                for i in items if (i["sample_id"], tok, cond) in rows]
        if same:
            out[cond] = sum(same) / len(same)
    return out


def offset_crosscheck(items, rows, n=50, seed=2026) -> dict[str, int]:
    """§7: in n random words, C2 token bytes rebuild the word and boundaries match offsets."""
    sample = random.Random(seed).sample(items, min(n, len(items)))  # noqa: S311
    ok = {}
    for tok in TOKENIZERS:
        good = 0
        for it in sample:
            r = rows[(it["sample_id"], tok, "C2")]
            text = bytes(_DECODE[c] for t in r["word_tokens"] for c in t[2]).decode("utf-8")
            starts = sorted({s for s, _, _ in r["word_tokens"] if 0 < s < len(it["surface_form"])})
            good += text.removeprefix(" ") == it["surface_form"] and starts == r["boundaries"]
        ok[tok] = good
    return ok | {"n": len(sample)}


def pipeline_vs_human(layer_c: list[dict]) -> dict:
    """Layer B pipeline (analyzer agreement) vs ecerkmen human segmentation (§4.4)."""
    tp = nt = ng = exact = covered = 0
    for it in layer_c:
        seg = it["reference_source"]["zemberek_segmentation"]
        if not seg:
            continue
        covered += 1
        p, pos = set(), 0
        for part in seg.split("-")[:-1]:
            pos += len(part)
            p.add(pos)
        g = set(it["surface_boundary_offsets"])
        tp, nt, ng = tp + len(p & g), nt + len(p), ng + len(g)
        exact += p == g
    prec, rec = tp / nt, tp / ng
    return {"n": len(layer_c), "covered": covered, "boundary_p": prec, "boundary_r": rec,
            "boundary_f1": 2 * prec * rec / (prec + rec), "exact": exact,
            "threshold": 0.95, "passes": 2 * prec * rec / (prec + rec) >= 0.95}


def worst_examples(items, rows, k=5, by="bilge") -> dict[str, list]:
    """Per category the k lowest word-F1 items of tokenizer ``by`` (C2), ties alphabetical."""
    out = defaultdict(list)
    for it in items:
        w = word_input(it)
        f = {t: score_word(frozenset(rows[(it["sample_id"], t, "C2")]["boundaries"]), w).f1
             for t in TOKENIZERS}
        toks = {t: [x[2] for x in rows[(it["sample_id"], t, "C2")]["word_tokens"]]
                for t in TOKENIZERS}
        gold = "-".join(m["surface"] for m in it["morphemes"])
        out[it["category"]].append((f[by], it["surface_form"], gold, f, toks))
    return {c: [{"word": w, "gold": g, "f1": f, "tokens": {t: _show(x) for t, x in tk.items()}}
                for _, w, g, f, tk in sorted(v, key=lambda x: (x[0], x[1]))[:k]]
            for c, v in sorted(out.items())}


def _show(tokens: list[str]) -> str:
    return "|".join(bytes(_DECODE[c] for c in t).decode("utf-8", "replace") for t in tokens)


def main(argv: list[str]) -> int:
    """Write the results JSON (all tiers, all conditions) and pilot checks."""
    out, rows_p, rerun_p, build_p, *datasets = argv
    rows = load_rows(Path(rows_p))
    items = [it for d in datasets for it in json.loads(Path(d).read_text("utf-8"))["items"]]
    tiers = defaultdict(list)
    for it in items:
        tiers[it["gold_tier"]].append(it)
    res: dict = {"tiers": {}, "endpoint_tier_A_C2": endpoint(tiers["A_constructed"], rows)}
    for tier, its in sorted(tiers.items()):
        res["tiers"][tier] = {
            tok: {cond: {"g_star": evaluate(its, rows, tok, cond),
                         "g1_only": evaluate(its, rows, tok, cond, primary_only=True)}
                  for cond in CONDITIONS} | {"condition_agreement":
                                              condition_agreement(its, rows, tok)}
            for tok in TOKENIZERS}
    build = json.loads(Path(build_p).read_text("utf-8"))
    pilot = [i for i in items if i["sample_id"].startswith("trm-pilot")]
    sha = [hashlib.sha256(Path(p).read_bytes()).hexdigest() for p in (rows_p, rerun_p)]
    cats = defaultdict(int)
    for i in pilot:
        cats[i["category"]] += 1
    res["pilot_checks"] = {
        "layer_a_validity": {c: v["rate"] for c, v in build["layer_a_validity"].items()},
        "layer_a_validity_pass": all(v["rate"] >= 0.9 for v in build["layer_a_validity"].values()),
        "pipeline_vs_human": pipeline_vs_human(tiers["C_human"]),
        "determinism": {"sha256": sha, "pass": sha[0] == sha[1]},
        "offset_crosscheck": offset_crosscheck(pilot or items, rows),
        "per_category": dict(sorted(cats.items())),
        "per_category_pass": min(cats.values()) >= 15 if cats else None,
    }
    res["examples_tier_A"] = worst_examples(tiers["A_constructed"], rows)
    res["examples_tier_A_by_qwen3"] = worst_examples(tiers["A_constructed"], rows, by="qwen3")
    Path(out).write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str) + "\n",
                         encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
