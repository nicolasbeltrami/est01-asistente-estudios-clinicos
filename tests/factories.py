"""Shared test builders."""

from est01.core.domain import BiologicalSex
from est01.core.facts import (
    AgeFact,
    DiabetesFact,
    Facts,
    InsulinFact,
    MeasureFact,
    PregnancyFact,
    StudyFact,
)
from est01.extraction.base import Extraction, Usage

SENTENCES = [f"Oración {index}." for index in range(8)]
MALE = BiologicalSex.MALE
FEMALE = BiologicalSex.FEMALE


def make_facts(**overrides) -> Facts:
    """Facts of a typical candidate; override any field."""
    fields = {
        "age": AgeFact(value=58, sentence=1),
        "diabetes": DiabetesFact(kind="type_2", diagnosis_year=2019, diagnosis_month=3, sentence=2),
        "hba1c": MeasureFact(value=8.4, sentence=3),
        "egfr": MeasureFact(value=72.0, sentence=4),
        "insulin": InsulinFact(value="does_not_use", sentence=5),
        "pregnancy": PregnancyFact(value=None, sentence=None),
        "other_study": StudyFact(status="none", end_year=None, end_month=None, sentence=6),
    }
    fields.update(overrides)
    return Facts(**fields)


class RecordingExtractor:
    """Returns fixed facts and remembers what it received."""

    def __init__(self, facts: Facts) -> None:
        self.facts = facts
        self.received: list[list[str]] = []

    def extract(self, sentences: list[str]) -> Extraction:
        self.received.append(list(sentences))
        return Extraction(facts=self.facts, usage=Usage(input_tokens=100, output_tokens=20))
