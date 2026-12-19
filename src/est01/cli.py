"""Command line: assess one note, run the evaluation, log the doctor's response."""

import argparse
import os
import sys
from pathlib import Path

from rich import box
from rich.console import Console
from rich.table import Table
from rich.text import Text

from est01.app.pipeline import Assessment, assess, assess_all
from est01.config import model_name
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
    "Sin indicar --openai ni --grabadas: modelo en vivo si hay OPENAI_API_KEY "
    "(en el entorno o en .env); si no, las respuestas grabadas."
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
        "--grabadas",
        dest="source",
        action="store_const",
        const="recorded",
        help="Fuerza las respuestas grabadas del modelo (no necesita clave).",
    )
    command.set_defaults(source="auto")
    command.epilog = SOURCE_HELP


NOTE_SETS = {"oficial": OFFICIAL_NOTES, "prueba": TEST_NOTES, "dificil": HARD_NOTES}


def _add_help(command: argparse.ArgumentParser) -> None:
    command.add_argument("-h", "--help", action="help", help="Muestra esta ayuda y termina.")


def _subcommand(commands, name: str, help_text: str) -> argparse.ArgumentParser:
    command = commands.add_parser(name, help=help_text, add_help=False)
    _add_help(command)
    return command


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="est01",
        description="Asistente EST-01: posibles candidatos a un estudio clínico.",
        add_help=False,
    )
    _add_help(parser)
    commands = parser.add_subparsers(dest="command", required=True, title="comandos")

    analyze = _subcommand(
        commands,
        "analizar-nota",
        "Analiza una nota: criterios con su cita, resultado y aviso al médico.",
    )
    analyze.add_argument("id_nota", help="Identificador de la nota, por ejemplo NOTA-028.")
    analyze.add_argument(
        "--conjunto",
        choices=sorted(NOTE_SETS),
        default="oficial",
        help="Conjunto de notas donde buscarla (por defecto: oficial).",
    )
    _add_provider_flags(analyze)
    analyze.set_defaults(handler=_run_assess)

    evaluate = _subcommand(
        commands,
        "evaluar-asistente",
        "Mide el asistente contra las notas etiquetadas y escribe los reportes.",
    )
    evaluate.add_argument("--salida", type=Path, default=RESULTS_DIR, help="Carpeta de reportes.")
    _add_provider_flags(evaluate)
    evaluate.set_defaults(handler=_run_evaluate)

    record = _subcommand(
        commands,
        "grabar-respuestas",
        "Graba las respuestas reales del modelo para reproducirlas sin clave.",
    )
    record.add_argument("--salida", type=Path, default=RECORDINGS, help="Archivo de grabación.")
    record.set_defaults(handler=_run_record)

    register = _subcommand(
        commands, "registrar-respuesta", "Registra qué hizo el médico con un aviso."
    )
    register.add_argument("id_nota", help="Identificador de la nota, por ejemplo NOTA-010.")
    register.add_argument("accion", choices=ACTIONS, help="Respuesta del médico.")
    register.add_argument(
        "--archivo", type=Path, default=RESPONSE_LOG, help="Archivo donde se registra."
    )
    register.set_defaults(handler=_run_log)
    return parser


STATUS_STYLES = {"cumple": "green", "no_cumple": "red", "sin_info": "yellow"}


def _results_table(assessment: Assessment) -> Table:
    table = Table(box=box.HEAVY_HEAD, show_lines=False)
    table.add_column("Criterio", no_wrap=True)
    table.add_column("Estado", no_wrap=True)
    table.add_column("Evidencia en la nota", overflow="fold")
    for criterion, result in assessment.results.items():
        status = str(result.status)
        quote = f'"{result.quote}"' if result.quote else "—"
        table.add_row(
            Text(str(criterion)),
            Text(status, style=STATUS_STYLES.get(status, "")),
            Text(quote),
        )
    return table


def _print_assessment(assessment: Assessment) -> None:
    console = Console(highlight=False)
    console.print(
        Text(f"{assessment.note_id} · {assessment.patient_id} · resultado: {assessment.outcome}")
    )
    if assessment.error:
        console.print(Text(f"Aviso técnico: {assessment.error}"))
    console.print(_results_table(assessment))
    console.print(Text(f"Diagnóstico (CIE-10): {assessment.diagnosis_code or 'no codificado'}"))
    console.print(Text(f"Aviso al médico: {assessment.notice or '—'}"))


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
    failed_notes = len(checks.extraction_errors)
    print(f"Errores de extracción: {failed_notes} de {len(all_notes)}")
    if failed_notes:
        print("Evaluación incompleta: esas notas quedaron en «revisar»; ver errors.md.")
    print(f"Reportes en {out_dir}")
    ok = checks.passed and official.lost_candidates == 0 and failed_notes == 0
    return 0 if ok else 1


def _record(out: Path, env: dict[str, str]) -> int:
    model = model_name(env)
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


def _pick_extractor(args: argparse.Namespace, injected: Extractor | None) -> tuple[Extractor, str]:
    if injected is not None:
        return injected, "extractor inyectado (pruebas)"
    return select_extractor(args.source, dict(os.environ), RECORDINGS)


def _run_assess(args: argparse.Namespace, injected: Extractor | None) -> int:
    extractor, source = _pick_extractor(args, injected)
    return _assess(args.id_nota, args.conjunto, extractor, source)


def _run_evaluate(args: argparse.Namespace, injected: Extractor | None) -> int:
    extractor, source = _pick_extractor(args, injected)
    model = model_name(os.environ)
    return _evaluate(args.salida, extractor, model, source)


def _run_record(args: argparse.Namespace, injected: Extractor | None) -> int:
    return _record(args.salida, dict(os.environ))


def _run_log(args: argparse.Namespace, injected: Extractor | None) -> int:
    return _log(args.id_nota, args.accion, args.archivo)


def main(argv: list[str] | None = None, extractor: Extractor | None = None) -> int:
    args = _parser().parse_args(argv)
    return args.handler(args, extractor)


def run() -> None:
    """Console-script entry point: loads .env, then runs the command."""
    warning = load_environment()
    if warning:
        print(warning, file=sys.stderr)
    sys.exit(main())
