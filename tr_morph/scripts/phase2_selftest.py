"""Self-test of phase2_score.py with tiny random Qwen3 models (no real weights loaded).

Runs in the scorer environment (no pytest needed); exits non-zero on failure.
Checks, for both real tokenizers: the start prefix rule, that sentence_ll equals the
log-probabilities of the stock HF forward pass (FP32 tiny model), and that greedy() matches
model.generate(do_sample=False) token for token until its stop rule.

Usage: python3 phase2_selftest.py /t/bilge_dir /t/qwen3_dir   (dirs with tokenizer files)
"""

from __future__ import annotations

import sys
import tempfile

import torch
import torch.nn.functional as F  # noqa: N812
from phase2_score import Scorer, answer, stop
from transformers import AutoTokenizer, Qwen3Config, Qwen3ForCausalLM

EXPECT_PREFIX = {0: "bilge", 1: "qwen3"}


def tiny(tok_dir: str, out: str) -> None:
    tok = AutoTokenizer.from_pretrained(tok_dir)
    torch.manual_seed(0)
    cfg = Qwen3Config(vocab_size=len(tok), hidden_size=32, intermediate_size=64,
                      num_hidden_layers=2, num_attention_heads=2, num_key_value_heads=1,
                      head_dim=16, tie_word_embeddings=False)
    Qwen3ForCausalLM(cfg).save_pretrained(out)
    tok.save_pretrained(out)


def check(tok_dir: str, want_prefix: list[int]) -> None:
    with tempfile.TemporaryDirectory() as d:
        tiny(tok_dir, d)
        sc = Scorer(d, "fp32", 2)
        assert sc.prefix == want_prefix, (sc.prefix, want_prefix)
        text = "Metinde evlerde sözcüğü geçiyor."
        r = sc.sentence_ll(text)
        ids = sc.ids(text)
        with torch.inference_mode():
            logits = sc.model(input_ids=torch.tensor([ids])).logits[0, :-1].float()
        ref = F.log_softmax(logits, -1)[torch.arange(len(ids) - 1), torch.tensor(ids[1:])]
        assert r["n_tok"] == len(ids) - len(want_prefix)
        assert abs(r["ll"] - float(ref[len(want_prefix) - 1:].sum())) < 1e-3, r["ll"]
        prompt = "ev + çoğul + bulunma = evlerde\nkuş + yönelme ="
        g = sc.greedy(prompt, max_new=6)
        with torch.inference_mode():
            ref_ids = sc.model.generate(torch.tensor([sc.ids(prompt)]), do_sample=False,
                                        max_new_tokens=6, min_new_tokens=6)[0].tolist()
        ref_new = ref_ids[len(sc.ids(prompt)):]
        assert g["gen_ids"] == ref_new[: len(g["gen_ids"])], (g["gen_ids"], ref_new)
        print("ok", tok_dir, sc.prefix, round(r["ll"], 3), repr(g["raw"]))


def main() -> int:
    assert stop("evlerde\n") and stop(" evlerde da") and not stop(" evler")
    assert answer(" evlerde\nkuş") == "evlerde" and answer("\n") == ""
    check(sys.argv[1], [0])
    check(sys.argv[2], [151643])
    print("selftest passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
