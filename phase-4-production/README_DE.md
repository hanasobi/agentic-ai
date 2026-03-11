# Phase 4: Production Engineering für Agenten

> **Kontext:** Vierte Phase im Lernpfad "Agentic AI – Vom Konzept zur Produktion"
> **Zielgruppe:** ML-/MLOps-Engineers, die einen Agenten produktionsreif machen wollen
> **Voraussetzung:** Phase 3 (Multi-Agent-System mit LangGraph und Handoff-Evaluation)

---

## Problemstellung

In Phase 3 haben wir einen funktionierenden SRE-Agenten gebaut: LangGraph-Graph,
Supervisor-/Handoff-Pattern, erste Evaluation. Aber "funktioniert auf meinem Laptop"
ist kein Produktionsstandard.

Was fehlt, um einen Agenten wirklich in Produktion zu bringen?

1. **Sichtbarkeit:** Was passiert *inside* des Agenten zur Laufzeit?
2. **Qualitätssicherung:** Wird der Agent schlechter nach einem Prompt-Update?
3. **Sicherheit:** Was passiert, wenn ein Angreifer Inputs manipuliert oder der Agent in eine Endlosschleife gerät?
4. **Deployment:** Wie exponiert man den Agenten als Service für andere Systeme?

Diese vier Fragen entsprechen den vier Blöcken dieser Phase.

---

## Leitprinzip: Nicht im Agenten bauen, sondern darum herum

Phase 4 verändert den Agenten selbst **nicht**. LangSmith funktioniert über
Umgebungsvariablen. `GuardrailSuite` wrappt `graph.invoke()` von außen.
FastAPI ruft den Agenten als Funktion auf, ohne seine Interna zu kennen.

> Je mehr man den Agenten selbst ändern muss, um ihn produktionsreif zu machen,
> desto schlechter ist die Architektur.

Das ist die Agent-Entsprechung von **Separation of Concerns**: Fachlogik (Agent)
und Betriebslogik (Tracing, Guardrails, Deployment) gehören in separate Schichten.

---

## Block 4.1 – Observability

**Verzeichnis:** [block-1-observability/](block-1-observability/)

### Das Problem

Ein LLM-Agent hat eine variable Anzahl an Schritten. Im Gegensatz zu einem ML-Modell
(Input → Prediction) kann ein Agent 2 oder 20 LLM-Calls brauchen — je nach Aufgabe.
Standard-Monitoring-Metriken (Latenz, Error Rate) greifen zu kurz: Man sieht, dass
ein Run 45 Sekunden dauerte, aber nicht *warum* oder *welcher Schritt* das Bottleneck war.

### Die Lösung

**LangSmith-Tracing** instrumentiert den Agenten ohne Code-Änderungen — ausschließlich
über Umgebungsvariablen. Jeder `graph.invoke()`-Call wird zu einem **Trace**
(= Root-Run), jeder Node zu einem untergeordneten **Run** mit Typ "chain".

```
Trace (graph.invoke)
  ├── Run: log_analyst       (chain) → Input: State, Output: log_analysis
  ├── Run: run_book_agent    (chain) → Input: State, Output: runbook
  └── Run: reporter          (chain) → Input: State, Output: report
```

Jeder Run enthält: Input/Output-State, Latenz, Token-Anzahl, Modell-ID.

### Key Insight

Der teuerste Node ist nicht der erste, sondern der letzte: Er bekommt den
akkumulierten Kontext aller vorherigen Schritte als Input. Token-Kosten wachsen
mit der Tiefe des Agenten.

**Vergleich mit ML-Monitoring:**

| ML-System | Agent |
|-----------|-------|
| Feste Pipeline → konsistente Metriken | Variable Schrittzahl → Metriken pro Run |
| Latenz = Inference-Zeit | Latenz = Σ aller LLM-Calls + Tool-Ausführungen |
| Error = Prediction außerhalb Range | Error = falscher Node-Pfad, Halluzination |
| Drift-Detection auf Features | Qualitäts-Drift auf Agent-Outputs |

---

## Block 4.2 – Evaluation & Testing

**Verzeichnis:** [block-2-evaluation/](block-2-evaluation/)

### Das Problem

Wie erkennt man, ob eine Prompt-Änderung den Agenten besser oder schlechter macht?
"Manuell testen" skaliert nicht. Und LLM-Outputs sind nicht deterministisch —
derselbe Input liefert leicht unterschiedliche Outputs.

### Die Lösung

Ein **Evaluations-Framework** mit vier Dimensionen:

| Dimension | Metrik | Deterministisch? |
|-----------|--------|-----------------|
| Task Success | Korrekte Fehlerkategorie (oom/timeout/unknown) | Ja |
| Tool Selection | Runbook-Keywords im Output | Ja |
| Response Quality | LLM-as-Judge (Score 1–5) | Nein |
| Efficiency | Steps + LLM-Calls | Ja |

**Regression Testing:** `baseline.json` speichert die Ergebnisse eines bekannt-guten
Agenten. `diff_baseline()` erkennt Qualitätsabfälle ≥1 Punkt und schlägt Alarm.

### Key Insights

**LLM-as-Judge ist nicht für CI/CD geeignet.** Er ist nicht-deterministisch —
derselbe Output kann heute 4/5 und morgen 3/5 bekommen. Nur regelbasierte Metriken
(korrekte Kategorie, Runbook-Keywords) eignen sich als harte Gates.

