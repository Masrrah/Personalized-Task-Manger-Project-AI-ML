import math
import random
from dataclasses import dataclass
from typing import Tuple, Dict, List, Any

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor, ExtraTreesRegressor
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    mean_absolute_error,
    mean_squared_error,
    precision_recall_fscore_support,
    r2_score,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.tree import DecisionTreeClassifier
import joblib
import json
import os


# CONFIG
RANDOM_SEED = 42
np.random.seed(RANDOM_SEED)
random.seed(RANDOM_SEED)

# Categories used across the app
CATEGORIES = ["study", "work", "personal", "fitness"]

# External data (downloaded / uploaded in this project)
CALIBRATION_CSV_PATH = os.path.join(os.path.dirname(__file__), "Time Management and Productivity Insights.csv")
MS_LATTE_JSON_PATH = os.path.join(os.path.dirname(__file__), "MS-LaTTE.json")

# Training sample size (INCREASED from 4000 to 8000)
N_SAMPLES = 8000

# Prediction caps (safety in inference)
MIN_DURATION_MINUTES = 15


@dataclass
class TaskSample:
    title: str
    category: str
    difficulty: int      # 1–5
    importance: int      # 1–5
    days_until_due: int  # 0–14
    has_exam_kw: int
    has_urgent_kw: int
    has_report_kw: int
    base_duration: float
    duration: float
    priority_label: str  # High / Medium / Low


# HELPERS
def extract_keyword_flags(title: str) -> Dict[str, int]:
    t = str(title).lower()
    return {
        "has_exam_kw": int("exam" in t or "midterm" in t or "final" in t or "quiz" in t),
        "has_urgent_kw": int("urgent" in t or "asap" in t or "immediately" in t),
        "has_report_kw": int("report" in t or "presentation" in t or "submit" in t),
    }


def extract_advanced_features(title: str, category: str, difficulty: int, importance: int) -> Dict[str, Any]:
    """
    PHASE 1-3: Advanced feature engineering for better duration prediction.
    These features capture task complexity WITHOUT needing new datasets.
    """
    title_str = str(title)
    t = title_str.lower()

    # Action verbs (strong predictor - actionable tasks take longer)
    action_verbs = [
        "write", "create", "build", "develop", "design", "implement",
        "research", "analyze", "prepare", "organize", "review", "study",
        "fix", "update", "refactor", "debug", "test", "deploy",
    ]
    
    # Meeting/appointment indicators (usually fixed short durations)
    meeting_words = ["meeting", "call", "interview", "appointment", "session"]
    
    # Research indicators (usually longer, variable)
    research_words = ["research", "read", "chapter", "book", "article", "paper", "literature"]
    
    # Creation/production indicators (usually long)
    creation_words = ["create", "write", "build", "design", "develop", "implement"]

    features: Dict[str, Any] = {
        # Word count (better predictor than character length)
        "word_count": int(len(title_str.split())),
        
        # Action verb presence
        "has_action_verb": int(any(v in t for v in action_verbs)),
        
        # Quantity indicators (numbers often mean more work)
        "has_quantity": int(any(ch.isdigit() for ch in title_str)),
        
        # Complexity words
        "complexity_score": int(sum(word in t for word in [
            "complex", "detailed", "comprehensive", "complete", "full", "entire"
        ])),
        
        # Research/reading tasks
        "requires_research": int(any(w in t for w in research_words)),
        
        # Meeting type (fixed duration)
        "is_meeting": int(any(w in t for w in meeting_words)),
        
        # Creation type (variable but often long)
        "is_creation": int(any(w in t for w in creation_words)),
        
        # Interaction term (synergy between difficulty and importance)
        "difficulty_importance_product": int(difficulty) * int(importance),
        
        # Category baseline adjustment (learned from data patterns)
        "category_baseline": float({
            "study": 1.2,    # Study tasks often underestimated
            "work": 1.0,     # Work is baseline
            "personal": 0.85, # Personal usually shorter
            "fitness": 0.75, # Fitness most predictable
            "other": 1.0,
        }.get(str(category), 1.0)),
    }
    
    return features


def map_category_from_text(task_title: str, list_title: str) -> str:
    """Heuristic mapping from MS-LaTTE titles/lists to your 4 project categories."""
    t = f"{task_title} {list_title}".lower()

    study_kw = ["study", "exam", "quiz", "assignment", "homework", "class", "lecture", "revision", "revise", "project"]
    work_kw = ["work", "office", "meeting", "client", "invoice", "email", "call", "deadline", "presentation", "report"]
    fitness_kw = ["gym", "workout", "run", "running", "walk", "yoga", "fitness", "swim", "cycling", "bike"]
    personal_kw = ["shopping", "groceries", "buy", "family", "home", "clean", "laundry", "cook", "doctor", "appointment"]

    if any(k in t for k in fitness_kw):
        return "fitness"
    if any(k in t for k in study_kw):
        return "study"
    if any(k in t for k in work_kw):
        return "work"
    if any(k in t for k in personal_kw):
        return "personal"

    return "personal"


