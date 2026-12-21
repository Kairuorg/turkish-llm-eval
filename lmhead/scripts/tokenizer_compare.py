"""Compare Bilge-9B-base and Qwen3-8B-Base tokenizers on a TR/EN parallel dataset.

Runs offline (transformers 5.5.4). Hugging Face
tokenizers are the reference; special tokens are excluded (add_special_tokens=False).
Words = whitespace-separated units; chars = Unicode code points.

Usage:
    python3 tokenizer_compare.py --dataset tokenizer_bilingual.json \
        --tok bilge=/m/hf/Bilge-9B-base@80a1afc --tok qwen3=/m/hf/Qwen3-8B-Base@49e3418 \
        --out-json report.json --out-md report.md
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

LANGS = ("tr", "en")


def _stats(tokens: int, words: int, chars: int) -> dict:
    return {
        "tokens": tokens,
        "words": words,
        "chars": chars,
        "tokens_per_word": round(tokens / words, 3) if words else None,
        "chars_per_token": round(chars / tokens, 3) if tokens else None,
    }


def count_all(items: list[dict], tokenizers: dict) -> list[dict]:
    """Per item × language × tokenizer token counts (special tokens excluded)."""
    rows = []
    for it in items:
        row = {"id": it["id"], "category": it["category"]}
        for lang in LANGS:
            text = it[lang]
            row[lang] = {"text": text, "words": len(text.split()), "chars": len(text)}
            for name, tok in tokenizers.items():
                ids = tok(text, add_special_tokens=False)["input_ids"]
                row[lang][name] = {"n": len(ids), "pieces": [tok.decode([i]) for i in ids]}
        rows.append(row)
    return rows


def aggregate(rows: list[dict], names: list[str], key=None) -> dict:
    """Totals per tokenizer and language, optionally filtered by category."""
    sel = [r for r in rows if key is None or r["category"] == key]
    out: dict = {}
    for name in names:
        out[name] = {}
        for lang in LANGS:
            out[name][lang] = _stats(
                sum(r[lang][name]["n"] for r in sel),
                sum(r[lang]["words"] for r in sel),
                sum(r[lang]["chars"] for r in sel),
            )
        tr, en = out[name]["tr"]["tokens"], out[name]["en"]["tokens"]
        out[name]["tr_en_token_ratio"] = round(tr / en, 3) if en else None
    return out


def savings(agg: dict, base: str, cand: str) -> dict:
    """Token saving of ``cand`` vs ``base``: 1 - cand/base (positive = cand uses fewer)."""
    return {
        lang: round(1 - agg[cand][lang]["tokens"] / agg[base][lang]["tokens"], 4) for lang in LANGS
    }


def top_differences(rows: list[dict], base: str, cand: str, k: int = 10) -> list[dict]:
    """k items (any language) with the largest |log(base/cand)| token-count ratio."""
    scored = []
    for r in rows:
        for lang in LANGS:
            b, c = r[lang][base]["n"], r[lang][cand]["n"]
            if b and c:
                scored.append((abs(math.log(b / c)), r, lang))
    scored.sort(key=lambda x: -x[0])
    return [
        {
            "id": r["id"],
            "category": r["category"],
            "lang": lang,
            "text": r[lang]["text"],
            base: r[lang][base]["n"],
            cand: r[lang][cand]["n"],
            f"{base}_pieces": r[lang][base]["pieces"],
            f"{cand}_pieces": r[lang][cand]["pieces"],
        }
        for _, r, lang in scored[:k]
    ]


def to_markdown(report: dict, base: str, cand: str) -> str:
    lines = [
        f"# Tokenizer karşılaştırması: {cand} vs {base}",
        "",
        f"Veri seti: {report['dataset']} ({report['n_items']} TR/EN çift). "
        "Özel tokenlar hariç; kelime = boşlukla ayrılan birim.",
        "",
        "## Genel",
        "",
        "| Tokenizer | Dil | Token | Token/kelime | Karakter/token |",
        "|---|---|---|---|---|",
    ]
    for name in (cand, base):
        for lang in LANGS:
            s = report["overall"][name][lang]
            lines.append(
                f"| {name} | {lang.upper()} | {s['tokens']} | {s['tokens_per_word']} "
                f"| {s['chars_per_token']} |"
            )
    lines += ["", "| Tokenizer | TR/EN token oranı |", "|---|---|"]
    lines += [f"| {n} | {report['overall'][n]['tr_en_token_ratio']} |" for n in (cand, base)]
    sv = report["overall_savings"]
    lines += [
        "",
        f"{cand}'in {base}'e göre token tasarrufu: TR %{sv['tr'] * 100:.1f}, "
        f"EN %{sv['en'] * 100:.1f} (pozitif = {cand} daha az token).",
        "",
        "## Kategori bazında",
        "",
        f"| Kategori | {cand} TR | {base} TR | Tasarruf TR | {cand} EN | {base} EN "
        f"| Tasarruf EN | {cand} TR/EN | {base} TR/EN |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for cat, c in report["by_category"].items():
        a, s = c["totals"], c["savings"]
        lines.append(
            f"| {cat} | {a[cand]['tr']['tokens']} | {a[base]['tr']['tokens']} | %{s['tr'] * 100:.1f} "
            f"| {a[cand]['en']['tokens']} | {a[base]['en']['tokens']} | %{s['en'] * 100:.1f} "
            f"| {a[cand]['tr_en_token_ratio']} | {a[base]['tr_en_token_ratio']} |"
        )
    lines += ["", "## En belirgin 10 fark", ""]
    for i, d in enumerate(report["top_differences"], 1):
        lines += [
            f"**{i}. {d['id']} ({d['lang'].upper()})** — {cand}: {d[cand]}, {base}: {d[base]}",
            f"> {d['text']}",
            "",
            f"- {cand}: `{' | '.join(d[f'{cand}_pieces'])}`",
            f"- {base}: `{' | '.join(d[f'{base}_pieces'])}`",
            "",
        ]
    return "\n".join(lines)


def main() -> None:
    from transformers import AutoTokenizer

    p = argparse.ArgumentParser()
    p.add_argument("--dataset", required=True)
    p.add_argument("--tok", action="append", required=True, help="name=path (base first)")
    p.add_argument("--out-json", required=True)
    p.add_argument("--out-md", required=True)
    args = p.parse_args()
    data = json.loads(Path(args.dataset).read_text(encoding="utf-8"))
    tokenizers = {
        n: AutoTokenizer.from_pretrained(path) for n, path in (t.split("=", 1) for t in args.tok)
    }
    names = list(tokenizers)
    cand, base = names[0], names[1]
    rows = count_all(data["items"], tokenizers)
    overall = aggregate(rows, names)
    by_cat = {}
    for cat in data["categories"]:
        agg = aggregate(rows, names, cat)
        by_cat[cat] = {"totals": agg, "savings": savings(agg, base, cand)}
    report = {
        "dataset": Path(args.dataset).name,
        "n_items": len(rows),
        "tokenizers": args.tok,
        "special_tokens": "excluded (add_special_tokens=False)",
        "overall": overall,
        "overall_savings": savings(overall, base, cand),
        "by_category": by_cat,
        "top_differences": top_differences(rows, base, cand),
        "items": [{k: v for k, v in r.items()} for r in rows],
    }
    Path(args.out_json).write_text(json.dumps(report, ensure_ascii=False, indent=1))
    Path(args.out_md).write_text(to_markdown(report, base, cand), encoding="utf-8")
    print(
        json.dumps(
            {
                "overall_savings": report["overall_savings"],
                "tr_en": {n: overall[n]["tr_en_token_ratio"] for n in names},
            }
        )
    )


if __name__ == "__main__":
    main()
