"""
server.py -- MLflow MCP Server

Exposes an MLflow instance via the Model Context Protocol (MCP).
Two API groups: Tracking (Experiments & Runs) and Model Registry (Aliases & Deployments).

Configuration:
    MLFLOW_TRACKING_URI: Environment variable for the MLflow instance.
                         Default: http://localhost:5000

Usage:
    mcp dev server.py                    # MCP Inspector in browser (for testing)
    python server.py                     # stdio transport (for agents)

Prerequisites:
    kubectl port-forward svc/mlflow 5000:5000 -n <namespace>
    export MLFLOW_TRACKING_URI=http://localhost:5000

Block: Phase 5, Block 5.1 -- MLflow MCP Server
"""

import logging
import os
from datetime import datetime

from mcp.server.fastmcp import FastMCP
from mlflow.exceptions import MlflowException
from mlflow.tracking import MlflowClient

# In MCP 1.x a plain ValueError is returned as a tool error.
ToolError = ValueError

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s")
logger = logging.getLogger(__name__)

# =============================================================================
# Configuration
# =============================================================================

MLFLOW_TRACKING_URI = os.getenv("MLFLOW_TRACKING_URI", "http://localhost:5000")
client = MlflowClient(tracking_uri=MLFLOW_TRACKING_URI)
logger.info(f"MLflow MCP Server -- Tracking URI: {MLFLOW_TRACKING_URI}")

mcp = FastMCP("MLflow Server")


# =============================================================================
# Helper: Timestamp formatting
# =============================================================================


def _fmt_ts(timestamp_ms: int | None) -> str:
    """Formats an MLflow timestamp (milliseconds) as a human-readable date."""
    if timestamp_ms is None:
        return "—"
    return datetime.fromtimestamp(timestamp_ms / 1000).strftime("%Y-%m-%d %H:%M:%S")


# =============================================================================
# Tracking API -- Experiments & Runs
# =============================================================================


@mcp.tool()
def list_experiments(name_filter: str = "") -> str:
    """Lists all MLflow experiments.

    Args:
        name_filter: Optional name filter (case-insensitive substring search).
                     Empty = all experiments.
    """
    experiments = client.search_experiments()

    if name_filter:
        experiments = [e for e in experiments if name_filter.lower() in e.name.lower()]

    if not experiments:
        hint = f" (Filter: '{name_filter}')" if name_filter else ""
        return f"Keine Experimente gefunden{hint}."

    lines = [f"Experimente ({len(experiments)}):"]
    for exp in experiments:
        lines.append(f"  ID: {exp.experiment_id:>4} | {exp.name} | {exp.lifecycle_stage}")

    return "\n".join(lines)


@mcp.tool()
def get_runs(
    experiment_id: str,
    max_results: int = 20,
    filter_string: str = "",
) -> str:
    """Lists runs of an experiment with metrics and parameters.

    Args:
        experiment_id: ID of the experiment (from list_experiments).
        max_results: Maximum number of runs (default: 20).
        filter_string: MLflow filter expression, e.g. "metrics.f1_score > 0.9"
                       or "params.learning_rate = '0.001'". Empty = no filter.
    """
    try:
        runs = client.search_runs(
            experiment_ids=[experiment_id],
            max_results=max_results,
            filter_string=filter_string,
            order_by=["start_time DESC"],
        )
    except MlflowException as e:
        raise ToolError(f"Experiment '{experiment_id}' nicht gefunden oder ungueltig: {e}")

    if not runs:
        hint = f" (Filter: '{filter_string}')" if filter_string else ""
        return f"Keine Runs in Experiment '{experiment_id}' gefunden{hint}."

    lines = [f"Runs in Experiment '{experiment_id}' ({len(runs)} von max {max_results}):"]
    for run in runs:
        lines.append(
            f"\nRun: {run.info.run_id} | Status: {run.info.status} | Start: {_fmt_ts(run.info.start_time)}"
        )
        if run.data.params:
            lines.append("  Parameter:")
            for k, v in sorted(run.data.params.items()):
                lines.append(f"    {k}: {v}")
        if run.data.metrics:
            lines.append("  Metriken:")
            for k, v in sorted(run.data.metrics.items()):
                lines.append(f"    {k}: {v:.4f}" if isinstance(v, float) else f"    {k}: {v}")
        lines.append("  ---")

    return "\n".join(lines)


