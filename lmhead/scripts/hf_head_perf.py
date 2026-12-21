"""FP32 lm_head annex, HF side (PERF_N1_PLAN.md §10 options ii / iii; approved 2026-12-13).

One container, one model, loaded ONCE in BF16. Three output heads share the same BF16 body:
    bf16      HF default:   F.linear(h16, W16) -> bf16 logits        (HF reference timings)
    fp32      option (ii):  F.linear(h16.float(), W32)               (W32 = exact up-cast of W16)
    centered  option (iii): F.linear(h16, bf16(W32 - mean_v W32))    (row-centred, re-rounded)

Parts (in this order, all written to one JSONL; nothing is deleted or re-labelled):
    mem    cgroup anon after load and after building the extra heads, plus the exact byte size
           of each head tensor (deployment delta = that tensor alone, not all three together)
    acc    last-position logits for the 39 prompts; token ids are taken from the HF FP32
           reference .npz so inputs are identical -> KL(ref||head), top-1, ref-top-1 in top-5
    micro  head-only time for one position, heads interleaved, after warm-up
    gen    greedy generation with KV cache, EOS ignored, fixed n_predict. Every request runs
           with all three heads (paired design); head order rotates per request so drift
           hits all heads equally. TTFT = prefill + first head + argmax.

Usage (offline CPU container, torch + transformers):
    python3 hf_head_perf.py --hf /m/hf/X --ref-npz /m/reports/x_hf_fp32_logits_v2.npz \
        --texts /suites/perf_texts_tr.json --reps kisa=3,orta=3,uzun=0 --n-predict 64 \
        --threads 6 --out /m/reports/lmhead_annex/hf_bilge.jsonl
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F  # noqa: N812
from transformers import AutoModelForCausalLM, AutoTokenizer

BF = torch.bfloat16
HEADS = ("bf16", "fp32", "centered")
Head = Callable[[torch.Tensor], torch.Tensor]


def cgroup_anon_mb() -> float | None:
    """Anonymous memory of this container's cgroup (v2), MB; None if unavailable."""
    try:
        for line in Path("/sys/fs/cgroup/memory.stat").read_text().splitlines():
            k, v = line.split()
            if k == "anon":
                return round(int(v) / 1048576, 1)
    except OSError:
        return None
    return None


def build_heads(w16: torch.Tensor) -> tuple[dict[str, Head], dict[str, int]]:
    """The three heads and the exact byte size of each head's weight tensor."""
    w32 = w16.float()
    wc = (w32 - w32.mean(dim=0, keepdim=True)).to(BF)
    heads: dict[str, Head] = {
        "bf16": lambda h: F.linear(h, w16),
        "fp32": lambda h: F.linear(h.float(), w32),
        "centered": lambda h: F.linear(h, wc),
    }
    size = {
        n: t.numel() * t.element_size() for n, t in (("bf16", w16), ("fp32", w32), ("centered", wc))
    }
    return heads, size


def kl_top(ref: np.ndarray, got: np.ndarray) -> dict:
    """KL(ref||got) in float64, top-1 agreement, ref top-1 inside got top-5."""
    r, g = ref.astype(np.float64), got.astype(np.float64)
    lp = r - r.max() - np.log(np.exp(r - r.max()).sum())
    lq = g - g.max() - np.log(np.exp(g - g.max()).sum())
    top1 = int(r.argmax())
    return {
        "kl": float(np.sum(np.exp(lp) * (lp - lq))),
        "top1_equal": bool(top1 == int(g.argmax())),
        "ref_top1_in_top5": bool(top1 in np.argpartition(-g, 5)[:5]),
    }


def part_acc(dec, heads: dict[str, Head], ref: np.lib.npyio.NpzFile, emit) -> torch.Tensor:
    """Accuracy on the reference prompts; returns one last-position hidden state for micro."""
    n = sum(1 for k in ref.files if k.startswith("ids_"))
    h_keep = None
    with torch.inference_mode():
        for i in range(n):
            ids = torch.from_numpy(ref[f"ids_{i}"].astype(np.int64)).view(1, -1)
            h = dec(input_ids=ids).last_hidden_state[:, -1]
            h_keep = h if h_keep is None else h_keep
            for name, head in heads.items():
                got = head(h)[0].float().numpy()
                emit({"type": "acc", "head": name, "i": i, **kl_top(ref[f"logits_{i}"], got)})
    return h_keep


def part_micro(heads: dict[str, Head], h: torch.Tensor, reps: int, emit) -> None:
    times: dict[str, list[float]] = {n: [] for n in heads}
    with torch.inference_mode():
        for _ in range(3):
            for head in heads.values():
                head(h)
        for r in range(reps):
            for name in HEADS[r % 3 :] + HEADS[: r % 3]:
                t0 = time.perf_counter()
                heads[name](h).argmax(-1)
                times[name].append(time.perf_counter() - t0)
    for name, ts in times.items():
        ts.sort()
        emit(
            {
                "type": "micro",
                "head": name,
                "n": len(ts),
                "median_ms": round(1e3 * statistics.median(ts), 3),
                "p95_ms": round(1e3 * ts[int(0.95 * (len(ts) - 1))], 3),
            }
        )


