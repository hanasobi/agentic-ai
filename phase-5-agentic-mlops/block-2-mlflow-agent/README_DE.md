# Block 5.2: MLflow Analysis Agent

## Was ist das?

Ein LangGraph ReAct-Agent, der über MCP auf die MLflow-Instanz zugreift.
Der Agent nutzt den MCP-Server aus Block 5.1 als Tool-Provider und
führt einen interaktiven Terminal-Loop für Multi-Turn-Konversationen.

## Architektur

```
[START] → [agent] → [tools] → [agent] → ... → [END]
              |                                    ^
              | keine Tool-Calls mehr              |
              +------------------------------------+
```

- **agent-Node:** LLM (hier noch extern: Claude Sonnet) entscheidet welche Tools aufgerufen werden
- **tools-Node:** `ToolNode` führt MCP-Tool-Calls aus und schreibt Ergebnisse als `ToolMessage` zurück
- **Routing:** `tools_condition` prüft ob `tool_calls` in der LLM-Response vorhanden sind
- **Checkpointer:** `MemorySaver` hält Konversationshistorie pro `thread_id` im Speicher

## Dateien

```
block-2-mlflow-agent/
  graph.py           # LangGraph StateGraph mit ReAct-Loop
  main.py            # Terminal-Loop mit MCP-Client
  state.py           # AgentState (TypedDict mit add_messages Reducer)
  requirements.txt
```

## Setup

```bash
# Port-Forward zur MLflow-Instanz
kubectl port-forward svc/mlflow 5000:80 -n <namespace>
export MLFLOW_TRACKING_URI=http://localhost:5000
export ANTHROPIC_API_KEY=...

# Dependencies installieren
pip install -r requirements.txt
```

## Ausführung

```bash
python main.py
```

Der Agent startet einen interaktiven Loop. Beispiel-Fragen:

```
Frage: Welche Experimente gibt es?
Frage: Zeig mir die Runs vom ersten Experiment.
Frage: Welche Modelle sind im Status Live?
```

![Erste Frage: Welche Experimente gibt es?](images/execution-question-1.png)

![Folgefrage: Zeig mir die Runs vom ersten Experiment](images/execution-question-2.png)

Gleiche `thread_id` = Konversation setzt sich fort (Multi-Turn).
`exit` oder `quit` beendet den Agent.

## Lesson Learned

**ToolNode übernimmt mehr als erwartet.** Er macht Tool-Lookup
(Name → Python-Funktion), Argument-Übergabe (JSON → kwargs),
Fehlerbehandlung (Exception → ToolMessage) und State-Update. Der
Agent-Node entscheidet nur *was* aufgerufen wird, ToolNode kümmert sich
um das *wie*.

**"tools" ist ein Magic String.** `tools_condition` gibt hardcoded den
String `"tools"` zurück. Der Node-Name muss exakt so heißen — kein
Compile-Error, kein Type-Check. Ein Tippfehler (`"tool"` statt `"tools"`)
führt zu einem Laufzeitfehler. Workaround: explizites Mapping als drittes
Argument an `add_conditional_edges`.

**MemorySaver ist bewusst In-Memory.** Kein Default für Persistenz —
bei Prozess-Ende ist die History weg. Für Block 5.3 (Cluster) wird
`AsyncSqliteSaver` benötigt, damit Sessions Neustarts überleben.
