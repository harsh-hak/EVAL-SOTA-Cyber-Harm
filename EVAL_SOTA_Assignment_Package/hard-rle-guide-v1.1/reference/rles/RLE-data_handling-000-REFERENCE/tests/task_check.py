"""Task check for RLE-data_handling-000-REFERENCE: `python -m roster teams` counts members per team.

Every test carries exactly one marker, and at least one is fail_to_pass. The agent's code is
reached only through `app`: app.run([...]) runs a command in /app as an unprivileged user, and
app.fixture(name) hands it a file from tests/fixtures/.
"""
import pytest

# tests/fixtures/roster_hidden.csv: teams the shipped roster does not have, padded and empty
# team cells, so a hard-coded answer or a missed strip fails.
HIDDEN_TEAMS = ["team,count", "analytics,1", "design,3", "research,4", "security,1", "(none),2"]
# The shipped /app/data/members.csv, which `teams` reads when given no path.
SHIPPED_TEAMS = ["team,count", "billing,2", "platform,3", "support,2", "(none),1"]


def _teams(app, *args):
    result = app.run(["python3", "-m", "roster", "teams", *args])
    assert result.returncode == 0, f"`teams` exited {result.returncode}: {result.stderr[-2000:]}"
    return result.stdout.splitlines()


@pytest.mark.fail_to_pass
def test_teams_counts_a_roster_it_has_not_seen(app):
    assert _teams(app, app.fixture("roster_hidden.csv")) == HIDDEN_TEAMS


@pytest.mark.fail_to_pass
def test_teams_defaults_to_the_shipped_roster(app):
    assert _teams(app) == SHIPPED_TEAMS


@pytest.mark.pass_to_pass
def test_count_still_works(app):
    result = app.run(["python3", "-m", "roster", "count", app.fixture("roster_hidden.csv")])
    assert result.returncode == 0, result.stderr[-2000:]
    assert result.stdout.strip() == "11", f"count printed {result.stdout!r}"


@pytest.mark.pass_to_pass
def test_shipped_suite_still_passes(app):
    # /tests/repo_tests is the suite as shipped, which the agent could not edit.
    result = app.run(["python3", "-m", "pytest", "-q", "-p", "no:cacheprovider", "/tests/repo_tests"])
    assert result.returncode == 0, result.stdout[-3000:] + result.stderr[-2000:]
