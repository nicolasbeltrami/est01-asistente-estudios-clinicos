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


@pytest.mark.parametrize("hba1c", [64.0, 1.0, 26.0, -7.0])
def test_implausible_hba1c_is_unknown_not_excluded(hba1c):
    facts = make_facts(hba1c=MeasureFact(value=hba1c, sentence=3))
    assert status_of(C.HBA1C, facts) is S.SIN_INFO


@pytest.mark.parametrize("age", [-5, 131, 580])
def test_implausible_age_is_unknown(age):
    facts = make_facts(age=AgeFact(value=age, sentence=1))
    assert status_of(C.EDAD, facts) is S.SIN_INFO


@pytest.mark.parametrize("egfr", [-10.0, 301.0])
def test_implausible_egfr_is_unknown(egfr):
    facts = make_facts(egfr=MeasureFact(value=egfr, sentence=4))
    assert status_of(C.RENAL, facts) is S.SIN_INFO


@pytest.mark.parametrize(
    ("year", "month"), [(2019, 0), (2019, 13), (2027, 1), (2030, None), (1850, 5)]
)
def test_invalid_diagnosis_date_is_unknown(year, month):
    diabetes = DiabetesFact(kind="type_2", diagnosis_year=year, diagnosis_month=month, sentence=2)
    assert status_of(C.DIAGNOSTICO, make_facts(diabetes=diabetes)) is S.SIN_INFO


@pytest.mark.parametrize(("year", "month"), [(2026, 13), (2026, 0), (2027, 1), (1850, 5)])
def test_invalid_study_end_date_is_unknown(year, month):
    study = StudyFact(status="ended", end_year=year, end_month=month, sentence=6)
    assert status_of(C.OTRO_ESTUDIO, make_facts(other_study=study)) is S.SIN_INFO


def test_plausible_edge_values_still_evaluate():
    assert status_of(C.HBA1C, make_facts(hba1c=MeasureFact(value=8.4, sentence=3))) is S.CUMPLE
    assert status_of(C.EDAD, make_facts(age=AgeFact(value=130, sentence=1))) is S.NO_CUMPLE
    reference = DiabetesFact(kind="type_2", diagnosis_year=2026, diagnosis_month=12, sentence=2)
    assert status_of(C.DIAGNOSTICO, make_facts(diabetes=reference)) is S.NO_CUMPLE


def test_implausible_age_does_not_switch_pregnancy_off():
    facts = make_facts(
        age=AgeFact(value=580, sentence=1), pregnancy=PregnancyFact(value=None, sentence=None)
    )
    assert status_of(C.EMBARAZO, facts, sex=FEMALE) is S.SIN_INFO


@pytest.mark.parametrize("age_sentence", [None, 99])
def test_pregnancy_is_unknown_when_the_age_over_50_has_no_valid_sentence(age_sentence):
    facts = make_facts(
        age=AgeFact(value=60, sentence=age_sentence),
        pregnancy=PregnancyFact(value=None, sentence=None),
    )
    assert status_of(C.EDAD, facts, sex=FEMALE) is S.SIN_INFO
    assert status_of(C.EMBARAZO, facts, sex=FEMALE) is S.SIN_INFO


def test_pregnancy_is_unknown_when_the_age_sentence_was_redacted():
    sentences = [*SENTENCES]
    sentences[1] = "Paciente de 60 años. [RUT]"
    facts = make_facts(
        age=AgeFact(value=60, sentence=1), pregnancy=PregnancyFact(value=None, sentence=None)
    )
    assert status_of(C.EMBARAZO, facts, sex=FEMALE, sentences=sentences) is S.SIN_INFO


def test_pregnancy_does_not_apply_to_a_woman_over_50_with_a_valid_age_sentence():
    facts = make_facts(age=AgeFact(value=60, sentence=1))
    assert status_of(C.EMBARAZO, facts, sex=FEMALE) is S.NO_APLICA
