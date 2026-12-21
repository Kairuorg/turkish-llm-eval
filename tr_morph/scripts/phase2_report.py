"""TR-MORPH Faz 2 analysis (PHASE2_PROTOCOL.md §3, §6): written before any model output.

Usage:
    python3 phase2_report.py OUT.json DATA.json bilge=ROWS qwen3=ROWS \
        [--fp32 bilge=ROWS qwen3=ROWS] [--bf1 BF1.json] [--human SHEET.csv KEY.json] \
        [--exclude-types T,T]

Pair score: 1 if LL(correct) > LL(wrong), 0.5 if equal, else 0. Primary: frame F1, raw LL,
macro accuracy over violation types, all roots; per model and Bilge − Qwen3.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import unicodedata
from collections import defaultdict
from pathlib import Path

from phase2_stats import acc, family_bootstrap, macro, spearman, wilson
from trmorph_violate import TYPES

NONCE_TYPES = ("UU", "YU", "SB", "YM", "KH", "ES")
METHODS = {"raw": lambda r: r["ll"], "per_byte": lambda r: r["ll"] / r["n_bytes"],
           "per_tok": lambda r: r["ll"] / r["n_tok"]}
FP32_MIN_AGREE, DET_MAX_DLL, MIN_PER_TYPE, HUMAN_MIN = 0.98, 1e-4, 15, 0.80


def load_rows(path: str) -> dict:
    """{'meta', 'g1': {(id, frame, form): row}, 'g2': {id: row}, 'rerun': {...}}."""
    out: dict = {"g1": {}, "g2": {}, "rerun": {}}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if "meta" in r:
            out["meta"] = r["meta"]
        elif r.get("task") in ("g1", "rerun"):
            out[r["task"]][(r["id"], r["frame"], r["form"])] = r
        elif r.get("task") == "g2":
            out["g2"][r["id"]] = r
    return out


def pair_score(rows: dict, iid: str, frame: str, method: str = "raw") -> float:
    f = METHODS[method]
    a, b = f(rows[(iid, frame, "correct")]), f(rows[(iid, frame, "wrong")])
    return 1.0 if a > b else 0.5 if a == b else 0.0


def margin(rows: dict, iid: str, frame: str) -> float:
    return rows[(iid, frame, "correct")]["ll"] - rows[(iid, frame, "wrong")]["ll"]


def _stat(models: list[str], types: list[str]):
    """Named values from group totals: macro per model, diff, per type, real vs nonce."""
    nt = [t for t in types if t in NONCE_TYPES]

    def stat(t):
        out = {}
        for m, name in enumerate(models):
            out[f"{name}|macro"] = macro(t, [f"{x}/all" for x in types], m)
            for x in types:
                out[f"{name}|type={x}"] = acc(t, f"{x}/all", m)
            real = macro(t, [f"{x}/real" for x in nt], m)
            nonce = macro(t, [f"{x}/nonce" for x in nt], m)
            out[f"{name}|real_macro"], out[f"{name}|nonce_macro"] = real, nonce
            out[f"{name}|real_minus_nonce"] = real - nonce
        if len(models) == 2:
            for k in [k for k in out if k.startswith(models[0] + "|")]:
                key = k.split("|", 1)[1]
                out[f"diff|{key}"] = out[k] - out[f"{models[1]}|{key}"]
        return out

    return stat


def bootstrap_rows(items, runs, models, frame, method):
    """Rows with every item counted in its type ('all') and its type × root type group.

    The two groups are disjoint keys, so group totals stay exact and each family is still
    resampled as one unit.
    """
    rows = []
    for it in items:
        s = [pair_score(runs[m]["g1"], it["id"], frame, method) for m in models]
        rows.append((it["family_id"], f"{it['vtype']}/all", s))
        rows.append((it["family_id"], f"{it['vtype']}/{it['root_type']}", s))
    return rows


def descriptives(items, runs, models, frame: str = "F1") -> dict:
    """Equal-token subset, margin distribution, margin ~ Δtokens, frequency band."""
    out: dict = {}
    for m in models:
        g = runs[m]["g1"]
        by_type, eq, band = defaultdict(list), defaultdict(list), defaultdict(list)
        dm, dt = [], []
        for it in items:
            mg = margin(g, it["id"], frame)
            ntc, ntw = (g[(it["id"], frame, f)]["n_tok"] for f in ("correct", "wrong"))
            sc = pair_score(g, it["id"], frame)
            by_type[it["vtype"]].append(mg)
            dm.append(mg)
            dt.append(ntc - ntw)
            if ntc == ntw:
                eq[it["vtype"]].append(sc)
            if it["root_type"] == "real":
                band[it["frequency_band"]].append(sc)
        out[m] = {
            "margin_quartiles": {t: _quartiles(v) for t, v in by_type.items()},
            "equal_tokens": {t: {"n": len(v), "acc": sum(v) / len(v)} for t, v in eq.items()},
            "equal_tokens_macro": _mean([sum(v) / len(v) for v in eq.values()]),
            "spearman_margin_vs_dtok": spearman(dm, dt),
            "freq_band_real": {b: {"n": len(v), "acc": sum(v) / len(v)} for b, v in band.items()},
        }
    return out


def _mean(v):
    return sum(v) / len(v) if v else math.nan


def _quartiles(v):
    s = sorted(v)
    q = lambda p: s[min(len(s) - 1, int(p * (len(s) - 1) + 0.5))]  # noqa: E731
    return {"n": len(s), "q1": q(0.25), "median": q(0.5), "q3": q(0.75)}


def g2_summary(doc, runs, models) -> dict:
    """Exact match (NFC, Turkish lower-case) per model and root type, with Wilson intervals."""
    out = {}
    for m in models:
        res = defaultdict(lambda: [0, 0])
        for it in doc["g2"]["items"]:
            r = runs[m]["g2"].get(it["id"])
            if r is None:
                continue
            hit = tr_lower(r["answer"]) == tr_lower(it["target"])
            for k in (it["root_type"], "all"):
                res[k][0] += hit
                res[k][1] += 1
        out[m] = {k: {"n": n, "exact": h / n, "ci": wilson(h, n)} for k, (h, n) in res.items()}
    return out


def tr_lower(s: str) -> str:
    """NFC and Turkish lower-casing (I → ı, İ → i)."""
    return unicodedata.normalize("NFC", s).replace("I", "ı").replace("İ", "i").lower()


def determinism(runs, models) -> dict:
    out = {}
    for m in models:
        g, rr = runs[m]["g1"], runs[m]["rerun"]
        d = [abs(r["ll"] - g[k]["ll"]) for k, r in rr.items()]
        ids = {k[0] for k in rr}
        same = all((margin(rr, i, "F1") > 0) == (margin(g, i, "F1") > 0) for i in ids)
        out[m] = {"n": len(d), "max_abs_dll": max(d) if d else math.nan,
                  "pass": bool(d) and max(d) <= DET_MAX_DLL and same}
    return out


def fp32_check(runs, fp32, models) -> dict:
    out = {}
    for m in models:
        f, g = fp32[m]["g1"], runs[m]["g1"]
        keys = sorted({(k[0], k[1]) for k in f})
        agree = [(margin(f, i, fr) > 0) == (margin(g, i, fr) > 0) for i, fr in keys]
        dm = [abs(margin(f, i, fr) - margin(g, i, fr)) for i, fr in keys]
        rate = sum(agree) / len(agree) if agree else math.nan
        out[m] = {"n": len(agree), "sign_agreement": rate, "max_abs_dmargin": max(dm or [0]),
                  "pass": rate >= FP32_MIN_AGREE}
    return out


def human(sheet: str, key: str, items) -> dict:
    """Native-speaker agreement per type: share of pairs where the marked form is the wrong one."""
    k = json.loads(Path(key).read_text(encoding="utf-8"))
    vt = {it["id"]: it["vtype"] for it in items}
    res = defaultdict(lambda: defaultdict(int))
    with Path(sheet).open(encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            mark = row["yanlis_olan (A/B/ikisi/hicbiri)"].strip().upper()
            if not mark:
                continue
            t = vt.get(k[row["no"]]["id"], "?")
            outcome = "agree" if mark == k[row["no"]]["wrong"] else mark.lower()
            res[t][outcome] += 1
            res[t]["n"] += 1
    return {t: {**v, "agreement": v["agree"] / v["n"], "flag": v["agree"] / v["n"] < HUMAN_MIN}
            for t, v in res.items()}


def faz1_relation(items, runs, models, bf1_path: str) -> dict:
    """Mean Faz 1 word BF1 (C4) of the correct form, by pair outcome; descriptive only."""
    bf1 = json.loads(Path(bf1_path).read_text(encoding="utf-8"))
    out = {}
    for m in models:
        groups = defaultdict(list)
        for it in items:
            s = pair_score(runs[m]["g1"], it["id"], "F1")
            groups["pair_correct" if s == 1 else "pair_not_correct"].append(bf1[it["id"]][m])
        out[m] = {k: {"n": len(v), "mean_bf1": _mean(v)} for k, v in groups.items()}
    return out


def parse_kv(pairs: list[str]) -> dict[str, str]:
    return dict(p.split("=", 1) for p in pairs)


def analyse(doc, runs, models, types, args) -> dict:
    items = [it for it in doc["g1"] if all((it["id"], "F1", "correct") in runs[m]["g1"]
                                          for m in models)]
    rep: dict = {"n_items": len(items), "types": types, "models": models,
                 "per_type_n": {t: sum(it["vtype"] == t for it in items) for t in TYPES}}
    stat = _stat(models, types)
    for frame, method in (("F1", "raw"), ("F2", "raw"), ("F1", "per_byte"), ("F1", "per_tok")):
        rep[f"{frame}_{method}"] = family_bootstrap(
            bootstrap_rows([i for i in items if i["vtype"] in types], runs, models, frame,
                           method), stat)
    rep["descriptives_F1"] = descriptives(items, runs, models)
    rep["g2"] = g2_summary(doc, runs, models)
    rep["determinism"] = determinism(runs, models)
    if args.fp32:
        rep["fp32_check"] = fp32_check(runs, {m: load_rows(p) for m, p in
                                              parse_kv(args.fp32).items()}, models)
    if args.human:
        rep["human_check"] = human(args.human[0], args.human[1], doc["g1"])
    if args.bf1:
        rep["faz1_relation"] = faz1_relation(items, runs, models, args.bf1)
    rep["pilot_checks"] = {"min_per_type": {t: n >= MIN_PER_TYPE for t, n in
                                            rep["per_type_n"].items()},
                           "determinism": all(v["pass"] for v in rep["determinism"].values())}
    if args.fp32:
        rep["pilot_checks"]["fp32"] = all(v["pass"] for v in rep["fp32_check"].values())
    return rep


def main() -> None:
    a = argparse.ArgumentParser()
    a.add_argument("out")
    a.add_argument("data")
    a.add_argument("runs", nargs="+")
    a.add_argument("--fp32", nargs="+")
    a.add_argument("--bf1")
    a.add_argument("--human", nargs=2)
    a.add_argument("--exclude-types", default="")
    args = a.parse_args()
    doc = json.loads(Path(args.data).read_text(encoding="utf-8"))
    paths = parse_kv(args.runs)
    models = list(paths)
    runs = {m: load_rows(p) for m, p in paths.items()}
    excl = set(filter(None, args.exclude_types.split(",")))
    rep = analyse(doc, runs, models, [t for t in TYPES if t not in excl], args)
    rep["excluded_types"] = sorted(excl)
    Path(args.out).write_text(json.dumps(rep, ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