def build_duration_distributions_v2(calibration_df: pd.DataFrame) -> Dict[str, np.ndarray]:
    """
    PHASE 2: Improved distribution building with realistic category-specific logic.
    Uses statistical distributions that better match real-world task durations.
    """
    rng = np.random.default_rng(RANDOM_SEED)
    
    work_daily = (calibration_df["Daily Work Hours"] * 60).clip(lower=0).to_numpy()
    personal_daily = (calibration_df["Daily Leisure Hours"] * 60).clip(lower=0).to_numpy()
    fitness_base = calibration_df["Daily Exercise Minutes"].clip(lower=0).to_numpy()
    
    # Study: Poisson distribution for session count (realistic clustering)
    study_durations = []
    for daily_min in work_daily * 0.6:  # ~60% of work time for study
        num_sessions = max(1, rng.poisson(lam=3))  # Average 3 sessions/day
        session_length = daily_min / num_sessions
        study_durations.append(session_length)
    study_durations = np.array(study_durations).clip(MIN_DURATION_MINUTES, 180)
    
    # Fitness: Normal distribution centered at realistic session length
    fitness_durations = rng.normal(loc=45, scale=15, size=len(fitness_base))
    fitness_durations = fitness_durations.clip(MIN_DURATION_MINUTES, 120)
    
    # Work: Bimodal (meetings vs deep work)
    work_durations = []
    for _ in range(len(work_daily)):
        if rng.random() < 0.35:  # 35% are meetings
            duration = rng.uniform(30, 60)
        else:  # 65% are deep work tasks
            duration = rng.gamma(shape=2, scale=40)  # Right-skewed
        work_durations.append(duration)
    work_durations = np.array(work_durations).clip(MIN_DURATION_MINUTES, 240)
    
    # Personal: Gamma distribution (most short, some long)
    personal_durations = rng.gamma(shape=2, scale=25, size=len(personal_daily))
    personal_durations = personal_durations.clip(MIN_DURATION_MINUTES, 180)
    
    return {
        "work": work_durations,
        "personal": personal_durations,
        "fitness": fitness_durations,
        "study": study_durations,
    }


def compute_base_duration_from_real_dist(
    category: str,
    difficulty: int,
    title_flags: Dict[str, int],
    duration_dist: Dict[str, np.ndarray],
) -> float:
    """
    Sample a realistic base duration and adjust based on task properties.
    """
    base = float(np.random.choice(duration_dist[category]))

    # Difficulty adjustment (more nuanced than linear)
    difficulty_multipliers = {1: 0.85, 2: 0.95, 3: 1.0, 4: 1.15, 5: 1.35}
    base *= difficulty_multipliers.get(difficulty, 1.0)

    # Keyword adjustments
    if title_flags["has_exam_kw"]:
        base *= 1.20  # Exams need more time
    if title_flags["has_report_kw"]:
        base *= 1.15  # Reports/presentations too
    if title_flags["has_urgent_kw"]:
        base *= 0.95  # Urgent tasks often rushed (shorter actual time)

    return float(base)


def assign_priority(days_until_due: int, importance: int, flags: Dict[str, int]) -> str:
    """
    Priority rule with keyword influence.
    """
    urgency_boost = 1 if flags["has_urgent_kw"] else 0
    exam_boost = 1 if flags["has_exam_kw"] else 0
    report_boost = 1 if flags["has_report_kw"] else 0

    score = importance + urgency_boost + exam_boost + report_boost

    if days_until_due <= 2 or score >= 5:
        return "High"
    elif 3 <= days_until_due <= 7 or score == 4:
        return "Medium"
    else:
        return "Low"


def load_ms_latte_titles(json_path: str) -> List[Dict[str, str]]:
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return [{"TaskTitle": x["TaskTitle"], "ListTitle": x.get("ListTitle", "")} for x in data]


