"""Removal of personal data before any processing (R6)."""

import re

CONTACT_SENTENCE = re.compile(r"\s*Datos de contacto:.*?(?:\.(?=\s+[A-ZÁÉÍÓÚÑ])|$)", re.DOTALL)
CONTACT_NAME = re.compile(r"Datos de contacto:\s*([^,]+),")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
RUT = re.compile(r"(?<![\d.])\d{1,2}\.?\d{3}\.?\d{3}-[\dkK](?!\w)")
PHONE = re.compile(r"(?<!\d)(?:\+?56\s?)?9\s?\d{4}\s?\d{4}(?!\d)")

MARKERS = ("[CORREO]", "[RUT]", "[TELEFONO]")


def find_pii(text: str) -> list[str]:
    """Personal values present in a raw note: contact name, emails, RUTs and phones."""
    found = [match.group(1).strip() for match in CONTACT_NAME.finditer(text)]
    for pattern in (EMAIL, RUT, PHONE):
        found.extend(match.group(0) for match in pattern.finditer(text))
    return found


def redact(text: str) -> str:
    """Drop the contact sentence, then mask any remaining email, RUT or phone."""
    text = CONTACT_SENTENCE.sub("", text)
    text = EMAIL.sub("[CORREO]", text)
    text = RUT.sub("[RUT]", text)
    text = PHONE.sub("[TELEFONO]", text)
    return text.strip()
