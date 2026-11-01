"""Convert code-to-name maps to and from the options form's text."""

from __future__ import annotations

import re

_CODE = re.compile(r"^[0-9A-Fa-f]{2}$")


def format_map(codes: dict[str, str]) -> str:
    """Return one CODE=Name line per entry."""
    return "\n".join(f"{code}={name}" for code, name in codes.items())


def parse_map(text: str) -> dict[str, str]:
    """Parse CODE=Name lines, raising ValueError if any line is invalid."""
    codes: dict[str, str] = {}
    names: set[str] = set()
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        code, separator, name = line.partition("=")
        code, name = code.strip().upper(), name.strip()
        if not separator or not name or not _CODE.match(code):
            raise ValueError(f"Invalid line: {line}")
        if code in codes or name in names:
            raise ValueError(f"Duplicate entry: {line}")
        codes[code] = name
        names.add(name)
    if not codes:
        raise ValueError("At least one entry is required")
    return codes
