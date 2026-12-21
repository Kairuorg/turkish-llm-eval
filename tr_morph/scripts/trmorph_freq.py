"""Word frequency list from a Turkish Wikipedia dump (PREREGISTRATION.md Ek 1 #1).

Counts lower-cased (Turkish rules) letter-only word forms in article wikitext. Only counts are
written; no corpus text leaves this script. Markup removal is deliberately rough: the output
is a frequency proxy, not a cleaned corpus.

Usage: python3 trmorph_freq.py OUT.tsv DUMP1.bz2 [DUMP2.bz2 ...]
Output: TSV "word<TAB>count", sorted by count desc then word; first line "#total<TAB>N".
"""

from __future__ import annotations

import bz2
import re
import sys
from collections import Counter
from multiprocessing import Pool

_TEXT = re.compile(r"<text\b[^>]*>(.*?)</text>", re.S)
_NS0 = re.compile(r"<ns>0</ns>")
_TEMPLATE = re.compile(r"\{\{[^{}]*\}\}")
_REF = re.compile(r"<ref[^>]*?/>|<ref.*?</ref>", re.S)
_TAG = re.compile(r"<[^>]+>")
_NSLINK = re.compile(r"\[\[[^\]|:]+:[^\]]*\]\]")
_TABLE_LINE = re.compile(r"^\s*(?:\{\||\|\}|\||!).*$", re.M)
_LINK = re.compile(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]")
_EXTLINK = re.compile(r"\[https?://\S+\s*([^\]]*)\]")
_ENTITY = re.compile(r"&[a-z]+;|&#\d+;")
_WORD = re.compile(r"[a-zçğıöşüâîû]+")
_LOWER = str.maketrans({"I": "ı", "İ": "i"})


def tr_lower(text: str) -> str:
    """Lower-case with Turkish dotted/dotless i rules."""
    return text.translate(_LOWER).lower()


def clean(wikitext: str) -> str:
    """Strip common wiki markup (tables and namespaced links dropped); keep link text."""
    import html

    text = html.unescape(wikitext)
    text = _REF.sub(" ", text)
    for _ in range(3):  # Reason: nested templates; three passes cover nearly all of them.
        text = _TEMPLATE.sub(" ", text)
    text = _TABLE_LINE.sub(" ", text)
    text = _NSLINK.sub(" ", text)  # Reason: [[Kategori:..]], [[Dosya:..]] are not running text.
    text = _LINK.sub(r"\1", text)
    text = _EXTLINK.sub(r"\1", text)
    text = _TAG.sub(" ", text)
    return _ENTITY.sub(" ", text)


def count_dump(path: str) -> Counter:
    """Count word forms in the main-namespace pages of one bz2 dump part."""
    counts: Counter = Counter()
    page: list[str] = []
    with bz2.open(path, "rt", encoding="utf-8") as fh:
        for line in fh:
            if "<page>" in line:
                page = []
            page.append(line)
            if "</page>" in line:
                raw = "".join(page)
                if _NS0.search(raw) and "<redirect" not in raw:
                    m = _TEXT.search(raw)
                    if m:
                        counts.update(_WORD.findall(tr_lower(clean(m.group(1)))))
                page = []
    return counts


def main(argv: list[str]) -> int:
    """Count all dump parts in parallel and write the TSV."""
    out, dumps = argv[0], argv[1:]
    with Pool(min(len(dumps), 4)) as pool:
        parts = pool.map(count_dump, dumps)
    total: Counter = Counter()
    for c in parts:
        total.update(c)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(f"#total\t{sum(total.values())}\n")
        for word, n in sorted(total.items(), key=lambda kv: (-kv[1], kv[0])):
            fh.write(f"{word}\t{n}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
