import json

from factories import RecordingExtractor, make_facts

from est01.app.recording import record_responses
from est01.extraction.base import UnavailableExtractor
from est01.infra.data import OFFICIAL_NOTES, load_notes


def test_record_responses_saves_one_entry_per_note(tmp_path):
    notes = dict(list(load_notes(OFFICIAL_NOTES).items())[:3])
    out = tmp_path / "grabaciones.jsonl"
    result = record_responses(notes, RecordingExtractor(make_facts()), "m1", out)
    assert result.failed == []
    assert result.count == len(out.read_text(encoding="utf-8").splitlines())
    assert all(json.loads(line)["model"] == "m1" for line in out.read_text().splitlines())


def test_record_responses_saves_nothing_when_any_note_fails(tmp_path):
    notes = dict(list(load_notes(OFFICIAL_NOTES).items())[:3])
    out = tmp_path / "grabaciones.jsonl"
    result = record_responses(notes, UnavailableExtractor("sin clave"), "m1", out)
    assert len(result.failed) == 3
    assert not out.exists()


def test_record_responses_reports_progress(tmp_path):
    notes = load_notes(OFFICIAL_NOTES)
    seen = []
    record_responses(
        notes,
        RecordingExtractor(make_facts()),
        "m",
        tmp_path / "r.jsonl",
        on_progress=lambda *a: seen.append(a),
    )
    assert len(seen) == len(notes)
