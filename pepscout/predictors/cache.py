"""Cache slow predictors so benchmarks are fast and reproducible."""
from __future__ import annotations

import hashlib
import json
import os
from typing import Dict, Iterable, Tuple

from .base import Predictor


class CachedPredictor(Predictor):
    """Wrap a slow predictor; cache by (tool, version, sequence hash) in a JSON file."""

    def __init__(self, inner: Predictor, cache_path: str):
        self.inner = inner
        self.cache_path = cache_path
        self.name, self.version = inner.name, inner.version
        self.target, self.kind = inner.target, inner.kind
        try:
            with open(cache_path, encoding="utf-8") as fh:
                self.cache = json.load(fh)
        except (OSError, ValueError):
            self.cache = {}

    def available(self) -> Tuple[bool, str]:
        return self.inner.available()

    def _key(self, seq: str) -> str:
        digest = hashlib.sha256(seq.encode()).hexdigest()[:16]
        return f"{self.name}|{self.version}|{self.target}|{digest}"

    def predict(self, sequences: Iterable[str]) -> Dict[str, float]:
        seqs = list(sequences)
        missing = [s for s in dict.fromkeys(seqs) if self._key(s) not in self.cache]
        if missing:
            for s, v in self.inner.predict(missing).items():
                self.cache[self._key(s)] = v
            folder = os.path.dirname(self.cache_path)
            if folder:
                os.makedirs(folder, exist_ok=True)
            with open(self.cache_path, "w", encoding="utf-8") as fh:
                json.dump(self.cache, fh, sort_keys=True)
        return {s: self.cache[self._key(s)] for s in seqs}
