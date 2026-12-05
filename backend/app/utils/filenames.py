"""
Upload filename sanitizing.

A client controls the filename it sends. We reduce it to a plain, bounded
basename before using it anywhere: in the storage key, and in the
`original_filename` column (String(255), which Postgres enforces, so an
over-long name would otherwise surface as a 500).

Deliberately minimal: international names are kept as they are (non-ASCII
filenames are normal for real users). Only path structure, control
characters and length are normalized.
"""

import re

MAX_FILENAME_LENGTH = 100

_CONTROL_CHARACTERS = re.compile(r"[\x00-\x1f\x7f]")


def sanitize_filename(raw: str | None) -> str:
    """
    Returns a safe basename, or "" if nothing usable is left (the caller's
    extension check then rejects it).

    - Drops any directory part, whether the client used forward or back slashes.
    - Removes control characters (including NUL and newlines).
    - Removes leading dots, so a name can't be hidden or ".."-like.
    - Shortens very long names but keeps the extension.
    """
    if not raw:
        return ""
    name = raw.replace("\\", "/").split("/")[-1]
    name = _CONTROL_CHARACTERS.sub("", name).strip().lstrip(".")
    if len(name) > MAX_FILENAME_LENGTH:
        dot = name.rfind(".")
        stem, extension = (name[:dot], name[dot:]) if dot != -1 else (name, "")
        name = stem[: max(1, MAX_FILENAME_LENGTH - len(extension))] + extension
    return name
