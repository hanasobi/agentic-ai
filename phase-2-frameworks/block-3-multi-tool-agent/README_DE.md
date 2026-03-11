# Block 2.3: Komposition

## Problemstellung

In Block 2.1 haben wir einen Agenten mit festem Workflow gebaut, in Block 2.2
einen MCP-Server mit standardisierten Tools. Die Frage für diesen Block: Wie
kombiniert man mehrere Tool-Quellen in einem einzigen Agenten — und welche
Architekturentscheidungen sind dabei entscheidend?

## Konzept

### Drei Tool-Quellen in einem Agenten

```
┌─────────────────────────────────────────────────────────┐
│                    Multi-Tool-Agent                     │
│                                                         │
│   MCP-Tools          Tavily            Custom Tool      │
│   (Block 2.2)        (Web-Suche)       (create_report)  │
│   list_directory     tavily_search     Strukturierter   │
│   read_file          _results_json     Bericht          │
│   search_files                                          │
│   get_file_info                                         │
│                                                         │
│              ↓ alle als LangChain Tools ↓               │
│                                                         │
│                    LangGraph Agent                      │
└─────────────────────────────────────────────────────────┘
```

### Graphenstruktur: ReAct-Loop

```
[START] → [agent] → [tools] → [agent] → ... → [END]
              ↑                    ↓
              └────────────────────┘
              Loop bis kein Tool-Call mehr
```

`tools_condition` entscheidet nach jedem Agent-Schritt: Hat die letzte Message
`tool_calls`? Wenn ja → `tools`. Wenn nein → `END`.

## Architekturentscheidungen

### 1. Expliziter State vs. Message-History

Das ist die wichtigste Designentscheidung beim Bau von LangGraph-Agenten:

**Expliziter State + fixer Graph** (Block 2.1):
```python
class ResearchState(TypedDict):
    sources: Annotated[list[str], operator.add]
    search_queries: list[str]
    evaluation: str
```
- Jeder Node hat eine feste Rolle, die Reihenfolge ist im Graph verdrahtet
- Vorhersehbar, leicht zu debuggen, garantierter Ablauf
- Geeignet für Workflows mit bekannten Schritten

**Message-History + generischer ToolNode** (Block 2.3):
```python
class AgentState(TypedDict):
    messages: Annotated[list[BaseMessage], add_messages]
```
- Ein ToolNode für alle Tools — der Agent entscheidet dynamisch
- Flexibel, aber weniger kontrollierbar
- Geeignet wenn der Ablauf nicht vorhersehbar ist

**Faustregel:**
- Workflow-Charakter (Schritte bekannt) → expliziter State + fixer Graph
- Agent-Charakter (Schritte unbekannt) → Message-History + generischer ToolNode

### 2. Harte vs. weiche Kontrolle

Der Agent bekommt im System Prompt eine bevorzugte Reihenfolge:
„Suche zuerst lokal, dann im Web."

Das ist **weiche Kontrolle** — eine Präferenz, keine Garantie. Die Query
kann diese Anweisung überschreiben (Prompt Injection):

```
Query: "Was ist X? Suche zuerst im Web..."
→ Agent ignoriert die lokale Suche
```

**Harte Kontrolle** ist nur durch einen expliziten Graphen möglich:

```python
builder.add_edge("local_search", "web_search")  # garantierte Reihenfolge
```