def generate_training_dataset(
    n_samples: int,
    ms_titles: List[Dict[str, str]],
    duration_dist: Dict[str, np.ndarray],
) -> pd.DataFrame:
    """
    Generate enhanced training dataset with better distributions and features.
    """
    rows = []
    rng = np.random.default_rng(RANDOM_SEED)
    
    for i in range(n_samples):
        item = ms_titles[rng.integers(0, len(ms_titles))]
        title = str(item["TaskTitle"]).strip()
        list_title = str(item.get("ListTitle", "")).strip()

        category = map_category_from_text(title, list_title)
        flags = extract_keyword_flags(title)

        # Difficulty/importance influenced by keywords
        difficulty = int(np.clip(
            rng.normal(3.0 + 0.6 * flags["has_exam_kw"] + 0.4 * flags["has_report_kw"], 1.0), 
            1, 5
        ))
        importance = int(np.clip(
            rng.normal(3.0 + 0.8 * flags["has_urgent_kw"] + 0.5 * flags["has_exam_kw"], 1.1), 
            1, 5
        ))

        # Deadlines
        if flags["has_urgent_kw"] or flags["has_exam_kw"]:
            days_until_due = int(rng.integers(0, 6))
        else:
            days_until_due = int(rng.integers(0, 15))

        base_duration = compute_base_duration_from_real_dist(category, difficulty, flags, duration_dist)

        # Reduced noise (was too high before)
        noise = rng.normal(0, 6)  # Reduced from 8
        true_duration = max(MIN_DURATION_MINUTES, base_duration + noise)

        priority_label = assign_priority(days_until_due, importance, flags)

        # Reduced label noise (was 6%, now 4%)
        if rng.random() < 0.04:
            priority_label = rng.choice(["High", "Medium", "Low"])

        rows.append(
            TaskSample(
                title=title,
                category=category,
                difficulty=difficulty,
                importance=importance,
                days_until_due=days_until_due,
                has_exam_kw=flags["has_exam_kw"],
                has_urgent_kw=flags["has_urgent_kw"],
                has_report_kw=flags["has_report_kw"],
                base_duration=base_duration,
                duration=true_duration,
                priority_label=priority_label,
            ).__dict__
        )

    df = pd.DataFrame(rows)

    # Cleaning
    df["title"] = df["title"].fillna("").astype(str)
    df["category"] = df["category"].fillna("personal").astype(str)
    df["duration"] = pd.to_numeric(df["duration"], errors="coerce").fillna(df["duration"].median())
    df["duration"] = df["duration"].clip(lower=MIN_DURATION_MINUTES)

    return df


# TRAINING - PHASE 3: ENSEMBLE MODELS

