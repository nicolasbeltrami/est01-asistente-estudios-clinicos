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
