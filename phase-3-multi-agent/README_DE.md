# Phase 3: Multi-Agent-Systeme

> **Kontext:** Dritte Phase im Lernpfad „Agentic AI – Vom Konzept zur Produktion"
> **Zielgruppe:** ML-/MLOps-Engineers, die verstehen wollen, wann mehrere Agenten besser sind als einer
> **Voraussetzung:** Phase 2 (LangGraph, MCP, Multi-Tool-Agent)

---

## Problemstellung

In Phase 2 haben wir einzelne Agenten gebaut — mit LangGraph als Fundament,
MCP als Tool-Standard und verschiedenen Tool-Quellen in einem Graphen. Jetzt
stellt sich die nächste Frage: Wann reicht ein Agent nicht mehr aus?

Ein einzelner Agent kann alle Tools haben und alle Entscheidungen treffen.
Aber je komplexer die Aufgabe, desto mehr konkurrieren Flexibilität und
Kontrollierbarkeit. Phase 3 beantwortet: Wann braucht man mehrere spezialisierte
Agenten — und wie koordiniert man sie?

---

## Leitprinzip: Spezialisierung durch Komposition

Mehrere Agenten lösen nicht dasselbe Problem wie ein Agent, nur besser.
Sie lösen ein anderes Problem: **Aufgaben, die komplex genug sind, um eigene
LLM-Calls, Tools und State zu rechtfertigen — und die sich klar abgrenzen lassen.**

> Der Supervisor orchestriert keine Tools, sondern Agenten. Das ist der
> entscheidende Unterschied zu Pattern B.

---

## Block 3.1 – Supervisor-Agent

**Verzeichnis:** [block-1-supervisor-agent/](block-1-supervisor-agent/)

### Das Problem

Wie koordiniert man mehrere spezialisierte Agenten? Wer entscheidet, welcher
Agent als nächstes ran kommt — und wie verhindert man, dass Sub-Agenten sich
gegenseitig aufrufen?

### Die Lösung

Das **Supervisor-Pattern** trennt Routing und Ausführung. Ein zentrales
Routing-LLM (der Supervisor) entscheidet nach jedem Sub-Agenten, wer als
nächstes dran ist. Sub-Agenten geben nie selbst an, wen sie als nächstes
aufrufen — das ist Separation of Concerns.

```
START → supervisor → log_analyst → supervisor → runbook_agent → supervisor → reporter → FINISH
                          ↑ Control Flow kehrt immer zum Supervisor zurück
```

Jeder Sub-Agent ist ein eigenständig kompilierter Graph — mit eigenem
LLM-Call, eigenem State und eigenen Tools. Das unterscheidet Pattern C
(Supervisor) von Pattern B (Single-Agent mit zentralem ToolNode).

### Key Insights

**Structured Output macht Routing sicher.** `Literal["log_analyst",
"runbook_agent", "FINISH"]` begrenzt die möglichen Routing-Werte hart —
das LLM kann keinen ungültigen Wert zurückgeben.

**Supervisor-Overhead hat seinen Preis.** Vier LLM-Calls nur für Routing in
einem Workflow, der fast immer dieselbe Reihenfolge durchläuft. Eine Pipeline
(Pattern A) wäre effizienter. Der Supervisor lohnt sich nur, wenn die
Reihenfolge wirklich situativ und kontextabhängig ist.

| Pattern | Routing-Entscheid | Wer entscheidet | Transparenz |
|---------|------------------|-----------------|-------------|
| Handoff | Graph-Kanten (fix) | Entwickler | Hoch |
| Supervisor (C) | LLM-Routing | Zentraler Supervisor | Mittel |
| Single-Agent (B) | LLM intern | Ein LLM | Niedrig |
| Swarm | Tool-Calls | Jeder Agent selbst | Niedrig |

---

## Block 3.2 – Handoff & Evaluation

**Verzeichnis:** [block-2-handoff-evaluation/](block-2-handoff-evaluation/)

### Das Problem

Was, wenn die Reihenfolge der Sub-Agenten zur Design-Zeit bekannt ist?
Dann braucht man kein Routing-LLM — feste Graph-Kanten reichen. Und wie
misst man, ob ein Pattern besser ist als ein anderes?

### Die Lösung

Das **Handoff-Pattern** ist Supervisor ohne Routing-LLM: feste Graph-Kanten,
kein zentrales Routing, drei LLM-Calls statt fünf. Deterministisch, günstig —
aber jede Abweichung vom Happy Path muss in den Graph-Kanten kodiert sein.

Ein **Evaluation-Framework** vergleicht Handoff, Pattern B (Single-Agent)
und C (Supervisor) auf 10 Testfällen mit regelbasierten Checks und
LLM-as-Judge.

**Swarm** (nicht implementiert) geht einen Schritt weiter: Agenten übergeben
via `transfer_to_X`-Tool-Calls selbst die Kontrolle. Routing emergiert aus
Einzelentscheidungen — mächtiger als Handoff, aber schwerer zu debuggen als
Supervisor.

### Key Insights

**Structured Output verhindert Halluzination in Pipelines.** Block 3.1 hat
gezeigt: freier LLM-Output halluziniert (erfundene PR-Nummern, nicht vorhandene
Befehle). Mit `with_structured_output(PydanticModel)` kann das LLM nur
ausfüllen, was das Schema erlaubt. Besonders kritisch in Pipelines, wo der
Output eines Agenten der Input des nächsten ist — Fehler pflanzen sich fort.

**LLM-as-Judge und Regex sind komplementär.** Regelbasierte Checks sind
deterministisch und CI/CD-tauglich. Der LLM-Judge bewertet, was Regex nicht
kann: inhaltliche Korrektheit und Umsetzbarkeit der Maßnahmen.

---

## Die zwei Blöcke zusammen

```
Block 3.1: Supervisor-Pattern          Block 3.2: Handoff & Evaluation
────────────────────────────           ────────────────────────────────
Zentrales Routing-LLM          ←→     Kein Routing-LLM (feste Kanten)
LLM entscheidet Reihenfolge    ←→     Entwickler entscheidet Reihenfolge
Overhead: mehr LLM-Calls       ←→     Effizienter: weniger LLM-Calls
Situativ, kontextabhängig      ←→     Deterministisch, auditierbar
```

Kein Pattern gewinnt immer. Die Wahl hängt davon ab, ob die Reihenfolge der
Schritte zur Design-Zeit bekannt ist — und ob Flexibilität den Mehraufwand
rechtfertigt.

---

## Wann Multi-Agent statt Single-Agent?

1. **Sub-Aufgaben sind komplex genug** für eigene LLM-Calls, Tools und State
2. **Klare Abgrenzung** zwischen den Rollen ist möglich
3. **Spezialisierung** reduziert den Kontext pro Agent (weniger Halluzination)
4. **Parallelisierung** ist möglich (Agenten können unabhängig laufen)

Wenn keines davon zutrifft: ein Agent mit mehr Tools ist einfacher, günstiger
und leichter zu debuggen.

---

## Quellen & Weiterführendes

- **LangGraph Multi-Agent Docs:** https://langchain-ai.github.io/langgraph/concepts/multi_agent/
- **langgraph-swarm:** https://github.com/langchain-ai/langgraph-swarm — Swarm-Pattern mit Tool-Call-Routing
- **Anthropic: „Building effective agents"** — Wann Supervisor, wann Pipeline, wann einfacher Agent
