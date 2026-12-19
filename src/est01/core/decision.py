"""Outcome per note (R4, R5)."""

from collections.abc import Mapping

from est01.core.domain import EXCLUSIONS, INCLUSIONS, Criterion, Outcome, Status

RULED_OUT = (Status.NO_CUMPLE, Status.NO_APLICA)


def decide(statuses: Mapping[Criterion, Status]) -> Outcome:
    failed_inclusion = any(statuses[c] is Status.NO_CUMPLE for c in INCLUSIONS)
    met_exclusion = any(statuses[c] is Status.CUMPLE for c in EXCLUSIONS)
    if failed_inclusion or met_exclusion:
        return Outcome.NO_CANDIDATO
    # A candidate needs positive evidence: every inclusion met and every exclusion ruled out.
    inclusions_met = all(statuses[c] is Status.CUMPLE for c in INCLUSIONS)
    exclusions_ruled_out = all(statuses[c] in RULED_OUT for c in EXCLUSIONS)
    if inclusions_met and exclusions_ruled_out:
        return Outcome.CANDIDATO
    return Outcome.REVISAR
