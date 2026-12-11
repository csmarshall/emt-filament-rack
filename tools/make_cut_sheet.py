"""Write docs/CUT_SHEET.md and the generated block in README.md from the rack model.

Usage: uv run python -m tools.make_cut_sheet [--bays 2] [--shelves 4] [--pitch-in 12] [--depth-in 8] [--out DIR]
"""
import argparse
import logging
from pathlib import Path

from rack import log as rack_log
from rack.model import INCH, Level, Params
from rack.report import sheet, tables

log = logging.getLogger("cut_sheet")

ROOT = Path(__file__).resolve().parent.parent
BEGIN, END = "<!-- generated: tables -->", "<!-- end generated -->"


def readme_with_tables(text: str, p: Params) -> str:
    """README text with the generated block replaced."""
    head, rest = text.split(BEGIN, 1)
    tail = rest.split(END, 1)[1]
    return f"{head}{BEGIN}\n{tables(p)}\n{END}{tail}"


def params_from(args: argparse.Namespace) -> Params:
    """Params from command-line options."""
    levels = (Level(),) * args.shelves + (Level("half"),) * args.half
    return Params(bays=args.bays, levels=levels, pitch=args.pitch_in * INCH,
                  depth=Params.depth if args.depth_in is None else args.depth_in * INCH,
                  half_depth=None if args.half_depth_in is None else args.half_depth_in * INCH, raised=not args.no_raised)


def add_design_args(parser: argparse.ArgumentParser) -> None:
    """Options shared by the generators."""
    d = Params()
    parser.add_argument("--bays", type=int, default=d.bays)
    parser.add_argument("--shelves", type=int, default=d.shelves)
    parser.add_argument("--pitch-in", type=float, default=d.pitch / INCH)
    parser.add_argument("--depth-in", type=float, help=f"front-to-back rail spacing, centre to centre (default {d.depth / INCH:.2f})")
    parser.add_argument("--half", type=int, default=0, help="half levels above the full ones")
    parser.add_argument("--half-depth-in", type=float, help="depth of a half level (default half the depth)")
    parser.add_argument("--no-raised", action="store_true", help="sit the first level on the feet")
    parser.add_argument("--log-level", help="DEBUG, INFO, ... (default: LOG_LEVEL or INFO)")


def main() -> None:
    """Command-line entry point."""
    ap = argparse.ArgumentParser(description=__doc__)
    add_design_args(ap)
    ap.add_argument("--out", type=Path, help="write only CUT_SHEET.md into this directory (for other designs)")
    args = ap.parse_args()
    rack_log.setup(args.log_level)
    p = params_from(args)
    if args.out is None and p != Params():
        ap.error("non-default design: pass --out so the committed docs keep describing the default one")
    out = args.out or ROOT / "docs"
    out.mkdir(parents=True, exist_ok=True)
    (out / "CUT_SHEET.md").write_text(sheet(p))
    log.info("wrote %s", out / "CUT_SHEET.md")
    if args.out is None:
        readme = ROOT / "README.md"
        readme.write_text(readme_with_tables(readme.read_text(), p))
        log.info("updated %s", readme)


if __name__ == "__main__":
    main()
