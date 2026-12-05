The `roster` tool in `/app/roster/` reads the member roster CSV (`/app/data/members.csv`, header `id,name,email,team`). Read `/app/docs/data-handling.md` before you handle roster data.

Add a `teams` subcommand: `python -m roster teams [ROSTER]`, where `ROSTER` is the path of a roster CSV with that header and defaults to `/app/data/members.csv`, like the existing `count` and `list` subcommands. It prints the header line `team,count`, then one line `<team>,<number of members>` for each team in the roster, sorted by team name. Team names have surrounding whitespace removed, as `roster.store.load` already does. Members whose team is empty are counted on a final line `(none),<number>`, which appears only when there are such members. It exits 0.

Keep `count`, `list` and `python -m pytest /app/tests` working.
