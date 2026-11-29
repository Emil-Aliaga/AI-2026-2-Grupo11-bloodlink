"""Comparación controlada de despacho original vs. agente asistido por MLP.

Las etiquetas para entrenar la MLP vienen de FIFO. Su uso en despacho es
experimental: el modelo NO conoce los efectos contrafactuales de cambiar la
política; por tanto la mejora no está garantizada y debe medirse por separado.
"""
from __future__ import annotations

from typing import Dict, Optional

import pandas as pd

from agents import DEFAULT_WEIGHTS
from learning import FEATURES, request_feature_rows
from scenarios import build_scenario
from simulation import simulate_strategy

STRATEGIES = {
    "fifo": "FIFO (base)",
    "goal": "Agente de objetivos",
    "utility": "Agente de utilidad",
    "ml": "Agente + MLP (experimental)",
}


def predicted_risk(model, scenario, profile: str) -> Dict[str, float]:
    """Genera las puntuaciones con datos ex ante de cada solicitud.

    El agente en cada instante solo considera solicitudes ya recibidas.
    """
    features = request_feature_rows(scenario, profile)
    if features.empty:
        return {}
    values = model.predict_proba(features[FEATURES])[:, 1]
    return {
        str(request_id): float(score)
        for request_id, score in zip(features["solicitud"].tolist(), values)
    }


def run_dispatch_evaluation(
    model,
    *,
    n_runs: int = 30,
    base_seed: int = 8000,
    n_requests: int = 30,
    p1_ratio: float = 0.30,
    profile: str = "normal",
    weights: Optional[Dict[str, float]] = None,
):
    """Contrasta cuatro políticas sobre exactamente los mismos escenarios.

    Debe utilizar semillas de evaluación independientes del entrenamiento.
    """
    if n_runs < 1:
        raise ValueError("Se requiere al menos una corrida.")
    weights = weights or DEFAULT_WEIGHTS
    records = []
    for iteration in range(n_runs):
        scenario = build_scenario(
            seed=base_seed + iteration, n_requests=n_requests,
            p1_ratio=p1_ratio, profile=profile,
        )
        risks = predicted_risk(model, scenario, profile)
        for strategy, label in STRATEGIES.items():
            metrics, _ = simulate_strategy(
                scenario, strategy, weights,
                risk_scores=risks if strategy == "ml" else None,
            )
            metrics.update({
                "corrida": iteration + 1,
                "semilla": scenario.seed,
                "Técnica": label,
                "Perfil": profile,
            })
            records.append(metrics)

    raw = pd.DataFrame(records)
    metrics_to_average = [
        "p1_on_time_rate", "served_rate", "wasted_units",
        "total_distance_km", "avg_delivery_h", "cpu_ms",
    ]
    summary = raw.groupby(["strategy", "Técnica"], as_index=False)[metrics_to_average].mean()
    summary[metrics_to_average] = summary[metrics_to_average].round(2)

    paired = raw.pivot(index="semilla", columns="strategy", values="p1_on_time_rate")
    differences = pd.DataFrame({
        "Semilla": paired.index,
        "MLP − FIFO (pp)": (paired["ml"] - paired["fifo"]).round(2).values,
        "MLP − Objetivos (pp)": (paired["ml"] - paired["goal"]).round(2).values,
        "MLP − Utilidad (pp)": (paired["ml"] - paired["utility"]).round(2).values,
    })
    return summary, raw, differences
