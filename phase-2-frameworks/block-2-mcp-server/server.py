"""
server.py -- MCP Filesystem Server

Exposes a local directory via the Model Context Protocol (MCP).
All paths are resolved relative to the configured root directory.
Directory traversal outside the root is not possible.

Configuration:
    MCP_ROOT_DIR: Environment variable for the root directory.
                  Default: current working directory.

Usage:
    python server.py                    # stdio transport (Claude Desktop)
    mcp dev server.py                   # MCP Inspector in browser (requires Node)

Block: Phase 2, Block 2.2 -- MCP Server
"""

import fnmatch
import logging
import os
from datetime import datetime
from pathlib import Path

from mcp.server.fastmcp import FastMCP

# In MCP 1.x a normal ValueError is returned as a tool error.
# FastMCP catches exceptions and sends them as structured errors to the client.
ToolError = ValueError

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(message)s")
logger = logging.getLogger(__name__)

# =============================================================================
# Configuration
# =============================================================================

ROOT_DIR = Path(os.environ.get("MCP_ROOT_DIR", ".")).resolve()
logger.info(f"MCP Filesystem Server -- Root: {ROOT_DIR}")

mcp = FastMCP("Filesystem Server")


# =============================================================================
# Helper function: Path validation
# =============================================================================


def _resolve_path(path: str) -> Path:
    """Resolves a path relative to the root directory.

    Prevents directory traversal outside of ROOT_DIR.

    Args:
        path: Relative path (e.g. "src/main.py" or ".").

    Returns:
        Absolute, validated Path within ROOT_DIR.

    Raises:
        ToolError: If the path is outside of ROOT_DIR.
    """
    resolved = (ROOT_DIR / path).resolve()

    if not resolved.is_relative_to(ROOT_DIR):
        raise ToolError(
            f"Pfad '{path}' liegt ausserhalb des erlaubten Root-Verzeichnisses. "
            f"Root: {ROOT_DIR}"
        )

    return resolved


# =============================================================================
# Tools
# =============================================================================


@mcp.tool()
def list_directory(path: str = ".") -> str:
    """Lists the contents of a directory.

    Displays files and subdirectories with type indicators.
    Directories are marked with a trailing '/'.

    Args:
        path: Relative path to the directory (default: root directory).
    """
    target = _resolve_path(path)

    if not target.exists():
        raise ToolError(f"Verzeichnis nicht gefunden: {path}")

    if not target.is_dir():
        raise ToolError(f"'{path}' ist kein Verzeichnis.")

    try:
        entries = sorted(target.iterdir(), key=lambda p: (p.is_file(), p.name))
    except PermissionError:
        raise ToolError(f"Kein Lesezugriff auf: {path}")

    if not entries:
        return f"Verzeichnis ist leer: {path}"

    lines = [f"Inhalt von '{path}' ({len(entries)} Eintraege):"]
    for entry in entries:
        marker = "/" if entry.is_dir() else ""
        size = f"  [{entry.stat().st_size:>8} Bytes]" if entry.is_file() else ""
        lines.append(f"  {entry.name}{marker}{size}")

    return "\n".join(lines)


@mcp.tool()
def read_file(path: str, max_size_kb: int = 100) -> str:
    """Reads the contents of a text file.

    Args:
        path: Relative path to the file.
        max_size_kb: Maximum file size in KB (default: 100 KB).
                     Larger files are rejected.
    """
    target = _resolve_path(path)

    if not target.exists():
        raise ToolError(f"Datei nicht gefunden: {path}")

    if not target.is_file():
        raise ToolError(f"'{path}' ist keine Datei.")

    size_bytes = target.stat().st_size
    size_limit = max_size_kb * 1024

    if size_bytes > size_limit:
        raise ToolError(
            f"Datei zu gross: {size_bytes / 1024:.1f} KB "
            f"(Limit: {max_size_kb} KB). "
            f"Erhoehe max_size_kb oder waehle einen kleineren Ausschnitt."
        )

    try:
        content = target.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        raise ToolError(
            f"'{path}' ist keine Textdatei (binaerer Inhalt erkannt)."
        )
    except PermissionError:
        raise ToolError(f"Kein Lesezugriff auf: {path}")

    lines = content.splitlines()
    header = f"Datei: {path} ({size_bytes} Bytes, {len(lines)} Zeilen)\n{'=' * 60}\n"
    return header + content


@mcp.tool()
def search_files(pattern: str, path: str = ".") -> str:
    """Recursively searches for files matching a glob pattern.

    Args:
        pattern: Glob pattern (e.g. "*.py", "*.md", "test_*").
        path: Relative starting path for the search (default: root directory).
    """
    start = _resolve_path(path)

    if not start.exists():
        raise ToolError(f"Startverzeichnis nicht gefunden: {path}")

    if not start.is_dir():
        raise ToolError(f"'{path}' ist kein Verzeichnis.")

    # Directories that are typically not relevant
    SKIP_DIRS = {".venv", "venv", "__pycache__", ".git", "node_modules", ".tox"}

    matches = []
    try:
        for entry in start.rglob("*"):
            # Skip known non-useful directories
            if any(part in SKIP_DIRS for part in entry.parts):
                continue
            if entry.is_file() and fnmatch.fnmatch(entry.name, pattern):
                relative = entry.relative_to(ROOT_DIR)
                matches.append(str(relative))
    except PermissionError as e:
        raise ToolError(f"Zugriffsfehler waehrend der Suche: {e}")

    if not matches:
        return f"Keine Dateien gefunden fuer Pattern '{pattern}' in '{path}'."

    matches.sort()
    lines = [f"Gefunden: {len(matches)} Datei(en) fuer '{pattern}' in '{path}':"]
    lines.extend(f"  {m}" for m in matches)
    return "\n".join(lines)


@mcp.tool()
def get_file_info(path: str) -> str:
    """Returns metadata for a file or directory.

    Shows: type, size, creation and modification date, permissions.

    Args:
        path: Relative path to the file or directory.
    """
    target = _resolve_path(path)

    if not target.exists():
        raise ToolError(f"Pfad nicht gefunden: {path}")

    stat = target.stat()
    entry_type = "Verzeichnis" if target.is_dir() else "Datei"
    size = f"{stat.st_size:,} Bytes" if target.is_file() else "-"
    modified = datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M:%S")
    created = datetime.fromtimestamp(stat.st_ctime).strftime("%Y-%m-%d %H:%M:%S")

    lines = [
        f"Informationen: {path}",
        f"  Typ:           {entry_type}",
        f"  Groesse:       {size}",
        f"  Geaendert:     {modified}",
        f"  Erstellt:      {created}",
        f"  Absoluter Pfad: {target}",
    ]

    if target.is_dir():
        try:
            num_entries = sum(1 for _ in target.iterdir())
            lines.append(f"  Eintraege:     {num_entries}")
        except PermissionError:
            lines.append("  Eintraege:     (kein Zugriff)")

    return "\n".join(lines)


# =============================================================================
# Entry point
# =============================================================================

if __name__ == "__main__":
    mcp.run(transport="stdio")
