"""Escenarios hipotéticos para comparar estrategias logísticas.

Los tres agentes reciben exactamente el mismo escenario transformado.
No se modela compatibilidad clínica ni se recomienda uso sanitario real.
"""
from __future__ import annotations

import copy

from models import Scenario
from simulation import generate_scenario


SCENARIOS = {
    "normal": {
        "name": "Operación normal",
        "description": "Parámetros originales del Avance 1, sin alteraciones.",
    },
    "p1_surge": {
        "name": "Alta demanda P1",
        "description": "Probabilidad de generar solicitudes P1 elevada al menos a 65 % (no es una cuota fija).",
    },
    "o_negative_shortage": {
        "name": "Escasez de O−",
        "description": "Reducción simulada de aproximadamente 70 % del stock O− de cada banco.",
    },
    "bank_outage": {
        "name": "Banco B1 fuera de servicio",
        "description": "El banco B1 no puede despachar durante el escenario completo.",
    },
}


def build_scenario(
    *,
    seed: int = 2026,
    n_requests: int = 30,
    p1_ratio: float = 0.30,
    profile: str = "normal",
) -> Scenario:
    """Genera un escenario reproducible y luego aplica una condición crítica."""
    if profile not in SCENARIOS:
        raise ValueError(f"Escenario no reconocido: {profile}")

    effective_p1_ratio = max(p1_ratio, 0.65) if profile == "p1_surge" else p1_ratio
    original = generate_scenario(
        seed=seed, n_requests=n_requests, p1_ratio=effective_p1_ratio
    )
    return apply_profile(original, profile)


def apply_profile(source: Scenario, profile: str) -> Scenario:
    """Copia el escenario: no modifica el original ni compromete futuras corridas."""
    if profile not in SCENARIOS:
        raise ValueError(f"Escenario no reconocido: {profile}")

    scenario = copy.deepcopy(source)

    if profile == "o_negative_shortage":
        for bank in scenario.banks:
            lots = sorted(
                (b for b in bank.batches if b.blood_type == "O-"),
                key=lambda b: (b.expires_in_h, b.batch_id),
            )
            total = sum(batch.units for batch in lots)
            units_to_keep = round(total * 0.30)
            for batch in lots:
                batch.units = min(batch.units, units_to_keep)
                units_to_keep -= batch.units

    elif profile == "bank_outage":
        scenario.banks = [b for b in scenario.banks if b.bank_id != "B1"]

    return scenario
