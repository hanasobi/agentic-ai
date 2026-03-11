# Block 2.2: Protocol Abstraction (MCP)

## Problem Statement

In Block 2.1 we built a research agent with LangGraph. The tools
within it were implemented directly in Python -- tightly coupled to the agent and
not reusable. The question for this block: How do you standardize
tool integration so that the same tools can be used by different clients?

## Concept

### MCP in One Sentence

The Model Context Protocol (MCP) is an open standard from Anthropic that
defines how LLM applications communicate with external data sources and tools
-- "USB-C for AI tools."

### Architecture

```
+-------------------+    JSON-RPC (stdio)    +-----------------------+
|   MCP Client      | ---------------------> |    MCP Server         |
|                   |                        |                       |
|  Custom agents    | <--------------------- |  server.py            |
|  Claude Desktop   |    Tool results        |  (Filesystem Tools)   |
|  Claude Code      |                        |                       |
+-------------------+                        +-----------------------+
                                                    |
                                                    v
                                           +-------------------+
                                           |  Filesystem       |
                                           |  (ROOT_DIR)       |
                                           +-------------------+
```

MCP supports two transports: **stdio** (local, as a subprocess) and
**HTTP/SSE** (remote). In this block we use stdio -- but the protocol
is the same.

### Three Core Concepts of MCP

- **Tools:** Callable functions (as in this server)
- **Resources:** Readable data sources (files, DB entries)
- **Prompts:** Predefined prompt templates

### When Custom Tools, When an MCP Server?

The decision is similar to an internal helper function vs. an API:

| | Custom Tools (Python) | MCP Server |
|---|---|---|
| **When** | Logic is only needed in one place | Multiple clients should use the same tools |
| **Advantage** | Simpler, no protocol overhead | Reusable, standardized |
| **Disadvantage** | Tightly coupled, not reusable | More infrastructure, more complexity |

## Implementation

### The Four Tools

| Tool | Parameters | Description |
|------|------------|-------------|
| `list_directory` | `path` | List directory contents |
| `read_file` | `path`, `max_size_kb` | Read file contents (with size limit) |
| `search_files` | `pattern`, `path` | Search files by glob pattern |
| `get_file_info` | `path` | Metadata (size, date, type) |

### Security: Root Directory

All paths are resolved relative to the configured root directory.
Directory traversal (e.g., `../../etc/passwd`) is not possible:

```python
def _resolve_path(path: str) -> Path:
    resolved = (ROOT_DIR / path).resolve()
    if not resolved.is_relative_to(ROOT_DIR):
        raise ToolError("Path is outside the root directory")
    return resolved
```

### Server Implementation (FastMCP)

```python
from mcp.server.fastmcp import FastMCP, ToolError

mcp = FastMCP("Filesystem Server")

@mcp.tool()
def list_directory(path: str = ".") -> str:
    """Lists the contents of a directory."""
    target = _resolve_path(path)
    ...

if __name__ == "__main__":
    mcp.run(transport="stdio")
```

## Setup

```bash
pip install -r requirements.txt
```

## Running

### Option 1: MCP Inspector (Development)

```bash
mcp dev server.py
# Browser: http://localhost:6274
```

The MCP Inspector is a web UI for interactively testing all tools.
**Note:** The configuration does not work reliably in all environments.

### Option 2: Claude Desktop

**Configuration file:** `~/Library/Application Support/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "python",
      "args": ["/absolute/path/to/server.py"],
      "env": {
        "MCP_ROOT_DIR": "/path/to/allowed/directory"
      }
    }
  }
}
```

After restarting Claude Desktop, you can ask questions about the
filesystem data directly in the chat. The configured MCP servers are visible under
**Settings --> Developer** -- error logs can also be found there
in case the server doesn't start correctly.

### Configuring the Root Directory

```bash
# Set environment variable
export MCP_ROOT_DIR=/Users/<username>/projects

python server.py
```

Without `MCP_ROOT_DIR`, the current working directory is used as root.

## File Structure

```
block-2-mcp-server/
  server.py          # MCP server with 4 tools
  requirements.txt   # mcp[cli]
  README.md          # This file
```

## Lessons Learned

**The standard creates interoperability.** Previously, every tool integration
was custom -- tightly coupled to a specific agent or client. With MCP,
the server declares its tools once. Any MCP-compatible client (Claude
Desktop, Claude Code, custom agents via `langchain-mcp-adapters`) can use
them -- without changes to the server. This is the same idea as REST or OpenAPI.

**MCP is young -- breaking changes are real.** Experienced firsthand: `ToolError` was
part of the public API in earlier versions, removed in 1.x. In production,
updates can break existing servers. On top of that: monitoring, rate
limiting, and auth standards are significantly more mature with REST/gRPC. "Lots of
momentum" and "long-term stable" are not the same thing.

**Security is the server's responsibility.** MCP itself does not define a
permissions model -- the server must ensure on its own that only allowed
operations are executed. In our case: path validation against a
root directory. In production, auth, rate limiting, and
input validation would additionally be needed.
