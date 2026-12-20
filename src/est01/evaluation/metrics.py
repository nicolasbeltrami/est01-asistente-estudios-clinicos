"""Metrics against labels, automatic checks (CA2, CA3, CA6) and cost (R8)."""

from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from est01.app.pipeline import Assessment
from est01.config import PRICES_PER_MILLION, REFERENCE_DATE
from est01.core.decision import decide
from est01.core.domain import Criterion, CriterionResult, Label, Note, Outcome, Status
from est01.core.notice import MAX_WORDS
from est01.core.privacy import MARKERS, find_pii, redact
from est01.evaluation.baseline import assess_baseline


@dataclass(frozen=True)
class Prediction:
    outcome: Outcome
    statuses: dict[Criterion, Status]


@dataclass(frozen=True)
class Metrics:
    notes: int
    lost_candidates: int
    candidate_recall: float
    criterion_accuracy: dict[Criterion, float]
    overall_criterion_accuracy: float
    confusion: Counter[tuple[Outcome, Outcome]]
    review_rate: float


@dataclass(frozen=True)
class Disagreement:
    note_id: str
    field: str
    expected: str
    predicted: str


@dataclass(frozen=True)
class Checks:
    quote_violations: list[str]
    pii_leaks: list[str]
    notice_violations: list[str]
    extraction_errors: list[str]

    @property
    def passed(self) -> bool:
        return not (self.quote_violations or self.pii_leaks or self.notice_violations)


def baseline_prediction(note: Note) -> Prediction:
    statuses = assess_baseline(redact(note.text))
    return Prediction(decide(statuses), statuses)


def compute_metrics(predictions: Mapping[str, Prediction], labels: Mapping[str, Label]) -> Metrics:
    ids = sorted(labels)
    total = len(ids)
    if total == 0:
        raise ValueError("no hay notas etiquetadas para calcular métricas")
    candidates = [i for i in ids if labels[i].outcome is Outcome.CANDIDATO]
    accuracy = {
        criterion: sum(
            predictions[i].statuses[criterion] is labels[i].criteria[criterion] for i in ids
        )
        / total
        for criterion in Criterion
    }
    return Metrics(
        notes=total,
        lost_candidates=sum(predictions[i].outcome is Outcome.NO_CANDIDATO for i in candidates),
        candidate_recall=(
            sum(predictions[i].outcome is Outcome.CANDIDATO for i in candidates) / len(candidates)
            if candidates
            else 1.0
        ),
        criterion_accuracy=accuracy,
        overall_criterion_accuracy=sum(accuracy.values()) / len(accuracy),
        confusion=Counter((labels[i].outcome, predictions[i].outcome) for i in ids),
        review_rate=sum(predictions[i].outcome is Outcome.REVISAR for i in ids) / total,
    )


def disagreements(
    predictions: Mapping[str, Prediction], labels: Mapping[str, Label]
) -> list[Disagreement]:
    found = []
    for note_id in sorted(labels):
        label, prediction = labels[note_id], predictions[note_id]
        if prediction.outcome is not label.outcome:
            found.append(Disagreement(note_id, "resultado", label.outcome, prediction.outcome))
        for criterion in Criterion:
            expected, predicted = label.criteria[criterion], prediction.statuses[criterion]
            if predicted is not expected:
                found.append(Disagreement(note_id, criterion, expected, predicted))
    return found


def _bad_quote(result: CriterionResult, text: str) -> bool:
    """A quote must be literal and clean; a decided criterion (cumple/no_cumple) must have one."""
    if result.quote is None:
        return result.status in (Status.CUMPLE, Status.NO_CUMPLE)
    return result.quote not in text or any(marker in result.quote for marker in MARKERS)


def run_checks(assessments: Iterable[Assessment], notes: Mapping[str, Note]) -> Checks:
    assessments = list(assessments)
    quote_violations = [
        f"{a.note_id}:{criterion}"
        for a in assessments
        for criterion, result in a.results.items()
        if _bad_quote(result, notes[a.note_id].text)
    ]
    pii_leaks = []
    for a in assessments:
        exposed = "\n".join(
            [a.payload, a.notice or "", a.error or "", *(r.quote or "" for r in a.results.values())]
        )
        if any(value in exposed for value in find_pii(notes[a.note_id].text)):
            pii_leaks.append(a.note_id)
    return Checks(
        quote_violations=quote_violations,
        pii_leaks=pii_leaks,
        notice_violations=[
            a.note_id for a in assessments if a.notice and len(a.notice.split()) > MAX_WORDS
        ],
        extraction_errors=[f"{a.note_id}: {a.error}" for a in assessments if a.error],
    )


