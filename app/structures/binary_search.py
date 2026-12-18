from collections.abc import Iterable
import numpy as np


def max_threshold_with_at_least(values: Iterable[float], min_count: int, iterations: int = 60) -> dict:
    numbers = np.asarray(list(values), dtype=float)
    numbers = numbers[np.isfinite(numbers)]
    if numbers.size == 0:
        raise ValueError("В выбранном столбце нет числовых значений.")
    if not 1 <= min_count <= numbers.size:
        raise ValueError("min_count должен быть от 1 до количества наблюдений.")
    if iterations < 1:
        raise ValueError("iterations должен быть положительным.")

    left, right = float(numbers.min()), float(numbers.max())
    for _ in range(iterations):
        middle = (left + right) / 2
        if np.count_nonzero(numbers >= middle) >= min_count:
            left = middle
        else:
            right = middle

    threshold = left
    return {
        "threshold": threshold,
        "count": int(np.count_nonzero(numbers >= threshold)),
        "min_count": min_count,
        "iterations": iterations,
        "min_value": float(numbers.min()),
        "max_value": float(numbers.max()),
    }
