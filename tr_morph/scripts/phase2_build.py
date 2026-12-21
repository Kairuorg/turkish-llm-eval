"""Build TR-MORPH Faz 2 candidate sets: G1 minimal pairs and G2 paradigm items (pilot + main).

Usage: python3 phase2_build.py [OUT_DIR]   (default DATA/phase2/candidates)
Design: PHASE2_PROTOCOL.md §2, §4 and Ek 2. Deterministic: every random choice uses
random.Random(SEED). Families (roots) never cross pilot/main. Also writes the blind
native-speaker check sheet (100 pilot pairs) and its key.
"""

from __future__ import annotations

import csv
import json
import os
import random
import sys
from collections import Counter
from pathlib import Path

from phase2_items import G2_SHOT_ROOTS, g1_item, g2_item, labels_for, shots_text
from trmorph_analyzers import DATA
from trmorph_build import analyze, load_freq
from trmorph_generate import chains_for
from trmorph_lexicon import load_roots
from trmorph_nonce import candidate_root, load_vocab, nonce_rejected
from trmorph_phon import BACK, Root, last_vowel, vowel_count
from trmorph_violate import TYPES, violations

SEED = 2027
G1_QUOTA = {"pilot": 10, "main": 75}  # per violation type and root type
G2_QUOTA = {"pilot": 20, "main": 150}  # per root type
NONCE_TYPES = ("UU", "YU", "SB", "YM", "KH", "ES")  # UD: real roots only (Ek 2 #3)
MAX_PER_FAMILY = 2
POOL_PER_TYPE = 1500
N_HUMAN = 100


def real_candidates(roots, pm, rng):
    """(root, chain, real, vtype, wrong) per type and G2 (…, None, None) for frequent roots.

    At most MAX_PER_FAMILY chains per root and type (random chain order) so that the pools
    spread over many roots.
    """
    frequent = [r for r in roots if pm(r.lemma) >= 1 and r.lemma not in G2_SHOT_ROOTS]
    rare_vd = [r for r in roots if r.vowel_drop and pm(r.lemma) < 1]  # Reason: Ek 2 #5
    rng.shuffle(frequent)
    rng.shuffle(rare_vd)
    per_type: dict[str, list] = {t: [] for t in TYPES}
    g2: list = []
    for root in frequent + rare_vd:
        only_ud = pm(root.lemma) < 1
        chains = list(chains_for(root.pos))
        rng.shuffle(chains)
        taken: Counter = Counter()
        for chain in chains:
            real, out = violations(root, chain)
            for t, wrong in out.items():
                if only_ud and t != "UD":
                    continue
                if taken[t] < MAX_PER_FAMILY and len(per_type[t]) < POOL_PER_TYPE:
                    per_type[t].append((root, chain, real, t, wrong))
                    taken[t] += 1
            if not only_ud and labels_for(chain) and taken["g2"] < MAX_PER_FAMILY and len(g2) < POOL_PER_TYPE:
                g2.append((root, chain, real, None, None))
                taken["g2"] += 1
    return per_type, g2


def validate_real(per_type, g2, freq, stats):
    """Keep candidates whose root is monomorphemic, whose correct form both analyzers segment
    exactly as generated, and whose wrong form is unattested and unanalyzable."""
    rows = [c for cs in per_type.values() for c in cs] + g2
    words = {c[0].stem for c in rows} | {c[2].word for c in rows} | {c[4] for c in rows if c[4]}
    zem, trm = analyze(sorted(words))

    def ok(c):
        root, _, real, _, wrong = c
        mono = zem[root.stem] and all(a.seg == root.stem for a in zem[root.stem])
        agreed = {a.seg for a in zem[real.word]} & trm[real.word]
        good = mono and root.stem in trm[root.stem] and "-".join(real.surfaces) in agreed
        return good and (wrong is None or (not freq.get(wrong) and not zem[wrong]))

    out = {t: [c for c in cs if ok(c)] for t, cs in per_type.items()}
    stats["g1_real_validity"] = {t: {"tried": len(per_type[t]), "kept": len(out[t])}
                                 for t in TYPES}
    g2_ok = [c for c in g2 if ok(c)]
    stats["g2_real_validity"] = {"tried": len(g2), "kept": len(g2_ok)}
    return out, g2_ok


def make_nonce(c, vtype, ctx, rng, tries: int = 400):
    """A nonce root realizing the same suffix surfaces (and the same violation type)."""
    root, chain, real, _, _ = c
    voicing = vtype == "YM"
    if voicing and vowel_count(root.stem) < 2:
        return None
    for _ in range(tries):
        stem = candidate_root(root, rng)
        if stem is None:
            continue
        if voicing:
            stem = stem[:-1] + "k"  # Reason: nonce codas are s/ş only; YM needs k (Ek 2 #3)
        lemma = stem + (("mak" if last_vowel(stem) in BACK else "mek") if root.pos == "verb"
                        else "")
        n = Root(lemma, stem, root.pos, voicing=voicing, aorist=root.aorist)
        nreal, out = violations(n, chain)
        if nreal.surfaces[1:] != real.surfaces[1:] or nonce_rejected(stem, lemma, nreal.word,
                                                                      ctx):
            continue
        if vtype is None:
            return (n, chain, nreal, None, None)
        if vtype in out and not ctx["freq"].get(out[vtype]):
            return (n, chain, nreal, vtype, out[vtype])
    return None


