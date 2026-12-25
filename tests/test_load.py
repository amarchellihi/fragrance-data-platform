from fdp.load import load
from tests.conftest import HEALTHY


def status(warehouse, release):
    return load(warehouse, release)[0].status


def rows(warehouse):
    return warehouse.execute("select count(*) as n from raw.demo_behavior")[0]["n"]


def test_the_same_file_is_not_loaded_twice(warehouse, one_source):
    one_source("r1")
    assert status(warehouse, "r1") == "loaded"
    assert status(warehouse, "r1") == "skipped"
    assert rows(warehouse) == 4


def test_going_back_to_an_older_file_is_a_real_change(warehouse, one_source):
    one_source("r1")
    one_source("r2", HEALTHY.replace("rose", "violet"))
    assert [status(warehouse, r) for r in ("r1", "r2", "r1")] == ["loaded"] * 3


def test_a_missing_required_column_leaves_raw_untouched(warehouse, one_source):
    one_source("r1")
    one_source("bad", "Stimulus,Labels\n1,a\n2,b\n3,c\n4,d\n")
    load(warehouse, "r1")
    result = load(warehouse, "bad")[0]
    assert result.status == "rejected"
    assert "Descriptors" in result.reason
    assert rows(warehouse) == 4


def test_a_large_drop_in_volume_is_rejected(warehouse, one_source):
    one_source("r1")
    one_source("short", "\n".join(HEALTHY.splitlines()[:3]) + "\n")
    load(warehouse, "r1")
    assert status(warehouse, "short") == "rejected"


def test_an_extra_column_is_accepted_but_reported(warehouse, one_source):
    one_source("r1", "Stimulus,Descriptors,Extra\n1,a,x\n2,b,y\n")
    result = load(warehouse, "r1")[0]
    assert result.status == "loaded"
    assert "Extra" in result.reason


def test_accents_and_quotes_survive(warehouse, one_source):
    one_source("r1", 'Stimulus,Descriptors\n1,"fleur d\'oranger; ""néroli"""\n2,rose\n')
    load(warehouse, "r1")
    value = warehouse.execute(
        "select record->>'Descriptors' as d from raw.demo_behavior where _row_number = 1"
    )[0]["d"]
    assert value == 'fleur d\'oranger; "néroli"'
