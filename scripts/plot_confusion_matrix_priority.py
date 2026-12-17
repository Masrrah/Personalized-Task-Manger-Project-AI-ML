import os
import numpy as np
import pandas as pd
import joblib
import matplotlib.pyplot as plt

from sklearn.model_selection import train_test_split
from sklearn.metrics import confusion_matrix, ConfusionMatrixDisplay, mean_absolute_error

# Import your existing project code (NO edits needed in train_models.py)
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import train_models as tm
from model_io import load_models


def build_priority_features_df(df: pd.DataFrame, duration_artifact: dict) -> pd.DataFrame:
    """
    Rebuilds the same features used by the priority model (exactly like train_models.py),
    but without retraining anything.
    """
    df = df.copy()
    df["title_length"] = df["title"].str.len()

    # Advanced features (same function used in training)
    adv = df.apply(
        lambda row: tm.extract_advanced_features(
            row["title"], row["category"], int(row["difficulty"]), int(row["importance"])
        ),
        axis=1,
    )
    for k in adv.iloc[0].keys():
        df[k] = adv.apply(lambda x: x[k])

    # Estimated duration feature (same duration feature spec as training)
    feature_cols_numeric_for_duration = duration_artifact["feature_spec"]["numeric"]
    feature_cols_categorical_for_duration = duration_artifact["feature_spec"]["categorical"]

    X_for_duration = df[feature_cols_numeric_for_duration + feature_cols_categorical_for_duration]
    df["estimated_duration"] = tm.predict_duration_from_artifact(duration_artifact, X_for_duration)

    return df


def make_confusion_matrix_figure(
    priority_model, X_test: pd.DataFrame, y_test: pd.Series, out_png: str
) -> None:
    """
    Print-friendly confusion matrix:
    - Grayscale (black/grey/white)
    - White background (no black background anywhere)
    - Fixed label order (not alphabetical)
    - Text auto-switches to white on dark cells for readability
    """
    # Make sure NO dark theme style is active
    plt.rcParams.update({
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "text.color": "black",
        "axes.labelcolor": "black",
        "xtick.color": "black",
        "ytick.color": "black",
    })

    y_pred = priority_model.predict(X_test)

    # ✅ Force a logical label order (change if you prefer)
    preferred_order = ["Low", "Medium", "High"]
    present = list(pd.unique(y_test))
    labels = [l for l in preferred_order if l in present] + [l for l in present if l not in preferred_order]

    cm = confusion_matrix(y_test, y_pred, labels=labels)

    fig, ax = plt.subplots(figsize=(6, 5), facecolor="white")
    ax.set_facecolor("white")

    disp = ConfusionMatrixDisplay(confusion_matrix=cm, display_labels=labels)
    disp.plot(
        ax=ax,
        cmap=plt.cm.Greys,
        values_format="d",
        colorbar=False
    )

    ax.set_title("Confusion Matrix for Task Priority Classification", fontsize=12)
    ax.set_xlabel("Predicted Label", fontsize=10)
    ax.set_ylabel("True Label", fontsize=10)

    # ✅ Make the numbers readable: white on dark, black on light
    threshold = cm.max() * 0.55 if cm.max() > 0 else 0
    for i, text in enumerate(disp.text_.ravel()):
        val = cm.ravel()[i]
        text.set_color("white" if val >= threshold else "black")

    plt.tight_layout()
    plt.savefig(out_png, dpi=300, bbox_inches="tight", facecolor="white")
    plt.show()

    # Helpful prints (for report text)
    print("\n=== Priority Class Balance (y_test) ===")
    print(y_test.value_counts())

    print("\n=== Confusion Matrix (rows=actual, cols=predicted) ===")
    print("Labels:", labels)
    print(cm)

    if "High" in labels and "Low" in labels:
        high_idx = labels.index("High")
        low_idx = labels.index("Low")
        print("\nHigh→Low errors (costly):", int(cm[high_idx, low_idx]))


def baseline_regression_check(duration_artifact: dict, df: pd.DataFrame) -> None:
    """
    Computes baseline MAE (mean/median) vs your ensemble model MAE on the same split.
    """
    df = df.copy()
    df["title_length"] = df["title"].str.len()

    adv = df.apply(
        lambda row: tm.extract_advanced_features(
            row["title"], row["category"], int(row["difficulty"]), int(row["importance"])
        ),
        axis=1,
    )
    for k in adv.iloc[0].keys():
        df[k] = adv.apply(lambda x: x[k])

    feature_cols_numeric = duration_artifact["feature_spec"]["numeric"]
    feature_cols_categorical = duration_artifact["feature_spec"]["categorical"]

    X = df[feature_cols_numeric + feature_cols_categorical]
    y = df["duration"]

    # SAME split strategy (80/20)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=tm.RANDOM_SEED
    )

    # Your model predictions (ensemble)
    y_pred_model = tm.predict_duration_from_artifact(duration_artifact, X_test)

    # Baselines
    mean_pred = np.full(shape=len(y_test), fill_value=float(y_train.mean()))
    median_pred = np.full(shape=len(y_test), fill_value=float(y_train.median()))

    mae_model = mean_absolute_error(y_test, y_pred_model)
    mae_mean = mean_absolute_error(y_test, mean_pred)
    mae_median = mean_absolute_error(y_test, median_pred)

    print("\n=== Duration Baseline Comparison (MAE minutes) ===")
    print(f"Your Model (Ensemble): {mae_model:.2f}")
    print(f"Mean baseline        : {mae_mean:.2f}")
    print(f"Median baseline      : {mae_median:.2f}")

    with open(ROOT / "docs" / "duration_baseline_results.txt", "w", encoding="utf-8") as f:
        f.write("Duration Baseline Comparison (MAE minutes)\n")
        f.write(f"Your Model (Ensemble): {mae_model:.2f}\n")
        f.write(f"Mean baseline        : {mae_mean:.2f}\n")
        f.write(f"Median baseline      : {mae_median:.2f}\n")


def main():
    # Make sure we run in the folder where train_models.py + datasets + pkls exist
    base_dir = str(ROOT)
    os.chdir(base_dir)
    duration_artifact, priority_model = load_models()
    # Use the exact archived training table, not a regenerated sample.
    df = pd.read_csv(ROOT / "synthetic_training_data.csv")

    # Build priority model features exactly like training
    df_feat = build_priority_features_df(df, duration_artifact)

    # Priority features (same as train_models.py)
    feature_cols_numeric = [
        "importance",
        "days_until_due",
        "estimated_duration",
        "has_exam_kw",
        "has_urgent_kw",
        "has_report_kw",
    ]
    feature_cols_categorical = ["category"]

    X = df_feat[feature_cols_numeric + feature_cols_categorical]
    y = df_feat["priority_label"]

    # SAME split (stratified like training)
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=tm.RANDOM_SEED, stratify=y
    )

    # 1) Confusion matrix figure (print friendly)
    out_png = str(ROOT / "docs" / "figures" / "confusion_matrix_priority_print.png")
    make_confusion_matrix_figure(priority_model, X_test, y_test, out_png)
    print(f"\n✅ Saved confusion matrix figure to: {out_png}")

    # 2) Baseline comparison for duration regression
    baseline_regression_check(duration_artifact, df)


if __name__ == "__main__":
    main()