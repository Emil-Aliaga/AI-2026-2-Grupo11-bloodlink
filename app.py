from __future__ import annotations

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from experiments import compare_one_scenario, run_experiment
from learning import (
    FEATURES, generate_dataset, train_delay_models, train_hospital_clusters,
    request_feature_rows, cluster_current_hospitals,
)
from ml_dispatch import run_dispatch_evaluation
from simulation import request_table, scenario_stock_table
from scenarios import SCENARIOS, build_scenario

st.set_page_config(page_title="Bloodlink + IA", page_icon="🩸", layout="wide")

st.title("Bloodlink + IA")
st.caption("Proyecto final · Simulador inteligente de distribución logística de sangre")

st.markdown(
    """
**Problema:** distribuir stock limitado de sangre entre hospitales con solicitudes de distinta prioridad,
plazo, distancia y vencimiento.

**Comparación:** **FIFO (base)** → **Objetivos** → **Utilidad**; con **Agente + MLP** como extensión experimental.
"""
)

with st.sidebar:
    st.header("Escenario")
    profile = st.selectbox(
        "Condición logística",
        options=list(SCENARIOS),
        format_func=lambda name: SCENARIOS[name]["name"],
    )
    st.caption(SCENARIOS[profile]["description"])
    seed = st.number_input("Semilla", min_value=1, max_value=999999, value=2026, step=1)
    n_requests = st.slider("Solicitudes", 12, 60, 30, 1)
    p1_ratio = st.slider("Proporción P1", 0.10, 0.70, 0.30, 0.05)

    st.header("Agente de utilidad")
    w_priority = st.slider("Peso prioridad", 0.0, 1.0, 0.45, 0.05)
    w_urgency = st.slider("Peso urgencia", 0.0, 1.0, 0.25, 0.05)
    w_expiry = st.slider("Peso vencimiento", 0.0, 1.0, 0.15, 0.05)
    w_transport = st.slider("Peso distancia", 0.0, 1.0, 0.10, 0.05)
    w_stock = st.slider("Peso impacto en stock", 0.0, 1.0, 0.05, 0.05)

    weights = {
        "priority": w_priority,
        "urgency": w_urgency,
        "expiry": w_expiry,
        "transport": w_transport,
        "stock": w_stock,
    }

scenario = build_scenario(
    seed=int(seed),
    n_requests=n_requests,
    p1_ratio=p1_ratio,
    profile=profile,
)
comparison, details = compare_one_scenario(scenario, weights)


def draw_map():
    fig, ax = plt.subplots(figsize=(7, 5))
    for bank in scenario.banks:
        ax.scatter(bank.x, bank.y, marker="s", s=140)
        ax.text(bank.x + 0.25, bank.y + 0.25, bank.bank_id, fontsize=9)
    for hospital in scenario.hospitals:
        ax.scatter(hospital.x, hospital.y, marker="o", s=100)
        ax.text(hospital.x + 0.25, hospital.y + 0.25, hospital.hospital_id, fontsize=9)
    ax.set_xlim(0, 20)
    ax.set_ylim(0, 20)
    ax.set_xlabel("X (km simulados)")
    ax.set_ylabel("Y (km simulados)")
    ax.set_title("Red logística simulada")
    ax.grid(alpha=0.2)
    return fig


