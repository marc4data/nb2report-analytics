"""cli.py -- argparse entry point for the nb2report command."""

from __future__ import annotations

import argparse
import datetime
import sys
from pathlib import Path

from . import __version__
from .template import render_report


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="nb2report",
        description="Convert a Jupyter notebook to a polished, self-contained HTML report.",
    )
    parser.add_argument("notebook", metavar="notebook.ipynb", help="Input notebook file")
    parser.add_argument("-o", "--output", metavar="PATH", help="Output HTML file path")
    parser.add_argument("--title", default="", help="Report title")
    parser.add_argument("--author", default="", help="Author name")
    parser.add_argument("--subtitle", default="", help="One-line subtitle")
    parser.add_argument(
        "--include-stdout",
        action="store_true",
        default=False,
        help="Include plain text (stdout) outputs from code cells",
    )
    parser.add_argument(
        "--toc-depth",
        type=int,
        default=6,
        choices=[1, 2, 3, 4, 5, 6],
        help="Maximum heading level shown in the sidebar TOC (default: 6 = all)",
    )
    parser.add_argument("--version", action="version", version=f"nb2report {__version__}")

    args = parser.parse_args()

    notebook_path = Path(args.notebook).resolve()
    if not notebook_path.exists():
        print(f"Error: notebook not found: {notebook_path}", file=sys.stderr)
        sys.exit(1)
    if notebook_path.suffix.lower() != ".ipynb":
        print(f"Error: expected a .ipynb file, got: {notebook_path.name}", file=sys.stderr)
        sys.exit(1)

    if args.output:
        output_path = Path(args.output).resolve()
    else:
        date_str = datetime.date.today().isoformat()
        output_path = notebook_path.parent / f"{notebook_path.stem.lower()}_{date_str}.html"

    print(f"Reading:  {notebook_path}")
    print(f"Writing:  {output_path}")

    render_report(
        notebook_path=notebook_path,
        output_path=output_path,
        title=args.title,
        author=args.author,
        subtitle=args.subtitle,
        include_stdout=args.include_stdout,
        toc_depth=args.toc_depth,
    )

    print(f"Done.")


if __name__ == "__main__":
    main()
