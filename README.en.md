# Evaluating Turkish open-weight base models on CPU: Bilge-9B-base and Qwen3-8B-Base

> **DRAFT, not published.** Full documentation is in Turkish (`README.md`, `*/TECHNICAL_NOTE.md`,
> `tr_morph/docs/`). This page is a short English summary.

Models: Bilge-9B-base (`80a1afc`) and Qwen3-8B-Base (`49e3418`). All measurements were made on a
single x86 CPU server without a GPU, using 6 threads per experiment.

## 1. Output-layer (lm_head) precision (`lmhead/`)

- **llama.cpp BF16 GGUF is faithful.** On 39/39 prompts both models give the same top-1 token
  as the HF FP32 reference. Mean KL: 2.2e-5 for Bilge, 3.9e-5 for Qwen3.
- **Bilge's HF transformers BF16 path is unusually noisy.** Mean KL is 0.0221, against 6.3e-4 for
  Qwen3.
- **Cause: a large common logit offset plus BF16 output rounding.**
  - Bilge's logits carry a common offset of ~212 per position (median).
  - Softmax ignores the offset. But in [128, 256) BF16 resolution is 1.0, so rounding the logits
    to BF16 adds noise with σ ≈ 1/√12 ≈ 0.289. The measured value is 0.2887.
  - Single-factor isolation:
    - Rounding the output alone reproduces the end-to-end error.
    - Weight precision and accumulation precision have no effect.
    - Removing the offset before rounding cuts KL by 76×.
- **Most top-1 changes are ties.** 459 of Bilge's 461 BF16 top-1 changes are exact ties between
  the reference top-2 candidates. Use KL, or count ties separately.
- **Fixes for HF serving:**
  - An FP32 lm_head reduces KL by 136.6×, at a cost of +1.18 GB.
  - A row-centred BF16 head reaches KL 4.4e-4 with no extra memory.
  - llama.cpp needs no fix, because it keeps logits in an F32 buffer.

## 2. TR-MORPH v1: Turkish morphology (`tr_morph/`)

Both phases were pre-registered. Phase 1 and Phase 2 scores are never combined into one score.

**Phase 1: tokenizer–morpheme boundary alignment.**
- Data: 2,000 words in 770 families, built without manual annotation:
  - rule-generated words with known boundaries,
  - words on which two analyzers (Zemberek and TRmorph) agree,
  - 270 human-segmented words.
- **Primary endpoint: no difference.** Category-macro boundary F1: Bilge 0.397, Qwen3 0.395.
  Difference +0.002, 95% CI [−0.023, 0.028], family cluster bootstrap.
- **Different error profiles.** Bilge has high precision and low recall (it merges suffix chains
  into one token). Qwen3 over-segments: it splits 87% of frequent single-morpheme words.

**Phase 2: model preference in minimal pairs.**
- Task: does the model assign a higher log-likelihood to the well-formed form than to a
  single-rule violation? 1,024 pairs, 7 rule types.
- **Primary endpoint: both models are well above chance, with no difference.** Bilge 0.789,
  Qwen3 0.782. Difference +0.007, CI [−0.028, 0.041].
- **Per-type profiles differ:**
  - Qwen3 is better on buffer consonants (0.900 vs 0.667) and suffix order.
  - Bilge is better on vowel deletion (0.806 vs 0.500).
- **Bilge's advantage on real over nonce roots** is +0.082. This is consistent with
  memorisation, but it is not evidence of it.
- **The ranking depends on the measurement choice.** It flips under per-token normalisation and
  under a bare-word frame. This is why the primary endpoint was fixed in advance.

## 3. TR-60 v2: Turkish competency test (`tr60/`, summary only)

- A closed, single-author pilot set: 60 items, 10 in each of six categories. Item texts are not
  included.
- **Bilge 55/60, Qwen3 51/60** (Wilson 95% CI [0.82, 0.96] and [0.74, 0.92]). The largest gap is
  on idioms and cultural context (9/10 vs 6/10). Intervals overlap; no claim of overall
  superiority.
- 29 items scored by option log-likelihood (HF, BF16 body + FP32 head; full FP32 rerun), 31 by
  greedy completion (llama.cpp BF16 GGUF).
- Deviation decided before Qwen3's data was seen: Qwen3's BF16 self-test exceeded its 0.05 nat
  tolerance (0.0765) while the FP32 self-test passed, so Qwen3's log-likelihood results come from
  the full FP32 run only.

## Limitations

- Single hardware setup, two model revisions, small prompt sets (39 prompts for lm_head).
- The gold boundaries follow one segmentation convention.
- Probability preference is not evidence of correct use or understanding.
- The native-speaker check in Phase 2 was partly AI-assisted. No type was excluded, so the
  primary result does not depend on it.

## Data and licences

- Evaluation sets are not distributed as files.
- The TR-MORPH generator code is included. Its sets can be rebuilt deterministically from public
  sources, so they should be treated as public.
- Code: Apache 2.0. Documentation: CC BY 4.0.
- "Bilge" is a trademark of TÜBİTAK BİLGEM. The model names are used here only to identify the
  models evaluated. This work is not endorsed by TÜBİTAK, TÜBİTAK BİLGEM or Alibaba Cloud.
