# Block 3.2: Handoff & Evaluation

## Das Handoff-Pattern

Block 3.1 hat das Supervisor-Pattern eingeführt: ein zentrales LLM routet
zwischen Sub-Agenten. Aber was, wenn die Reihenfolge zur Design-Zeit bekannt
ist? Dann braucht man kein Routing-LLM — feste Graph-Kanten reichen.

```
Handoff
  START → log_analyst → runbook_agent → reporter → END
  - Feste Kanten wie Pattern A, aber mit Sub-Agenten statt einfachen Nodes
  - Kein Routing-LLM, kein Supervisor-Overhead
  - Deterministisch, günstig, aber unflexibel
```

Der Unterschied zu Pattern A: Beim Handoff ist jeder Node ein eigenständiger
Sub-Graph mit eigenem LLM-Call und eigenem State — nicht eine einfache
Python-Funktion. Das lohnt sich, wenn die einzelnen Schritte komplex genug
sind, um eigene Prompts, Structured Outputs oder Tool-Aufrufe zu rechtfertigen.

**Geeignet für:** Bekannte, lineare Prozesse — ETL-Pipelines, Dokumenten-
verarbeitung (Extraktion → Validierung → Speicherung), Rechnungsverarbeitung.

### Error Handling im Handoff

Beim Supervisor passiert der Check *bevor* ein Node aufgerufen wird — bei
Fehlern wird der Node übersprungen. Im Handoff läuft jeder Node an, prüft
das Feedback selbst und steigt dann aus. Das führt zu einem Copy-Paste-Problem:
`if state.get("feedback"): return ...` muss in jedem nachgelagerten Node
repliziert werden. Die sauberere Lösung: ein Conditional Edge nach dem ersten
Node, der bei Fehler direkt zu einem `error_reporter` und dann zu END springt.

## Evaluation: Drei Pattern im Vergleich

Um zu verstehen, wann welches Pattern sinnvoll ist, vergleicht ein
Evaluation-Framework Handoff mit zwei bekannten Pattern auf denselben
Testfällen — nicht durch Theorie, sondern durch messbare Metriken.

```
Pattern B: Single-Agent
  START → agent ⇄ tools → extract → END
  - LLM entscheidet alles (welches Tool, wie oft, in welcher Reihenfolge)
  - Flexibel, aber Black Box
```
**Geeignet für:** Exploratives Recherchieren, unstrukturierte Aufgaben,
Chatbots, Code-Assistent der selbst entscheidet welche Dateien er liest.

```
Pattern C: Supervisor (Block 3.1)
  START → supervisor → log_analyst → supervisor → runbook_agent → supervisor → reporter → END
  - Zentrales LLM routet zwischen Sub-Agenten
  - Flexibel und kontrollierbar, aber Overhead durch Supervisor-Calls
```
**Geeignet für:** Workflows mit variablem Ablauf, wo Schritte übersprungen
oder wiederholt werden müssen — z.B. Incident Response mit Feedback-Loop,
Content-Pipeline (Recherche → Schreiben → Review, aber Review kann zurück).

## Warum Structured Outputs?

Block 3.1 hat gezeigt: Freier LLM-Output halluziniert. Der Reporter hat
Befehle erfunden, die nicht im Runbook standen. Die Lösung ist
`with_structured_output(PydanticModel)` für jeden Agenten, dessen Output
weiterverarbeitet wird.

```python
class LogAnalysis(BaseModel):
    category: Literal["oom", "timeout", "unknown"]
    severity: Literal["critical", "high", "medium", "low"]
    patterns: list[str]   # nur was in den Logs steht
    summary: str

analysis = llm.with_structured_output(LogAnalysis).invoke(messages)
```

Das LLM kann nur ausfüllen, was das Schema erlaubt. Halluzinierte Felder
(z.B. nicht vorhandene PR-Nummern) haben keinen Platz.

**Einschränkung:** `with_structured_output` eignet sich nicht für alle
Patterns gleich gut. Beim Single-Agent arbeitet das LLM in einer
Konversationsschleife und braucht die Freiheit, Zwischengedanken zu
formulieren. Structured Output würde jeden Schritt in ein Schema zwingen
und die Tool-Call-Logik stören. Die sauberere Lösung: Structured Output
nur im finalen Extraktionsschritt, wenn die Konversation abgeschlossen ist.

## LLM-as-Judge

Die Evaluation kombiniert regelbasierte Checks mit einem LLM-Judge:

```
Regelbasiert:
  correct_category  → category == expected_category
  has_keyword       → expected_keyword in report (case-insensitive)

LLM-as-Judge (Skala 1-5):
  5 = Vollständig, korrekte Kategorie, klare Maßnahmen, keine Halluzinationen
  4 = Weitgehend vollständig, kleine Lücken
  3 = Korrekte Kategorie, Maßnahmen unvollständig
  2 = Kategorie falsch oder wichtige Infos fehlen
  1 = Unbrauchbar
```

Der Judge bewertet das, was Regex nicht kann: Ist die Diagnose inhaltlich
korrekt? Sind die Maßnahmen umsetzbar?

## Das vierte Pattern: Swarm

Nicht in diesem Block implementiert, aber konzeptuell wichtig.

Im Swarm-Pattern übergeben Agenten die Kontrolle nicht über Graph-Kanten
(Handoff) oder einen zentralen Supervisor, sondern über **Tool-Calls**:
Jeder Agent hat `transfer_to_X`-Tools und entscheidet selbst, an wen er
übergibt.

