# Block 1.1 – Die Anatomie eines KI-Agenten

> **Kontext:** Erster Block im Lernpfad "Agentic AI – Vom Konzept zur Produktion"
> **Zielgruppe:** ML-/MLOps-Engineers, die verstehen wollen, was einen Agenten von einer LLM-Pipeline unterscheidet
> **Voraussetzungen:** Grundkenntnisse in LLM-APIs (Anthropic/OpenAI), Python

---

## Problemstellung

Du hast LLMs in Pipelines eingesetzt – Prompt rein, Antwort raus. Vielleicht mit Retrieval davor oder Postprocessing danach. Aber das ist eine **Chain**: ein linearer, vorher festgelegter Ablauf. Was passiert, wenn die Aufgabe nicht vorhersagbar ist? Wenn das System selbst entscheiden muss, welchen Schritt es als naechstes tut, ob es ein Tool braucht, und wann es fertig ist?

Genau das unterscheidet einen **Agenten** von einer Pipeline. Ein Agent hat einen **Loop** – er beobachtet, denkt nach, handelt, beobachtet das Ergebnis, und entscheidet dann, ob er weitermachen oder eine Antwort geben soll. Das klingt einfach, veraendert aber die gesamte Architektur.

Dieser Block beantwortet drei Fragen:
1. Welche Komponenten machen ein System zu einem KI-Agenten?
2. Welche Architekturmuster gibt es, und wann setzt man welches ein?
3. Wie haengen Komponenten und Muster zusammen?

---

## Konzept: Agent vs. Workflow vs. Chain

Anthropic unterscheidet in ihrem Blog "Building effective agents" klar zwischen drei Abstufungen:

**Augmented LLM:** Ein LLM, das um Faehigkeiten erweitert wurde – Retrieval, Tool-Zugriff, Memory. Es kann Suchanfragen generieren, passende Tools auswaehlen und entscheiden, welche Informationen es behaelt. Das ist die Grundeinheit, auf der alles aufbaut.

**Workflow:** Ein System, in dem LLMs und Tools durch **vordefinierte Code-Pfade** orchestriert werden. Der Entwickler bestimmt den Ablauf. Beispiel: Prompt-Chaining, bei dem Schritt A immer vor Schritt B kommt, oder Routing, bei dem ein Classifier entscheidet, welcher Pfad genommen wird.

**Agent:** Ein System, in dem das LLM **dynamisch seinen eigenen Prozess steuert** – es entscheidet selbst, welche Tools es nutzt, in welcher Reihenfolge, und wann es fertig ist. Der Entwickler gibt dem Agenten Faehigkeiten (Tools) und eine Spezialisierung (System Prompt), aber nicht den exakten Weg – das Ziel kommt vom User (Query).

```
Chain:     [Input] → [Schritt A] → [Schritt B] → [Output]
                     (fest verdrahtet)

Workflow:  [Input] → [Router] → [Pfad A] oder [Pfad B] → [Output]
                     (Code entscheidet)

Agent:     [Input] → [Denken → Handeln → Beobachten] ↻ → [Output]
                     (LLM entscheidet, Loop)
```

### Die zentrale Einsicht

> "When building applications with LLMs, we recommend finding the simplest solution possible, and only increasing complexity when needed."
> — Anthropic, "Building effective agents"

Nicht jede Aufgabe braucht einen Agenten. Viele Aufgaben sind mit einem gut prompteten LLM oder einem einfachen Workflow besser (und guenstiger) geloest. Agenten lohnen sich, wenn die Aufgabe **Flexibilitaet** erfordert, wenn der Ablauf sich nicht vorhersagen laesst, und wenn das System auf **Zwischenergebnisse reagieren** muss.

---

## Die vier Kernkomponenten

Ein KI-Agent besteht aus vier essentiellen Komponenten. Fehlt eine davon, handelt es sich nicht um einen KI-Agenten.

### 1. LLM

Das LLM ist die Steuerungseinheit des Agenten. Es entscheidet, welches Tool aufgerufen wird, mit welchen Parametern, und ob das Ergebnis ausreicht oder weitere Schritte noetig sind. Das ist der zentrale Unterschied zu einem regelbasierten Agenten (RPA, Workflow-Automation): Die Entscheidungslogik ist nicht programmiert, sondern wird vom Sprachmodell dynamisch generiert.

