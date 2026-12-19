import pytest

from est01.core.domain import EXCLUSIONS, INCLUSIONS, Criterion, Outcome, Status


def test_criteria_are_split_into_inclusions_and_exclusions():
    assert set(INCLUSIONS) | set(EXCLUSIONS) == set(Criterion)
    assert not set(INCLUSIONS) & set(EXCLUSIONS)
    assert INCLUSIONS == (Criterion.EDAD, Criterion.DIAGNOSTICO, Criterion.HBA1C)


def test_domain_values_match_dataset_labels():
    assert [c.value for c in Criterion] == [
        "edad",
        "diagnostico",
        "hba1c",
        "embarazo",
        "renal",
        "insulina",
        "otro_estudio",
    ]
    assert {s.value for s in Status} == {"cumple", "no_cumple", "sin_info", "no_aplica"}
    assert {o.value for o in Outcome} == {"candidato", "no_candidato", "revisar"}


def test_biological_sex_codes_follow_norma_tecnica_n231():
    from est01.core.domain import BiologicalSex

    assert BiologicalSex.MALE == 1
    assert BiologicalSex.FEMALE == 2


def test_every_note_has_a_valid_biological_sex_code():
    from est01.core.domain import BiologicalSex
    from est01.infra.data import load_all_notes

    codes = {note.sex_code for note in load_all_notes().values()}
    assert codes <= {sex.value for sex in BiologicalSex}


def test_patient_code_validator_accepts_only_pac_with_three_digits():
    from est01.core.domain import require_patient_code

    assert require_patient_code("PAC-310") == "PAC-310"
    for bad in ("PAC-31", "Ana Pérez", "PAC-3100", "xPAC-310"):
        with pytest.raises(ValueError, match="PAC-###"):
            require_patient_code(bad)
