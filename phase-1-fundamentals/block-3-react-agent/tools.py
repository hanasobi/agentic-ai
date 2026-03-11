"""
tools.py – Tool-Definitionen und Implementierungen für den ReAct-Agenten

Zwei Tools:
  1. calculator – Berechnet mathematische Ausdrücke
  2. wikipedia_search – Sucht auf Wikipedia und gibt eine Zusammenfassung zurück

Block: Phase 1, Block 1.3 – Einen Agent bauen
"""

import wikipedia
from wikipedia.exceptions import DisambiguationError, PageError
from models import ToolRegistry


# =============================================================================
# Tool-Implementierungen
# =============================================================================

def calculator(expression: str) -> str:
    """Berechnet einen mathematischen Ausdruck und gibt das Ergebnis als String zurück."""
    try:
        result = eval(expression)
        return str(result)
    except Exception as e:
        return f"Fehler: {e}"


def wikipedia_search(query: str) -> str:
    """
    Sucht auf Wikipedia und gibt eine kurze Zusammenfassung zurück.

    Behandelt:
    - DisambiguationError: Nimmt den ersten Vorschlag
    - PageError: Gibt eine Fehlermeldung zurück
    """
    try:
        wikipedia.set_lang("de")
        summary = wikipedia.summary(query, sentences=3)
        return summary
    except DisambiguationError as e:
        # Mehrdeutiger Begriff: Versuche den ersten Vorschlag
        try:
            first_option = e.options[0]
            summary = wikipedia.summary(first_option, sentences=3)
            return f"(Mehrdeutiger Begriff, zeige '{first_option}'): {summary}"
        except Exception:
            return f"Mehrdeutiger Begriff: {query}. Optionen: {', '.join(e.options[:5])}"
    except PageError:
        return f"Kein Wikipedia-Artikel gefunden für: {query}"
    except Exception as e:
        return f"Wikipedia-Fehler: {e}"


# =============================================================================
# Registry-Setup
# =============================================================================

def create_tool_registry() -> ToolRegistry:
    """Erstellt eine ToolRegistry mit Calculator und Wikipedia-Suche."""
    registry = ToolRegistry()

    registry.register(
        name="calculator",
        description=(
            "Berechnet mathematische Ausdruecke. Nimmt einen String wie "
            "'42 * 17' oder '357588 * 0.386102' entgegen und gibt das "
            "numerische Ergebnis zurueck. Nutze dieses Tool fuer alle "
            "Berechnungen und Umrechnungen."
        ),
        parameters_schema={
            "type": "object",
            "properties": {
                "expression": {
                    "type": "string",
                    "description": "Der mathematische Ausdruck, z.B. '42 * 17'",
                }
            },
            "required": ["expression"],
        },
        func=calculator,
    )

    registry.register(
        name="wikipedia_search",
        description=(
            "Sucht auf Wikipedia und gibt eine kurze Zusammenfassung zurueck. "
            "Nimmt einen Suchbegriff entgegen. Nutze dieses Tool, um "
            "Fakten, Zahlen und Hintergrundinformationen nachzuschlagen."
        ),
        parameters_schema={
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Der Suchbegriff fuer Wikipedia, z.B. 'Fläche Deutschland'",
                }
            },
            "required": ["query"],
        },
        func=wikipedia_search,
    )

    return registry
