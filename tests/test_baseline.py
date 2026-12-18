from est01.core.domain import Criterion, Status
from est01.evaluation.baseline import assess_baseline

C = Criterion
S = Status


def test_reads_numbers_after_keywords():
    statuses = assess_baseline(
        "Paciente hombre de 58 años. Diabetes mellitus tipo 2. HbA1c 8,4 %. VFG estimada 25 mL/min."
    )
    assert statuses[C.EDAD] is S.CUMPLE
    assert statuses[C.DIAGNOSTICO] is S.CUMPLE
    assert statuses[C.HBA1C] is S.CUMPLE
    assert statuses[C.RENAL] is S.CUMPLE


def test_missing_inclusion_keyword_is_missing_information():
    statuses = assess_baseline("Paciente hombre de 58 años. Glicemia en ayunas 171 mg/dL.")
    assert statuses[C.HBA1C] is S.SIN_INFO
    assert statuses[C.DIAGNOSTICO] is S.SIN_INFO


def test_negation_before_keyword_in_same_sentence_is_not_met():
    statuses = assess_baseline("Sin insulina. No participa en otros estudios clínicos.")
    assert statuses[C.INSULINA] is S.NO_CUMPLE
    assert statuses[C.OTRO_ESTUDIO] is S.NO_CUMPLE


def test_keyword_without_preceding_negation_counts():
    # Known limitations of a keyword rule; this is what the assistant is compared against.
    statuses = assess_baseline("Test de embarazo negativo. Su madre usa insulina.")
    assert statuses[C.EMBARAZO] is S.CUMPLE
    assert statuses[C.INSULINA] is S.CUMPLE


def test_absent_exclusion_keyword_is_not_met():
    statuses = assess_baseline("Paciente mujer de 60 años.")
    assert statuses[C.INSULINA] is S.NO_CUMPLE
    assert statuses[C.RENAL] is S.NO_CUMPLE
