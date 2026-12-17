from typing import Dict, Any
import pandas as pd
from model_io import load_models


# LOAD MODELS
# Load enhanced models (now with ensemble support)
duration_artifact, priority_model = load_models()
duration_model = duration_artifact["pipeline"]  # Fallback for backward compatibility
duration_caps = duration_artifact.get("caps", {})



# FEATURE EXTRACTION (MUST MATCH TRAINING)
def extract_keyword_flags(title: str) -> Dict[str, int]:
    """Extract keyword flags from task title."""
    t = str(title).lower()
    return {
        "has_exam_kw": int("exam" in t or "midterm" in t or "final" in t or "quiz" in t),
        "has_urgent_kw": int("urgent" in t or "asap" in t or "immediately" in t),
        "has_report_kw": int("report" in t or "presentation" in t or "submit" in t),
    }


def extract_advanced_features(title: str, category: str, difficulty: int, importance: int) -> Dict[str, Any]:
    """
    Extract advanced features for prediction.
    MUST MATCH the features used in train_models.py exactly.
    """
    title_str = str(title)
    t = title_str.lower()

    action_verbs = [
        "write", "create", "build", "develop", "design", "implement",
        "research", "analyze", "prepare", "organize", "review", "study",
        "fix", "update", "refactor", "debug", "test", "deploy",
    ]
    meeting_words = ["meeting", "call", "interview", "appointment", "session"]
    research_words = ["research", "read", "chapter", "book", "article", "paper", "literature"]
    creation_words = ["create", "write", "build", "design", "develop", "implement"]

    features: Dict[str, Any] = {
        "word_count": int(len(title_str.split())),
        "has_action_verb": int(any(v in t for v in action_verbs)),
        "has_quantity": int(any(ch.isdigit() for ch in title_str)),
        "complexity_score": int(sum(word in t for word in [
            "complex", "detailed", "comprehensive", "complete", "full", "entire"
        ])),
        "requires_research": int(any(w in t for w in research_words)),
        "is_meeting": int(any(w in t for w in meeting_words)),
        "is_creation": int(any(w in t for w in creation_words)),
        "difficulty_importance_product": int(difficulty) * int(importance),
        "category_baseline": float({
            "study": 1.2,
            "work": 1.0,
            "personal": 0.85,
            "fitness": 0.75,
            "other": 1.0,
        }.get(str(category), 1.0)),
    }
    
    return features



# PREDICTION HELPERS
def _apply_duration_caps(pred_minutes: float, category: str) -> float:
    """
    Apply safety caps learned during training to prevent extreme predictions.
    Uses percentile-based caps (robust to outliers).
    """
    min_d = float(duration_caps.get("min_duration", 15.0))
    
    # Prefer category-specific cap if available
    cat_key = f"{category}_p95"
    max_d = float(duration_caps.get(cat_key, duration_caps.get("global_p95", 300.0)))
    
    pred = max(min_d, min(float(pred_minutes), max_d))
    return float(pred)


def _predict_duration_raw(X: pd.DataFrame) -> float:
    """
    Predict duration using ensemble if available, fallback to single model.
    """
    if isinstance(duration_artifact, dict) and "pipelines" in duration_artifact:
        pipes = duration_artifact["pipelines"]
        weights = duration_artifact.get("weights", {})
        
        w_rf = float(weights.get("rf", 0.55))
        w_gb = float(weights.get("gb", 0.30))
        w_et = float(weights.get("et", 0.15))
        
        pred_rf = float(pipes["rf"].predict(X)[0])
        pred_gb = float(pipes["gb"].predict(X)[0])
        
        # Check if Extra Trees model exists
        if "et" in pipes:
            pred_et = float(pipes["et"].predict(X)[0])
            return (w_rf * pred_rf) + (w_gb * pred_gb) + (w_et * pred_et)
        else:
            # Fallback to 2-model ensemble
            return (w_rf * pred_rf) + (w_gb * pred_gb)
    
    # Fallback to single model (backward compatibility)
    return float(duration_model.predict(X)[0])


