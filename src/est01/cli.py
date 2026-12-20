"""Command line: assess one note, run the evaluation, log the doctor's response."""

import argparse
import os
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from rich import box
from rich.console import Console
from rich.progress import (
    BarColumn,
    MofNCompleteColumn,
    Progress,
    SpinnerColumn,
    TextColumn,
    TimeElapsedColumn,
)
from rich.table import Table
from rich.text import Text

from est01.app.pipeline import Assessment, ProgressCallback, assess
from est01.app.recording import record_responses
from est01.config import model_name
from est01.core.domain import INCLUSIONS, Criterion, Status
from est01.core.icd10 import describe
from est01.evaluation.metrics import Metrics, format_cost, format_percent
from est01.evaluation.runner import EvaluationSummary, run_evaluation
from est01.extraction.base import Extractor
from est01.extraction.factory import select_extractor
from est01.infra.data import (
    HARD_NOTES,
    OFFICIAL_NOTES,
    RECORDINGS,
    RESPONSE_LOG,
    RESULTS_DIR,
    TEST_NOTES,
    load_all_notes,
    load_notes,
)
from est01.infra.env import load_environment
from est01.infra.response_log import ACTIONS, append_response
from est01.menu import run_menu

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


def _subcommand(
    commands: "argparse._SubParsersAction[argparse.ArgumentParser]", name: str, help_text: str
) -> argparse.ArgumentParser:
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


def status_style(criterion: Criterion, status: Status) -> str:
    """Color by effect on the patient: an exclusion that applies is red, not green."""
    if status is Status.SIN_INFO:
        return "yellow"
    if status is Status.NO_APLICA:
        return "dim"
    favorable = (status is Status.CUMPLE) == (criterion in INCLUSIONS)
    return "green" if favorable else "red"


def _results_table(assessment: Assessment) -> Table:
    table = Table(box=box.HEAVY_HEAD, show_lines=False)
    table.add_column("Criterio", no_wrap=True)
    table.add_column("Estado", no_wrap=True)
    table.add_column("Evidencia en la nota", overflow="fold")
    for criterion, result in assessment.results.items():
        quote = f'"{result.quote}"' if result.quote else "—"
        table.add_row(
            Text(str(criterion)),
            Text(str(result.status), style=status_style(criterion, result.status)),
            Text(quote),
        )
    return table


def _print_assessment(assessment: Assessment, console: Console) -> None:
    def line(text: str) -> None:
        console.print(Text(text), soft_wrap=True)  # plain lines are never cut at the terminal width

    line(f"{assessment.note_id} · {assessment.patient_id} · resultado: {assessment.outcome}")
    if assessment.error:
        line(f"Aviso técnico: {assessment.error}")
    console.print(_results_table(assessment))
    code = describe(assessment.diagnosis_code) if assessment.diagnosis_code else "no codificado"
    line(f"Diagnóstico (CIE-10): {code}")
    line(f"Aviso al médico: {assessment.notice or '—'}")


def _assess(note_id: str, note_set: str, extractor: Extractor, source: str) -> int:
    notes = load_notes(NOTE_SETS[note_set])
    if note_id not in notes:
        print(f"No existe la nota {note_id} en el conjunto {note_set}.", file=sys.stderr)
        return 2
    console = Console(highlight=False)
    _print_assessment(assess(notes[note_id], extractor), console)
    console.print(Text(f"Fuente de extracción: {source}"), soft_wrap=True)
    return 0


