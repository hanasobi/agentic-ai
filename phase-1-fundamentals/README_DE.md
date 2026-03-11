# Phase 1: Grundlagen

> **Kontext:** Erste Phase im Lernpfad "Agentic AI – Vom Konzept zur Produktion"
> **Zielgruppe:** ML-/MLOps-Engineers, die KI-Agenten von Grund auf verstehen wollen
> **Voraussetzung:** Grundkenntnisse in LLM-APIs (Anthropic/OpenAI), Python

---

## Problemstellung

Was unterscheidet einen KI-Agenten von einer LLM-Pipeline? Nicht die Technologie,
sondern die **Architektur**: Ein Agent hat einen Loop, trifft eigene Entscheidungen,
und interagiert mit der Aussenwelt ueber Tools. Diese Phase baut das Verstaendnis
von Grund auf – von der Theorie bis zum lauffaehigen Agenten.

---

## Blocks

### Block 1.1 – Was ist ein Agent?

**Verzeichnis:** [block-1-agent-anatomy/](block-1-agent-anatomy/)

Theoretische Grundlagen: Die vier Kernkomponenten (LLM, ReAct-Loop, Tool Use, State),
System Prompt als essentielle Konfiguration, und optionale Architekturmuster
(Explizites Planning, Reflection). Mit Skelett-Implementierungen in Python.

### Block 1.2 – Tool Use

**Verzeichnis:** [block-2-tool-use/](block-2-tool-use/)

Isoliertes Experiment: Wie kommuniziert ein LLM mit Tools? Der komplette
Tool-Use-Flow in sechs Schritten – Tool-Definition, LLM-Call, Response-Parsing,
Tool-Ausfuehrung, Ergebnis zuruecksenden, finale Antwort.

### Block 1.3 – Einen Agent bauen

**Verzeichnis:** [block-3-react-agent/](block-3-react-agent/)

Konkrete Implementierung: Ein ReAct-Agent von Grund auf, ohne Framework, direkt
gegen die Anthropic API. Calculator und Wikipedia als Tools. Mehrstufige Aufgaben
loesen mit dem ReAct-Loop.

---

## Lernbogen

```
Block 1.1: Verstehen     → Was sind die Bausteine eines Agenten?
Block 1.2: Isolieren      → Wie funktioniert eine Kernkomponente (Tool Use)?
Block 1.3: Zusammensetzen → Alle Komponenten zu einem lauffaehigen Agenten verbinden
```

---

## Naechster Schritt

→ [Phase 2: Frameworks & Protokolle](../phase-2-frameworks/) – Der manuelle Agent
  wird auf LangGraph migriert: TypedDict State, Conditional Edges, Checkpointing,
  und MCP als Tool-Protokoll.
