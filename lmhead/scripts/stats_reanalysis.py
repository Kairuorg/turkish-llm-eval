"""Prompt-level cluster bootstrap re-analysis of H2 and Q1 results (pure Python, no model load).

H2 per-position arrays are concatenated in prompt order (see lmhead_isolate.py: per_position,
n_tokens). Positions inside one prompt are not independent, so every interval here resamples
whole prompts. Ratios are computed on the same resample (paired). Cross-model comparisons pair
prompts by id (both models saw the same 39 prompt texts).

Usage:
    python3 scripts/local_models/stats_reanalysis.py \
        --h2-dir REPORTS/q --q1-dir REPORTS/q1 --out stats.json
"""

from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path

SEED = 2026
B = 2000
MODELS = ("bilge", "qwen3")
H2_VARIANTS = ("V3", "V4", "V5", "V8", "V9")
H2_RATIOS = {
    "V9/V8 (FP32 lm_head kazancı)": ("V9", "V8"),
    "V3/V9 (çıktı yuvarlaması oranı)": ("V3", "V9"),
    "V8/V9 (gövde oranı)": ("V8", "V9"),
    "V3/V4 (kayma düşülünce azalma)": ("V3", "V4"),
    "V9/V4": ("V9", "V4"),
}
Q1_PAIRS = ("gguf_bf16_vs_hf_fp32", "gguf_q8_0_vs_hf_fp32", "gguf_q8_0_vs_gguf_bf16")


def split_clusters(values: list, sizes: list[int]) -> list[list]:
    """Split a concatenated per-position list into per-prompt lists."""
    out, i = [], 0
    for n in sizes:
        out.append(values[i : i + n])
        i += n
    if i != len(values):
        raise ValueError(f"cluster sizes sum {i} != {len(values)}")
    return out


def load_h2(path: Path) -> dict:
    """Return per-prompt sums of KL and flip counts per variant, plus token counts."""
    rep = json.loads(path.read_text())
    sizes = rep["n_tokens"]
    clusters: dict = {"n": sizes, "ids": rep["ids"]}
    for v in H2_VARIANTS:
        pp = rep["per_position"][v]
        kl = split_clusters(pp["kl"], sizes)
        t1 = split_clusters(pp["top1"], sizes)
        clusters[v] = {"kl": [sum(c) for c in kl], "flip": [sum(1 for x in c if not x) for c in t1]}
    clusters["reported"] = rep["variants_all_positions"]
    return clusters


def percentile(xs: list[float], q: float) -> float:
    """Linear-interpolated percentile of a list (q in [0, 1])."""
    s = sorted(xs)
    pos = q * (len(s) - 1)
    lo, hi = math.floor(pos), math.ceil(pos)
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def resample_indices(rng: random.Random, n_clusters: int) -> list[int]:
    """Draw prompt indices with replacement."""
    return [rng.randrange(n_clusters) for _ in range(n_clusters)]


def ci(stats: list[float]) -> tuple[float, float]:
    """Percentile 95% interval."""
    return percentile(stats, 0.025), percentile(stats, 0.975)


def h2_point(c: dict, idx: list[int]) -> dict[str, float]:
    """Token-weighted mean KL and flip rate per variant over the chosen prompts."""
    ntok = sum(c["n"][i] for i in idx)
    out = {}
    for v in H2_VARIANTS:
        out[f"kl_{v}"] = sum(c[v]["kl"][i] for i in idx) / ntok
        out[f"flip_{v}"] = sum(c[v]["flip"][i] for i in idx) / ntok
    for name, (a, b) in H2_RATIOS.items():
        out[name] = out[f"kl_{a}"] / out[f"kl_{b}"]
    return out


def bootstrap(point_fn, n_clusters: int, rng: random.Random) -> dict[str, list[float]]:
    """Run B cluster resamples of point_fn and collect each statistic."""
    draws: dict[str, list[float]] = {}
    for _ in range(B):
        for k, v in point_fn(resample_indices(rng, n_clusters)).items():
            draws.setdefault(k, []).append(v)
    return draws