```
Agent A → ruft transfer_to_B() → Agent B übernimmt
Agent B → ruft transfer_to_C() → Agent C übernimmt
Agent C → ruft transfer_to_A() → zurück zu A
```

Das Routing *emergiert* aus den Einzelentscheidungen — kein zentraler
Überblick, kein fixer Graph. Technisch ist der Mechanismus identisch mit
Pattern B (`bind_tools` + Tool-Call) — nur dass die Tools `transfer_to_X`
statt Datenzugriff sind. Das macht Swarm flexibler als Handoff, aber
genauso intransparent wie Single-Agent.

**Geeignet für:** Viele spezialisierte Agenten mit dynamischen, nicht
vorhersehbaren Abhängigkeiten (Customer Support, medizinische Triage,
Code-Review mit mehreren Spezialisten).

| Pattern | Routing-Entscheid | Wer entscheidet | Transparenz |
|---------|------------------|-----------------|-------------|
| Handoff | Graph-Kanten (fix) | Entwickler | Hoch |
| Supervisor (C) | LLM-Routing | Zentraler Supervisor | Mittel |
| Single-Agent (B) | LLM intern | Ein LLM | Niedrig |
| Swarm | Tool-Calls | Jeder Agent selbst | Niedrig |

LangGraph unterstützt Swarm über das `langgraph-swarm`-Package.

## Wann welches Pattern?

| Situation | Empfehlung |
|-----------|-----------|
| Reihenfolge zur Design-Zeit bekannt | Handoff |
| Reihenfolge variiert je nach Input | Supervisor (Pattern C) |
| Aufgabe ist explorativ, nicht-deterministisch | Single-Agent (Pattern B) |
| Viele Agenten, dynamische Abhängigkeiten | Swarm |
| Produktion, Audit-Anforderungen | Handoff oder Supervisor (expliziter State) |

## Key Takeaway

**Handoff = Supervisor ohne Routing-Overhead.**

Drei LLM-Calls statt fünf (kein Supervisor zwischen den Schritten).
Dafür keine zentrale Kontrolle — jede Abweichung vom Happy Path muss in
den Graph-Kanten selbst kodiert werden.

## Lessons Learned

**Handoff ist nicht Supervisor und nicht Swarm.** Beim Handoff-Pattern
übergeben Agenten die Kontrolle direkt an den nächsten Agenten — ohne
zentralen Router. Aber der Kontrollfluss ist fix: die Kanten sind zur
Design-Zeit durch den Entwickler verdrahtet, nicht zur Laufzeit durch ein
LLM. Das macht Handoff deterministisch und gut debuggbar — und ungeeignet
für Fälle, wo die Reihenfolge vom Input abhängt.

Swarm geht einen Schritt weiter: Jeder Agent entscheidet selbst über
`transfer_to_X`-Tool-Calls, an wen er übergibt. Routing emergiert aus
Einzelentscheidungen statt einem Plan. Das ist mächtiger, aber schwerer
zu verstehen und zu debuggen — kein zentraler Überblick, kein fixer Graph.

**Structured Output ist die Lösung für Halluzination in Pipelines.** Block
3.1 hat gezeigt, was passiert wenn Agenten freien Text produzieren: der
Reporter erfindet Befehle und PR-Nummern, die nie existiert haben. Mit
`with_structured_output(PydanticModel)` kann das LLM nur ausfüllen, was
das Schema erlaubt — halluzinierte Felder haben strukturell keinen Platz.
Das ist besonders wichtig in Pipelines, wo der Output eines Agenten der
Input des nächsten ist. Fehler pflanzen sich fort.

**LLM-as-Judge und Regex sind komplementär, nicht konkurrierend.**
Regelbasierte Checks (korrekte Kategorie, Keyword vorhanden) sind
deterministisch und CI/CD-tauglich. Der LLM-Judge bewertet das, was Regex
nicht kann: inhaltliche Korrektheit, Umsetzbarkeit der Maßnahmen, fehlende
Halluzinationen. Beide zusammen geben ein vollständiges Bild.

**Die Evaluierungsmetrik muss zum Pattern passen.** Der Single-Agent hat
0/10 bei „Korrekte Kategorie" — nicht weil er falsch klassifiziert, sondern
weil er `error_category` nie in den State schreibt. Die Klassifizierung
passiert intern im LLM-Kontext, nicht als explizites State-Feld. Eine
State-Feld-Metrik ist für Black-Box-Patterns nicht anwendbar. Der LLM-Judge
ist die ehrlichere Metrik für den Single-Agent, weil er den Output inhaltlich
bewertet — nicht ob ein internes Feld gesetzt wurde.

## Verzeichnisstruktur

```
block-2-handoff-evaluation/
  state.py             # IncidentState (gemeinsam für alle Pattern)
  handoff_graph.py     # Handoff: feste Pipeline
  single_agent.py      # Pattern B: bind_tools + ToolNode
  main.py              # Einstiegspunkt: startet Evaluation
  requirements.txt
  evaluation/
    __init__.py
    test_cases.py      # 10 Testfälle (5x OOM, 5x Timeout)
    evaluator.py       # Metriken + LLM-as-Judge + Vergleichstabelle
  simulation/
    logs/
      oom.log          # OOM-Szenario
      timeout.log      # Timeout-Szenario
    runbooks/
      oom.md
      timeout.md
```

## Setup

```bash
pip install -r requirements.txt
# ANTHROPIC_API_KEY in .env setzen
```

## Ausführung

```bash
python main.py
```
