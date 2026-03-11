# Block 1.2 – Tool Use

> **Kontext:** Zweiter Block in Phase 1 – isoliertes Experiment zu Tool Use
> **Voraussetzung:** Block 1.1 (Was ist ein Agent?)
> **Ergebnis:** Verstaendnis des kompletten Tool-Use-Flows mit der Anthropic API

---

## Problemstellung

In Block 1.1 haben wir gelernt, dass Tool Use eine der vier Kernkomponenten eines
KI-Agenten ist. Ohne Tools kann ein LLM nur Text generieren – es kann nicht handeln.
Aber wie funktioniert Tool Use **konkret**? Was passiert zwischen "LLM entscheidet,
ein Tool aufzurufen" und "LLM hat das Ergebnis"?

Dieser Block zerlegt den Tool-Use-Flow in sechs einzelne Schritte und macht jeden
Schritt im Terminal sichtbar.

---

## Konzept: Wie kommuniziert ein LLM mit Tools?

Tool Use ist ein **Protokoll** zwischen deinem Code und der LLM-API. Das LLM fuehrt
keine Tools selbst aus – es gibt einen strukturierten Tool-Call zurueck, und dein
Code ist dafuer verantwortlich, die Funktion auszufuehren und das Ergebnis
zurueckzusenden.

### Der 6-Schritt-Flow

```
┌──────────────────────────────────────────────────────────────┐
│                    Tool Use Flow                              │
│                                                              │
│  1. DEFINIEREN  – Tools mit Name, Beschreibung, JSON-Schema  │
│                   definieren (werden bei jedem Call mitgegeben)│
│       ↓                                                      │
│  2. LLM-CALL    – User-Query + Tool-Definitionen senden      │
│       ↓                                                      │
│  3. PARSEN      – Response analysieren: stop_reason pruefen  │
│                   "tool_use" → LLM will ein Tool aufrufen    │
│                   "end_turn" → LLM antwortet direkt          │
│       ↓                                                      │
│  4. AUSFUEHREN  – Tool lokal aufrufen mit den Parametern     │
│                   des LLM (dein Code, nicht die API)         │
│       ↓                                                      │
│  5. ZURUECK     – Tool-Ergebnis als tool_result an LLM       │
│                   senden (mit tool_use_id zur Zuordnung)     │
│       ↓                                                      │
│  6. ANTWORT     – Zweiter LLM-Call: LLM formuliert           │
│                   finale Antwort mit dem Tool-Ergebnis       │
└──────────────────────────────────────────────────────────────┘
```

### Kernkonzepte

**Tool-Definition (JSON-Schema):** Das LLM sieht nur die Beschreibung und das
Parameter-Schema eines Tools – nicht den Code. Die Qualitaet der Tool-Nutzung
haengt fast vollstaendig von der Tool-Beschreibung ab – das LLM entscheidet
ausschliesslich anhand von Name, Beschreibung und Parameter-Schema.

Beispiel aus `tool_use_experiment.py` – so sieht der Kontrakt aus, den das LLM sieht:

```json
{
  "name": "adder",
  "description": "Addiert zwei Zahlen a und b und gibt die Summe zurueck. Nutze dieses Tool fuer Additionen.",
  "input_schema": {
    "type": "object",
    "properties": {
      "a": { "type": "number", "description": "Der Wert von a, z.B. 42" },
      "b": { "type": "number", "description": "Der Wert von b, z.B. 3" }
    },
    "required": ["a", "b"]
  }
}
```

Im Code uebernimmt die Hilfsklasse `ToolRegistry` das Erzeugen dieser
JSON-Definitionen. Sie ist ein internes Hilfsmittel – der eigentliche Kontrakt
ist das JSON-Schema, das bei jedem API-Call als `tools`-Parameter mitgeschickt wird.

**stop_reason:** Die API signalisiert ueber `stop_reason`, ob das LLM einen
Tool-Call machen will (`"tool_use"`) oder direkt antwortet (`"end_turn"`).

**tool_use_id:** Jeder Tool-Call hat eine eindeutige ID. Das Tool-Ergebnis wird
ueber diese ID dem urspruenglichen Call zugeordnet.

**State (messages-Liste):** Die `messages`-Liste ist der minimale State dieses
Experiments. Sie enthaelt die gesamte Konversationshistorie – User-Query,
LLM-Antwort mit Tool-Call, Tool-Ergebnis, finale Antwort. In Block 1.3 wird
dieselbe Struktur im ReAct-Loop verwendet.

---

## Ausfuehren

```bash
cd phase-1-fundamentals/block-2-tool-use
pip install -r requirements.txt
export ANTHROPIC_API_KEY="sk-..."
python tool_use_experiment.py
```

Das Script gibt jeden Schritt mit allen Details aus: Tool-Definitionen,
API-Response, Tool-Ausfuehrung, finales Ergebnis.

---

## Ergebnis

Das Experiment zeigt:
- **Zwei LLM-Calls** fuer eine Tool-Interaktion (erster Call entscheidet Tool,
  zweiter Call formuliert Antwort mit Ergebnis)
- Das LLM waehlt das richtige Tool basierend auf der Beschreibung
  (calculator vs. adder)
- Die `messages`-Liste waechst mit jedem Schritt – das ist der State

→ Siehe `tool_use_experiment.py` fuer die vollstaendige Implementierung.
→ In [Block 1.3](../block-3-react-agent/) wird dieser Flow in einen Loop
  eingebettet, der den Agenten ausmacht.
