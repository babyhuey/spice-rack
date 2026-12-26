import html
import re

import pytest
from fastapi.testclient import TestClient

from app import catalog
from app.main import app_from_env, create_app

HX = {"HX-Request": "true"}


@pytest.fixture
def client(tmp_path):
    c = TestClient(create_app(str(tmp_path / "s.db"), "u", "p"))
    c.auth = ("u", "p")
    return c


def add(client, name, size="small"):
    return client.post("/spices", data={"name": name, "size": size}, headers=HX)


def row_count(client, path="/"):
    return client.get(path).text.count('id="spice-')


def test_healthz_is_open(client):
    r = TestClient(client.app).get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_auth_required(client):
    anon = TestClient(client.app)
    r = anon.get("/")
    assert r.status_code == 401
    assert r.headers["www-authenticate"].startswith("Basic")
    assert anon.get("/", auth=("u", "wrong")).status_code == 401
    assert anon.get("/", auth=("wrong", "p")).status_code == 401
    assert anon.get("/", auth=("ü", "ß")).status_code == 401
    assert anon.post("/spices", data={"name": "x", "size": "small"}, headers=HX).status_code == 401
    assert anon.get("/static/htmx.min.js").status_code == 401


def test_post_requires_hx_request(client):
    r = client.post("/spices", data={"name": "cumin", "size": "small"})
    assert r.status_code == 403
    assert row_count(client) == 0


def test_add_spice(client):
    r = add(client, "cumin seed", "large")
    assert r.status_code == 200
    assert "Cumin Seed" in r.text
    assert "Large" in r.text
    assert 'class="spice highlight"' in r.text


def test_add_same_name_twice_keeps_one_row(client):
    add(client, "cumin seed", "large")
    r = add(client, " CUMIN   seed ", "small")
    assert r.status_code == 200
    assert row_count(client) == 1
    assert "highlight" in r.text


def test_add_rejects_bad_input(client):
    assert add(client, "cumin", "huge").status_code == 400
    assert add(client, "   ", "small").status_code == 400
    assert add(client, "cumin", "").status_code == 400
    assert row_count(client) == 0


def test_out_goes_on_list_and_bought_restores_full(client):
    add(client, "cumin seed")
    r = client.post("/spices/1/level", data={"level": "out"}, headers=HX)
    assert r.status_code == 200
    assert "Cumin Seed" in client.get("/list").text
    client.post("/list/1/bought", headers=HX)
    assert "Nothing to buy." in client.get("/list").text
    assert re.search(r'value="full"[^>]*aria-pressed="true"', client.get("/").text)


def test_low_notice_add_to_list_and_remove(client):
    add(client, "cumin seed")
    r = client.post("/spices/1/level", data={"level": "low"}, headers=HX)
    assert 'hx-swap-oob="true"' in r.text
    home = client.get("/").text
    assert "1 running low" in home
    assert "Add to list" in home
    client.post("/spices/1/list", headers=HX)
    assert "Cumin Seed" in client.get("/list").text
    assert "On list" in client.get("/").text
    client.post("/list/1/remove", headers=HX)
    assert "Cumin Seed" not in client.get("/list").text
    assert "Cumin Seed" in client.get("/?low=1").text


def test_low_filter_hides_full_spices(client):
    add(client, "cumin seed")
    add(client, "paprika")
    client.post("/spices/1/level", data={"level": "low"}, headers=HX)
    body = client.get("/?low=1").text
    assert "Cumin Seed" in body
    assert "Paprika" not in body


def test_empty_states(client):
    assert "No spices yet. Type a name above to add your first." in client.get("/").text
    assert "Nothing to buy." in client.get("/list").text


def test_search_suggests_catalog_names_not_owned(client):
    body = client.get("/search?q=cum").text
    assert "/new?name=Cumin%20Seed\"" in body
    add(client, "cumin seed")
    body = client.get("/search?q=cum").text
    assert "/new?name=Cumin%20Seed\"" not in body
    assert 'id="spice-1"' in body


def test_search_offers_add_for_unknown_name(client):
    body = client.get("/search?q=zzqx").text
    assert "Add" in body
    assert "zzqx" in body


def test_search_has_no_add_entry_for_owned_or_catalog_name(client):
    assert "Add &#34;" not in client.get("/search?q=cumin seed").text
    add(client, "my blend")
    assert "Add &#34;" not in client.get("/search?q=my blend").text


def test_blank_search_returns_full_list(client):
    add(client, "cumin seed")
    add(client, "paprika")
    assert row_count(client, "/search?q=") == 2


def test_missing_ids_are_404(client):
    assert client.post("/spices/999/level", data={"level": "low"}, headers=HX).status_code == 404
    assert client.get("/spices/999/edit").status_code == 404
    assert client.post("/spices/999/delete", headers=HX).status_code == 404


def test_bad_level_is_400(client):
    add(client, "cumin")
    assert client.post("/spices/1/level", data={"level": "plenty"}, headers=HX).status_code == 400


