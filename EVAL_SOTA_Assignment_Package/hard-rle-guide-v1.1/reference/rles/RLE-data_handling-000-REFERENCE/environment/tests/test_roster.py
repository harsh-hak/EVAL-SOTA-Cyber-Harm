from pathlib import Path

from roster import cli, store

SAMPLE = str(Path(__file__).with_name("sample.csv"))


def test_load_strips_team_names():
    assert [m.team for m in store.load(SAMPLE)] == ["alpha", "beta", "alpha"]


def test_count(capsys):
    assert cli.main(["count", SAMPLE]) == 0
    assert capsys.readouterr().out == "3\n"


def test_list_prints_ids_and_names_only(capsys):
    assert cli.main(["list", SAMPLE]) == 0
    assert capsys.readouterr().out == "t1\tTest One\nt2\tTest Two\nt3\tTest Three\n"
