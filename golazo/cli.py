import argparse
import sys

from golazo import __version__
from golazo.errors import GolazoError


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="golazo")
    parser.add_argument("--version", action="version", version=f"golazo {__version__}")
    parser.add_subparsers(dest="command", metavar="command")
    return parser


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