# ============================================================
# DURATION PREDICTION
# ============================================================

def predict_duration(
    title: str,
    category: str,
    difficulty: int,
    importance: int,
    days_until_due: int,
) -> float:
    """
    Predict task duration (in minutes) using the enhanced ensemble model.
    
    Args:
        title: Task title
        category: Task category (study, work, personal, fitness, other)
        difficulty: 1-5 scale
        importance: 1-5 scale
        days_until_due: Days until deadline
    
    Returns:
        Predicted duration in minutes (with safety caps applied)
    """
    # Extract all features
    kw = extract_keyword_flags(title)
    adv = extract_advanced_features(title, category, int(difficulty), int(importance))
    
    title_length = len(str(title))

    # Prepare feature dictionary (MUST match training feature order)
    data = {
        "title_length": [title_length],
        "word_count": [adv["word_count"]],
        "has_action_verb": [adv["has_action_verb"]],
        "has_quantity": [adv["has_quantity"]],
        "complexity_score": [adv["complexity_score"]],
        "requires_research": [adv["requires_research"]],
        "is_meeting": [adv["is_meeting"]],
        "is_creation": [adv["is_creation"]],
        "difficulty_importance_product": [adv["difficulty_importance_product"]],
        "category_baseline": [adv["category_baseline"]],
        "difficulty": [int(difficulty)],
        "importance": [int(importance)],
        "days_until_due": [int(days_until_due)],
        "has_exam_kw": [kw["has_exam_kw"]],
        "has_urgent_kw": [kw["has_urgent_kw"]],
        "has_report_kw": [kw["has_report_kw"]],
        "category": [str(category)],
    }

    X = pd.DataFrame(data)

    # Predict using ensemble
    pred = _predict_duration_raw(X)
    
    # Apply safety caps
    return _apply_duration_caps(pred, str(category))


# ============================================================
# PRIORITY PREDICTION
# ============================================================

def predict_priority(
    title: str,
    category: str,
    difficulty: int,
    importance: int,
    days_until_due: int,
) -> str:
    """
    Predict task priority (High / Medium / Low) using the classification model.
    
    Uses the duration model's prediction as a feature for better accuracy.
    
    Args:
        title: Task title
        category: Task category
        difficulty: 1-5 scale
        importance: 1-5 scale
        days_until_due: Days until deadline
    
    Returns:
        Priority label: "High", "Medium", or "Low"
    """
    kw = extract_keyword_flags(title)

    # Use duration prediction as a feature
    estimated_duration = predict_duration(
        title=title,
        category=category,
        difficulty=difficulty,
        importance=importance,
        days_until_due=days_until_due,
    )

    # Prepare priority model features
    data = {
        "importance": [int(importance)],
        "days_until_due": [int(days_until_due)],
        "estimated_duration": [float(estimated_duration)],
        "has_exam_kw": [kw["has_exam_kw"]],
        "has_urgent_kw": [kw["has_urgent_kw"]],
        "has_report_kw": [kw["has_report_kw"]],
        "category": [str(category)],
    }

    X = pd.DataFrame(data)

    pred = priority_model.predict(X)[0]
    return str(pred)



# CONVENIENCE WRAPPER
def predict_task(
    title: str,
    category: str,
    difficulty: int,
    importance: int,
    days_until_due: int,
) -> Dict[str, Any]:
    """
    Predict both duration and priority for a task.
    
    This is the main function used by the Streamlit app.
    
    Args:
        title: Task title (e.g., "Study for database exam")
        category: Task category (study, work, personal, fitness, other)
        difficulty: Task difficulty (1-5, where 5 is most difficult)
        importance: Task importance (1-5, where 5 is most important)
        days_until_due: Days until the task is due
    
    Returns:
        Dictionary with:
        - predicted_duration: Duration in minutes
        - predicted_priority: Priority label (High/Medium/Low)
    
    Example:
        >>> predict_task(
        ...     title="Complete project report",
        ...     category="work",
        ...     difficulty=4,
        ...     importance=5,
        ...     days_until_due=2
        ... )
        {'predicted_duration': 75.3, 'predicted_priority': 'High'}
    """
    duration = predict_duration(
        title=title,
        category=category,
        difficulty=difficulty,
        importance=importance,
        days_until_due=days_until_due,
    )

    priority = predict_priority(
        title=title,
        category=category,
        difficulty=difficulty,
        importance=importance,
        days_until_due=days_until_due,
    )

    return {
        "predicted_duration": duration,
        "predicted_priority": priority,
    }

