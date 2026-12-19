from dataclasses import replace

import pytest
from factories import RecordingExtractor, make_facts

from est01.app.pipeline import assess
from est01.core.domain import Criterion, CriterionResult, Outcome, Status
from est01.evaluation.metrics import (
    Prediction,
    compute_metrics,
    cost_per_note_usd,
    disagreements,
    render_metrics,
    run_checks,
)
from est01.infra.data import load_labels, load_notes

LABELS = load_labels()
NOTES = load_notes()


def perfect_predictions():
    return {i: Prediction(label.outcome, dict(label.criteria)) for i, label in LABELS.items()}


def test_perfect_predictions():
    metrics = compute_metrics(perfect_predictions(), LABELS)
    assert metrics.notes == 30
    assert metrics.lost_candidates == 0
    assert metrics.candidate_recall == 1.0
    assert metrics.overall_criterion_accuracy == 1.0
    assert metrics.review_rate == pytest.approx(6 / 30)
    assert metrics.confusion[(Outcome.CANDIDATO, Outcome.CANDIDATO)] == 10
    assert disagreements(perfect_predictions(), LABELS) == []


def test_everything_no_candidate_loses_all_candidates():
    predictions = {
        i: Prediction(Outcome.NO_CANDIDATO, dict(label.criteria)) for i, label in LABELS.items()
    }
    metrics = compute_metrics(predictions, LABELS)
    assert metrics.lost_candidates == 10
    assert metrics.candidate_recall == 0.0


def test_disagreement_reports_field_expected_and_predicted():
    predictions = perfect_predictions()
    statuses = {**predictions["NOTA-028"].statuses, Criterion.INSULINA: Status.NO_CUMPLE}
    predictions["NOTA-028"] = Prediction(Outcome.CANDIDATO, statuses)
    found = [
        (d.note_id, d.field, d.expected, d.predicted) for d in disagreements(predictions, LABELS)
    ]
    assert ("NOTA-028", "resultado", "no_candidato", "candidato") in found
    assert ("NOTA-028", "insulina", "cumple", "no_cumple") in found


def test_checks_detect_altered_quote_and_leaked_personal_data():
    assessment = assess(NOTES["NOTA-009"], RecordingExtractor(make_facts()))
    results = {
        **assessment.results,
        Criterion.EDAD: CriterionResult(Criterion.EDAD, Status.CUMPLE, "texto inventado"),
    }
    broken = replace(assessment, results=results, notice="Llamar a Fernanda Vergara Pizarro")
    checks = run_checks([broken], NOTES)
    assert checks.quote_violations == ["NOTA-009:edad"]
    assert checks.pii_leaks == ["NOTA-009"]
    assert not checks.passed


def test_checks_pass_for_clean_assessment():
    assessment = assess(NOTES["NOTA-009"], RecordingExtractor(make_facts()))
    assert run_checks([assessment], NOTES).passed


def test_cost_per_note_uses_model_prices():
    assessment = assess(NOTES["NOTA-003"], RecordingExtractor(make_facts()))  # 100 in / 20 out
    expected = (100 * 0.10 + 20 * 0.50) / 1_000_000
    assert cost_per_note_usd([assessment, assessment], "gpt-6-luna") == pytest.approx(expected)
    assert cost_per_note_usd([assessment], "modelo-desconocido") is None


def test_render_metrics_shows_key_rows():
    metrics = compute_metrics(perfect_predictions(), LABELS)
    checks = run_checks([], NOTES)
    report = render_metrics([("Notas etiquetadas oficiales", metrics, metrics)], checks, None, "m")
    assert "Candidatos perdidos" in report
    assert "Recall de candidatos" in report
    assert "100,0 %" in report


def _with_result(assessment, criterion, status, quote):
    results = {**assessment.results, criterion: CriterionResult(criterion, status, quote)}
    return replace(assessment, results=results)


def test_checks_detect_a_decided_criterion_without_quote():
    assessment = assess(NOTES["NOTA-009"], RecordingExtractor(make_facts()))
    broken = _with_result(assessment, Criterion.EDAD, Status.CUMPLE, None)
    assert run_checks([broken], NOTES).quote_violations == ["NOTA-009:edad"]


def test_checks_detect_a_redaction_marker_inside_a_quote():
    assessment = assess(NOTES["NOTA-009"], RecordingExtractor(make_facts()))
    quote = "Paciente de 58 años [RUT]."
    notes = {"NOTA-009": replace(NOTES["NOTA-009"], text=f"{quote} Resto de la nota.")}
    broken = _with_result(assessment, Criterion.EDAD, Status.CUMPLE, quote)
    assert "NOTA-009:edad" in run_checks([broken], notes).quote_violations


def test_checks_detect_personal_data_inside_the_error_message():
    assessment = assess(NOTES["NOTA-009"], RecordingExtractor(make_facts()))
    leaked = replace(assessment, error="falló con Fernanda Vergara Pizarro")
    assert run_checks([leaked], NOTES).pii_leaks == ["NOTA-009"]


def test_metrics_need_at_least_one_labeled_note():
    with pytest.raises(ValueError, match="etiquet"):
        compute_metrics({}, {})


def test_the_report_header_uses_the_reference_date_from_config():
    from est01.config import REFERENCE_DATE

    assert REFERENCE_DATE.isoformat() == "2026-12-16"
    metrics = compute_metrics(perfect_predictions(), LABELS)
    text = render_metrics(
        [("Oficiales", metrics, metrics)],
        run_checks([], NOTES),
        None,
        "m",
        "fuente",
    )
    assert REFERENCE_DATE.isoformat() in text
