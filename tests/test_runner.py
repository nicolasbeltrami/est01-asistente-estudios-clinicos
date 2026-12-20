from factories import RecordingExtractor, make_facts

from est01.evaluation.runner import run_evaluation
from est01.extraction.base import UnavailableExtractor


def test_run_evaluation_writes_reports_and_summarizes(tmp_path):
    summary = run_evaluation(tmp_path, RecordingExtractor(make_facts()), "m1", "prueba")
    assert summary.total_notes == 85
    assert summary.extraction_failures == 0
    assert (tmp_path / "metrics.md").exists() and (tmp_path / "errors.md").exists()


def test_run_evaluation_counts_extraction_failures(tmp_path):
    summary = run_evaluation(tmp_path, UnavailableExtractor("x"), "m1", "prueba")
    assert summary.extraction_failures == 85
    assert not summary.complete


def test_run_evaluation_reports_progress(tmp_path):
    seen = []
    summary = run_evaluation(
        tmp_path,
        RecordingExtractor(make_facts()),
        "gpt-6-luna",
        "x",
        on_progress=lambda *a: seen.append(a),
    )
    assert len(seen) == summary.total_notes
    assert max(seen) == (summary.total_notes, summary.total_notes)


def test_run_evaluation_returns_the_numbers_it_reports(tmp_path):
    summary = run_evaluation(tmp_path, RecordingExtractor(make_facts()), "gpt-6-luna", "x")
    titles = [title for title, _, _ in summary.sections]
    assert titles == [
        "Notas etiquetadas oficiales",
        "Notas de prueba propias",
        "Notas difíciles propias",
    ]
    official, assistant, baseline = summary.sections[0]
    assert assistant.notes == baseline.notes == 30
    assert summary.lost_candidates == assistant.lost_candidates
    assert summary.cost_per_note is None or summary.cost_per_note >= 0
