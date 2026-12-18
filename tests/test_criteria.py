import pytest
from factories import FEMALE, MALE, SENTENCES, make_facts

from est01.core.criteria import evaluate
from est01.core.domain import Criterion, Status
from est01.core.facts import (
    AgeFact,
    DiabetesFact,
    InsulinFact,
    MeasureFact,
    PregnancyFact,
    StudyFact,
)

C = Criterion
S = Status


def status_of(criterion, facts, sex=MALE, sentences=SENTENCES):
    return evaluate(facts, sex, sentences)[criterion].status


@pytest.mark.parametrize(
    ("age", "expected"),
    [(39, S.NO_CUMPLE), (40, S.CUMPLE), (75, S.CUMPLE), (76, S.NO_CUMPLE), (None, S.SIN_INFO)],
)
def test_age_range(age, expected):
    facts = make_facts(age=AgeFact(value=age, sentence=None if age is None else 1))
    assert status_of(C.EDAD, facts) is expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (7.4, S.NO_CUMPLE),
        (7.5, S.CUMPLE),
        (10.0, S.CUMPLE),
        (10.1, S.NO_CUMPLE),
        (None, S.SIN_INFO),
    ],
)
def test_hba1c_range(value, expected):
    facts = make_facts(hba1c=MeasureFact(value=value, sentence=None if value is None else 3))
    assert status_of(C.HBA1C, facts) is expected


@pytest.mark.parametrize(
    ("kind", "year", "month", "expected"),
    [
        ("type_1", 2009, None, S.NO_CUMPLE),
        ("type_2", 2025, 11, S.CUMPLE),
        ("type_2", 2025, 12, S.SIN_INFO),  # same month one year before: cannot tell
        ("type_2", 2026, 1, S.NO_CUMPLE),
        ("type_2", 2015, None, S.CUMPLE),
        ("type_2", 2025, None, S.SIN_INFO),
        ("type_2", 2026, None, S.NO_CUMPLE),
        ("type_2", None, None, S.SIN_INFO),
        (None, None, None, S.SIN_INFO),
    ],
)
def test_diagnosis_requires_type_2_for_at_least_one_year(kind, year, month, expected):
    diabetes = DiabetesFact(kind=kind, diagnosis_year=year, diagnosis_month=month, sentence=2)
    assert status_of(C.DIAGNOSTICO, make_facts(diabetes=diabetes)) is expected


@pytest.mark.parametrize(
    ("egfr", "expected"), [(29.0, S.CUMPLE), (30.0, S.NO_CUMPLE), (None, S.SIN_INFO)]
)
def test_severe_renal_failure_is_egfr_below_30(egfr, expected):
    facts = make_facts(egfr=MeasureFact(value=egfr, sentence=None if egfr is None else 4))
    assert status_of(C.RENAL, facts) is expected


@pytest.mark.parametrize(
    ("value", "expected"),
    [("uses", S.CUMPLE), ("does_not_use", S.NO_CUMPLE), (None, S.SIN_INFO)],
)
def test_insulin(value, expected):
    facts = make_facts(insulin=InsulinFact(value=value, sentence=None if value is None else 5))
    assert status_of(C.INSULINA, facts) is expected


def test_pregnancy_does_not_apply_to_men_and_cites_patient_sentence():
    result = evaluate(make_facts(), MALE, SENTENCES)[C.EMBARAZO]
    assert result.status is S.NO_APLICA
    assert result.quote == SENTENCES[1]


@pytest.mark.parametrize(
    ("age", "pregnancy", "expected"),
    [
        (51, None, S.NO_APLICA),
        (50, "not_pregnant", S.NO_CUMPLE),
        (50, "pregnant", S.CUMPLE),
        (45, None, S.SIN_INFO),
        (None, None, S.SIN_INFO),
    ],
)
def test_pregnancy_applies_to_women_aged_50_or_less(age, pregnancy, expected):
    facts = make_facts(
        age=AgeFact(value=age, sentence=None if age is None else 1),
        pregnancy=PregnancyFact(value=pregnancy, sentence=None if pregnancy is None else 6),
    )
    assert status_of(C.EMBARAZO, facts, sex=FEMALE) is expected


@pytest.mark.parametrize(
    ("status", "year", "month", "expected"),
    [
        ("active", None, None, S.CUMPLE),
        ("none", None, None, S.NO_CUMPLE),
        ("ended", 2026, 7, S.CUMPLE),
        ("ended", 2026, 6, S.SIN_INFO),  # exactly six months: cannot tell
        ("ended", 2026, 5, S.NO_CUMPLE),
        ("ended", 2025, 1, S.NO_CUMPLE),
        ("ended", 2026, None, S.SIN_INFO),
        ("ended", None, None, S.SIN_INFO),
        (None, None, None, S.SIN_INFO),
    ],
)
def test_other_study_in_last_six_months(status, year, month, expected):
    study = StudyFact(status=status, end_year=year, end_month=month, sentence=6)
    assert status_of(C.OTRO_ESTUDIO, make_facts(other_study=study)) is expected


def test_decided_criteria_quote_their_sentence():
    results = evaluate(make_facts(), MALE, SENTENCES)
    assert results[C.EDAD].quote == SENTENCES[1]
    assert results[C.INSULINA].quote == SENTENCES[5]


def test_missing_information_has_no_quote():
    facts = make_facts(hba1c=MeasureFact(value=None, sentence=None))
    assert evaluate(facts, MALE, SENTENCES)[C.HBA1C].quote is None


def test_value_with_invalid_sentence_index_becomes_missing_information():
    facts = make_facts(hba1c=MeasureFact(value=8.4, sentence=99))
    result = evaluate(facts, MALE, SENTENCES)[C.HBA1C]
    assert result.status is S.SIN_INFO
    assert result.quote is None


def test_sentence_with_redacted_data_is_never_quoted():
    sentences = [*SENTENCES]
    sentences[1] = "Paciente hombre de 58 años, RUT [RUT]."
    result = evaluate(make_facts(), MALE, sentences)[C.EDAD]
    assert result.status is S.SIN_INFO
    assert result.quote is None
