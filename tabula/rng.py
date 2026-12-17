"""Deterministic seed derivation.

Every instance is addressed by (master_seed, family, level, index).  The
master seed is secret during evaluation and published afterwards.
"""
from __future__ import annotations

import hashlib
import random
from typing import Any


def derive_seed(master: Any, *parts: Any) -> int:
    h = hashlib.sha256()
    h.update(str(master).encode("utf-8"))
    for part in parts:
        h.update(b"|")
        h.update(str(part).encode("utf-8"))
    return int.from_bytes(h.digest()[:8], "big")


def rng_for(master: Any, *parts: Any) -> random.Random:
    return random.Random(derive_seed(master, *parts))
