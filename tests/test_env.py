import os

import pytest

from est01.infra.env import load_environment


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("EST01_MODEL", raising=False)


def test_missing_env_file_changes_nothing(tmp_path):
    assert load_environment(tmp_path / ".env") is None
    assert "OPENAI_API_KEY" not in os.environ


def test_values_from_env_file_are_loaded(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=sk-from-file\nEST01_MODEL=gpt-test\n", encoding="utf-8")
    assert load_environment(env_file) is None
    assert os.environ["OPENAI_API_KEY"] == "sk-from-file"
    assert os.environ["EST01_MODEL"] == "gpt-test"
    monkeypatch.delenv("OPENAI_API_KEY")
    monkeypatch.delenv("EST01_MODEL")


def test_real_environment_wins_and_a_different_key_is_reported(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=sk-from-file\n", encoding="utf-8")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-from-shell")
    warning = load_environment(env_file)
    assert os.environ["OPENAI_API_KEY"] == "sk-from-shell"
    assert "distinta" in warning
    assert "sk-from" not in warning  # never print keys


def test_same_key_in_both_places_is_not_a_conflict(tmp_path, monkeypatch):
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=sk-same\n", encoding="utf-8")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-same")
    assert load_environment(env_file) is None


def test_empty_key_in_env_file_does_not_count_as_a_key(tmp_path):
    env_file = tmp_path / ".env"
    env_file.write_text("OPENAI_API_KEY=\n", encoding="utf-8")
    assert load_environment(env_file) is None
    assert not os.environ.get("OPENAI_API_KEY")
