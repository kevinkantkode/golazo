import argparse
import sys
from datetime import UTC, date, datetime
from pathlib import Path

from golazo import __version__, backtest, formats, gap, live, price, record, rundir, sheet
from golazo.data import names
from golazo.errors import GolazoError


def _date(text: str) -> date:
    if not formats.is_date(text):
        raise argparse.ArgumentTypeError(f"must be a date as YYYY-MM-DD, not {text!r}")
    return date.fromisoformat(text)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="golazo")
    parser.add_argument("--version", action="version", version=f"golazo {__version__}")
    commands = parser.add_subparsers(dest="command", metavar="command")

    open_ = commands.add_parser("open", help="create a run folder for a match and print its path")
    open_.add_argument("home", metavar="HOME")
    open_.add_argument("away", metavar="AWAY")
    open_.add_argument("--date", type=_date, metavar="YYYY-MM-DD")
    open_.set_defaults(func=_open)

    sheet_ = commands.add_parser("sheet", help="write the fact sheet and the baseline for a run")
    sheet_.add_argument("run_dir", metavar="RUN_DIR", type=Path)
    sheet_.set_defaults(func=_sheet)

    live_ = commands.add_parser("live", help="write the state of a match in play for a run")
    live_.add_argument("run_dir", metavar="RUN_DIR", type=Path)
    live_.set_defaults(func=_live)

    command = commands.add_parser("backtest", help="score the baseline against closing odds")
    command.add_argument("league", metavar="LEAGUE")
    command.add_argument("season", metavar="SEASON", type=int, help="the year it starts in")
    command.add_argument("--half-life", metavar="DAYS", type=float)
    command.add_argument("--goal-weight", metavar="W", type=float)
    command.add_argument("--xg-weight", metavar="W", type=float)
    command.set_defaults(func=_backtest)

    check = commands.add_parser("check", help="check the worker files in a run folder")
    check.add_argument("run_dir", metavar="RUN_DIR", type=Path)
    check.set_defaults(func=_check)

    price_ = commands.add_parser("price", help="apply the rulings and price every market, once")
    price_.add_argument("run_dir", metavar="RUN_DIR", type=Path)
    price_.set_defaults(func=_price)

    record_ = commands.add_parser("record", help="save a run's prices so that they can be scored")
    record_.add_argument("run_dir", metavar="RUN_DIR", type=Path)
    record_.set_defaults(func=_record)

    gap_ = commands.add_parser("gap", help="compare a recorded run with the market's price, for the owner")
    gap_.add_argument("run_dir", metavar="RUN_DIR", type=Path)
    gap_.set_defaults(func=_gap)

    score = commands.add_parser("score", help="compare every recorded run with the results")
    score.set_defaults(func=_score)

    return parser


def _here() -> Path:
    try:
        return Path.cwd()
    except OSError as exc:
        raise GolazoError(
            f"the current folder cannot be used: {exc}; go to the golazo repository and try again"
        ) from exc


def _open(args: argparse.Namespace) -> int:
    run_dir = rundir.open_run(args.home, args.away, on=args.date, now=datetime.now(UTC), root=_here())
    match = rundir.read_match(run_dir)
    home, away = match["home"], match["away"]
    if home["id"] != names.find_team(args.home).espn_id:
        print(
            f"note: {home['name']} are at home, so this run is {home['name']} v {away['name']}",
            file=sys.stderr,
        )
    print(run_dir)
    return 0


def _sheet(args: argparse.Namespace) -> int:
    sheet.build_sheet(args.run_dir, today=datetime.now(UTC).date())
    print(args.run_dir / "sheet.md")
    return 0


def _live(args: argparse.Namespace) -> int:
    live.build_live(args.run_dir)
    print(args.run_dir / "live.md")
    return 0


def _backtest(args: argparse.Namespace) -> int:
    today = datetime.now(UTC).date()
    report = backtest.season_report(
        args.league, args.season, args.half_life, args.goal_weight, args.xg_weight, today=today
    )
    print(report, end="")
    return 0


def _check(args: argparse.Namespace) -> int:
    problems = formats.check_run(args.run_dir)
    if problems:
        print(*problems, sep="\n", file=sys.stderr)
        return 1
    checked = formats.worker_files(args.run_dir)
    print(
        f"OK checked {', '.join(checked)}" if checked else "OK no worker file in the folder yet, so nothing was checked"
    )
    return 0


def _price(args: argparse.Namespace) -> int:
    price.price_run(args.run_dir, now=datetime.now(UTC))
    print(args.run_dir / "priced.md")
    return 0


def _record(args: argparse.Namespace) -> int:
    record.record_run(args.run_dir)
    print(args.run_dir / "record.json")
    return 0


def _gap(args: argparse.Namespace) -> int:
    print(gap.gap_line(args.run_dir))
    return 0


def _score(args: argparse.Namespace) -> int:
    print(record.score_report(_here(), today=datetime.now(UTC).date()), end="")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command is None:
        parser.print_usage(sys.stderr)
        return 2
    try:
        code: int = args.func(args)
    except GolazoError as exc:
        print(exc, file=sys.stderr)
        return 1
    return code


if __name__ == "__main__":
    sys.exit(main())
