"""H2: isolate the output-layer (lm_head) contribution to HF BF16 logit deviation.

Design: docs/local_models/LMHEAD_ISOLATION_DESIGN.md (approved 2026-12-13). One model load:
an FP32 body pass and a BF16 body pass give the final post-norm hidden states (all positions);
the output layer is then recomputed OFFLINE in variants that change one factor at a time.

    R   float64 h32 x float64 W                          reference, no rounding
    V0  fp32 GEMM                                         fp32 compute error
    V1  h32 x bf16(W)            (fp32 compute)           weight precision
    V2  bf16(h32) x W            (fp32 compute)           input rounding
    V3  bf16(h32 x W)                                     output rounding only
    V4  bf16(z - mean z) + mean z                         output rounding without the offset
    V5  torch bf16 F.linear(bf16(h32), bf16(W))          real CPU operator
    V6  bf16(fp32(bf16 h32 x bf16 W))                     simulation: fp32 accumulate
    V7  bf16 accumulation every 32-wide k block           simulation: bf16 accumulate (last pos)
    V8  h16 x W                  (fp32 compute)           BF16 body only
    V9  torch bf16 F.linear(h16, bf16(W))                 HF BF16 end to end (consistency)

Usage (offline CPU container, torch + transformers):
    python3 lmhead_isolate.py --hf /m/hf/X --prompts /suites/logit_validation.json \
        --threads 6 --out /m/reports/q/h2_bilge.json
"""

from __future__ import annotations

import argparse
import json
import math
import platform
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F  # noqa: N812
from transformers import AutoModelForCausalLM, AutoTokenizer

BF = torch.bfloat16
CHUNK = 192


def bf(x: torch.Tensor) -> torch.Tensor:
    """Round to bfloat16 (round-to-nearest-even) and return float32."""
    return x.to(BF).float()


def body_hidden(model, ids_list: list[torch.Tensor]) -> tuple[list[torch.Tensor], list]:
    """Final post-norm hidden states (all positions) + model's own last-position logits."""
    hs, last_logits = [], []
    with torch.inference_mode():
        for ids in ids_list:
            r = model(ids, output_hidden_states=True, logits_to_keep=1)
            hs.append(r.hidden_states[-1][0].clone())
            last_logits.append(r.logits[0, -1].clone())
    return hs, last_logits


def metrics(ref: torch.Tensor, got: torch.Tensor) -> dict[str, np.ndarray]:
    """Per-row KL(ref||got), centred dlogit sigma, top-1 / top-5 agreement, margin change."""
    ref, got = ref.double(), got.double()
    lp, lq = ref.log_softmax(-1), got.log_softmax(-1)
    kl = (lp.exp() * (lp - lq)).sum(-1)
    d = got - ref
    sig = (d - d.mean(-1, keepdim=True)).std(-1)
    t2 = ref.topk(5, -1).indices
    g5 = got.topk(5, -1).indices
    top1 = t2[:, 0] == g5[:, 0]
    top5 = torch.tensor([len(set(a.tolist()) & set(b.tolist())) / 5 for a, b in zip(t2, g5, strict=False)])
    i1, i2 = t2[:, 0:1], t2[:, 1:2]
    gap_ref = (ref.gather(-1, i1) - ref.gather(-1, i2))[:, 0]
    gap_got = (got.gather(-1, i1) - got.gather(-1, i2))[:, 0]
    return {"kl": kl.numpy(), "sigma": sig.numpy(), "top1": top1.numpy(), "top5": top5.numpy(),
            "gap_ref": gap_ref.numpy(), "dgap": (gap_got - gap_ref).numpy()}


def bf16_accum(h: torch.Tensor, w: torch.Tensor, block: int = 32) -> torch.Tensor:
    """Simulated bf16 accumulation: fp32 partial sums per k block, running sum rounded to bf16."""
    acc = torch.zeros(h.shape[0], w.shape[0])
    for k in range(0, h.shape[1], block):
        acc = bf(acc + h[:, k:k + block] @ w[:, k:k + block].T)
    return acc


