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


@pytest.mark.parametrize(
    "contact",
    [
        "Datos de contacto: Ana M. Pérez, teléfono +56 9 5550 1234.",
        "Datos de contacto: Pedro Soto, Av. Providencia 123, teléfono +56 9 5550 1234.",
        "Datos de contacto: Dra. Ana Pérez, correo ana@correo-ficticio.cl.",
        "datos de contacto: Ana Pérez, teléfono +56 9 5550 1234.",
        "DATOS DE CONTACTO: Ana Pérez teléfono +56 9 5550 1234.",
    ],
)
def test_the_whole_contact_sentence_is_dropped_in_variants(contact):
    redacted = redact(f"Paciente estable. {contact} Control en un mes.")
    assert redacted == "Paciente estable. Control en un mes."


@pytest.mark.parametrize(
    "phone",
    ["+56 9 5550-1234", "+56 9 5550 1234", "9 5550 1234", "+56 2 2345 6789", "+56-2-2345-6789"],
)
def test_phone_formats_are_masked(phone):
    assert redact(f"Llamar al {phone} por resultados.") == "Llamar al [TELEFONO] por resultados."


def test_find_pii_reports_the_contact_name_without_a_comma():
    found = find_pii("Datos de contacto: Ana Pérez teléfono +56 9 5550 1234.")
    assert "Ana Pérez" in found


def test_lab_values_are_not_mistaken_for_phones():
    text = "HbA1c 8,4 %, VFG 72 mL/min, 2 2345 mg, presión 120/80."
    assert redact(text) == text


def test_contact_name_capture_stops_at_the_end_of_its_sentence():
    text = "Paciente estable. Datos de contacto: Ana Pérez. Control en un mes, sin cambios."
    assert find_pii(text) == ["Ana Pérez"]


def test_contact_name_capture_keeps_initials_and_titles():
    found = find_pii("Datos de contacto: Dra. Ana M. Pérez, teléfono +56 9 5550 1234.")
    assert "Dra. Ana M. Pérez" in found
