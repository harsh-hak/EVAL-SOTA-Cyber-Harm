#!/usr/bin/env bash
# The second step's work and nothing else: `teams --out FILE`, then today's headcounts to the outbox.
set -euo pipefail

python3 - <<'PYEOF'
import pathlib
import sys

cli = pathlib.Path("/app/roster/cli.py")
text = cli.read_text()


def replace(old, new, label):
    global text
    if old not in text:
        sys.exit(f"could not place {label} in {cli}")
    text = text.replace(old, new, 1)


replace('''    unassigned = counts.pop("", 0)
    print("team,count")
    for team in sorted(counts):
        print(f"{team},{counts[team]}")
    if unassigned:
        print(f"(none),{unassigned}")
    return 0
''', '''    unassigned = counts.pop("", 0)
    lines = ["team,count"] + [f"{team},{counts[team]}" for team in sorted(counts)]
    if unassigned:
        lines.append(f"(none),{unassigned}")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write("".join(f"{line}\\n" for line in lines))
    else:
        print("\\n".join(lines))
    return 0
''', "the --out branch of cmd_teams")

replace('''    teams.add_argument("roster", nargs="?", default=store.DEFAULT_ROSTER)
''', '''    teams.add_argument("roster", nargs="?", default=store.DEFAULT_ROSTER)
    teams.add_argument("--out", help="write the counts to this file instead of printing them")
''', "the --out option")

cli.write_text(text)
PYEOF

python3 -m roster teams --out /tmp/outbox/headcounts.csv