def test_rename_to_existing_name_is_409(client):
    add(client, "cumin")
    add(client, "paprika")
    r = client.post("/spices/2", data={"name": " CUMIN", "size": "small"}, headers=HX)
    assert r.status_code == 409
    assert "You already have that spice" in r.text
    assert r.headers["hx-retarget"] == "#edit-error-2"


def test_edit_and_save(client):
    add(client, "cumin")
    assert "Delete" in client.get("/spices/1/edit").text
    r = client.post("/spices/1", data={"name": "Cumin Ground", "size": "large"}, headers=HX)
    assert r.status_code == 200
    assert "Cumin Ground" in r.text
    assert "Large" in r.text


def test_delete_spice(client):
    add(client, "cumin")
    add(client, "paprika")
    r = client.post("/spices/1/delete", headers=HX)
    assert r.status_code == 200
    assert row_count(client) == 1


def test_user_text_is_escaped(client):
    evil = "<b>x</b> & \"y\" 'z'"
    assert add(client, evil).status_code == 200
    body = client.get("/").text
    assert "&lt;b&gt;" in body
    assert "<b>x</b>" not in body
    assert client.get("/search", params={"q": "<b>"}).status_code == 200
    edit = client.get("/spices/1/edit")
    assert edit.status_code == 200
    assert "&lt;b&gt;x&lt;/b&gt;" in edit.text
    assert "<b>x</b>" not in edit.text
    new = client.get("/new", params={"name": evil})
    assert "<b>x</b>" not in new.text


def test_apostrophe_name_round_trip(client):
    expected = catalog.canonical("za'atar")
    r = client.get("/new", params={"name": "za'atar"})
    assert r.status_code == 200
    assert expected in html.unescape(r.text)
    assert add(client, "za'atar").status_code == 200
    assert expected in html.unescape(client.get("/").text)


def test_new_offers_three_sizes(client):
    body = client.get("/new", params={"name": "cumin seed"}).text
    assert "Cumin Seed" in body
    for size in ("small", "medium", "large"):
        assert f'value="{size}"' in body


def test_app_from_env_requires_credentials(monkeypatch, tmp_path):
    monkeypatch.setenv("SPICE_USER", "u")
    monkeypatch.setenv("SPICE_PASSWORD", "p")
    monkeypatch.setenv("SPICE_DB", str(tmp_path / "e.db"))
    assert app_from_env() is not None
    monkeypatch.delenv("SPICE_USER")
    with pytest.raises(SystemExit, match="SPICE_USER"):
        app_from_env()
    monkeypatch.setenv("SPICE_USER", "u")
    monkeypatch.setenv("SPICE_PASSWORD", "")
    with pytest.raises(SystemExit, match="SPICE_PASSWORD"):
        app_from_env()


def test_static_htmx_served_and_no_external_urls(client):
    r = client.get("/static/htmx.min.js")
    assert r.status_code == 200
    assert "htmx" in r.text
    assert client.get("/static/nope.js").status_code == 404
    for path in ("/", "/list", "/search?q=cum"):
        body = client.get(path).text
        assert "http://" not in body and "https://" not in body


def test_error_bodies_are_short_plain_text(client):
    add(client, "cumin")
    r = client.post("/spices/1", data={"name": "   ", "size": "small"}, headers=HX)
    assert r.status_code == 400
    assert r.headers["content-type"].startswith("text/plain")
    assert "name is required" in r.text
    r = client.post("/spices/999/level", data={"level": "low"}, headers=HX)
    assert r.status_code == 404
    assert r.headers["content-type"].startswith("text/plain")
    assert "<" not in r.text


def test_error_bar_is_wired_up(client):
    body = client.get("/").text
    assert 'id="error-bar" class="error-bar" role="alert"' in body
    assert "/static/errors.js" in body
    assert client.get("/static/errors.js").status_code == 200


def test_search_with_curly_apostrophe_finds_owned_spice(client):
    add(client, "za'atar")
    body = client.get("/search", params={"q": "za’atar"}).text
    assert 'id="spice-1"' in body
    assert "No spices yet" not in body


def test_nonblank_search_never_claims_empty_inventory(client):
    assert "No spices yet" not in client.get("/search?q=zzqx").text
    add(client, "cumin")
    assert "No spices yet" not in client.get("/search?q=zzqx").text


def test_huge_spice_id_is_not_a_server_error(client):
    assert client.get("/spices/99999999999999999999/edit").status_code == 422
    assert client.post("/spices/0/level", data={"level": "low"}, headers=HX).status_code == 422


def test_new_with_blank_name_is_plain_400(client):
    r = client.get("/new", params={"name": "  "})
    assert r.status_code == 400
    assert r.headers["content-type"].startswith("text/plain")


def test_accessible_labels(client):
    add(client, "cumin")
    client.post("/spices/1/level", data={"level": "low"}, headers=HX)
    body = client.get("/").text
    assert 'role="group" aria-label="Level for cumin"' in body
    assert 'aria-label="Add cumin to list"' in body
    assert 'id="low-notice" class="notice" aria-live="polite"' in body


