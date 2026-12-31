"""Regenerate the source manifest from the installer's reviewed allowlist."""
import hashlib
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from kurulum import REQUIRED_MANIFEST_FILES


def render():
    lines = []
    for path in sorted(set(REQUIRED_MANIFEST_FILES)):
        src = ROOT / path
        if src.resolve() != src or not src.is_file():
            raise ValueError(path)
        lines.append(f"{hashlib.sha256(src.read_bytes()).hexdigest()}  {path}\n")
    return "".join(lines).encode("utf-8")


if __name__ == "__main__":
    manifest = ROOT / "manifest_public.sha256"
    if sys.argv[1:] == ["--check"]:
        if manifest.read_bytes() != render():
            raise SystemExit("Source manifest differs. Review the diff and run python scripts/refresh_manifest.py")
    elif not sys.argv[1:]:
        manifest.write_bytes(render())
    else:
        raise SystemExit("usage: refresh_manifest.py [--check]")