def cost_per_note_usd(assessments: Iterable[Assessment], model: str) -> float | None:
    prices = PRICES_PER_MILLION.get(model)
    usages = [a.usage for a in assessments if a.usage]
    if prices is None or not usages:
        return None
    price_in, price_out = prices
    total = sum(u.input_tokens * price_in + u.output_tokens * price_out for u in usages)
    return total / 1_000_000 / len(usages)


def format_percent(value: float) -> str:
    return f"{value * 100:.1f} %".replace(".", ",")


def format_cost(cost: float | None) -> str:
    return "no disponible" if cost is None else f"US$ {cost:.6f}".replace(".", ",")


def _confusion(metrics: Metrics) -> list[str]:
    outcomes = list(Outcome)
    lines = [
        "| Etiqueta \\ Predicción | " + " | ".join(outcomes) + " |",
        "|---|" + "---|" * len(outcomes),
    ]
    for expected in outcomes:
        row = [str(metrics.confusion[(expected, predicted)]) for predicted in outcomes]
        lines.append(f"| {expected} | " + " | ".join(row) + " |")
    return lines


def render_metrics(
    sections: list[tuple[str, Metrics, Metrics]],
    checks: Checks,
    cost: float | None,
    model: str,
    source: str = "",
) -> str:
    lines = [
        "# Resultados de la evaluación",
        "",
        f"Modelo: `{model}` · Referencia: {REFERENCE_DATE.isoformat()}",
    ]
    if source:
        lines.append(f"Fuente de extracción: {source}")
    lines.append("")
    for title, assistant, baseline in sections:
        lines += [
            f"## {title} ({assistant.notes})",
            "",
            "| Métrica | Asistente | Regla simple |",
            "|---|---|---|",
            f"| Candidatos perdidos (debe ser 0) | {assistant.lost_candidates} "
            f"| {baseline.lost_candidates} |",
            f"| Recall de candidatos | {format_percent(assistant.candidate_recall)} "
            f"| {format_percent(baseline.candidate_recall)} |",
            f"| Acierto por criterio (promedio) | {format_percent(assistant.overall_criterion_accuracy)} "
            f"| {format_percent(baseline.overall_criterion_accuracy)} |",
            f"| Tasa de «revisar» | {format_percent(assistant.review_rate)} | {format_percent(baseline.review_rate)} |",
            "",
            "### Acierto por criterio",
            "",
            "| Criterio | Asistente | Regla simple |",
            "|---|---|---|",
            *(
                f"| {c} | {format_percent(assistant.criterion_accuracy[c])} "
                f"| {format_percent(baseline.criterion_accuracy[c])} |"
                for c in Criterion
            ),
            "",
            "### Matriz de confusión: asistente",
            "",
            *_confusion(assistant),
            "",
            "### Matriz de confusión: regla simple",
            "",
            *_confusion(baseline),
            "",
        ]
    cost_text = format_cost(cost)
    lines += [
        "## Verificaciones automáticas",
        "",
        f"- Citas no literales (CA2): {len(checks.quote_violations)}",
        f"- Notas con datos personales expuestos (CA3): {len(checks.pii_leaks)}",
        f"- Avisos de más de {MAX_WORDS} palabras (CA6): {len(checks.notice_violations)}",
        f"- Notas con error de extracción (quedan en «revisar»): {len(checks.extraction_errors)}",
        "",
        "## Costo",
        "",
        f"- Costo promedio por nota: {cost_text}",
        "",
    ]
    return "\n".join(lines)


def render_errors(
    sections: list[tuple[str, list[Disagreement], list[Disagreement]]], checks: Checks
) -> str:
    lines = ["# Desacuerdos con las etiquetas", ""]
    for title, assistant, baseline in sections:
        for system, found in (("Asistente", assistant), ("Regla simple", baseline)):
            lines += [f"## {system} · {title}", ""]
            if not found:
                lines += ["Sin desacuerdos.", ""]
                continue
            lines += ["| Nota | Campo | Esperado | Predicho |", "|---|---|---|---|"]
            lines += [f"| {d.note_id} | {d.field} | {d.expected} | {d.predicted} |" for d in found]
            lines.append("")
    lines += ["## Errores de extracción", ""]
    lines += [f"- {error}" for error in checks.extraction_errors] or ["Ninguno."]
    lines.append("")
    return "\n".join(lines)
