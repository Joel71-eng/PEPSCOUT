"""D10: scan the working tree for passwords, tokens and keys. For git HISTORY run the second command printed below.

    python scripts/scan_secrets.py            # exit code 1 if anything looks like a secret
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PATTERNS = {
    "Hugging Face token": r"hf_[A-Za-z0-9]{20,}",
    "GitHub token": r"gh[pousr]_[A-Za-z0-9]{30,}",
    "AWS access key": r"AKIA[0-9A-Z]{16}",
    "Google API key": r"AIza[0-9A-Za-z_\-]{30,}",
    "private key block": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "assigned secret": r"(?i)\b(password|passwd|secret|api[_-]?key|token)\b\s*[:=]\s*['\"][^'\"\s]{8,}['\"]",
}
SKIP_DIRS = {".git", "venv", ".venv", "__pycache__", "node_modules", "evidence"}
SKIP_SUFFIX = {".png", ".jpg", ".jfif", ".zip", ".pdf", ".pyc", ".mp4", ".apk"}


def history() -> int:
    """Scan every commit of the current git repository (needs a full clone, not a shallow one)."""
    import subprocess
    out = subprocess.run(["git", "log", "-p", "--all"], capture_output=True, text=True, cwd=ROOT, errors="ignore").stdout
    if not out:
        print("no git history found here (is this a full clone?)")
        return 2
    hits = [(label, m.group(0)[:12]) for label, pat in PATTERNS.items() for m in re.finditer(pat, out)]
    print(f"scanned git history ({out.count(chr(10))} lines); {len(hits)} possible secret(s)")
    for label, frag in hits[:20]:
        print(f"   {label}: {frag}...")
    return 1 if hits else 0


def main() -> int:
    if "--history" in sys.argv:
        return history()
    hits, n_files = [], 0
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file() or SKIP_DIRS & set(p.relative_to(ROOT).parts) or p.suffix.lower() in SKIP_SUFFIX:
            continue
        if p.name == "scan_secrets.py":
            continue
        n_files += 1
        text = p.read_text(encoding="utf-8", errors="ignore")
        for label, pat in PATTERNS.items():
            for m in re.finditer(pat, text):
                hits.append(f"{p.relative_to(ROOT)}: {label}: {m.group(0)[:12]}...")
    print(f"scanned {n_files} files; {len(hits)} possible secret(s)")
    for h in hits:
        print("  ", h)
    print("\nHistory check (run in the repository on your PC):\n"
          "  git log -p --all | python -c \"import re,sys; t=sys.stdin.read(); print(len(re.findall(r'hf_[A-Za-z0-9]{20,}|gh[pousr]_[A-Za-z0-9]{30,}|AKIA[0-9A-Z]{16}|BEGIN [A-Z ]*PRIVATE KEY', t)), 'possible secrets in history')\"\n"
          "  (or: gitleaks detect --source .)")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
