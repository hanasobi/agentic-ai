# Phase 2: Abstraktionen

> **Kontext:** Zweite Phase im Lernpfad „Agentic AI – Vom Konzept zur Produktion"
> **Zielgruppe:** ML-/MLOps-Engineers, die einen manuell gebauten Agenten auf ein solides Fundament stellen wollen
> **Voraussetzung:** Phase 1 (ReAct-Agent von Hand, direkte Anthropic API)

---

## Problemstellung

In Phase 1 haben wir einen ReAct-Agenten manuell gebaut: ein Python-Loop,
direkte Anthropic-API-Calls, State als Python-Liste im Speicher. Das funktioniert —
aber es skaliert nicht:

- **Kein Checkpointing:** Bei einem Crash startet der Agent von vorne.
- **Keine bedingten Verzweigungen:** Der Loop ist linear.
- **Eng gekoppelte Tools:** Jedes Tool ist direkt an diesen einen Agenten gebunden.
- **Keine Wiederverwendbarkeit:** Tools können nicht von anderen Clients genutzt werden.

Phase 2 beantwortet: **Welche Abstraktionen lohnen sich — und was ermöglichen sie,
das vorher nicht ging?**

---

## Leitprinzip: Von Abstraktion zu Komposition

Abstraktionen schaffen keine neuen Fähigkeiten — sie machen bestehende Fähigkeiten
**composable, testbar und interoperabel**. Der Wert einer Abstraktion zeigt sich nicht
darin, dass sie Dinge bequemer macht, sondern darin, dass sie Dinge **ermöglicht**,
die ohne sie nicht gehen:

- Ohne expliziten State kein Checkpointing, keine isolierte Testbarkeit, kein Debugging
  über Traces.
- Ohne standardisierte Tool-Integration keine Wiederverwendbarkeit über Client-Grenzen
  hinweg.

Block 1 und 2 führen jeweils eine Abstraktion ein. Block 3 zeigt den Payoff:
Weil beide Abstraktionen sauber getrennt sind, lassen sie sich frei kombinieren.

---

## Block 2.1 – Framework-Abstraktion (LangGraph)

**Verzeichnis:** [block-1-langgraph-basics/](block-1-langgraph-basics/)

### Das Problem

Der manuelle ReAct-Loop aus Phase 1 hat keinen persistierten State, keine
bedingten Verzweigungen und keine Crash-Recovery. Mehr als das: Der Kontrollfluss
lebt implizit im `for`-Loop — nicht sichtbar, nicht testbar.

### Die Abstraktion

**StateGraph** modelliert den Agenten als gerichteten Graphen mit Zyklen.
Jeder Knoten ist eine Python-Funktion; Kanten bestimmen den Kontrollfluss;
der State fließt typisiert als `TypedDict` durch den gesamten Graphen.

```
[START] → [Node A] → [Node B] → [Node C]
                                     |
                                Bedingung?
                                Nein: zurück zu [Node A]
                                Ja: [Node D] → [END]
```

Zyklen, bedingte Verzweigungen und typisierter State — Dinge, die ein `for`-Loop
nicht abbilden kann. Checkpointing persistiert den State nach jedem Knoten —
Crash-Recovery out-of-the-box.

### Key Insights

**Expliziter State ist der Kern von LangGraph.** Ohne typisierten State kein
Checkpointing, keine isolierte Testbarkeit, kein Debugging über Traces.

**Checkpointing out-of-the-box.** Der State wird nach jedem Knoten persistiert —
Crash-Recovery ohne eigene Infrastruktur.

**Mehr Abstraktion, weniger direkte Kontrolle.** Die Graph-Struktur erfordert
mehr Einarbeitung als ein einfacher Loop. Der Tradeoff: weniger Transparenz
im Detail, dafür Skalierbarkeit, Testbarkeit und die Grundlage für
Multi-Agenten-Systeme (Phase 3).

---

## Block 2.2 – Protokoll-Abstraktion (MCP)

**Verzeichnis:** [block-2-mcp-server/](block-2-mcp-server/)

### Das Problem

