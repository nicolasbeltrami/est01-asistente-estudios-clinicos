"""Short notice for the treating doctor (R7, CA6). Built from a template, never by the model."""

import re
from collections.abc import Mapping

from est01.core.domain import INCLUSIONS, Criterion, Outcome, Status

MAX_WORDS = 60
PATIENT_ID = re.compile(r"PAC-\d{3}")
LABELS = {
    Criterion.EDAD: "edad",
    Criterion.DIAGNOSTICO: "diagnóstico",
    Criterion.HBA1C: "HbA1c",
    Criterion.EMBARAZO: "embarazo",
    Criterion.RENAL: "función renal",
    Criterion.INSULINA: "insulina",
    Criterion.OTRO_ESTUDIO: "otro estudio",
}
CLOSING = (
    "Revise la evidencia antes de conversar con el paciente. Este aviso no contacta al paciente."
)


def _join(names: list[str]) -> str:
    return ", ".join(names) if names else "ninguno"


def build_notice(
    patient_id: str, outcome: Outcome, statuses: Mapping[Criterion, Status]
) -> str | None:
    if not PATIENT_ID.fullmatch(patient_id):
        raise ValueError("El aviso solo puede identificar al paciente con su código PAC-###.")
    if outcome is Outcome.NO_CANDIDATO:
        return None
    met = _join([LABELS[c] for c in INCLUSIONS if statuses[c] is Status.CUMPLE])
    if outcome is Outcome.CANDIDATO:
        text = (
            f"EST-01 · {patient_id} podría ser candidato. Cumple: {met}. "
            f"Sin exclusiones detectadas. {CLOSING}"
        )
    else:
        missing = _join([LABELS[c] for c in Criterion if statuses[c] is Status.SIN_INFO])
        text = (
            f"EST-01 · {patient_id} requiere revisión. Cumple: {met}. "
            f"Falta información: {missing}. {CLOSING}"
        )
    if len(text.split()) > MAX_WORDS:
        raise ValueError(f"El aviso supera {MAX_WORDS} palabras.")
    return text
