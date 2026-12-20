from factories import RecordingExtractor, make_facts
from rich.console import Console

from est01.cli import main
from est01.menu import normalize_note_id, run_menu


class Script:
    """Scripted answers for the prompts, in order; also records what was asked."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.asked = []

    def ask(self, prompt, choices=None, default=None):
        self.asked.append(prompt)
        answer = self.answers.pop(0)
        return default if answer == "" and default is not None else answer

    def confirm(self, prompt, default=False):
        self.asked.append(prompt)
        answer = self.answers.pop(0)
        return default if answer == "" else answer == "s"


def drive(*answers):
    script = Script(*answers)
    calls = []

    def run(argv):
        calls.append(argv)
        return 0

    code = run_menu(run, Console(record=True, width=100), script.ask, script.confirm)
    return code, calls, script


def test_exit_option_closes_without_running_anything():
    code, calls, _ = drive("5")
    assert code == 0
    assert calls == []


def test_analyze_asks_for_the_number_and_runs_it():
    _, calls, _ = drive("1", "28", "auto", "5")
    assert calls == [["analizar-nota", "--", "NOTA-028"]]


def test_analyze_recorded_source_adds_the_flag():
    _, calls, _ = drive("1", "NOTA-028", "grabadas", "5")
    assert calls == [["analizar-nota", "--grabadas", "--", "NOTA-028"]]


def test_analyze_test_and_hard_notes_pick_their_set():
    _, calls, _ = drive("1", "PRUEBA-01", "auto", "1", "dificil-08", "openai", "5")
    assert calls == [
        ["analizar-nota", "--conjunto", "prueba", "--", "PRUEBA-01"],
        ["analizar-nota", "--conjunto", "dificil", "--openai", "--", "DIFICIL-08"],
    ]


def test_empty_note_number_goes_back_to_the_menu():
    _, calls, _ = drive("1", "", "5")
    assert calls == []


def test_evaluate_runs_only_when_confirmed():
    _, calls, _ = drive("2", "grabadas", "s", "2", "grabadas", "n", "5")
    assert calls == [["evaluar-asistente", "--grabadas"]]


def test_register_response_asks_note_and_action():
    _, calls, _ = drive("3", "10", "visto", "5")
    assert calls == [["registrar-respuesta", "--", "NOTA-010", "visto"]]


def test_record_needs_confirmation_and_warns():
    _, calls, script = drive("4", "n", "4", "s", "5")
    assert calls == [["grabar-respuestas"]]
    assert any("sobrescribe" in prompt for prompt in script.asked)


def test_menu_keeps_going_after_a_failed_command():
    script = Script("1", "28", "auto", "5")
    codes = iter([2])
    code = run_menu(lambda argv: next(codes), Console(record=True), script.ask, script.confirm)
    assert code == 0


def test_menu_lists_every_option_with_a_short_explanation():
    console = Console(record=True, width=100)
    script = Script("5")
    run_menu(lambda argv: 0, console, script.ask, script.confirm)
    text = console.export_text()
    for label in ("Analizar una nota", "Evaluar el asistente", "Registrar", "Grabar", "Salir"):
        assert label in text


def test_interrupt_closes_the_menu_cleanly():
    def interrupted(prompt, choices=None, default=None):
        raise KeyboardInterrupt

    console = Console(record=True)
    assert run_menu(lambda argv: 0, console, interrupted, lambda p, default=False: False) == 0


def test_normalize_note_id():
    assert normalize_note_id("28") == "NOTA-028"
    assert normalize_note_id(" nota-028 ") == "NOTA-028"
    assert normalize_note_id("prueba-01") == "PRUEBA-01"


def test_without_arguments_in_a_terminal_the_menu_opens(monkeypatch):
    opened = []
    monkeypatch.setattr("est01.cli._is_interactive", lambda: True)
    monkeypatch.setattr("est01.cli.run_menu", lambda run: opened.append(run) or 0)
    assert main([]) == 0
    assert len(opened) == 1


def test_without_arguments_and_no_terminal_it_keeps_failing_like_before(monkeypatch):
    monkeypatch.setattr("est01.cli._is_interactive", lambda: False)
    try:
        main([])
    except SystemExit as exit_:
        assert exit_.code == 2
    else:
        raise AssertionError("should require a command")


def test_menu_runs_real_commands_through_main(capsys):
    extractor = RecordingExtractor(make_facts())
    script = Script("1", "3", "auto", "5")
    run_menu(lambda argv: main(argv, extractor), Console(record=True), script.ask, script.confirm)
    assert "NOTA-003 · PAC-303" in capsys.readouterr().out


def feed(monkeypatch, *typed):
    answers = iter(typed)
    monkeypatch.setattr("builtins.input", lambda *_: next(answers))


def test_real_prompt_asks_again_on_empty_menu_choice(monkeypatch):
    from est01.menu import _ask

    feed(monkeypatch, "", "9", "2")
    assert _ask("Elige una opción", ["1", "2", "3"]) == "2"


def test_real_prompt_empty_answer_to_free_text_is_empty(monkeypatch):
    from est01.menu import _ask

    feed(monkeypatch, "")
    assert _ask("Número de nota") == ""


def test_real_prompt_keeps_the_default_when_enter_is_pressed(monkeypatch):
    from est01.menu import _ask

    feed(monkeypatch, "")
    assert _ask("Fuente", ["auto", "grabadas"], "auto") == "auto"


def test_real_confirmation_accepts_spanish_answers(monkeypatch):
    from est01.menu import _confirm

    feed(monkeypatch, "s")
    assert _confirm("¿Seguir?") is True
    feed(monkeypatch, "n")
    assert _confirm("¿Seguir?") is False
    feed(monkeypatch, "")
    assert _confirm("¿Seguir?") is False


def test_a_note_number_that_looks_like_a_flag_does_not_leave_the_menu(capsys):
    script = Script("1", "--help", "auto", "5")
    code = run_menu(
        lambda argv: main(argv, RecordingExtractor(make_facts())),
        Console(record=True),
        script.ask,
        script.confirm,
    )
    assert code == 0
    assert "No existe la nota --HELP" in capsys.readouterr().err


def test_invalid_choice_message_is_in_spanish(monkeypatch, capsys):
    from est01.menu import _ask

    feed(monkeypatch, "9", "2")
    assert _ask("Elige", ["1", "2"]) == "2"
    assert "Elige una de las opciones disponibles" in capsys.readouterr().out
