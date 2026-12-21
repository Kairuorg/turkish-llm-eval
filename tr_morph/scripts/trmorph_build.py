"""Build TR-MORPH v1 candidate sets: pilot (200), main candidates (2 000) and layer C (270).

Usage: python3 trmorph_build.py [OUT_DIR]   (default DATA/work/candidates)
Inputs are the fixed raw sources under DATA (PREREGISTRATION.md Ek 1-2). Deterministic:
every random choice uses random.Random(2026). Families never cross pilot/main.
"""

from __future__ import annotations

import json
import os
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path

import trmorph_items as items
from trmorph_analyzers import DATA, normalize_trmorph, run_trmorph, run_zemberek
from trmorph_generate import categorize, chains_for
from trmorph_layers import band, is_control, read_ecerkmen, ud_words
from trmorph_lexicon import load_roots
from trmorph_nonce import load_vocab, make_nonce
from trmorph_phon import realize

SEED = 2026
QUOTA = {"inflectional": 300, "derivational": 300, "complex_chain": 300, "vowel_harmony": 250,
         "morphophonemic": 250, "nonce": 250, "low_frequency": 200, "control": 150}
PILOT = {k: v // 10 for k, v in QUOTA.items()}
A_REAL = ("inflectional", "derivational", "complex_chain", "vowel_harmony", "morphophonemic")
N_NOMINAL, N_VERB, MAX_PER_FAMILY = 420, 180, 8
N_LOW, N_CONTROL = 1500, 3000


def load_freq(path: Path) -> tuple[dict[str, int], int]:
    """word -> count and the corpus total."""
    freq, total = {}, 0
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            w, _, n = line.rstrip("\n").partition("\t")
            if w == "#total":
                total = int(n)
            else:
                freq[w] = int(n)
    return freq, total


def analyze(words: list[str]) -> tuple[dict, dict]:
    """Zemberek analyses and normalized TRmorph segmentations for unique ``words``."""
    uniq = sorted(set(words))
    zem, trm = run_zemberek(uniq), run_trmorph(uniq)
    return zem, {w: normalize_trmorph(s) for w, s in trm.items()}


def pick_roots(roots, pm, rng):
    """Frequent (≥ 1 per million) roots, shuffled, N_NOMINAL nominal + N_VERB verbs."""
    nominal = [r for r in roots if r.pos != "verb" and pm(r.lemma) >= 1]
    verbal = [r for r in roots if r.pos == "verb" and pm(r.lemma) >= 1]
    rng.shuffle(nominal)
    rng.shuffle(verbal)
    return nominal[:N_NOMINAL] + verbal[:N_VERB]


def layer_a_pool(roots, rng, stats):
    """Valid layer-A forms per monomorphemic root: {lemma: [(root, real, cat, sec, agreed)]}."""
    zem, trm = analyze([r.stem for r in roots])
    mono = [r for r in roots if zem[r.stem] and all(a.seg == r.stem for a in zem[r.stem])
            and r.stem in trm[r.stem]]
    stats["roots_sampled"], stats["roots_monomorphemic"] = len(roots), len(mono)
    reals = [(r, realize(r, c)) for r in mono for c in chains_for(r.pos)]
    zem, trm = analyze([x.word for _, x in reals])
    pool = defaultdict(list)
    tried, kept = Counter(), Counter()
    for root, real in reals:
        cat, sec = categorize(real)
        tried[cat] += 1
        agreed = sorted({a.seg for a in zem[real.word]} & trm[real.word],
                        key=lambda s: (-s.count("-"), s))
        if "-".join(real.surfaces) in agreed:
            kept[cat] += 1
            pool[root.lemma].append((root, real, cat, sec, agreed))
    stats["layer_a_validity"] = {c: {"tried": tried[c], "kept": kept[c],
                                     "rate": round(kept[c] / tried[c], 4)} for c in tried}
    for forms in pool.values():
        rng.shuffle(forms)
    return pool


def fill_family_split(pool, rng, quota):
    """Greedy family assignment for one split; returns chosen forms and used lemmas."""
    need = dict(quota)
    chosen, used = [], []
    lemmas = sorted(pool)
    rng.shuffle(lemmas)
    for lemma in lemmas:
        if all(need[c] <= 0 for c in A_REAL):
            break
        take = []
        for form in pool[lemma]:
            if len(take) < MAX_PER_FAMILY and need[form[2]] > 0:
                take.append(form)
                need[form[2]] -= 1
        if take:
            chosen += take
            used.append(lemma)
    for lemma in used:
        del pool[lemma]
    return chosen


def nonces_for(chosen, n, ctx, rng):
    """Up to ``n`` (pair form, nonce root, surfaces) for forms whose root did not alternate."""
    eligible = [f for f in chosen if f[1].surfaces[0] == f[0].stem]
    rng.shuffle(eligible)
    out = []
    for form in eligible:
        if len(out) == n:
            break
        made = make_nonce(form[0], list(form[1].sids[1:]), form[1].surfaces[1:], ctx, rng)
        if made and all(made[0].stem != o[1].stem for o in out):
            out.append((form, *made))
    return out


def layer_b_pools(ud, a_lemmas, pm, rng, stats):
    """Valid low-frequency and control words from UD: lists of (word, origin, zem, agreed)."""
    words = sorted(ud)
    rng.shuffle(words)
    low = [w for w in words if band(pm(w)) == "low"][:N_LOW]
    ctl = [w for w in words if band(pm(w)) in ("high", "mid")][:N_CONTROL]
    zem, trm = analyze(low + ctl)
    lows, ctls = [], []
    for w in low:
        agreed = sorted({a.seg for a in zem[w]} & trm[w], key=lambda s: (-s.count("-"), s))
        lem = items.lemma_of(zem[w], agreed[0] if agreed else "")
        if agreed and agreed[0].count("-") >= 1 and lem not in a_lemmas:
            lows.append((w, ud[w], zem[w], agreed, trm[w]))
    for w in ctl:
        if is_control(w, zem[w], trm[w]) and items.lemma_of(zem[w], w) not in a_lemmas:
            ctls.append((w, ud[w], zem[w], [w], trm[w]))
    stats["layer_b"] = {"low_tried": len(low), "low_kept": len(lows),
                        "control_tried": len(ctl), "control_kept": len(ctls)}
    return lows, ctls


def take_b(pool, n, used_fams):
    """First ``n`` words of ``pool`` whose family is not used by the other split."""
    out = []
    for row in pool:
        fam = items.lemma_of(row[2], row[3][0])
        if len(out) < n and fam not in used_fams:
            out.append(row)
    for row in out:
        pool.remove(row)
    return out


def main(argv: list[str]) -> int:
    """Build all candidate files and the build report."""
    out_dir = Path(argv[0]) if argv else DATA / "work" / "candidates"
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)  # noqa: S311 (reproducible sampling, not security)
    freq, total = load_freq(DATA / "work" / "trwiki_20261201_freq.tsv")
    pm = lambda w: freq.get(w, 0) * 1e6 / total  # noqa: E731
    lex = DATA / "build" / "zemlex" / "master-dictionary.dict"
    roots = load_roots(lex)
    hf = Path(os.environ.get("TRMORPH_HF_DIR", "hf"))
    ctx = {"freq": freq, "pm": pm, "total": total,
           "lexicon": {r.lemma for r in roots} | {r.stem for r in roots},
           "vocabs": [load_vocab(hf / "Bilge-9B-base@80a1afc/tokenizer.json"),
                      load_vocab(hf / "Qwen3-8B-Base@49e3418/tokenizer.json")]}
    stats: dict = {"seed": SEED, "freq_total_tokens": total}
    pool = layer_a_pool(pick_roots(roots, pm, rng), rng, stats)
    a_lemmas = set(pool)
    lows, ctls = layer_b_pools(ud_words(DATA / "raw"), a_lemmas, pm, rng, stats)
    sets, used_b = {}, set()
    for split, quota in (("pilot", PILOT), ("main", QUOTA)):
        chosen = fill_family_split(pool, rng, quota)
        nonce = nonces_for(chosen, quota["nonce"], ctx, rng)
        b_low = take_b(lows, quota["low_frequency"], used_b)
        b_ctl = take_b(ctls, quota["control"], used_b)
        used_b |= {items.lemma_of(r[2], r[3][0]) for r in b_low + b_ctl}
        sets[split] = items.assemble(split, chosen, nonce, b_low, b_ctl, ctx)
    ext = read_ecerkmen(DATA / "raw/turkish-tokenization-part1/data/boundary_dataset.csv")
    zem, trm = analyze([w for w, _ in ext])
    sets["layer_c"] = items.assemble_c(ext, zem, trm, ctx)
    for name, doc in sets.items():
        stats[f"{name}_counts"] = dict(Counter(i["category"] for i in doc["items"]))
        stats[f"{name}_families"] = len({i["family_id"] for i in doc["items"]})
        path = out_dir / f"tr_morph_v1_{name}.json"
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (out_dir / "build_report.json").write_text(
        json.dumps(stats, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
