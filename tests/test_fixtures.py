import pytest

from est01.core.decision import decide
from est01.core.privacy import find_pii, redact
from est01.infra.data import (
    HARD_LABELS,
    HARD_NOTES,
    TEST_LABELS,
    TEST_NOTES,
    load_labels,
    load_notes,
)

NOTES = load_notes(TEST_NOTES)
LABELS = load_labels(TEST_LABELS)


def test_every_test_note_has_a_label():
    assert len(NOTES) == 12
    assert set(NOTES) == set(LABELS)


@pytest.mark.parametrize("label", LABELS.values(), ids=lambda label: label.note_id)
def test_test_labels_are_internally_consistent(label):
    assert decide(label.criteria) is label.outcome


def test_personal_data_outside_contact_sentence_is_redacted():
    note = NOTES["PRUEBA-11"]
    pii = find_pii(note.text)
    assert len(pii) == 3
    for value in pii:
        assert value not in redact(note.text)


HARD_NOTE_SET = load_notes(HARD_NOTES)
HARD_LABEL_SET = load_labels(HARD_LABELS)


def test_every_hard_note_has_a_label():
    assert len(HARD_NOTE_SET) == 13
    assert set(HARD_NOTE_SET) == set(HARD_LABEL_SET)


@pytest.mark.parametrize("label", HARD_LABEL_SET.values(), ids=lambda label: label.note_id)
def test_hard_labels_are_internally_consistent(label):
    assert decide(label.criteria) is label.outcome