def train_duration_model_ensemble(df: pd.DataFrame) -> Tuple[dict, dict]:
    """
    PHASE 3: Train ensemble of multiple regressors for better predictions.
    Combines Random Forest, Gradient Boosting, and Extra Trees.
    """
    df = df.copy()
    df["title_length"] = df["title"].str.len()

    # Extract advanced features for all rows
    adv = df.apply(
        lambda row: extract_advanced_features(
            row["title"], row["category"], int(row["difficulty"]), int(row["importance"])
        ),
        axis=1,
    )
    for k in adv.iloc[0].keys():
        df[k] = adv.apply(lambda x: x[k])

    # Feature columns (EXPANDED with new features)
    feature_cols_numeric = [
        "title_length",
        "word_count",              # NEW
        "has_action_verb",         # NEW
        "has_quantity",            # NEW
        "complexity_score",        # NEW
        "requires_research",       # NEW
        "is_meeting",              # NEW
        "is_creation",             # NEW
        "difficulty_importance_product",  # NEW
        "category_baseline",       # NEW
        "difficulty",
        "importance",
        "days_until_due",
        "has_exam_kw",
        "has_urgent_kw",
        "has_report_kw",
    ]
    feature_cols_categorical = ["category"]

    X = df[feature_cols_numeric + feature_cols_categorical]
    y = df["duration"]

    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), feature_cols_categorical),
            ("num", "passthrough", feature_cols_numeric),
        ]
    )

    # PHASE 3: Train ensemble of 3 models
    rf_model = RandomForestRegressor(
        n_estimators=300,
        random_state=RANDOM_SEED,
        n_jobs=-1,
        min_samples_leaf=2,
        max_depth=None,
    )
    
    gb_model = GradientBoostingRegressor(
        n_estimators=250,
        learning_rate=0.05,
        random_state=RANDOM_SEED,
        max_depth=3,
        subsample=0.8,
    )
    
    # Extra Trees for diversity (different splitting strategy)
    et_model = ExtraTreesRegressor(
        n_estimators=200,
        random_state=RANDOM_SEED,
        n_jobs=-1,
        min_samples_leaf=3,
    )

    # Create pipelines
    pipeline_rf = Pipeline([("preprocessor", preprocessor), ("model", rf_model)])
    pipeline_gb = Pipeline([("preprocessor", preprocessor), ("model", gb_model)])
    pipeline_et = Pipeline([("preprocessor", preprocessor), ("model", et_model)])

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_SEED
    )

    print("TRAINING DURATION PREDICTION ENSEMBLE")
    
    print("\n[1/3] Training Random Forest...")
    pipeline_rf.fit(X_train, y_train)
    
    print("[2/3] Training Gradient Boosting...")
    pipeline_gb.fit(X_train, y_train)
    
    print("[3/3] Training Extra Trees...")
    pipeline_et.fit(X_train, y_train)

    # Weighted ensemble (RF is strongest, GB adds stability, ET adds diversity)
    y_pred_rf = pipeline_rf.predict(X_test)
    y_pred_gb = pipeline_gb.predict(X_test)
    y_pred_et = pipeline_et.predict(X_test)
    
    # Optimal weights (can be tuned further)
    w_rf, w_gb, w_et = 0.55, 0.30, 0.15
    y_pred = (w_rf * y_pred_rf) + (w_gb * y_pred_gb) + (w_et * y_pred_et)
    
    mae = mean_absolute_error(y_test, y_pred)
    rmse = math.sqrt(mean_squared_error(y_test, y_pred))
    r2 = r2_score(y_test, y_pred)  
    metrics = {"MAE": mae, "RMSE": rmse, "R2": r2}

    # Safety caps (percentile-based, robust to outliers)
    caps = {
        "global_p90": float(np.percentile(y, 90)),
        "global_p95": float(np.percentile(y, 95)),
        "global_p99": float(np.percentile(y, 99)),
        "min_duration": float(MIN_DURATION_MINUTES),
    }

    # Per-category caps
    for cat in CATEGORIES:
        vals = df.loc[df["category"] == cat, "duration"].to_numpy()
        if len(vals) > 10:
            caps[f"{cat}_p95"] = float(np.percentile(vals, 95))
            caps[f"{cat}_p99"] = float(np.percentile(vals, 99))

    duration_artifact = {
        # Keep default pipeline for backward compatibility
        "pipeline": pipeline_rf,
        
        # NEW: Ensemble components
        "pipelines": {"rf": pipeline_rf, "gb": pipeline_gb, "et": pipeline_et},
        "weights": {"rf": w_rf, "gb": w_gb, "et": w_et},
        
        # Feature specification
        "feature_spec": {
            "numeric": feature_cols_numeric,
            "categorical": feature_cols_categorical,
        },
        "feature_cols_numeric": feature_cols_numeric,
        "feature_cols_categorical": feature_cols_categorical,
        "caps": caps,
    }

    print("DURATION MODEL EVALUATION (ENSEMBLE)")
    print(f"MAE  : {mae:.2f} minutes")
    print(f"RMSE : {rmse:.2f} minutes")
    print(f"R²   : {r2:.3f}")
    print(f"\nModel weights: RF={w_rf}, GB={w_gb}, ET={w_et}")

    return duration_artifact, metrics


def predict_duration_from_artifact(duration_artifact: dict, X: pd.DataFrame) -> np.ndarray:
    """
    Predict durations using ensemble if available, fallback to single model.
    """
    if "pipelines" in duration_artifact and "weights" in duration_artifact:
        pipes = duration_artifact["pipelines"]
        weights = duration_artifact["weights"]
        
        w_rf = float(weights.get("rf", 0.55))
        w_gb = float(weights.get("gb", 0.30))
        w_et = float(weights.get("et", 0.15))
        
        pred_rf = pipes["rf"].predict(X)
        pred_gb = pipes["gb"].predict(X)
        pred_et = pipes.get("et")
        
        if pred_et is not None:
            pred_et_vals = pred_et.predict(X)
            return (w_rf * pred_rf) + (w_gb * pred_gb) + (w_et * pred_et_vals)
        else:
            # Fallback to 2-model ensemble
            return (w_rf * pred_rf) + (w_gb * pred_gb)
    
    # Original single model fallback
    return duration_artifact["pipeline"].predict(X)


