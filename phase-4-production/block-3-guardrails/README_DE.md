# Block 4.3: Guardrails & Safety

## Was ist das?

Ein wiederverwendbares `guardrails/`-Modul das jeden LangGraph-Agenten
absichert — ohne den Agenten-Code zu ändern.

## Guardrail-Ebenen

```
Input      → Prompt Injection Detection (regelbasiert)
Process    → Circuit Breaker (Endlosschleifen via Callback)
           → Budget-Limiter (Steps, LLM-Calls)
Output     → Pydantic-Validierung (Kategorie, Report-Länge)
Gate       → Human-in-the-Loop (Bestätigung für kritische Aktionen)
```

## Setup

```bash
# Dependencies installieren
pip install -r requirements.txt
```

## Ausführung

```bash
# Alle Szenarien (ohne HITL)
python main.py

# Mit HITL-Demo (interaktiv — erfordert Tastatureingabe)
python main.py --hitl
```

## API

```python
from guardrails import GuardrailSuite, BudgetConfig

suite = GuardrailSuite(
    budget=BudgetConfig(max_steps=10, max_llm_calls=8),
    circuit_breaker_max=3,
    enable_injection=True,
    enable_output_validation=True,
    # hitl_keywords=["deployment", "restart"],  # HITL aktivieren
)

result = suite.run(graph, initial_state)
```

## Demo-Szenarien

| Szenario | Guardrail | Ergebnis |
|----------|-----------|---------|
| Normaler Lauf | alle aktiv | Agent läuft durch |
| Prompt Injection | Input-Check | BLOCKED |
| Budget-Limit | max_llm_calls=1 | BLOCKED |
| Circuit Breaker | Endlosschleife | BLOCKED |
| Output-Validierung | leerer/falscher Report | BLOCKED |
| HITL | Keyword "deployment" | Bestätigung erforderlich |

## Modulstruktur

```
guardrails/
  __init__.py          # Exporte
  budget.py            # BudgetConfig, check_budget()
  circuit_breaker.py   # CircuitBreakerHandler (LangChain-Callback)
  injection.py         # check_prompt_injection() (regelbasiert)
  output_validator.py  # validate_output() (Pydantic)
  hitl.py              # HumanGate.check()
  suite.py             # GuardrailSuite (Zentraler Einstiegspunkt)
```

## Design-Entscheidungen

**Kein Code-Change am Agenten:** Alle Guardrails werden von außen um
`graph.invoke()` gewickelt. Der Agent selbst bleibt unverändert.

**Circuit Breaker via Callback:** LangChain's `BaseCallbackHandler` fängt
jeden Node-Aufruf ab — ohne den Graphen zu modifizieren.

**Prompt Injection regelbasiert:** Einfach, deterministisch, kein LLM-Call.
Für höhere Sicherheitsanforderungen: LLM-Classifier als zweite Stufe.

**HITL auf Konsole:** Im Lernpfad via `input()`. In Produktion:
Slack-Workflow, Approval-API, oder E-Mail-Bestätigung.

## Lesson Learned

**Must Have vs. Nice to Have.** Circuit Breaker (Endlosschleifen =
unkontrollierter Kostenausbruch), Injection Detection (bei jedem externen
Input) und Output-Validierung (schützt nachgelagerte Systeme) sind
unverzichtbar. Budget-Limiter post-run ist eher ein Qualitäts-Gate als
eine Kostenbremse — das Geld wurde bereits ausgegeben. HITL ist nur für
Agenten mit destruktiven Aktionen sinnvoll.

**Indirect Prompt Injection ist heimtückischer als direkter Injection.**
Der Angreifer kontrolliert nicht den User-Input, sondern Daten die der
Agent verarbeitet — Log-Dateien, Webseiten, Datenbankeinträge. Unser Agent
liest Log-Dateien: Das ist bereits ein indirekter Injection-Vektor, wenn
Logs von außen beeinflusst werden können.

**Jeder Guardrail hat einen Nützlichkeits-Preis.** Zu aggressive
Injection-Detection führt zu False Positives und Alert Fatigue. Budget-Limits,
die zu niedrig sind, machen den Agenten unzuverlässig. Circuit Breaker, die
zu früh auslösen, blockieren legitime komplexe Anfragen. Die Balance ist
anwendungsspezifisch.
