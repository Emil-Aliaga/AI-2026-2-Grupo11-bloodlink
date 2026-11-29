"""Pruebas de los escenarios críticos. Ejecutar: python tests_scenarios.py"""
from agents import DEFAULT_WEIGHTS
from experiments import compare_one_scenario, run_experiment
from scenarios import SCENARIOS, apply_profile, build_scenario
from simulation import generate_scenario


def _stock_o_neg(scenario):
    return {
        bank.bank_id: sum(b.units for b in bank.batches if b.blood_type == "O-")
        for bank in scenario.banks
    }


def main():
    base = generate_scenario(seed=2026)
    untouched = _stock_o_neg(base)

    normal = build_scenario(seed=2026, profile="normal")
    assert _stock_o_neg(normal) == untouched
    assert len(normal.banks) == 3

    shortage = apply_profile(base, "o_negative_shortage")
    assert _stock_o_neg(base) == untouched  # El original no cambia.
    for bank_id, n in _stock_o_neg(shortage).items():
        assert n <= untouched[bank_id]

    outage = build_scenario(seed=2026, profile="bank_outage")
    assert len(outage.banks) == 2
    assert all(b.bank_id != "B1" for b in outage.banks)

    surge = build_scenario(seed=2026, p1_ratio=0.30, profile="p1_surge")
    assert surge.metadata["p1_ratio"] == 0.65
    assert len(surge.requests) == len(base.requests)

    for profile in SCENARIOS:
        s1 = build_scenario(seed=2026, profile=profile)
        s2 = build_scenario(seed=2026, profile=profile)
        assert [r.priority for r in s1.requests] == [r.priority for r in s2.requests]
        comparison, details = compare_one_scenario(s1, DEFAULT_WEIGHTS)
        assert len(comparison) == 3
        assert all(len(details[strategy]) == len(s1.requests) for strategy in ("fifo", "goal", "utility"))

        summary, raw = run_experiment(
            n_runs=2, base_seed=2026, profile=profile, weights=DEFAULT_WEIGHTS
        )
        assert len(summary) == 3
        assert len(raw) == 6

    print("OK: escenarios críticos reproducibles y comparables")


if __name__ == "__main__":
    main()
