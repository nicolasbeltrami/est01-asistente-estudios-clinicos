# Asistente EST-01: aviso al médico de un posible candidato — Diseño

Fecha: 2026-12-17 · Estado: aprobado para planificación

## 1. Objetivo

Construir un asistente que lea una nota clínica ficticia, evalúe cada criterio del estudio EST-01 con la frase textual que lo respalda, clasifique a la persona como `candidato`, `no_candidato` o `revisar`, genere un aviso breve para el médico tratante y registre su respuesta. La decisión final siempre es de una persona.

Fuente de verdad: enunciado del Problema 3 (reglas R1–R8, criterios CA1–CA7) y el paquete `03_estudios_clinicos/`. No se agregan requisitos fuera de ese material.

## 2. Requisitos y cómo se cubren

| Req. | Resumen | Dónde se cubre |
|---|---|---|
| R1 | Criterios del estudio EST-01 | `criteria.py` (§6) |
| R2 | Por criterio: cumple / no cumple / sin información, con cita textual | `criteria.py`, `sentences.py` (§5, §6) |
| R3 | Toda cita aparece literalmente en la nota | Cita = oración original seleccionada por índice (§5) + verificación en evaluación (§10) |
| R4 | Resultado candidato / no candidato / revisar | `decision.py` (§7) |
| R5 | Ante la duda, revisar; un candidato nunca queda como no candidato | §6 reglas de borde, §7, fallo del extractor → revisar (§8) |
| R6 | Datos personales ocultos antes de procesar; nunca en la salida ni en lo enviado al modelo | `privacy.py` (§9) |
| R7 | Aviso ≤60 palabras, solo PAC-###, criterios cumplidos y faltantes; registro visto / aceptó / descartó | `notice.py`, `response_log.py` (§11) |
| R8 | Métrica justificada contra 30 notas etiquetadas, comparada con regla simple; costo por nota si hay servicio pagado | `evaluation.py`, `baseline.py` (§10) |
| CA1–CA7 | Criterios de aceptación | Tests y evaluación (§12, §10) |

## 3. Decisiones

| # | Decisión | Motivo |
|---|---|---|
| D1 | El LLM **extrae hechos** (valores + índice de oración); el **código decide** criterios y resultado | Reglas testeables con TDD; aritmética de fechas exacta; citas literales por construcción |
| D2 | Interfaz de línea de comandos (CLI) | El enunciado acepta notebook, CLI o API; la CLI es reproducible, testeable y encaja con el registro de R7 |
| D3 | Proveedor: OpenAI. Se informa costo por nota (R8) | Requisito mínimo; el modo sin servicios pagados queda fuera por ahora (§14) |
| D4 | Interfaz `Extractor` desacoplada del proveedor | Tests sin red ni costo; el sistema no queda amarrado a un proveedor |
| D5 | Si el extractor falla, todos los criterios quedan `sin_info` y el resultado es `revisar`, con motivo registrado | R5: ante la duda, revisar. Sin respaldo silencioso |
| D6 | Fecha de referencia fija `2026-12-16` (constante, nunca la fecha del sistema) | Indicada en `criterios_EST-01.md` y `ejemplos_aceptacion.json` |
| D7 | Diferencias de fecha en meses; el mes exacto del límite queda `sin_info` | Las notas solo traen mes y año; con ese dato no se puede decidir el borde (R5) |
| D8 | El sexo biológico se toma de la columna `sexo_biologico_codigo`, no del LLM | Dato estructurado del paquete (Norma Técnica N°231) |
| D9 | El aviso se genera con plantilla, no con el LLM | CA6 (≤60 palabras, sin datos personales) se cumple por construcción |
| D10 | Notas de prueba propias (10–15), marcadas y separadas del dataset oficial; métricas reportadas aparte | "Suma si: prueba con notas ambiguas, abreviadas o con negaciones"; aportan errores reales para CA7 |
| D11 | Código y tests en inglés; valores del dominio como vienen en los datos (`cumple`, `no_cumple`, `sin_info`, `no_aplica`); documentación en español | Convención del proyecto; fidelidad a las etiquetas |
| D12 | Si solo se conoce el año, se evalúa el rango completo de meses posibles y se decide solo cuando todos dan lo mismo | Evita inventar un mes que la nota no trae |
| D13 | Una oración con datos enmascarados nunca se cita; el criterio queda `sin_info` | La privacidad (R6) prima; una cita alterada no sería literal (R3) |
| D14 | Segundo conjunto propio de 13 notas difíciles, separado y reportado aparte | Buscar fallos reales del asistente; las notas oficiales son casi idénticas entre sí |

