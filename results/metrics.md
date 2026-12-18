# Resultados de la evaluación

Modelo: `gpt-6-luna` · Referencia: 2026-12-16

## Notas etiquetadas oficiales (30)

| Métrica | Asistente | Regla simple |
|---|---|---|
| Candidatos perdidos (debe ser 0) | 0 | 5 |
| Recall de candidatos | 100,0 % | 50,0 % |
| Acierto por criterio (promedio) | 100,0 % | 81,9 % |
| Tasa de «revisar» | 20,0 % | 6,7 % |

### Acierto por criterio

| Criterio | Asistente | Regla simple |
|---|---|---|
| edad | 100,0 % | 100,0 % |
| diagnostico | 100,0 % | 86,7 % |
| hba1c | 100,0 % | 100,0 % |
| embarazo | 100,0 % | 3,3 % |
| renal | 100,0 % | 96,7 % |
| insulina | 100,0 % | 96,7 % |
| otro_estudio | 100,0 % | 90,0 % |

### Matriz de confusión: asistente

| Etiqueta \ Predicción | candidato | no_candidato | revisar |
|---|---|---|---|
| candidato | 10 | 0 | 0 |
| no_candidato | 0 | 14 | 0 |
| revisar | 0 | 0 | 6 |

### Matriz de confusión: regla simple

| Etiqueta \ Predicción | candidato | no_candidato | revisar |
|---|---|---|---|
| candidato | 5 | 5 | 0 |
| no_candidato | 1 | 12 | 1 |
| revisar | 5 | 0 | 1 |

## Notas de prueba propias (12)

| Métrica | Asistente | Regla simple |
|---|---|---|
| Candidatos perdidos (debe ser 0) | 0 | 3 |
| Recall de candidatos | 100,0 % | 40,0 % |
| Acierto por criterio (promedio) | 100,0 % | 70,2 % |
| Tasa de «revisar» | 33,3 % | 8,3 % |

### Acierto por criterio

| Criterio | Asistente | Regla simple |
|---|---|---|
| edad | 100,0 % | 100,0 % |
| diagnostico | 100,0 % | 58,3 % |
| hba1c | 100,0 % | 91,7 % |
| embarazo | 100,0 % | 0,0 % |
| renal | 100,0 % | 91,7 % |
| insulina | 100,0 % | 66,7 % |
| otro_estudio | 100,0 % | 83,3 % |

### Matriz de confusión: asistente

| Etiqueta \ Predicción | candidato | no_candidato | revisar |
|---|---|---|---|
| candidato | 5 | 0 | 0 |
| no_candidato | 0 | 3 | 0 |
| revisar | 0 | 0 | 4 |

### Matriz de confusión: regla simple

| Etiqueta \ Predicción | candidato | no_candidato | revisar |
|---|---|---|---|
| candidato | 2 | 3 | 0 |
| no_candidato | 2 | 1 | 0 |
| revisar | 2 | 1 | 1 |

## Verificaciones automáticas

- Citas no literales (CA2): 0
- Notas con datos personales expuestos (CA3): 0
- Avisos de más de 60 palabras (CA6): 0
- Notas con error de extracción (quedan en «revisar»): 0

## Costo

- Costo promedio por nota: US$ 0,000224
