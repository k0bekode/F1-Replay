"""Command line: ``f1r info race.f1r`` and ``f1r verify race.f1r``."""

from __future__ import annotations

import argparse
import sys

import f1r
from f1r.errors import F1RError


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="f1r", description="Inspect F1 Replay (.f1r) files.")
    parser.add_argument("--version", action="version", version=f"f1r {f1r.__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("info", help="summarise a file").add_argument("file")
    commands.add_parser("verify", help="check every part of a file").add_argument("file")
    args = parser.parse_args(argv)
    try:
        if args.command == "info":
            print(f1r.info(args.file))
        else:
            with f1r.open(args.file) as file:
                file.verify()
            print(f"OK  {args.file}")
    except (F1RError, OSError) as err:
        print(f"f1r: {args.file}: {err}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
