# Block 5.1: MLflow MCP Server

## What Is This?

A FastMCP server that exposes an MLflow instance via the Model Context Protocol. Two API groups: Tracking (experiments & runs) and Model Registry (aliases & deployments).

**Prerequisite:** A running MLflow instance (here: in the Kubernetes cluster). The code is not functional without an MLflow backend. In this block, the server is tested locally (via `kubectl port-forward`). The cluster deployment follows in Block 5.3.

## The 8 Tools

### Tracking API -- Experiments & Runs

| Tool | Parameter | Description |
|------|-----------|-------------|
| `list_experiments` | `name_filter?` | List all experiments |
| `get_runs` | `experiment_id`, `max_results=20`, `filter_string=""` | Runs with metrics + parameters |
| `get_run_details` | `run_id` | Detailed view of a single run |
| `compare_runs` | `run_ids: list[str]` | Tabular metric comparison |
| `search_best_run` | `experiment_id`, `metric_name`, `order="desc"` | Find the best run by metric |

### Model Registry API -- Aliases & Deployments

| Tool | Parameter | Description |
|------|-----------|-------------|
| `list_registered_models` | `name_filter?` | List all registered models |
| `get_model_aliases` | `model_name` | All aliases with version + timestamp |
| `get_model_version_by_alias` | `model_name`, `alias` | Details of a specific version |

## Setup

```bash
# Port-forwarding to the MLflow instance
kubectl port-forward svc/mlflow 5000:5000 -n <namespace>
export MLFLOW_TRACKING_URI=http://localhost:5000

# Install dependencies
pip install -r requirements.txt
```

## Execution

### MCP Inspector (for testing)

```bash
mcp dev server.py
```

The Inspector opens in the browser. All 8 tools can be tested interactively there -- without an agent, directly against the MLflow instance.

### As stdio server (for agents in Block 5.2)

```bash
python server.py
```

## Example Queries in the Inspector

```
list_experiments()
→ All experiments with IDs

get_runs(experiment_id="1", max_results=5)
→ The 5 most recent runs with metrics and parameters

search_best_run(experiment_id="1", metric_name="f1_score")
→ Best run by F1 score

get_model_aliases(model_name="churn-model")
→ Live, Candidate, Staged, Previous with deployment date

get_model_version_by_alias(model_name="churn-model", alias="Live")
→ Details of the currently productive version
```

## Error Handling

Invalid IDs, unknown aliases, or connection problems are returned as `ToolError` (= `ValueError`) -- FastMCP returns them in a structured way to the client without crashing the server.

## Lesson Learned

**stdio transport is not a shared server.** Each client starts its own subprocess -- no sharing between clients. For cluster use with multiple engineers, the MCP server must run as its own deployment with SSE/HTTP transport. stdio is only suitable for local, single-user scenarios.

**MLflow 3.x: Aliases live on RegisteredModel, not on ModelVersion.** `search_model_versions()` returns empty alias lists. The correct approach: `client.get_registered_model(name).aliases`. API documentation and actual behavior can diverge -- especially across version upgrades.

**ToolError = ValueError is a silent MCP convention.** MCP 1.x removed `ToolError` from the public API. The workaround was already discovered in Phase 2 and adopted here.
