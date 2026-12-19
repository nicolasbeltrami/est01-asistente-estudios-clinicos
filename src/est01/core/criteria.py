"""EST-01 rules applied to extracted facts (R1, R2, R5). Pure code, no model calls."""

from est01.config import REFERENCE_MONTH, REFERENCE_YEAR
from est01.core.domain import BiologicalSex, Criterion, CriterionResult, Status
from est01.core.facts import Facts
from est01.core.privacy import MARKERS

AGE_RANGE = (40, 75)
HBA1C_RANGE = (7.5, 10.0)
SEVERE_EGFR = 30.0
PREGNANCY_MAX_AGE = 50
DIAGNOSIS_MIN_MONTHS = 12
STUDY_WINDOW_MONTHS = 6

# A value outside these limits cannot be real (e.g. 64 mmol/mol read as a percentage): the
# criterion becomes unknown and the note goes to review instead of being discarded.
PLAUSIBLE_AGE = (0, 130)
PLAUSIBLE_HBA1C = (2.0, 25.0)
PLAUSIBLE_EGFR = (0.0, 300.0)
MIN_PLAUSIBLE_YEAR = 1900


def in_range(value: float | None, bounds: tuple[float, float]) -> Status:
    if value is None:
        return Status.SIN_INFO
    low, high = bounds
    return Status.CUMPLE if low <= value <= high else Status.NO_CUMPLE


def _plausible(value: float | None, limits: tuple[float, float]) -> float | None:
    return value if value is not None and limits[0] <= value <= limits[1] else None


def months_before_reference(year: int, month: int) -> int:
    return (REFERENCE_YEAR * 12 + REFERENCE_MONTH) - (year * 12 + month)


def _elapsed_months(year: int, month: int | None) -> tuple[int, int]:
    """Fewest and most months possibly elapsed; an unknown month spans the whole year."""
    if month is not None:
        elapsed = months_before_reference(year, month)
        return elapsed, elapsed
    return months_before_reference(year, 12), months_before_reference(year, 1)


def _valid_date(year: int, month: int | None) -> bool:
    if month is not None and not 1 <= month <= 12:
        return False
    return MIN_PLAUSIBLE_YEAR <= year <= REFERENCE_YEAR and _elapsed_months(year, month)[0] >= 0


def _diagnosis(facts: Facts) -> Status:
    diabetes = facts.diabetes
    if diabetes.kind is None:
        return Status.SIN_INFO
    if diabetes.kind == "type_1":
        return Status.NO_CUMPLE
    if diabetes.diagnosis_year is None:
        return Status.SIN_INFO
    if not _valid_date(diabetes.diagnosis_year, diabetes.diagnosis_month):
        return Status.SIN_INFO
    fewest, most = _elapsed_months(diabetes.diagnosis_year, diabetes.diagnosis_month)
    if fewest > DIAGNOSIS_MIN_MONTHS:
        return Status.CUMPLE
    if most < DIAGNOSIS_MIN_MONTHS:
        return Status.NO_CUMPLE
    return Status.SIN_INFO


def _from_value(value: str | None, met: str, not_met: str) -> Status:
    """cumple / no_cumple for the two values the model can return; anything else is unknown."""
    if value == met:
        return Status.CUMPLE
    return Status.NO_CUMPLE if value == not_met else Status.SIN_INFO


def _pregnancy(facts: Facts, sex_code: int, sentences: list[str]) -> Status:
    # "Over 50" switches the criterion off only when the age itself is supported by the note.
    supported = quote_of(sentences, facts.age.sentence) is not None
    age = _plausible(facts.age.value, PLAUSIBLE_AGE) if supported else None
    if sex_code == BiologicalSex.MALE or (age is not None and age > PREGNANCY_MAX_AGE):
        return Status.NO_APLICA
    return _from_value(facts.pregnancy.value, "pregnant", "not_pregnant")


def _renal(facts: Facts) -> Status:
    egfr = _plausible(facts.egfr.value, PLAUSIBLE_EGFR)
    if egfr is None:
        return Status.SIN_INFO
    return Status.CUMPLE if egfr < SEVERE_EGFR else Status.NO_CUMPLE


def _insulin(facts: Facts) -> Status:
    return _from_value(facts.insulin.value, "uses", "does_not_use")


def _other_study(facts: Facts) -> Status:
    study = facts.other_study
    if study.status == "active":
        return Status.CUMPLE
    if study.status == "none":
        return Status.NO_CUMPLE
    if study.status != "ended" or study.end_year is None:
        return Status.SIN_INFO
    if not _valid_date(study.end_year, study.end_month):
        return Status.SIN_INFO
    fewest, most = _elapsed_months(study.end_year, study.end_month)
    if most < STUDY_WINDOW_MONTHS:
        return Status.CUMPLE
    if fewest > STUDY_WINDOW_MONTHS:
        return Status.NO_CUMPLE
    return Status.SIN_INFO


def quote_of(sentences: list[str], index: int | None) -> str | None:
    if index is None or not 0 <= index < len(sentences):
        return None
    sentence = sentences[index]
    if any(marker in sentence for marker in MARKERS):
        return None
    return sentence


def _result(
    criterion: Criterion, status: Status, sentences: list[str], index: int | None
) -> CriterionResult:
    if status is Status.SIN_INFO:
        return CriterionResult(criterion, Status.SIN_INFO, None)
    quote = quote_of(sentences, index)
    if quote is None and status in (Status.CUMPLE, Status.NO_CUMPLE):
        return CriterionResult(criterion, Status.SIN_INFO, None)
    return CriterionResult(criterion, status, quote)


def evaluate(facts: Facts, sex_code: int, sentences: list[str]) -> dict[Criterion, CriterionResult]:
    pregnancy = _pregnancy(facts, sex_code, sentences)
    pregnancy_index = (
        facts.age.sentence if pregnancy is Status.NO_APLICA else facts.pregnancy.sentence
    )
    rules = {
        Criterion.EDAD: (
            in_range(_plausible(facts.age.value, PLAUSIBLE_AGE), AGE_RANGE),
            facts.age.sentence,
        ),
        Criterion.DIAGNOSTICO: (_diagnosis(facts), facts.diabetes.sentence),
        Criterion.HBA1C: (
            in_range(_plausible(facts.hba1c.value, PLAUSIBLE_HBA1C), HBA1C_RANGE),
            facts.hba1c.sentence,
        ),
        Criterion.EMBARAZO: (pregnancy, pregnancy_index),
        Criterion.RENAL: (_renal(facts), facts.egfr.sentence),
        Criterion.INSULINA: (_insulin(facts), facts.insulin.sentence),
        Criterion.OTRO_ESTUDIO: (_other_study(facts), facts.other_study.sentence),
    }
    return {
        criterion: _result(criterion, status, sentences, index)
        for criterion, (status, index) in rules.items()
    }
