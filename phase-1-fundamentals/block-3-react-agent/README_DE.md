# Block 1.3 – Einen Agent bauen (ReAct-Loop)

> **Kontext:** Dritter Block in Phase 1 – vom Tool-Use-Experiment zum vollstaendigen Agenten
> **Voraussetzung:** Block 1.2 (Tool Use)
> **Ergebnis:** Ein funktionierender ReAct-Agent, gebaut von Grund auf ohne Framework

---

## Problemstellung

In Block 1.2 haben wir den Tool-Use-Flow isoliert untersucht: ein LLM-Call,
ein Tool-Call, eine Antwort. Aber was, wenn die Aufgabe **mehrere Schritte**
braucht? Was, wenn das LLM erst auf Wikipedia nachschlagen und dann mit dem
Ergebnis rechnen muss?

Dafuer brauchen wir einen **Loop** – den ReAct-Loop. Er macht aus einem
einmaligen Tool-Use-Call einen Agenten, der selbststaendig entscheidet,
wann er fertig ist.

---

## Konzept: Vom Tool Use zum Agenten

Der Unterschied zwischen Block 1.2 und Block 1.3 ist eine einzige Sache:
**der Loop**.

```
Block 1.2 (Tool Use):    Query → LLM → Tool → LLM → Antwort
                          (einmal, fest)

Block 1.3 (ReAct-Agent):  Query → [LLM → Tool → Observe] ↻ → Antwort
                          (wiederholt, bis LLM entscheidet: fertig)
```

### Der ReAct-Loop als Pseudocode

```python
for step in range(max_steps):

    response = query_llm(system_prompt, messages, tools)

    if stop_reason == "end_turn":
        return answer

    if stop_reason == "tool_use":
        extract_tool_call_from_response
        execute_tool_with_parameters
        add_result_to_messages
```

Die Abbruchbedingung ist entscheidend: Das LLM entscheidet selbst, wann es
fertig ist (`stop_reason == "end_turn"`). Der `max_steps`-Parameter ist ein
Guardrail gegen Endlosschleifen.

---

## State: Bewusst einfach

Der State dieses Agenten ist eine Python-Liste:

```python
messages: list[dict]    # Konversationshistorie (funktional noetig)
steps: list[AgentStep]  # Logging der Schritte (nur Transparenz, nicht funktional noetig)
```

Das ist die einfachste moegliche State-Implementierung – und fuer einen
einzelnen Agenten ohne Persistenz voellig ausreichend.

In **Phase 2 (LangGraph)** wird der State zu einem typisierten Schema:

| Phase 1 | Phase 2 (LangGraph) |
|---|---|
| `messages: list[dict]` | `TypedDict` mit `Annotated` Feldern |
| Im Speicher (weg bei Neustart) | Checkpointing (SQLite, PostgreSQL) |
| Keine Validierung | Schema-Validierung zur Laufzeit |
| Ein Thread | Mehrere Threads (Sessions) |

---

## Architektur

```
┌──────────────────────────────────────────────────┐
│  main.py                                          │
│    Erstellt Client + ToolRegistry                 │
│    Ruft agent.run() auf                           │
│                                                   │
│  agent.py                                         │
│    ReActAgent: der Loop                           │
│    SYSTEM_PROMPT: Spezialisierung                 │
│    Nutzt ToolRegistry aus models.py               │
│                                                   │
│  tools.py                                         │
│    calculator(): Mathematische Ausdruecke         │
│    wikipedia_search(): Deutsche Wikipedia         │
│    create_tool_registry(): Factory                │
│                                                   │
│  models.py                                        │
│    ToolCall, ToolResult, ToolRegistry             │
│    AgentStep (nur Logging, nicht funktional noetig)│
└──────────────────────────────────────────────────┘
```

---

## Erkenntnisse aus der Implementierung

**Latenz und Kosten wachsen mit jedem Loop-Schritt.** Bei jedem LLM-Call wird
die gesamte `messages`-Liste als Input mitgeschickt. Mit jedem Tool-Call waechst
sie – mehr Schritte bedeuten mehr Input-Tokens. Das macht den Loop zur teuersten
Stelle im Agenten. In Produktion sind Guardrails wie `max_steps` nicht optional.

**Fehler werden im Tool behandelt, nicht im Agent.** Wenn ein Tool fehlschlaegt
(z.B. Wikipedia-Seite nicht gefunden), gibt das Tool einen Fehlertext als
Observation zurueck. Das LLM entscheidet dann selbst, wie es reagiert – neuer
Versuch, anderes Tool, oder Antwort mit dem, was es hat. Der Agent-Loop bleibt
davon unberuehrt.

**Was muesste ein Framework abnehmen?** Dieser Agent ist von Grund auf gebaut.
Die Teile, die sich lohnen zu abstrahieren:
- Loop-Mechanik (LLM-Call → Tool-Ausfuehrung → Observe → Repeat)
- State-Management mit Persistenz (Checkpointing)
- Streaming (Teilergebnisse live anzeigen)
- Provider-Agnostik (nicht an eine LLM-API gebunden)

→ Genau diese Punkte adressiert LangGraph in [Phase 2](../../phase-2-frameworks/).

---

## Ausfuehren

```bash
cd phase-1-fundamentals/block-3-react-agent
pip install -r requirements.txt
export ANTHROPIC_API_KEY="sk-..."
python main.py
```

### Tests

```bash
python -m pytest test_react_agent.py -v
```

---

## Ergebnis

Der Agent kann mehrstufige Aufgaben loesen:

1. **Einfache Berechnung:** "Was ist 42 * 17?" → 1 Tool-Call (calculator)
2. **Wissensabfrage:** "Wer hat Python erfunden?" → 1 Tool-Call (wikipedia)
3. **Mehrstufig:** "In welchem Jahr wurde Python erstellt, und wie alt ist
   die Sprache?" → Wikipedia-Lookup → Calculator → Antwort

→ Siehe `agent.py` fuer die vollstaendige Implementierung.
→ In [Phase 2](../../phase-2-frameworks/) wird dieser Agent auf LangGraph
  migriert – mit TypedDict State, Conditional Edges und Checkpointing.
