"""Validate TR-MORPH v1 dataset files (EXPERIMENT_PROTOCOL.md §7 gate of step 4).

Checks: the schema subset it uses (required, additionalProperties, enum, const, type,
pattern, minimum, minLength, minItems, uniqueItems, $ref), and consistency:
morphemes join to the surface form, offsets equal the morpheme boundaries and are strictly
increasing inside (0, n), alternatives are inside (0, n), sample ids are unique, nonce pairs
point at each other, and no family appears in more than one of the given files.

Usage: python3 trmorph_validate.py SCHEMA.json FILE.json [FILE.json ...]  (exit 1 on errors)
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

_TYPES = {"object": dict, "array": list, "string": str, "integer": int, "boolean": bool,
          "number": (int, float), "null": type(None)}


def check(node, schema: dict, root: dict, path: str, errs: list[str]) -> None:
    """Recursive schema-subset check; appends messages to ``errs``."""
    if "$ref" in schema:
        schema = root["$defs"][schema["$ref"].split("/")[-1]]
    types = schema.get("type")
    if types:
        allowed = tuple(_TYPES[t] for t in ([types] if isinstance(types, str) else types))
        if not isinstance(node, allowed) or (isinstance(node, bool) and bool not in allowed):
            errs.append(f"{path}: type {type(node).__name__} not {types}")
            return
    if "const" in schema and node != schema["const"]:
        errs.append(f"{path}: != {schema['const']!r}")
    if "enum" in schema and node not in schema["enum"]:
        errs.append(f"{path}: {node!r} not in enum")
    if isinstance(node, str):
        if len(node) < schema.get("minLength", 0):
            errs.append(f"{path}: too short")
        if "pattern" in schema and not re.search(schema["pattern"], node):
            errs.append(f"{path}: {node!r} !~ {schema['pattern']}")
    if isinstance(node, int | float) and not isinstance(node, bool):
        if "minimum" in schema and node < schema["minimum"]:
            errs.append(f"{path}: {node} < {schema['minimum']}")
    if isinstance(node, list):
        if len(node) < schema.get("minItems", 0):
            errs.append(f"{path}: fewer than {schema['minItems']} items")
        if schema.get("uniqueItems") and len({json.dumps(x) for x in node}) != len(node):
            errs.append(f"{path}: items not unique")
        for i, x in enumerate(node):
            check(x, schema.get("items", {}), root, f"{path}[{i}]", errs)
    if isinstance(node, dict):
        props = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in node:
                errs.append(f"{path}: missing {key}")
        for key, val in node.items():
            if key in props:
                check(val, props[key], root, f"{path}.{key}", errs)
            elif schema.get("additionalProperties") is False:
                errs.append(f"{path}: unexpected {key}")


def consistency(item: dict, errs: list[str]) -> None:
    """Per-item consistency rules from the module docstring."""
    sid, word = item.get("sample_id", "?"), item["surface_form"]
    parts = [m["surface"] for m in item["morphemes"]]
    if "".join(parts) != word:
        errs.append(f"{sid}: morphemes {parts} != {word}")
    bounds, pos = [], 0
    for p in parts[:-1]:
        pos += len(p)
        bounds.append(pos)
    offs = item["surface_boundary_offsets"]
    if offs != bounds:
        errs.append(f"{sid}: offsets {offs} != morpheme boundaries {bounds}")
    for offsets in [offs] + [a["offsets"] for a in item["alternative_valid_segmentations"]]:
        if offsets != sorted(set(offsets)) or any(not 0 < o < len(word) for o in offsets):
            errs.append(f"{sid}: bad offsets {offsets}")
    if item["root_surface_length"] != len(parts[0]):
        errs.append(f"{sid}: root_surface_length")
    if item.get("n_morphemes", len(parts)) != len(parts):
        errs.append(f"{sid}: n_morphemes")


def main(argv: list[str]) -> int:
    """Validate every file; print a summary and the first errors."""
    schema = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    errs: list[str] = []
    fam_files: dict[str, set[str]] = defaultdict(set)
    for f in argv[1:]:
        doc = json.loads(Path(f).read_text(encoding="utf-8"))
        check(doc, schema, schema, Path(f).name, errs)
        ids = {it["sample_id"]: it for it in doc["items"]}
        if len(ids) != len(doc["items"]):
            errs.append(f"{f}: duplicate sample_id")
        for it in doc["items"]:
            consistency(it, errs)
            fam_files[it["family_id"]].add(f)
            pair = it.get("nonce_pair_id")
            if pair and ids.get(pair, {}).get("nonce_pair_id") != it["sample_id"]:
                errs.append(f"{it['sample_id']}: nonce pair {pair} not reciprocal")
        print(f"{Path(f).name}: {len(doc['items'])} items")
    crossing = [k for k, v in fam_files.items() if len(v) > 1]
    if crossing:
        errs.append(f"families in more than one file: {crossing[:10]} ({len(crossing)})")
    for e in errs[:40]:
        print("ERROR", e)
    print(f"errors: {len(errs)}")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
