"""Evaluate the original saved models on the original synthetic table."""
import sys
import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import (mean_absolute_error, mean_squared_error, r2_score,
                             accuracy_score, precision_recall_fscore_support, confusion_matrix)
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import train_models as tm
from model_io import load_models
from plot_confusion_matrix_priority import build_priority_features_df


def main():
    df = pd.read_csv(ROOT / "synthetic_training_data.csv")
    art, clf = load_models()
    df = build_priority_features_df(df, art)
    X = df[art["feature_spec"]["numeric"] + art["feature_spec"]["categorical"]]
    Xtr, Xte, ytr, yte = train_test_split(X, df.duration, test_size=.2, random_state=42)
    pred = tm.predict_duration_from_artifact(art, Xte)
    features = ["importance", "days_until_due", "estimated_duration", "has_exam_kw",
                "has_urgent_kw", "has_report_kw", "category"]
    _, Xp, _, yp = train_test_split(df[features], df.priority_label, test_size=.2,
                                    random_state=42, stratify=df.priority_label)
    pp = clf.predict(Xp)
    pr, re, f1, _ = precision_recall_fscore_support(yp, pp, average="weighted", zero_division=0)
    labels = ["High", "Medium", "Low"]
    result = {
        "n": len(df), "test": len(yte),
        "mae": mean_absolute_error(yte, pred),
        "rmse": float(np.sqrt(mean_squared_error(yte, pred))),
        "r2": r2_score(yte, pred),
        "mean_baseline_mae": mean_absolute_error(yte, np.full(len(yte), ytr.mean())),
        "median_baseline_mae": mean_absolute_error(yte, np.full(len(yte), ytr.median())),
        "accuracy": accuracy_score(yp, pp), "precision": pr, "recall": re, "f1": f1,
        "labels": labels, "matrix": confusion_matrix(yp, pp, labels=labels).tolist()
    }
    out = ROOT / "docs" / "evaluation.json"
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