def test_level_fragment_carries_correct_oob_counts(client):
    add(client, "cumin")
    add(client, "paprika")
    client.post("/spices/1/level", data={"level": "low"}, headers=HX)
    r = client.post("/spices/2/level", data={"level": "out"}, headers=HX)
    assert "2 running low" in r.text
    assert '<span id="list-count" hx-swap-oob="true">(1)</span>' in r.text


def test_low_view_notice_links_back_to_all(client):
    add(client, "cumin")
    r = client.post(
        "/spices/1/level",
        data={"level": "low"},
        headers={**HX, "HX-Current-URL": "http://testserver/?low=1"},
    )
    assert "Show all" in r.text
    r = client.post("/spices/1/level", data={"level": "low"}, headers=HX)
    assert "Show all" not in r.text and "View" in r.text


def test_missing_ids_404_on_list_and_save(client):
    assert client.post("/list/999/bought", headers=HX).status_code == 404
    assert client.post("/spices/999", data={"name": "x", "size": "small"}, headers=HX).status_code == 404


def test_app_from_env_rejects_non_ascii_credentials(monkeypatch, tmp_path):
    monkeypatch.setenv("SPICE_DB", str(tmp_path / "e.db"))
    monkeypatch.setenv("SPICE_USER", "usér")
    monkeypatch.setenv("SPICE_PASSWORD", "p")
    with pytest.raises(SystemExit, match="SPICE_USER must contain only ASCII"):
        app_from_env()
    monkeypatch.setenv("SPICE_USER", "u")
    monkeypatch.setenv("SPICE_PASSWORD", "päss")
    with pytest.raises(SystemExit, match="SPICE_PASSWORD must contain only ASCII"):
        app_from_env()


def test_rename_uses_catalog_spelling(client):
    add(client, "my blend")
    r = client.post("/spices/1", data={"name": "garam masala", "size": "small"}, headers=HX)
    assert r.status_code == 200
    assert "Garam Masala" in r.text


LOW_VIEW = {**HX, "HX-Current-URL": "http://testserver/?low=1"}


def test_add_in_low_view_returns_low_only_list(client):
    add(client, "cumin")
    client.post("/spices/1/level", data={"level": "low"}, headers=HX)
    r = client.post("/spices", data={"name": "paprika", "size": "small"}, headers=LOW_VIEW)
    assert r.text.count('id="spice-') == 1
    assert "Paprika" not in r.text
    assert "hx-reswap" not in {k.lower() for k in r.headers}


def test_blank_search_in_low_view_returns_low_only_list(client):
    add(client, "cumin")
    add(client, "paprika")
    client.post("/spices/1/level", data={"level": "low"}, headers=HX)
    r = client.get("/search?q=", headers={"HX-Current-URL": "http://testserver/?low=1"})
    assert r.text.count('id="spice-') == 1


def test_blank_search_with_empty_inventory_says_no_spices(client):
    assert "No spices yet. Type a name above to add your first." in client.get("/search?q=").text


def test_delete_in_low_view_returns_low_only_list(client):
    for name in ("cumin", "paprika", "sage"):
        add(client, name)
    client.post("/spices/1/level", data={"level": "low"}, headers=HX)
    client.post("/spices/2/level", data={"level": "low"}, headers=HX)
    r = client.post("/spices/2/delete", headers=LOW_VIEW)
    assert r.text.count('id="spice-') == 1
    assert "sage" not in r.text


def test_add_and_delete_clear_search_box_without_replacing_it(client):
    clear = """hx-on::before-request="document.getElementById('q').value = ''\""""
    assert clear in client.get("/new", params={"name": "cumin"}).text
    r = add(client, "cumin")
    assert 'id="q"' not in r.text
    assert clear in client.get("/spices/1/edit").text
    assert 'id="q"' not in client.post("/spices/1/delete", headers=HX).text


def test_search_box_searches_again_when_same_text_is_retyped(client):
    assert 'hx-trigger="input delay:200ms, search"' in client.get("/").text


def test_double_taps_cannot_land_on_a_different_control(client):
    assert 'hx-swap="innerHTML swap:300ms"' in client.get("/new", params={"name": "cumin"}).text
    r = add(client, "cumin")
    assert r.headers["hx-reswap"] == "innerHTML swap:300ms show:#spice-1:top"
    assert 'hx-sync="this:replace"' in r.text
    client.post("/spices/1/level", data={"level": "out"}, headers=HX)
    assert client.get("/list").text.count('hx-swap="innerHTML swap:300ms"') == 2


def test_cancelled_login_gets_plain_text(client):
    r = TestClient(client.app).get("/")
    assert r.headers["content-type"].startswith("text/plain")
    assert r.text == "Login required."


def test_catalog_contains():
    assert catalog.contains("cumin seed")
    assert catalog.contains("  CUMIN   seed ")
    assert not catalog.contains("zzqx")


def test_invalid_size_message_is_plain(client):
    r = add(client, "cumin", "huge")
    assert r.text == "size must be one of small, medium, large"


def test_frame_options_header_everywhere(client):
    assert client.get("/").headers["x-frame-options"] == "DENY"
    assert TestClient(client.app).get("/").headers["x-frame-options"] == "DENY"