@contextmanager
def progress_bar(label: str) -> Iterator[ProgressCallback]:
    """Spinner with a done/total counter while notes are processed (hidden without a terminal)."""
    columns = (
        SpinnerColumn(),
        TextColumn("{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        TimeElapsedColumn(),
    )
    console = Console()
    with Progress(
        *columns, console=console, transient=True, disable=not console.is_terminal
    ) as progress:
        task = progress.add_task(label, total=None)

        def on_progress(done: int, total: int) -> None:
            progress.update(task, completed=done, total=total)

        yield on_progress


def lost_candidates_style(lost: int) -> str:
    return "green" if lost == 0 else "red"


def _metrics_table(title: str, assistant: Metrics, baseline: Metrics) -> Table:
    table = Table(title=f"{title} ({assistant.notes})", box=box.HEAVY_HEAD, title_justify="left")
    table.add_column("Métrica", no_wrap=True)
    table.add_column("Asistente", justify="right")
    table.add_column("Regla simple", justify="right")
    lost = Text(
        str(assistant.lost_candidates), style=lost_candidates_style(assistant.lost_candidates)
    )
    table.add_row("Candidatos perdidos (debe ser 0)", lost, Text(str(baseline.lost_candidates)))
    rows = (
        ("Recall de candidatos", "candidate_recall"),
        ("Acierto por criterio (promedio)", "overall_criterion_accuracy"),
        ("Tasa de «revisar»", "review_rate"),
    )
    for label, field in rows:
        table.add_row(
            label,
            format_percent(getattr(assistant, field)),
            format_percent(getattr(baseline, field)),
        )
    return table


def _print_metrics(summary: EvaluationSummary, console: Console) -> None:
    for title, assistant, baseline in summary.sections:
        console.print(_metrics_table(title, assistant, baseline))
    cost = f"Costo promedio por nota: {format_cost(summary.cost_per_note)}"
    console.print(Text(cost), soft_wrap=True)


def _evaluate(out_dir: Path, extractor: Extractor, model: str, source: str) -> int:
    with progress_bar("Evaluando notas") as on_progress:
        summary = run_evaluation(out_dir, extractor, model, source, on_progress)
    _print_metrics(summary, Console(highlight=False))
    print(f"Fuente de extracción: {source}")
    print(f"Candidatos perdidos (oficial): {summary.lost_candidates}")
    print(f"Verificaciones: {'OK' if summary.checks_passed else 'FALLAN'}")
    print(f"Errores de extracción: {summary.extraction_failures} de {summary.total_notes}")
    if not summary.complete:
        print("Evaluación incompleta: esas notas quedaron en «revisar»; ver errors.md.")
    print(f"Reportes en {out_dir}")
    ok = summary.checks_passed and summary.lost_candidates == 0 and summary.complete
    return 0 if ok else 1


def failure_message(failed: list[str], shown: int = 5) -> str:
    names = ", ".join(failed[:shown]) + ("…" if len(failed) > shown else "")
    noun = "nota" if len(failed) == 1 else "notas"
    return f"fallaron {len(failed)} {noun} ({names})"


def _record(out: Path, env: dict[str, str]) -> int:
    model = model_name(env)
    if not env.get("OPENAI_API_KEY"):
        print("Para grabar hace falta OPENAI_API_KEY (llamadas reales al modelo).", file=sys.stderr)
        return 2
    live, _ = select_extractor("openai", env, RECORDINGS)
    with progress_bar("Grabando respuestas del modelo") as on_progress:
        result = record_responses(load_all_notes(), live, model, out, on_progress)
    if result.failed:
        print(f"No se grabó nada: {failure_message(result.failed)}.", file=sys.stderr)
        return 1
    print(f"Grabadas {result.count} respuestas de {model} en {out}")
    return 0


def _log(note_id: str, action: str, path: Path) -> int:
    notes = load_all_notes()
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


def _is_interactive() -> bool:
    return sys.stdin.isatty() and sys.stdout.isatty()


def _describe(error: Exception) -> str:
    if isinstance(error, KeyError):
        return f"falta el campo {error} en un archivo de datos"
    if isinstance(error, OSError) and error.filename:
        return f"{error.strerror or type(error).__name__}: {error.filename}"
    return str(error) or type(error).__name__


def main(argv: list[str] | None = None, extractor: Extractor | None = None) -> int:
    if argv is None:
        argv = sys.argv[1:]
    if not argv and _is_interactive():
        return run_menu(lambda typed: main(typed, extractor))
    args = _parser().parse_args(argv)
    try:
        exit_code: int = args.handler(args, extractor)
    except (OSError, ValueError, KeyError) as error:  # unreadable or malformed files, bad paths
        print(f"Error: {_describe(error)}", file=sys.stderr)
        return 2
    return exit_code


def run() -> None:
    """Console-script entry point: loads .env, then runs the command."""
    try:
        warning = load_environment()
    except OSError as error:
        warning = f"Aviso: no se pudo leer .env ({_describe(error)}); se usa solo el entorno."
    if warning:
        print(warning, file=sys.stderr)
    sys.exit(main())
