from functools import lru_cache
from pathlib import Path

from app.names import clean, fold, key

_CATALOG_FILE = Path(__file__).with_name("catalog.txt")


@lru_cache(maxsize=1)
def _load() -> tuple[tuple[str, ...], dict[str, str]]:
    lines = _CATALOG_FILE.read_text(encoding="utf-8").splitlines()
    display = tuple(line for line in lines if line.strip())
    return display, {key(n): n for n in display}


def names() -> list[str]:
    return list(_load()[0])


def suggest(query: str, exclude_keys: set[str], limit: int = 8) -> list[str]:
    q = fold(query)
    if not q:
        return []
    ranked: list[tuple[int, str, str]] = []
    for name in _load()[0]:
        k = key(name)
        if k in exclude_keys or q not in k:
            continue
        if k.startswith(q):
            rank = 0
        elif any(word.startswith(q) for word in k.split()):
            rank = 1
        else:
            rank = 2
        ranked.append((rank, k, name))
    ranked.sort()
    return [name for _, _, name in ranked[:limit]]


def contains(name: str) -> bool:
    return key(name) in _load()[1]


def canonical(name: str) -> str:
    return _load()[1].get(key(name), clean(name))