def variants(h32: torch.Tensor, h16: torch.Tensor, w32: torch.Tensor,
             w16: torch.Tensor) -> dict[str, torch.Tensor]:
    z32 = h32 @ w32.T
    mu = z32.mean(-1, keepdim=True)
    hb = bf(h32)
    return {
        "V0": z32,
        "V1": h32 @ w16.float().T,
        "V2": hb @ w32.T,
        "V3": bf(z32),
        "V4": bf(z32 - mu) + mu,
        "V5": F.linear(hb.to(BF), w16).float(),
        "V6": bf(hb @ w16.float().T),
        "V8": h16.float() @ w32.T,
        "V9": F.linear(h16, w16).float(),
    }


def ulp_sigma(z: torch.Tensor) -> np.ndarray:
    """Predicted per-row sigma of bf16 output rounding: sqrt(mean(ulp(z)^2 / 12))."""
    e = torch.floor(torch.log2(z.abs().clamp_min(1e-30)))
    ulp = torch.pow(2.0, e - 7)
    return (ulp.pow(2) / 12).mean(-1).sqrt().numpy()


def logit_stats(z: torch.Tensor) -> dict:
    a = z.abs()
    edges = [0, 1, 2, 4, 8, 16, 32, 64, 128, 256, 512, 1e9]
    hist = [int(((a >= lo) & (a < hi)).sum()) for lo, hi in zip(edges[:-1], edges[1:], strict=False)]
    return {"mean": z.mean(-1).numpy(), "std": z.std(-1).numpy(), "max": z.max(-1).values.numpy(),
            "min": z.min(-1).values.numpy(), "abs_hist_edges": edges, "abs_hist": hist}


def op_probe(threads: int) -> dict:
    """Synthetic check of torch CPU bf16 F.linear accumulation behaviour (no model)."""
    g = torch.Generator().manual_seed(0)
    out = {}
    for name, off in (("no_offset", 0.0), ("offset_200", 200.0)):
        h = torch.randn(16, 4096, generator=g)
        w = torch.randn(2048, 4096, generator=g) * 0.02
        h[:, 0] = 1.0
        w[:, 0] += off  # shared component -> every logit shifted by ~off
        hb, wb = bf(h), bf(w)
        exact = (hb.double() @ wb.double().T)
        real = F.linear(hb.to(BF), wb.to(BF)).float().double()
        sim32 = bf(hb @ wb.T).double()
        sim16 = bf16_accum(hb, wb).double()
        out[name] = {
            "mean_abs_logit": float(exact.abs().mean()),
            "real_eq_fp32accum_frac": float((real == sim32).double().mean()),
            "real_eq_bf16accum_frac": float((real == sim16).double().mean()),
            "maxerr_real_vs_exact": float((real - exact).abs().max()),
            "maxerr_fp32accum_vs_exact": float((sim32 - exact).abs().max()),
            "maxerr_bf16accum_vs_exact": float((sim16 - exact).abs().max()),
        }
    out["threads"] = threads
    return out


def summarize(rows: dict[str, list]) -> dict:
    s = {}
    for k, v in rows.items():
        a = np.concatenate(v)
        s[k] = a.tolist() if a.dtype == bool else a.astype(float).tolist()
    return s


def run_offline(h32s, h16s, w32, w16) -> tuple[dict, dict]:
    """All positions, in chunks; R in float64. Returns per-variant per-row metrics + stats."""
    per: dict[str, dict[str, list]] = {}
    extra: dict[str, list] = {"pred_sigma": [], "mean": [], "std": [], "max": [], "min": [],
                              "offset_h_dot_wbar": []}
    hist = None
    wbar = w32.double().mean(0)
    H32, H16 = torch.cat(h32s).float(), torch.cat(h16s)
    for i in range(0, H32.shape[0], CHUNK):
        h32, h16 = H32[i:i + CHUNK], H16[i:i + CHUNK]
        ref = h32.double() @ w32.double().T
        for name, z in variants(h32, h16, w32, w16).items():
            m = metrics(ref, z)
            for mk, mv in m.items():
                per.setdefault(name, {}).setdefault(mk, []).append(mv)
        z32 = (h32 @ w32.T)
        st = logit_stats(z32)
        for k in ("mean", "std", "max", "min"):
            extra[k].append(st[k])
        hist = st["abs_hist"] if hist is None else [a + b for a, b in zip(hist, st["abs_hist"], strict=False)]
        extra["pred_sigma"].append(ulp_sigma(z32))
        extra["offset_h_dot_wbar"].append((h32.double() @ wbar).numpy())
    out = {k: {mk: np.concatenate(mv) for mk, mv in v.items()} for k, v in per.items()}
    ex = {k: np.concatenate(v) for k, v in extra.items()}
    ex["abs_hist"], ex["abs_hist_edges"] = hist, st["abs_hist_edges"]
    return out, ex


