import pytest

from est01.core.domain import Criterion, Outcome, Status
from est01.core.notice import MAX_WORDS, build_notice

C = Criterion
S = Status

CANDIDATE = {
    C.EDAD: S.CUMPLE,
    C.DIAGNOSTICO: S.CUMPLE,
    C.HBA1C: S.CUMPLE,
    C.EMBARAZO: S.NO_APLICA,
    C.RENAL: S.NO_CUMPLE,
    C.INSULINA: S.NO_CUMPLE,
    C.OTRO_ESTUDIO: S.NO_CUMPLE,
}


def test_candidate_notice():
    assert build_notice("PAC-310", Outcome.CANDIDATO, CANDIDATE) == (
        "EST-01 · PAC-310 podría ser candidato. Cumple: edad, diagnóstico, HbA1c. "
        "Sin exclusiones detectadas. Revise la evidencia antes de conversar con el paciente. "
        "Este aviso no contacta al paciente."
    )


def test_review_notice_lists_missing_information():
    statuses = {**CANDIDATE, C.HBA1C: S.SIN_INFO}
    assert build_notice("PAC-325", Outcome.REVISAR, statuses) == (
        "EST-01 · PAC-325 requiere revisión. Cumple: edad, diagnóstico. "
        "Falta información: HbA1c. Revise la evidencia antes de conversar con el paciente. "
        "Este aviso no contacta al paciente."
    )


def test_no_notice_for_non_candidates():
    assert build_notice("PAC-328", Outcome.NO_CANDIDATO, CANDIDATE) is None


def test_worst_case_notice_fits_word_limit():
    statuses = dict.fromkeys(Criterion, S.SIN_INFO)
    notice = build_notice("PAC-301", Outcome.REVISAR, statuses)
    assert "Cumple: ninguno." in notice
    assert len(notice.split()) <= MAX_WORDS


def test_rejects_anything_but_a_patient_code():
    with pytest.raises(ValueError):
        build_notice("Fernanda Vergara", Outcome.CANDIDATO, CANDIDATE)
