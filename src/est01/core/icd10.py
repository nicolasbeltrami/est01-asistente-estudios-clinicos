"""CIE-10 coding of the diagnosis ("Suma si…" of the challenge).

The data package defines a single code: type 2 diabetes mellitus is E11 (CODIGOS_N231.md).
Other kinds of diabetes are left uncoded on purpose: their codes are not part of the package.
"""

from est01.core.criteria import quote_of
from est01.core.facts import Facts

TYPE_2_DIABETES = "E11"


def diagnosis_code(facts: Facts, sentences: list[str]) -> str | None:
    """E11 only when the note has a valid, non-redacted sentence backing the diagnosis."""
    supported = quote_of(sentences, facts.diabetes.sentence) is not None
    return TYPE_2_DIABETES if facts.diabetes.kind == "type_2" and supported else None
