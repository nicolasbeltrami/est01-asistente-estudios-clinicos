"""Command line: assess one note, run the evaluation, log the doctor's response."""

import argparse
import os
import sys
from pathlib import Path

from est01.app.pipeline import Assessment, assess, assess_all
from est01.config import DEFAULT_MODEL
from est01.evaluation.metrics import (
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
from est01.extraction.factory import select_extractor
from est01.extraction.openai_extractor import build_extractor
from est01.extraction.recorded import CapturingExtractor
from est01.infra.data import (
    HARD_LABELS,
    HARD_NOTES,
    OFFICIAL_LABELS,
    OFFICIAL_NOTES,
    RECORDINGS,
    RESPONSE_LOG,
    RESULTS_DIR,
    TEST_LABELS,
    TEST_NOTES,
    load_labels,
    load_notes,
)
from est01.infra.env import load_environment
from est01.infra.response_log import ACTIONS, append_response

SOURCE_HELP = (
    "Sin indicar: modelo en vivo si hay OPENAI_API_KEY (en el entorno o en .env), "
    "si no las respuestas grabadas."
)


def _add_provider_flags(command: argparse.ArgumentParser) -> None:
    group = command.add_mutually_exclusive_group()
    group.add_argument(
        "--openai",
        dest="source",
        action="store_const",
        const="openai",
        help="Fuerza el modelo en vivo de OpenAI.",
    )
    group.add_argument(
        "--recorded",
        dest="source",
        action="store_const",
        const="recorded",
        help="Fuerza las respuestas grabadas del modelo (sin clave).",
    )
    command.set_defaults(source="auto")
    command.epilog = SOURCE_HELP


NOTE_SETS = {"oficial": OFFICIAL_NOTES, "prueba": TEST_NOTES, "dificil": HARD_NOTES}


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="est01", description="Asistente EST-01: posibles candidatos a un estudio clínico."
    )
    commands = parser.add_subparsers(dest="command", required=True)
    assess_cmd = commands.add_parser("assess", help="Evalúa una nota y muestra la evidencia.")
    assess_cmd.add_argument("note_id")
    assess_cmd.add_argument("--set", choices=sorted(NOTE_SETS), default="oficial")
    _add_provider_flags(assess_cmd)
    evaluate_cmd = commands.add_parser("evaluate", help="Evalúa todo y escribe los reportes.")
    evaluate_cmd.add_argument("--out", type=Path, default=RESULTS_DIR)
    _add_provider_flags(evaluate_cmd)
    record_cmd = commands.add_parser(
        "record", help="Graba las respuestas reales del modelo para reproducirlas sin clave."
    )
    record_cmd.add_argument("--out", type=Path, default=RECORDINGS)
    log_cmd = commands.add_parser("log", help="Registra la respuesta del médico a un aviso.")
    log_cmd.add_argument("note_id")
    log_cmd.add_argument("action", choices=ACTIONS)
    log_cmd.add_argument("--path", type=Path, default=RESPONSE_LOG)
    return parser


def _print_assessment(assessment: Assessment) -> None:
    print(f"{assessment.note_id} · {assessment.patient_id} · resultado: {assessment.outcome}")
    if assessment.error:
        print(f"Aviso técnico: {assessment.error}")
    for criterion, result in assessment.results.items():
        quote = f'"{result.quote}"' if result.quote else "—"
        print(f"  {criterion:<13} {result.status:<10} {quote}")
    print(f"Diagnóstico (CIE-10): {assessment.diagnosis_code or 'no codificado'}")
    print(f"Aviso al médico: {assessment.notice or '—'}")


def _assess(note_id: str, note_set: str, extractor: Extractor, source: str) -> int:
    notes = load_notes(NOTE_SETS[note_set])
    if note_id not in notes:
        print(f"No existe la nota {note_id} en el conjunto {note_set}.", file=sys.stderr)
        return 2
    _print_assessment(assess(notes[note_id], extractor))
    print(f"Fuente de extracción: {source}")
    return 0


def _evaluate(out_dir: Path, extractor: Extractor, model: str, source: str) -> int:
    official_notes, official_labels = load_notes(OFFICIAL_NOTES), load_labels(OFFICIAL_LABELS)
    test_notes, test_labels = load_notes(TEST_NOTES), load_labels(TEST_LABELS)
    hard_notes, hard_labels = load_notes(HARD_NOTES), load_labels(HARD_LABELS)
    all_notes = {**official_notes, **test_notes, **hard_notes}
    assessments = assess_all(all_notes, extractor)

    metric_sections, error_sections = [], []
    for title, notes, labels in (
        ("Notas etiquetadas oficiales", official_notes, official_labels),
        ("Notas de prueba propias", test_notes, test_labels),
        ("Notas difíciles propias", hard_notes, hard_labels),
    ):
        assistant = {i: Prediction(assessments[i].outcome, assessments[i].statuses) for i in labels}
        baseline = {i: baseline_prediction(notes[i]) for i in labels}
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

    official = metric_sections[0][1]
    print(f"Fuente de extracción: {source}")
    print(f"Candidatos perdidos (oficial): {official.lost_candidates}")
    print(f"Verificaciones: {'OK' if checks.passed else 'FALLAN'}")
    print(f"Reportes en {out_dir}")
    return 0 if checks.passed and official.lost_candidates == 0 else 1


def _record(out: Path, env: dict[str, str]) -> int:
    model = env.get("EST01_MODEL", DEFAULT_MODEL)
    if not env.get("OPENAI_API_KEY"):
        print("Para grabar hace falta OPENAI_API_KEY (llamadas reales al modelo).", file=sys.stderr)
        return 2
    notes = {**load_notes(OFFICIAL_NOTES), **load_notes(TEST_NOTES), **load_notes(HARD_NOTES)}
    capture = CapturingExtractor(build_extractor(env), model)
    assessments = assess_all(notes, capture)
    failed = [a.note_id for a in assessments.values() if a.error]
    if failed:
        print(
            f"No se grabó nada: fallaron {len(failed)} notas ({', '.join(failed[:5])}…).",
            file=sys.stderr,
        )
        return 1
    capture.save(out)
    print(f"Grabadas {capture.count} respuestas de {model} en {out}")
    return 0


def _log(note_id: str, action: str, path: Path) -> int:
    notes = {**load_notes(OFFICIAL_NOTES), **load_notes(TEST_NOTES), **load_notes(HARD_NOTES)}
    if note_id not in notes:
        print(f"No existe la nota {note_id}.", file=sys.stderr)
        return 2
    note = notes[note_id]
    append_response(
        path,
        note_id=note.note_id,
        patient_id=note.patient_id,
        doctor_id=note.doctor_id,
        action=action,
    )
    print(f"Registrado: {note.patient_id} · {action}")
    return 0


def main(argv: list[str] | None = None, extractor: Extractor | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "log":
        return _log(args.note_id, args.action, args.path)
    if args.command == "record":
        return _record(args.out, dict(os.environ))
    env = dict(os.environ)
    if extractor is None:
        extractor, source = select_extractor(args.source, env, RECORDINGS)
    else:
        source = "extractor inyectado (pruebas)"
    if args.command == "assess":
        return _assess(args.note_id, args.set, extractor, source)
    return _evaluate(args.out, extractor, env.get("EST01_MODEL", DEFAULT_MODEL), source)


def run() -> None:
    """Console-script entry point: loads .env, then runs the command."""
    warning = load_environment()
    if warning:
        print(warning, file=sys.stderr)
    sys.exit(main())
