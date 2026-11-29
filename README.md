# BLOODLINK + IA | Equipo 11

**Demo pública:** https://ai-2026-2-grupo11-bloodlinkia-dzlswkgqeeww5bzyaiaj7x.streamlit.app/

## Problema real
En el Perú, bancos de sangre y hospitales deben coordinar un recurso limitado y perecible para atender emergencias, cirugías, tratamientos oncológicos y otras necesidades transfusionales. El Minsa informó que en 2024 se recolectaron **481 232 unidades de sangre** y que solo **20 %** provinieron de donación voluntaria. BLOODLINK IA simula la distribución de stock limitado entre hospitales con solicitudes de distinta prioridad y plazo.

El problema lo enfrentan los **equipos de bancos de sangre, servicios de hemoterapia y responsables logísticos hospitalarios**. Las prioridades **P1/P2/P3** son datos sintéticos ya asignados por el hospital; BLOODLINK no realiza diagnóstico ni triage clínico.

## Parte 1
- **FIFO (modo base):** atiende por orden de llegada.
- **Agente basado en objetivos:** prioriza P1 y luego el plazo más próximo.
- **Agente basado en utilidad:** evalúa prioridad, urgencia, vencimiento, distancia e impacto sobre stock.

Las tres estrategias reciben el mismo escenario, usan stock por **FEFO** y no utilizan lotes vencidos.

**Métrica principal:** % de solicitudes P1 atendidas dentro del plazo.  
**Métricas secundarias:** solicitudes atendidas, tiempo medio de entrega, desperdicio, distancia y tiempo de cómputo.

| Técnica | P1 a tiempo | Atendidas | Desperdicio | CPU prom. | Corridas |
|---|---:|---:|---:|---:|---:|
| FIFO (base) | 31.49% | 78.56% | 23.63 u. | 0.44 ms | 30 |
| Objetivos | **71.59%** | 78.22% | 23.67 u. | 0.42 ms | 30 |
| Utilidad | 68.67% | **80.33%** | **18.77 u.** | 1.70 ms | 30 |

Resultados de referencia: semillas 2026–2055, 30 solicitudes por escenario y 30 % de P1.

## Parte 2 — Técnicas del Bloque 2 (versión experimental)
- **Deep Learning / MLP de dos capas (64 y 32 neuronas):** estima el riesgo sintético de que FIFO no atienda una solicitud a tiempo. Se compara con un árbol de decisión; muestra F1, Recall, AUC y matriz de confusión. Datos de entrenamiento y prueba separados **por semilla**.
- **K-Means:** agrupa perfiles de hospitales simulados por volumen solicitado, participación P1, plazo y distancia. Compara K=2, 3, 4 y 5 mediante Silhouette. Visualiza todos los perfiles en un plano PCA 2D con grupos coloreados y centroides, y destaca por separado los cinco hospitales del escenario actual. PCA solo es una proyección de visualización: K-Means sigue operando sobre cinco atributos estandarizados.
- **Uso:** nueva pestaña «4 · Aprendizaje automático» → «Entrenar y evaluar modelos».
- **Límite:** las técnicas son exploratorias, no alteran los agentes del Avance 1, no usan datos clínicos y no prueban mejoras logísticas reales. Pruebas: `python tests_learning.py`.

## Extensión experimental: despacho asistido por MLP
Tras entrenar la MLP en la pestaña 4, aparece el apartado **«¿Mejora la logística si el agente utiliza la MLP?»**. Se compara un cuarto algoritmo contra FIFO, Objetivos y Utilidad en **30 escenarios nuevos**, por defecto semillas 8000–8029; las 40 semillas usadas para entrenar/validar la MLP son 5000–5039. Cada estrategia recibe las mismas solicitudes y el mismo stock.

La cuarta estrategia respeta las prioridades P1/P2/P3 asignadas por los hospitales y, dentro de cada prioridad, atiende primero la solicitud **disponible y factible** con mayor puntuación de riesgo de retraso estimada por la MLP. No ve solicitudes futuras, y el banco seleccionado es el factible más cercano. El resultado se compara mediante **% P1 a tiempo**, cobertura, desperdicio y distancia; un resultado negativo frente a Objetivos significa que el nuevo agente rindió peor.

**Advertencia metodológica:** la MLP se entrena para predecir resultados de FIFO, no el efecto causal de modificar la política. La mejora logística no está garantizada. Los datos son sintéticos, la compatibilidad por tipo está simplificada y la solución **no es adecuada para decisiones reales de salud**.

**Prueba adicional:** `python tests_ml_dispatch.py`. Este módulo todavía es experimental y no altera los agentes originales.

## Ejecución, IA y roles
**Local:** `pip install -r requirements.txt` → `streamlit run app.py`  
**Tecnología:** Python + Streamlit + pandas + matplotlib.

**IA generativa:** se utilizó como apoyo para estructurar código, documentación y pruebas. El equipo revisó y modificó la simulación, FEFO, control de vencimiento, agentes, métricas y comparación experimental.

**Roles:** Jhonn Eusebio — simulación y stock/FEFO · Emil Aliaga — Métricas y agentes · Gianpiere Maqui — agentes y experimentación.

**Fuentes:** [Minsa — donación de sangre en el Perú](https://www.gob.pe/institucion/minsa/noticias/1156362-tu-gesto-puede-hacer-la-diferencia-solo-el-1-36-de-la-poblacion-en-el-peru-ha-donado-sangre) · [Minsa — campaña para hospitales de Lima y Callao](https://www.gob.pe/institucion/minsa/noticias/1346703-minsa-recauda-218-unidades-de-sangre-para-654-pacientes-en-campana-conjunta-con-la-atu).
