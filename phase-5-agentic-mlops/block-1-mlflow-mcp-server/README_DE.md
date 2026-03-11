# Block 5.1: MLflow MCP Server

## Was ist das?

Ein FastMCP-Server, der eine MLflow-Instanz über das Model Context Protocol
exponiert. Zwei API-Gruppen: Tracking (Experimente & Runs) und Model Registry
(Aliases & Deployments).

**Voraussetzung:** Eine laufende MLflow-Instanz (hier: im Kubernetes-Cluster).
Der Code ist ohne MLflow-Backend nicht lauffähig. In diesem Block wird der
Server lokal getestet (via `kubectl port-forward`). Das Cluster-Deployment
folgt in Block 5.3.

## Die 8 Tools

### Tracking API — Experimente & Runs

| Tool | Parameter | Beschreibung |
|------|-----------|--------------|
| `list_experiments` | `name_filter?` | Alle Experimente auflisten |
| `get_runs` | `experiment_id`, `max_results=20`, `filter_string=""` | Runs mit Metriken + Parametern |
| `get_run_details` | `run_id` | Detailansicht eines einzelnen Runs |
| `compare_runs` | `run_ids: list[str]` | Tabellarischer Metrik-Vergleich |
| `search_best_run` | `experiment_id`, `metric_name`, `order="desc"` | Besten Run nach Metrik finden |

### Model Registry API — Aliases & Deployments

| Tool | Parameter | Beschreibung |
|------|-----------|--------------|
| `list_registered_models` | `name_filter?` | Alle registrierten Modelle auflisten |
| `get_model_aliases` | `model_name` | Alle Aliases mit Version + Timestamp |
| `get_model_version_by_alias` | `model_name`, `alias` | Details einer spezifischen Version |

## Setup

```bash
# Port-Forwarding zur MLflow-Instanz
kubectl port-forward svc/mlflow 5000:5000 -n <namespace>
export MLFLOW_TRACKING_URI=http://localhost:5000

# Abhängigkeiten installieren
pip install -r requirements.txt
```

## Ausführung

### MCP Inspector (zum Testen)

```bash
mcp dev server.py
```

Der Inspector öffnet sich im Browser. Dort können alle 8 Tools interaktiv
getestet werden — ohne Agenten, direkt gegen die MLflow-Instanz.

### Als stdio-Server (für Agenten in Block 5.2)

```bash
python server.py
```

## Beispiel-Queries im Inspector

```
list_experiments()
→ Alle Experimente mit IDs

get_runs(experiment_id="1", max_results=5)
→ Die 5 neuesten Runs mit Metriken und Parametern

search_best_run(experiment_id="1", metric_name="f1_score")
→ Bester Run nach F1-Score

get_model_aliases(model_name="churn-model")
→ Live, Candidate, Staged, Previous mit Deployment-Datum

get_model_version_by_alias(model_name="churn-model", alias="Live")
→ Details der aktuell produktiven Version
```

## Fehlerbehandlung

Ungültige IDs, unbekannte Aliases oder Verbindungsprobleme werden als
`ToolError` (= `ValueError`) zurückgegeben — FastMCP gibt sie strukturiert
an den Client zurück, ohne den Server abzustürzen.

## Lesson Learned

**stdio-Transport ist kein geteilter Server.** Jeder Client startet seinen
eigenen Subprocess — kein Sharing zwischen Clients. Für den Cluster-Einsatz
mit mehreren Engineers muss der MCP-Server als eigenes Deployment mit
SSE/HTTP-Transport laufen. stdio ist nur für lokale, single-user Szenarien
geeignet.

**MLflow 3.x: Aliases leben am RegisteredModel, nicht an ModelVersion.**
`search_model_versions()` liefert leere Alias-Listen. Der richtige Weg:
`client.get_registered_model(name).aliases`. API-Dokumentation und
tatsächliches Verhalten können divergieren — besonders bei Versionssprüngen.

**ToolError = ValueError ist eine stille MCP-Konvention.** MCP 1.x hat
`ToolError` aus dem öffentlichen API entfernt. Der Workaround wurde bereits
in Phase 2 entdeckt und hier übernommen.
