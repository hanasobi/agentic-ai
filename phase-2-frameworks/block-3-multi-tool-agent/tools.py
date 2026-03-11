"""
tools.py -- Custom Tool: Structured Report

Block: Phase 2, Block 2.3 -- Multi-Tool-Agent
"""

from langchain_core.tools import tool


@tool
def create_report(title: str, summary: str, key_points: list[str]) -> str:
    """Erstellt einen strukturierten Abschlussbericht.

    Nutze dieses Tool am Ende deiner Recherche, um die gesammelten
    Informationen in einem einheitlichen Format zu strukturieren.

    Args:
        title: Titel des Berichts.
        summary: Kurze Zusammenfassung der wichtigsten Erkenntnisse (2-3 Saetze).
        key_points: Liste der wichtigsten Punkte (3-5 Stichpunkte).
    """
    lines = [
        f"# {title}",
        "",
        "## Zusammenfassung",
        summary,
        "",
        "## Kernpunkte",
    ]
    for i, point in enumerate(key_points, 1):
        lines.append(f"{i}. {point}")

    return "\n".join(lines)
