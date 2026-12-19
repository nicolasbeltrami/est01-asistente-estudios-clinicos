from types import SimpleNamespace

import pytest
from factories import make_facts
from openai import OpenAIError

from est01.app.pipeline import assess
from est01.config import DEFAULT_MODEL
from est01.core.facts import Facts
from est01.core.privacy import find_pii
from est01.extraction.base import ExtractionError, UnavailableExtractor, Usage, format_sentences
from est01.extraction.openai_extractor import SYSTEM_PROMPT, OpenAIExtractor, build_extractor
from est01.infra.data import load_notes


class FakeResponses:
    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.calls = []

    def parse(self, **kwargs):
        self.calls.append(kwargs)
        if self.error:
            raise self.error
        return self.result


def fake_client(result=None, error=None):
    return SimpleNamespace(responses=FakeResponses(result=result, error=error))


def fake_response(facts, input_tokens=120, output_tokens=40):
    usage = SimpleNamespace(input_tokens=input_tokens, output_tokens=output_tokens)
    return SimpleNamespace(output_parsed=facts, usage=usage)


def test_extract_sends_numbered_sentences_and_returns_facts_and_usage():
    facts = make_facts()
    client = fake_client(result=fake_response(facts))
    extraction = OpenAIExtractor(client, "gpt-6-luna").extract(["Uno.", "Dos."])
    call = client.responses.calls[0]
    assert call["model"] == "gpt-6-luna"
    assert call["text_format"] is Facts
    assert call["input"] == [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": format_sentences(["Uno.", "Dos."])},
    ]
    assert extraction.facts == facts
    assert extraction.usage == Usage(input_tokens=120, output_tokens=40)


def test_payload_sent_to_openai_has_no_personal_data():
    client = fake_client(result=fake_response(Facts.empty()))
    extractor = OpenAIExtractor(client, "gpt-6-luna")
    for note in load_notes().values():
        if "Datos de contacto" in note.text:
            assess(note, extractor)
    sent = repr(client.responses.calls)
    for note in load_notes().values():
        for value in find_pii(note.text):
            assert value not in sent


def test_refusal_or_incomplete_response_is_an_extraction_error():
    client = fake_client(result=fake_response(None))
    with pytest.raises(ExtractionError):
        OpenAIExtractor(client, "gpt-6-luna").extract(["Uno."])


def test_api_error_is_an_extraction_error():
    client = fake_client(error=OpenAIError("connection failed"))
    with pytest.raises(ExtractionError, match="OpenAIError"):
        OpenAIExtractor(client, "gpt-6-luna").extract(["Uno."])


def test_build_extractor_without_key_is_unavailable():
    assert isinstance(build_extractor({}), UnavailableExtractor)


def test_build_extractor_uses_default_or_configured_model():
    assert build_extractor({"OPENAI_API_KEY": "sk-test"}).model == DEFAULT_MODEL
    configured = build_extractor({"OPENAI_API_KEY": "sk-test", "EST01_MODEL": "gpt-5.4-nano"})
    assert configured.model == "gpt-5.4-nano"


@pytest.mark.parametrize("empty", ["", "   "])
def test_an_empty_model_variable_falls_back_to_the_default(empty):
    from est01.config import model_name

    assert model_name({"EST01_MODEL": empty}) == DEFAULT_MODEL
    assert model_name({}) == DEFAULT_MODEL
    assert model_name({"EST01_MODEL": " gpt-5.4-nano "}) == "gpt-5.4-nano"
    assert build_extractor({"OPENAI_API_KEY": "sk-test", "EST01_MODEL": empty}).model == (
        DEFAULT_MODEL
    )


def test_the_client_has_an_explicit_timeout():
    from est01.config import REQUEST_TIMEOUT_SECONDS

    extractor = build_extractor({"OPENAI_API_KEY": "sk-test"})
    assert extractor._client.timeout == REQUEST_TIMEOUT_SECONDS
    assert REQUEST_TIMEOUT_SECONDS < 600