**Eval-Versioning ist das schwierigste Problem.** Eine Baseline ist nur dann
mit einer neuen Evaluation vergleichbar, wenn Judge-Modell, Prompt-Hash,
Testset-Hash und Agent-Commit-SHA identisch sind. Fehlt eine dieser Dimensionen,
ist der Vergleich wertlos.

---

## Block 4.3 – Guardrails & Safety

**Verzeichnis:** [block-3-guardrails/](block-3-guardrails/)

### Das Problem

Agenten können aktiv Schaden anrichten — durch Tool-Calls, Deployments,
Datenbankschreibvorgänge. Ein klassisches ML-Modell macht falsche Vorhersagen;
ein Agent kann falsche *Aktionen* ausführen. Das macht Guardrails existenziell.

### Die Lösung

`GuardrailSuite` wrappt `graph.invoke()` mit fünf Schichten:

```
1. Input-Check:    Prompt Injection Detection (regex, vor Agent-Start)
2. HITL:           Human-in-the-Loop Gate bei kritischen Keywords
3. Circuit Breaker: LangChain-Callback zählt Node-Wiederholungen (mid-run)
4. Budget:          recursion_limit verhindert Endlosläufe (mid-run)
5. Output-Check:   Pydantic-Validierung des finalen States
```

### Key Insights

**Must Have vs. Nice to Have:**
- *Must Have:* Circuit Breaker (Endlosschleifen = unkontrollierter Kostenausbruch),
  Injection Detection (bei jedem externen Input), Output-Validierung (schützt
  nachgelagerte Systeme).
- *Nice to Have:* Budget-Limiter post-run (ist ein Qualitäts-Gate, keine Kostenbremse —
  Geld wurde bereits ausgegeben), HITL (nur für destruktive Aktionen sinnvoll).

**Indirect Prompt Injection** ist heimtückischer als direkter Injection: Der Angreifer
kontrolliert nicht den User-Input, sondern Daten die der Agent verarbeitet —
Log-Dateien, Webseiten, Datenbankeinträge.

**Defense in Depth:** Kein einzelner Guardrail reicht. Circuit Breaker erkennt Schleifen
(viele billige Calls), Token-Budget erkennt teure Einzelschritte — sie sind komplementär.

---

## Block 4.4 – Deployment & Operations

**Verzeichnis:** [block-4-deployment/](block-4-deployment/)

### Das Problem

Ein Agent ist eine Python-Funktion — kein Service. Andere Systeme können ihn nicht
aufrufen. Und ein Agent-Run dauert 10–30 Sekunden: zu lang für eine synchrone
HTTP-Antwort.

### Die Lösung

**FastAPI REST-Service** mit einem Async-Job-Pattern:

```
POST /incidents        → 202 Accepted, gibt job_id zurück (sofort)
GET  /incidents/{id}   → Job-Status: pending → running → completed/failed
GET  /health           → Liveness-Check für Load Balancer
```

Der Agent läuft synchron (LangGraph/LLM-Calls blockieren den Thread), wird aber
via `run_in_executor()` in einen Thread-Pool ausgelagert. Der FastAPI Event Loop
bleibt frei und kann während des Agent-Runs andere Requests bedienen.

**Der kompilierte LangGraph-Graph ist stateless** — er kann als Singleton
geteilt werden. Parallele Runs sind möglich, weil jeder `graph.invoke(state)`-Call
seinen eigenen State-Dict bekommt. Analogie: Eine Flask-View-Funktion ist auch
ein Singleton, bedient trotzdem tausende Requests gleichzeitig.

### Was bis Produktionsreife fehlt

| Feature | Demo | Produktion |
|---------|------|------------|
| Authentifizierung | Keine | API-Key / OAuth |
| Job-Store | In-Memory-Dict | Redis |
| Worker | asyncio.create_task | Celery |
| Job-Persistenz | Verloren bei Neustart | Redis / DB |
| Rate Limiting | Keines | Nginx / API Gateway |

---

## Die vier Blöcke zusammen

```
Observability  →  Evaluation  →  Guardrails  →  Deployment
     ↓                ↓               ↓               ↓
  Sehen was        Messen ob       Absichern        Exponieren
  passiert         es gut ist      vor Schäden      als Service
```

Sie sind nicht sequenziell, sondern **gleichzeitig notwendig**. Ein Agent
ohne Tracing ist eine Blackbox. Ein Agent ohne Evaluation driftet unbemerkt.
Ein Agent ohne Guardrails ist ein Sicherheitsrisiko. Ein Agent ohne Deployment
ist kein Service.

## Lesson Learned

**Reihenfolge in der Praxis: Evaluation zuerst.** Nicht Tracing, nicht
Guardrails — zuerst Evaluation, um direktes Qualitätsfeedback zu bekommen.
Guardrails um einen kaputten Agenten zu bauen ist Verschwendung. Dann
Guardrails als Voraussetzung für Produktion. Deployment folgt erst, wenn
Qualität und Sicherheit sichergestellt sind. Tracing kann zuletzt kommen —
es gibt Sichtbarkeit in das *wie*, während Evaluation das *ob* beantwortet.

---

## Quellen & Weiterführendes

- **Anthropic: "Building effective agents"** – Grundlage für Agent-Design-Prinzipien
- **LangSmith Docs:** https://docs.smith.langchain.com – Tracing & Observability
- **FastAPI Docs:** https://fastapi.tiangolo.com – Async-Patterns, Lifespan
- **OWASP LLM Top 10:** https://owasp.org/www-project-top-10-for-large-language-model-applications
  – Prompt Injection, Insecure Output Handling und weitere LLM-spezifische Risiken
