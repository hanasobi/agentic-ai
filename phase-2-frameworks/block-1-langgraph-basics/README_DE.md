# Block 2.1: Framework-Abstraktion (LangGraph)

## Problemstellung

In Phase 1 haben wir einen ReAct-Agenten komplett manuell implementiert — einen Loop mit Tool-Aufrufen, direkt gegen die Anthropic API. Das funktioniert, hat aber klare Grenzen:

- **Kein persistierbarer State:** Bei einem Crash startet der Agent von vorne.
- **Keine bedingten Verzweigungen:** Der Loop ist linear — „führe Tools aus, bis fertig."
- **Kein standardisiertes State Management:** Der State lebt nur im Speicher als Python-Liste.
- **Kein strukturiertes Tracing:** Einzelne Schritte sind nur über selbstgebautes Logging sichtbar (AgentStep), nicht über standardisierte Traces.
- **Keine Grundlage für Multi-Agenten-Systeme:** Der monolithische Loop lässt sich nicht in Subgraphen zerlegen oder mit anderen Agenten kombinieren.

Die Frage für diesen Block: Was bringt ein Framework wie **LangGraph**, und lohnt sich der Abstraktions-Overhead?

## Konzept

### LangGraph in einem Satz

LangGraph modelliert Agenten als **gerichtete Graphen mit Zyklen** — Knoten sind Funktionen, Kanten bestimmen den Kontrollfluss, und der State fließt typisiert durch den gesamten Graphen.

### Die drei Kernkonzepte

**StateGraph:** Der Graph selbst. Er bekommt ein State-Schema (TypedDict) und orchestriert, welcher Knoten wann ausgeführt wird. Anders als eine lineare Pipeline kann ein StateGraph Zyklen haben — genau das, was wir für den ReAct-Loop brauchen.

**Nodes (Knoten):** Jeder Knoten ist eine Python-Funktion, die den aktuellen State liest, etwas tut (LLM aufrufen, API anfragen, Daten transformieren) und ein Dictionary mit den geänderten Feldern zurückgibt. LangGraph merged die Änderungen automatisch in den Gesamt-State.

**Edges (Kanten):** Kanten verbinden Knoten und bestimmen den Kontrollfluss. Feste Kanten (`add_edge`) definieren einen fixen Übergang. **Conditional Edges** sind Funktionen, die den State ansehen und entscheiden, welcher Knoten als nächstes kommt — hier passiert die Intelligenz der Orchestrierung.

### Vergleich: Manueller ReAct vs. LangGraph

| Aspekt | Phase 1 (manuell) | Phase 2 (LangGraph) |
|--------|-------------------|---------------------|
| Kontrollfluss | `for step in range(max_steps)` | StateGraph mit Edges |
| State | Python-Liste (`messages`) | TypedDict mit Merge-Semantik |
| Verzweigungen | `if/else` im Loop | Conditional Edges |
| Crash-Recovery | Neustart von vorne | SQLite-Checkpointing |
| Testbarkeit | Ganzen Loop mocken | Knoten einzeln testbar |

### Checkpointing und Konfiguration

LangGraph kann den State nach jedem Knoten persistieren. Der Checkpointer ist austauschbar — in diesem Block nutzen wir `SqliteSaver` (lokal, keine Infrastruktur nötig), für Produktion gibt es u.a. `PostgresSaver`. Beim Ausführen des Graphen wird neben dem initialen State auch eine **Konfiguration** übergeben:

```python
config = {
    "configurable": {"thread_id": "research-001"},
    "recursion_limit": 50
}
result = graph.invoke(initial_state, config=config)
```

Die `thread_id` identifiziert den Checkpoint-Strang — dieselbe ID ermöglicht Crash-Recovery (Wiederaufnahme bei Schritt N) und parallele Sessions mit getrenntem State. Der `recursion_limit` (Default: 25) ist ein **globales** Limit über alle Knotenausführungen (Supersteps) hinweg — nicht pro Zyklus. In unserem Research-Agenten verbraucht ein Durchlauf (plan → research → evaluate) 3 Supersteps; bei Limit 25 wären also maximal ~8 Iterationen möglich. Für zyklusspezifische Limits ist der eigene State die bessere Lösung (wie `max_iterations` im Research-Agenten).

## Umsetzung

### Architektur des Research-Agenten

```
[START] --> [plan] --> [research] --> [evaluate]
               ^                         |
               |                    Qualität OK?
               |                    Nein: zurück
               +-----------<-----------+
                                    Ja: weiter
                                         |
                                    [summarize] --> [END]
```

### State-Schema (`state.py`)

```python
class ResearchState(TypedDict):
    query: str                                        # Forschungsfrage
    search_queries: list[str]                         # Vom Plan-Node generiert
    sources: Annotated[list[str], operator.add]       # Akkumulierte Quellen
    summary: str                                      # Finale Zusammenfassung
    quality_score: float                              # 0.0 - 1.0
    quality_feedback: str                             # Feedback bei ungenügender Qualität
    iteration: int                                    # Aktuelle Iteration
    max_iterations: int                               # Guardrail
```

