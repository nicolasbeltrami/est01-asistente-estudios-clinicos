from est01.core.sentences import split_sentences
from est01.infra.data import load_notes


def test_split_official_note_into_numbered_sentences():
    sentences = split_sentences(load_notes()["NOTA-028"].text)
    assert sentences[1] == "Paciente mujer de 50 años."
    assert sentences[3] == "Exámenes recientes: HbA1c 7,9 %, colesterol LDL 122 mg/dL."
    assert sentences[5].startswith("Medicamentos: metformina 850 mg")
    assert sentences[7] == "No participa en otros estudios clínicos."


def test_every_sentence_is_a_literal_substring_of_its_note():
    for note in load_notes().values():
        for sentence in split_sentences(note.text):
            assert sentence in note.text


def test_decimal_points_do_not_split_sentences():
    assert split_sentences("HbA1c: 8.4 %. VFG 85 mL/min.") == ["HbA1c: 8.4 %.", "VFG 85 mL/min."]


def test_empty_text_has_no_sentences():
    assert split_sentences("   ") == []
