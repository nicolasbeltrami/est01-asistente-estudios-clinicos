import json

import pytest
from factories import RecordingExtractor, make_facts

from est01.app.pipeline import assess
from est01.cli import main
from est01.config import DEFAULT_MODEL
from est01.core.domain import Criterion, Outcome, Status
from est01.core.privacy import find_pii
from est01.extraction.base import ExtractionError, UnavailableExtractor
from est01.extraction.factory import select_extractor
from est01.extraction.openai_extractor import OpenAIExtractor
from est01.extraction.recorded import CapturingExtractor, ReplayExtractor, payload_key
from est01.infra.data import (
    OFFICIAL_NOTES,
    RECORDINGS,
    RESULTS_DIR,
    load_all_notes,
    load_notes,
)

SENTENCES = ["Paciente hombre de 58 años.", "Sin insulina."]


def test_key_depends_on_model_and_on_text():
    base = payload_key("m1", SENTENCES)
    assert base == payload_key("m1", list(SENTENCES))
    assert base != payload_key("m2", SENTENCES)
    assert base != payload_key("m1", [*SENTENCES, "Otra oración."])


def test_capture_then_replay_returns_same_facts_and_usage(tmp_path):
    path = tmp_path / "grabaciones.jsonl"
    inner = RecordingExtractor(make_facts())
    capture = CapturingExtractor(inner, "m1")
    original = capture.extract(SENTENCES)
    capture.save(path)
    replayed = ReplayExtractor(path, "m1").extract(SENTENCES)
    assert replayed.facts == original.facts
    assert replayed.usage == original.usage


def test_replay_of_an_unrecorded_note_fails_so_the_note_goes_to_review(tmp_path):
    path = tmp_path / "grabaciones.jsonl"
    CapturingExtractor(RecordingExtractor(make_facts()), "m1").save(path)
    with pytest.raises(ExtractionError, match="grabada"):
        ReplayExtractor(path, "m1").extract(SENTENCES)


def test_failed_extractions_are_not_recorded(tmp_path):
    path = tmp_path / "grabaciones.jsonl"
    capture = CapturingExtractor(UnavailableExtractor("sin red"), "m1")
    with pytest.raises(ExtractionError):
        capture.extract(SENTENCES)
    capture.save(path)
    assert path.read_text(encoding="utf-8") == ""


def test_select_extractor_prefers_live_model_when_there_is_a_key(tmp_path):
    recordings = tmp_path / "r.jsonl"
    recordings.write_text("", encoding="utf-8")
    extractor, source = select_extractor("auto", {"OPENAI_API_KEY": "sk-test"}, recordings)
    assert isinstance(extractor, OpenAIExtractor)
    assert "en vivo" in source


def test_select_extractor_uses_recordings_without_a_key_and_says_so(tmp_path):
    recordings = tmp_path / "r.jsonl"
    recordings.write_text("", encoding="utf-8")
    extractor, source = select_extractor("auto", {}, recordings)
    assert isinstance(extractor, ReplayExtractor)
    assert "grabadas" in source
    assert "no es una llamada en vivo" in source


def test_select_extractor_without_key_or_recordings_is_unavailable(tmp_path):
    extractor, _ = select_extractor("auto", {}, tmp_path / "no-existe.jsonl")
    assert isinstance(extractor, UnavailableExtractor)


def test_select_extractor_recorded_without_file_is_unavailable(tmp_path):
    extractor, _ = select_extractor("recorded", {"OPENAI_API_KEY": "sk-test"}, tmp_path / "x")
    assert isinstance(extractor, UnavailableExtractor)


# ---- the committed recordings (real model responses) ----

ALL_NOTES = load_all_notes()


def test_committed_recordings_cover_every_note():
    extractor = ReplayExtractor(RECORDINGS, DEFAULT_MODEL)
    for note in ALL_NOTES.values():
        assert assess(note, extractor).error is None, note.note_id


def test_committed_recordings_contain_no_personal_data():
    text = RECORDINGS.read_text(encoding="utf-8")
    for note in ALL_NOTES.values():
        for value in find_pii(note.text):
            assert value not in text


