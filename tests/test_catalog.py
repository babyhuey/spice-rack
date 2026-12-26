from app import catalog
from app.names import clean, key


def test_catalog_is_large_enough():
    assert len(catalog.names()) >= 250


def test_catalog_names_are_clean_unique_and_sorted():
    names = catalog.names()
    assert all(n == clean(n) for n in names)
    keys = [key(n) for n in names]
    assert len(set(keys)) == len(keys)
    assert keys == sorted(keys)


def test_za_atar_present():
    assert "Za'atar" in catalog.names()


def test_suggest_blank_query_is_empty():
    assert catalog.suggest("", set()) == []
    assert catalog.suggest("   ", set()) == []


def test_suggest_prefix_first():
    assert catalog.suggest("cum", set())[0].startswith("Cum")


def test_suggest_includes_later_word_match():
    results = catalog.suggest("pepper", set(), limit=100)
    assert any(r.casefold().split()[0] != "pepper" and "pepper" in r.casefold().split()[1:] for r in results)


def test_suggest_ranks_prefix_then_word_then_substring():
    results = catalog.suggest("pepper", set(), limit=1000)
    rank = lambda n: 0 if key(n).startswith("pepper") else 1 if any(w.startswith("pepper") for w in key(n).split()) else 2
    assert [rank(r) for r in results] == sorted(rank(r) for r in results)


def test_suggest_excludes_keys():
    owned = {key(n) for n in catalog.names() if "umin" in n}
    assert catalog.suggest("cumin", owned) == []


def test_suggest_respects_limit():
    assert len(catalog.suggest("a", set())) == 8


def test_canonical_uses_catalog_spelling():
    assert catalog.canonical("  garam  MASALA ") == "Garam Masala"


def test_canonical_falls_back_to_clean():
    assert catalog.canonical("my  own mix") == "my own mix"


def test_curly_apostrophe_matches_za_atar():
    assert catalog.canonical("za’atar") == "Za'atar"
    assert "Za'atar" in catalog.suggest("za’a", set())
