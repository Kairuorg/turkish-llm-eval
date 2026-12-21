"""Where does HF BF16 (CPU) diverge from HF FP32? Layer-wise diagnostics (one model per run).

Stored checkpoints are BF16, so the FP32 model is an exact up-cast: any BF16-vs-FP32
difference comes from COMPUTE precision (activations, accumulation, kernels), not from
weight rounding.

Passes on the same prompts:
    fp32        reference
    bf16_sdpa   model.to(bfloat16), default SDPA attention
    bf16_eager  same weights, eager attention (if the transformers build allows switching)
Derived:
    bf16_head_fp32   bf16_sdpa final hidden state (post-norm) x FP32 lm_head
                     -> isolates the lm_head matmul precision

Per pass and prompt: last-position hidden state for every hidden_states entry
(embeddings, each layer, final norm), per-entry max|h| and RMS over all positions with the
channel of max|h| (massive-activation check), and last-position logits.

Usage (offline CPU container, torch + transformers):
    python3 hf_precision.py --hf /m/hf/X --prompts /suites/logit_validation.json \
        --ids s01,s02,... --threads 6 --out /m/reports/q/hfprec_bilge.json
"""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModelForCausalLM, AutoTokenizer


def _sm(x: np.ndarray) -> np.ndarray:
    z = np.exp(x.astype(np.float64) - x.max())
    return z / z.sum()


def _kl(p_logits: np.ndarray, q_logits: np.ndarray) -> float:
    p, q = _sm(p_logits), _sm(q_logits)
    return float(np.sum(p * (np.log(p + 1e-30) - np.log(q + 1e-30))))


def run_pass(model, ids_list: list[torch.Tensor]) -> list[dict]:
    out = []
    with torch.inference_mode():
        for ids in ids_list:
            r = model(ids, output_hidden_states=True, logits_to_keep=1)
            hs = r.hidden_states
            out.append({
                "last": [h[0, -1].float().numpy().copy() for h in hs],
                "maxabs": [float(h[0].float().abs().max()) for h in hs],
                "argmax_ch": [int(h[0].float().abs().max(dim=0).values.argmax()) for h in hs],
                "rms": [float(h[0].float().pow(2).mean().sqrt()) for h in hs],
                "logits": r.logits[0, -1].float().numpy().copy(),
            })
    return out


def compare(ref: list[dict], got: list[dict]) -> dict:
    n_ent = len(ref[0]["last"])
    rel = np.zeros((len(ref), n_ent))
    for i, (a, b) in enumerate(zip(ref, got, strict=True)):
        for j in range(n_ent):
            rel[i, j] = np.linalg.norm(b["last"][j] - a["last"][j]) / (
                np.linalg.norm(a["last"][j]) + 1e-30)
    kls = [_kl(a["logits"], b["logits"]) for a, b in zip(ref, got, strict=True)]
    dl = [(b["logits"] - a["logits"]) for a, b in zip(ref, got, strict=True)]
    return {"rel_err_last_pos_mean_by_entry": rel.mean(axis=0).tolist(),
            "rel_err_last_pos_max_by_entry": rel.max(axis=0).tolist(),
            "kl": kls, "kl_mean": float(np.mean(kls)),
            "sigma_dlogit_centered": [float((d - d.mean()).std()) for d in dl]}


def main() -> None:  # noqa: C901 (linear experiment script)
    a = argparse.ArgumentParser()
    a.add_argument("--hf", required=True)
    a.add_argument("--prompts", required=True)
    a.add_argument("--ids", required=True)
    a.add_argument("--threads", type=int, default=6)
    a.add_argument("--out", required=True)
    args = a.parse_args()
    torch.set_num_threads(args.threads)
    want = args.ids.split(",")
    items = {i["id"]: i for i in json.loads(Path(args.prompts).read_text())["items"]}
    tok = AutoTokenizer.from_pretrained(args.hf)
    ids_list = [tok(items[k]["prompt"], add_special_tokens=True, return_tensors="pt")["input_ids"]
                for k in want]
    rep: dict = {"hf": args.hf, "ids": want, "n_tokens": [int(x.shape[1]) for x in ids_list],
                 "torch": torch.__version__, "threads": args.threads, "timing_s": {}}
    t0 = time.monotonic()
    model = AutoModelForCausalLM.from_pretrained(args.hf, dtype=torch.float32).eval()
    rep["attn_impl_default"] = getattr(model.config, "_attn_implementation", None)
    rep["timing_s"]["load"] = round(time.monotonic() - t0, 1)
    t0 = time.monotonic()
    fp32 = run_pass(model, ids_list)
    rep["timing_s"]["fp32"] = round(time.monotonic() - t0, 1)
    head_w = model.lm_head.weight.detach().float().clone()
    model = model.to(torch.bfloat16)
    t0 = time.monotonic()
    bf = run_pass(model, ids_list)
    rep["timing_s"]["bf16_sdpa"] = round(time.monotonic() - t0, 1)
    passes = {"bf16_sdpa": bf}
    head_mixed = [{**b, "logits": (torch.from_numpy(b["last"][-1]) @ head_w.T).numpy()}
                  for b in bf]
    passes["bf16_head_fp32"] = head_mixed
    try:
        model.set_attn_implementation("eager")
        t0 = time.monotonic()
        passes["bf16_eager"] = run_pass(model, ids_list)
        rep["timing_s"]["bf16_eager"] = round(time.monotonic() - t0, 1)
    except (AttributeError, ValueError, NotImplementedError) as e:
        rep["bf16_eager_error"] = f"{type(e).__name__}: {e}"
    rep["fp32_activation"] = {
        "maxabs_by_entry_median": np.median([f["maxabs"] for f in fp32], axis=0).tolist(),
        "rms_by_entry_median": np.median([f["rms"] for f in fp32], axis=0).tolist(),
        "argmax_channel_by_entry_mode": [
            int(np.bincount([f["argmax_ch"][j] for f in fp32]).argmax())
            for j in range(len(fp32[0]["maxabs"]))],
    }
    rep["bf16_activation_maxabs_median"] = np.median([b["maxabs"] for b in bf], axis=0).tolist()
    rep["vs_fp32"] = {k: compare(fp32, v) for k, v in passes.items()}
    Path(args.out).write_text(json.dumps(rep, indent=1))
    print(json.dumps({k: rep[k] for k in ("timing_s", "attn_impl_default")}
                     | {f"kl_mean_{k}": v["kl_mean"] for k, v in rep["vs_fp32"].items()}))


if __name__ == "__main__":
    main()
