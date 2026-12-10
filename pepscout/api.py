"""High-level helpers shared by the CLI, the web app, the example and the tests."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Union

from . import report
from .config import Config, load_config, sha256_file
from .detect import ReferenceIndex
from .pipeline import ScreenResult, screen
from .provenance import sha256_text
from .seqio import ParseResult, parse_text, read_fasta_sequences, read_file


def load_reference(fasta_paths: Sequence[Union[str, Path]], treat_il_as_identical: bool = True):
    """Build a ReferenceIndex from FASTA files. Returns (index or None, info dict for provenance)."""
    if not fasta_paths:
        return None, {"files": []}
    seqs: List[str] = []
    files = []
    for p in fasta_paths:
        data = read_fasta_sequences(p)
        seqs.extend(data.values())
        files.append({"file": Path(p).name, "sha256": sha256_file(p), "n_sequences": len(data)})
    return ReferenceIndex(seqs, treat_il_as_identical), {"files": files, "treat_il_as_identical": treat_il_as_identical}


def screen_parsed(parsed: ParseResult, cfg: Config, input_hash: str, reference_fastas: Sequence = (),
                  cache_dir: Optional[str] = None, seed: Optional[int] = None, on_stage=None) -> ScreenResult:
    index, info = load_reference(reference_fastas, cfg["detectability"]["treat_il_as_identical"])
    return screen(parsed.records, cfg, reference=index, input_hash=input_hash, issues=parsed.issues,
                  reference_info=info, seed=seed, cache_dir=cache_dir, on_stage=on_stage)


def screen_text(text: str, panel: Union[str, Config, None] = "klebsiella", fmt: str = "auto",
                reference_fastas: Sequence = (), cache_dir: Optional[str] = None,
                seed: Optional[int] = None) -> ScreenResult:
    """Screen pasted text, CSV or FASTA content."""
    cfg = panel if isinstance(panel, Config) else load_config(panel)
    parsed = parse_text(text, max_length=cfg["max_input_length"], fmt=fmt)
    return screen_parsed(parsed, cfg, sha256_text(text), reference_fastas, cache_dir, seed)


def screen_file(path, panel: Union[str, Config, None] = "klebsiella", reference_fastas: Sequence = (),
                cache_dir: Optional[str] = None, seed: Optional[int] = None) -> ScreenResult:
    cfg = panel if isinstance(panel, Config) else load_config(panel)
    parsed = read_file(path, max_length=cfg["max_input_length"])
    return screen_parsed(parsed, cfg, sha256_file(path), reference_fastas, cache_dir, seed)


def save_outputs(result: ScreenResult, out_dir, figures: Optional[Dict[str, str]] = None,
                 title: str = "PepScout screening report") -> Dict[str, Path]:
    """Write results.csv, report.html, provenance.json (and issues.txt if there were any)."""
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    paths = {
        "csv": out / "results.csv", "html": out / "report.html", "provenance": out / "provenance.json",
    }
    report.write_csv(result, paths["csv"])
    report.write_html(result, paths["html"], figures, title)
    report.write_provenance(result, paths["provenance"])
    if result.issues:
        paths["issues"] = out / "issues.txt"
        report.write_issues(result, paths["issues"])
    return paths


def load_json(path) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)
