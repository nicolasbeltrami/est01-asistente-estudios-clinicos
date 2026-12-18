"""Facts the model extracts from a note. Each fact points to the sentence that supports it.

All fields are required and nullable so the schema works with OpenAI Structured Outputs.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class _Fact(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class AgeFact(_Fact):
    value: int | None
    sentence: int | None


class MeasureFact(_Fact):
    value: float | None
    sentence: int | None


class DiabetesFact(_Fact):
    kind: Literal["type_1", "type_2"] | None
    diagnosis_year: int | None
    diagnosis_month: int | None
    sentence: int | None


class InsulinFact(_Fact):
    value: Literal["uses", "does_not_use"] | None
    sentence: int | None


class PregnancyFact(_Fact):
    value: Literal["pregnant", "not_pregnant"] | None
    sentence: int | None


class StudyFact(_Fact):
    status: Literal["active", "ended", "none"] | None
    end_year: int | None
    end_month: int | None
    sentence: int | None


class Facts(_Fact):
    age: AgeFact
    diabetes: DiabetesFact
    hba1c: MeasureFact
    egfr: MeasureFact
    insulin: InsulinFact
    pregnancy: PregnancyFact
    other_study: StudyFact

    @classmethod
    def empty(cls) -> "Facts":
        return cls(
            age=AgeFact(value=None, sentence=None),
            diabetes=DiabetesFact(
                kind=None, diagnosis_year=None, diagnosis_month=None, sentence=None
            ),
            hba1c=MeasureFact(value=None, sentence=None),
            egfr=MeasureFact(value=None, sentence=None),
            insulin=InsulinFact(value=None, sentence=None),
            pregnancy=PregnancyFact(value=None, sentence=None),
            other_study=StudyFact(status=None, end_year=None, end_month=None, sentence=None),
        )
