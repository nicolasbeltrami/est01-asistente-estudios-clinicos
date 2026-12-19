"""Project-wide constants."""

from collections.abc import Mapping

# Reference date of the data package: 2026-12-16 (criterios_EST-01.md).
REFERENCE_YEAR = 2026
REFERENCE_MONTH = 12

DEFAULT_MODEL = "gpt-6-luna"


def model_name(env: Mapping[str, str]) -> str:
    """Model chosen with EST01_MODEL; an empty or blank value means the default."""
    return env.get("EST01_MODEL", "").strip() or DEFAULT_MODEL


# Seconds before a model call is given up (the SDK default is 10 minutes). The note then goes to review.
REQUEST_TIMEOUT_SECONDS = 60.0

# Concurrent extractor calls during evaluation (I/O bound: each call waits on the network).
DEFAULT_WORKERS = 8

# USD per 1M tokens (input, output), Standard tier.
# Source: https://developers.openai.com/api/docs/pricing (checked 2026-12-17).
PRICES_PER_MILLION: dict[str, tuple[float, float]] = {
    "gpt-6-luna": (0.10, 0.50),
    "gpt-5.4-nano": (0.20, 1.25),
}