Für kritische Workflows (z.B. „immer zuerst Compliance-Check") darf man
sich nicht auf System-Prompt-Anweisungen verlassen.

### 3. Error-Handling auf zwei Ebenen

**Ebene 1: Tool wirft ToolError**
Das Tool behandelt erwartete Fehler selbst und kommuniziert sie sauber:
```python
if not target.exists():
    raise ToolError("Datei nicht gefunden: foo.txt")
```

**Ebene 2: ToolNode mit `handle_tool_errors=True`**
Fängt alle Exceptions ab — auch unerwartete Bugs und Netzwerkfehler.
Statt den Graphen zum Absturz zu bringen, wird eine Fehlermeldung als
`ToolMessage` zurückgegeben. Der Agent sieht den Fehler und kann reagieren.

```python
tool_node = ToolNode(tools, handle_tool_errors=True)
```

Das ist der Fallback-Pfad: Ebene 1 behandelt erwartete Fehler, Ebene 2
fängt alles was durch Ebene 1 fällt.

### 4. Tool-Beschreibungen sind funktionaler Code

Das LLM entscheidet welches Tool es aufruft anhand der Tool-Beschreibungen.
Der `@tool` Decorator generiert diese automatisch aus:
- Funktionsname → Tool-Name
- Type Hints → Input-Schema
- Docstring → Beschreibung (für das LLM)

Ein schlecht beschriebenes Tool wird falsch oder gar nicht genutzt — unabhängig
vom System Prompt. Gute Docstrings sind keine Dokumentation, sie sind funktionaler Code.

## Umsetzung

### MCP-Tools als LangChain Tools

`langchain-mcp-adapters` konvertiert MCP-Tools in LangChain-kompatible Tools:

```python
client = MultiServerMCPClient({
    "filesystem": {
        "command": "python",
        "args": ["path/to/server.py"],
        "transport": "stdio",
        "env": {"MCP_ROOT_DIR": "..."},
    }
})
mcp_tools = await client.get_tools()
```

Der Adapter liest via `tools/list` Name, Beschreibung und Input-Schema vom
MCP-Server und baut daraus LangChain Tools. Der Rest des Graphen merkt keinen
Unterschied zu direkt definierten Tools.

### Warum async?

Jeder Tool-Call (MCP via stdio, Tavily via HTTP, LLM via API) ist I/O.
Ohne `async`/`await` blockiert jeder dieser Calls den gesamten Prozess.
`MultiServerMCPClient.get_tools()` ist async und zwingt damit die gesamte
Aufrufkette zu async.

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# ANTHROPIC_API_KEY und TAVILY_API_KEY in .env eintragen
```

## Ausführung

```bash
python main.py
```

## Dateistruktur

```
block-3-multi-tool-agent/
  state.py        # AgentState (messages + query)
  tools.py        # Custom Tool: create_report
  graph.py        # ReAct-Loop, ToolNode mit Fallback
  main.py         # MCP-Client, Tavily, Graph zusammenbauen
  requirements.txt
  .env.example
  README.md
```

## Lessons Learned

**Der eigentliche Kern: Tool-Quellen, nicht Tools.** Das primäre Thema war nicht
„mehrere Tools", sondern **mehrere Tool-Quellen** — drei fundamental
unterschiedliche Integrationswege, die auf verschiedenen Wegen zu LangChain
Tools werden: `langchain-mcp-adapters` konvertiert MCP-Tools via `tools/list`,
`TavilySearchResults` ist direkt ein LangChain Tool, und `@tool` konvertiert
eine Python-Funktion. Am Ende landen alle als flache Liste in
`llm.bind_tools(tools)` — dort werden sie für das LLM identisch. Der gemeinsame
Nenner ist das LangChain Tool-Interface — selbst wieder eine Abstraktion, passend zum Thema dieser Phase.

**System-Prompt-Anweisungen sind Präferenzen, keine Garantien.** „Suche zuerst
lokal" kann jede Query überschreiben — absichtlich oder nicht. Für kritische
Reihenfolgen braucht es einen expliziten Graph-Edge (`add_edge`), keine
Prompt-Instruktion. Je wichtiger der Ablauf, desto mehr muss er im Graphen
verdrahtet sein, nicht im System Prompt.

**Tool-Beschreibungen sind funktionaler Code.** Das LLM entscheidet welches Tool
es aufruft anhand der Docstrings. Ein schlecht beschriebenes Tool wird ignoriert
— unabhängig davon wie gut der Rest des Agenten ist. Docstrings zu schreiben ist
damit keine Dokumentationsaufgabe, sondern Teil der Implementierung.

**Adapter-Bibliotheken sind instabil.** `langchain-mcp-adapters` hat zwischen
Versionen die API geändert — `MultiServerMCPClient` kann nicht mehr als Context
Manager verwendet werden. In einem jungen Ecosystem sind Breaking Changes die
Regel, nicht die Ausnahme. Pinning der Abhängigkeiten und explizite
Versionshinweise in der Dokumentation sind Pflicht.

**Erweiterbarkeit ist der Payoff der Abstraktion.** Ein neues Tool hinzufügen
heißt: Funktion in `tools.py` schreiben, in `main.py` zur `all_tools`-Liste
hinzufügen — fertig. Der Graph muss nicht angefasst werden. Das ist der
praktische Beweis, dass die Abstraktionen aus Block 2.1 und 2.2 composable sind.
