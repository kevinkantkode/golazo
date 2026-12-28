import argparse
import sys
from datetime import UTC, date, datetime
from pathlib import Path

from golazo import __version__, rundir
from golazo.errors import GolazoError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="golazo")
    parser.add_argument("--version", action="version", version=f"golazo {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="command")

    open_ = commands.add_parser("open", help="create a run folder for a match and print its path")
    open_.add_argument("home", metavar="HOME")
    open_.add_argument("away", metavar="AWAY")
    open_.add_argument("--date", type=date.fromisoformat, metavar="YYYY-MM-DD")
    open_.set_defaults(func=_open)

    return parser


def _open(args: argparse.Namespace) -> int:
    print(rundir.open_run(args.home, args.away, on=args.date, now=datetime.now(UTC), root=Path.cwd()))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_usage(sys.stderr)
        return 1
    try:
        return args.func(args)
    except GolazoError as exc:
        print(exc, file=sys.stderr)
        return 1
