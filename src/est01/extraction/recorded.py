"""Recorded model responses, replayed without an API key.

R8 accepts a simulated model. The recordings are the real responses of the model to the
redacted, numbered text of every note. They are keyed by a hash of that text, so they contain
facts and token counts, never note text or personal data.
"""

import hashlib
import json
import threading
from pathlib import Path
from typing import Any, TypedDict

from pydantic import ValidationError

from est01.core.facts import Facts
from est01.extraction.base import Extraction, ExtractionError, Extractor, Usage, format_sentences


def payload_key(model: str, sentences: list[str]) -> str:
    return hashlib.sha256(f"{model}\n{format_sentences(sentences)}".encode()).hexdigest()


class Recording(TypedDict):
    """One line of the recordings file: the facts the model returned for one redacted note."""

    key: str
    model: str
    facts: dict[str, Any]
    usage: dict[str, int] | None


def _load(path: Path) -> dict[str, Recording]:
    with path.open(encoding="utf-8") as file:
        entries = (json.loads(line) for line in file if line.strip())
        return {entry["key"]: entry for entry in entries}


class ReplayExtractor:
    """Serves the recorded response for a note; a note without recording goes to review."""

    def __init__(self, path: Path, model: str) -> None:
        self.model = model
        self._entries = _load(path)

    def extract(self, sentences: list[str]) -> Extraction:
        entry = self._entries.get(payload_key(self.model, sentences))
        if entry is None:
            raise ExtractionError("no hay respuesta grabada para esta nota")
        try:
            usage = Usage(**entry["usage"]) if entry["usage"] else None
            return Extraction(facts=Facts.model_validate(entry["facts"]), usage=usage)
        except (KeyError, TypeError, ValidationError) as exc:
            raise ExtractionError("la respuesta grabada no coincide con el esquema actual") from exc


class CapturingExtractor:
    """Wraps a live extractor and remembers every successful response."""

    def __init__(self, inner: Extractor, model: str) -> None:
        self._inner = inner
        self._model = model
        self._lock = threading.Lock()
        self._entries: dict[str, Recording] = {}

    def extract(self, sentences: list[str]) -> Extraction:
        extraction = self._inner.extract(sentences)
        key = payload_key(self._model, sentences)
        usage = extraction.usage
        entry: Recording = {
            "key": key,
            "model": self._model,
            "facts": extraction.facts.model_dump(),
            "usage": (
                {"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens}
                if usage
                else None
            ),
        }
        with self._lock:
            self._entries[key] = entry
        return extraction

    @property
    def count(self) -> int:
        with self._lock:
            return len(self._entries)

    def save(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with self._lock:
            entries = dict(self._entries)
        lines = [json.dumps(entries[k], ensure_ascii=False) for k in sorted(entries)]
        # Write next to the target and swap, so a crash never leaves a half-written file.
        temporary = path.with_name(f"{path.name}.tmp")
        temporary.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8")
        temporary.replace(path)
