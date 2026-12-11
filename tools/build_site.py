"""Assemble the static rack builder site.

Usage: uv run python -m tools.build_site [--out site]
"""
import argparse
import json
import logging
import shutil
from pathlib import Path

from rack import log as rack_log

log = logging.getLogger("build_site")

ROOT = Path(__file__).resolve().parent.parent


def build(out: Path) -> None:
    """Copy the page, the Python it runs, the parts it draws and the licence texts into `out`."""
    parts = json.loads((ROOT / "models" / "parts.json").read_text())
    files = [Path("models/parts.json"), Path("DISCLAIMER.md"), Path("LICENSE.md")]
    files += [Path(part["stl"]) for part in parts.values()]
    files += [p.relative_to(ROOT) for folder in ("rack", "LICENSES") for p in sorted((ROOT / folder).glob("*"))
              if p.suffix in (".py", ".txt")]
    for name in files:
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, out / name)
    shutil.copytree(ROOT / "web", out, dirs_exist_ok=True)
    log.info("wrote %s (%d files and the page)", out, len(files))


def main() -> None:
    """Command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, default=ROOT / "site")
    ap.add_argument("--log-level", help="DEBUG, INFO, ... (default: LOG_LEVEL or INFO)")
    args = ap.parse_args()
    rack_log.setup(args.log_level)
    build(args.out)


if __name__ == "__main__":
    main()
