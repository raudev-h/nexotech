"""Integer settings read from the environment.

Shared by the analysis (spec 003 §10.1) and feedback (spec 005 RF-F6-05.2)
settings. The value is read on every call, without caching, so tests can use
``monkeypatch``. An empty or missing variable means the default; a value that is
not an integer or is out of range raises ``RuntimeError``.
"""

import os


def read_int(name: str, default: int, minimum: int, maximum: int | None = None) -> int:
    """Integer ``name`` from the environment, ``default`` when empty or missing;
    ``RuntimeError`` if it is not an integer in ``[minimum, maximum]``."""
    raw = os.environ.get(name)
    if not raw:
        return default
    if maximum is None:
        error = f"{name} must be an integer >= {minimum}"
    else:
        error = f"{name} must be an integer between {minimum} and {maximum}"
    try:
        value = int(raw)
    except ValueError:
        raise RuntimeError(error) from None
    if value < minimum or (maximum is not None and value > maximum):
        raise RuntimeError(error)
    return value