Tools sind direkt in Python implementiert und eng an einen Agenten gekoppelt.
Wie standardisiert man Tool-Integration, sodass dieselben Tools von verschiedenen
Clients genutzt werden können?

### Die Abstraktion

Das **Model Context Protocol (MCP)** definiert, wie LLM-Anwendungen mit externen
Datenquellen und Tools kommunizieren — „USB-C für AI-Tools".

Ein MCP-Server kann lokal laufen (als Subprocess über stdio) oder remote
(über HTTP/SSE). In Block 2.2 bauen wir einen lokalen Server — aber das
Protokoll ist dasselbe.

```python
mcp = FastMCP("Filesystem Server")

@mcp.tool()
def list_directory(path: str = ".") -> str:
    """Listet den Inhalt eines Verzeichnisses auf."""
    ...

mcp.run(transport="stdio")
```

### Key Insights

**Der Standard schafft Interoperabilität.** Der Server deklariert seine Tools einmal.
Jeder MCP-kompatible Client kann sie nutzen, ohne Änderungen am Server. Dieselbe
Idee wie REST oder OpenAPI.

**MCP ist jung — Produktionsrisiken sind real.** Breaking Changes zwischen
Versionen, fehlendes Tooling für Monitoring und Auth. Momentum ist nicht
dasselbe wie Stabilität.

---

## Block 2.3 – Komposition

**Verzeichnis:** [block-3-multi-tool-agent/](block-3-multi-tool-agent/)

### Das Problem

Wie kombiniert man Tools aus verschiedenen Quellen — MCP-Server, HTTP-APIs,
native Python-Funktionen — in einem einzigen Agenten?

### Der Payoff

`langchain-mcp-adapters` konvertiert MCP-Tools in LangChain-kompatible Tools.
Der Graph sieht eine flache Liste von Tools — unabhängig woher sie kommen:

```
MCP-Server (stdio) ─┐
Tavily (HTTP)       ├─► langchain-mcp-adapters ─► ToolNode ─► Agent
Python-Funktion    ─┘
```

Dieser Block beweist, dass die Abstraktionen aus Block 1 (Framework) und Block 2
(Protokoll) composable sind: Der Agent kombiniert drei fundamental unterschiedliche
Tool-Quellen, ohne dass der Graph davon etwas mitbekommt.

### Key Insights

**Drei Tool-Quellen, ein Interface.** MCP-Server, HTTP-API und Python-Funktion
werden auf verschiedenen Wegen zu LangChain Tools konvertiert — am Ende landen
alle in `llm.bind_tools(tools)`. Der gemeinsame Nenner ist das Tool-Interface.

**Harte vs. weiche Kontrolle.** System-Prompt-Anweisungen sind Präferenzen,
keine Garantien. Für kritische Abläufe muss die Reihenfolge im Graphen
verdrahtet sein, nicht im Prompt.

---

## Die drei Blocks zusammen

```
Phase 1 (manuell)          Phase 2 (Abstraktionen)
─────────────────          ────────────────────────
Python-Loop          →     StateGraph (LangGraph)           Block 2.1
Python-Liste         →     TypedDict + Merge-Semantik       Block 2.1
Kein Checkpointing   →     SQLite-Checkpointing             Block 2.1
Direkte Tool-Impl.   →     MCP-Standard (interoperabel)     Block 2.2
Eine Tool-Quelle     →     Beliebige Tool-Quellen (Adapter) Block 2.3
```

Phase 2 fügt keine neuen Agenten-Fähigkeiten hinzu. Sie führt Abstraktionen ein,
die das, was in Phase 1 manuell und fragil war, strukturiert, testbar und
wiederverwendbar machen — und die sich frei kombinieren lassen.

---

## Quellen & Weiterführendes

- **LangGraph Docs:** https://langchain-ai.github.io/langgraph/ — State, Checkpointing, Graph-API
- **MCP Spec:** https://spec.modelcontextprotocol.io — Protokoll-Definition, Tools/Resources/Prompts
- **langchain-mcp-adapters:** https://github.com/langchain-ai/langchain-mcp-adapters — MCP → LangChain-Tools