def draw_kmeans_pca(clustering: dict, current_hospitals=None):
    """Visualiza K-Means en dos dimensiones; el entrenamiento usa cinco."""
    fig, ax = plt.subplots(figsize=(9.5, 5.5), dpi=110)
    palette = plt.get_cmap("tab10")
    reference = clustering["assigned"]
    centers = clustering["centroids_pca"]

    if current_hospitals is None:
        for group in sorted(reference["Grupo"].unique()):
            points = reference[reference["Grupo"] == group]
            ax.scatter(
                points["PCA_1"], points["PCA_2"],
                color=palette(int(group) - 1), s=30, alpha=0.55,
                label=f"Grupo {group} ({len(points)} perfiles)",
            )
    else:
        ax.scatter(
            reference["PCA_1"], reference["PCA_2"],
            color="#94a3b8", s=20, alpha=0.15,
            label="800 perfiles de referencia" if len(reference) == 800
            else f"{len(reference)} perfiles de referencia",
        )
        for group in sorted(current_hospitals["Grupo"].unique()):
            points = current_hospitals[current_hospitals["Grupo"] == group]
            ax.scatter(
                points["PCA_1"], points["PCA_2"],
                color=palette(int(group) - 1), s=270, marker="*",
                edgecolors="#111827", linewidths=0.7,
                label=f"Hospitales actuales · Grupo {group}",
                zorder=5,
            )
            for point in points.itertuples():
                ax.annotate(
                    point.hospital, (point.PCA_1, point.PCA_2),
                    xytext=(7, 8), textcoords="offset points",
                    fontsize=10, weight="bold", zorder=6,
                )

    for center in centers.itertuples():
        ax.scatter(
            center.PCA_1, center.PCA_2,
            marker="X", s=210, color=palette(int(center.Grupo) - 1),
            edgecolors="#111827", linewidths=1.2, zorder=7,
        )
        ax.annotate(
            f"C{center.Grupo}", (center.PCA_1, center.PCA_2),
            xytext=(7, -15), textcoords="offset points",
            fontsize=9, weight="bold",
        )

    explained = clustering["pca_variance"]
    ax.set_xlabel(f"Componente principal 1 ({explained[0]:.1%} de variación)")
    ax.set_ylabel(f"Componente principal 2 ({explained[1]:.1%} de variación)")
    ax.set_title(
        "Los cinco hospitales en los grupos de K-Means" if current_hospitals is not None
        else "Todos los perfiles simulados y sus centroides",
        fontsize=12, weight="bold",
    )
    ax.grid(alpha=0.16)
    ax.margins(0.14)
    ax.legend(loc="best", fontsize=8, framealpha=0.9)
    fig.tight_layout()
    return fig


def outcome_for_request(df: pd.DataFrame, request_id: str, label: str) -> dict:
    row = df[df["request_id"] == request_id]
    if row.empty:
        return {
            "Estrategia": label,
            "Estado": "—",
            "Llegada (h)": "—",
            "Límite (h)": "—",
            "A tiempo": "—",
        }

    r = row.iloc[0]
    arrival = "—" if pd.isna(r.get("arrival_time_h")) else f"{float(r['arrival_time_h']):.2f}"
    due = "—" if pd.isna(r.get("due_time_h")) else f"{float(r['due_time_h']):.2f}"

    return {
        "Estrategia": label,
        "Estado": r.get("status", "—"),
        "Llegada (h)": arrival,
        "Límite (h)": due,
        "A tiempo": "Sí" if bool(r.get("on_time", False)) else "No",
    }


col1, col2, col3 = st.columns(3)
col1.metric("Modo base", "FIFO")
col2.metric("Técnica 1", "Objetivos")
col3.metric("Técnica 2", "Utilidad")
st.caption("Métrica principal: % de solicitudes P1 atendidas dentro del plazo.")

tab1, tab2, tab3, tab4 = st.tabs(
    ["1 · Escenario", "2 · Comparar", "3 · Experimento", "4 · Aprendizaje automático"]
)

with tab1:
    if profile != "normal":
        st.info(f"Escenario seleccionado: **{SCENARIOS[profile]['name']}**. {SCENARIOS[profile]['description']}")
    if profile == "p1_surge":
        st.caption(f"Probabilidad P1 efectiva: {max(float(p1_ratio), 0.65):.0%}. El porcentaje observado puede variar según la semilla.")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Bancos", len(scenario.banks))
    m2.metric("Hospitales", len(scenario.hospitals))
    m3.metric("Solicitudes", len(scenario.requests))
    p1_count = sum(1 for r in scenario.requests if r.priority == "P1")
    m4.metric("Solicitudes P1", p1_count)

    c1, c2 = st.columns([1, 1])
    with c1:
        st.pyplot(draw_map(), clear_figure=True)
    with c2:
        st.subheader("Stock inicial")
        st.dataframe(
            scenario_stock_table(scenario),
            use_container_width=True,
            height=300,
            hide_index=True,
        )

    st.subheader("Solicitudes")
    st.dataframe(
        request_table(scenario),
        use_container_width=True,
        height=360,
        hide_index=True,
    )

