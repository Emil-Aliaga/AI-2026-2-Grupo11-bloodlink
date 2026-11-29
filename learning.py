"""Aprendizaje automático académico para BLOODLINK IA.

MLP: predice riesgo de NO atender a tiempo una solicitud bajo la política FIFO.
K-Means: agrupa perfiles agregados de hospitales en escenarios *sintéticos*.
Los modelos NO toman decisiones clínicas ni modifican las tres políticas logísticas.
"""
from __future__ import annotations

from typing import Dict, Iterable

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.compose import ColumnTransformer
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
    silhouette_score,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.tree import DecisionTreeClassifier

from scenarios import SCENARIOS, build_scenario
from simulation import available_units, euclidean_distance, simulate_strategy

TRAINING_PROFILES = tuple(SCENARIOS)
FEATURES = [
    "perfil", "prioridad", "tipo", "unidades", "hora_solicitud",
    "plazo_h", "distancia_banco_km", "bancos_factibles",
    "stock_tipo_disponible", "solicitudes_anteriores",
]
CATEGORICAL = ["perfil", "prioridad", "tipo"]
NUMERICAL = [key for key in FEATURES if key not in CATEGORICAL]
CLUSTER_FEATURES = [
    "solicitudes", "unidades_pedidas", "porcentaje_p1",
    "plazo_promedio_h", "distancia_banco_km",
]


def request_feature_rows(scenario, profile: str) -> pd.DataFrame:
    """Información conocida a la llegada de una solicitud.

    El stock disponible es una aproximación desde el inventario inicial,
    sin restar consumos anteriores (limitación explícita del prototipo).
    """
    hospitals = {h.hospital_id: h for h in scenario.hospitals}
    rows = []
    ordered = sorted(scenario.requests, key=lambda r: (r.request_time_h, r.request_id))
    for position, req in enumerate(ordered):
        hospital = hospitals[req.hospital_id]
        feasible = [
            bank for bank in scenario.banks
            if available_units(bank, req.blood_type, req.request_time_h) >= req.units
        ]
        distances = [
            euclidean_distance(bank.x, bank.y, hospital.x, hospital.y)
            for bank in feasible
        ]
        total_stock = sum(
            available_units(bank, req.blood_type, req.request_time_h)
            for bank in scenario.banks
        )
        rows.append({
            "solicitud": req.request_id,
            "semilla": scenario.seed,
            "perfil": profile,
            "prioridad": req.priority,
            "tipo": req.blood_type,
            "unidades": req.units,
            "hora_solicitud": req.request_time_h,
            "plazo_h": req.deadline_h,
            "distancia_banco_km": min(distances) if distances else 30.0,
            "bancos_factibles": len(feasible),
            "stock_tipo_disponible": total_stock,
            "solicitudes_anteriores": position,
        })
    return pd.DataFrame(rows)


def hospital_profile_rows(scenario, profile: str) -> pd.DataFrame:
    """Descriptores post-simulación; K-Means no alimenta decisiones en vivo."""
    records = []
    for hospital in scenario.hospitals:
        requests = [r for r in scenario.requests if r.hospital_id == hospital.hospital_id]
        distances = [
            euclidean_distance(bank.x, bank.y, hospital.x, hospital.y)
            for bank in scenario.banks
        ]
        records.append({
            "semilla": scenario.seed,
            "perfil": profile,
            "hospital": hospital.hospital_id,
            "solicitudes": len(requests),
            "unidades_pedidas": sum(r.units for r in requests),
            "porcentaje_p1": (100 * sum(r.priority == "P1" for r in requests) / len(requests)) if requests else 0.0,
            "plazo_promedio_h": float(np.mean([r.deadline_h for r in requests])) if requests else 0.0,
            "distancia_banco_km": min(distances) if distances else 30.0,
        })
    return pd.DataFrame(records)


