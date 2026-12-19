"""Domain vocabulary shared by every module. Values match the dataset labels."""

import re
from dataclasses import dataclass
from enum import IntEnum, StrEnum


class BiologicalSex(IntEnum):
    """Sexo biológico, Norma Técnica N°231 (data/codigos_n231/sexo_biologico_v1.0.0.csv)."""

    MALE = 1
    FEMALE = 2


PATIENT_CODE = re.compile(r"PAC-\d{3}")


def require_patient_code(patient_id: str) -> str:
    """Patients are identified only by their anonymous code; anything else may be personal data."""
    if not PATIENT_CODE.fullmatch(patient_id):
        raise ValueError("Al paciente solo se le puede identificar con su código PAC-###.")
    return patient_id


class Status(StrEnum):
    CUMPLE = "cumple"
    NO_CUMPLE = "no_cumple"
    SIN_INFO = "sin_info"
    NO_APLICA = "no_aplica"


class Outcome(StrEnum):
    CANDIDATO = "candidato"
    NO_CANDIDATO = "no_candidato"
    REVISAR = "revisar"


class Criterion(StrEnum):
    EDAD = "edad"
    DIAGNOSTICO = "diagnostico"
    HBA1C = "hba1c"
    EMBARAZO = "embarazo"
    RENAL = "renal"
    INSULINA = "insulina"
    OTRO_ESTUDIO = "otro_estudio"


INCLUSIONS: tuple[Criterion, ...] = (Criterion.EDAD, Criterion.DIAGNOSTICO, Criterion.HBA1C)
EXCLUSIONS: tuple[Criterion, ...] = (
    Criterion.EMBARAZO,
    Criterion.RENAL,
    Criterion.INSULINA,
    Criterion.OTRO_ESTUDIO,
)


@dataclass(frozen=True)
class CriterionResult:
    criterion: Criterion
    status: Status
    quote: str | None


@dataclass(frozen=True)
class Note:
    note_id: str
    patient_id: str
    sex_code: int  # a BiologicalSex value
    doctor_id: str
    text: str


@dataclass(frozen=True)
class Label:
    note_id: str
    outcome: Outcome
    criteria: dict[Criterion, Status]