def test_ca4_missing_hba1c_goes_to_review_with_recorded_responses():
    notes = load_notes(OFFICIAL_NOTES)
    assessment = assess(notes["NOTA-025"], ReplayExtractor(RECORDINGS, DEFAULT_MODEL))
    assert assessment.results[Criterion.HBA1C].status is Status.SIN_INFO
    assert assessment.outcome is Outcome.REVISAR


def test_ca5_insulin_use_excludes_with_literal_quote_with_recorded_responses():
    notes = load_notes(OFFICIAL_NOTES)
    assessment = assess(notes["NOTA-028"], ReplayExtractor(RECORDINGS, DEFAULT_MODEL))
    insulin = assessment.results[Criterion.INSULINA]
    assert insulin.status is Status.CUMPLE
    assert insulin.quote in notes["NOTA-028"].text
    assert assessment.outcome is Outcome.NO_CANDIDATO


def test_evaluation_reproduces_committed_results_from_recordings(tmp_path):
    code = main(["evaluar-asistente", "--salida", str(tmp_path), "--grabadas"])
    assert code == 0
    for name in ("metrics.md", "errors.md"):
        regenerated = (tmp_path / name).read_text(encoding="utf-8")
        committed = (RESULTS_DIR / name).read_text(encoding="utf-8")
        assert regenerated == committed, name


def test_each_recording_line_is_valid_json_with_a_model():
    for line in RECORDINGS.read_text(encoding="utf-8").splitlines():
        entry = json.loads(line)
        assert entry["model"] == DEFAULT_MODEL
        assert set(entry) == {"key", "model", "facts", "usage"}


def test_select_extractor_ignores_an_empty_model_variable(tmp_path):
    recordings = tmp_path / "r.jsonl"
    recordings.write_text("", encoding="utf-8")
    extractor, source = select_extractor("recorded", {"EST01_MODEL": ""}, recordings)
    assert extractor.model == DEFAULT_MODEL
    assert DEFAULT_MODEL in source


def test_select_extractor_rejects_an_unknown_source(tmp_path):
    with pytest.raises(ValueError, match="fuente"):
        select_extractor("grabadas", {}, tmp_path / "r.jsonl")


def test_a_corrupt_recordings_file_is_reported_as_unavailable(tmp_path):
    recordings = tmp_path / "r.jsonl"
    recordings.write_text("{esto no es json\n", encoding="utf-8")
    extractor, _ = select_extractor("recorded", {}, recordings)
    assert isinstance(extractor, UnavailableExtractor)


def test_a_recording_that_no_longer_fits_the_schema_is_an_extraction_error(tmp_path):
    path = tmp_path / "r.jsonl"
    key = payload_key(DEFAULT_MODEL, SENTENCES)
    path.write_text(
        json.dumps({"key": key, "facts": {"age": "roto"}, "usage": None}) + "\n", encoding="utf-8"
    )
    with pytest.raises(ExtractionError):
        ReplayExtractor(path, DEFAULT_MODEL).extract(SENTENCES)


def test_saving_does_not_leave_temporary_files_and_replaces_the_old_file(tmp_path):
    path = tmp_path / "r.jsonl"
    path.write_text("viejo\n", encoding="utf-8")
    capture = CapturingExtractor(RecordingExtractor(make_facts()), DEFAULT_MODEL)
    capture.extract(SENTENCES)
    capture.save(path)
    assert "viejo" not in path.read_text(encoding="utf-8")
    assert [p.name for p in tmp_path.iterdir()] == ["r.jsonl"]


def test_capturing_extractor_is_consistent_under_concurrent_use(tmp_path):
    from concurrent.futures import ThreadPoolExecutor

    capture = CapturingExtractor(RecordingExtractor(make_facts()), DEFAULT_MODEL)
    texts = [[f"Oración {i}."] for i in range(200)]
    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(capture.extract, texts))
        assert capture.count == 200
    capture.save(tmp_path / "r.jsonl")
    assert len((tmp_path / "r.jsonl").read_text(encoding="utf-8").splitlines()) == 200