def generate_dataset(
    n_seeds: int = 40,
    seed_start: int = 5000,
    n_requests: int = 30,
    profiles: Iterable[str] = TRAINING_PROFILES,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Datos sintéticos reproducibles; cada semilla es un grupo de validación."""
    if n_seeds < 8:
        raise ValueError("Se necesitan al menos 8 semillas independientes.")
    if n_requests < 5:
        raise ValueError("Se necesitan al menos 5 solicitudes por simulación.")

    decisions = []
    hospitals = []
    for seed in range(seed_start, seed_start + n_seeds):
        for profile in profiles:
            scenario = build_scenario(seed=seed, n_requests=n_requests, profile=profile)
            _, outcome_df = simulate_strategy(scenario, "fifo")
            labels = outcome_df.set_index("request_id")
            request_df = request_feature_rows(scenario, profile)
            request_df["riesgo_retraso"] = [
                int(not bool(labels.loc[request_id, "on_time"]))
                for request_id in request_df["solicitud"]
            ]
            decisions.append(request_df)
            hospitals.append(hospital_profile_rows(scenario, profile))
    return pd.concat(decisions, ignore_index=True), pd.concat(hospitals, ignore_index=True)


def _pipeline(model):
    return Pipeline([
        ("preparacion", ColumnTransformer([
            ("categorias", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CATEGORICAL),
            ("numeros", StandardScaler(), NUMERICAL),
        ])),
        ("modelo", model),
    ])


def train_delay_models(dataset: pd.DataFrame) -> Dict[str, object]:
    """Compara MLP y árbol; evaluación sobre semillas nunca utilizadas en train."""
    splitter = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=42)
    train_idx, test_idx = next(splitter.split(
        dataset[FEATURES], dataset["riesgo_retraso"], groups=dataset["semilla"]
    ))
    train_df, test_df = dataset.iloc[train_idx], dataset.iloc[test_idx]
    x_train, y_train = train_df[FEATURES], train_df["riesgo_retraso"]
    x_test, y_test = test_df[FEATURES], test_df["riesgo_retraso"]
    if len(set(y_train)) != 2 or len(set(y_test)) != 2:
        raise ValueError("Se necesitan ambas clases; aumenta el número de semillas.")

    algorithms = {
        "Árbol de decisión (referencia)": DecisionTreeClassifier(
            max_depth=5, min_samples_leaf=15, random_state=42
        ),
        "MLP profunda (64-32 neuronas)": MLPClassifier(
            hidden_layer_sizes=(64, 32), activation="relu", solver="adam",
            max_iter=220, early_stopping=True, n_iter_no_change=12,
            random_state=42,
        ),
    }
    fitted, tables, predictions = {}, [], {}
    for name, algorithm in algorithms.items():
        model = _pipeline(algorithm)
        model.fit(x_train, y_train)
        y_pred = model.predict(x_test)
        prob = model.predict_proba(x_test)[:, 1]
        fitted[name] = model
        predictions[name] = y_pred
        tables.append({
            "Modelo": name,
            "Accuracy": round(accuracy_score(y_test, y_pred), 3),
            "Precision": round(precision_score(y_test, y_pred, zero_division=0), 3),
            "Recall": round(recall_score(y_test, y_pred, zero_division=0), 3),
            "F1": round(f1_score(y_test, y_pred, zero_division=0), 3),
            "AUC": round(roc_auc_score(y_test, prob), 3),
        })
    mlp_name = "MLP profunda (64-32 neuronas)"
    matrix = confusion_matrix(y_test, predictions[mlp_name], labels=[0, 1])
    return {
        "metrics": pd.DataFrame(tables),
        "models": fitted,
        "confusion": pd.DataFrame(matrix, index=["Real: a tiempo", "Real: riesgo"],
                                  columns=["Pred.: a tiempo", "Pred.: riesgo"]),
        "train_size": len(train_idx),
        "test_size": len(test_idx),
        "train_seeds": len(train_df["semilla"].unique()),
        "test_seeds": len(test_df["semilla"].unique()),
        "train_seed_set": set(train_df["semilla"].unique()),
        "test_seed_set": set(test_df["semilla"].unique()),
    }


def train_hospital_clusters(hospital_data: pd.DataFrame) -> Dict[str, object]:
    """Evalúa varios K mediante Silhouette sobre los perfiles simulados."""
    scaler = StandardScaler()
    x = scaler.fit_transform(hospital_data[CLUSTER_FEATURES])
    candidates, models = [], {}
    for k in (2, 3, 4, 5):
        model = KMeans(n_clusters=k, random_state=42, n_init=10)
        labels = model.fit_predict(x)
        score = silhouette_score(
            x, labels, sample_size=min(len(x), 500), random_state=42
        )
        candidates.append({"K": k, "Silhouette": round(float(score), 3)})
        models[k] = model
    evaluation = pd.DataFrame(candidates)
    best_k = int(evaluation.loc[evaluation["Silhouette"].idxmax(), "K"])
    group = models[best_k]
    assigned = hospital_data.copy()
    assigned["Grupo"] = group.labels_ + 1

    # K-Means se ajusta sobre cinco dimensiones estandarizadas. PCA únicamente
    # proyecta el resultado a dos dimensiones para poder visualizarlo.
    pca = PCA(n_components=2, svd_solver="full")
    projected = pca.fit_transform(x)
    assigned["PCA_1"] = projected[:, 0]
    assigned["PCA_2"] = projected[:, 1]
    center_xy = pca.transform(group.cluster_centers_)
    centroids = pd.DataFrame({
        "Grupo": np.arange(1, best_k + 1),
        "PCA_1": center_xy[:, 0],
        "PCA_2": center_xy[:, 1],
    })
    summary = assigned.groupby("Grupo", as_index=False)[CLUSTER_FEATURES].mean()
    summary["Perfiles"] = assigned.groupby("Grupo").size().values
    return {
        "evaluation": evaluation,
        "k": best_k,
        "model": group,
        "scaler": scaler,
        "pca": pca,
        "pca_variance": pca.explained_variance_ratio_,
        "centroids_pca": centroids,
        "summary": summary.round(2),
        "assigned": assigned,
    }


def cluster_current_hospitals(scenario, profile: str, trained: Dict[str, object]) -> pd.DataFrame:
    current = hospital_profile_rows(scenario, profile)
    scaled = trained["scaler"].transform(current[CLUSTER_FEATURES])
    current["Grupo"] = trained["model"].predict(scaled) + 1
    if "pca" in trained:
        points = trained["pca"].transform(scaled)
        current["PCA_1"] = points[:, 0]
        current["PCA_2"] = points[:, 1]
    return current
