import pytest

from est01.core.privacy import find_pii, redact
from est01.infra.data import load_notes

NOTES = load_notes()
CONTACT_NOTES = [note for note in NOTES.values() if "Datos de contacto" in note.text]


def test_package_has_ten_notes_with_contact_data():
    assert len(CONTACT_NOTES) == 10


@pytest.mark.parametrize("note", CONTACT_NOTES, ids=lambda note: note.note_id)
def test_redact_removes_every_personal_datum(note):
    pii = find_pii(note.text)
    assert len(pii) >= 2  # name + phone or email
    redacted = redact(note.text)
    for value in pii:
        assert value not in redacted
    assert "Datos de contacto" not in redacted


def test_redact_keeps_notes_without_personal_data_unchanged():
    for note in NOTES.values():
        if "Datos de contacto" not in note.text:
            assert redact(note.text) == note.text


@pytest.mark.parametrize("rut", ["12.345.678-5", "12345678-K", "9.876.543-k"])
def test_redact_masks_rut(rut):
    assert redact(f"Paciente con RUT {rut} en control.") == "Paciente con RUT [RUT] en control."


def test_redact_masks_phone_and_email_outside_contact_sentence():
    text = "Coordinar al 9 5550 1234 o escribir a ana.perez@correo-ficticio.cl para la cita."
    assert redact(text) == "Coordinar al [TELEFONO] o escribir a [CORREO] para la cita."


def test_redact_removes_contact_sentence_in_the_middle():
    text = (
        "Paciente hombre de 60 años. Datos de contacto: Ana Pérez Soto, "
        "correo ana.perez@correo-ficticio.cl. Sin insulina."
    )
    assert redact(text) == "Paciente hombre de 60 años. Sin insulina."


def test_find_pii_returns_name_and_contact_values():
    text = "Control. Datos de contacto: Nicolás Tapia Campos, teléfono +56 9 5550 3040."
    assert find_pii(text) == ["Nicolás Tapia Campos", "+56 9 5550 3040"]
