MAX_NAME = 80


def _normalize(text: str) -> str:
    return " ".join(text.replace("\u2018", "'").replace("\u2019", "'").split())


def fold(text: str) -> str:
    return _normalize(text).casefold()


def clean(name: str) -> str:
    cleaned = _normalize(name)
    if not cleaned:
        raise ValueError("name is required")
    if len(cleaned) > MAX_NAME:
        raise ValueError(f"name must be at most {MAX_NAME} characters")
    return cleaned


def key(name: str) -> str:
    return clean(name).casefold()
