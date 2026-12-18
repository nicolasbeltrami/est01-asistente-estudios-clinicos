"""Split a note into sentences that can be cited literally (R2, R3)."""

import re

BOUNDARY = re.compile(r"(?<=\.)\s+(?=[A-ZÁÉÍÓÚÑ¿¡])")


def split_sentences(text: str) -> list[str]:
    stripped = text.strip()
    if not stripped:
        return []
    return BOUNDARY.split(stripped)
