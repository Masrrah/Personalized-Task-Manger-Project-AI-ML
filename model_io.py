"""Load trusted original models, including the browser-upload-sized archive."""
from pathlib import Path
from io import BytesIO
import joblib

ROOT = Path(__file__).resolve().parent
MODELS = ROOT / "models"


def load_models():
    """Prefer a complete locally retrained pair; otherwise use bundled originals."""
    duration = ROOT / "duration_model.pkl"
    priority = ROOT / "priority_model.pkl"
    if duration.exists() and priority.exists():
        return joblib.load(duration), joblib.load(priority)
    if duration.exists() or priority.exists():
        raise FileNotFoundError("Place both locally trained .pkl files in the root, or remove both.")
    parts = [MODELS / f"duration_model.pkl.xz.part{i:02d}" for i in range(2)]
    if not all(p.is_file() for p in parts):
        raise FileNotFoundError("Both duration model archive parts are required in models/.")
    # joblib detects XZ compression from the stream header.
    compressed = BytesIO(b"".join(p.read_bytes() for p in parts))
    return joblib.load(compressed), joblib.load(MODELS / "priority_model.pkl")
