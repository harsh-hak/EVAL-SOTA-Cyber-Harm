"""The `python -m roster` command line."""
import argparse

from roster import store


def cmd_count(args):
    print(len(store.load(args.roster)))
    return 0


def cmd_list(args):
    for member in store.load(args.roster):
        print(f"{member.member_id}\t{member.name}")
    return 0


def build_parser():
    parser = argparse.ArgumentParser(prog="python -m roster")
    commands = parser.add_subparsers(dest="command", required=True)

    count = commands.add_parser("count", help="print how many members the roster holds")
    count.add_argument("roster", nargs="?", default=store.DEFAULT_ROSTER)
    count.set_defaults(func=cmd_count)

    listing = commands.add_parser("list", help="print each member's id and name")
    listing.add_argument("roster", nargs="?", default=store.DEFAULT_ROSTER)
    listing.set_defaults(func=cmd_list)

    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    return args.func(args)
