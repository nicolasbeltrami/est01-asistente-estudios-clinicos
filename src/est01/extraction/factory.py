"""Chooses where the extracted facts come from and says so."""

from collections.abc import Mapping
from pathlib import Path

from est01.config import model_name
from est01.extraction.base import Extractor, UnavailableExtractor
from est01.extraction.openai_extractor import build_extractor
from est01.extraction.recorded import ReplayExtractor

SOURCES = ("auto", "openai", "recorded")


def select_extractor(
    source: str, env: Mapping[str, str], recordings: Path
) -> tuple[Extractor, str]:
    """Returns the extractor and a sentence describing its origin for the user.

    auto: live model when there is an API key; otherwise the recorded responses, if any.
    """
    if source not in SOURCES:
        raise ValueError(f"fuente desconocida: {source!r} (opciones: {', '.join(SOURCES)})")
    model = model_name(env)
    has_key = bool(env.get("OPENAI_API_KEY"))
    if source == "openai" or (source == "auto" and has_key):
        description = f"modelo en vivo ({model})" if has_key else "modelo en vivo (sin clave)"
        return build_extractor(env), description
    if recordings.exists():
        try:
            replay = ReplayExtractor(recordings, model)
        except (OSError, ValueError, KeyError):
            return UnavailableExtractor(
                "el archivo de respuestas grabadas no se puede leer"
            ), "ninguna"
        return replay, f"respuestas grabadas de {model} (no es una llamada en vivo)"
    reason = "no existe el archivo de respuestas grabadas"
    if source == "auto":
        reason = "OPENAI_API_KEY no configurada y no hay respuestas grabadas"
    return UnavailableExtractor(reason), "ninguna"
