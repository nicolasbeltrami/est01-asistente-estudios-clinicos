import os

import pytest

from est01.app.pipeline import assess
from est01.core.domain import Criterion, Outcome, Status
from est01.extraction.openai_extractor import build_extractor
from est01.infra.data import load_notes
from est01.infra.env import load_environment

load_environment()

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(not os.environ.get("OPENAI_API_KEY"), reason="requiere OPENAI_API_KEY"),
]
NOTES = load_notes()


def test_ca4_missing_hba1c_goes_to_review():
    assessment = assess(NOTES["NOTA-025"], build_extractor())
    assert assessment.error is None
    assert assessment.results[Criterion.HBA1C].status is Status.SIN_INFO
    assert assessment.outcome is Outcome.REVISAR


def test_ca5_insulin_use_excludes_with_literal_quote():
    assessment = assess(NOTES["NOTA-028"], build_extractor())
    insulin = assessment.results[Criterion.INSULINA]
    assert insulin.status is Status.CUMPLE
    assert insulin.quote in NOTES["NOTA-028"].text
    assert assessment.outcome is Outcome.NO_CANDIDATO