Das macht den Agenten nicht-deterministisch – derselbe Input kann zu unterschiedlichen Pfaden fuehren. Deshalb sind Evaluation, Guardrails und Tracing bei KI-Agenten nicht optional: Man kann das Verhalten nicht durch Lesen des Codes erschoepfend verstehen.

### 2. Tool Use

Tools sind die Schnittstelle zwischen dem LLM und der Aussenwelt. Ohne Tools kann ein LLM nur Text generieren – es kann nicht handeln. Das LLM gibt einen strukturierten Tool-Call zurueck (Name + Parameter als JSON), dein Code fuehrt die Funktion aus und gibt das Ergebnis als Observation zurueck.

```
LLM → { "tool": "get_weather", "params": {"city": "Berlin"} }
       → Code fuehrt aus → Ergebnis → zurueck an LLM
```

**Die Qualitaet der Tool-Beschreibungen ist entscheidend.** LLM-APIs erwarten Tool-Definitionen mit Name, Beschreibung und JSON-Schema. Je praeziser die Beschreibung, desto besser die Tool-Auswahl. Vage Beschreibungen fuehren zu falschen Tool-Aufrufen.

**Parallele Tool-Calls:** Leistungsfaehige LLMs (Claude, GPT-4, Qwen 2.5) koennen mehrere Tool-Calls in einer einzigen Response zurueckgeben. Frameworks wie LangGraph verarbeiten diese parallel in einem Schritt.

→ **Vertiefung:** Siehe [Block 1.2](../block-2-tool-use/) fuer ein isoliertes Tool-Use-Experiment.

### 3. ReAct-Loop (Reason + Act)

Der Loop ist das definierende Merkmal eines Agenten. Ohne Loop hast du eine Chain (Input → Output), keinen Agenten. Das LLM alterniert zwischen Reasoning (Nachdenken) und Acting (Handeln). Nach jeder Aktion beobachtet es das Ergebnis und entscheidet, ob es weitermachen oder antworten soll.

**Ursprung:** Yao et al., 2022 – "ReAct: Synergizing Reasoning and Acting in Language Models". Reasoning-Traces helfen dem Modell, Aktionsplaene zu erstellen und zu aktualisieren, waehrend Aktionen es ermoeglichen, externe Informationen zu sammeln.

```
┌─────────────────────────────────────────────┐
│                 ReAct-Loop                  │
│                                             │
│  [Aufgabe] → Thought: Was muss ich tun?     │
│               ↓                             │
│              Action: Tool X aufrufen         │
│               ↓                             │
│              Observation: Ergebnis von X     │
│               ↓                             │
│              Thought: Reicht das?            │
│               ↓                             │
│         ┌─── Nein → zurueck zu Action        │
│         │                                   │
│         └─── Ja → Final Answer              │
└─────────────────────────────────────────────┘
```

→ **Vertiefung:** Siehe [Block 1.3](../block-3-react-agent/) fuer die vollstaendige Implementierung des ReAct-Loop.

### 4. State

Der Agent muss wissen, was in vorherigen Loop-Schritten passiert ist – welche Tools er aufgerufen hat, welche Ergebnisse er bekam, was er bereits versucht hat. Ohne State funktioniert der Loop nicht.

State umfasst mindestens die **Message-History** (Abfolge von User-, Assistant- und Tool-Messages). In Phase 1 ist der State bewusst einfach gehalten: eine Python-Liste `messages`. In Phase 2 (LangGraph) wird der State als TypedDict modelliert und kann ueber Checkpointer (SQLite, PostgreSQL) persistiert werden, um Sessions ueber Requests hinweg fortzufuehren.

Long-Term Memory (z.B. ueber eine Vektordatenbank) ist eine optionale *Erweiterung* des State, keine eigene Kernkomponente.

→ **Vertiefung:** Siehe [Phase 2, Block 1](../../phase-2-frameworks/block-1-langgraph-basics/) fuer typisiertes State-Management mit LangGraph (TypedDict, Checkpointing).

---

## System Prompt: Essentielle Konfiguration

Der System Prompt ist keine Architekturkomponente, sondern **Konfiguration** – aber essentielle Konfiguration. Ein Agent ohne System Prompt funktioniert technisch (er loopt, nutzt Tools, hat State), ist aber unspezialisiert.

Der System Prompt macht aus einem generischen LLM-in-a-Loop einen **spezialisierten** Agenten:
- **Rolle:** "Du bist ein MLflow-Analyse-Agent"
- **Verhalten:** "Antworte auf Deutsch, fasse Ergebnisse zusammen"
- **Constraints:** "Loesche niemals Daten ohne Bestaetigung"
- **Tool-Guidance:** "Nutze zuerst list_experiments, bevor du nach Runs suchst"