def summarize(point: dict[str, float], draws: dict[str, list[float]]) -> dict:
    """Attach percentile CIs to point estimates."""
    return {k: {"est": v, "ci95": ci(draws[k])} for k, v in point.items()}


def analyze_h2(h2_dir: Path, rng: random.Random) -> dict:
    """Per-model H2 bootstrap plus paired cross-model V9 and V8 ratios."""
    data = {m: load_h2(h2_dir / f"h2_{m}.json") for m in MODELS}
    if data["bilge"]["ids"] != data["qwen3"]["ids"]:
        raise ValueError("H2 prompt ids differ between models")
    out = {}
    for m, c in data.items():
        full = list(range(len(c["n"])))
        point = h2_point(c, full)
        for v in H2_VARIANTS:
            rep_kl = c["reported"][v]["kl_mean"]
            if not math.isclose(point[f"kl_{v}"], rep_kl, rel_tol=1e-6):
                raise ValueError(f"{m} {v}: recomputed {point[f'kl_{v}']} != reported {rep_kl}")
        out[m] = summarize(point, bootstrap(lambda idx, c=c: h2_point(c, idx), len(full), rng))
        out[m]["n_prompts"], out[m]["n_tokens"] = len(full), sum(c["n"])
    b, q = data["bilge"], data["qwen3"]

    def cross(idx: list[int]) -> dict[str, float]:
        pb, pq = h2_point(b, idx), h2_point(q, idx)
        return {"V9 Bilge/Qwen3": pb["kl_V9"] / pq["kl_V9"],
                "V8 Qwen3/Bilge": pq["kl_V8"] / pb["kl_V8"]}

    full = list(range(len(b["n"])))
    out["cross"] = summarize(cross(full), bootstrap(cross, len(full), rng))
    return out


def wilson(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    """Wilson 95% interval for a proportion."""
    p = k / n
    den = 1 + z * z / n
    mid = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return mid - half, mid + half


def analyze_q1(q1_dir: Path, rng: random.Random) -> dict:
    """Q1 (last position, one value per prompt): mean KL bootstrap, top-1 Wilson, paired ratio."""
    reps = {m: json.loads((q1_dir / f"q1_analysis_noLO_{m}.json").read_text()) for m in MODELS}
    out: dict = {}
    for pair in Q1_PAIRS:
        rows = {m: reps[m]["pairs"][pair]["rows"] for m in MODELS}
        if [r["id"] for r in rows["bilge"]] != [r["id"] for r in rows["qwen3"]]:
            raise ValueError(f"Q1 {pair}: prompt ids differ")
        kl = {m: [r["kl"] for r in rows[m]] for m in MODELS}
        n = len(kl["bilge"])

        def point(idx: list[int], kl=kl, n=n) -> dict[str, float]:
            mb = sum(kl["bilge"][i] for i in idx) / n
            mq = sum(kl["qwen3"][i] for i in idx) / n
            return {"kl_bilge": mb, "kl_qwen3": mq, "Qwen3/Bilge": mq / mb}

        res = summarize(point(list(range(n))), bootstrap(point, n, rng))
        for m in MODELS:
            k = sum(1 for r in rows[m] if r["top1_equal"])
            res[f"top1_{m}"] = {"est": k / n, "k": k, "n": n, "ci95": wilson(k, n)}
            if not math.isclose(res[f"kl_{m}"]["est"], reps[m]["pairs"][pair]["kl_mean"],
                                rel_tol=1e-9):
                raise ValueError(f"Q1 {pair} {m}: kl_mean mismatch")
        out[pair] = res
    return out


def main() -> None:
    """Run both analyses and write JSON."""
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--h2-dir", type=Path, required=True)
    ap.add_argument("--q1-dir", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    rng = random.Random(SEED)  # noqa: S311 - statistical resampling, not security
    res = {"seed": SEED, "B": B, "method": "prompt-level cluster bootstrap, percentile 95%",
           "h2": analyze_h2(a.h2_dir, rng), "q1": analyze_q1(a.q1_dir, rng)}
    a.out.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
