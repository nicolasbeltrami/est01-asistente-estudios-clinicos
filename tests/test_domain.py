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