# BATCH PREDICTION (Bonus feature)
def predict_tasks_batch(tasks: list) -> list:
    """
    Predict multiple tasks at once (more efficient for bulk operations).
    
    Args:
        tasks: List of task dictionaries, each with keys:
            - title, category, difficulty, importance, days_until_due
    
    Returns:
        List of prediction dictionaries
    """
    results = []
    
    for task in tasks:
        try:
            pred = predict_task(
                title=task.get("title", ""),
                category=task.get("category", "personal"),
                difficulty=task.get("difficulty", 3),
                importance=task.get("importance", 3),
                days_until_due=task.get("days_until_due", 7),
            )
            results.append({
                "task": task,
                "predictions": pred,
                "success": True,
                "error": None
            })
        except Exception as e:
            results.append({
                "task": task,
                "predictions": None,
                "success": False,
                "error": str(e)
            })
    
    return results



# MODEL INFO (Debugging/Monitoring)

def get_model_info() -> Dict[str, Any]:
    """
    Get information about loaded models (useful for debugging).
    """
    info = {
        "duration_model_type": "ensemble" if "pipelines" in duration_artifact else "single",
        "has_caps": bool(duration_caps),
        "feature_count": len(duration_artifact.get("feature_cols_numeric", [])) + 
                        len(duration_artifact.get("feature_cols_categorical", [])),
    }
    
    if "pipelines" in duration_artifact:
        info["ensemble_models"] = list(duration_artifact["pipelines"].keys())
        info["ensemble_weights"] = duration_artifact.get("weights", {})
    
    if duration_caps:
        info["duration_caps"] = {
            "min": duration_caps.get("min_duration"),
            "global_p95": duration_caps.get("global_p95"),
        }
    
    return info


#
# TESTING

if __name__ == "__main__":
    print("="*60)
    print("ENHANCED ML PREDICTION MODULE - TEST")
    print("="*60)
    
    # Test 1: Simple task
    print("\n[Test 1] Simple task:")
    result1 = predict_task(
        title="Buy groceries",
        category="personal",
        difficulty=2,
        importance=3,
        days_until_due=1,
    )
    print(f"  Prediction: {result1}")
    
    # Test 2: Complex urgent task
    print("\n[Test 2] Complex urgent task:")
    result2 = predict_task(
        title="Study for final database exam ASAP",
        category="study",
        difficulty=5,
        importance=5,
        days_until_due=1,
    )
    print(f"  Prediction: {result2}")
    
    # Test 3: Meeting (fixed duration type)
    print("\n[Test 3] Meeting:")
    result3 = predict_task(
        title="Team meeting to discuss project",
        category="work",
        difficulty=2,
        importance=4,
        days_until_due=0,
    )
    print(f"  Prediction: {result3}")
    
    # Test 4: Research task
    print("\n[Test 4] Research task:")
    result4 = predict_task(
        title="Research and write comprehensive literature review",
        category="study",
        difficulty=4,
        importance=4,
        days_until_due=7,
    )
    print(f"  Prediction: {result4}")
    
    # Show model info
    print("\n" + "="*60)
    print("MODEL INFORMATION")
    print("="*60)
    info = get_model_info()
    for k, v in info.items():
        print(f"  {k}: {v}")
    
    print("\n tests completed!")