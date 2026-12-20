"""Full evaluation: assess every labeled note, compute metrics and write the reports."""

from dataclasses import dataclass
from pathlib import Path

from est01.app.pipeline import ProgressCallback, assess_all
from est01.evaluation.metrics import (
    Metrics,
    Prediction,
    baseline_prediction,
    compute_metrics,
    cost_per_note_usd,
    disagreements,
    render_errors,
    render_metrics,
    run_checks,
)
from est01.extraction.base import Extractor
from est01.infra.data import LABELED_SETS, load_all_notes, load_labels


@dataclass(frozen=True)
class EvaluationSummary:
    lost_candidates: int  # official set
    checks_passed: bool
    extraction_failures: int
    total_notes: int
    sections: list[tuple[str, Metrics, Metrics]]  # title, assistant, simple rule
    cost_per_note: float | None

    @property
    def complete(self) -> bool:
        return self.extraction_failures == 0


def run_evaluation(
    out_dir: Path,
    extractor: Extractor,
    model: str,
    source: str,
    on_progress: ProgressCallback | None = None,
) -> EvaluationSummary:
    all_notes = load_all_notes()
    assessments = assess_all(all_notes, extractor, on_progress=on_progress)

    metric_sections, error_sections = [], []
    for title, _, labels_path in LABELED_SETS:
        labels = load_labels(labels_path)
        assistant = {i: Prediction(assessments[i].outcome, assessments[i].statuses) for i in labels}
        baseline = {i: baseline_prediction(all_notes[i]) for i in labels}
        metric_sections.append(
            (title, compute_metrics(assistant, labels), compute_metrics(baseline, labels))
        )
        error_sections.append(
            (title, disagreements(assistant, labels), disagreements(baseline, labels))
        )

    checks = run_checks(assessments.values(), all_notes)
    cost = cost_per_note_usd(assessments.values(), model)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "metrics.md").write_text(
        render_metrics(metric_sections, checks, cost, model, source), encoding="utf-8"
    )
    (out_dir / "errors.md").write_text(render_errors(error_sections, checks), encoding="utf-8")
    return EvaluationSummary(
        lost_candidates=metric_sections[0][1].lost_candidates,
        checks_passed=checks.passed,
        extraction_failures=len(checks.extraction_errors),
        total_notes=len(all_notes),
        sections=metric_sections,
        cost_per_note=cost,
    )
