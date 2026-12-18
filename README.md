# Asistente EST-01

Asistente que lee una nota clínica, la compara con los criterios del estudio ficticio EST-01 y avisa al médico tratante cuando la persona podría ser candidata, mostrando la frase exacta de la nota que respalda cada criterio. **La decisión siempre es de una persona.** Todos los datos son ficticios.

## Cómo ejecutar

Requisitos: [uv](https://docs.astral.sh/uv/) y una clave de OpenAI para la extracción.

```bash
uv sync
cp .env.example .env              # completar OPENAI_API_KEY
uv run --env-file .env est01 assess NOTA-028        # una nota, con su evidencia
uv run --env-file .env est01 evaluate               # evaluación completa → results/ (~40 s)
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

## Arquitectura

El sistema se organiza en capas con **puertos y adaptadores**. La idea central: el núcleo de reglas es código puro que no sabe que existe OpenAI, y el modelo se enchufa desde afuera a través de un contrato (`Extractor`). Así las reglas se prueban sin red ni costo, y el proveedor se puede cambiar sin tocarlas.

```mermaid
flowchart TD
    CLI["cli.py<br/>comandos: assess · evaluate · log"]
    APP["app/pipeline.py<br/>une los pasos para una nota"]
    EVAL["evaluation/<br/>métricas · regla simple · reportes"]
    INFRA["infra/<br/>lee CSV · registro de respuestas"]
    CORE["core/<br/>reglas puras: criterios · decisión · aviso · privacidad"]
    PORT["extraction/base.py<br/>contrato Extractor"]
    ADAPTER["extraction/openai_extractor.py<br/>único código que habla con OpenAI"]

    CLI --> APP
    CLI --> EVAL
    CLI --> INFRA
    EVAL --> APP
    EVAL --> INFRA
    APP --> CORE
    APP --> PORT
    ADAPTER -. implementa .-> PORT
    PORT --> CORE
    INFRA --> CORE
```

Las flechas indican «depende de». El núcleo (`core/`) no depende de nada del proyecto, y nadie fuera de `openai_extractor.py` importa la librería de OpenAI.

| Carpeta | Contenido | Para qué sirve |
|---|---|---|
| `core/` | `domain`, `criteria`, `decision`, `notice`, `privacy`, `sentences`, `facts` | Reglas del estudio y vocabulario. Sin red ni archivos |
| `extraction/` | `base` (contrato), `openai_extractor` (adaptador) | Obtener los hechos de una nota |
| `app/` | `pipeline` | Evaluar una nota, o todas en paralelo |
| `infra/` | `data`, `response_log` | Leer los CSV y guardar la respuesta del médico |
| `evaluation/` | `metrics`, `baseline` | Métricas, regla simple de comparación y reportes |
| `cli.py`, `config.py` | | Comandos y constantes (fecha de referencia, modelo, precios) |

**Flujo de una nota:**

```mermaid
flowchart LR
    N["Nota clínica"] --> P["Ocultar datos<br/>personales"]
    P --> S["Separar en<br/>oraciones [0] [1] …"]
    S --> E["Modelo extrae hechos<br/>+ nº de oración"]
    E --> C["Código aplica los<br/>criterios y cita la oración"]
    C --> D["Decisión:<br/>candidato · no candidato · revisar"]
    D --> A["Aviso al médico<br/>(plantilla, ≤ 60 palabras)"]
```

**Reglas de dependencia verificadas por tests** (`tests/test_architecture.py`): `core` no importa a ninguna otra capa; `extraction` e `infra` solo dependen de `core`; solo `openai_extractor.py` importa `openai`. Si alguien rompe una regla, el test falla.

**Por qué sin un framework de orquestación.** El flujo es una única llamada estructurada por nota. Para eso bastan el SDK de OpenAI y [pydantic](https://docs.pydantic.dev) (que define la forma de los hechos y obliga al modelo a respetarla). Un framework como LangChain aporta valor con cadenas de varios pasos, agentes o varios proveedores; aquí agregaría una dependencia y una capa sin ventaja, y el contrato `Extractor` ya cubre el cambio de proveedor. Es un criterio de diseño y no se midió contra una alternativa con framework.

**Concurrencia.** La evaluación procesa varias notas a la vez (8 llamadas simultáneas), porque casi todo el tiempo se va en esperar la red. Con 85 notas baja de unos 5 minutos a unos 40 segundos y los resultados son idénticos. Cada nota es independiente, por lo que no hay estado compartido.

## Resultados

Detalle completo en [`results/metrics.md`](results/metrics.md) y [`results/errors.md`](results/errors.md). Modelo `gpt-6-luna`, fecha de referencia 16-12-2026. La comparación es contra una regla simple de palabras clave (ver [Decisiones](docs/decisions.md), D14).

**30 notas etiquetadas del paquete oficial**

| Métrica | Asistente | Regla simple |
|---|---|---|
| Candidatos perdidos (candidato → no candidato; debe ser 0) | **0** | 5 |
| Recall de candidatos | 100,0 % | 50,0 % |
| Acierto por criterio (promedio de 7) | 100,0 % | 81,9 % |
| Tasa de «revisar» | 20,0 % | 6,7 % |

**12 notas de prueba propias** (abreviaturas, negaciones, menciones de terceros, fechas en el límite): asistente 100,0 % de acierto por criterio y 0 candidatos perdidos; regla simple 70,2 % y 3 candidatos perdidos.

**13 notas difíciles propias** (doble negación, insulina suspendida, contradicciones, dos valores de HbA1c, unidades distintas, duraciones relativas):

| Métrica | Asistente | Regla simple |
|---|---|---|
| Candidatos perdidos | **0** | 1 |
| Recall de candidatos | 80,0 % | 60,0 % |
| Acierto por criterio (promedio de 7) | 95,6 % | 78,0 % |
| Tasa de «revisar» | 23,1 % | 7,7 % |

Las notas de prueba y las difíciles, con sus etiquetas, fueron escritas para este proyecto (`tests/fixtures/`), por lo que **no son una validación independiente**.

**Por qué esta métrica.** El error más grave según la regla R5 es dejar fuera a una persona que sí podría participar, así que la métrica principal es el número de candidatos perdidos y debe ser 0. Solo con eso, enviar todo a «revisar» parecería perfecto; por eso se reporta también la **tasa de «revisar»** (la carga para el médico), el recall y el acierto por criterio, con matriz de confusión completa.

**Verificaciones automáticas** (en las 85 notas): 0 citas no literales (CA2), 0 notas con datos personales en la salida o en lo enviado al modelo (CA3), 0 avisos de más de 60 palabras (CA6). Dos corridas completas sobre las primeras 72 notas dieron resultados idénticos; en las 13 notas difíciles hubo una diferencia entre corridas (ver «Errores explicados»). Los números de esta sección corresponden a la última corrida, guardada en `results/`.

## Errores explicados

En las 30 notas oficiales y en las 12 de prueba el asistente no tuvo errores. En las 13 notas difíciles tuvo tres errores reproducibles, todos de la misma familia: datos que el modelo de hechos no puede representar. Ninguno dejó a un candidato como «no candidato».

1. **DIFICIL-03: no detectó una contradicción.** La nota dice «diagnosticada en 2016» y más adelante «el diagnóstico fue hace 5 meses». El asistente tomó 2016, marcó el diagnóstico como «cumple» y la nota como candidato; lo correcto era «revisar». El modelo de hechos guarda un solo diagnóstico y no puede expresar que la nota se contradice. Es el error más delicado: el sistema mostró más seguridad de la que correspondía. Mitigación posible: pedir al modelo una marca de «datos contradictorios» y mandar esa nota a «revisar».
2. **DIFICIL-12: duración relativa.** «Diagnosticada hace 14 meses» equivale a octubre de 2025, que cumple el criterio de un año. El esquema solo acepta año y mes, y al modelo se le pide no calcular, así que el criterio quedó en «sin información» y la nota en «revisar» en vez de candidato. Falla en la dirección segura.
3. **DIFICIL-13: duración relativa en la exclusión.** «Terminó su participación en el estudio XYZ-12 hace 2 meses» debía marcar la exclusión como cumplida y dar «no candidato». Quedó en «sin información» y «revisar». También falla en la dirección segura.

Los errores 2 y 3 son consecuencia directa de la decisión D1: el modelo extrae datos y el código calcula. La contrapartida es que el modelo nunca inventa una fecha. Los tres confirman que la decisión final debe ser de una persona: los tres casos llegan al médico con la cita literal de la nota a la vista.

**Error no reproducible (DIFICIL-05).** La nota trae «HbA1c 64 mmol/mol», una unidad distinta de la del estudio (%). Lo correcto es «sin información» y «revisar», y en la mayoría de las ejecuciones fue así. En una corrida completa el modelo tomó 64 como si fuera un porcentaje, marcó el criterio como «no cumple» y la nota como «no candidato», cuando 64 mmol/mol equivale a unos 8,0 %, que está dentro del rango. Es un error en la dirección insegura: una persona que podría ser candidata habría quedado descartada. Al repetir la misma nota tres veces el resultado volvió a ser el correcto, lo que muestra que la salida del modelo no es determinista y que una sola corrida no basta para estimar su comportamiento.

Un error propio de las etiquetas: en la primera versión de DIFICIL-06 etiqueté la edad de una paciente de 38 años como «cumple» (el estudio pide 40 a 75). El asistente acertó y la etiqueta estaba mal. Se corrigió la nota (44 años) para que probara lo que se quería, el embarazo posible, y el cambio quedó en el historial. Muestra que las etiquetas propias pueden contener errores.

La regla simple, en cambio, falla de forma más básica; por ejemplo, en el conjunto oficial:

- **NOTA-032** (candidato → no candidato): «Test de embarazo negativo». La regla solo ignora «sin» o «no» *antes* de la palabra clave; aquí «negativo» viene después y la marca como embarazada.
- **NOTA-035** (candidato → no candidato): «Participó en un estudio que terminó en enero de 2025». La regla ve «estudio» y asume participación vigente.
- **NOTA-019** («revisar» → candidato): no hay línea de medicamentos. La regla entiende «no aparece insulina» como «no usa insulina».

Nota sobre la comparación: la regla simple nunca responde «no aplica» para embarazo, así que su acierto por criterio en ese criterio (3,3 % en las notas oficiales) está penalizado por diseño. Para comparar con justicia conviene mirar el resultado por nota (candidatos perdidos y matriz de confusión).

## Privacidad

- En el paquete, los datos personales (nombre, teléfono, correo) vienen siempre en una frase final «Datos de contacto…». Se elimina completa antes de cualquier procesamiento.
- Segunda capa: se enmascaran correos, RUT y teléfonos en cualquier parte del texto. Se prueba con RUT con puntos, guion y dígito K.
- Al modelo solo se envía el texto ya redactado y numerado. Una prueba automática captura lo enviado en las 10 notas con datos personales y comprueba que ninguno aparece.
- Una oración que contiene datos enmascarados nunca se cita: el criterio queda en «sin información».
- Las salidas identifican a la persona únicamente con `PAC-###`.

## Costo

Modelo `gpt-6-luna`, tarifa estándar de OpenAI al 17-12-2026: US$ 0,10 por millón de tokens de entrada y US$ 0,50 por millón de salida. Costo promedio medido: **US$ 0,000218 por nota** (unos US$ 0,019 por las 85 notas). El modelo se puede cambiar con `EST01_MODEL`.

## Límites

- **Las notas oficiales siguen una plantilla casi fija.** El 100 % del asistente en ese conjunto no permite concluir cómo se comportaría con notas reales, desordenadas o con otro formato.
- **Las notas de prueba y las difíciles, y sus etiquetas, fueron escritas para este proyecto.** Sirven para cubrir casos que el paquete no trae y para encontrar fallos, no como validación independiente. Las difíciles se escribieron para poner a prueba al asistente y ya se conocen sus resultados, por lo que no deben leerse como una estimación de desempeño real.
- **El modelo de hechos tiene un solo valor por dato.** No representa contradicciones ni duraciones relativas («hace 14 meses»); esos casos terminan en «revisar» o, en el peor caso observado (DIFICIL-03), con más seguridad de la debida.
- **La resolución de las fechas es de mes.** Cuando el límite cae exactamente en el mes del umbral (por ejemplo, un diagnóstico de diciembre de 2025), la nota queda en «revisar», porque con mes y año no se puede decidir.
- **El criterio de embarazo depende del sexo registrado y de la edad informada en la nota.**
- **Una evaluación con un modelo remoto no es estrictamente reproducible.** Sobre las 72 notas oficiales y de prueba dos corridas dieron lo mismo, pero en las notas difíciles una corrida difirió de otra (DIFICIL-05), y otro modelo o una versión posterior podrían cambiar los resultados.
- No se contempla el modo sin servicios pagados (modelo local). La interfaz `Extractor` permitiría agregarlo.

## Decisiones

Ver [docs/decisions.md](docs/decisions.md).
