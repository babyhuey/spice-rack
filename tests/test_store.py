import pytest

from app import store


@pytest.fixture
def conn(tmp_path):
    c = store.connect(str(tmp_path / "sub" / "s.db"))
    yield c
    c.close()


def test_new_spice_defaults(conn):
    row, created = store.add_spice(conn, "Cumin", "small")
    assert created is True
    assert row["level"] == "full"
    assert row["on_list"] == 0


def test_duplicate_add_returns_existing_unchanged(conn):
    first, _ = store.add_spice(conn, "Cumin", "large")
    row, created = store.add_spice(conn, " CUMIN ", "small")
    assert created is False
    assert tuple(row) == tuple(first)


def test_invalid_size_and_level(conn):
    with pytest.raises(ValueError):
        store.add_spice(conn, "Cumin", "huge")
    row, _ = store.add_spice(conn, "Cumin", "small")
    with pytest.raises(ValueError):
        store.set_level(conn, row["id"], "empty")


def test_out_adds_to_list_and_remove_keeps_level(conn):
    sid = store.add_spice(conn, "Cumin", "small")[0]["id"]
    assert store.set_level(conn, sid, "out")["on_list"] == 1
    row = store.remove_from_list(conn, sid)
    assert row["on_list"] == 0
    assert row["level"] == "out"
    assert store.set_level(conn, sid, "out")["on_list"] == 1


def test_low_leaves_on_list_alone(conn):
    sid = store.add_spice(conn, "Cumin", "small")[0]["id"]
    assert store.set_level(conn, sid, "low")["on_list"] == 0
    store.add_to_list(conn, sid)
    assert store.set_level(conn, sid, "low")["on_list"] == 1
    assert store.set_level(conn, sid, "half")["on_list"] == 0


def test_out_twice_leaves_one_list_row(conn):
    sid = store.add_spice(conn, "Cumin", "small")[0]["id"]
    store.set_level(conn, sid, "out")
    store.set_level(conn, sid, "out")
    assert len(store.shopping_list(conn)) == 1


def test_mark_bought(conn):
    sid = store.add_spice(conn, "Cumin", "small")[0]["id"]
    store.set_level(conn, sid, "low")
    store.add_to_list(conn, sid)
    row = store.mark_bought(conn, sid)
    assert row["level"] == "full"
    assert row["on_list"] == 0


def test_update_spice_duplicate_and_self_rename(conn):
    store.add_spice(conn, "Cumin", "small")
    sid = store.add_spice(conn, "Sage", "small")[0]["id"]
    with pytest.raises(store.DuplicateName):
        store.update_spice(conn, sid, "CUMIN", "small")
    assert store.update_spice(conn, sid, "SAGE", "large")["name"] == "SAGE"


def test_list_spices_order_and_low_only(conn):
    for name in ["thyme", "Basil", "cumin"]:
        store.add_spice(conn, name, "small")
    ids = {r["name"]: r["id"] for r in store.list_spices(conn)}
    store.set_level(conn, ids["thyme"], "low")
    store.set_level(conn, ids["cumin"], "out")
    assert [r["name"] for r in store.list_spices(conn)] == ["Basil", "cumin", "thyme"]
    assert [r["name"] for r in store.list_spices(conn, low_only=True)] == ["cumin", "thyme"]


def test_query_is_literal_substring(conn):
    store.add_spice(conn, "Black Pepper", "small")
    assert store.list_spices(conn, query="%") == []
    assert [r["name"] for r in store.list_spices(conn, query="pep")] == ["Black Pepper"]


def test_low_count(conn):
    for name, level in [("a", "low"), ("b", "out"), ("c", "half")]:
        sid = store.add_spice(conn, name, "small")[0]["id"]
        store.set_level(conn, sid, level)
    assert store.low_count(conn) == 2


def test_missing_id_raises_not_found(conn):
    with pytest.raises(store.NotFound):
        store.get_spice(conn, 999)
    with pytest.raises(store.NotFound):
        store.set_level(conn, 999, "low")
    with pytest.raises(store.NotFound):
        store.delete_spice(conn, 999)


def test_apostrophe_name_round_trips(conn):
    sid = store.add_spice(conn, "Za'atar", "small")[0]["id"]
    assert store.get_spice(conn, sid)["name"] == "Za'atar"
    assert store.owned_keys(conn) == {"za'atar"}


def test_list_spices_query_folds_curly_apostrophes(conn):
    store.add_spice(conn, "Za'atar", "small")
    assert [r["name"] for r in store.list_spices(conn, query="za’a")] == ["Za'atar"]


def test_list_spices_query_wildcards_and_backslash_are_literal(conn):
    store.add_spice(conn, "Cumin", "small")
    store.add_spice(conn, "A_B", "small")
    store.add_spice(conn, "C\\D", "small")
    assert [r["name"] for r in store.list_spices(conn, query="_")] == ["A_B"]
    assert [r["name"] for r in store.list_spices(conn, query="\\")] == ["C\\D"]
    assert [r["name"] for r in store.list_spices(conn, query="%")] == []
