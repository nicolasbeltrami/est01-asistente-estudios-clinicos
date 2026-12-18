"""Domain vocabulary shared by every module. Values match the dataset labels."""

from dataclasses import dataclass
from enum import StrEnum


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
