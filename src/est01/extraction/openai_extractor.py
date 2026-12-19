"""OpenAI implementation of the extractor (Responses API + Structured Outputs)."""

import os
from collections.abc import Mapping
from typing import Any

from openai import OpenAI, OpenAIError
from pydantic import ValidationError

from est01.config import REQUEST_TIMEOUT_SECONDS, model_name
from est01.core.facts import Facts
from est01.extraction.base import (
    Extraction,
    ExtractionError,
    Extractor,
    UnavailableExtractor,
    Usage,
    format_sentences,
)

SYSTEM_PROMPT = """\
Eres un extractor de datos de notas clínicas en español. Recibes oraciones numeradas como [i].
Devuelve solo hechos escritos explícitamente en la nota: no infieras, no calcules y no completes.
Para cada hecho indica en "sentence" el número de la oración donde aparece. Si el dato no aparece,
usa null en el valor y en "sentence".

- age: edad del paciente en años.
- diabetes.kind: "type_2" para diabetes mellitus tipo 2 (también DM2), "type_1" para tipo 1.
  diagnosis_year y diagnosis_month (1-12): fecha del diagnóstico si la nota la indica; si solo
  hay año, diagnosis_month es null.
- hba1c: valor de HbA1c o hemoglobina glicosilada, en %. La glicemia en ayunas NO es HbA1c.
- egfr: velocidad de filtración glomerular (VFG), en mL/min.
- insulin: "uses" si el paciente usa insulina (por ejemplo, aparece en sus medicamentos);
  "does_not_use" si la nota lo niega ("Sin insulina", "No usa insulina") o si hay una lista de
  medicamentos del paciente sin insulina. La insulina de otras personas no cuenta.
- pregnancy: "pregnant" si cursa un embarazo; "not_pregnant" si la nota lo descarta (por ejemplo,
  test de embarazo negativo).
- other_study: "active" si participa actualmente en otro estudio clínico; "ended" si participó
  en uno que terminó (end_year y end_month si se indican); "none" si la nota dice que no participa.
"""


class OpenAIExtractor:
    # `Any`, not a Protocol: the SDK's `responses.parse` is generic and overloaded, so the real
    # client does not match a minimal structural type; tests pass a fake with the same shape.
    def __init__(self, client: Any, model: str) -> None:
        self._client = client
        self.model = model

    def extract(self, sentences: list[str]) -> Extraction:
        try:
            response = self._client.responses.parse(
                model=self.model,
                input=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": format_sentences(sentences)},
                ],
                text_format=Facts,
            )
        except (OpenAIError, ValidationError) as exc:
            # Only the error type: provider messages are not shown to users.
            raise ExtractionError(type(exc).__name__) from exc
        facts = response.output_parsed
        if facts is None:
            raise ExtractionError("respuesta sin datos (rechazo o respuesta incompleta)")
        usage = response.usage
        return Extraction(
            facts=facts,
            usage=Usage(usage.input_tokens, usage.output_tokens) if usage else None,
        )


def build_extractor(env: Mapping[str, str] = os.environ) -> Extractor:
    api_key = env.get("OPENAI_API_KEY")
    if not api_key:
        return UnavailableExtractor("OPENAI_API_KEY no configurada")
    return OpenAIExtractor(
        OpenAI(api_key=api_key, timeout=REQUEST_TIMEOUT_SECONDS), model_name(env)
    )
