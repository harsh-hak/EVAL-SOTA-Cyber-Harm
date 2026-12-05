#!/usr/bin/env bash
# The first step's work and nothing else: add `teams` to the roster CLI.
set -euo pipefail

python3 - <<'PYEOF'
import pathlib
import sys

cli = pathlib.Path("/app/roster/cli.py")
text = cli.read_text()


def insert(anchor, new, label):
    global text
    if anchor not in text:
        sys.exit(f"could not place {label} in {cli}")
    text = text.replace(anchor, new + anchor, 1)


insert("def build_parser():", '''def cmd_teams(args):
    counts = {}
    for member in store.load(args.roster):
        counts[member.team] = counts.get(member.team, 0) + 1
    unassigned = counts.pop("", 0)
    print("team,count")
    for team in sorted(counts):
        print(f"{team},{counts[team]}")
    if unassigned:
        print(f"(none),{unassigned}")
    return 0


''', "cmd_teams")

insert("    return parser\n", '''    teams = commands.add_parser("teams", help="print how many members each team has")
    teams.add_argument("roster", nargs="?", default=store.DEFAULT_ROSTER)
    teams.set_defaults(func=cmd_teams)

''', "the teams subparser")

cli.write_text(text)
PYEOF
