import pytest

from est01.extraction.base import ExtractionError, UnavailableExtractor, format_sentences
from est01.extraction.facts import Facts


def test_empty_facts_have_no_values():
    facts = Facts.empty()
    assert facts.age.value is None
    assert facts.diabetes.kind is None
    assert facts.other_study.status is None


def test_facts_schema_forbids_extra_properties():
    schema = Facts.model_json_schema()
    assert schema["additionalProperties"] is False
    assert schema["$defs"]["AgeFact"]["additionalProperties"] is False


def test_format_sentences_numbers_each_sentence():
    assert format_sentences(["Uno.", "Dos."]) == "[0] Uno.\n[1] Dos."


def test_unavailable_extractor_always_fails_with_its_reason():
    with pytest.raises(ExtractionError, match="sin clave"):
        UnavailableExtractor("sin clave").extract(["Uno."])