with tab2:
    st.subheader("Resultados del escenario")

    fifo_value = float(
        comparison.loc[comparison["Técnica"] == "FIFO (base)", "p1_on_time_rate"].iloc[0]
    )

    metric_cols = st.columns(3)
    for col, technique in zip(
        metric_cols,
        ["FIFO (base)", "Agente de objetivos", "Agente de utilidad"],
    ):
        row = comparison[comparison["Técnica"] == technique].iloc[0]
        value = float(row["p1_on_time_rate"])
        delta = None if technique == "FIFO (base)" else f"{value - fifo_value:+.2f} pp"
        col.metric(technique, f"{value:.2f}%", delta)

    show = comparison.rename(
        columns={
            "p1_on_time_rate": "P1 a tiempo (%)",
            "served_rate": "Atendidas (%)",
            "avg_delivery_h": "Entrega prom. (h)",
            "wasted_units": "Desperdicio (u.)",
            "total_distance_km": "Distancia (km)",
            "cpu_ms": "CPU (ms)",
        }
    )
    st.dataframe(show, use_container_width=True, hide_index=True)

    if profile != "normal":
        original = build_scenario(
            seed=int(seed), n_requests=n_requests, p1_ratio=p1_ratio, profile="normal"
        )
        normal_comp, _ = compare_one_scenario(original, weights)
        original_metric = normal_comp[["Técnica", "p1_on_time_rate"]].rename(
            columns={"p1_on_time_rate": "Normal (%)"}
        )
        critical_metric = comparison[["Técnica", "p1_on_time_rate"]].rename(
            columns={"p1_on_time_rate": "Crítico (%)"}
        )
        impact = original_metric.merge(critical_metric, on="Técnica")
        impact["Cambio (pp)"] = (impact["Crítico (%)"] - impact["Normal (%)"]).round(2)
        st.subheader("Impacto frente a operación normal")
        st.dataframe(impact, use_container_width=True, hide_index=True)
        st.caption("Comparación hipotética con la misma semilla. En alta demanda P1 también cambia la composición de solicitudes.")

    winner_idx = comparison["p1_on_time_rate"].idxmax()
    winner = comparison.loc[winner_idx, "Técnica"]
    winner_value = float(comparison.loc[winner_idx, "p1_on_time_rate"])
    st.success(f"{winner}: {winner_value:.2f}% de P1 atendidas dentro del plazo.")

    st.divider()
    st.subheader("Caso P1")

    fifo_df = details["fifo"]
    goal_df = details["goal"]
    utility_df = details["utility"]

    critical_ids = []
    for req in scenario.requests:
        if req.priority != "P1":
            continue
        rid = req.request_id
        f = fifo_df[fifo_df["request_id"] == rid]
        g = goal_df[goal_df["request_id"] == rid]
        u = utility_df[utility_df["request_id"] == rid]
        if f.empty or g.empty or u.empty:
            continue

        fifo_on_time = bool(f.iloc[0]["on_time"])
        goal_on_time = bool(g.iloc[0]["on_time"])
        utility_on_time = bool(u.iloc[0]["on_time"])

        if (not fifo_on_time) and (goal_on_time or utility_on_time):
            critical_ids.append(rid)

    if critical_ids:
        critical_id = st.selectbox("Solicitud P1", critical_ids)
        critical_table = pd.DataFrame(
            [
                outcome_for_request(fifo_df, critical_id, "FIFO (base)"),
                outcome_for_request(goal_df, critical_id, "Objetivos"),
                outcome_for_request(utility_df, critical_id, "Utilidad"),
            ]
        )
        st.dataframe(critical_table, use_container_width=True, hide_index=True)
    else:
        st.write("No hay un caso P1 diferencial con los parámetros actuales.")

    st.divider()
    st.subheader("Trazabilidad")

    strategy = st.selectbox(
        "Estrategia",
        ["fifo", "goal", "utility"],
        format_func=lambda x: {
            "fifo": "FIFO (base)",
            "goal": "Agente de objetivos",
            "utility": "Agente de utilidad",
        }[x],
    )

    detail = details[strategy].rename(
        columns={
            "request_id": "Solicitud",
            "hospital_id": "Hospital",
            "blood_type": "Tipo",
            "units": "Unidades",
            "priority": "Prioridad",
            "status": "Estado",
            "bank_id": "Banco",
            "dispatch_time_h": "Despacho_h",
            "arrival_time_h": "Llegada_h",
            "due_time_h": "Límite_h",
            "distance_km": "Dist_km",
            "on_time": "A_tiempo",
            "utility": "Utilidad",
            "decision_reason": "Razón",
        }
    )

    preferred_cols = [
        "Solicitud",
        "Hospital",
        "Tipo",
        "Unidades",
        "Prioridad",
        "Estado",
        "Banco",
        "Despacho_h",
        "Llegada_h",
        "Límite_h",
        "A_tiempo",
        "Dist_km",
        "Utilidad",
        "Razón",
    ]

    st.dataframe(
        detail[[c for c in preferred_cols if c in detail.columns]],
        use_container_width=True,
        height=360,
        hide_index=True,
    )

    if strategy == "utility":
        expl = details["utility"]
        explainable = expl[
            (expl["status"] == "ATENDIDA") & (expl["utility"].notna())
        ].copy()

        if not explainable.empty:
            st.subheader("Descomposición de utilidad")
            explain_id = st.selectbox(
                "Solicitud atendida",
                explainable["request_id"].tolist(),
                key="utility_explain_request",
            )
            r = explainable[explainable["request_id"] == explain_id].iloc[0]

            e1, e2, e3, e4, e5 = st.columns(5)
            e1.metric("Prioridad +", f"{float(r.get('priority_term', 0.0)):.3f}")
            e2.metric("Urgencia +", f"{float(r.get('urgency_term', 0.0)):.3f}")
            e3.metric("Vencimiento +", f"{float(r.get('expiry_term', 0.0)):.3f}")
            e4.metric("Distancia −", f"{float(r.get('transport_penalty', 0.0)):.3f}")
            e5.metric("Stock −", f"{float(r.get('stock_penalty', 0.0)):.3f}")

            st.code(
                "U = prioridad + urgencia + vencimiento - distancia - impacto_stock",
                language="text",
            )
            st.write(
                f"**Utilidad total:** {float(r['utility']):.4f} · "
                f"**Banco:** {r.get('bank_id', '—')}"
            )

