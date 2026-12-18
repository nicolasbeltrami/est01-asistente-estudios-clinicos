"""Simple keyword rule required by R8 as a point of comparison."""

import re

from est01.core.criteria import AGE_RANGE, HBA1C_RANGE, SEVERE_EGFR, in_range
from est01.core.domain import Criterion, Status
from est01.core.sentences import split_sentences

AGE = re.compile(r"(\d+)\s*años")
HBA1C = re.compile(r"hba1c\D*?(\d+(?:[.,]\d+)?)", re.IGNORECASE)
EGFR = re.compile(r"vfg\D*?(\d+(?:[.,]\d+)?)", re.IGNORECASE)
NEGATION = re.compile(r"\b(?:sin|no)\b")


def _number(pattern: re.Pattern[str], text: str) -> float | None:
    match = pattern.search(text)
    return float(match.group(1).replace(",", ".")) if match else None


def _keyword(word: str, text: str) -> Status:
    """Met if the keyword appears in a sentence without "sin" or "no" before it."""
    for sentence in split_sentences(text):
        lower = sentence.lower()
        position = lower.find(word)
        if position != -1 and not NEGATION.search(lower[:position]):
            return Status.CUMPLE
    return Status.NO_CUMPLE


def assess_baseline(text: str) -> dict[Criterion, Status]:
    egfr = _number(EGFR, text)
    return {
        Criterion.EDAD: in_range(_number(AGE, text), AGE_RANGE),
        Criterion.DIAGNOSTICO: Status.CUMPLE if "tipo 2" in text.lower() else Status.SIN_INFO,
        Criterion.HBA1C: in_range(_number(HBA1C, text), HBA1C_RANGE),
        Criterion.EMBARAZO: _keyword("embarazo", text),
        Criterion.RENAL: (
            Status.CUMPLE if egfr is not None and egfr < SEVERE_EGFR else Status.NO_CUMPLE
        ),
        Criterion.INSULINA: _keyword("insulina", text),
        Criterion.OTRO_ESTUDIO: _keyword("estudio", text),
    }