## 4. Arquitectura

```
est01/
├─ pyproject.toml        uv · pytest · ruff
├─ AGENTS.md             instrucciones para agentes de código
├─ README.md             cómo correr, arquitectura, resultados, límites, privacidad, costo
├─ docs/decisions.md     registro de decisiones
├─ data/                 paquete oficial, sin cambios
├─ tests/fixtures/       notas de prueba y notas difíciles propias (con etiqueta)
├─ results/              métricas y errores generados por la evaluación
└─ src/est01/
   ├─ cli.py             comandos
   ├─ config.py          fecha de referencia, modelo por defecto, precios, paralelismo
   ├─ core/              reglas puras (sin red ni archivos)
   │   ├─ domain.py      estados, resultados, criterios, Note y Label
   │   ├─ facts.py       modelo de hechos
   │   ├─ criteria.py    hechos → estado por criterio + cita
   │   ├─ decision.py    estados → resultado
   │   ├─ notice.py      aviso al médico
   │   ├─ privacy.py     oculta datos personales
   │   └─ sentences.py   nota → oraciones numeradas
   ├─ extraction/
   │   ├─ base.py        contrato Extractor
   │   └─ openai_extractor.py  implementación OpenAI
   ├─ app/pipeline.py    evaluación de una nota y de todas en paralelo
   ├─ infra/             data.py (CSV) · response_log.py (JSONL)
   └─ evaluation/        metrics.py · baseline.py (regla simple)
```

Solo `extraction/openai_extractor.py` accede a la red. El resto es código puro.

## 5. Flujo por nota

1. **Privacidad**: `privacy.redact(texto)` → texto sin datos personales (§9).
2. **Oraciones**: `sentences.split(texto_redactado)` → lista indexada. Cada oración es subcadena literal de la nota original.
3. **Extracción**: `Extractor.extract(oraciones)` → `Facts`. Al modelo solo se envía el texto redactado y numerado.
4. **Criterios**: `criteria.evaluate(facts, sexo, oraciones)` → 7 `CriterionResult` (estado + cita). La cita es la oración original del índice informado; `None` si el estado es `sin_info`.
5. **Decisión**: `decision.decide(resultados)` → `candidato` / `no_candidato` / `revisar`.
6. **Aviso**: `notice.build(...)` solo para `candidato` y `revisar`.

### Modelo `Facts` (cada campo con `sentence: int | None`)

| Campo | Valores |
|---|---|
| `age` | entero o `None` |
| `diabetes_type` | `1`, `2` o `None` |
| `diagnosis` | año y mes, o `None` |
| `hba1c` | decimal (%) o `None` |
| `egfr` | decimal (mL/min) o `None` |
| `insulin` | `uses`, `does_not_use` o `None` |
| `pregnancy` | `pregnant`, `not_pregnant` o `None` |
| `other_study` | `active`, `ended` (con año y mes si existen), `none` o `None` |

Reglas de extracción que se le indican al modelo (de `criterios_EST-01.md`):
- `insulin = does_not_use` si la nota lo dice ("Sin insulina", "No usa insulina") o si hay lista de medicamentos sin insulina.
- La glicemia en ayunas no es HbA1c.
- Si un dato no aparece, el campo es `None`. No se infiere.

## 6. Reglas por criterio

