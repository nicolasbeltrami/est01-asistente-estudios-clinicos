from datetime import UTC, datetime

import pytest

from est01.infra.response_log import append_response, read_responses


def test_append_only_keeps_previous_entries(tmp_path):
    path = tmp_path / "respuestas.jsonl"
    at = datetime(2026, 12, 17, 10, 0, tzinfo=UTC)
    first = append_response(
        path, note_id="NOTA-010", patient_id="PAC-310", doctor_id="MED-05", action="visto", at=at
    )
    append_response(
        path,
        note_id="NOTA-010",
        patient_id="PAC-310",
        doctor_id="MED-05",
        action="acepta_evaluar",
        at=at,
    )
    entries = read_responses(path)
    assert entries[0] == first
    assert [entry["accion"] for entry in entries] == ["visto", "acepta_evaluar"]
    assert first == {
        "timestamp": "2026-12-17T10:00:00+00:00",
        "nota_id": "NOTA-010",
        "paciente_id": "PAC-310",
        "medico_id": "MED-05",
        "accion": "visto",
    }


def test_rejects_unknown_action(tmp_path):
    with pytest.raises(ValueError):
        append_response(
            tmp_path / "r.jsonl",
            note_id="NOTA-010",
            patient_id="PAC-310",
            doctor_id="MED-05",
            action="borrar",
        )


def test_missing_log_reads_as_empty(tmp_path):
    assert read_responses(tmp_path / "no-existe.jsonl") == []


@pytest.mark.parametrize("patient_id", ["Fernanda Vergara", "PAC-31", "pac-310", "PAC-3100", ""])
def test_log_only_accepts_the_anonymous_patient_code(tmp_path, patient_id):
    path = tmp_path / "respuestas.jsonl"
    with pytest.raises(ValueError, match="PAC-###"):
        append_response(
            path, note_id="NOTA-010", patient_id=patient_id, doctor_id="MED-05", action="visto"
        )
    assert not path.exists()
