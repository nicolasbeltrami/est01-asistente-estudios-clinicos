"""Outcome per note (R4, R5)."""

from collections.abc import Mapping

from est01.core.domain import EXCLUSIONS, INCLUSIONS, Criterion, Outcome, Status


def decide(statuses: Mapping[Criterion, Status]) -> Outcome:
    failed_inclusion = any(statuses[c] is Status.NO_CUMPLE for c in INCLUSIONS)
    met_exclusion = any(statuses[c] is Status.CUMPLE for c in EXCLUSIONS)
    if failed_inclusion or met_exclusion:
        return Outcome.NO_CANDIDATO
    if any(status is Status.SIN_INFO for status in statuses.values()):
        return Outcome.REVISAR
    return Outcome.CANDIDATO
