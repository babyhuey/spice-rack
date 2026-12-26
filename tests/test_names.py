import pytest

from app.names import MAX_NAME, clean, key


def test_clean_trims_and_collapses_whitespace():
    assert clean("  black   pepper ") == "black pepper"


def test_key_ignores_case_and_spacing():
    assert key("Black  Pepper") == key("black pepper")


@pytest.mark.parametrize("name", ["", "   ", "x" * (MAX_NAME + 1)])
def test_clean_rejects_empty_and_too_long(name):
    with pytest.raises(ValueError):
        clean(name)


def test_clean_accepts_max_length():
    assert clean("x" * MAX_NAME) == "x" * MAX_NAME


def test_clean_normalizes_curly_apostrophes():
    assert clean("Za’atar") == "Za'atar"
    assert clean("Za‘atar") == "Za'atar"


def test_key_treats_curly_and_plain_apostrophes_alike():
    assert key("za’atar") == key("Za'atar")
