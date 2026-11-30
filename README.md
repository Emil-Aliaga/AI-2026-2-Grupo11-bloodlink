# BLOODLINK IA — Equipo 11 · Agentes Inteligentes 2026-2

**Problema y usuarios.** Bancos de sangre y áreas logísticas de hospitales peruanos deben coordinar inventario limitado y perecible con solicitudes de distinta prioridad y plazo. BLOODLINK es un **simulador académico con datos sintéticos**; no valida compatibilidad transfusional ni decide prioridades clínicas.

**Demo:** https://ai-2026-2-grupo11-bloodlinkia-dzlswkgqeeww5bzyaiaj7x.streamlit.app/ · **Repositorio:** https://github.com/Emil-Aliaga/AI-2026-2-Grupo11-bloodlink

**Parte 1 — Tres estrategias.** FIFO (base: primera solicitud disponible); Objetivos (prioridad y plazo); Utilidad (prioridad, urgencia, vencimiento, distancia y stock). Inventario asignado por FEFO; cada estrategia recibe el mismo escenario.

**Parte 2 — Dos técnicas del bloque.** **MLP (64–32 neuronas)** para estimar riesgo de no atender a tiempo bajo FIFO, comparada con árbol de decisión; y **K-Means** para agrupar perfiles logísticos de hospitales, con selección de K por Silhouette y visualización PCA. Además, un agente experimental usa la puntuación MLP para ordenar solicitudes **dentro de la misma prioridad**.

**Resultados de referencia (30 corridas, semillas 8000–8029; % P1 a tiempo = métrica principal):**

| Estrategia | P1 a tiempo | Desperdicio promedio | CPU promedio | Corridas |
|---|---:|---:|---:|---:|
| FIFO | 23.75 % | 24.20 u. | 0.47 ms | 30 |
| Objetivos | 59.71 % | 24.17 u. | 0.51 ms | 30 |
| Utilidad | 61.91 % | **19.10 u.** | 2.94 ms | 30 |
| Agente + MLP | **62.18 %** | 24.13 u. | 1.20 ms | 30 |

**Validación del bloque 2:** MLP: 8 400 registros sintéticos (semillas 5000–5069), 52 semillas de entrenamiento y 18 de prueba; F1 **0.800** y AUC **0.882**. K-Means: 1 400 perfiles; **K=3**, Silhouette **0.252**. El resultado MLP supera a Utilidad solo **0.27 puntos porcentuales** en esta muestra: no se ha demostrado superioridad estadística ni validez clínica.

**Cómo ejecutarlo:** `python -m pip install -r requirements.txt`; `python -m streamlit run app.py`. Pruebas: `python tests_smoke.py`, `python tests_scenarios.py`, `python tests_learning.py`, `python tests_ml_dispatch.py`. En la pestaña 4, entrenar y luego comparar cuatro estrategias. Las métricas pueden variar con las semillas y parámetros.

**Uso de IA generativa:** ChatGPT ayudó a generar/refinar código de simulación, escenarios, MLP, K-Means, interfaz, documentación y pruebas; el equipo debe revisar, reproducir y poder explicar las decisiones implementadas. **Funciones clave:** `simulate_strategy` en `simulation.py`; `train_delay_models` y `train_hospital_clusters` en `learning.py`; `run_dispatch_evaluation` en `ml_dispatch.py`.

**Integrantes actuales y roles declarados:** Jhonn Eusebio — simulación y FEFO; Emil Aliaga — métricas y agentes. **Antes de entregar:** comprobar los commits propios verificables de ambos integrantes (historial de GitHub).

**Fuentes del contexto:** [Minsa — donación](https://www.gob.pe/institucion/minsa/noticias/1156362-tu-gesto-puede-hacer-la-diferencia-solo-el-1-36-de-la-poblacion-en-el-peru-ha-donado-sangre).