Die `Annotated[list[str], operator.add]`-Annotation bei `sources` ist entscheidend: Sie sorgt dafür, dass neue Quellen an die bestehende Liste **angehängt** werden, statt sie zu überschreiben. Ohne diese Annotation würden bei jedem Research-Durchlauf die vorherigen Quellen verloren gehen.

### Knoten im Detail

**plan_node** — Generiert 2-3 Suchbegriffe aus der Forschungsfrage per LLM (Structured Output mit Pydantic). Bei erneutem Durchlauf wird das `quality_feedback` aus der vorherigen Bewertung mitgegeben, damit die neuen Suchbegriffe gezielt Lücken schließen.

**research_node** — Führt für jeden Suchbegriff eine DuckDuckGo-Suche durch (`duckduckgo-search`). Ergebnisse werden als formatierte Strings akkumuliert. Fehlerbehandlung: Wenn eine Suche fehlschlägt, werden die erfolgreichen Ergebnisse behalten.

**evaluate_node** — Bewertet die gesammelten Quellen per LLM auf Relevanz, Abdeckung und Qualität (Score 0.0 - 1.0, Structured Output). Gibt bei niedrigem Score konkretes Feedback, welche Aspekte fehlen.

**summarize_node** — Erstellt eine strukturierte Zusammenfassung aller Quellen per LLM.

### Routing-Logik

Die `route_after_evaluation`-Funktion entscheidet nach der Bewertung:

- **Score >= 0.7:** Weiter zur Zusammenfassung.
- **Iteration >= max_iterations:** Zusammenfassung erzwingen (Guardrail).
- **Sonst:** Zurück zum Plan-Knoten für einen weiteren Recherche-Durchlauf.

### Graph-Aufbau (`graph.py`)

```python
builder = StateGraph(ResearchState)

builder.add_node("plan", plan_node)
builder.add_node("research", research_node)
builder.add_node("evaluate", evaluate_node)
builder.add_node("summarize", summarize_node)

builder.add_edge(START, "plan")
builder.add_edge("plan", "research")
builder.add_edge("research", "evaluate")
builder.add_conditional_edges("evaluate", route_after_evaluation,
    {"plan": "plan", "summarize": "summarize"})
builder.add_edge("summarize", END)

graph = builder.compile(checkpointer=checkpointer)
```

## Ergebnis

### Setup

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY="sk-..."
python main.py
```

### Dateistruktur

```
block-1-langgraph-basics/
  state.py          # TypedDict State-Schema
  nodes.py          # 4 Node-Funktionen + Routing
  graph.py          # StateGraph-Definition + Checkpointer
  main.py           # Einstiegspunkt
  test_nodes.py     # 20 Unit-Tests
  test_graph.py     # 7 Integrationstests
  requirements.txt  # Abhängigkeiten
```

### Tests

- **20 Unit-Tests** für die einzelnen Knoten und die Routing-Logik
- **7 Integrationstests** für die Graph-Topologie und Checkpointing
- Alle Tests laufen ohne API-Aufrufe (vollständig gemockt)

## Lessons Learned

**Expliziter State ist der Kern von LangGraph.** In Phase 1 lebte der State implizit
in einer Python-Liste (`messages`). LangGraph macht State explizit und typisiert
(TypedDict) — das ist keine Bequemlichkeit, sondern Voraussetzung für alles andere:
Checkpointing, Testbarkeit einzelner Nodes, Debugging über Traces.

**Update-Semantik muss deklariert werden.** Jeder Node gibt nur partielle Änderungen
zurück. Ob LangGraph dabei den alten Wert überschreibt oder erweitert, bestimmt
die Annotation im State-Schema:

```python
# Überschreiben (Standard): neuer Wert ersetzt alten
summary: str

# Anhängen: neue Einträge werden akkumuliert, nicht ersetzt
sources: Annotated[list[str], operator.add]
```

Der zweite Fall ist überall dort notwendig, wo ein Agent über mehrere Schritte
Daten sammelt. Falsche Update-Semantik ist ein stiller Fehler — der Code läuft,
aber Zwischenergebnisse gehen verloren.

**LangGraph bietet Checkpointing out-of-the-box für Agenten-Runs.** Bei einem Crash an Schritt N startet man bei N neu, nicht bei 0. Die `thread_id` ist dabei entscheidend — sie bestimmt, welcher Checkpoint-Strang geladen wird. Wichtig: LangGraph räumt alte Checkpoints nicht automatisch auf. Garbage Collection (z.B. alte Threads löschen) muss selbst implementiert werden.

**Bedingte Kanten mit LLM-Judge sind mit Vorsicht zu genießen.** Wenn das LLM die Qualität
immer als „gut genug" bewertet, wird der Loop nie genutzt — der Agent hat faktisch
nur eine Chain. Das Gegenteil (immer zu streng) erzwingt jedes Mal den Guardrail.
Beides ist ein stiller Fehler: Der Agent terminiert normal, aber der iterative
Verbesserungszyklus findet nicht statt. Eine mögliche Absicherung: deterministische
Mindestchecks vor dem LLM-Judge (z.B. `len(sources) >= 5`).