Referencia: `REF = 2026-12`. `meses(a, m) = (2026·12 + 12) − (a·12 + m)`.

| Criterio | Tipo | `cumple` | `no_cumple` | `sin_info` | `no_aplica` |
|---|---|---|---|---|---|
| Edad | inclusión | 40 ≤ edad ≤ 75 | fuera de rango | sin edad | — |
| Diagnóstico | inclusión | tipo 2 y meses > 12 | tipo 1, o tipo 2 y meses < 12 | sin tipo; tipo 2 sin fecha; meses = 12 | — |
| HbA1c | inclusión | 7,5 ≤ valor ≤ 10,0 | fuera de rango | sin valor | — |
| Embarazo | exclusión | `pregnant` | `not_pregnant` | mujer ≤ 50 años sin dato | hombre, o edad > 50 |
| Insuficiencia renal grave | exclusión | VFG < 30 | VFG ≥ 30 | sin VFG | — |
| Insulina | exclusión | `uses` | `does_not_use` | sin dato | — |
| Otro estudio (6 meses) | exclusión | `active`; o `ended` y meses < 6 | `none`; o `ended` y meses > 6 | sin dato; `ended` sin fecha; meses = 6 | — |

Si el sexo es mujer y la edad es desconocida, el criterio de embarazo se evalúa como aplicable (no se asume `no_aplica`).

Para `no_aplica` en embarazo, la cita es la oración que contiene sexo y edad (por ejemplo, "Paciente hombre de 71 años.").

## 7. Decisión (R4, R5)

En este orden:
1. Alguna inclusión `no_cumple` o alguna exclusión `cumple` → `no_candidato`.
2. Algún criterio `sin_info` → `revisar`.
3. En otro caso → `candidato`.

`no_aplica` no excluye.

## 8. Errores

- Fallo del extractor (sin clave, red, respuesta inválida, índice de oración fuera de rango): todos los criterios `sin_info`, resultado `revisar`, motivo registrado en la salida.
- Respuesta del modelo sin índice de oración para un valor: ese criterio queda `sin_info`.
- Un índice inválido nunca produce una cita: se descarta el valor.

## 9. Privacidad (R6, CA3)

