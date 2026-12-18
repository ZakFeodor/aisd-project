import pandas as pd


def detect_anomalies(data: pd.DataFrame, feature_columns, contamination: float = 0.01, n_estimators: int = 100, max_samples: int = 256):
    try:
        from sklearn.ensemble import IsolationForest
    except ImportError as exc:
        raise RuntimeError("Для Isolation Forest установите зависимости: pip install -r requirements.txt") from exc

    columns = list(dict.fromkeys(feature_columns))
    if not columns:
        raise ValueError("Выберите хотя бы один числовой признак.")
    missing = [column for column in columns if column not in data.columns]
    if missing:
        raise ValueError("Не найдены столбцы: " + ", ".join(missing))

    features = data[columns].apply(pd.to_numeric, errors="coerce")
    features = features.replace([float("inf"), float("-inf")], float("nan"))
    valid = features.notna().any(axis=1)
    features = features.loc[valid].copy()
    if len(features) < 2:
        raise ValueError("Для Isolation Forest нужно минимум две строки с числовыми данными.")
    features = features.fillna(features.median()).fillna(0)

    if contamination != "auto" and not 0 < float(contamination) <= 0.5:
        raise ValueError("contamination должен быть auto или числом от 0 до 0.5.")
    model = IsolationForest(
        n_estimators=int(n_estimators),
        max_samples=min(int(max_samples), len(features)),
        contamination=contamination if contamination == "auto" else float(contamination),
        random_state=42,
        n_jobs=-1,
    )
    model.fit(features)
    predictions = model.predict(features)
    result = data.loc[features.index].copy()
    result["anomaly_score"] = -model.score_samples(features)
    result["label"] = predictions
    result.insert(0, "source_row", result.index)
    result = result.sort_values("anomaly_score", ascending=False).head(10)
    return {
        "features": columns,
        "rows_analyzed": len(features),
        "anomalies": int((predictions == -1).sum()),
        "threshold": float(-model.offset_),
        "top_rows": result.reset_index(drop=True).to_dict(orient="records"),
    }