@mcp.tool()
def get_run_details(run_id: str) -> str:
    """Returns all details of a single run.

    Args:
        run_id: Run ID (from get_runs or get_model_version_by_alias).
    """
    try:
        run = client.get_run(run_id)
    except MlflowException as e:
        raise ToolError(f"Run '{run_id}' nicht gefunden: {e}")

    info = run.info
    lines = [
        f"Run: {info.run_id}",
        f"  Experiment:  {info.experiment_id}",
        f"  Status:      {info.status}",
        f"  Start:       {_fmt_ts(info.start_time)}",
        f"  Ende:        {_fmt_ts(info.end_time)}",
    ]

    if run.data.params:
        lines.append("\n  Parameter:")
        for k, v in sorted(run.data.params.items()):
            lines.append(f"    {k}: {v}")

    if run.data.metrics:
        lines.append("\n  Metriken:")
        for k, v in sorted(run.data.metrics.items()):
            lines.append(f"    {k}: {v:.4f}" if isinstance(v, float) else f"    {k}: {v}")

    relevant_tags = {k: v for k, v in run.data.tags.items() if not k.startswith("mlflow.")}
    if relevant_tags:
        lines.append("\n  Tags:")
        for k, v in sorted(relevant_tags.items()):
            lines.append(f"    {k}: {v}")

    return "\n".join(lines)


@mcp.tool()
def compare_runs(run_ids: list[str]) -> str:
    """Compares multiple runs in a table by metrics and parameters.

    Args:
        run_ids: List of run IDs (2-10 runs recommended).
    """
    if len(run_ids) < 2:
        raise ToolError("Mindestens 2 Run-IDs erforderlich fuer einen Vergleich.")

    runs = []
    for run_id in run_ids:
        try:
            runs.append(client.get_run(run_id))
        except MlflowException as e:
            raise ToolError(f"Run '{run_id}' nicht gefunden: {e}")

    # Collect all metric and parameter keys
    all_metrics = sorted({k for r in runs for k in r.data.metrics})
    all_params = sorted({k for r in runs for k in r.data.params})

    short_ids = [r.info.run_id[:8] for r in runs]
    col_w = 14
    header = f"{'Schluessel':<24}" + "".join(f"{sid:<{col_w}}" for sid in short_ids)
    sep = "-" * len(header)

    lines = [f"Vergleich von {len(runs)} Runs:", header, sep]

    if all_metrics:
        lines.append("Metriken:")
        for metric in all_metrics:
            row = f"  {metric:<22}"
            for run in runs:
                val = run.data.metrics.get(metric)
                cell = f"{val:.4f}" if isinstance(val, float) else ("—" if val is None else str(val))
                row += f"{cell:<{col_w}}"
            lines.append(row)

    if all_params:
        lines.append("Parameter:")
        for param in all_params:
            row = f"  {param:<22}"
            for run in runs:
                val = run.data.params.get(param, "—")
                row += f"{str(val)[:col_w - 1]:<{col_w}}"
            lines.append(row)

    return "\n".join(lines)


@mcp.tool()
def search_best_run(
    experiment_id: str,
    metric_name: str,
    order: str = "desc",
) -> str:
    """Finds the best run of an experiment by a metric.

    Args:
        experiment_id: ID of the experiment (from list_experiments).
        metric_name: Name of the metric, e.g. "f1_score" or "loss".
        order: "desc" = highest value wins (default), "asc" = lowest value wins.
    """
    if order not in ("desc", "asc"):
        raise ToolError(f"order muss 'desc' oder 'asc' sein, nicht '{order}'.")

    order_expr = f"metrics.{metric_name} {'DESC' if order == 'desc' else 'ASC'}"

    try:
        runs = client.search_runs(
            experiment_ids=[experiment_id],
            max_results=1,
            order_by=[order_expr],
        )
    except MlflowException as e:
        raise ToolError(f"Suche fehlgeschlagen — Experiment oder Metrik ungueltig: {e}")

    if not runs:
        return f"Keine Runs mit Metrik '{metric_name}' in Experiment '{experiment_id}' gefunden."

    run = runs[0]
    best_val = run.data.metrics.get(metric_name)
    lines = [
        f"Bester Run nach '{metric_name}' ({order.upper()}) in Experiment '{experiment_id}':",
        f"  Run ID:  {run.info.run_id}",
        f"  Status:  {run.info.status}",
        f"  Start:   {_fmt_ts(run.info.start_time)}",
        f"  {metric_name}: {best_val:.4f}" if isinstance(best_val, float) else f"  {metric_name}: {best_val}",
    ]

    if run.data.params:
        lines.append("  Parameter:")
        for k, v in sorted(run.data.params.items()):
            lines.append(f"    {k}: {v}")

    if run.data.metrics:
        lines.append("  Alle Metriken:")
        for k, v in sorted(run.data.metrics.items()):
            lines.append(f"    {k}: {v:.4f}" if isinstance(v, float) else f"    {k}: {v}")

    return "\n".join(lines)


