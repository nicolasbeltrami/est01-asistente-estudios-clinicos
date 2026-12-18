from factories import make_facts

from est01.core.facts import DiabetesFact, Facts
from est01.core.icd10 import TYPE_2_DIABETES, diagnosis_code


def test_type_2_diabetes_is_coded_e11():
    assert TYPE_2_DIABETES == "E11"
    assert diagnosis_code(make_facts()) == "E11"


def test_type_2_is_coded_even_when_the_diagnosis_date_is_unknown():
    diabetes = DiabetesFact(kind="type_2", diagnosis_year=None, diagnosis_month=None, sentence=2)
    assert diagnosis_code(make_facts(diabetes=diabetes)) == "E11"


def test_other_or_unknown_diabetes_is_not_coded():
    type_1 = DiabetesFact(kind="type_1", diagnosis_year=2009, diagnosis_month=None, sentence=2)
    assert diagnosis_code(make_facts(diabetes=type_1)) is None
    assert diagnosis_code(Facts.empty()) is None
