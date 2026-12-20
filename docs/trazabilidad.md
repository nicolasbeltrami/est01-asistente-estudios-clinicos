# Trazabilidad de requisitos

Cada regla de negocio (R) y criterio de aceptación (CA) del enunciado, con dónde se cumple y cómo se comprueba. Las pruebas se ejecutan con `uv run pytest`; la evaluación, con `uv run est01 evaluar-asistente`.

## Reglas de negocio

| Req. | Qué exige | Dónde se cumple | Cómo se comprueba |
|---|---|---|---|
| R1 | Criterios de EST-01 (edad 40–75, diagnóstico ≥ 1 año, HbA1c 7,5–10; exclusiones: embarazo, VFG < 30, insulina, otro estudio en 6 meses) | `core/criteria.py` | `tests/test_criteria.py`: bordes de cada rango, tipo 1, mes límite, mujer ≤ 50 y > 50 |
| R2 | Por criterio: cumple / no cumple / sin información, con la frase de la nota | `core/criteria.py` (`evaluate`) | `tests/test_criteria.py`, `tests/test_pipeline.py`, salida de `est01 analizar-nota` |
| R3 | Toda cita aparece literalmente en la nota | La cita es la oración original elegida por índice (`core/criteria.py`, `core/sentences.py`) | `tests/test_sentences.py` (oraciones literales); `evaluar-asistente` verifica las citas en las 85 notas (0 violaciones) |
| R4 | Resultado: posible candidato / no candidato / revisar | `core/decision.py` | `tests/test_decision.py`: coincide con las 30 etiquetas oficiales |
| R5 | Ante la duda, revisar; un candidato etiquetado nunca queda como no candidato | `sin_info` → `revisar` (`core/decision.py`); fallo del extractor → `revisar` (`app/pipeline.py`); valores o fechas imposibles → `sin_info` (`core/criteria.py`, D29) | 0 candidatos perdidos en las 30 notas oficiales (`results/metrics.md`; `evaluar-asistente` falla si ese número no es 0). Límite: la validación solo detecta lo imposible (ver README) |
| R6 | Datos personales ocultos antes de procesar; ni en la salida ni en lo enviado al modelo | `core/privacy.py`, aplicado en `app/pipeline.py` | `tests/test_privacy.py` (10 notas con datos personales, RUT con formatos), `tests/test_pipeline.py` y `tests/test_openai_extractor.py` (lo que recibe el extractor), `tests/test_recorded.py` (las grabaciones no los contienen) |
| R7 | Aviso ≤ 60 palabras con PAC-###; qué criterios se cumplen y cuáles faltan; registro de visto / aceptó / descartó | `core/notice.py`, `infra/response_log.py`, comando `registrar-respuesta` | `tests/test_notice.py`, `tests/test_response_log.py`, `tests/test_cli.py` |
| R8 | Métrica justificada sobre las 30 notas etiquetadas, comparada con una regla simple; costo por nota | `evaluation/metrics.py`, `evaluation/baseline.py` | `results/metrics.md` (las tablas también se muestran en la terminal al evaluar), sección «Resultados» del README; `tests/test_evaluation.py`, `tests/test_baseline.py` |

## Criterios de aceptación

| CA | Qué exige | Evidencia |
|---|---|---|
| CA1 | De las 30 notas etiquetadas, ninguno de los 10 candidatos queda como no candidato | `results/metrics.md`: «Candidatos perdidos: 0»; el comando `evaluar-asistente` devuelve error si no es 0 |
| CA2 | Todas las citas aparecen literalmente en su nota | Verificación automática en `evaluar-asistente` (0 citas no literales); `tests/test_evaluation.py` comprueba que detecta una cita alterada |
| CA3 | Ningún dato personal en la salida ni en lo enviado al modelo | `tests/test_pipeline.py::test_extractor_never_receives_personal_data` (10 notas), `tests/test_openai_extractor.py::test_payload_sent_to_openai_has_no_personal_data`, verificación en `evaluar-asistente` (0 notas expuestas) |
| CA4 | Nota sin HbA1c → ese criterio «sin información» y el paciente en «revisar» | `tests/test_recorded.py::test_ca4_…` (respuesta grabada del modelo, NOTA-025) y `tests/test_live_acceptance.py::test_ca4_…` (modelo en vivo) |
| CA5 | Nota con insulina → exclusión cumplida con su frase y paciente «no candidato» | `tests/test_recorded.py::test_ca5_…` (NOTA-028) y `tests/test_live_acceptance.py::test_ca5_…` |
| CA6 | Aviso de 60 palabras o menos, sin datos personales | `tests/test_notice.py` (peor caso), verificación en `evaluar-asistente` (avisos y datos personales) |
| CA7 | README con la métrica del asistente, la de la regla simple y 3 errores explicados | README, secciones «Resultados» y «Errores explicados» |

## Puntos «Suma si…»

| Punto | Estado |
|---|---|
| Codificar el diagnóstico con CIE-10 (E11) | Hecho: `core/icd10.py`, visible en `est01 analizar-nota` como «E11 (diabetes mellitus tipo 2)» (`tests/test_icd10.py`). Solo la diabetes tipo 2, que es el único código del paquete, y solo si la oración del diagnóstico es válida (D30) |
| Análisis de errores por criterio | Hecho: acierto por criterio y desacuerdos en `results/` |
| Notas ambiguas, abreviadas o con negaciones | Hecho: 12 notas de prueba y 13 notas difíciles |
| Funciona sin servicios pagados | **Parcial**: el modo sin clave reproduce las respuestas grabadas; no hay modelo gratuito que procese notas nuevas |
