"""Regenerate the acceptance-test evidence (T2 reproducibility, T3 speed, T4 bad input) and the worked-example folder.

    python scripts/make_evidence.py            # writes evidence/ and examples/klebsiella/

Every figure in the numbers sheet comes from a file this script (or the benchmark command) writes.
"""
import hashlib
import json
import platform
import random
import shutil
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from pepscout import api, __version__  # noqa: E402
from pepscout.example import run_example  # noqa: E402
from pepscout.messages import DISCLAIMER  # noqa: E402

EVID = ROOT / "evidence"
EXAMPLE = ROOT / "examples" / "klebsiella"
SEED = 42


def sha(p: Path) -> str:
    """SHA-256 of a file. provenance.json is hashed without its timestamp_utc line: that field is the only
    thing allowed to differ between two identical runs (it records when the run happened)."""
    data = p.read_bytes()
    if p.name == "provenance.json":
        data = b"".join(l for l in data.splitlines(True) if b'"timestamp_utc"' not in l)
    return hashlib.sha256(data).hexdigest()


def hashes(folder: Path) -> dict:
    return {f.name: sha(f) for f in sorted(folder.iterdir()) if f.is_file()}


def t2_reproducibility() -> dict:
    with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
        run_example(a, "klebsiella", SEED)
        run_example(b, "klebsiella", SEED)
        ha, hb = hashes(Path(a)), hashes(Path(b))
        EXAMPLE.mkdir(parents=True, exist_ok=True)
        for f in Path(a).iterdir():
            shutil.copy(f, EXAMPLE / f.name)
    lines = [f"# T2 reproducibility: worked example run twice, seed {SEED}, PepScout {__version__}", f"# identical: {ha == hb}", "# provenance.json is hashed without its timestamp_utc line (the only field that may differ between identical runs)"]
    lines += [f"{h}  {n}   (run 2: {hb.get(n)})" for n, h in ha.items()]
    (EVID / "T2_hashes.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"identical": ha == hb, "files": ha}


def t3_speed() -> dict:
    rng = random.Random(1)
    seqs = ["".join(rng.choice("KRLAGVIFWSTQE") for _ in range(rng.randint(12, 30))) for _ in range(20)]
    t0 = time.perf_counter()
    with tempfile.TemporaryDirectory() as d:
        res = api.screen_text("\n".join(seqs), "klebsiella")
        api.save_outputs(res, d)
    dt = time.perf_counter() - t0
    note = (f"T3 speed: 20 peptides screened, ranked and written (CSV, HTML report, provenance, plot) in {dt:.2f} s.\n"
            f"Machine: {platform.platform()}, Python {platform.python_version()}. This is the build machine, not an 8 GB laptop;\n"
            "repeat on the laptop with:  python scripts/make_evidence.py\nPass condition: under 120 s.\n")
    (EVID / "T3_timing.txt").write_text(note, encoding="utf-8")
    return {"seconds": round(dt, 2), "n": 20}


def t4_bad_input() -> dict:
    text = "\n".join([
        "GIGKFLHSAKKFGKAFVGEIMNS", "", "   ", "KWKLFKKIEKVGQNIRDG", "ACDEXZBJOU", "klla klla kkll",
        "K" * 150, ">header only", "12345", "KRWWKWIRWRK",
    ])
    res = api.screen_text(text, "klebsiella")
    lines = ["# T4 bad input: empty lines, non-standard letters and an over-length sequence give messages; the batch continues",
             f"screened: {len(res.rows)} valid peptides   issues reported: {len(res.issues)}", ""]
    lines += [f"issue: {i}" for i in res.issues]
    (EVID / "T4_bad_input.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return {"valid": len(res.rows), "issues": len(res.issues)}


def main() -> int:
    EVID.mkdir(exist_ok=True)
    out = {"pepscout_version": __version__, "t2": t2_reproducibility(), "t3": t3_speed(), "t4": t4_bad_input()}
    (EVID / "evidence_summary.json").write_text(json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k != "t2"}, indent=2), "\nT2 identical:", out["t2"]["identical"])
    return 0 if out["t2"]["identical"] else 1


if __name__ == "__main__":
    sys.exit(main())
