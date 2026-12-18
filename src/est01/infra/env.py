"""Loads the project's .env so the CLI needs no extra flags."""

import os
from pathlib import Path

from dotenv import dotenv_values, load_dotenv

from est01.infra.data import PROJECT_ROOT

ENV_FILE = PROJECT_ROOT / ".env"
KEY = "OPENAI_API_KEY"


def load_environment(path: Path = ENV_FILE) -> str | None:
    """Load `path` without overriding variables already set in the environment.

    Returns a warning when the environment already defines a different API key,
    because that one wins. Keys are never included in the message.
    """
    if not path.exists():
        return None
    from_file = dotenv_values(path).get(KEY)
    from_environment = os.environ.get(KEY)
    load_dotenv(path, override=False)
    if from_file and from_environment and from_file != from_environment:
        return (
            f"Aviso: {KEY} ya está definida en tu entorno y es distinta a la de .env; "
            "se usa la del entorno."
        )
    return None
