import pytest

from est01.data import TEST_LABELS, TEST_NOTES, load_labels, load_notes
from est01.decision import decide
from est01.privacy import find_pii, redact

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
