"""Bootstrap-процедура и процентильный доверительный интервал."""

import numpy as np


def bootstrap_interval(values, repeats: int = 1000, statistic: str = "mean", seed: int = 42) -> dict:
    data = np.asarray(values, dtype=float)
    data = data[np.isfinite(data)]
    if data.size < 2:
        raise ValueError("Для Bootstrap нужно минимум два конечных числовых наблюдения.")
    if repeats < 100:
        raise ValueError("Для устойчивой оценки используйте не менее 100 повторов.")

    functions = {"mean": np.mean, "median": np.median}
    if statistic not in functions:
        raise ValueError("Поддерживаются только mean и median.")

    calculate = functions[statistic]
    rng = np.random.default_rng(seed)
    estimates = np.empty(repeats, dtype=float)
    for index in range(repeats):
        sample = rng.choice(data, size=data.size, replace=True)
        estimates[index] = calculate(sample)

    low, high = np.percentile(estimates, [2.5, 97.5])
    return {
        "statistic": statistic,
        "observed": float(calculate(data)),
        "low": float(low),
        "high": float(high),
        "repeats": repeats,
        "sample_size": int(data.size),
    }