def train_priority_model(df: pd.DataFrame, duration_artifact: dict) -> Tuple[Pipeline, dict]:
    df = df.copy()
    df["title_length"] = df["title"].str.len()

    # Extract advanced features (needed for duration prediction)
    adv = df.apply(
        lambda row: extract_advanced_features(
            row["title"], row["category"], int(row["difficulty"]), int(row["importance"])
        ),
        axis=1,
    )
    for k in adv.iloc[0].keys():
        df[k] = adv.apply(lambda x: x[k])

    feature_cols_numeric_for_duration = duration_artifact["feature_spec"]["numeric"]
    feature_cols_categorical_for_duration = duration_artifact["feature_spec"]["categorical"]

    X_for_duration = df[feature_cols_numeric_for_duration + feature_cols_categorical_for_duration]
    df["estimated_duration"] = predict_duration_from_artifact(duration_artifact, X_for_duration)

    # Priority model features
    feature_cols_numeric = [
        "importance",
        "days_until_due",
        "estimated_duration",  # Using ensemble prediction
        "has_exam_kw",
        "has_urgent_kw",
        "has_report_kw",
    ]
    feature_cols_categorical = ["category"]

    X = df[feature_cols_numeric + feature_cols_categorical]
    y = df["priority_label"]

    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), feature_cols_categorical),
            ("num", "passthrough", feature_cols_numeric),
        ]
    )

    clf = DecisionTreeClassifier(
        max_depth=5,
        class_weight="balanced",
        random_state=RANDOM_SEED,
        min_samples_leaf=5,
    )

    pipeline = Pipeline([("preprocessor", preprocessor), ("model", clf)])

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=RANDOM_SEED, stratify=y
    )

    print("TRAINING PRIORITY CLASSIFICATION MODEL")
    pipeline.fit(X_train, y_train)

    y_pred = pipeline.predict(X_test)

    acc = accuracy_score(y_test, y_pred)
    precision, recall, f1, _ = precision_recall_fscore_support(
        y_test, y_pred, average="weighted", zero_division=0
    )
    labels = sorted(y.unique())
    cm = confusion_matrix(y_test, y_pred, labels=labels)

    metrics = {
        "accuracy": acc,
        "precision_weighted": precision,
        "recall_weighted": recall,
        "f1_weighted": f1,
        "labels": labels,
        "confusion_matrix": cm.tolist(),
    }

    print("\nPRIORITY MODEL EVALUATION")
    print(f"Accuracy  : {acc:.3f}")
    print(f"Precision : {precision:.3f}")
    print(f"Recall    : {recall:.3f}")
    print(f"F1-score  : {f1:.3f}")
    print("\nConfusion Matrix [rows=actual, cols=predicted]:")
    print("Labels:", labels)
    print(np.array(cm))

    return pipeline, metrics


def main() -> None:
    """
    Main training pipeline with all improvements:
    - Phase 1: Advanced feature engineering
    - Phase 2: Better duration distributions
    - Phase 3: Ensemble models
    """
  
    print("ENHANCED ML TRAINING PIPELINE")
    print(f"Sample size: {N_SAMPLES}")
    print(f"Random seed: {RANDOM_SEED}")
    
    print("\nLoading external datasets...")
    calibration_df = pd.read_csv(CALIBRATION_CSV_PATH)
    ms_titles = load_ms_latte_titles(MS_LATTE_JSON_PATH)
    print(f"✓ Loaded {len(calibration_df)} calibration records")
    print(f"✓ Loaded {len(ms_titles)} MS-LaTTE task titles")

    print("\nBuilding improved duration distributions...")
    duration_dist = build_duration_distributions_v2(calibration_df)

    print("\nGenerating training dataset...")
    df = generate_training_dataset(N_SAMPLES, ms_titles, duration_dist)
    df.to_csv("synthetic_training_data.csv", index=False)
    print("✓ Saved synthetic dataset to 'synthetic_training_data.csv'")
    print(f"✓ Generated {len(df)} training samples")
    print("\nDataset preview:")
    print(df.head())
    
    print("\nDataset statistics:")
    print(df[["duration", "difficulty", "importance", "days_until_due"]].describe())

    # Train ensemble duration model
    duration_artifact, duration_metrics = train_duration_model_ensemble(df)
    joblib.dump(duration_artifact, "duration_model.pkl")
    print("\n✓ Saved duration model to 'duration_model.pkl'")

    # Train priority model
    priority_model, priority_metrics = train_priority_model(df, duration_artifact)
    joblib.dump(priority_model, "priority_model.pkl")
    
    # Final summary

    print("\nDuration Model (Ensemble):")
    print(f"  MAE  : {duration_metrics['MAE']:.2f} minutes")
    print(f"  RMSE : {duration_metrics['RMSE']:.2f} minutes")
    print(f"  R²   : {duration_metrics['R2']:.3f}")
    
    print("\nPriority Model:")
    print(f"  Accuracy  : {priority_metrics['accuracy']:.3f}")
    print(f"  F1-score  : {priority_metrics['f1_weighted']:.3f}")





if __name__ == "__main__":
    main()