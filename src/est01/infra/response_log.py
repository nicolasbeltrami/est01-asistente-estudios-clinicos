"""Append-only log of the doctor's response to a notice (R7)."""

import json
from datetime import UTC, datetime
from pathlib import Path

from est01.core.domain import require_patient_code

ACTIONS = ("visto", "acepta_evaluar", "descarta")


def append_response(
    path: Path,
    *,
    note_id: str,
    patient_id: str,
    doctor_id: str,
    action: str,
    at: datetime | None = None,
) -> dict[str, str]:
    if action not in ACTIONS:
        raise ValueError(f"Acción inválida: {action}. Opciones: {', '.join(ACTIONS)}.")
    require_patient_code(patient_id)
    entry = {
        "timestamp": (at or datetime.now(UTC)).isoformat(),
        "nota_id": note_id,
        "paciente_id": patient_id,
        "medico_id": doctor_id,
        "accion": action,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as file:
        file.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def read_responses(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as file:
        return [json.loads(line) for line in file if line.strip()]