1. Se elimina la oración que empieza con "Datos de contacto" (en el paquete, los 10 casos están ahí).
2. Segunda capa: regex de teléfono, correo y RUT sobre todo el texto; cada coincidencia se reemplaza por un marcador (`[TELEFONO]`, `[CORREO]`, `[RUT]`).
3. La salida usa solo `paciente_id` (PAC-###), nunca texto con datos personales.

## 10. Evaluación (R8, CA1, CA2, CA7)

Sistemas comparados: **asistente (OpenAI)** vs **regla simple**. Conjuntos: **30 notas etiquetadas** (métrica oficial), **12 notas de prueba propias** y **13 notas difíciles propias** (reportadas aparte).

Métricas, en orden de importancia:
1. **Candidatos perdidos** (etiqueta `candidato` → salida `no_candidato`): debe ser 0 (CA1; error más grave según R5).
2. **Recall de candidatos.**
3. **Acierto por criterio**: 30 × 7 = 210 comparaciones, con desglose por criterio.
4. **Matriz de confusión** 3 × 3 del resultado.
5. **Tasa de `revisar`**: carga para el médico; evita que "todo a revisar" parezca perfecto.

Verificaciones automáticas: todas las citas literales (CA2); sin datos personales en salida ni en lo enviado al modelo (CA3); avisos ≤60 palabras (CA6).

Costo: tokens informados por la API × precio vigente del modelo elegido, promedio por nota.

Salidas: `results/metrics.md` (tabla comparativa) y `results/errors.md` (3 errores explicados, CA7).

### Regla simple (`baseline.py`)

- Exclusiones: si aparece la palabra clave en una oración sin «sin» o «no» antes de ella → `cumple`; si no → `no_cumple`. Palabras: "insulina", "embarazo", "estudio"; renal: "VFG" con número < 30.
- Inclusiones: primer número después de la palabra clave ("años", "HbA1c") contra el rango; "tipo 2" presente → diagnóstico `cumple`. Si la palabra no aparece → `sin_info`.
- Misma lógica de decisión (§7).

La negación mínima evita que frases como «Sin insulina» descarten a todos los candidatos; más allá de eso, no se ajusta.

## 11. Aviso y registro (R7, CA6)

Aviso (plantilla), solo para `candidato` y `revisar`, ejemplo:

> EST-01 · PAC-310 podría ser candidato. Cumple: edad, diagnóstico, HbA1c; sin exclusiones detectadas. Falta información: ninguna. Revise la evidencia antes de conversar con el paciente. Este aviso no contacta al paciente.

Validación: ≤60 palabras; contiene solo el identificador PAC-###.

Registro: archivo JSONL de solo agregado con `timestamp`, `nota_id`, `paciente_id`, `medico_id` y `accion` ∈ {`visto`, `acepta_evaluar`, `descarta`}. No se borran ni editan entradas.

### Comandos

| Comando | Qué hace |
|---|---|
| `est01 assess NOTA-xxx` | Criterios con cita, resultado y aviso de una nota |
| `est01 evaluate` | Corre la evaluación completa y escribe `results/` |
| `est01 log NOTA-xxx <accion>` | Registra la respuesta del médico |

## 12. Tests (TDD)

| Módulo | Casos | Red |
|---|---|---|
| `privacy` | Ningún nombre, teléfono ni correo de las 10 notas queda en el texto; RUT inventados (con puntos, guion, K) | No |
| `sentences` | Cada oración es subcadena literal de la nota | No |
| `criteria` | Bordes: edad 39/40/75/76; HbA1c 7,4/7,5/10,0/10,1; VFG 29/30; mujer 50/51; hombre; tipo 1; meses = 12 y = 6 | No |
| `decision` | Tabla completa de prioridades; `no_aplica` no excluye | No |
| `notice` | ≤60 palabras; contiene PAC-###; sin datos personales | No |
| `response_log` | Solo agrega; rechaza acciones inválidas | No |
| `extraction` | Con cliente falso: payload sin datos personales; parseo de respuesta; fallo → `revisar` | No |
| `baseline` | "Sin insulina" → insulina `cumple` (comportamiento esperado de la regla simple) | No |
| CA4 / CA5 | NOTA-025 → HbA1c `sin_info`, `revisar`; NOTA-028 → insulina `cumple`, `no_candidato` | Sí (se omite sin clave) |

## 13. Notas de prueba propias

`tests/fixtures/notas_prueba.csv` (12 notas) y `tests/fixtures/notas_dificiles.csv` (13 notas), escritas para el proyecto, marcadas como propias, con resultado y criterios esperados. Cubren: abreviaturas ("DM2", "HbA1c: 8.4"), negaciones ("s/insulina", "no ha participado"), menciones de terceros ("su madre usa insulina"), meses límite y datos faltantes. No se mezclan con la métrica oficial.

## 14. Fuera de alcance

Del enunciado: entrenar con datos reales, contactar al paciente, interfaz elaborada.

Por decisión del proyecto, para evaluar al final si hay tiempo:
- Modo sin servicios pagados (modelo local vía la interfaz `Extractor`).
- Codificación CIE-10 (E11) en la salida.

## 15. Decisiones tomadas en la implementación

- Modelo: `gpt-6-luna` (precio oficial al 2026-12-17: US$ 0,10 / 0,50 por millón de tokens de entrada / salida), configurable con `EST01_MODEL`.
- Datos copiados a `data/` sin cambios (byte a byte).
- La regla simple ignora palabras clave precedidas por «sin» o «no» en la misma oración (§10).
- Limitación conocida y aceptada: el modelo de hechos guarda un valor por dato; no representa contradicciones ni duraciones relativas. Se documenta en el README.
