# Asistente EST-01

Asistente que lee una nota clínica, la compara con los criterios del estudio ficticio EST-01 y avisa al médico tratante cuando la persona podría ser candidata, mostrando la frase exacta de la nota que respalda cada criterio. **La decisión siempre es de una persona.** Todos los datos son ficticios.

## Cómo ejecutar

Requisito: [uv](https://docs.astral.sh/uv/). Después de clonar el repositorio:

```bash
uv sync
```

### Sin clave de API (respuestas grabadas)

No necesitas cuenta ni clave. El repositorio incluye las **respuestas reales** que dio el modelo a las 85 notas (`recordings/respuestas_modelo.jsonl`) y el sistema las reproduce. Es el modo simulado que acepta R8: los resultados son exactamente los de `results/`, pero **no es una llamada en vivo**; la salida lo indica siempre en la línea «Fuente de extracción».

```bash
uv run est01 analizar-nota NOTA-028            # una nota, con su evidencia
uv run est01 evaluar-asistente                 # evaluación completa → results/ (segundos)
uv run est01 registrar-respuesta NOTA-010 visto  # registra qué hizo el médico con el aviso
uv run pytest                                  # pruebas (las que usan la API real se omiten)
uv run ruff check . && uv run mypy             # estilo y tipos (mypy en modo estricto)
```

Sin un `.env` con clave, estos comandos usan solas las respuestas grabadas. Si tienes una clave configurada y quieres usar las grabadas igual, agrega `--grabadas`.


Una nota que no esté entre las 85 grabadas no tiene respuesta de modelo, así que queda en «revisar» con el motivo. Para evaluar notas nuevas hace falta la clave.

### Con clave de API (modelo en vivo)

1. Crea una clave en [platform.openai.com](https://platform.openai.com/api-keys) (requiere saldo prepago; una evaluación completa cuesta unos US$ 0,02).
2. Copia el archivo de ejemplo y completa la clave: `cp .env.example .env`.
3. Ejecuta los mismos comandos. El programa lee el `.env` solo, sin opciones extra:

```bash
uv run est01 analizar-nota NOTA-028          # con clave en .env usa el modelo en vivo
uv run est01 evaluar-asistente                 # ~40 s: 85 llamadas, 8 a la vez
uv run pytest -m live                 # CA4 y CA5 contra la API real
```

Qué fuente se usa:

| Comando | Fuente |
|---|---|
| `est01 analizar-nota NOTA-028` | Modelo en vivo si hay clave (en `.env` o en el entorno); si no, respuestas grabadas |
| `est01 analizar-nota NOTA-028 --openai` | Fuerza el modelo en vivo (sin clave, la nota queda en «revisar» con el motivo) |
| `est01 analizar-nota NOTA-028 --grabadas` | Fuerza las respuestas grabadas, aunque haya clave |

**Menú interactivo.** `uv run est01` sin argumentos abre un menú: cada opción explica en una línea qué hace, pide los datos que necesita (por ejemplo el número de nota, `28` o `NOTA-028`) y pide confirmar antes de evaluar o regrabar. Ejecuta los mismos comandos de abajo. Fuera de una terminal interactiva, `est01` sin argumentos sigue pidiendo un comando.

Las mismas opciones valen para `evaluar-asistente`. La salida siempre termina con la línea «Fuente de extracción».

- Un archivo de datos ilegible o mal formado, o una ruta de salida sin permisos, termina con «Error: …» en una línea y código 2, sin traceback.
- `evaluar-asistente` termina con error (código 1) si se pierde algún candidato, falla una verificación automática o alguna nota no pudo procesarse; siempre imprime cuántas notas fallaron en la extracción. Muestra una barra de avance mientras procesa, luego en la terminal una tabla por conjunto (asistente frente a la regla simple) y el costo por nota, y escribe los reportes completos en la carpeta `results/` del repo clonado (la última línea de la salida muestra la ruta completa en tu equipo); con `--salida CARPETA` los escribe en otra. Con clave usa el modelo en vivo, por lo que los números pueden variar un poco respecto de los guardados; para regenerar exactamente los guardados usa `est01 evaluar-asistente --grabadas`.
- Si `OPENAI_API_KEY` ya está definida en tu terminal, esa variable tiene prioridad sobre el `.env`; si es distinta, el programa avisa.
- Las notas de prueba propias se evalúan con `analizar-nota PRUEBA-01 --conjunto prueba` y las difíciles con `--conjunto dificil`.
- `uv run est01 grabar-respuestas` vuelve a grabar las respuestas del modelo (sobrescribe `recordings/`).
- Los resultados con el modelo en vivo pueden diferir un poco de los guardados: el modelo no es determinista (ver «Límites»).

## Cómo funciona

1. **Privacidad**: se elimina la frase «Datos de contacto…» y se enmascaran correos, RUT y teléfonos restantes.
2. **Oraciones**: la nota se separa en oraciones numeradas.
3. **Extracción**: el modelo (OpenAI, salida estructurada) devuelve **hechos** —edad, HbA1c, uso de insulina, etc.— y el número de la oración que los respalda. No decide nada. Si el modelo falla, no responde en 60 segundos o una respuesta grabada no calza con el esquema, la nota queda en «revisar» con el motivo.
4. **Criterios**: el código aplica las reglas del estudio con la fecha de referencia fija 16-12-2026. La cita es la oración original de la nota, así que es literal por construcción. Antes de aplicar cada regla se comprueba que el dato sea posible (por ejemplo, una HbA1c de 64 % o un mes 13 no lo son): si no, el criterio queda en «sin información». Sin una oración de respaldo válida, tampoco hay conclusión.
5. **Codificación**: si el diagnóstico es diabetes tipo 2 y tiene su oración de respaldo, se informa su código CIE-10, **E11**, el único que define el paquete; otros tipos quedan «no codificado».
6. **Decisión**: `no_candidato` si alguna inclusión no se cumple o alguna exclusión se cumple; `candidato` solo si todas las inclusiones se cumplen y toda exclusión está descartada; en cualquier otro caso, `revisar`.
7. **Aviso**: para `candidato` y `revisar` se genera, con una plantilla, un aviso de máximo 60 palabras que usa solo el código `PAC-###`.

Ejemplo real (`est01 analizar-nota NOTA-028`):

```
NOTA-028 · PAC-328 · resultado: no_candidato
┏━━━━━━━━━━━━━━┳━━━━━━━━━━━┳━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃ Criterio     ┃ Estado    ┃ Evidencia en la nota                                                  ┃
┡━━━━━━━━━━━━━━╇━━━━━━━━━━━╇━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┩
│ edad         │ cumple    │ "Paciente mujer de 50 años."                                          │
│ diagnostico  │ cumple    │ "Antecedentes: Diabetes mellitus tipo 2 diagnosticada en septiembre   │
│              │           │ de 2019, hipertensión arterial."                                      │
│ hba1c        │ cumple    │ "Exámenes recientes: HbA1c 7,9 %, colesterol LDL 122 mg/dL."          │
│ embarazo     │ no_cumple │ "Test de embarazo negativo."                                          │
│ renal        │ no_cumple │ "Función renal: creatinina 1,1 mg/dL, VFG estimada 73 mL/min."        │
│ insulina     │ cumple    │ "Medicamentos: metformina 850 mg cada 12 horas, insulina glargina 20  │
│              │           │ UI cada noche, losartán 50 mg diarios."                               │
│ otro_estudio │ no_cumple │ "No participa en otros estudios clínicos."                            │
└──────────────┴───────────┴───────────────────────────────────────────────────────────────────────┘
Diagnóstico (CIE-10): E11 (diabetes mellitus tipo 2)
Aviso al médico: —
Fuente de extracción: respuestas grabadas de gpt-6-luna (no es una llamada en vivo)
```

**Cómo leer los estados.** Siguen la convención del paquete de datos (`criterios_EST-01.md`):

- En las **inclusiones** (edad, diagnóstico, HbA1c), `cumple` es lo favorable: el paciente cumple el requisito.
- En las **exclusiones** (embarazo, función renal, insulina, otro estudio), `cumple` significa que **la exclusión se da**, y eso deja al paciente fuera. En el ejemplo, `insulina cumple` quiere decir que usa insulina, y `embarazo no_cumple`, que no está embarazada.
- `sin_info` es distinto de `no_cumple`: el dato no está en la nota, y el caso pasa a `revisar`.
- En la terminal, el color sigue el efecto sobre el paciente: verde es favorable, rojo es lo que lo deja fuera (`insulina cumple` sale en rojo), amarillo es `sin_info`. La palabra del estado no cambia.

Un candidato recibe un aviso como este (`NOTA-010`):

> EST-01 · PAC-310 podría ser candidato. Cumple: edad, diagnóstico, HbA1c. Sin exclusiones detectadas. Revise la evidencia antes de conversar con el paciente. Este aviso no contacta al paciente.

## Arquitectura

El sistema se organiza en capas con **puertos y adaptadores**. La idea central: el núcleo de reglas es código puro que no sabe que existe OpenAI, y el modelo se enchufa desde afuera a través de un contrato (`Extractor`). Así las reglas se prueban sin red ni costo, y el proveedor se puede cambiar sin tocarlas.

```mermaid
flowchart TD
    CLI["cli.py<br/>comandos: analizar-nota · evaluar-asistente · registrar-respuesta · grabar-respuestas"]
    APP["app/<br/>pipeline: une los pasos para una nota<br/>recording: graba las respuestas del modelo"]
    EVAL["evaluation/<br/>métricas · regla simple · evaluación completa y reportes"]
    INFRA["infra/<br/>lee CSV · registro de respuestas"]
    CORE["core/<br/>reglas puras: criterios · decisión · aviso · privacidad"]
    PORT["extraction/base.py<br/>contrato Extractor"]
    ADAPTER["extraction/openai_extractor.py<br/>único código que habla con OpenAI"]

    CLI --> APP
    CLI --> EVAL
    CLI --> INFRA
    EVAL --> APP
    EVAL --> INFRA
    EVAL --> PORT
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
| `app/` | `pipeline`, `recording` | Evaluar una nota, o todas en paralelo; grabar las respuestas del modelo |
| `infra/` | `data`, `response_log` | Leer los CSV y guardar la respuesta del médico |
| `evaluation/` | `metrics`, `baseline`, `runner` | Métricas, regla simple de comparación, reportes y la evaluación completa |
| `cli.py`, `menu.py`, `config.py` | | Comandos, menú interactivo y salida por consola; constantes (fecha de referencia, modelo, precios) |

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

**Reglas de dependencia verificadas por tests** (`tests/test_architecture.py`, que también entiende los imports relativos): `core` no importa a ninguna otra capa; `extraction` e `infra` solo dependen de `core`; `app` usa `core` y `extraction`; `evaluation` usa todas las anteriores; nadie importa `cli.py`; `config.py` no depende de ninguna capa; y solo `openai_extractor.py` importa `openai`. Si alguien rompe una regla, el test falla.

**Calidad.** Más de 300 pruebas (`uv run pytest`), `ruff` y `mypy` en modo estricto sobre `src/`.

**Por qué sin un framework de orquestación.** El flujo es una única llamada estructurada por nota. Para eso bastan el SDK de OpenAI y [pydantic](https://docs.pydantic.dev) (que define la forma de los hechos y obliga al modelo a respetarla). Un framework como LangChain aporta valor con cadenas de varios pasos, agentes o varios proveedores; aquí agregaría una dependencia y una capa sin ventaja, y el contrato `Extractor` ya cubre el cambio de proveedor. Es un criterio de diseño y no se midió contra una alternativa con framework.

**Concurrencia.** La evaluación procesa varias notas a la vez (8 llamadas simultáneas), porque casi todo el tiempo se va en esperar la red. Con 85 notas baja de unos 5 minutos a unos 40 segundos y los resultados son idénticos. Cada nota es independiente, por lo que no hay estado compartido.

## Resultados

Detalle completo en [`results/metrics.md`](results/metrics.md) y [`results/errors.md`](results/errors.md). Modelo `gpt-6-luna`, fecha de referencia 16-12-2026. Estos resultados salen de las respuestas grabadas del modelo y se reproducen sin clave con `est01 evaluar-asistente`; un test comprueba que `results/` se regenera idéntico. La comparación es contra una regla simple de palabras clave (ver [Decisiones](docs/decisions.md), D14).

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
| Acierto por criterio (promedio de 7) | 96,7 % | 78,0 % |
| Tasa de «revisar» | 30,8 % | 7,7 % |

Las notas de prueba y las difíciles, con sus etiquetas, fueron escritas para este proyecto (`tests/fixtures/`), por lo que **no son una validación independiente**.

**Por qué esta métrica.** El error más grave según la regla R5 es dejar fuera a una persona que sí podría participar, así que la métrica principal es el número de candidatos perdidos y debe ser 0. Solo con eso, enviar todo a «revisar» parecería perfecto; por eso se reporta también la **tasa de «revisar»** (la carga para el médico), el recall y el acierto por criterio, con matriz de confusión completa.

**Verificaciones automáticas** (en las 85 notas): 0 citas no literales (CA2), 0 notas con datos personales en la salida o en lo enviado al modelo (CA3), 0 avisos de más de 60 palabras (CA6). Dos corridas completas en vivo sobre las primeras 72 notas dieron resultados idénticos; en las 13 notas difíciles hubo diferencias entre corridas (ver «Errores explicados»).

## Errores explicados

En las 30 notas oficiales y en las 12 de prueba el asistente no tuvo errores. En las 13 notas difíciles tuvo tres errores reproducibles, todos de la misma familia: datos que el modelo de hechos no puede representar. Ninguno dejó a un candidato como «no candidato».

1. **DIFICIL-03: no detectó una contradicción.** La nota dice «diagnosticada en 2016» y más adelante «el diagnóstico fue hace 5 meses». El asistente tomó 2016, marcó el diagnóstico como «cumple» y la nota como candidato; lo correcto era «revisar». El modelo de hechos guarda un solo diagnóstico y no puede expresar que la nota se contradice. Es el error más delicado: el sistema mostró más seguridad de la que correspondía. Mitigación posible: pedir al modelo una marca de «datos contradictorios» y mandar esa nota a «revisar».
2. **DIFICIL-12: duración relativa.** «Diagnosticada hace 14 meses» equivale a octubre de 2025, que cumple el criterio de un año. El esquema solo acepta año y mes, y al modelo se le pide no calcular, así que el criterio quedó en «sin información» y la nota en «revisar» en vez de candidato. Falla en la dirección segura.
3. **DIFICIL-13: duración relativa en la exclusión.** «Terminó su participación en el estudio XYZ-12 hace 2 meses» debía marcar la exclusión como cumplida y dar «no candidato». Quedó en «sin información» y «revisar». También falla en la dirección segura.

Los errores 2 y 3 son consecuencia directa de la decisión D1: el modelo extrae datos y el código calcula. La contrapartida es que el modelo nunca inventa una fecha. Los tres confirman que la decisión final debe ser de una persona: los tres casos llegan al médico con la cita literal de la nota a la vista.

**Error intermitente (DIFICIL-05).** La nota trae «HbA1c 64 mmol/mol», una unidad distinta de la del estudio (%). Lo correcto es «sin información» y «revisar». A veces el modelo toma 64 como si fuera un porcentaje, marca el criterio como «no cumple» y la nota como «no candidato», cuando 64 mmol/mol equivale a unos 8,0 %, que está dentro del rango. Es un error en la dirección insegura: una persona que podría ser candidata queda descartada. Repetí esa nota 20 veces contra el modelo en vivo: **19 respuestas correctas y 1 incorrecta (5 %)**. La respuesta guardada en `recordings/` es una de las correctas, así que este error no aparece en `results/`, pero sí apareció en una corrida de evaluación completa anterior. Después agregué una validación de plausibilidad en `core/criteria.py` (decisión D29): una HbA1c de 64 % es imposible, así que ese criterio queda en «sin información» y la nota va a «revisar». No repetí las 20 corridas en vivo con la validación; lo comprueban los tests con ese valor. Muestra que la salida del modelo no es determinista y que una sola corrida no basta para estimar su comportamiento.

Un error propio de las etiquetas: en la primera versión de DIFICIL-06 etiqueté la edad de una paciente de 38 años como «cumple» (el estudio pide 40 a 75). El asistente acertó y la etiqueta estaba mal. Se corrigió la nota (44 años) para que probara lo que se quería, el embarazo posible, y el cambio quedó en el historial. Muestra que las etiquetas propias pueden contener errores.

La regla simple, en cambio, falla de forma más básica; por ejemplo, en el conjunto oficial:

- **NOTA-032** (candidato → no candidato): «Test de embarazo negativo». La regla solo ignora «sin» o «no» *antes* de la palabra clave; aquí «negativo» viene después y la marca como embarazada.
- **NOTA-035** (candidato → no candidato): «Participó en un estudio que terminó en enero de 2025». La regla ve «estudio» y asume participación vigente.
- **NOTA-019** («revisar» → candidato): no hay línea de medicamentos. La regla entiende «no aparece insulina» como «no usa insulina».

Nota sobre la comparación: la regla simple nunca responde «no aplica» para embarazo, así que su acierto por criterio en ese criterio (3,3 % en las notas oficiales) está penalizado por diseño. Para comparar con justicia conviene mirar el resultado por nota (candidatos perdidos y matriz de confusión).

## Privacidad

- En el paquete, los datos personales (nombre, teléfono, correo) vienen siempre en una frase final «Datos de contacto…». Se elimina completa antes de cualquier procesamiento.
- La frase de contacto se elimina entera aunque el nombre tenga iniciales o títulos («Ana M. Pérez», «Dra.», «Av.»), el rótulo venga en minúsculas o falte la coma.
- Segunda capa: se enmascaran correos, RUT y teléfonos en cualquier parte del texto, incluidos móviles con guion y fijos con +56. Se prueba con RUT con puntos, guion y dígito K.
- Al modelo solo se envía el texto ya redactado y numerado. Una prueba automática captura lo enviado en las 10 notas con datos personales y comprueba que ninguno aparece.
- Una oración que contiene datos enmascarados nunca se cita: el criterio queda en «sin información».
- Las salidas identifican a la persona únicamente con `PAC-###`, y el registro de respuestas del médico rechaza cualquier otro identificador.

## Costo

Modelo `gpt-6-luna`, tarifa estándar de OpenAI al 17-12-2026: US$ 0,10 por millón de tokens de entrada y US$ 0,50 por millón de salida. Costo promedio medido: **US$ 0,000218 por nota** (unos US$ 0,019 por las 85 notas). El modelo se puede cambiar con `EST01_MODEL`.

## Límites

- **Las notas oficiales siguen una plantilla casi fija.** El 100 % del asistente en ese conjunto no permite concluir cómo se comportaría con notas reales, desordenadas o con otro formato.
- **Las notas de prueba y las difíciles, y sus etiquetas, fueron escritas para este proyecto.** Sirven para cubrir casos que el paquete no trae y para encontrar fallos, no como validación independiente. Las difíciles se escribieron para poner a prueba al asistente y ya se conocen sus resultados, por lo que no deben leerse como una estimación de desempeño real.
- **El modelo de hechos tiene un solo valor por dato.** No representa contradicciones ni duraciones relativas («hace 14 meses»); esos casos terminan en «revisar» o, en el peor caso observado (DIFICIL-03), con más seguridad de la debida.
- **La resolución de las fechas es de mes.** Cuando el límite cae exactamente en el mes del umbral (por ejemplo, un diagnóstico de diciembre de 2025), la nota queda en «revisar», porque con mes y año no se puede decidir.
- **La validación de plausibilidad solo detecta lo imposible.** Una HbA1c de 64 % se detecta; una mal extraída pero posible (8,2 en lugar de 7,2) no. Los límites son decisión propia (D29).
- **Se ejecuta desde el repositorio** (`uv run est01 …`). Las rutas a `data/`, `recordings/` y `results/` se calculan desde la ubicación del código, y el paquete oficial de datos no se copia dentro del paquete instalable; una instalación aislada (`uv tool install`) no las encontraría.
- **El criterio de embarazo depende del sexo registrado y de la edad informada en la nota.**
- **Una evaluación con un modelo en vivo no es estrictamente reproducible.** Por eso el repositorio incluye las respuestas grabadas: con ellas los resultados son exactos. En vivo, sobre las 72 notas oficiales y de prueba dos corridas dieron lo mismo, pero DIFICIL-05 falló en 1 de 20 repeticiones, y otro modelo o una versión posterior podrían cambiar los resultados.
- **Sin servicios pagados, solo con respuestas grabadas.** El modo sin clave reproduce las respuestas ya obtenidas; no ejecuta un modelo gratuito sobre notas nuevas. Un modelo local no está implementado, aunque la interfaz `Extractor` permitiría agregarlo.
- **Los datos personales se eliminan por su ubicación y formato.** Se quita la frase «Datos de contacto» y se enmascaran correos, RUT y teléfonos. Un nombre escrito en otra parte de la nota no se detectaría. Los formatos que cubren las pruebas son los de D31 (la lista de abreviaturas es corta: `Dr.`, `Dra.`, `Sr.`, `Sra.`, `Av.`); una variante que no esté ahí podría pasar.
- **CIE-10 solo para la diabetes tipo 2 (E11).** Es el único código que define el paquete; la diabetes tipo 1 y otros diagnósticos se informan como «no codificado».

## Decisiones y trazabilidad

- [docs/decisions.md](docs/decisions.md): decisiones de diseño y su motivo.
- [docs/trazabilidad.md](docs/trazabilidad.md): cada regla de negocio y criterio de aceptación del enunciado, con dónde se cumple y cómo se comprueba.