def agg(m: dict[str, np.ndarray]) -> dict:
    kl = m["kl"]
    return {"n": int(kl.size), "kl_mean": float(kl.mean()), "kl_median": float(np.median(kl)),
            "kl_p99": float(np.quantile(kl, 0.99)), "kl_max": float(kl.max()),
            "sigma_median": float(np.median(m["sigma"])), "top1": float(m["top1"].mean()),
            "top1_flips": int((~m["top1"]).sum()), "top5": float(m["top5"].mean()),
            "dgap_abs_p50": float(np.median(np.abs(m["dgap"]))),
            "dgap_abs_p99": float(np.quantile(np.abs(m["dgap"]), 0.99))}


def hidden_stats(h: torch.Tensor) -> dict:
    h = h.float()
    x = h - h.mean(-1, keepdim=True)
    kurt = (x.pow(4).mean(-1) / x.pow(2).mean(-1).pow(2)).median()
    return {"norm_median": float(h.norm(dim=-1).median()),
            "maxabs_median": float(h.abs().max(-1).values.median()),
            "argmax_channel_mode": int(torch.mode(h.abs().argmax(-1)).values),
            "kurtosis_median": float(kurt)}


def channel_offset(h32: torch.Tensor, w32: torch.Tensor, top: int = 10) -> dict:
    wbar = w32.double().mean(0)
    contrib = (h32.double() * wbar).median(0).values  # per channel, median over positions
    order = contrib.abs().argsort(descending=True)[:top]
    total = float((h32.double() @ wbar).median())
    return {"offset_median": total, "wbar_norm": float(wbar.norm()),
            "top_channels": [{"ch": int(c), "median_contrib": float(contrib[c])} for c in order],
            "ch932_median_contrib": float(contrib[932]) if contrib.numel() > 932 else None}