with tab3:
    st.subheader("Comparación con varias simulaciones")
    runs = st.slider("Cantidad de simulaciones", 5, 50, 30, 5, key="runs")

    if st.button("Ejecutar experimento", type="primary"):
        with st.spinner("Ejecutando..."):
            summary, raw = run_experiment(
                n_runs=runs,
                base_seed=int(seed),
                n_requests=n_requests,
                p1_ratio=p1_ratio,
                weights=weights,
                profile=profile,
            )

        show_summary = summary.rename(
            columns={
                "p1_on_time_rate": "P1 a tiempo (%)",
                "served_rate": "Atendidas (%)",
                "avg_delivery_h": "Entrega prom. (h)",
                "wasted_units": "Desperdicio prom.",
                "total_distance_km": "Distancia prom. (km)",
                "cpu_ms": "CPU prom. (ms)",
            }
        )

        st.dataframe(show_summary, use_container_width=True, hide_index=True)
        st.bar_chart(
            show_summary.set_index("Técnica")[["P1 a tiempo (%)", "Atendidas (%)"]]
        )

        best_main = show_summary.loc[show_summary["P1 a tiempo (%)"].idxmax()]
        best_waste = show_summary.loc[show_summary["Desperdicio prom."].idxmin()]

        st.success(
            f"{best_main['Técnica']}: {best_main['P1 a tiempo (%)']:.2f}% de P1 a tiempo."
        )
        st.write(
            f"Menor desperdicio: **{best_waste['Técnica']}** "
            f"({best_waste['Desperdicio prom.']:.2f} u.)."
        )

        st.download_button(
            "Descargar resultados CSV",
            raw.to_csv(index=False).encode("utf-8"),
            "bloodlink_experimento.csv",
            "text/csv",
        )


