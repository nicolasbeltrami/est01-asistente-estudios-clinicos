"""Loading of notes and labels from the CSV files."""

import csv
from dataclasses import dataclass
from pathlib import Path

from est01.core.domain import Criterion, Outcome, Status

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DATA_DIR = PROJECT_ROOT / "data"
FIXTURES_DIR = PROJECT_ROOT / "tests" / "fixtures"
RESULTS_DIR = PROJECT_ROOT / "results"
RESPONSE_LOG = PROJECT_ROOT / "registro" / "respuestas_medico.jsonl"  # gitignored

OFFICIAL_NOTES = DATA_DIR / "notas_clinicas.csv"
OFFICIAL_LABELS = DATA_DIR / "etiquetas.csv"
TEST_NOTES = FIXTURES_DIR / "notas_prueba.csv"
TEST_LABELS = FIXTURES_DIR / "etiquetas_prueba.csv"
HARD_NOTES = FIXTURES_DIR / "notas_dificiles.csv"
HARD_LABELS = FIXTURES_DIR / "etiquetas_dificiles.csv"


@dataclass(frozen=True)
class Note:
    note_id: str
    patient_id: str
    sex_code: int  # Norma Técnica N°231: 1 hombre, 2 mujer
    doctor_id: str
    text: str


@dataclass(frozen=True)
class Label:
    note_id: str
    outcome: Outcome
    criteria: dict[Criterion, Status]


def load_notes(path: Path = OFFICIAL_NOTES) -> dict[str, Note]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        return {
            row["nota_id"]: Note(
                note_id=row["nota_id"],
                patient_id=row["paciente_id"],
                sex_code=int(row["sexo_biologico_codigo"]),
                doctor_id=row["medico_id"],
                text=row["texto"],
            )
            for row in csv.DictReader(file)
        }


def load_labels(path: Path = OFFICIAL_LABELS) -> dict[str, Label]:
    with path.open(encoding="utf-8-sig", newline="") as file:
        return {
            row["nota_id"]: Label(
                note_id=row["nota_id"],
                outcome=Outcome(row["resultado"]),
                criteria={criterion: Status(row[criterion.value]) for criterion in Criterion},
            )
            for row in csv.DictReader(file)
        }
