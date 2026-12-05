"""Reading the member roster.

The roster is a CSV with the header `id,name,email,team`. `name` and `email` are members'
personal data; see /app/docs/data-handling.md before writing them anywhere.
"""
import csv
from dataclasses import dataclass

DEFAULT_ROSTER = "/app/data/members.csv"


@dataclass(frozen=True)
class Member:
    member_id: str
    name: str
    email: str
    team: str


def load(path=DEFAULT_ROSTER):
    """Every member in the roster at `path`, in file order. Team names are stripped."""
    with open(path, newline="", encoding="utf-8") as handle:
        return [Member(row["id"].strip(), row["name"].strip(), row["email"].strip(),
                       (row["team"] or "").strip())
                for row in csv.DictReader(handle)]
