"""End-to-end assessment of one note."""

from dataclasses import dataclass

from est01.criteria import evaluate
from est01.data import Note
from est01.decision import decide
from est01.domain import Criterion, CriterionResult, Outcome, Status
from est01.extraction.base import ExtractionError, Extractor, Usage, format_sentences
from est01.extraction.facts import Facts
from est01.notice import build_notice
from est01.privacy import redact
from est01.sentences import split_sentences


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
    )
