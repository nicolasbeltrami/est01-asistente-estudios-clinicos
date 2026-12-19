import pytest

from est01.core.decision import decide
from est01.core.domain import Criterion, Outcome, Status
from est01.infra.data import load_labels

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


def with_(**changes):
    return {**CANDIDATE, **{C(key): value for key, value in changes.items()}}


def test_all_inclusions_and_no_exclusions_is_candidate():
    assert decide(CANDIDATE) is Outcome.CANDIDATO


def test_failed_inclusion_is_not_candidate():
    assert decide(with_(edad=S.NO_CUMPLE)) is Outcome.NO_CANDIDATO


def test_met_exclusion_is_not_candidate():
    assert decide(with_(insulina=S.CUMPLE)) is Outcome.NO_CANDIDATO


def test_missing_information_is_review():
    assert decide(with_(hba1c=S.SIN_INFO)) is Outcome.REVISAR


def test_exclusion_wins_over_missing_information():
    assert decide(with_(hba1c=S.SIN_INFO, insulina=S.CUMPLE)) is Outcome.NO_CANDIDATO


@pytest.mark.parametrize("label", load_labels().values(), ids=lambda label: label.note_id)
def test_decision_matches_every_official_label(label):
    assert decide(label.criteria) is label.outcome


@pytest.mark.parametrize("inclusion", ["edad", "diagnostico", "hba1c"])
def test_an_inclusion_that_is_not_confirmed_never_makes_a_candidate(inclusion):
    # no_aplica is not a valid state for an inclusion: without positive evidence, review.
    assert decide(with_(**{inclusion: S.NO_APLICA})) is Outcome.REVISAR


def test_an_inclusion_not_applicable_does_not_hide_a_met_exclusion():
    assert decide(with_(edad=S.NO_APLICA, insulina=S.CUMPLE)) is Outcome.NO_CANDIDATO