def main() -> None:  # noqa: C901 (linear experiment script)
    a = argparse.ArgumentParser()
    a.add_argument("--hf", required=True)
    a.add_argument("--prompts", required=True)
    a.add_argument("--threads", type=int, default=6)
    a.add_argument("--out", required=True)
    args = a.parse_args()
    torch.set_num_threads(args.threads)
    t_all = time.monotonic()
    rep: dict = {"hf": args.hf, "env": {
        "torch": torch.__version__, "mkldnn": torch.backends.mkldnn.is_available(),
        "cpu_capability": torch.backends.cpu.get_cpu_capability(),
        "threads": torch.get_num_threads(), "machine": platform.machine()}, "timing_s": {}}
    rep["op_probe"] = op_probe(args.threads)
    items = json.loads(Path(args.prompts).read_text())["items"]
    tok = AutoTokenizer.from_pretrained(args.hf)
    ids_list = [tok(i["prompt"], add_special_tokens=True, return_tensors="pt")["input_ids"]
                for i in items]
    rep["ids"] = [i["id"] for i in items]
    rep["n_tokens"] = [int(x.shape[1]) for x in ids_list]
    t0 = time.monotonic()
    model = AutoModelForCausalLM.from_pretrained(args.hf, dtype=torch.float32).eval()
    rep["timing_s"]["load"] = round(time.monotonic() - t0, 1)
    w32 = model.lm_head.weight.detach().float().clone()
    rep["dtypes"] = {"lm_head_fp32_pass": str(model.lm_head.weight.dtype),
                     "lm_head_bias": model.lm_head.bias is not None}
    t0 = time.monotonic()
    h32s, l32 = body_hidden(model, ids_list)
    rep["timing_s"]["fp32_body"] = round(time.monotonic() - t0, 1)
    # Consistency: hidden_states[-1] must be the post-norm input of lm_head.
    rep["check_postnorm_fp32_maxabs"] = max(
        float((h[-1] @ w32.T - lg).abs().max()) for h, lg in zip(h32s, l32, strict=False))
    model = model.to(BF)
    t0 = time.monotonic()
    h16s, l16 = body_hidden(model, ids_list)
    rep["timing_s"]["bf16_body"] = round(time.monotonic() - t0, 1)
    rep["dtypes"].update({"lm_head_bf16_pass": str(model.lm_head.weight.dtype),
                          "hidden_bf16_pass": str(h16s[0].dtype), "logits_bf16_pass": str(l16[0].dtype)})
    w16 = model.lm_head.weight.detach().clone()
    rep["check_weight_roundtrip_bitexact"] = bool(torch.equal(bf(w32), w32))
    rep["check_V9_equals_model_bf16_logits"] = all(
        torch.equal(F.linear(h[-1:], w16)[0], lg) for h, lg in zip(h16s, l16, strict=False))
    del model
    t0 = time.monotonic()
    per, ex = run_offline(h32s, h16s, w32, w16)
    last_idx = np.cumsum(rep["n_tokens"]) - 1
    rep["variants_all_positions"] = {k: agg(v) for k, v in per.items()}
    rep["variants_last_position"] = {k: agg({mk: mv[last_idx] for mk, mv in v.items()})
                                     for k, v in per.items()}
    hl32 = torch.stack([h[-1] for h in h32s]).float()
    ref_last = hl32.double() @ w32.double().T
    rep["variants_last_position"]["V7"] = agg(metrics(ref_last, bf16_accum(bf(hl32), w16.float())))
    rep["timing_s"]["offline"] = round(time.monotonic() - t0, 1)
    rep["logits"] = {k: {"median": float(np.median(ex[k])), "p05": float(np.quantile(ex[k], .05)),
                         "p95": float(np.quantile(ex[k], .95))}
                     for k in ("mean", "std", "max", "min", "offset_h_dot_wbar")}
    rep["logits"]["abs_hist_edges"], rep["logits"]["abs_hist"] = ex["abs_hist_edges"], ex["abs_hist"]
    rep["pred_vs_measured_sigma_V3"] = {
        "pred_median": float(np.median(ex["pred_sigma"])),
        "measured_median": float(np.median(per["V3"]["sigma"])),
        "corr": float(np.corrcoef(ex["pred_sigma"], per["V3"]["sigma"])[0, 1])}
    rep["offset_vs_mean_corr"] = float(np.corrcoef(ex["offset_h_dot_wbar"], ex["mean"])[0, 1])
    rep["hidden"] = {"h32": hidden_stats(torch.cat(h32s)), "h16": hidden_stats(torch.cat(h16s)),
                     "rel_err_median": float(np.median([
                         float((b.float() - a).norm() / a.norm()) for a, b in zip(
                             torch.cat(h32s), torch.cat(h16s), strict=False)]))}
    rep["channel_offset"] = channel_offset(torch.cat(h32s), w32)
    sig = np.median(ex["pred_sigma"])
    gap = per["V0"]["gap_ref"]  # gap of the float64 reference
    rep["margin"] = {"pred_sigma_median": float(sig), **{
        f"frac_gap_lt_{k}x_sigma": float((gap < k * sig).mean()) for k in (1, 2, 4)},
        "flips": {k: [int(i) for i in np.where(~per[k]["top1"])[0][:50]] for k in ("V3", "V5", "V9")}}
    rep["per_position"] = {k: {mk: summarize({mk: [mv]})[mk] for mk, mv in v.items()
                               if mk in ("kl", "top1", "gap_ref", "dgap")}
                           for k, v in per.items() if k in ("V3", "V4", "V5", "V8", "V9")}
    rep["timing_s"]["total"] = round(time.monotonic() - t_all, 1)
    Path(args.out).write_text(json.dumps(rep, indent=1))
    print(json.dumps({"timing_s": rep["timing_s"],
                      "kl_mean_all": {k: f"{v['kl_mean']:.2e}"
                                      for k, v in rep["variants_all_positions"].items()},
                      "checks": {k: rep[k] for k in rep if k.startswith("check_")}}))
    assert math.isfinite(rep["variants_all_positions"]["V0"]["kl_mean"])


if __name__ == "__main__":
    main()
