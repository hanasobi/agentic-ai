# Block 3.1: Supervisor-Agent

## Problemstellung

In Phase 2 haben wir einzelne Agenten gebaut. Jetzt geht es um die Frage:
Wann braucht man mehrere spezialisierte Agenten — und wie koordiniert man sie?
Dieser Block implementiert das Supervisor-Muster am Beispiel eines
DevOps Incident-Response-Systems.

## LangGraph-Pattern im Überblick

Eine der wichtigsten Architekturentscheidungen beim Bau von LangGraph-Agenten:

| Pattern | Struktur | State | Routing | Use Case |
|---------|----------|-------|---------|----------|
| **A: Fixer Graph** | Nodes + Edges | Explizit | Im Graph verdrahtet | Bekannte Workflows |
| **B: Single-Agent** | bind_tools + ToolNode | Message-History | LLM entscheidet dynamisch | Offene Research-Tasks |
| **C: Supervisor** | Supervisor + Sub-Graphen | Explizit | Supervisor-LLM | Spezialisierte Sub-Agenten |

**Pattern A** ist das einfachste und deterministischste — aber starr.
**Pattern B** ist das flexibelste — aber am wenigsten kontrollierbar.
**Pattern C** balanciert Flexibilität und Struktur durch explizite Delegation.

Diese Liste ist nicht abschließend — weitere Pattern werden ergänzt.

### Wann welches Pattern?

**Faustregel:**
1. Ist die Reihenfolge der Schritte immer gleich? → Pattern A (Pipeline)
2. Sind die Schritte situativ, Sub-Aufgaben einfach? → Pattern B
3. Sind die Schritte situativ, Sub-Aufgaben komplex? → Pattern C (Supervisor)

Das entscheidende Kriterium: wenn die Reihenfolge nicht im Voraus bekannt
ist und anhand unstrukturierter Daten situativ entschieden werden muss,
ist der Supervisor das richtige Pattern.

## Konzept: Supervisor-Muster

### Architektur

```
                    ┌─────────────────────────────────┐
                    │         Supervisor-Graph         │
                    │                                  │
         Incident   │  ┌──────────┐                   │
    ────────────────►  │Supervisor│ (LLM-Routing)      │
                    │  └────┬─────┘                   │
                    │       │ conditional edges         │
                    │  ┌────▼──────────────────────┐  │
                    │  │  log_analyst  │ runbook    │  │
                    │  │  (Sub-Graph)  │ (Sub-Graph)│  │
                    │  │               │ reporter   │  │
                    │  └───────────────┴────────────┘  │
                    │       │ zurück zum Supervisor    │
                    └───────┼─────────────────────────┘
                            │
                         Report
```

### Workflow

```
START → supervisor → log_analyst → supervisor → runbook_agent → supervisor → reporter → supervisor → FINISH
```

Der Supervisor entscheidet nach jedem Sub-Agenten was als nächstes passiert.
Sub-Agenten geben nie selbst an wen sie als nächstes aufrufen — das ist
Aufgabe des Supervisors (Separation of Concerns).

### Feedback-Loop

```
START → supervisor → log_analyst (Datei nicht gefunden) → supervisor → FINISH
```

Wenn der Log-Analyst die Log-Datei nicht findet, signalisiert er dem Supervisor
via `feedback`-Feld. Der Supervisor bricht sauber ab statt zu crashen.

**Wichtig:** Dies ist ein Fehler-Abbruch, kein echter iterativer Loop.
Ein echter Feedback-Loop würde den Agenten mehrmals durchlaufen lassen:
`reporter → supervisor → "unvollständig" → log_analyst (nochmal) → ...`

## Implementierung

### Technische Schlüsselkonzepte

**1. Sub-Agenten als Nodes (nicht als Tools)**

```python
builder.add_node("log_analyst", create_log_analyst())  # kompilierter Sub-Graph
```

Jeder Sub-Agent ist ein eigenständig kompilierter Graph. Gegensatz zu
Pattern B wo `bind_tools + ToolNode` genutzt wird:

- `bind_tools` → sagt dem LLM welche Tools existieren (Beschreibung)
- `ToolNode` → führt Tool-Calls tatsächlich aus
- Sub-Graph als Node → vollständiger Agent mit eigener Logik

**2. Structured Output für sicheres Routing**

```python
class SupervisorDecision(BaseModel):
    next: Literal["log_analyst", "runbook_agent", "reporter", "FINISH"]
    reason: str

decision = llm.with_structured_output(SupervisorDecision).invoke(...)
```

`Literal` begrenzt die möglichen Werte hart — das LLM kann keinen ungültigen
Routing-Wert zurückgeben. Ohne Pydantic müsste man selbst validieren.

**3. Supervisor ist konzeptuell der Router**

Der Supervisor-Node trifft die Entscheidung, die conditional edge leitet weiter.
Das ist LangGraph-Konvention: Entscheidung und Routing sind immer getrennt.

```python
def route(state: IncidentState) -> str:
    return state["next"]  # nur Durchreicher, Entscheidung trifft der Node

builder.add_conditional_edges("supervisor", route, {...})
```

**4. Expliziter State vs. Message-History**

Expliziter State ist hier richtig — obwohl der Supervisor dynamisch routet:

