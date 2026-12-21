"""Tests for the Faz 2 statistics, report logic and item helpers (synthetic data only)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from phase2_items import SHOTS, g2_line, labels_for, shots_text  # noqa: E402
from phase2_report import analyse, load_rows, pair_score, tr_lower  # noqa: E402
from phase2_stats import family_bootstrap, macro, spearman, wilson  # noqa: E402
from trmorph_phon import Root, realize  # noqa: E402

SHOT_ROOTS = {"ev": Root("ev", "ev", "noun"), "kitap": Root("kitap", "kitap", "noun", voicing=True),
              "gel": Root("gelmek", "gel", "verb", aorist="I"), "okul": Root("okul", "okul", "noun")}


def test_shots_are_generator_outputs():
    for stem, chain, word in SHOTS:
        assert realize(SHOT_ROOTS[stem], chain).word == word
    assert shots_text().count("\n") == 4
    assert g2_line("ev", ["PL", "LOC"]) == "ev + çoğul + bulunma ="
    assert labels_for(["LIK"]) is None


def test_macro_and_bootstrap_constant_scores():
    rows = [(f"f{i}", "UU/all", [1.0, 0.0]) for i in range(10)]
    rows += [(f"g{i}", "SB/all", [0.5, 0.0]) for i in range(10)]
    stat = lambda t: {"a": macro(t, ["UU/all", "SB/all"], 0),  # noqa: E731
                      "b": macro(t, ["UU/all", "SB/all"], 1)}
    out = family_bootstrap(rows, stat, n_boot=200)
    assert out["a"]["point"] == pytest.approx(0.75)
    assert out["b"]["lo"] == out["b"]["hi"] == 0.0
    assert 0.5 <= out["a"]["lo"] <= 0.75 <= out["a"]["hi"] <= 1.0


def test_spearman_and_wilson():
    assert spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    lo, hi = wilson(5, 10)
    assert lo == pytest.approx(0.2366, abs=1e-3) and hi == pytest.approx(0.7634, abs=1e-3)


def test_tr_lower():
    assert tr_lower("IŞIK") == "ışık" and tr_lower("İzmir") == "izmir"


def _write_rows(path: Path, items, ll_correct: float, ll_wrong: float) -> None:
    lines = [{"meta": {}}]
    for it in items:
        for task in ("g1", "rerun"):
            for fr in ("F1", "F2") if task == "g1" else ("F1",):
                for form, ll in (("correct", ll_correct), ("wrong", ll_wrong)):
                    lines.append({"task": task, "id": it["id"], "frame": fr, "form": form,
                                  "ll": ll, "n_tok": 3, "n_bytes": 9, "tok_lp": []})
    path.write_text("\n".join(json.dumps(x) for x in lines) + "\n")


def test_analyse_endpoint(tmp_path):
    items = [{"id": f"i{k}", "family_id": f"f{k}", "vtype": t, "root_type": r,
              "frequency_band": "absent"}
             for k, (t, r) in enumerate([("UU", "real"), ("UU", "nonce"), ("SB", "real"),
                                         ("SB", "nonce")] * 5)]
    doc = {"g1": items, "g2": {"items": []}}
    _write_rows(tmp_path / "a.jsonl", items, -10.0, -12.0)
    _write_rows(tmp_path / "b.jsonl", items, -12.0, -10.0)
    runs = {"bilge": load_rows(str(tmp_path / "a.jsonl")),
            "qwen3": load_rows(str(tmp_path / "b.jsonl"))}
    assert pair_score(runs["bilge"]["g1"], "i0", "F1") == 1.0
    args = argparse.Namespace(fp32=None, human=None, bf1=None)
    rep = analyse(doc, runs, ["bilge", "qwen3"], ["UU", "SB"], args)
    ep = rep["F1_raw"]
    assert ep["bilge|macro"]["point"] == 1.0 and ep["qwen3|macro"]["point"] == 0.0
    assert ep["diff|macro"]["point"] == 1.0
    assert ep["bilge|real_minus_nonce"]["point"] == 0.0
    assert rep["determinism"]["bilge"]["pass"]
    assert rep["pilot_checks"]["min_per_type"]["UU"] is False  # 10 < 15