def take(cands, n, fam_count, used_other, fam_of):
    """First ``n`` candidates whose family is free in the other split and under the cap."""
    out = []
    for c in cands:
        f = fam_of(c)
        if len(out) == n:
            break
        if f in used_other or fam_count[f] >= MAX_PER_FAMILY:
            continue
        fam_count[f] += 1
        out.append(c)
    for c in out:
        cands.remove(c)
    return out


def fam_of(c) -> str:
    root = c[0]
    return root.lemma if root.lemma in _REAL_LEMMAS else "nonce:" + root.stem


_REAL_LEMMAS: set[str] = set()


def build_split(split, pools, g2_pool, ctx, rng, used_other):
    """G1 and G2 rows of one split."""
    fam_count: Counter = Counter()
    g1, g2 = [], []
    for t in TYPES:
        n = G1_QUOTA[split] * (1 if t in NONCE_TYPES else 2)  # Reason: UD real only (Ek 2 #3)
        g1 += [("real", c) for c in take(pools[t], n, fam_count, used_other, fam_of)]
    g2 += [("real", c) for c in take(g2_pool, G2_QUOTA[split], fam_count, used_other, fam_of)]
    for t in NONCE_TYPES:
        made = 0
        for c in list(pools[t]):
            if made == G1_QUOTA[split]:
                break
            nc = make_nonce(c, t, ctx, rng)
            if nc and fam_count[fam_of(nc)] == 0:
                fam_count[fam_of(nc)] += 1
                g1.append(("nonce", nc))
                made += 1
    made = 0
    for c in list(g2_pool):
        if made == G2_QUOTA[split]:
            break
        nc = make_nonce(c, None, ctx, rng)
        if nc and fam_count[fam_of(nc)] == 0:
            fam_count[fam_of(nc)] += 1
            g2.append(("nonce", nc))
            made += 1
    return g1, g2, set(fam_count)


def check_nonce_wrong(g1, freq, stats, split):
    """Drop nonce pairs whose wrong form Zemberek can analyze (same rule as real pairs)."""
    zem, _ = analyze([c[4] for kind, c in g1 if kind == "nonce"] or ["ev"])
    kept = [(k, c) for k, c in g1 if k == "real" or not zem.get(c[4])]
    stats[f"{split}_nonce_wrong_dropped"] = len(g1) - len(kept)
    return kept


def human_sheet(items, out_dir, rng):
    """Blind A/B sheet for the native-speaker check and its key (Ek 1 #4)."""
    pick = rng.sample(items, min(N_HUMAN, len(items)))
    key = {}
    with (out_dir / "phase2_human_check.csv").open("w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["no", "A", "B", "yanlis_olan (A/B/ikisi/hicbiri)", "not"])
        for k, it in enumerate(pick, 1):
            flip = rng.random() < 0.5
            a, b = (it["wrong"], it["correct"]) if flip else (it["correct"], it["wrong"])
            w.writerow([k, a, b, "", ""])
            key[str(k)] = {"id": it["id"], "wrong": "A" if flip else "B"}
    (out_dir / "phase2_human_check_key.json").write_text(json.dumps(key, indent=1) + "\n")


def main(argv: list[str]) -> int:
    """Build pilot and main Faz 2 sets and the build report."""
    out_dir = Path(argv[0]) if argv else DATA / "phase2" / "candidates"
    out_dir.mkdir(parents=True, exist_ok=True)
    rng = random.Random(SEED)  # noqa: S311 (reproducible sampling, not security)
    freq, total = load_freq(DATA / "work" / "trwiki_20261201_freq.tsv")
    pm = lambda w: freq.get(w, 0) * 1e6 / total  # noqa: E731
    roots = load_roots(DATA / "build" / "zemlex" / "master-dictionary.dict")
    _REAL_LEMMAS.update(r.lemma for r in roots)
    hf = Path(os.environ.get("TRMORPH_HF_DIR", "hf"))
    ctx = {"freq": freq, "pm": pm, "lexicon": {r.lemma for r in roots} | {r.stem for r in roots},
           "vocabs": [load_vocab(hf / "Bilge-9B-base@80a1afc/tokenizer.json"),
                      load_vocab(hf / "Qwen3-8B-Base@49e3418/tokenizer.json")]}
    stats: dict = {"seed": SEED}
    per_type, g2 = real_candidates(roots, pm, rng)
    pools, g2_pool = validate_real(per_type, g2, freq, stats)
    used: set[str] = set()
    for split in ("pilot", "main"):
        g1, g2_rows, fams = build_split(split, pools, g2_pool, ctx, rng, used)
        used |= fams
        g1 = check_nonce_wrong(g1, freq, stats, split)
        doc = {"version": "tr_morph_v1_phase2", "split": split, "seed": SEED,
               "frames": {"F1": "Metinde {w} sözcüğü geçiyor.", "F2": " {w}."},
               "g1": [g1_item(split, i, k, c, fam_of(c), pm) for i, (k, c) in enumerate(g1, 1)],
               "g2": {"shots": shots_text(),
                      "items": [g2_item(split, i, k, c, fam_of(c)) for i, (k, c)
                                in enumerate(g2_rows, 1)]}}
        stats[f"{split}_g1"] = dict(Counter(f"{i['vtype']}/{i['root_type']}" for i in doc["g1"]))
        stats[f"{split}_g2"] = dict(Counter(i["root_type"] for i in doc["g2"]["items"]))
        stats[f"{split}_families"] = len(fams)
        (out_dir / f"phase2_{split}.json").write_text(
            json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        if split == "pilot":
            human_sheet(doc["g1"], out_dir, rng)
    (out_dir / "build_report.json").write_text(json.dumps(stats, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
