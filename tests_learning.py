"""Pruebas del módulo de aprendizaje automático de BLOODLINK IA."""
from learning import (
    FEATURES, CLUSTER_FEATURES, generate_dataset,
    train_delay_models, train_hospital_clusters,
    request_feature_rows, cluster_current_hospitals,
)
from scenarios import build_scenario


def main():
    training, hospitals = generate_dataset(n_seeds=12, seed_start=7000)
    assert len(training) == 12 * 4 * 30
    assert len(hospitals) == 12 * 4 * 5
    assert set(FEATURES).issubset(training.columns)
    assert set(CLUSTER_FEATURES).issubset(hospitals.columns)
    assert set(training["riesgo_retraso"].unique()) == {0, 1}

    repeated = generate_dataset(n_seeds=12, seed_start=7000)
    assert training.equals(repeated[0])
    assert hospitals.equals(repeated[1])

    classification = train_delay_models(training)
    assert not (classification["train_seed_set"] & classification["test_seed_set"])
    assert len(classification["metrics"]) == 2
    assert classification["confusion"].to_numpy().sum() == classification["test_size"]

    cluster_model = train_hospital_clusters(hospitals)
    assert cluster_model["k"] in (2, 3, 4, 5)
    assert len(cluster_model["evaluation"]) == 4
    assert cluster_model["summary"]["Perfiles"].sum() == len(hospitals)
    assert len(cluster_model["assigned"]) == len(hospitals)
    assert {"PCA_1", "PCA_2"}.issubset(cluster_model["assigned"].columns)
    assert len(cluster_model["centroids_pca"]) == cluster_model["k"]
    assert cluster_model["pca_variance"].shape == (2,)
    assert 0.0 < sum(cluster_model["pca_variance"]) <= 1.0
    assert cluster_model["assigned"][["PCA_1", "PCA_2"]].notna().all().all()
    assert cluster_model["centroids_pca"][["PCA_1", "PCA_2"]].notna().all().all()

    # El PCA de los centroides debe coincidir con el centro de sus puntos proyectados.
    for center in cluster_model["centroids_pca"].itertuples():
        members = cluster_model["assigned"][cluster_model["assigned"]["Grupo"] == center.Grupo]
        assert len(members) > 0
        assert abs(members["PCA_1"].mean() - center.PCA_1) < 1e-7
        assert abs(members["PCA_2"].mean() - center.PCA_2) < 1e-7

    mlp = classification["models"]["MLP profunda (64-32 neuronas)"]
    for profile in ("normal", "p1_surge", "o_negative_shortage", "bank_outage"):
        scenario = build_scenario(seed=2026, profile=profile)
        current_features = request_feature_rows(scenario, profile)
        assert len(current_features) == 30
        risks = mlp.predict_proba(current_features[FEATURES])[:, 1]
        assert len(risks) == 30
        assert all(0 <= p <= 1 for p in risks)
        groups = cluster_current_hospitals(scenario, profile, cluster_model)
        assert len(groups) == 5
        assert groups["Grupo"].between(1, cluster_model["k"]).all()
        assert groups[["PCA_1", "PCA_2"]].notna().all().all()
        assert len(groups[["PCA_1", "PCA_2"]]) == 5

    print("OK: MLP y K-Means probados con semillas independientes y cuatro escenarios")


if __name__ == "__main__":
    main()
