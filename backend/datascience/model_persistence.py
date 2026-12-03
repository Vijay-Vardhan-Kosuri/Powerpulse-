"""Model Persistence Helper using joblib."""
from pathlib import Path
import joblib
from django.conf import settings


def save_model_artifact(artifact_obj: dict, filename: str) -> str:
    artifacts_dir = Path(settings.ML_ARTIFACTS_DIR)
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    full_path = artifacts_dir / filename
    joblib.dump(artifact_obj, full_path)
    return str(full_path)


def load_model_artifact(artifact_path: str | Path) -> dict:
    path = Path(artifact_path)
    if not path.exists():
        raise FileNotFoundError(f"Model artifact not found at '{artifact_path}'. Please train the model first.")
    return joblib.load(path)

def list_saved_artifacts() -> list[dict]:
    """List persisted joblib model artifacts in ML_ARTIFACTS_DIR."""
    artifacts_dir = Path(settings.ML_ARTIFACTS_DIR)
    if not artifacts_dir.exists():
        return []
    return [
        {"file_name": p.name, "size_bytes": p.stat().st_size}
        for p in sorted(artifacts_dir.glob("*.joblib"))
    ]
