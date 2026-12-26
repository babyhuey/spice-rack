import sqlite3
from pathlib import Path

from app.names import clean, fold, key

SIZES = ("small", "medium", "large")
LEVELS = ("full", "half", "low", "out")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS spices (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    name_key TEXT NOT NULL UNIQUE,
    size TEXT NOT NULL CHECK (size IN ('small', 'medium', 'large')),
    level TEXT NOT NULL DEFAULT 'full' CHECK (level IN ('full', 'half', 'low', 'out')),
    on_list INTEGER NOT NULL DEFAULT 0
)
"""


class DuplicateName(Exception):
    pass


class NotFound(Exception):
    pass


def connect(path: str) -> sqlite3.Connection:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute(_SCHEMA)
    conn.commit()
    return conn


def _check_size(size: str) -> None:
    if size not in SIZES:
        raise ValueError(f"size must be one of {", ".join(SIZES)}")


def _check_level(level: str) -> None:
    if level not in LEVELS:
        raise ValueError(f"level must be one of {", ".join(LEVELS)}")


def get_spice(conn: sqlite3.Connection, spice_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM spices WHERE id = ?", (spice_id,)).fetchone()
    if row is None:
        raise NotFound(spice_id)
    return row


def add_spice(conn: sqlite3.Connection, name: str, size: str) -> tuple[sqlite3.Row, bool]:
    _check_size(size)
    display, name_key = clean(name), key(name)
    existing = conn.execute("SELECT * FROM spices WHERE name_key = ?", (name_key,)).fetchone()
    if existing is not None:
        return existing, False
    cur = conn.execute(
        "INSERT INTO spices (name, name_key, size) VALUES (?, ?, ?)",
        (display, name_key, size),
    )
    conn.commit()
    return get_spice(conn, cur.lastrowid), True


def list_spices(conn: sqlite3.Connection, low_only: bool = False, query: str = "") -> list[sqlite3.Row]:
    sql = "SELECT * FROM spices WHERE 1 = 1"
    params: list[str] = []
    if low_only:
        sql += " AND level IN ('low', 'out')"
    query = fold(query)
    if query:
        escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        sql += " AND name_key LIKE ? ESCAPE '\\'"
        params.append(f"%{escaped}%")
    return conn.execute(sql + " ORDER BY name_key", params).fetchall()


def set_level(conn: sqlite3.Connection, spice_id: int, level: str) -> sqlite3.Row:
    _check_level(level)
    get_spice(conn, spice_id)
    if level == "out":
        conn.execute("UPDATE spices SET level = ?, on_list = 1 WHERE id = ?", (level, spice_id))
    elif level == "low":
        conn.execute("UPDATE spices SET level = ? WHERE id = ?", (level, spice_id))
    else:
        conn.execute("UPDATE spices SET level = ?, on_list = 0 WHERE id = ?", (level, spice_id))
    conn.commit()
    return get_spice(conn, spice_id)


def update_spice(conn: sqlite3.Connection, spice_id: int, name: str, size: str) -> sqlite3.Row:
    _check_size(size)
    display, name_key = clean(name), key(name)
    get_spice(conn, spice_id)
    clash = conn.execute(
        "SELECT 1 FROM spices WHERE name_key = ? AND id != ?", (name_key, spice_id)
    ).fetchone()
    if clash is not None:
        raise DuplicateName(display)
    conn.execute(
        "UPDATE spices SET name = ?, name_key = ?, size = ? WHERE id = ?",
        (display, name_key, size, spice_id),
    )
    conn.commit()
    return get_spice(conn, spice_id)


def delete_spice(conn: sqlite3.Connection, spice_id: int) -> None:
    get_spice(conn, spice_id)
    conn.execute("DELETE FROM spices WHERE id = ?", (spice_id,))
    conn.commit()


def _set_on_list(conn: sqlite3.Connection, spice_id: int, on_list: int) -> sqlite3.Row:
    get_spice(conn, spice_id)
    conn.execute("UPDATE spices SET on_list = ? WHERE id = ?", (on_list, spice_id))
    conn.commit()
    return get_spice(conn, spice_id)


def add_to_list(conn: sqlite3.Connection, spice_id: int) -> sqlite3.Row:
    return _set_on_list(conn, spice_id, 1)


def remove_from_list(conn: sqlite3.Connection, spice_id: int) -> sqlite3.Row:
    return _set_on_list(conn, spice_id, 0)


def mark_bought(conn: sqlite3.Connection, spice_id: int) -> sqlite3.Row:
    return set_level(conn, spice_id, "full")


def shopping_list(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM spices WHERE on_list = 1 ORDER BY name_key").fetchall()


def low_count(conn: sqlite3.Connection) -> int:
    return conn.execute("SELECT COUNT(*) FROM spices WHERE level IN ('low', 'out')").fetchone()[0]


def owned_keys(conn: sqlite3.Connection) -> set[str]:
    return {r["name_key"] for r in conn.execute("SELECT name_key FROM spices")}
