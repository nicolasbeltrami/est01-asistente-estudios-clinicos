"""Recording of the model's real responses so they can be replayed without a key (R8)."""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from est01.app.pipeline import ProgressCallback, assess_all
from est01.core.domain import Note
from est01.extraction.base import Extractor
from est01.extraction.recorded import CapturingExtractor


@dataclass(frozen=True)
class RecordingResult:
    count: int
    failed: list[str]


def record_responses(
    notes: Mapping[str, Note],
    extractor: Extractor,
    model: str,
    out: Path,
    on_progress: ProgressCallback | None = None,
) -> RecordingResult:
    """Run every note through `extractor` and save the responses; nothing is saved on any failure."""
    capture = CapturingExtractor(extractor, model)
    assessments = assess_all(notes, capture, on_progress=on_progress)
    failed = [a.note_id for a in assessments.values() if a.error]
    if not failed:
        capture.save(out)
    return RecordingResult(count=capture.count, failed=failed)
