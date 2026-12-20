from factories import SENTENCES, make_facts

from est01.core.facts import DiabetesFact, Facts
from est01.core.icd10 import TYPE_2_DIABETES, describe, diagnosis_code


def test_type_2_diabetes_is_coded_e11():
    assert TYPE_2_DIABETES == "E11"
    assert diagnosis_code(make_facts(), SENTENCES) == "E11"


def test_type_2_is_coded_even_when_the_diagnosis_date_is_unknown():
    diabetes = DiabetesFact(kind="type_2", diagnosis_year=None, diagnosis_month=None, sentence=2)
    assert diagnosis_code(make_facts(diabetes=diabetes), SENTENCES) == "E11"


def test_other_or_unknown_diabetes_is_not_coded():
    type_1 = DiabetesFact(kind="type_1", diagnosis_year=2009, diagnosis_month=None, sentence=2)
    assert diagnosis_code(make_facts(diabetes=type_1), SENTENCES) is None
    assert diagnosis_code(Facts.empty(), SENTENCES) is None


def test_type_2_is_not_coded_without_a_valid_supporting_sentence():
    for index in (None, 99, -1):
        diabetes = DiabetesFact(
            kind="type_2", diagnosis_year=2019, diagnosis_month=3, sentence=index
        )
        assert diagnosis_code(make_facts(diabetes=diabetes), SENTENCES) is None


def test_type_2_is_not_coded_when_its_sentence_was_redacted():
    sentences = [*SENTENCES]
    sentences[2] = "Antecedentes: diabetes tipo 2. [TELEFONO]"
    assert diagnosis_code(make_facts(), sentences) is None


def test_code_has_its_description():
    assert describe("E11") == "E11 (diabetes mellitus tipo 2)"


def test_describe_an_unknown_code_returns_it_unchanged():
    assert describe("Z99") == "Z99"
