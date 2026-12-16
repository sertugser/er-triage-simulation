"""Replication-based confidence intervals for the two ER queue delays.

The defaults follow ``docs/assumptions.md``: 10 initial replications, 95%
Student-t confidence intervals, and a relative error target of 10% for each
queue (decisions 6 to 9). Each replication contributes one average delay for
triage and one for the room queue, as defined in ``src/performance_metrics.py``.
"""

from __future__ import annotations

from functools import lru_cache
from math import isfinite, sqrt
from typing import Mapping

import pandas as pd
from scipy import stats

if __package__:
    from .er_model import RUN_LENGTH, SCENARIOS, run_simulation
    from .performance_metrics import compute_performance_metrics
else:  # Support notebooks that add ``src`` directly to ``sys.path``.
    from er_model import RUN_LENGTH, SCENARIOS, run_simulation
    from performance_metrics import compute_performance_metrics

def _validate_options(
    n0: int, relative_error: float, confidence_level: float
) -> None:
    if isinstance(n0, bool) or int(n0) != n0 or n0 < 2:
        raise ValueError("n0 must be an integer of at least 2")
    if not isfinite(relative_error) or relative_error <= 0:
        raise ValueError("relative_error must be finite and greater than zero")
    if not isfinite(confidence_level) or not 0 < confidence_level < 1:
        raise ValueError("confidence_level must be between 0 and 1")


def confidence_interval(
    observations: list[float], confidence_level: float = 0.95
) -> tuple[float, float, float, float]:
    """Return ``(mean, lower, upper, half_width)`` using a two-sided t interval."""
    if not 0 < confidence_level < 1:
        raise ValueError("confidence_level must be between 0 and 1")
    values = pd.Series(observations, dtype="float64")
    if len(values) < 2:
        raise ValueError("at least two replication observations are required")
    if values.isna().any() or not values.map(isfinite).all():
        raise ValueError("replication observations must be finite numbers")
    if (values < 0).any():
        raise ValueError("queue delays cannot be negative")

    n = len(values)
    mean = float(values.mean())
    standard_error = float(values.std(ddof=1)) / sqrt(n)
    critical_value = float(stats.t.ppf(0.5 + confidence_level / 2, n - 1))
    half_width = critical_value * standard_error
    return mean, mean - half_width, mean + half_width, half_width


def required_replications(
    observations: list[float],
    *,
    n0: int = 10,
    relative_error: float = 0.10,
    confidence_level: float = 0.95,
) -> int:
    """Smallest ``n >= n0`` with t(n-1) * s / sqrt(n) <= relative_error * mean.

    The mean and the standard deviation ``s`` are those of ``observations``.
    """
    _validate_options(n0, relative_error, confidence_level)
    mean, _, _, _ = confidence_interval(observations, confidence_level)
    sample_sd = float(pd.Series(observations, dtype="float64").std(ddof=1))
    if mean == 0:
        if sample_sd == 0:
            return int(n0)
        raise ValueError(
            "a finite relative-precision replication count cannot be computed "
            "when the mean delay is zero and its sample deviation is positive"
        )

    target_half_width = relative_error * abs(mean)

    def half_width(n: int) -> float:
        critical = float(stats.t.ppf(0.5 + confidence_level / 2, n - 1))
        return critical * sample_sd / sqrt(n)

    if half_width(int(n0)) <= target_half_width:
        return int(n0)

    # The t half-width decreases with n; bracket the solution, then find its
    # first integer value with binary search instead of stepping one by one.
    low = int(n0) + 1
    high = max(int(n0) * 2, low)
    while half_width(high) > target_half_width:
        low = high + 1
        high *= 2

    while low < high:
        middle = (low + high) // 2
        if half_width(middle) <= target_half_width:
            high = middle
        else:
            low = middle + 1
    return low


@lru_cache(maxsize=None)
def replication_metrics(n_rooms: int, mean_interarrival: float, seed: int,
                        run_length: float = RUN_LENGTH) -> dict:
    """Performance measures of one replication.

    Sections 9 and 10 use the same replications, so each one is simulated once
    and only its measures are kept (not the full patient and state tables).
    """
    result = run_simulation(n_rooms=n_rooms, mean_interarrival=mean_interarrival,
                            run_length=run_length, seed=seed)
    return compute_performance_metrics(result).as_dict()


def analyze_queue_delays(
    scenarios: Mapping[str, tuple[int, float]] | None = None,
    *,
    n0: int = 10,
    relative_error: float = 0.10,
    confidence_level: float = 0.95,
    run_length: float = RUN_LENGTH,
    max_replications: int = 10_000,
) -> pd.DataFrame:
    """Confidence intervals for the average delay in each queue, with n0 and n*.

    Replication i uses seed i in every scenario. After the n0 initial
    replications, the required number of replications is computed for each
    queue from the current mean and standard deviation, the scenario is run up
    to the larger of the two, and the step is repeated with the updated mean and
    standard deviation until both queues meet the target with the replications
    already run. That number is the scenario's n*.
    """
    _validate_options(n0, relative_error, confidence_level)
    if not isfinite(run_length) or run_length <= 0:
        raise ValueError("run_length must be finite and greater than zero")

    scenario_map = SCENARIOS if scenarios is None else scenarios
    rows: list[dict[str, object]] = []
    for scenario, (n_rooms, mean_interarrival) in scenario_map.items():
        delays: dict[str, list[float]] = {"triage": [], "room": []}

        def run_up_to(n: int) -> None:
            for seed in range(len(delays["triage"]) + 1, n + 1):
                m = replication_metrics(n_rooms, mean_interarrival, seed, run_length)
                for queue, key in (("triage", "average_triage_delay"),
                                   ("room", "average_room_delay")):
                    if m[key] is None:
                        raise ValueError(
                            f"scenario {scenario!r}, seed {seed}: no patients started "
                            f"service from the {queue} queue, so its delay is undefined"
                        )
                    delays[queue].append(float(m[key]))

        def required(n_min: int) -> dict[str, int]:
            return {queue: required_replications(values, n0=n_min,
                                                 relative_error=relative_error,
                                                 confidence_level=confidence_level)
                    for queue, values in delays.items()}

        run_up_to(int(n0))
        initial = {queue: confidence_interval(values, confidence_level)
                   for queue, values in delays.items()}
        first_estimate = required(int(n0))

        rounds = 0
        while True:
            n_now = len(delays["triage"])
            target = max(required(n_now).values())
            if target == n_now:
                break
            if target > max_replications:
                raise ValueError(f"scenario {scenario!r} needs more than "
                                 f"{max_replications} replications")
            run_up_to(target)
            rounds += 1

        n_star = len(delays["triage"])
        final = {queue: confidence_interval(values, confidence_level)
                 for queue, values in delays.items()}
        row: dict[str, object] = {
            "scenario": scenario,
            "n_rooms": n_rooms,
            "mean_interarrival": mean_interarrival,
            "n0": int(n0),
        }
        for queue in ("triage", "room"):
            row[f"{queue}_initial_mean"] = initial[queue][0]
            row[f"{queue}_initial_ci_low"] = initial[queue][1]
            row[f"{queue}_initial_ci_high"] = initial[queue][2]
            row[f"{queue}_required_n"] = first_estimate[queue]
        row["scenario_n_star"] = n_star
        row["rounds"] = rounds
        for queue in ("triage", "room"):
            row[f"{queue}_n_star_mean"] = final[queue][0]
            row[f"{queue}_n_star_ci_low"] = final[queue][1]
            row[f"{queue}_n_star_ci_high"] = final[queue][2]
        rows.append(row)

    return pd.DataFrame(rows)
