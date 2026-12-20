# AGENTS.md

Asistente que evalúa notas clínicas **ficticias** contra el estudio EST-01 y avisa al médico tratante. Diseño: `docs/specs/2026-12-17-asistente-est01-design.md`. Decisiones: `docs/decisions.md`.

## Comandos

- Instalar: `uv sync`
- Tests: `uv run pytest` (las pruebas `live`, que llaman a la API, se omiten; se ejecutan con `uv run pytest -m live`)
- Lint: `uv run ruff check . && uv run ruff format --check .`
- Tipos: `uv run mypy` (modo estricto sobre `src/`; configurado en `pyproject.toml`)
- Menú interactivo: `uv run est01` (sin argumentos, en una terminal); los comandos con argumentos funcionan igual
- Evaluar una nota: `uv run est01 analizar-nota NOTA-028` (modelo en vivo si hay `OPENAI_API_KEY` en `.env` o en el entorno; si no, respuestas grabadas). Forzar con `--openai` o `--grabadas`
- Evaluación completa: `uv run est01 evaluar-asistente`
- Volver a grabar las respuestas del modelo: `uv run est01 grabar-respuestas` (requiere clave)
- Registrar respuesta del médico: `uv run est01 registrar-respuesta NOTA-010 visto`

## Reglas del proyecto

- TDD: test que falla → implementación mínima → test pasa → commit.
- El LLM solo **extrae hechos** con índice de oración. Criterios y decisión viven en código puro (`core/criteria.py`, `core/decision.py`).
- Capas: `core` (reglas puras) ← `extraction` / `infra` ← `app` ← `evaluation` ← `cli`. `core` no importa otras capas y solo `extraction/openai_extractor.py` importa `openai`. Lo verifica `tests/test_architecture.py`.
- Nunca enviar texto sin pasar por `core.privacy.redact` a un modelo externo. Ninguna salida contiene datos personales: solo `PAC-###`.
- La fecha de referencia es `REFERENCE_DATE` de `config.py` (2026-12-16). Nunca usar la fecha del sistema para criterios.
- Ante la duda, `sin_info` → `revisar`. Un candidato nunca puede quedar como `no_candidato` por falta de datos.
- No modificar `data/`: es el paquete oficial.
- Código y tests en inglés; textos para personas y documentación en español; commits en español.
