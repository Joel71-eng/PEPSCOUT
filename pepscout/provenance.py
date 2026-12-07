"""Provenance record: everything needed to reproduce a run."""
from __future__ import annotations

import hashlib
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from . import __version__


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def git_commit(cwd: Optional[str] = None) -> str:
    """Current git commit hash, or 'unknown' outside a repository."""
    try:
        out = subprocess.run(
            ["git", "rev-parse", "HEAD"], capture_output=True, text=True, timeout=10,
            cwd=cwd or str(Path(__file__).resolve().parent),
        )
        return out.stdout.strip() if out.returncode == 0 and out.stdout.strip() else "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def build(*, config_hash: str, config_files: Dict[str, str], input_hash: str, seed: int,
          predictors: List[dict], weights: Dict[str, float], panel: str,
          reference: Dict[str, Any], counts: Dict[str, int], notes: List[str],
          unconfirmed: List[str]) -> Dict[str, Any]:
    """The JSON provenance record. Only ``timestamp_utc`` differs between identical runs."""
    return {
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "pepscout_version": __version__,
        "git_commit": git_commit(),
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "panel": panel,
        "seed": seed,
        "config_hash": config_hash,
        "config_files_sha256": config_files,
        "input_sha256": input_hash,
        "weights_used": weights,
        "predictors": predictors,
        "reference_proteomes": reference,
        "counts": counts,
        "unconfirmed_proposals": unconfirmed,
        "notes": notes,
    }
