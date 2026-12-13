"""Fixed-size batches, using seeded shuffle or banded MinHash on word sets."""

import re
from hashlib import blake2b
from random import Random


def bands(text):
    hashes = [blake2b(word.encode(), digest_size=32).digest() for word in set(re.findall(r"\w+", text))]
    if not hashes:
        return set()
    signature = bytes(map(min, zip(*hashes)))
    return {(i, signature[i : i + 2]) for i in range(0, 32, 2)}


def batches(texts, mode):
    order = list(range(len(texts)))
    if mode == "random":
        Random(480).shuffle(order)
    if mode in {"lsh", "reuse", "combined"}:
        keys = [bands(text) for text in texts]
        while order:
            first = order.pop(0)
            neighbors = sorted(order, key=lambda i: len(keys[i] & keys[first]), reverse=True)[:2]
            for i in neighbors:
                order.remove(i)
            yield [first, *neighbors]
    else:
        for i in range(0, len(order), 3):
            yield order[i : i + 3]
