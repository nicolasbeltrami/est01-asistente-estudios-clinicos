"""Loading of notes and labels from the CSV files."""

import csv
from collections.abc import Callable, Iterable
from pathlib import Path

from est01.core.domain import Criterion, Label, Note, Outcome, Status

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = PROJECT_ROOT / "data"
FIXTURES_DIR = PROJECT_ROOT / "tests" / "fixtures"
RESULTS_DIR = PROJECT_ROOT / "results"
RESPONSE_LOG = PROJECT_ROOT / "registro" / "respuestas_medico.jsonl"  # gitignored
RECORDINGS = PROJECT_ROOT / "recordings" / "respuestas_modelo.jsonl"

OFFICIAL_NOTES = DATA_DIR / "notas_clinicas.csv"
OFFICIAL_LABELS = DATA_DIR / "etiquetas.csv"
TEST_NOTES = FIXTURES_DIR / "notas_prueba.csv"
TEST_LABELS = FIXTURES_DIR / "etiquetas_prueba.csv"
HARD_NOTES = FIXTURES_DIR / "notas_dificiles.csv"
HARD_LABELS = FIXTURES_DIR / "etiquetas_dificiles.csv"

# (title, notes, labels) of every labeled set, in report order.
LABELED_SETS = (
    ("Notas etiquetadas oficiales", OFFICIAL_NOTES, OFFICIAL_LABELS),
    ("Notas de prueba propias", TEST_NOTES, TEST_LABELS),
    ("Notas difíciles propias", HARD_NOTES, HARD_LABELS),
)


def _by_note_id[T](
    rows: Iterable[dict[str, str]], build: Callable[[dict[str, str]], T], path: Path
) -> dict[str, T]:
    """Map each CSV row by `nota_id`; a repeated id would silently overwrite a note."""
    items: dict[str, T] = {}
    for row in rows:
        note_id = row["nota_id"]
        if note_id in items:
            raise ValueError(f"nota_id repetido en {path.name}: {note_id}")
        items[note_id] = build(row)
    return items


def load_notes(path: Path = OFFICIAL_NOTES) -> dict[str, Note]:
    def build(row: dict[str, str]) -> Note:
        return Note(
            note_id=row["nota_id"],
            patient_id=row["paciente_id"],
            sex_code=int(row["sexo_biologico_codigo"]),
            doctor_id=row["medico_id"],
            text=row["texto"],
        )

    with path.open(encoding="utf-8-sig", newline="") as file:
        return _by_note_id(csv.DictReader(file), build, path)


def load_all_notes(paths: Iterable[Path] | None = None) -> dict[str, Note]:
    """Every labeled set merged into one mapping; a repeated note id is an error."""
    merged: dict[str, Note] = {}
    for path in paths if paths is not None else (notes for _, notes, _ in LABELED_SETS):
        for note_id, note in load_notes(path).items():
            if note_id in merged:
                raise ValueError(f"nota repetida entre conjuntos: {note_id}")
            merged[note_id] = note
    return merged


def load_labels(path: Path = OFFICIAL_LABELS) -> dict[str, Label]:
    def build(row: dict[str, str]) -> Label:
        return Label(
            note_id=row["nota_id"],
            outcome=Outcome(row["resultado"]),
            criteria={criterion: Status(row[criterion.value]) for criterion in Criterion},
        )

    with path.open(encoding="utf-8-sig", newline="") as file:
        return _by_note_id(csv.DictReader(file), build, path)
