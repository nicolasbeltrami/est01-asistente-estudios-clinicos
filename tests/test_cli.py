import pytest
from factories import RecordingExtractor, make_facts

from est01.cli import failure_message, main, progress_bar, status_style
from est01.core.domain import Criterion, Status
from est01.extraction.base import UnavailableExtractor
from est01.infra.response_log import read_responses


def test_assess_without_key_sends_note_to_review(capsys, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert main(["analizar-nota", "NOTA-028", "--openai"]) == 0
    output = capsys.readouterr().out
    assert "NOTA-028 · PAC-328 · resultado: revisar" in output
    assert "OPENAI_API_KEY no configurada" in output


def test_assess_prints_quotes_and_notice(capsys):
    assert main(["analizar-nota", "NOTA-003"], extractor=RecordingExtractor(make_facts())) == 0
    output = capsys.readouterr().out
    assert "resultado: candidato" in output
    assert "Aviso al médico: EST-01 · PAC-303 podría ser candidato." in output


def test_assess_test_note(capsys):
    extractor = RecordingExtractor(make_facts())
    assert main(["analizar-nota", "PRUEBA-01", "--conjunto", "prueba"], extractor=extractor) == 0
    assert "PRUEBA-01 · PAC-901" in capsys.readouterr().out


def test_assess_hard_note(capsys):
    extractor = RecordingExtractor(make_facts())
    assert main(["analizar-nota", "DIFICIL-08", "--conjunto", "dificil"], extractor=extractor) == 0
    assert "DIFICIL-08 · PAC-808" in capsys.readouterr().out


def test_assess_unknown_note_fails(capsys):
    assert main(["analizar-nota", "NOTA-999"], extractor=UnavailableExtractor("x")) == 2
    assert "NOTA-999" in capsys.readouterr().err


def test_log_appends_doctor_response(tmp_path):
    path = tmp_path / "respuestas.jsonl"
    assert main(["registrar-respuesta", "NOTA-010", "visto", "--archivo", str(path)]) == 0
    [entry] = read_responses(path)
    assert entry["paciente_id"] == "PAC-310"
    assert entry["medico_id"] == "MED-05"
    assert entry["accion"] == "visto"


def test_evaluate_writes_reports(tmp_path):
    code = main(
        ["evaluar-asistente", "--salida", str(tmp_path)],
        extractor=UnavailableExtractor("sin clave"),
    )
    # Every note goes to review, so nothing is lost, but the evaluation is incomplete: fail.
    assert code == 1
    assert "Candidatos perdidos" in (tmp_path / "metrics.md").read_text(encoding="utf-8")
    assert "Errores de extracción" in (tmp_path / "errors.md").read_text(encoding="utf-8")


def test_assess_without_key_uses_recorded_responses_and_says_so(capsys, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert main(["analizar-nota", "NOTA-028"]) == 0
    output = capsys.readouterr().out
    assert "resultado: no_candidato" in output
    assert "respuestas grabadas" in output
    assert "no es una llamada en vivo" in output


def test_record_requires_an_api_key(capsys, monkeypatch, tmp_path):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    assert main(["grabar-respuestas", "--salida", str(tmp_path / "r.jsonl")]) == 2
    assert "OPENAI_API_KEY" in capsys.readouterr().err


def test_assess_prints_the_icd10_code(capsys):
    assert main(["analizar-nota", "NOTA-003"], extractor=RecordingExtractor(make_facts())) == 0
    assert "Diagnóstico (CIE-10): E11 (diabetes mellitus tipo 2)" in capsys.readouterr().out


def test_assess_prints_not_coded_when_there_is_no_type_2_diagnosis(capsys):
    assert main(["analizar-nota", "NOTA-003"], extractor=UnavailableExtractor("x")) == 0
    assert "Diagnóstico (CIE-10): no codificado" in capsys.readouterr().out


def test_provider_flags_are_mutually_exclusive(capsys):
    with pytest.raises(SystemExit) as error:
        main(["analizar-nota", "NOTA-028", "--openai", "--grabadas"])
    assert error.value.code == 2
    assert "not allowed with" in capsys.readouterr().err


def test_recorded_flag_ignores_an_available_key(capsys, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    assert main(["analizar-nota", "NOTA-028", "--grabadas"]) == 0
    assert "respuestas grabadas" in capsys.readouterr().out


@pytest.mark.parametrize("name", ["assess", "evaluate", "log", "record"])
def test_old_english_command_names_are_gone(name, capsys):
    with pytest.raises(SystemExit) as error:
        main([name])
    assert error.value.code == 2
    assert "invalid choice" in capsys.readouterr().err


def test_help_lists_the_spanish_commands(capsys):
    with pytest.raises(SystemExit):
        main(["--help"])
    output = capsys.readouterr().out
    for name in ("analizar-nota", "evaluar-asistente", "registrar-respuesta", "grabar-respuestas"):
        assert name in output


def test_assess_prints_a_table_with_the_full_literal_quote(capsys, monkeypatch):
    monkeypatch.setenv("COLUMNS", "400")
    assert main(["analizar-nota", "NOTA-028", "--grabadas"]) == 0
    output = capsys.readouterr().out
    assert "┏" in output and "Criterio" in output and "Estado" in output
    assert "Evidencia en la nota" in output
    assert "Tipo" not in output
    assert '"Paciente mujer de 50 años."' in output
    assert "insulina glargina 20 UI cada noche" in output


def test_assess_table_never_truncates_quotes_on_a_narrow_terminal(capsys, monkeypatch):
    monkeypatch.setenv("COLUMNS", "60")
    assert main(["analizar-nota", "NOTA-028", "--grabadas"]) == 0
    output = capsys.readouterr().out
    assert "…" not in output
    words = ["insulina", "glargina", "20", "UI", "cada", "noche", "losartán", "50", "mg", "diarios"]
    squashed = "".join(c for c in output if c.isalnum())
    assert "".join(c for c in "".join(words) if c.isalnum()) in squashed


def test_evaluate_always_reports_the_extraction_errors(tmp_path, capsys):
    main(["evaluar-asistente", "--salida", str(tmp_path)], extractor=UnavailableExtractor("x"))
    output = capsys.readouterr().out
    assert "Errores de extracción: 85" in output
    assert "incompleta" in output


def test_evaluate_with_working_extractor_reports_zero_errors(tmp_path, capsys):
    assert main(["evaluar-asistente", "--salida", str(tmp_path), "--grabadas"]) == 0
    assert "Errores de extracción: 0" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("criterion", "status", "style"),
    [
        (Criterion.EDAD, Status.CUMPLE, "green"),
        (Criterion.EDAD, Status.NO_CUMPLE, "red"),
        (Criterion.INSULINA, Status.CUMPLE, "red"),  # the exclusion applies: reason to discard
        (Criterion.INSULINA, Status.NO_CUMPLE, "green"),
        (Criterion.EMBARAZO, Status.NO_APLICA, "dim"),
        (Criterion.HBA1C, Status.SIN_INFO, "yellow"),
        (Criterion.RENAL, Status.SIN_INFO, "yellow"),
    ],
)
def test_status_color_follows_its_effect_on_the_patient(criterion, status, style):
    assert status_style(criterion, status) == style


@pytest.mark.parametrize(
    ("failed", "expected"),
    [
        (["NOTA-001"], "fallaron 1 nota (NOTA-001)"),
        (["NOTA-001", "NOTA-002"], "fallaron 2 notas (NOTA-001, NOTA-002)"),
        (
            [f"NOTA-{i:03d}" for i in range(1, 6)],
            "fallaron 5 notas (NOTA-001, NOTA-002, NOTA-003, NOTA-004, NOTA-005)",
        ),
        (
            [f"NOTA-{i:03d}" for i in range(1, 8)],
            "fallaron 7 notas (NOTA-001, NOTA-002, NOTA-003, NOTA-004, NOTA-005…)",
        ),
    ],
)
def test_record_failure_message_pluralizes_and_only_truncates_when_needed(failed, expected):
    assert expected in failure_message(failed)


def test_plain_lines_are_not_wrapped_on_a_narrow_terminal(capsys, monkeypatch):
    monkeypatch.setenv("COLUMNS", "40")
    assert main(["analizar-nota", "NOTA-028", "--grabadas"]) == 0
    output = capsys.readouterr().out
    assert "no es una llamada en vivo)" in output
    assert "Diagnóstico (CIE-10): E11" in output


def test_unwritable_output_is_a_message_not_a_traceback(tmp_path, capsys):
    assert main(["registrar-respuesta", "NOTA-010", "visto", "--archivo", str(tmp_path)]) == 2
    err = capsys.readouterr().err
    assert err.startswith("Error:")
    assert "Traceback" not in err


def test_missing_data_file_is_a_message(monkeypatch, capsys):
    def missing(*_args, **_kwargs):
        raise FileNotFoundError(2, "No such file or directory", "notas_clinicas.csv")

    monkeypatch.setattr("est01.cli.load_notes", missing)
    assert main(["analizar-nota", "NOTA-001"], extractor=UnavailableExtractor("x")) == 2
    assert "notas_clinicas.csv" in capsys.readouterr().err


def test_repeated_note_id_is_a_message(monkeypatch, capsys):
    def repeated(*_args, **_kwargs):
        raise ValueError("nota_id repetido en notas_clinicas.csv: NOTA-001")

    monkeypatch.setattr("est01.cli.load_notes", repeated)
    assert main(["analizar-nota", "NOTA-001"], extractor=UnavailableExtractor("x")) == 2
    assert "Error: nota_id repetido" in capsys.readouterr().err


def test_missing_csv_column_is_a_message(monkeypatch, capsys):
    def malformed(*_args, **_kwargs):
        raise KeyError("texto")

    monkeypatch.setattr("est01.cli.load_notes", malformed)
    assert main(["analizar-nota", "NOTA-001"], extractor=UnavailableExtractor("x")) == 2
    assert "texto" in capsys.readouterr().err


def test_progress_bar_counts_and_stays_quiet_without_a_terminal(capsys):
    with progress_bar("Evaluando notas") as on_progress:
        on_progress(1, 3)
        on_progress(3, 3)
    assert capsys.readouterr().out == ""


def test_evaluate_shows_the_metrics_in_the_terminal(tmp_path, capsys):
    assert main(["evaluar-asistente", "--salida", str(tmp_path), "--grabadas"]) == 0
    output = capsys.readouterr().out
    assert "Notas etiquetadas oficiales (30)" in output
    assert "Regla simple" in output
    assert "Candidatos perdidos" in output
    assert "100,0 %" in output
    assert "Costo promedio por nota: US$ 0,000218" in output


def test_metrics_table_marks_lost_candidates_in_red():
    from est01.cli import lost_candidates_style

    assert lost_candidates_style(0) == "green"
    assert lost_candidates_style(2) == "red"


def test_unreadable_env_file_is_a_warning_not_a_traceback(monkeypatch, capsys):
    from est01.cli import run

    def unreadable():
        raise PermissionError(13, "Permission denied", ".env")

    monkeypatch.setattr("est01.cli.load_environment", unreadable)
    monkeypatch.setattr("sys.argv", ["est01", "analizar-nota", "NOTA-999", "--grabadas"])
    with pytest.raises(SystemExit) as exit_:
        run()
    assert exit_.value.code == 2
    assert "Aviso: no se pudo leer .env" in capsys.readouterr().err
