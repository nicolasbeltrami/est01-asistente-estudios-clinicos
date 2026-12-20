"""Interactive menu: asks for the inputs and runs the same commands as the flags."""

from collections.abc import Callable
from typing import Protocol

from rich.console import Console
from rich.prompt import Prompt
from rich.text import Text

from est01.infra.response_log import ACTIONS

SOURCES = {"auto": [], "grabadas": ["--grabadas"], "openai": ["--openai"]}
SET_BY_PREFIX = {"PRUEBA": "prueba", "DIFICIL": "dificil"}
OPTIONS = (
    ("1", "Analizar una nota", "Muestra criterios con su cita, resultado y aviso al médico."),
    ("2", "Evaluar el asistente", "Mide contra las notas etiquetadas y escribe results/."),
    ("3", "Registrar respuesta del médico", "Guarda si el médico vio, aceptó o descartó un aviso."),
    (
        "4",
        "Grabar respuestas del modelo",
        "Llama al modelo con las 85 notas y reemplaza recordings/.",
    ),
    ("5", "Salir", ""),
)


class Ask(Protocol):
    def __call__(
        self, prompt: str, choices: list[str] | None = None, default: str | None = None
    ) -> str: ...


class AskYesNo(Protocol):
    def __call__(self, prompt: str, default: bool = False) -> bool: ...


class _SpanishPrompt(Prompt):
    illegal_choice_message = "[prompt.invalid.choice]Elige una de las opciones disponibles"


def _ask(prompt: str, choices: list[str] | None = None, default: str | None = None) -> str:
    if default is not None:
        return _SpanishPrompt.ask(prompt, choices=choices, default=default).strip()
    if choices is not None:  # no default: Enter asks again instead of returning ""
        return _SpanishPrompt.ask(prompt, choices=choices).strip()
    return _SpanishPrompt.ask(
        prompt, default="", show_default=False
    ).strip()  # free text, may be empty


def _confirm(prompt: str, default: bool = False) -> bool:
    return _SpanishPrompt.ask(prompt, choices=["s", "n"], default="s" if default else "n") == "s"


def normalize_note_id(text: str) -> str:
    """`28` -> NOTA-028; anything else is uppercased as typed (PRUEBA-01, DIFICIL-08)."""
    text = text.strip().upper()
    return f"NOTA-{int(text):03d}" if text.isdigit() else text


def _note_args(note_id: str) -> list[str]:
    note_set = SET_BY_PREFIX.get(note_id.split("-")[0])
    return ["--conjunto", note_set] if note_set else []


def _source_flags(ask: Ask) -> list[str]:
    return SOURCES[ask("Fuente de extracción", list(SOURCES), "auto")]


def _analyze(ask: Ask) -> list[str] | None:
    typed = ask("Número de nota (por ejemplo 28, NOTA-028, PRUEBA-01; vacío para volver)")
    if not typed:
        return None
    note_id = normalize_note_id(typed)
    return ["analizar-nota", *_note_args(note_id), *_source_flags(ask), "--", note_id]


def _evaluate(ask: Ask, confirm: AskYesNo) -> list[str] | None:
    flags = _source_flags(ask)
    return ["evaluar-asistente", *flags] if confirm("¿Evaluar las 85 notas ahora?") else None


def _register(ask: Ask) -> list[str] | None:
    typed = ask("Número de nota (vacío para volver)")
    if not typed:
        return None
    return [
        "registrar-respuesta",
        "--",
        normalize_note_id(typed),
        ask("Respuesta del médico", list(ACTIONS)),
    ]


def _record(confirm: AskYesNo) -> list[str] | None:
    warning = "Esto llama al modelo en vivo y sobrescribe recordings/. ¿Continuar?"
    return ["grabar-respuestas"] if confirm(warning) else None


def _show(console: Console) -> None:
    console.print()
    console.print(Text("EST-01 · Asistente de estudios clínicos", style="bold"), soft_wrap=True)
    for key, title, help_text in OPTIONS:
        line = Text(f"  {key}) {title}")
        if help_text:
            line.append(f" — {help_text}", style="dim")
        console.print(line, soft_wrap=True)


def run_menu(
    run: Callable[[list[str]], int],
    console: Console | None = None,
    ask: Ask = _ask,
    confirm: AskYesNo = _confirm,
) -> int:
    """Loop until the user leaves. `run` executes a command as if typed with flags."""
    console = console or Console(highlight=False)
    try:
        while True:
            _show(console)
            choice = ask("Elige una opción", [key for key, _, _ in OPTIONS])
            if choice == "5":
                return 0
            argv = {
                "1": lambda: _analyze(ask),
                "2": lambda: _evaluate(ask, confirm),
                "3": lambda: _register(ask),
                "4": lambda: _record(confirm),
            }[choice]()
            if argv is not None:
                console.print()
                run(argv)
    except (KeyboardInterrupt, EOFError):
        console.print()
        return 0
