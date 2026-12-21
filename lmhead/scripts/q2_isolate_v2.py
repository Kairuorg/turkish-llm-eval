"""Q2 offline isolation of lm_head weight vs activation quantisation (Q2_ISOLATION_DESIGN.md).

v2 (2026-12-15): fixes the interaction term. The reference R is A of the BF16 body, so every
Q8_0-body KL already contains the body effect; E - C - D subtracted it twice. The interaction
is now E - C - D + A per body (A = 0 for the BF16 body, so that value is unchanged). The v1
key `interaction_E_minus_C_plus_D` is replaced by `interaction_E_minus_C_minus_D_plus_A`;
`{body}/A` is added to the summary. Everything else is identical to q2_isolate.py (kept as is).

Runs offline (numpy + gguf-py), no model load. Last position of each prompt.

Inputs per model:
  --bf16-gguf / --q8-gguf   output.weight: BF16 values (exact) and Q8_0 blocks (exact dequant)
  --emb-bf16 / --emb-q8     result_norm dumps from f1_probe.py emb (BF16 body, Q8_0 body)
  --real-bf16 / --real-q8   llama-debug last-position logits of the real GGUFs (Q1 dumps)
Variants (float64 matvec): A W_bf16.h | B W_bf16.bf16(h) | C W_q8.h | D W_bf16.q8(h) |
E W_q8.q8(h) | E_ref with the reference roundf quantiser. q8(h) emulates the x86 CPU
quantize_row_q8_0 (block 32, id = 127/amax in float32, round half-even, d stored as FP16).
Reference R = A of the BF16 body. Q2 (Q8_0-LO) offline = Q8_0 body + B.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from gguf import GGMLQuantizationType, GGUFReader
from gguf.quants import dequantize

SEED = 2026
B_BOOT = 2000
FLAGGED = {"bilge": ["l03"], "qwen3": ["s01", "s02"]}


def bf16_round(x: np.ndarray) -> np.ndarray:
    u = np.ascontiguousarray(x, dtype=np.float32).view(np.uint32)
    return (((u + 0x7FFF + ((u >> 16) & 1)) & 0xFFFF0000).astype(np.uint32)).view(np.float32)


def q8_act(x: np.ndarray, cpu: bool = True) -> np.ndarray:
    """Dequantised Q8_0 activation (block 32), CPU or reference rounding."""
    b = x.astype(np.float32).reshape(-1, 32)
    amax = np.abs(b).max(axis=1).astype(np.float32)
    d = (amax / np.float32(127.0)).astype(np.float32)
    with np.errstate(divide="ignore", invalid="ignore"):
        if cpu:
            idv = np.where(amax != 0, np.float32(127.0) / amax, 0).astype(np.float32)
            q = np.rint(b * idv[:, None])  # round half to even, like _mm256_round_ps
        else:
            idv = np.where(d != 0, np.float32(1.0) / d, 0).astype(np.float32)
            v = b * idv[:, None]
            q = np.sign(v) * np.floor(np.abs(v) + 0.5)  # roundf: half away from zero
    d16 = d.astype(np.float16).astype(np.float32)
    return (q.astype(np.float32) * d16[:, None]).reshape(-1)


def head(gguf: str) -> np.ndarray:
    t = next(x for x in GGUFReader(gguf).tensors if x.name == "output.weight")
    if t.tensor_type.name == "BF16":
        u16 = np.asarray(t.data).view(np.uint16).reshape(t.data.shape[0], -1)
        return (u16.astype(np.uint32) << 16).view(np.float32)
    if t.tensor_type == GGMLQuantizationType.Q8_0:
        return dequantize(np.asarray(t.data), GGMLQuantizationType.Q8_0).astype(np.float32)
    raise ValueError(f"unsupported output.weight type {t.tensor_type.name}")


def matvec64(w: np.ndarray, x: np.ndarray, chunk: int = 16384) -> np.ndarray:
    x64 = x.astype(np.float64)
    return np.concatenate([w[i : i + chunk].astype(np.float64) @ x64
                           for i in range(0, w.shape[0], chunk)])


def kl(ref: np.ndarray, z: np.ndarray) -> float:
    lr = ref - (ref.max() + np.log(np.exp(ref - ref.max()).sum()))
    lz = z - (z.max() + np.log(np.exp(z - z.max()).sum()))
    return float((np.exp(lr) * (lr - lz)).sum())


def variants(wb: np.ndarray, wq: np.ndarray, h: np.ndarray) -> dict[str, np.ndarray]:
    return {"A": matvec64(wb, h), "B": matvec64(wb, bf16_round(h)), "C": matvec64(wq, h),
            "D": matvec64(wb, q8_act(h)), "E": matvec64(wq, q8_act(h)),
            "E_ref": matvec64(wq, q8_act(h, cpu=False))}


def compare(ref: np.ndarray, z: np.ndarray) -> dict:
    d = z - ref
    return {"kl": kl(ref, z), "top1_equal": bool(np.argmax(ref) == np.argmax(z)),
            "rms": float(np.sqrt((d * d).mean())), "max_abs": float(np.abs(d).max())}


def per_prompt(a: argparse.Namespace, ids: list[str]) -> list[dict]:
    wb, wq = head(a.bf16_gguf), head(a.q8_gguf)
    eb, eq = np.load(a.emb_bf16), np.load(a.emb_q8)
    rb, rq = np.load(a.real_bf16), np.load(a.real_q8)
    n_vocab, rows = wb.shape[0], []
    for i, pid in enumerate(ids):
        vb = variants(wb, wq, eb[f"hidden_{i}"][-1])
        vq = variants(wb, wq, eq[f"hidden_{i}"][-1])
        ref = vb["A"]
        row = {"i": i, "id": pid,
               "bf16_body": {k: compare(ref, v) for k, v in vb.items()},
               "q8_body": {k: compare(ref, v) for k, v in vq.items()},
               "check_B_vs_real_bf16": compare(rb[f"logits_{i}"][:n_vocab].astype(np.float64),
                                               vb["B"]),
               "check_E_vs_real_q8": compare(rq[f"logits_{i}"][:n_vocab].astype(np.float64),
                                             vq["E"]),
               "check_Eref_vs_real_q8": compare(rq[f"logits_{i}"][:n_vocab].astype(np.float64),
                                                vq["E_ref"])}
        rows.append(row)
    return rows


def boot_mean(vals: np.ndarray) -> dict:
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(vals), size=(B_BOOT, len(vals)))
    m = vals[idx].mean(axis=1)
    return {"mean": float(vals.mean()), "ci95": [float(np.quantile(m, 0.025)),
                                                 float(np.quantile(m, 0.975))]}


def summarise(rows: list[dict], model: str) -> dict:
    out: dict = {}
    for body in ("bf16_body", "q8_body"):
        for v in ("A", "B", "C", "D", "E", "E_ref"):
            k = np.array([r[body][v]["kl"] for r in rows])
            t = sum(r[body][v]["top1_equal"] for r in rows)
            out[f"{body}/{v}"] = {"kl": boot_mean(k), "top1_equal": f"{t}/{len(rows)}"}
        inter = np.array([r[body]["E"]["kl"] - r[body]["C"]["kl"] - r[body]["D"]["kl"]
                          + r[body]["A"]["kl"] for r in rows])
        out[f"{body}/interaction_E_minus_C_minus_D_plus_A"] = boot_mean(inter)
    for c in ("check_B_vs_real_bf16", "check_E_vs_real_q8", "check_Eref_vs_real_q8"):
        out[c] = {"rms_median": float(np.median([r[c]["rms"] for r in rows])),
                  "max_abs_max": float(max(r[c]["max_abs"] for r in rows)),
                  "kl_mean": float(np.mean([r[c]["kl"] for r in rows]))}
    out["flagged"] = {r["id"]: {b: {v: r[b][v]["top1_equal"] for v in ("B", "C", "D", "E")}
                                for b in ("bf16_body", "q8_body")}
                      for r in rows if r["id"] in FLAGGED.get(model, [])}
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for k in ("model", "bf16-gguf", "q8-gguf", "emb-bf16", "emb-q8", "real-bf16", "real-q8",
              "prompts", "out"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args()
    ids = [it["id"] for it in json.loads(Path(a.prompts).read_text(encoding="utf-8"))["items"]]
    rows = per_prompt(a, ids)
    res = {"model": a.model, "seed": SEED, "B": B_BOOT, "summary": summarise(rows, a.model),
           "per_prompt": rows}
    Path(a.out).write_text(json.dumps(res, indent=1))
    print(json.dumps(res["summary"], indent=1))


if __name__ == "__main__":
    main()
