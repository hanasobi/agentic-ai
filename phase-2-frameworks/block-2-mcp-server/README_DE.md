# Block 2.2: Protokoll-Abstraktion (MCP)

## Problemstellung

In Block 2.1 haben wir einen Research-Agenten mit LangGraph gebaut. Die Tools
darin waren direkt in Python implementiert — eng an den Agenten gekoppelt und
nicht wiederverwendbar. Die Frage für diesen Block: Wie standardisiert man
Tool-Integration, sodass dieselben Tools von verschiedenen Clients genutzt
werden können?

## Konzept

### MCP in einem Satz

Das Model Context Protocol (MCP) ist ein offener Standard von Anthropic, der
definiert, wie LLM-Anwendungen mit externen Datenquellen und Tools
kommunizieren — „USB-C für AI-Tools".

### Architektur

```
┌─────────────────┐    JSON-RPC (stdio)    ┌─────────────────────┐
│   MCP Client    │ ─────────────────────► │    MCP Server       │
│                 │                        │                     │
│ Eigene Agenten  │ ◄───────────────────── │  server.py          │
│ Claude Desktop  │    Tool-Ergebnisse     │  (Filesystem Tools) │
│ Claude Code     │                        │                     │
└─────────────────┘                        └─────────────────────┘
                                                    │
                                                    ▼
                                           ┌─────────────────┐
                                           │  Dateisystem    │
                                           │  (ROOT_DIR)     │
                                           └─────────────────┘
```

MCP unterstützt zwei Transports: **stdio** (lokal, als Subprocess) und
**HTTP/SSE** (remote). In diesem Block nutzen wir stdio — aber das Protokoll
ist dasselbe.

### Drei Kernkonzepte von MCP

- **Tools:** Aufrufbare Funktionen (wie in diesem Server)
- **Resources:** Lesbare Datenquellen (Dateien, DB-Einträge)
- **Prompts:** Vordefinierte Prompt-Templates

### Wann eigene Tools, wann MCP-Server?

Die Entscheidung ist ähnlich wie bei einer internen Hilfsfunktion vs. einer API:

| | Eigene Tools (Python) | MCP-Server |
|---|---|---|
| **Wann** | Logik wird nur an einem Ort gebraucht | Mehrere Clients sollen dieselben Tools nutzen |
| **Vorteil** | Einfacher, kein Protokoll-Overhead | Wiederverwendbar, standardisiert |
| **Nachteil** | Eng gekoppelt, nicht wiederverwendbar | Mehr Infrastruktur, mehr Komplexität |

## Umsetzung

### Die vier Tools

| Tool | Parameter | Beschreibung |
|------|-----------|--------------|
| `list_directory` | `path` | Verzeichnisinhalt auflisten |
| `read_file` | `path`, `max_size_kb` | Dateiinhalt lesen (mit Größenlimit) |
| `search_files` | `pattern`, `path` | Dateien nach Glob-Pattern suchen |
| `get_file_info` | `path` | Metadaten (Größe, Datum, Typ) |

### Sicherheit: Root-Verzeichnis

Alle Pfade werden relativ zum konfigurierten Root-Verzeichnis aufgelöst.
Directory Traversal (z.B. `../../etc/passwd`) ist nicht möglich:

```python
def _resolve_path(path: str) -> Path:
    resolved = (ROOT_DIR / path).resolve()
    if not resolved.is_relative_to(ROOT_DIR):
        raise ToolError("Pfad liegt außerhalb des Root-Verzeichnisses")
    return resolved
```

### Server-Implementierung (FastMCP)

```python
from mcp.server.fastmcp import FastMCP, ToolError

mcp = FastMCP("Filesystem Server")

@mcp.tool()
def list_directory(path: str = ".") -> str:
    """Listet den Inhalt eines Verzeichnisses auf."""
    target = _resolve_path(path)
    ...

if __name__ == "__main__":
    mcp.run(transport="stdio")
```

## Setup

```bash
pip install -r requirements.txt
```

## Ausführung

### Option 1: MCP Inspector (Entwicklung)

```bash
mcp dev server.py
# Browser: http://localhost:6274
```

Der MCP Inspector ist ein Web-UI zum interaktiven Testen aller Tools.
**Hinweis:** Die Konfiguration funktioniert nicht in allen Umgebungen zuverlässig.

### Option 2: Claude Desktop

**Konfigurationsdatei:** `~/Library/Application Support/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "python",
      "args": ["/absoluter/pfad/zu/server.py"],
      "env": {
        "MCP_ROOT_DIR": "/pfad/zum/erlaubten/verzeichnis"
      }
    }
  }
}
```

Nach dem Neustart von Claude Desktop kann man im Chat direkt Fragen über die
Daten im Filesystem stellen. Die konfigurierten MCP-Server sind unter
**Einstellungen → Entwickler (Developer)** sichtbar — dort finden sich auch
Error Logs, falls der Server nicht korrekt startet.

### Root-Verzeichnis konfigurieren

```bash
# Umgebungsvariable setzen
export MCP_ROOT_DIR=/Users/<username>/projects

python server.py
```

Ohne `MCP_ROOT_DIR` wird das aktuelle Arbeitsverzeichnis als Root verwendet.

## Dateistruktur

```
block-2-mcp-server/
  server.py          # MCP-Server mit 4 Tools
  requirements.txt   # mcp[cli]
  README.md          # Diese Datei
```

## Lessons Learned

**Der Standard schafft Interoperabilität.** Vorher war jede Tool-Integration
custom — eng an einen bestimmten Agenten oder Client gekoppelt. Mit MCP
deklariert der Server seine Tools einmal. Jeder MCP-kompatible Client (Claude
Desktop, Claude Code, eigene Agenten via `langchain-mcp-adapters`) kann sie
nutzen — ohne Änderungen am Server. Das ist dieselbe Idee wie REST oder OpenAPI.

**MCP ist jung — Breaking Changes sind real.** Selbst erlebt: `ToolError` war
in früheren Versionen Teil des öffentlichen API, in 1.x entfernt. In Produktion
können Updates bestehende Server kaputt machen. Dazu kommt: Monitoring, Rate
Limiting und Auth-Standards sind bei REST/gRPC deutlich ausgereifter. „Viel
Momentum" und „langfristig stabil" sind nicht dasselbe.

**Sicherheit ist Sache des Servers.** MCP selbst definiert kein
Berechtigungsmodell — der Server muss selbst sicherstellen, dass nur erlaubte
Operationen ausgeführt werden. In unserem Fall: Path-Validation gegen ein
Root-Verzeichnis. In Produktion wären zusätzlich Auth, Rate Limiting und
Input-Validation nötig.