with tab4:
    st.subheader("Aprendizaje profundo (MLP) y K-Means")
    st.caption(
        "Extensión académica del Bloque 2: entrenamiento con simulaciones sintéticas. "
        "Estos modelos NO modifican FIFO, Objetivos ni Utilidad."
    )
    st.markdown(
        "**MLP:** predice el riesgo de que FIFO no atienda a tiempo una solicitud; "
        "se compara contra un árbol de decisión como referencia. "
        "**K-Means:** agrupa perfiles logísticos simulados de hospitales."
    )
    seed_count = st.slider(
        "Semillas independientes para generar datos", 20, 80, 40, step=10, key="ml_seed_count"
    )
    st.caption(
        "Se generan cuatro condiciones por semilla y 30 solicitudes por condición. "
        "La evaluación de la MLP separa entrenamiento y prueba por semilla, no por fila."
    )

    if st.button("Entrenar y evaluar modelos", type="primary", key="ml_train_button"):
        with st.spinner("Generando datos sintéticos, entrenando MLP y agrupando hospitales..."):
            try:
                ml_rows, hospital_rows = generate_dataset(n_seeds=int(seed_count))
                classification = train_delay_models(ml_rows)
                clustering = train_hospital_clusters(hospital_rows)
                st.session_state["aprendizaje_resultados"] = {
                    "clasificacion": classification,
                    "clustering": clustering,
                    "n_registros": len(ml_rows),
                    "n_hospitales": len(hospital_rows),
                    "semillas": int(seed_count),
                }
            except Exception as exc:
                st.error(f"No se pudo completar la evaluación: {exc}")

    if "aprendizaje_resultados" not in st.session_state:
        st.info("Pulsa 'Entrenar y evaluar modelos' para ver las métricas y las agrupaciones.")
    else:
        trained = st.session_state["aprendizaje_resultados"]
        classification = trained["clasificacion"]
        clustering = trained["clustering"]

        st.divider()
        st.subheader("1. Red neuronal multicapa (Deep Learning)")
        a, b, c = st.columns(3)
        a.metric("Registros sintéticos", f"{trained['n_registros']:,}")
        b.metric("Semillas de entrenamiento", classification["train_seeds"])
        c.metric("Semillas de prueba", classification["test_seeds"])
        st.dataframe(classification["metrics"], use_container_width=True, hide_index=True)
        st.caption(
            "La clase positiva es 'riesgo de no ser atendida a tiempo por FIFO' "
            "(incluye solicitudes no atendidas). Los indicadores proceden solo de "
            "semillas de prueba no utilizadas para entrenar."
        )

        st.markdown("**Matriz de confusión — MLP (conjunto de prueba)**")
        st.dataframe(classification["confusion"], use_container_width=True)

        current_requests = request_feature_rows(scenario, profile)
        selected_request = st.selectbox(
            "Explorar riesgo de una solicitud actual",
            current_requests["solicitud"].tolist(),
            key="ml_request",
        )
        selected_features = current_requests.loc[
            current_requests["solicitud"] == selected_request, FEATURES
        ]
        mlp = classification["models"]["MLP profunda (64-32 neuronas)"]
        score = float(mlp.predict_proba(selected_features)[0, 1])
        st.metric("Puntuación de riesgo estimada bajo FIFO", f"{score:.1%}")
        st.caption(
            "Salida NO calibrada de un modelo sintético. No es probabilidad clínica "
            "ni garantía de retraso; en condiciones reales se requerirían datos y validación externa."
        )

        st.divider()
        st.subheader("2. Agrupación logística con K-Means")
        a, b = st.columns(2)
        a.metric("Perfiles de hospital analizados", trained["n_hospitales"])
        b.metric("K con mejor Silhouette", clustering["k"])
        st.dataframe(clustering["evaluation"], use_container_width=True, hide_index=True)
        st.bar_chart(clustering["evaluation"].set_index("K")[["Silhouette"]])
        st.markdown("**Centros descriptivos de los grupos (promedios)**")
        st.dataframe(clustering["summary"], use_container_width=True, hide_index=True)

        st.markdown("**Mapa de los grupos: todos los perfiles y sus centroides**")
        fig_all = draw_kmeans_pca(clustering)
        st.pyplot(fig_all, clear_figure=True, use_container_width=True)
        plt.close(fig_all)
        st.caption(
            "Cada punto representa un perfil de hospital simulado, coloreado por "
            "su grupo. Las X representan los centroides. K-Means utiliza cinco "
            "características estandarizadas; PCA solo proyecta los resultados a "
            "dos dimensiones para visualizarlos. "
            "Los grupos pueden superponerse: el Silhouette actual mide su separación."
        )

        current_hospitals = cluster_current_hospitals(scenario, profile, clustering)
        st.markdown("**Grupos de los cinco hospitales del escenario seleccionado**")
        st.dataframe(
            current_hospitals.drop(
                columns=["semilla", "perfil", "PCA_1", "PCA_2"]
            ),
            use_container_width=True,
            hide_index=True,
        )
        fig_current = draw_kmeans_pca(clustering, current_hospitals)
        st.pyplot(fig_current, clear_figure=True, use_container_width=True)
        plt.close(fig_current)
        st.caption(
            "Las estrellas representan H1–H5; los puntos grises son perfiles "
            "de referencia y las X, centroides. Los grupos solo resumen "
            "características logísticas de escenarios sintéticos. Se calculan "
            "retrospectivamente y NO determinan despachos ni prioridades clínicas."
        )

        st.divider()
        st.subheader("3. ¿Mejora la logística si el agente utiliza la MLP?")
        st.caption(
            "Cuarta estrategia experimental: respeta la prioridad P1/P2/P3 que entrega "
            "el hospital, y dentro de ella atiende primero solicitudes con mayor "
            "puntuación de riesgo MLP. Solo considera solicitudes ya recibidas y "
            "bancos factibles. La red se entrenó con resultados FIFO, por lo que "
            "NO es seguro que supere las estrategias existentes."
        )
        eval_runs = st.slider(
            "Corridas nuevas para evaluar el despacho", 10, 60, 30, step=10,
            key="ml_dispatch_runs",
        )
        config = (
            profile, int(n_requests), float(p1_ratio),
            tuple(sorted(weights.items())), int(trained["semillas"]), int(eval_runs)
        )
        if st.button("Comparar las cuatro estrategias", key="ml_dispatch_compare"):
            with st.spinner("Evaluando las cuatro políticas con semillas 8000 en adelante..."):
                try:
                    result_summary, result_raw, result_differences = run_dispatch_evaluation(
                        mlp,
                        n_runs=int(eval_runs),
                        base_seed=8000,
                        n_requests=n_requests,
                        p1_ratio=p1_ratio,
                        profile=profile,
                        weights=weights,
                    )
                    st.session_state["eval_ml_dispatch"] = {
                        "summary": result_summary,
                        "raw": result_raw,
                        "differences": result_differences,
                        "config": config,
                    }
                except Exception as exc:
                    st.error(f"No se pudo evaluar la estrategia MLP: {exc}")

        saved = st.session_state.get("eval_ml_dispatch")
        if saved is not None and saved["config"] != config:
            st.info("Los parámetros cambiaron: pulsa otra vez 'Comparar las cuatro estrategias'.")
        elif saved is not None:
            display = saved["summary"].rename(columns={
                "p1_on_time_rate": "P1 a tiempo (%)",
                "served_rate": "Atendidas (%)",
                "wasted_units": "Desperdicio (u.)",
                "total_distance_km": "Distancia (km)",
                "avg_delivery_h": "Entrega promedio (h)",
                "cpu_ms": "CPU (ms)",
            })
            st.dataframe(
                display.drop(columns=["strategy"]),
                use_container_width=True, hide_index=True,
            )
            st.bar_chart(
                display.set_index("Técnica")[["P1 a tiempo (%)"]]
            )
            st.markdown("**Diferencias por escenario (puntos porcentuales de P1 a tiempo)**")
            st.dataframe(saved["differences"], use_container_width=True, hide_index=True)
            avg_diff = saved["differences"]["MLP − Objetivos (pp)"].mean()
            st.metric("Diferencia media MLP frente a Objetivos", f"{avg_diff:+.2f} pp")
            learning_seeds = classification["train_seed_set"] | classification["test_seed_set"]
            dispatch_seeds = saved["raw"]["semilla"]
            st.caption(
                f"Semillas {int(dispatch_seeds.min())}–{int(dispatch_seeds.max())} de despacho, "
                f"independientes de las {int(min(learning_seeds))}–{int(max(learning_seeds))} "
                "utilizadas para entrenamiento y prueba. Un valor negativo significa que la "
                "nueva estrategia fue peor. Los resultados son únicamente sintéticos "
                "y no demuestran utilidad en una red sanitaria real."
            )
            st.download_button(
                "Descargar comparación de cuatro políticas (CSV)",
                data=saved["raw"].to_csv(index=False).encode("utf-8"),
                file_name="bloodlink_comparacion_mlp.csv",
                mime="text/csv",
                key="ml_download_compare",
            )
