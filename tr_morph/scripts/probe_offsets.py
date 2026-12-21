"""Offset probe for TR-MORPH v1 step 3 (METRIC_DEFINITIONS.md §2, §8).

Checks, on synthetic strings only (no dataset words, no model weights), that:
  1. fast-tokenizer offsets are code points (token texts rebuild the word from offsets);
  2. byte-level splits of multi-byte characters show up as overlapping offsets, which is what
     ``trmorph_boundaries.word_boundaries`` uses to flag ``byte_split``.

Run offline: python3 probe_offsets.py NAME=/path/tokenizer.json [...]
Prints one JSON object per (tokenizer, string, condition) and a summary line per tokenizer.
Exit 0 only if every NFC case (C1, C2) passes both checks; NFD cases are reported only.
"""

from __future__ import annotations

import json
import sys
import unicodedata
from pathlib import Path

from tokenizers import Tokenizer

sys.path.insert(0, str(Path(__file__).resolve().parent))
from trmorph_boundaries import word_boundaries  # noqa: E402

# Reason: synthetic or very common strings only; rare Turkish letters (ğ, ı, İ, ş, ç, ö, ü) in
# odd positions make byte splits likely. None of these come from the TR-MORPH dataset.
PROBES = [
    "kitaplarımdan", "ağaçlığımızdan", "çığlıkçılığı", "İğdırlılaştıramadıklarımızdan",
    "şğışğı", "ğğğ", "üöçşığ", "telgümlerimizden", "zığrakçılık", "Öğüşçü",
]


def _char_byte_split(enc, text: str) -> bool:
    """Ground truth: some token's bytes start in the middle of a UTF-8 character."""
    starts, pos = set(), 0
    for ch in text:
        starts.add(pos)
        pos += len(ch.encode("utf-8"))
    byte_pos = 0
    for tok in enc.tokens:
        if byte_pos not in starts:
            return True
        byte_pos += len(_token_bytes(tok))
    return False


_BYTE_DECODER: dict[str, int] = {}


def _token_bytes(tok: str) -> bytes:
    """Map a GPT-2 style byte-level token string back to its raw bytes."""
    if not _BYTE_DECODER:
        bs = list(range(ord("!"), ord("~") + 1)) + list(range(ord("¡"), ord("¬") + 1))
        bs += list(range(ord("®"), ord("ÿ") + 1))
        cs, n = bs[:], 0
        for b in range(256):
            if b not in bs:
                bs.append(b)
                cs.append(256 + n)
                n += 1
        _BYTE_DECODER.update({chr(c): b for b, c in zip(bs, cs, strict=True)})
    return bytes(_BYTE_DECODER[c] for c in tok)


def probe(name: str, path: str) -> dict:
    """Probe one tokenizer; return summary counts of the gating (NFC) conditions."""
    tk = Tokenizer.from_file(path)
    added = {t.content for t in tk.get_added_tokens_decoder().values()}
    stats = {"cases": 0, "rebuild_ok": 0, "flag_agree": 0, "true_splits": 0}
    nfd = dict(stats)
    for word in PROBES:
        for cond, text, start in (("C1", word, 0), ("C2", " " + word, 1),
                                  ("NFD", " " + unicodedata.normalize("NFD", word), 1)):
            enc = tk.encode(text, add_special_tokens=False)
            special = [t in added for t in enc.tokens]
            res = word_boundaries(enc.offsets, special, start, len(text))
            # Reason: a normalizing tokenizer (Qwen3: NFC) tokenizes the normalized text while
            # offsets point into the original; ground truth is computed on what it tokenized.
            seen = tk.normalizer.normalize_str(text) if tk.normalizer else text
            truth = _char_byte_split(enc, seen)
            rebuild = b"".join(_token_bytes(t) for t in enc.tokens) == seen.encode("utf-8")
            spans_ok = enc.offsets[-1][1] == len(text) and all(
                0 <= s <= e <= len(text) for s, e in enc.offsets
            )
            # Reason: NFD is a descriptive robustness check (EXPERIMENT_PROTOCOL.md §5); with a
            # normalizer, end offsets of composed characters can fall short, so it does not gate.
            bucket = nfd if cond == "NFD" else stats
            bucket["cases"] += 1
            bucket["rebuild_ok"] += rebuild and spans_ok
            bucket["flag_agree"] += res.byte_split == truth
            bucket["true_splits"] += truth
            print(json.dumps({
                "tok": name, "cond": cond, "text": text, "tokens": enc.tokens,
                "offsets": enc.offsets, "boundaries": sorted(res.boundaries),
                "byte_split_flag": res.byte_split, "byte_split_truth": truth,
                "rebuild_ok": rebuild, "spans_ok": spans_ok,
            }, ensure_ascii=False))
    print(json.dumps({"tok": name, "summary": stats, "nfd": nfd}, ensure_ascii=False))
    return stats


def main(argv: list[str]) -> int:
    """Probe each NAME=path argument; exit 1 if any check fails."""
    ok = True
    for arg in argv:
        name, path = arg.split("=", 1)
        s = probe(name, path)
        ok &= s["rebuild_ok"] == s["cases"] and s["flag_agree"] == s["cases"]
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