---

## Architekturmuster

Die folgenden Muster sind **optionale Architekturentscheidungen**, die auf den vier Kernkomponenten aufbauen. Sie beschreiben, wie ein Agent seine Arbeit organisiert.

### 1. Explizites Planning

Jedes hinreichend gute LLM plant **implizit** – bei einer komplexen Aufgabe ueberlegt es intern "zuerst X, dann Y". Dieser Plan ist aber nicht als strukturierter Output greifbar. Explizites Planning macht dieses Verhalten **kontrollierbar**: Ein dedizierter `plan`-Node im Graph erzwingt einen strukturierten Plan (z.B. via Structured Output / Pydantic-Modell), bevor der naechste Node ausfuehrt. Der Plan wird Teil des State und ist inspizierbar.

**Ablauf:**

```
┌───────────────────────────────────────────────────┐
│                   Planning                        │
│                                                   │
│  [Komplexe Aufgabe]                               │
│       ↓                                           │
│  plan-Node: LLM erstellt strukturierten Plan      │
│    → SearchPlan(queries=["...", "..."])            │
│       ↓                                           │
│  execute-Node: Arbeitet Plan-Schritte ab          │
│       ↓                                           │
│  ... (ggf. replan-Node passt Plan an)             │
│       ↓                                           │
│  Finales Ergebnis                                 │
└───────────────────────────────────────────────────┘
```

**Varianten:**
- **Plan-and-Execute:** Plan wird einmal erstellt und strikt abgearbeitet
- **Adaptive Planning:** Plan wird nach jedem Schritt ueberprueft und bei Bedarf angepasst
- **Hierarchical Planning:** Grober Plan wird in Sub-Plaene zerlegt

**Steuerbarkeit:** Wie und ob ein LLM plant, laesst sich bestenfalls durch den Prompt beeinflussen – es gibt keine Garantie. Structured Output (Pydantic-Modelle) erzwingt zumindest die *Struktur* des Plans, aber nicht die inhaltliche Qualitaet.

→ **Vertiefung:** Siehe [Phase 2, Block 1](../../phase-2-frameworks/block-1-langgraph-basics/) fuer einen Research-Agenten mit explizitem plan-Node und Structured Output.

---

### 2. Reflection

**Was es ist:** Ein dedizierter Schritt, in dem das **fertige Ergebnis** eines Agenten durch ein LLM bewertet und bei Bedarf verbessert wird. Reflection ist – anders als Planning – eine bewusste Architekturentscheidung: Ohne einen expliziten Bewertungs-Node passiert keine systematische Qualitaetspruefung.

**Abgrenzung zur Micro-Bewertung im Loop:** Bei jedem ReAct-Zyklus schaut das LLM auf die Observation und entscheidet "Reicht das oder brauche ich mehr?". Das ist eine implizite Zwischenbewertung, aber keine systematische Pruefung des Endergebnisses gegen definierte Kriterien. Reflection als Architekturmuster bezieht sich auf die **explizite Bewertung des finalen Outputs**.

**Ablauf:**

```
┌───────────────────────────────────────────────────┐
│                  Reflection                       │
│                                                   │
│  [Aufgabe] → Agent generiert Ergebnis v1          │
│                  ↓                                │
│              Bewertung von v1:                    │
│              "Fehler in Zeile 3,                  │
│               Edge Case nicht abgedeckt"           │
│                  ↓                                │
│              Agent generiert Ergebnis v2           │
│                  ↓                                │
│              Bewertung von v2:                    │
│              "Kriterien erfuellt"                 │
│                  ↓                                │
│              Output: v2                           │
└───────────────────────────────────────────────────┘
```

**Varianten der Bewertung:**

- **Self-Reflection:** Dasselbe LLM bewertet seinen eigenen Output. Guenstig, aber mit blindem Fleck.
- **Reflection durch zweites LLM:** Ein separates Modell bewertet. Teurer, aber unabhaengiger.
- **Deterministische Qualitaetspruefung:** Automatisierte Tests, Schema-Validierung oder regelbasierte Checks. Streng genommen keine *Reflection* (kein LLM bewertet), sondern eine **Validierung** – architektonisch aber derselbe Node und dieselbe Conditional Edge.

In der Praxis kombiniert man deterministische Checks (guenstig, zuverlaessig) mit LLM-basierter Reflection (teuer, flexibel).

