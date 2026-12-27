"""Compare all documented performance measures across ER scenarios.

All scenarios are averaged over the same replications (decision 11 in
``docs/assumptions.md``).
"""

from __future__ import annotations

from math import isfinite
from pathlib import Path
from typing import Mapping

import pandas as pd

if __package__:
    from .er_model import (
        RUN_LENGTH,
        SCENARIOS,
        SEVERITIES,
        SEVERITY_PROBS,
        TREATMENT_PARAMS,
        TRIAGE_LEFT,
        TRIAGE_MODE,
        TRIAGE_RIGHT,
        run_simulation,
    )
    from .performance_metrics import PerformanceMetrics, compute_performance_metrics
    from .queue_delay_analysis import confidence_interval, replication_metrics
else:  # Support notebooks that add ``src`` directly to ``sys.path``.
    from er_model import (
        RUN_LENGTH,
        SCENARIOS,
        SEVERITIES,
        SEVERITY_PROBS,
        TREATMENT_PARAMS,
        TRIAGE_LEFT,
        TRIAGE_MODE,
        TRIAGE_RIGHT,
        run_simulation,
    )
    from performance_metrics import PerformanceMetrics, compute_performance_metrics
    from queue_delay_analysis import confidence_interval, replication_metrics


_METRIC_FIELDS = tuple(PerformanceMetrics.__dataclass_fields__)
_DEFAULT_N_STAR_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "queue_delay_confidence_intervals.csv"
)
_MEAN_TRIAGE_TIME = (TRIAGE_LEFT + TRIAGE_MODE + TRIAGE_RIGHT) / 3
_MEAN_TREATMENT_TIME = sum(
    probability * TREATMENT_PARAMS[severity][0]
    for severity, probability in zip(SEVERITIES, SEVERITY_PROBS)
)


def _load_n_star_values(
    path: str | Path, scenarios: Mapping[str, tuple[int, float]]
) -> dict[str, int]:
    table = pd.read_csv(path)
    required_columns = {"scenario", "scenario_n_star"}
    missing = required_columns.difference(table.columns)
    if missing:
        raise ValueError(
            f"{path} is missing required columns: {sorted(missing)}"
        )
    if table["scenario"].duplicated().any():
        raise ValueError(f"{path} contains duplicate scenario rows")

    raw_values = table.set_index("scenario")["scenario_n_star"]
    result: dict[str, int] = {}
    for scenario in scenarios:
        if scenario not in raw_values.index:
            raise ValueError(f"{path} has no n* value for scenario {scenario!r}")
        value = float(raw_values.loc[scenario])
        if not isfinite(value) or not value.is_integer() or value < 2:
            raise ValueError(
                f"{path} has an invalid n* value for scenario {scenario!r}: {value!r}"
            )
        result[scenario] = int(value)
    return result


def compare_scenarios(
    n_replications: int | None = None,
    scenarios: Mapping[str, tuple[int, float]] | None = None,
    *,
    n_star: Mapping[str, int] | None = None,
    n_star_path: str | Path = _DEFAULT_N_STAR_PATH,
    confidence_level: float = 0.95,
    run_length: float = RUN_LENGTH,
) -> pd.DataFrame:
    """Average every performance measure over the same replications in all scenarios.

    Every scenario runs seeds 1..n_replications, so all scenarios are compared on
    the same patients (common random numbers) and a difference between two
    scenarios comes only from the factor that differs. ``n_replications`` should
    be at least every scenario's n*; by default it is the largest n* in the
    queue-delay table (``data/queue_delay_confidence_intervals.csv``). The table also gives 95% t
    intervals for the two average queue delays.
    """
    scenario_map = SCENARIOS if scenarios is None else scenarios
    if n_replications is None:
        n_star = _load_n_star_values(n_star_path, scenario_map)
        n_replications = max(n_star.values())
    if isinstance(n_replications, bool) or int(n_replications) != n_replications or n_replications < 2:
        raise ValueError("n_replications must be an integer of at least 2")
    if not 0 < confidence_level < 1:
        raise ValueError("confidence_level must be between 0 and 1")
    if not isfinite(run_length) or run_length <= 0:
        raise ValueError("run_length must be finite and greater than zero")

    rows: list[dict[str, object]] = []
    for scenario, (n_rooms, mean_interarrival) in scenario_map.items():
        nurse_rho = _MEAN_TRIAGE_TIME / mean_interarrival
        rooms_rho = _MEAN_TREATMENT_TIME / (mean_interarrival * n_rooms)
        metrics = pd.DataFrame(
            [replication_metrics(n_rooms, mean_interarrival, seed, run_length)
             for seed in range(1, int(n_replications) + 1)],
            columns=_METRIC_FIELDS,
        )
        row: dict[str, object] = {
            "scenario": scenario,
            "n_rooms": n_rooms,
            "mean_interarrival": mean_interarrival,
            "run_length": float(run_length),
            "replications": int(n_replications),
            "n_star": None if n_star is None else int(n_star[scenario]),
            "nurse_rho": nurse_rho,
            "rooms_rho": rooms_rho,
            "system_stability": (
                "stable" if nurse_rho < 1 and rooms_rho < 1 else "not stable"
            ),
        }
        row.update(metrics.mean(numeric_only=True).to_dict())

        for metric, prefix in (
            ("average_triage_delay", "triage_delay"),
            ("average_room_delay", "room_delay"),
        ):
            observations = metrics[metric].dropna().astype(float).tolist()
            if len(observations) != n_replications:
                raise ValueError(
                    f"scenario {scenario!r}: {metric} is undefined for one or "
                    "more replications, so the comparison interval is incomplete"
                )
            _, lower, upper, _ = confidence_interval(observations, confidence_level)
            row[f"{prefix}_ci_low"] = lower
            row[f"{prefix}_ci_high"] = upper

        rows.append(row)

    return pd.DataFrame(rows)