```python
class IncidentState(TypedDict):
    log_analysis: str    # kommt vom Log-Analyst
    runbook: str         # kommt vom Runbook-Agent
    report: str          # kommt vom Reporter
```

Die Felder sind bekannt bevor der erste Agent läuft. Der Supervisor prüft
`state.get('log_analysis')` statt die Konversationshistorie zu parsen.

**Faustregel für State-Wahl:**
- Message-History → wenn State unstrukturiert und dynamisch wächst (Research)
- Expliziter State → wenn Felder bekannt sind, egal ob Graph fix oder dynamisch

## Bekannte Schwächen dieser Implementierung

### Halluzination im Reporter

Der Reporter erhält freien Text und halluziniert:
- Erfundene Code-Beispiele die nicht in den Logs stehen
- Konkrete Zahlen die nicht aus den Quellen stammen
- PR-Nummern, Sign-off-Tabellen die nicht existieren

**Lösung:** `with_structured_output` für alle Sub-Agenten:

```python
# Log-Analyst
class LogAnalysis(BaseModel):
    category: Literal["oom", "timeout", "unknown"]
    severity: Literal["critical", "high", "medium", "low"]
    patterns: list[str]
    summary: str

# Runbook-Agent
class RunbookResult(BaseModel):
    sofortmassnahmen: list[str]
    befehle: list[str]
    naechste_schritte: list[str]
```

Wenn jeder Agent nur validierte, strukturierte Outputs zurückgibt, kann
der Reporter nur damit arbeiten — Halluzination ist strukturell nicht möglich.

### Supervisor-Overhead

4 LLM-Calls für den Supervisor bei einem Workflow der eigentlich immer
dieselbe Reihenfolge hat. Eine Pipeline (Pattern A) wäre hier effizienter.
Der Supervisor macht Sinn wenn die Reihenfolge wirklich situativ ist.

## Einsatzbereich

Für kritische Workflows (Compliance, Finanzen, Incident-Response mit
verbindlichen Maßnahmen) sind deterministische Orchestratoren die sicherere
Wahl. Agenten dort einsetzen, wo Flexibilität den Mehraufwand rechtfertigt —
und wo die Qualität des Outputs ausreichend sichergestellt werden kann.

## Lessons Learned

**Der Supervisor orchestriert Agenten, keine Tools.** Der entscheidende Unterschied
zu Pattern B (Single-Agent): Bei Pattern B gibt es einen zentralen ToolNode,
der alle Tool-Calls abwickelt. Beim Supervisor ist jeder Sub-Agent ein vollständig
kompilierter Graph mit eigenem LLM-Call, eigenem State und eigenen Tools. Der
Supervisor entscheidet nur, wen er als nächstes aufruft — die Ausführung ist
komplett delegiert.

**Der Supervisor ist ein reiner Router.** Er führt keine Aufgaben aus, er trifft
nur Routing-Entscheidungen. Nach jedem Sub-Agenten kehrt der Control Flow zum
Supervisor zurück — der Sub-Agent signalisiert nie selbst, wer als nächstes dran
ist. Das ist Separation of Concerns: Routing ist Supervisor-Aufgabe, Ausführung
ist Sub-Agenten-Aufgabe.

**Structured Output macht Routing sicher.** Mit `Literal["log_analyst",
"runbook_agent", "reporter", "FINISH"]` kann das LLM keinen ungültigen
Routing-Wert zurückgeben — die Laufzeit-Validierung ist strukturell garantiert.
Das ersetzt fragile String-Parsing auf LLM-Outputs.

**Supervisor-Overhead hat seinen Preis.** Vier LLM-Calls nur für Routing, obwohl
der Workflow in diesem Beispiel fast immer dieselbe Reihenfolge durchläuft. Eine
Pipeline (Pattern A) wäre hier effizienter. Der Supervisor lohnt sich nur, wenn
die Reihenfolge der Sub-Agenten wirklich situativ und vom Kontext abhängig ist —
nicht wenn man nur das Supervisor-Pattern demonstrieren möchte.

**Non-deterministisches Routing erschwert Debugging fundamental.** Im Gegensatz
zu deterministischen Orchestratoren (Airflow, Prefect) kann ein Supervisor bei
gleichem Input unterschiedlich routen. Das macht Reproduzierbarkeit schwierig —
sowohl für Testing als auch für Incident-Analyse. Tracing (Phase 4/5) wird damit
zur Pflicht, nicht zur Option.

## Setup

```bash
pip install -r requirements.txt
# ANTHROPIC_API_KEY in .env setzen
```

## Ausführung

```bash
python main.py
```

## Dateistruktur

```
block-1-supervisor-agent/
  state.py              # IncidentState (geteilt)
  agents/
    supervisor.py       # Supervisor-Graph + Routing
    log_analyst.py      # Log-Analyse Sub-Graph
    runbook_agent.py    # Runbook-Lookup Sub-Graph
    reporter.py         # Report-Erstellung Sub-Graph
  main.py               # Einstiegspunkt
  simulation/
    logs/app.log        # Simulierte OOM-Logs
    runbooks/oom.md     # OOM-Runbook
    runbooks/timeout.md # Timeout-Runbook
  requirements.txt
  README.md
```
