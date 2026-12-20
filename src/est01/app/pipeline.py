"""End-to-end assessment of one note."""

import threading
from collections.abc import Callable, Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from est01.config import DEFAULT_WORKERS
from est01.core.criteria import evaluate
from est01.core.decision import decide
from est01.core.domain import Criterion, CriterionResult, Note, Outcome, Status
from est01.core.facts import Facts
from est01.core.icd10 import diagnosis_code
from est01.core.notice import build_notice
from est01.core.privacy import redact
from est01.core.sentences import split_sentences
from est01.extraction.base import ExtractionError, Extractor, Usage, format_sentences


@dataclass(frozen=True)
class Assessment:
    note_id: str
    patient_id: str
    results: dict[Criterion, CriterionResult]
    outcome: Outcome
    notice: str | None
    payload: str  # exact redacted text handed to the extractor
    error: str | None
    usage: Usage | None
    diagnosis_code: str | None  # CIE-10 (E11 for type 2 diabetes)

    @property
    def statuses(self) -> dict[Criterion, Status]:
        return {criterion: result.status for criterion, result in self.results.items()}


def assess(note: Note, extractor: Extractor) -> Assessment:
    sentences = split_sentences(redact(note.text))
    try:
        extraction = extractor.extract(sentences)
        facts, usage, error = extraction.facts, extraction.usage, None
    except ExtractionError as exc:
        facts, usage, error = Facts.empty(), None, f"extractor no disponible: {exc}"
    results = evaluate(facts, note.sex_code, sentences)
    statuses = {criterion: result.status for criterion, result in results.items()}
    outcome = decide(statuses)
    return Assessment(
        note_id=note.note_id,
        patient_id=note.patient_id,
        results=results,
        outcome=outcome,
        notice=build_notice(note.patient_id, outcome, statuses),
        payload=format_sentences(sentences),
        error=error,
        usage=usage,
        diagnosis_code=diagnosis_code(facts, sentences),
    )


ProgressCallback = Callable[[int, int], None]  # (notes done, total notes)


def assess_all(
    notes: Mapping[str, Note],
    extractor: Extractor,
    workers: int = DEFAULT_WORKERS,
    on_progress: ProgressCallback | None = None,
) -> dict[str, Assessment]:
    """Assess every note, overlapping the extractor calls (they wait on the network).

    Results keep the order of `notes`. Each note is independent, so running them
    concurrently does not change any individual result. `on_progress` is called from
    the worker threads each time a note finishes.
    """
    done = 0
    lock = threading.Lock()

    def assess_and_report(note: Note) -> Assessment:
        nonlocal done
        assessment = assess(note, extractor)
        if on_progress:
            with lock:
                done += 1
                on_progress(done, len(notes))
        return assessment

    with ThreadPoolExecutor(max_workers=workers) as pool:
        assessments = pool.map(assess_and_report, notes.values())
        return dict(zip(notes, assessments, strict=True))
