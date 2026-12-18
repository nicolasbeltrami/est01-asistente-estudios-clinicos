import pytest
from factories import RecordingExtractor, make_facts

from est01.app.pipeline import assess
from est01.core.domain import Criterion, Outcome, Status
from est01.core.facts import (
    AgeFact,
    DiabetesFact,
    Facts,
    InsulinFact,
    MeasureFact,
    PregnancyFact,
    StudyFact,
)
from est01.core.privacy import find_pii
from est01.extraction.base import UnavailableExtractor
from est01.infra.data import load_labels, load_notes

NOTES = load_notes()
CONTACT_NOTES = [note for note in NOTES.values() if "Datos de contacto" in note.text]

NOTA_028_FACTS = make_facts(
    age=AgeFact(value=50, sentence=1),
    diabetes=DiabetesFact(kind="type_2", diagnosis_year=2019, diagnosis_month=9, sentence=2),
    hba1c=MeasureFact(value=7.9, sentence=3),
    egfr=MeasureFact(value=73.0, sentence=4),
    insulin=InsulinFact(value="uses", sentence=5),
    pregnancy=PregnancyFact(value="not_pregnant", sentence=6),
    other_study=StudyFact(status="none", end_year=None, end_month=None, sentence=7),
)


def test_nota_028_with_its_facts_matches_label():
    assessment = assess(NOTES["NOTA-028"], RecordingExtractor(NOTA_028_FACTS))
    insulin = assessment.results[Criterion.INSULINA]
    assert insulin.status is Status.CUMPLE
    assert insulin.quote.startswith("Medicamentos: metformina 850 mg")
    assert assessment.outcome is Outcome.NO_CANDIDATO
    assert assessment.notice is None
    assert assessment.statuses == load_labels()["NOTA-028"].criteria


@pytest.mark.parametrize("note", CONTACT_NOTES, ids=lambda note: note.note_id)
def test_extractor_never_receives_personal_data(note):
    extractor = RecordingExtractor(Facts.empty())
    assessment = assess(note, extractor)
    sent = "\n".join(extractor.received[0])
    for value in find_pii(note.text):
        assert value not in sent
        assert value not in assessment.payload


def test_extractor_failure_sends_note_to_review_with_reason():
    assessment = assess(NOTES["NOTA-003"], UnavailableExtractor("OPENAI_API_KEY no configurada"))
    assert assessment.outcome is Outcome.REVISAR
    assert "OPENAI_API_KEY no configurada" in assessment.error
    assert assessment.results[Criterion.EMBARAZO].status is Status.NO_APLICA  # man, from CSV
    assert assessment.results[Criterion.EDAD].status is Status.SIN_INFO
    assert assessment.usage is None


def test_candidate_gets_a_notice_with_patient_code_only():
    assessment = assess(NOTES["NOTA-003"], RecordingExtractor(make_facts()))
    assert assessment.outcome is Outcome.CANDIDATO
    assert assessment.notice.startswith("EST-01 · PAC-303 podría ser candidato.")


def test_assessment_carries_the_icd10_code_of_the_diagnosis():
    assert assess(NOTES["NOTA-003"], RecordingExtractor(make_facts())).diagnosis_code == "E11"
    assert assess(NOTES["NOTA-003"], RecordingExtractor(Facts.empty())).diagnosis_code is None