def generate(dec, head: Head, ids: torch.Tensor, n_predict: int) -> dict:
    """Greedy decode with KV cache; EOS ignored so every run produces n_predict tokens."""
    with torch.inference_mode():
        t0 = time.perf_counter()
        out = dec(input_ids=ids, use_cache=True)
        tok = head(out.last_hidden_state[:, -1]).argmax(-1)
        t1 = time.perf_counter()
        pkv, toks, steps = out.past_key_values, [int(tok)], []
        for _ in range(n_predict - 1):
            s = time.perf_counter()
            out = dec(input_ids=tok.view(1, 1), past_key_values=pkv, use_cache=True)
            pkv = out.past_key_values
            tok = head(out.last_hidden_state[:, -1]).argmax(-1)
            toks.append(int(tok))
            steps.append(time.perf_counter() - s)
    return {
        "ttft_s": round(t1 - t0, 4),
        "e2e_s": round(time.perf_counter() - t0, 4),
        "decode_tok_s": round(len(steps) / sum(steps), 4) if steps else None,
        "step_ms_median": round(1e3 * statistics.median(steps), 2) if steps else None,
        "tokens": toks,
    }


def part_gen(
    dec, tok, heads: dict[str, Head], texts: list[dict], reps: dict[str, int], n_predict: int, emit
) -> None:
    jobs = []
    for b, n in reps.items():  # n requests per bin, cycling through the bin's texts
        g = [t for t in texts if t["bin"] == b]
        jobs += [(g[i % len(g)], i // len(g)) for i in range(n)]
    random.Random(2026).shuffle(jobs)  # noqa: S311 (reproducible order, not crypto)
    for seq, (t, rep) in enumerate(jobs):
        ids = tok(t["text"], return_tensors="pt").input_ids
        for name in HEADS[seq % 3 :] + HEADS[: seq % 3]:
            emit(
                {
                    "type": "gen",
                    "seq": seq,
                    "head": name,
                    "text_id": t["id"],
                    "bin": t["bin"],
                    "rep": rep,
                    "input_tokens": int(ids.shape[1]),
                    "n_predict": n_predict,
                    "ts": time.strftime("%H:%M:%S"),
                    **generate(dec, heads[name], ids, n_predict),
                }
            )


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--hf", required=True)
    a.add_argument("--ref-npz", required=True)
    a.add_argument("--texts", default="/suites/perf_texts_tr.json")
    a.add_argument("--reps", default="kisa=3,orta=3,uzun=0", help="requests per bin (texts cycled)")
    a.add_argument("--n-predict", type=int, default=64)
    a.add_argument("--micro-reps", type=int, default=50)
    a.add_argument("--threads", type=int, default=6)
    a.add_argument("--out", required=True)
    args = a.parse_args()
    torch.set_num_threads(args.threads)
    reps = {k: int(v) for k, v in (x.split("=") for x in args.reps.split(","))}
    texts = json.loads(Path(args.texts).read_text(encoding="utf-8"))["items"]
    with open(args.out, "w", encoding="utf-8") as f:

        def emit(row: dict) -> None:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()

        emit(
            {
                "type": "meta",
                "hf": args.hf,
                "ref_npz": Path(args.ref_npz).name,
                "torch": torch.__version__,
                "threads": args.threads,
                "reps": reps,
                "n_predict": args.n_predict,
                "anon_mb_start": cgroup_anon_mb(),
            }
        )
        t0 = time.monotonic()
        tok = AutoTokenizer.from_pretrained(args.hf)
        model = AutoModelForCausalLM.from_pretrained(args.hf, dtype=BF).eval()
        load_s = time.monotonic() - t0
        anon_model = cgroup_anon_mb()
        w16 = model.lm_head.weight.detach()
        assert model.lm_head.bias is None and w16.dtype == BF, "unexpected lm_head"
        heads, size = build_heads(w16)
        emit(
            {
                "type": "mem",
                "load_s": round(load_s, 2),
                "anon_mb_after_load": anon_model,
                "anon_mb_after_heads": cgroup_anon_mb(),
                "head_bytes": size,
                "fp32_extra_bytes": size["fp32"] - size["bf16"],
            }
        )
        dec = model.get_decoder()
        ref = np.load(args.ref_npz)
        h = part_acc(dec, heads, ref, emit)
        with torch.inference_mode():  # sanity: bf16 head == the model's own lm_head
            same = torch.equal(heads["bf16"](h), model.lm_head(h))
        emit({"type": "check", "bf16_head_equals_model_lm_head": bool(same)})
        part_micro(heads, h, args.micro_reps, emit)
        part_gen(dec, tok, heads, texts, reps, args.n_predict, emit)
        emit({"type": "done", "anon_mb_end": cgroup_anon_mb()})
    print(json.dumps({"out": args.out, "load_s": round(load_s, 2)}))


if __name__ == "__main__":
    main()
