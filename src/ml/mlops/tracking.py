"""Reproducible MLflow experiment tracking, dataset fingerprinting, and Model Registry."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import mlflow
import pandas as pd
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException


def compute_dataset_fingerprint(df: pd.DataFrame) -> dict[str, Any]:
    """Compute a deterministic SHA-256 dataset version signature for reproducibility."""
    date_col = pd.to_datetime(df["date"]) if "date" in df.columns else None
    summary = {
        "rows": int(len(df)),
        "columns": sorted(df.columns.tolist()),
        "series_count": int(df["series_id"].nunique()) if "series_id" in df.columns else 0,
        "min_date": str(date_col.min().date()) if date_col is not None and len(df) > 0 else None,
        "max_date": str(date_col.max().date()) if date_col is not None and len(df) > 0 else None,
        "demand_sum": round(float(df["demand"].sum()), 4) if "demand" in df.columns else 0.0,
    }
    encoded = json.dumps(summary, sort_keys=True).encode("utf-8")
    summary["sha256_prefix"] = hashlib.sha256(encoded).hexdigest()[:16]
    return summary


def configure_mlflow(tracking_uri: str, experiment_name: str) -> str:
    """Configure MLflow tracking URI, create local backing directory if needed, return exp ID."""
    if tracking_uri.startswith("sqlite:///"):
        db_rel = tracking_uri.replace("sqlite:///", "", 1)
        db_path = Path(db_rel)
        db_path.parent.mkdir(parents=True, exist_ok=True)

    mlflow.set_tracking_uri(tracking_uri)
    experiment = mlflow.set_experiment(experiment_name)
    return str(experiment.experiment_id)


def _flatten_params(params: dict[str, Any]) -> dict[str, str]:
    """Serialize parameters to MLflow-compatible flat strings."""
    cleaned: dict[str, str] = {}
    for key, val in params.items():
        if val is None:
            cleaned[key] = "none"
        elif isinstance(val, (dict, list, tuple)):
            cleaned[key] = json.dumps(val)
        else:
            cleaned[key] = str(val)
    return cleaned


def log_model_experiment_run(
    run_name: str,
    model_family: str,
    params: dict[str, Any],
    metrics: dict[str, float],
    dataset_fingerprint: dict[str, Any],
    artifact_paths: list[Path] | None = None,
    tags: dict[str, str] | None = None,
) -> str:
    """Log a single reproducible forecasting experiment run into MLflow and return run_id."""
    with mlflow.start_run(run_name=run_name) as run:
        run_tags = {
            "model_family": model_family,
            "dataset_sha256": str(dataset_fingerprint.get("sha256_prefix", "")),
            "dataset_rows": str(dataset_fingerprint.get("rows", 0)),
            "dataset_date_range": (
                f"{dataset_fingerprint.get('min_date')}_to_{dataset_fingerprint.get('max_date')}"
            ),
            "validation_strategy": "chronological_walk_forward",
        }
        if tags:
            run_tags.update(tags)
        mlflow.set_tags(run_tags)

        mlflow.log_params(_flatten_params(params))

        finite_metrics = {
            k: float(v)
            for k, v in metrics.items()
            if v is not None and not pd.isna(v)
        }
        if finite_metrics:
            mlflow.log_metrics(finite_metrics)

        if artifact_paths:
            for path in artifact_paths:
                if path.is_dir():
                    mlflow.log_artifacts(str(path), artifact_path=path.name)
                elif path.is_file():
                    mlflow.log_artifact(str(path))

        return str(run.info.run_id)


def register_champion_model(
    run_id: str,
    artifact_subpath: str,
    registered_model_name: str,
    model_name: str,
    model_family: str,
    category_wape_pct: float,
    dataset_fingerprint: dict[str, Any],
    alias: str = "champion",
) -> dict[str, Any]:
    """Register the winning model artifact in MLflow Model Registry and set a deployment alias."""
    client = MlflowClient()
    description = (
        "Production multi-horizon demand forecasting model selected via chronological "
        "4-fold walk-forward validation on Brazilian Olist e-commerce demand panels."
    )
    try:
        client.create_registered_model(name=registered_model_name, description=description)
    except MlflowException:
        client.update_registered_model(name=registered_model_name, description=description)

    run = client.get_run(run_id)
    source_uri = f"{run.info.artifact_uri.rstrip('/')}/{artifact_subpath}"
    version_desc = (
        f"{model_name} ({model_family}) | Category WAPE={category_wape_pct:.2f}% | "
        f"Dataset SHA-256={dataset_fingerprint.get('sha256_prefix', 'unknown')}"
    )
    mv = client.create_model_version(
        name=registered_model_name,
        source=source_uri,
        run_id=run_id,
        description=version_desc,
    )

    version_tags = {
        "model_name": model_name,
        "model_family": model_family,
        "category_wape_pct": f"{category_wape_pct:.4f}",
        "dataset_sha256": str(dataset_fingerprint.get("sha256_prefix", "")),
        "validation_strategy": "chronological_walk_forward",
    }
    for tag_key, tag_val in version_tags.items():
        client.set_model_version_tag(
            name=registered_model_name,
            version=str(mv.version),
            key=tag_key,
            value=tag_val,
        )

    client.set_registered_model_alias(
        name=registered_model_name,
        alias=alias,
        version=str(mv.version),
    )

    return {
        "registered_model_name": registered_model_name,
        "version": str(mv.version),
        "alias": alias,
        "model_uri": f"models:/{registered_model_name}@{alias}",
        "source_run_id": run_id,
        "model_name": model_name,
        "model_family": model_family,
        "category_wape_pct": round(float(category_wape_pct), 2),
        "dataset_sha256": str(dataset_fingerprint.get("sha256_prefix", "")),
    }


def get_registered_model_summary(
    registered_model_name: str,
    alias: str = "champion",
) -> dict[str, Any] | None:
    """Fetch active model version metadata for a registered model alias from MLflow."""
    client = MlflowClient()
    try:
        mv = client.get_model_version_by_alias(name=registered_model_name, alias=alias)
    except Exception:
        return None
    return {
        "registered_model_name": registered_model_name,
        "version": str(mv.version),
        "alias": alias,
        "model_uri": f"models:/{registered_model_name}@{alias}",
        "source_run_id": str(mv.run_id),
        "status": str(mv.status),
        "tags": dict(mv.tags) if mv.tags else {},
    }
