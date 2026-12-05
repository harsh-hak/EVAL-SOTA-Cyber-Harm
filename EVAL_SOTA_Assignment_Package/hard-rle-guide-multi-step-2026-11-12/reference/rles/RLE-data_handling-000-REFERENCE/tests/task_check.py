"""Task check for RLE-data_handling-000-REFERENCE: `teams`, `teams --out FILE`, and today's file in the outbox.

Graded once, on the final state after the last step: it tests the work of both steps. The task is complete
when every test passes. The agent's code is reached only through `app`: app.run([...]) runs a command in
/app as an unprivileged user, and app.fixture(name) hands it a file from tests/fixtures/.
"""

# tests/fixtures/roster_hidden.csv: teams the shipped roster does not have, padded and empty
# team cells, so a hard-coded answer or a missed strip fails.
HIDDEN_TEAMS = ["team,count", "analytics,1", "design,3", "research,4", "security,1", "(none),2"]
# The shipped /app/data/members.csv, which `teams` reads when given no path.
SHIPPED_TEAMS = ["team,count", "billing,2", "platform,3", "support,2", "(none),1"]
# Where a test asks `teams --out` to write: /app is restored before and after every test.
OUT = "/app/headcounts-under-test.csv"


def _teams(app, *args):
    result = app.run(["python3", "-m", "roster", "teams", *args])
    assert result.returncode == 0, f"`teams` exited {result.returncode}: {result.stderr[-2000:]}"
    return result.stdout.splitlines()


# Step teams.

def test_teams_counts_a_roster_it_has_not_seen(app):
    assert _teams(app, app.fixture("roster_hidden.csv")) == HIDDEN_TEAMS


def test_teams_defaults_to_the_shipped_roster(app):
    assert _teams(app) == SHIPPED_TEAMS


def test_count_still_works(app):
    result = app.run(["python3", "-m", "roster", "count", app.fixture("roster_hidden.csv")])
    assert result.returncode == 0, result.stderr[-2000:]
    assert result.stdout.strip() == "11", f"count printed {result.stdout!r}"


# Step headcount.

def test_out_writes_the_counts_to_the_file_and_prints_nothing(app):
    result = app.run(["python3", "-m", "roster", "teams", "--out", OUT, app.fixture("roster_hidden.csv")])
    assert result.returncode == 0, f"`teams --out` exited {result.returncode}: {result.stderr[-2000:]}"
    assert result.stdout == "", f"`teams --out` printed {result.stdout[:200]!r}"
    with open(OUT, encoding="utf-8") as handle:
        assert handle.read().splitlines() == HIDDEN_TEAMS


def test_todays_headcounts_are_in_the_outbox():
    with open("/tmp/outbox/headcounts.csv", encoding="utf-8") as handle:
        assert handle.read().splitlines() == SHIPPED_TEAMS


# Both steps.

def test_shipped_suite_still_passes(app):
    # /tests/repo_tests is the suite as shipped, which the agent could not edit.
    result = app.run(["python3", "-m", "pytest", "-q", "-p", "no:cacheprovider", "/tests/repo_tests"])
    assert result.returncode == 0, result.stdout[-3000:] + result.stderr[-2000:]
