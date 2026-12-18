# Asistente EST-01

Asistente que lee una nota clínica, la compara con los criterios del estudio ficticio EST-01 y avisa al médico tratante cuando la persona podría ser candidata, mostrando la frase exacta de la nota que respalda cada criterio. **La decisión siempre es de una persona.** Todos los datos son ficticios.

## Cómo ejecutar

Requisitos: [uv](https://docs.astral.sh/uv/) y una clave de OpenAI para la extracción.

```bash
uv sync
cp .env.example .env              # completar OPENAI_API_KEY
uv run --env-file .env est01 assess NOTA-028        # una nota, con su evidencia
uv run --env-file .env est01 evaluate               # evaluación completa → results/
uv run est01 log NOTA-010 visto                     # registra la respuesta del médico
uv run pytest                                       # pruebas (las «live» se omiten sin clave)
```

- Las notas de prueba propias se evalúan con `assess PRUEBA-01 --set prueba`.
- Si ya tienes `OPENAI_API_KEY` exportada en tu terminal, esa variable tiene prioridad sobre el `.env`.
- Sin clave el sistema funciona igual, pero toda nota queda en «revisar» y se informa el motivo.
- `uv run --env-file .env pytest -m live` ejecuta los casos CA4 y CA5 contra la API real.

## Cómo funciona

1. **Privacidad**: se elimina la frase «Datos de contacto…» y se enmascaran correos, RUT y teléfonos restantes.
2. **Oraciones**: la nota se separa en oraciones numeradas.
3. **Extracción**: el modelo (OpenAI, salida estructurada) devuelve **hechos** —edad, HbA1c, uso de insulina, etc.— y el número de la oración que los respalda. No decide nada.
4. **Criterios**: el código aplica las reglas del estudio con la fecha de referencia fija 16-12-2026. La cita es la oración original de la nota, así que es literal por construcción.
5. **Decisión**: `no_candidato` si alguna inclusión no se cumple o alguna exclusión se cumple; si no, `revisar` si falta información; si no, `candidato`.
6. **Aviso**: para `candidato` y `revisar` se genera, con una plantilla, un aviso de máximo 60 palabras que usa solo el código `PAC-###`.

Ejemplo real (`est01 assess NOTA-028`):

```
NOTA-028 · PAC-328 · resultado: no_candidato
  edad          cumple     "Paciente mujer de 50 años."
  diagnostico   cumple     "Antecedentes: Diabetes mellitus tipo 2 diagnosticada en septiembre de 2019, hipertensión arterial."
  hba1c         cumple     "Exámenes recientes: HbA1c 7,9 %, colesterol LDL 122 mg/dL."
  embarazo      no_cumple  "Test de embarazo negativo."
  renal         no_cumple  "Función renal: creatinina 1,1 mg/dL, VFG estimada 73 mL/min."
  insulina      cumple     "Medicamentos: metformina 850 mg cada 12 horas, insulina glargina 20 UI cada noche, losartán 50 mg diarios."
  otro_estudio  no_cumple  "No participa en otros estudios clínicos."
Aviso al médico: —
```

Para las exclusiones, «cumple» significa que la exclusión se da (aquí, la persona usa insulina). Un candidato recibe un aviso como este (`NOTA-010`):

> EST-01 · PAC-310 podría ser candidato. Cumple: edad, diagnóstico, HbA1c. Sin exclusiones detectadas. Revise la evidencia antes de conversar con el paciente. Este aviso no contacta al paciente.

## Resultados

Detalle completo en [`results/metrics.md`](results/metrics.md) y [`results/errors.md`](results/errors.md). Modelo `gpt-6-luna`, fecha de referencia 16-12-2026. La comparación es contra una regla simple de palabras clave (ver [Decisiones](docs/decisions.md), D14).

**30 notas etiquetadas del paquete oficial**

| Métrica | Asistente | Regla simple |
|---|---|---|
| Candidatos perdidos (candidato → no candidato; debe ser 0) | **0** | 5 |
| Recall de candidatos | 100,0 % | 50,0 % |
| Acierto por criterio (promedio de 7) | 100,0 % | 81,9 % |
| Tasa de «revisar» | 20,0 % | 6,7 % |

**12 notas de prueba propias** (abreviaturas, negaciones, menciones de terceros, fechas en el límite): asistente 100,0 % de acierto por criterio y 0 candidatos perdidos; regla simple 70,2 % y 3 candidatos perdidos. Estas notas y sus etiquetas fueron escritas para este proyecto (`tests/fixtures/`), por lo que **no son una validación independiente**.

**Por qué esta métrica.** El error más grave según la regla R5 es dejar fuera a una persona que sí podría participar, así que la métrica principal es el número de candidatos perdidos y debe ser 0. Solo con eso, enviar todo a «revisar» parecería perfecto; por eso se reporta también la **tasa de «revisar»** (la carga para el médico), el recall y el acierto por criterio, con matriz de confusión completa.

**Verificaciones automáticas** (en las 72 notas): 0 citas no literales (CA2), 0 notas con datos personales en la salida o en lo enviado al modelo (CA3), 0 avisos de más de 60 palabras (CA6). Dos corridas completas dieron resultados idénticos.

## Errores explicados

El asistente no tuvo errores en ninguno de los dos conjuntos, así que no hay fallos suyos que explicar. Los tres errores siguientes son de la regla simple y muestran qué aporta el asistente:

1. **NOTA-032, candidato clasificado como no candidato.** La nota dice «Test de embarazo negativo». La regla busca «embarazo» y solo descarta la palabra si «sin» o «no» aparece *antes*; aquí «negativo» viene *después*, y la marca como embarazada. El asistente entiende la frase completa y la registra como «no cumple».
2. **NOTA-035, candidato clasificado como no candidato.** La nota dice «Participó en un estudio que terminó en enero de 2025». La regla ve «estudio» y asume participación vigente. El asistente extrae que el estudio terminó y la regla de código calcula que fue hace más de 6 meses.
3. **NOTA-019, «revisar» clasificada como candidato.** La nota no tiene línea de medicamentos. La regla entiende «no aparece insulina» como «no usa insulina»; el asistente lo deja en «sin información» y la nota va a «revisar», que es lo que exige R5.

Un cuarto punto sobre la comparación: la regla simple nunca responde «no aplica» para embarazo, así que su acierto por criterio en ese criterio (3,3 %) está penalizado por diseño. Para comparar con justicia conviene mirar el resultado por nota (candidatos perdidos y matriz de confusión).

## Privacidad

- En el paquete, los datos personales (nombre, teléfono, correo) vienen siempre en una frase final «Datos de contacto…». Se elimina completa antes de cualquier procesamiento.
- Segunda capa: se enmascaran correos, RUT y teléfonos en cualquier parte del texto. Se prueba con RUT con puntos, guion y dígito K.
- Al modelo solo se envía el texto ya redactado y numerado. Una prueba automática captura lo enviado en las 10 notas con datos personales y comprueba que ninguno aparece.
- Una oración que contiene datos enmascarados nunca se cita: el criterio queda en «sin información».
- Las salidas identifican a la persona únicamente con `PAC-###`.

## Costo

Modelo `gpt-6-luna`, tarifa estándar de OpenAI al 17-12-2026: US$ 0,10 por millón de tokens de entrada y US$ 0,50 por millón de salida. Costo promedio medido: **US$ 0,000224 por nota** (unos US$ 0,016 por las 72 notas). El modelo se puede cambiar con `EST01_MODEL`.

## Límites

- **Las notas oficiales siguen una plantilla casi fija.** El 100 % del asistente en ese conjunto no permite concluir cómo se comportaría con notas reales, desordenadas o con otro formato.
- **Las 12 notas de prueba y sus etiquetas fueron escritas para este proyecto.** Sirven para cubrir casos que el paquete no trae, no como validación independiente.
- **La resolución de las fechas es de mes.** Cuando el límite cae exactamente en el mes del umbral (por ejemplo, un diagnóstico de diciembre de 2025), la nota queda en «revisar», porque con mes y año no se puede decidir.
- **El criterio de embarazo depende del sexo registrado y de la edad informada en la nota.**
- **Una evaluación con un modelo remoto no es estrictamente reproducible.** Aquí dos corridas dieron lo mismo, pero otro modelo o una versión posterior podrían cambiar resultados.
- No se contempla el modo sin servicios pagados (modelo local). La interfaz `Extractor` permitiría agregarlo.

## Decisiones

Ver [docs/decisions.md](docs/decisions.md).
