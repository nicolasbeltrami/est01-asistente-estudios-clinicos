# Decisiones del proyecto

| # | Decisión | Motivo |
|---|---|---|
| D1 | El modelo extrae hechos (valor + número de oración); el código decide criterios y resultado | Reglas verificables con tests; fechas exactas; citas literales por construcción |
| D2 | Interfaz de línea de comandos | El enunciado acepta notebook, CLI o API; la CLI es reproducible y encaja con el registro de respuestas |
| D3 | Proveedor OpenAI, modelo `gpt-6-luna` (configurable con `EST01_MODEL`) | Modelo más económico de la lista de precios oficial al 17-12-2026; costo por nota informado según R8 |
| D4 | Interfaz `Extractor` independiente del proveedor | Tests sin red ni costo; el resto del sistema no depende de OpenAI |
| D5 | Si la extracción falla, la nota queda en «revisar» con el motivo | R5: ante la duda, revisar. Nunca se usa un respaldo silencioso |
| D6 | Fecha de referencia fija 2026-12-16 | Indicada en el paquete; los resultados no cambian según el día de ejecución |
| D7 | Fechas en meses; el mes exacto del límite queda «sin información» | Las notas solo traen mes y año; con eso no se puede decidir el borde (R5) |
| D8 | Si solo se conoce el año, se evalúa el rango completo de meses posibles | Se decide solo cuando todos los meses posibles dan el mismo resultado |
| D9 | El sexo se toma de la columna `sexo_biologico_codigo` | Dato estructurado según la Norma Técnica N°231 |
| D10 | El aviso se arma con una plantilla | Garantiza ≤60 palabras y que solo aparezca el código PAC-### (CA6) |
| D11 | Primero se elimina la frase «Datos de contacto»; luego se enmascaran correos, RUT y teléfonos | En el paquete los datos personales están en esa frase; la segunda capa cubre otros formatos |
| D12 | Una oración con datos enmascarados nunca se cita; el criterio queda «sin información» | La privacidad (R6) prima; una cita alterada no sería literal (R3) |
| D13 | Dos conjuntos propios, separados del dataset oficial y reportados aparte: 12 notas de prueba y 13 notas difíciles | Cubren abreviaturas, negaciones, bordes y casos pensados para encontrar fallos; las notas oficiales son casi idénticas entre sí |
| D14 | La regla simple busca palabras clave e ignora las que tienen «sin» o «no» antes, en la misma oración | Es la comparación que pide R8; sin esa negación mínima descartaría a todos los candidatos por frases como «Sin insulina» y la comparación no mostraría nada |
| D15 | Métrica principal: candidatos perdidos (debe ser 0), luego recall, acierto por criterio y tasa de «revisar» | El peor error según R5 es descartar a un candidato; la tasa de «revisar» evita que derivar todo parezca perfecto |
| D16 | Los datos oficiales en `data/` se conservan byte a byte (sin conversión de saltos de línea) | El paquete es la fuente de verdad y no se modifica |
| D17 | Capas con puertos y adaptadores: `core`, `extraction`, `app`, `infra`, `evaluation` | El núcleo de reglas queda independiente del proveedor y de los archivos; se prueba sin red |
| D18 | Las reglas de dependencia entre capas se verifican con un test | Evita que la arquitectura se degrade sin que nadie lo note |
| D19 | Sin framework de orquestación (por ejemplo LangChain); SDK de OpenAI + pydantic | El flujo es una sola llamada estructurada; un framework añadiría complejidad sin ventaja |
| D20 | La evaluación corre las notas en paralelo (8 llamadas simultáneas) | La espera es de red; baja de ~5 minutos a ~40 segundos sin cambiar los resultados |
| D21 | Modo grabado: las respuestas reales del modelo se guardan en `recordings/` y se reproducen cuando no hay clave | R8 acepta un modelo simulado; así cualquiera reproduce los resultados sin cuenta ni costo |
| D22 | El modo grabado siempre se anuncia («no es una llamada en vivo») y una nota sin grabación va a «revisar» | Coherente con D5: nunca un respaldo silencioso; ante la duda, revisar |
| D23 | Las grabaciones se identifican por un hash del texto ya redactado y solo contienen hechos y conteo de tokens | No guardan texto de las notas ni datos personales |
| D24 | Se codifica con CIE-10 solo la diabetes tipo 2 (E11); lo demás queda «no codificado» | E11 es el único código que define el paquete; no se agregan códigos fuera del material del desafío |
| D25 | La CLI lee el `.env` sola, el proveedor se elige con `--openai` o `--grabadas`, y avisa si el entorno tiene una clave distinta | Menos fricción de uso; evita que una variable antigua del entorno reemplace la clave sin que se note |
| D26 | Las pruebas que llaman a la API real solo corren con `-m live` | Una ejecución normal de `pytest` no debe gastar llamadas ni depender de la red |
| D27 | Los comandos y opciones de la CLI están en español y describen lo que hacen (`analizar-nota`, `evaluar-asistente`, `registrar-respuesta`, `grabar-respuestas`) | Quien evalúa lee en español; `assess` y `evaluate` significaban casi lo mismo y confundían |
| D28 | `analizar-nota` muestra los criterios en una tabla (librería `rich`), sin cortar las citas y con los estados del paquete sin traducir | Más fácil de leer; la cita sigue literal (CA2) y `cumple` / `no_cumple` / `sin_info` coinciden con `etiquetas.csv` y CA5 |
| D29 | `core/criteria.py` valida la plausibilidad de lo extraído (edad 0–130, HbA1c 2–25 %, VFG 0–300, mes 1–12, año entre 1900 y 2026, sin fechas futuras); lo imposible deja ese criterio en `sin_info` | Cumple R5: un valor absurdo del modelo (por ejemplo 64 mmol/mol leído como %) lleva a «revisar» y no a descartar. Los límites son decisión propia, no del paquete; solo detectan lo imposible, no un valor plausible pero erróneo |
| D30 | «Más de 50 años» solo apaga el criterio de embarazo si la oración de la edad es válida y no está redactada; el código E11 solo se emite si la oración del diagnóstico lo está | Ninguna conclusión se apoya en un dato sin cita: sin evidencia, el criterio queda en `sin_info` y no se codifica |
| D31 | `core/privacy.py` tolera variantes de los datos personales: inicial o abreviatura (`Ana M.`, `Av.`, `Dra.`) dentro de «Datos de contacto», el rótulo en minúsculas, teléfonos con guiones o fijos con +56, y nombre sin coma en el detector de fugas | El paquete oficial usa un solo formato; si otras notas varían, el nombre o el teléfono no deben llegar al modelo. Es endurecimiento, no un requisito nuevo |
| D32 | `decide` solo devuelve `candidato` con evidencia positiva (todas las inclusiones en `cumple` y toda exclusión en `no_cumple` o `no_aplica`); cualquier otra combinación sin exclusión cumplida ni inclusión fallida va a `revisar` | Ante un estado inesperado el sistema no afirma un candidato: es la regla de ante la duda, revisar (R5) |
| D33 | La fuente de extracción desconocida lanza `ValueError`; una grabación que no coincide con el esquema es un `ExtractionError` (nota a «revisar»); un archivo de grabaciones ilegible deja el extractor como no disponible; la grabación se escribe con archivo temporal y reemplazo; las llamadas al modelo vencen a los 60 s | D5 y R5: cualquier fallo del extractor termina en «revisar» con el motivo, sin trazas y sin dejar la ejecución colgada ni un archivo a medias |
| D34 | `evaluar-asistente` siempre informa cuántas notas fallaron en la extracción y termina con error si hay alguna; `run_checks` también exige cita en todo criterio decidido, sin marcadores de redacción, y busca datos personales en el mensaje de error; la fecha de referencia sale de `REFERENCE_DATE` | Una evaluación donde todo cae en «revisar» por una falla técnica no debe verse como un éxito; y los chequeos comprueban de punta a punta lo que el código ya garantiza por construcción |