→ **Vertiefung:** Siehe [Phase 3, Block 2](../../phase-3-multi-agent/block-2-handoff-evaluation/) fuer eine praktische Umsetzung von Evaluation im Multi-Agent-Kontext.

---

## Zusammenspiel: Komponenten und Muster

Jede Kernkomponente hat einen essentiellen Kern und optionale Architekturentscheidungen. Die Muster bauen darauf auf:

| | Essentiell | Architekturentscheidung |
|---|---|---|
| **LLM** | Steuerungseinheit | Cloud vs. Self-hosted, Modellgroesse |
| **ReAct-Loop** | Es muss einen Loop geben | `while`-Schleife vs. StateGraph (LangGraph) |
| **Tools** | Mindestens ein Tool | Lokal vs. Remote (MCP), Tool-Granularitaet |
| **State** | Message-History | Zusaetzliche State-Felder, Checkpointing, Long-Term Memory |
| **Planning** | Implizit (LLM plant von sich aus) | Explizit (dedizierter Node + Structured Output) |
| **Reflection** | Implizit (LLM bewertet Observations im Loop) | Dedizierter Bewertungsschritt (Self-Reflection, zweites LLM, Validierung) |

### Entscheidungshilfe

| Situation | Ansatz |
|-----------|--------|
| Einfache Frage, eine Tool-Abfrage | Kernkomponenten reichen (ein Loop-Durchlauf) |
| Aufgabe mit mehreren Schritten | Kernkomponenten reichen (LLM plant implizit) |
| Plan soll inspizierbar und kontrollierbar sein | + Explizites Planning |
| Ergebnisqualitaet muss geprueft werden | + Reflection oder Validierung |
| Komplexe Aufgabe mit hohen Qualitaetsanforderungen | + Explizites Planning + Reflection |

---

## Quellen & Leseempfehlungen

1. **Anthropic: "Building effective agents"** – https://www.anthropic.com/research/building-effective-agents
2. **Yao et al.: "ReAct: Synergizing Reasoning and Acting in Language Models"** (2022) – https://arxiv.org/abs/2210.03629
3. **Lilian Weng: "LLM Powered Autonomous Agents"** (2023) – https://lilianweng.github.io/posts/2023-06-23-agent/
4. **Anthropic: "Effective context engineering for AI agents"** (2025) – https://www.anthropic.com/engineering/effective-context-engineering-for-ai-agents
5. **Anthropic: "Demystifying evals for AI agents"** (2026) – https://www.anthropic.com/engineering/demystifying-evals-for-ai-agents

---

## Code

→ Siehe `agent_anatomy.py` fuer Skelett-Implementierungen aller Kernkomponenten und Architekturmuster.

---

## Lessons Learned

**Ein Agent ist kein abgegrenztes Stueck Software.** Eine Datenbank, ein Message Queue,
ein Web Browser — das sind eigenstaendige Systeme mit intrinsischen Faehigkeiten. Ein
KI-Agent ist das nicht. Er ist ein *virtuelles Konstrukt*: das Zusammenspiel von LLM,
Loop, Tools und State, und die emergenten Eigenschaften, die daraus entstehen.

"Einen Agenten bauen" heisst in der Praxis: Glue Code schreiben, der definiert, welches
LLM, welche Tools, welchen State und welchen Loop man zusammensteckt. Die eigentlichen
Faehigkeiten — Reasoning, Handlungsfaehigkeit, Gedaechtnis — stecken in den Komponenten,
nicht im Agent-Code. Vergleichbar mit einem Orchester: Partitur und Dirigent sind nicht 
die Musik (Orchestrierung). Die Instrumente und Spieler sind nicht die Musik (Komponenten). 
Die Musik entsteht erst, wenn beides zusammenspielt.

**Vier Kernkomponenten, nicht vier Muster.** Ein KI-Agent besteht aus LLM, ReAct-Loop,
Tools und State. Das sind keine optionalen Architekturentscheidungen — ohne eine dieser
Komponenten handelt es sich nicht um einen KI-Agenten. Planning und Reflection sind
Architekturmuster, die *auf* diesen Komponenten aufbauen.

**Planning ist ein emergentes Verhalten** des LLM, das man durch Architektur (dedizierter
Node, Structured Output) explizit und kontrollierbar machen *kann*. Reflection dagegen
ist eine bewusste Entscheidung — ohne einen expliziten Bewertungsschritt passiert keine
systematische Qualitaetspruefung.
