from collections import Counter

from est01.core.domain import Criterion, Outcome, Status
from est01.infra.data import load_labels, load_notes


def test_load_notes_reads_all_official_notes():
    notes = load_notes()
    assert len(notes) == 60
    note = notes["NOTA-028"]
    assert note.patient_id == "PAC-328"
    assert note.sex_code == 2
    assert note.doctor_id == "MED-02"
    assert "insulina glargina" in note.text


def test_load_labels_parses_outcome_and_criteria():
    labels = load_labels()
    assert len(labels) == 30
    label = labels["NOTA-028"]
    assert label.outcome is Outcome.NO_CANDIDATO
    assert label.criteria[Criterion.INSULINA] is Status.CUMPLE
    assert label.criteria[Criterion.EMBARAZO] is Status.NO_CUMPLE
    assert Counter(item.outcome for item in labels.values()) == {
        Outcome.CANDIDATO: 10,
        Outcome.NO_CANDIDATO: 14,
        Outcome.REVISAR: 6,
    }
