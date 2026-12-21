"""TR-MORPH Faz 2 scorer: G1 sentence log-likelihoods and G2 greedy completions (one model).

Runs in an offline CPU environment (torch 2.11, transformers 5.5.4).
Precision (PHASE2_PROTOCOL.md §5): the transformer body runs in --dtype (bf16 by default);
the last normed hidden state is up-cast and multiplied by an FP32 copy of lm_head; log_softmax
in FP32. Start token (Ek 2 #4): the tokenizer's own special prefix, else <|endoftext|>.

Output: JSONL; first line {"meta": ...}; then one row per scored sentence or completion.

Usage:
    python3 phase2_score.py --hf /m/hf/X --data /d/phase2_pilot.json --out /o/rows.jsonl \
        [--dtype bf16|fp32] [--threads 6] [--g1-limit N] [--skip-g2] [--rerun 20]
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import torch
import torch.nn.functional as F  # noqa: N812
from transformers import AutoModelForCausalLM, AutoTokenizer

DTYPES = {"bf16": torch.bfloat16, "fp32": torch.float32}
MAX_NEW = 12


class Scorer:
    """One loaded model with an FP32 output head."""

    def __init__(self, hf: str, dtype: str, threads: int) -> None:
        torch.set_num_threads(threads)
        self.tok = AutoTokenizer.from_pretrained(hf)
        self.model = AutoModelForCausalLM.from_pretrained(hf, dtype=DTYPES[dtype]).eval()
        self.head = self.model.lm_head.weight.detach().float().clone()
        with_sp = self.tok("a", add_special_tokens=True)["input_ids"]
        plain = self.tok("a", add_special_tokens=False)["input_ids"]
        self.prefix = with_sp[: len(with_sp) - len(plain)] or [self.tok.eos_token_id]

    def ids(self, text: str) -> list[int]:
        """Start token(s) + the text's tokens (no other special tokens)."""
        return self.prefix + self.tok(text, add_special_tokens=False)["input_ids"]

    def _body(self, ids: list[int], past=None):
        return self.model.model(input_ids=torch.tensor([ids]), past_key_values=past,
                                use_cache=True)

    @torch.inference_mode()
    def sentence_ll(self, text: str) -> dict:
        """Σ log p of every token after the start prefix, with per-token values."""
        ids = self.ids(text)
        h = self._body(ids).last_hidden_state[0, :-1].float()
        lp = F.log_softmax(F.linear(h, self.head), dim=-1)
        k = len(self.prefix) - 1
        tok_lp = lp[torch.arange(k, len(ids) - 1), torch.tensor(ids[k + 1:])].tolist()
        return {"ll": sum(tok_lp), "n_tok": len(tok_lp), "n_bytes": len(text.encode()),
                "tok_lp": [round(x, 6) for x in tok_lp]}

    @torch.inference_mode()
    def greedy(self, prompt: str, max_new: int = MAX_NEW) -> dict:
        """Greedy continuation with the FP32 head; stops at a newline, EOS or a second word."""
        out = self._body(self.ids(prompt))
        past, h = out.past_key_values, out.last_hidden_state[0, -1]
        gen: list[int] = []
        for _ in range(max_new):
            nxt = int(torch.argmax(F.linear(h.float(), self.head)))
            gen.append(nxt)
            text = self.tok.decode(gen)
            if nxt == self.tok.eos_token_id or stop(text):
                break
            out = self._body([nxt], past)
            past, h = out.past_key_values, out.last_hidden_state[0, -1]
        return {"raw": self.tok.decode(gen), "answer": answer(self.tok.decode(gen)),
                "gen_ids": gen}


def stop(text: str) -> bool:
    """A newline, or a space after the first word has started."""
    return "\n" in text or " " in text.lstrip(" ")


def answer(text: str) -> str:
    """First word of the first line."""
    first = text.split("\n")[0].strip()
    return first.split(" ")[0] if first else ""


def frame(doc: dict, name: str, word: str) -> str:
    return doc["frames"][name].replace("{w}", word)


def run(sc: Scorer, doc: dict, args, emit) -> None:
    """Score G1 (both frames), G2 and the determinism re-run, emitting rows."""
    g1 = doc["g1"][: args.g1_limit] if args.g1_limit else doc["g1"]
    t0 = time.monotonic()
    for n, it in enumerate(g1, 1):
        for fr in doc["frames"]:
            for form in ("correct", "wrong"):
                emit({"task": "g1", "id": it["id"], "frame": fr, "form": form,
                      **sc.sentence_ll(frame(doc, fr, it[form]))})
        if n % 50 == 0:
            print(f"g1 {n}/{len(g1)} {time.monotonic() - t0:.0f}s", file=sys.stderr, flush=True)
    if not args.skip_g2:
        for n, it in enumerate(doc["g2"]["items"], 1):
            emit({"task": "g2", "id": it["id"], **sc.greedy(doc["g2"]["shots"] + it["line"])})
            if n % 25 == 0:
                print(f"g2 {n} {time.monotonic() - t0:.0f}s", file=sys.stderr, flush=True)
    for it in g1[: args.rerun]:
        for form in ("correct", "wrong"):
            emit({"task": "rerun", "id": it["id"], "frame": "F1", "form": form,
                  **sc.sentence_ll(frame(doc, "F1", it[form]))})


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("--hf", required=True)
    a.add_argument("--data", required=True)
    a.add_argument("--out", required=True)
    a.add_argument("--dtype", choices=sorted(DTYPES), default="bf16")
    a.add_argument("--threads", type=int, default=6)
    a.add_argument("--g1-limit", type=int, default=0)
    a.add_argument("--skip-g2", action="store_true")
    a.add_argument("--rerun", type=int, default=20)
    args = a.parse_args()
    doc = json.loads(Path(args.data).read_text(encoding="utf-8"))
    t0 = time.monotonic()
    sc = Scorer(args.hf, args.dtype, args.threads)
    load_s = round(time.monotonic() - t0, 1)
    with Path(args.out).open("w", encoding="utf-8") as fh:
        def emit(row: dict) -> None:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
            fh.flush()

        emit({"meta": {"hf": args.hf, "data": args.data, "dtype": args.dtype,
                       "threads": args.threads, "prefix": sc.prefix, "torch": torch.__version__,
                       "load_s": load_s, "g1_limit": args.g1_limit, "skip_g2": args.skip_g2}})
        run(sc, doc, args, emit)
        emit({"done": True, "total_s": round(time.monotonic() - t0, 1)})


if __name__ == "__main__":
    main()