# =============================================================================
# Model Registry API -- Aliases & Deployments
# =============================================================================


@mcp.tool()
def list_registered_models(name_filter: str = "") -> str:
    """Lists all registered models in the MLflow Model Registry.

    Args:
        name_filter: Optional name filter (case-insensitive substring search).
                     Empty = all models.
    """
    models = client.search_registered_models()

    if name_filter:
        models = [m for m in models if name_filter.lower() in m.name.lower()]

    if not models:
        hint = f" (Filter: '{name_filter}')" if name_filter else ""
        return f"Keine registrierten Modelle gefunden{hint}."

    lines = [f"Registrierte Modelle ({len(models)}):"]
    for model in models:
        updated = _fmt_ts(model.last_updated_timestamp)
        num_versions = len(model.latest_versions) if model.latest_versions else 0
        lines.append(f"  {model.name} | Aktualisiert: {updated} | Tracked versions: {num_versions}")

    return "\n".join(lines)


@mcp.tool()
def get_model_aliases(model_name: str) -> str:
    """Lists all aliases of a model with version and deployment info.

    Args:
        model_name: Exact model name (from list_registered_models).
    """
    try:
        rm = client.get_registered_model(model_name)
    except MlflowException as e:
        raise ToolError(f"Modell '{model_name}' nicht gefunden: {e}")

    # In MLflow 3.x aliases are attached to the RegisteredModel object, not ModelVersion.
    # rm.aliases is a list of objects with .alias and .version attributes.
    raw_aliases = getattr(rm, "aliases", None) or []

    if not raw_aliases:
        return f"Modell '{model_name}' hat keine Aliases gesetzt."

    alias_entries = []
    for alias_obj in raw_aliases:
        alias_name = alias_obj.alias if hasattr(alias_obj, "alias") else str(alias_obj)
        version = alias_obj.version if hasattr(alias_obj, "version") else "?"

        # Load version details for timestamp and run ID
        try:
            mv = client.get_model_version(model_name, version)
            created_at = _fmt_ts(mv.creation_timestamp)
            run_id = mv.run_id or "—"
        except MlflowException:
            created_at = "—"
            run_id = "—"

        alias_entries.append({
            "alias": alias_name,
            "version": version,
            "created_at": created_at,
            "run_id": run_id,
        })

    # Sort by well-known alias names
    priority = {"live": 0, "champion": 1, "prod": 2, "candidate": 3, "staged": 4, "previous": 5}
    alias_entries.sort(key=lambda x: (priority.get(x["alias"].lower(), 99), x["alias"]))

    lines = [f"Aliases fuer Modell '{model_name}' ({len(alias_entries)}):"]
    for entry in alias_entries:
        lines.append(
            f"  {entry['alias']:<14} → Version {entry['version']:>3} | "
            f"Deployed: {entry['created_at']} | Run: {entry['run_id'][:8]}"
        )

    return "\n".join(lines)


@mcp.tool()
def get_model_version_by_alias(model_name: str, alias: str) -> str:
    """Returns details of a model version referenced by an alias.

    Args:
        model_name: Exact model name (from list_registered_models).
        alias: Name of the alias, e.g. "Live", "Candidate", "Staged", "Previous".
    """
    try:
        mv = client.get_model_version_by_alias(model_name, alias)
    except MlflowException as e:
        raise ToolError(
            f"Alias '{alias}' fuer Modell '{model_name}' nicht gefunden. "
            f"Verfuegbare Aliases mit get_model_aliases pruefen. Details: {e}"
        )

    lines = [
        f"Modell: {model_name} | Alias: {alias}",
        f"  Version:     {mv.version}",
        f"  Status:      {mv.status}",
        f"  Deployed am: {_fmt_ts(mv.creation_timestamp)}",
        f"  Run ID:      {mv.run_id}",
    ]

    if mv.description:
        lines.append(f"  Beschreibung: {mv.description}")

    if mv.tags:
        lines.append("  Tags:")
        for k, v in mv.tags.items():
            lines.append(f"    {k}: {v}")

    return "\n".join(lines)


# =============================================================================
# Entry point
# =============================================================================

if __name__ == "__main__":
    mcp.run(transport="stdio")
