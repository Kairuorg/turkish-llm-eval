"""Nonce roots for TR-MORPH v1 (EXPERIMENT_PROTOCOL.md §3.3).

A nonce root is built for one real layer-A word (its structural pair) so that the same suffix
chain surfaces identically: same syllable count, same last vowel, same final sound class
(vowel / voiceless / voiced consonant). Nonce roots never alternate (no voicing, drop or
doubling), so pairs are only made for real words whose root did not alternate.

Rejection rules (fixed before data):
  * nonce root and full form have frequency 0 in the frequency list;
  * no word of the frequency list (count ≥ 1) is within edit distance 1 of either;
  * the nonce root is not a Zemberek lexicon entry;
  * the nonce root (with and without a leading space) is not one token in either vocabulary.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

from trmorph_phon import BACK, VOWELS, Root, last_vowel, realize, vowel_count

LETTERS = "abcçdefgğhıijklmnoöprsştuüvyz"
_ONSETS = "bcçdfghklmnprsştvyz"
_CODA_VOICED = "lmnrz"
_CODA_VOICELESS = "sş"
_FRONT_UNROUNDED, _BACK_UNROUNDED = "ei", "aı"



def _byte_encoder() -> dict[int, str]:
    """GPT-2 bytes_to_unicode table, used by both byte-level BPE vocabularies."""
    bs = list(range(ord("!"), ord("~") + 1)) + list(range(ord("¡"), ord("¬") + 1))
    bs += list(range(ord("®"), ord("ÿ") + 1))
    cs, n = bs[:], 0
    for b in range(256):
        if b not in bs:
            bs.append(b)
            cs.append(256 + n)
            n += 1
    return {b: chr(c) for b, c in zip(bs, cs, strict=True)}


_ENC = _byte_encoder()


def byte_level(text: str) -> str:
    """Byte-level BPE spelling of ``text`` (space becomes 'Ġ')."""
    return "".join(_ENC[b] for b in text.encode("utf-8"))


def load_vocab(tokenizer_json: Path) -> set[str]:
    """Token strings of a tokenizer.json vocabulary (model vocab plus added tokens)."""
    data = json.loads(tokenizer_json.read_text(encoding="utf-8"))
    vocab = set(data["model"]["vocab"])
    vocab |= {t["content"] for t in data.get("added_tokens", [])}
    return vocab


def neighbors1(word: str) -> set[str]:
    """All strings at edit distance exactly 1 (Turkish alphabet)."""
    out = set()
    for i in range(len(word) + 1):
        for ch in LETTERS:
            out.add(word[:i] + ch + word[i:])
        if i < len(word):
            out.add(word[:i] + word[i + 1:])
            for ch in LETTERS:
                out.add(word[:i] + ch + word[i + 1:])
    out.discard(word)
    return out


def _vowel_after(prev: str, rng: random.Random) -> str:
    """A vowel harmonic with ``prev`` (o/ö only in the first syllable)."""
    back = prev in BACK
    if prev in "oöuü":
        return rng.choice("ua" if back else "üe")
    return rng.choice(_BACK_UNROUNDED if back else _FRONT_UNROUNDED)


def candidate_root(real: Root, rng: random.Random) -> str | None:
    """A random nonce root shaped like ``real.stem``, or None if the vowels did not fit.

    Shape: same syllable count, harmonic vowels ending in the same last vowel, same final
    sound class.
    """
    vowels = [rng.choice("aeıioöuü")]
    for _ in range(vowel_count(real.stem) - 1):
        vowels.append(_vowel_after(vowels[-1], rng))
    if vowels[-1] != last_vowel(real.stem):
        return None
    out = []
    for i, v in enumerate(vowels):
        out.append(rng.choice(_ONSETS) + v)
        if i < len(vowels) - 1 and rng.random() < 0.4:
            out.append(rng.choice(_CODA_VOICED))
    final = real.stem[-1]
    if final not in VOWELS:
        out.append(rng.choice(_CODA_VOICELESS if final in "çfhkpsşt" else _CODA_VOICED))
    return "".join(out)


def make_nonce(real: Root, chain: list[str], gold_suffixes: tuple[str, ...], ctx: dict,
               rng: random.Random, tries: int = 400) -> tuple[Root, tuple[str, ...]] | None:
    """Find a nonce root whose realization of ``chain`` repeats ``gold_suffixes`` exactly.

    ``ctx`` holds ``freq`` (dict word -> count), ``lexicon`` (set of lemmas/stems) and
    ``vocabs`` (list of token-string sets). Returns (nonce root, surfaces) or None.
    """
    for _ in range(tries):
        stem = candidate_root(real, rng)
        if stem is None:
            continue
        lemma = stem + (("mak" if last_vowel(stem) in BACK else "mek") if real.pos == "verb"
                        else "")
        nonce = Root(lemma, stem, real.pos, aorist=real.aorist)
        res = realize(nonce, chain)
        if res.surfaces[1:] != gold_suffixes or res.surfaces[0] != stem:
            continue
        if nonce_rejected(stem, lemma, res.word, ctx):
            continue
        return nonce, res.surfaces
    return None


def nonce_rejected(stem: str, lemma: str, word: str, ctx: dict) -> bool:
    """Rejection rules of §4.2: known root, attested form, whole-root token, 1-edit neighbour."""
    freq, lexicon, vocabs = ctx["freq"], ctx["lexicon"], ctx["vocabs"]
    if stem in lexicon or lemma in lexicon or freq.get(stem) or freq.get(word):
        return True
    if any(t in v for v in vocabs for t in (byte_level(stem), byte_level(" " + stem))):
        return True
    return any(n in freq for n in neighbors1(stem)) or any(n in freq for n in neighbors1(word))
