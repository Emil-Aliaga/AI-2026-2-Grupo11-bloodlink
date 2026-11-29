"""Pruebas de regresión del agente experimental asistido por MLP.

Ejecutar: python tests_ml_dispatch.py
"""
from agents import DEFAULT_WEIGHTS
from learning import generate_dataset, train_delay_models
from ml_dispatch import predicted_risk, run_dispatch_evaluation
from scenarios import build_scenario
from simulation import simulate_strategy


def main():
    training, _ = generate_dataset(n_seeds=12, seed_start=6000)
    results = train_delay_models(training)
    model = results["models"]["MLP profunda (64-32 neuronas)"]
    train_and_validation = (
        results["train_seed_set"] | results["test_seed_set"]
    )

    scenario = build_scenario(seed=8500, profile="normal")
    risks = predicted_risk(model, scenario, "normal")
    assert len(risks) == len(scenario.requests)
    assert all(0 <= value <= 1 for value in risks.values())
    assert scenario.seed not in train_and_validation

    baseline, baseline_df = simulate_strategy(scenario, "goal", DEFAULT_WEIGHTS)
    assisted, assisted_df = simulate_strategy(
        scenario, "ml", DEFAULT_WEIGHTS, risk_scores=risks
    )
    assert len(assisted_df) == len(baseline_df) == len(scenario.requests)
    assert (
        assisted["served_requests"] + assisted["unserved_requests"]
        == len(scenario.requests)
    )
    assert (
        assisted_df["dispatch_time_h"]
        >= assisted_df["request_id"].map({
            r.request_id: r.request_time_h for r in scenario.requests
        }) - 0.011
    ).all()
    assert assisted_df["ml_risk_score"].between(0, 1).all()
    assert "ml_risk_score" not in baseline_df.columns or baseline_df["ml_risk_score"].isna().all()
    # Se conservan los resultados de la política base al ejecutarla de nuevo.
    rerun_goal, _ = simulate_strategy(scenario, "goal", DEFAULT_WEIGHTS)
    assert baseline["p1_on_time_rate"] == rerun_goal["p1_on_time_rate"]

    try:
        simulate_strategy(scenario, "ml", DEFAULT_WEIGHTS, risk_scores={})
    except ValueError:
        pass
    else:
        raise AssertionError("Debe rechazar puntuaciones ML ausentes")

    for profile in ("normal", "p1_surge", "o_negative_shortage", "bank_outage"):
        summary, raw, difference = run_dispatch_evaluation(
            model, n_runs=3, base_seed=8500, profile=profile
        )
        assert len(summary) == 4
        assert len(raw) == 12
        assert len(difference) == 3
        assert set(raw["strategy"]) == {"fifo", "goal", "utility", "ml"}
        assert not (set(raw["semilla"]) & train_and_validation)
        for s in range(8500, 8503):
            subset = raw[raw["semilla"] == s]
            assert len(subset) == 4
            assert subset["p1_total"].nunique() == 1
        assert (raw["p1_on_time_rate"].between(0, 100)).all()

    print("OK: agente MLP evaluado sin mezclar semillas y sin alterar los agentes base")


if __name__ == "__main__":
    main()
