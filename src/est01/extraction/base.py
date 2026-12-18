"""Provider-independent extractor contract."""

from dataclasses import dataclass
from typing import Protocol

from est01.extraction.facts import Facts


class ExtractionError(Exception):
    """The extractor could not produce facts for a note."""


@dataclass(frozen=True)
class Usage:
    input_tokens: int
    output_tokens: int


@dataclass(frozen=True)
class Extraction:
    facts: Facts
    usage: Usage | None


class Extractor(Protocol):
    def extract(self, sentences: list[str]) -> Extraction: ...


def format_sentences(sentences: list[str]) -> str:
    """Exact text sent to any model: redacted sentences with their index."""
    return "\n".join(f"[{index}] {sentence}" for index, sentence in enumerate(sentences))


class UnavailableExtractor:
    """Used when no provider is configured; every note ends in `revisar`."""

    def __init__(self, reason: str) -> None:
        self._reason = reason

    def extract(self, sentences: list[str]) -> Extraction:
        raise ExtractionError(self._reason)
