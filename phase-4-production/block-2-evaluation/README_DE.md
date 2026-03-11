# Block 4.2: Evaluation & Testing

## Was ist das?

Eine Evaluation-Pipeline für den Handoff-Agenten aus Phase 3 mit:
- **20 Testfällen** (10 Basis aus Phase 3 + 10 härtere Edge Cases)
- **LLM-as-Judge** Qualitätsbewertung (1–5)
- **Regression-Testing** mit gespeicherter Baseline
- **Auto-generierter Markdown-Report**

## Kernkonzepte

### Evaluations-Ebenen

| Ebene | Metrik | Art |
|-------|--------|-----|
| Task Success | Korrekte Fehler-Kategorie | regelbasiert |
| Tool Selection | Runbook-Keyword im Report | regelbasiert |
| Response Quality | LLM-as-Judge Score (1–5) | nicht-deterministisch |
| Effizienz | LLM-Calls, Steps | regelbasiert |

### Regression-Testing

```
Erster Lauf:   python main.py --save-baseline
               → speichert baseline/baseline.json

Folgeläufe:    python main.py
               → vergleicht mit Baseline
               → meldet Regressionen (Score sank >= 1 Punkt)
```

### Testset-Struktur

```
Basis (Phase 3):    oom_01..05, timeout_01..05   — einfache, klare Incidents
Erweitert (neu):    oom_06..10, timeout_06..10   — härtere Edge Cases:
                      - Java OutOfMemoryError
                      - Node-level MemoryPressure
                      - Sidecar-Container OOM
                      - Frühwarnung (kein OOMKill, aber Trend)
                      - Init-Container-Absturz
                      - Redis connection timeout
                      - gRPC DEADLINE_EXCEEDED
                      - DNS-Timeout
                      - External API timeout
                      - Connection-Pool erschöpft
```

## Setup

```bash
# .env aus Phase 3 oder neu anlegen (ANTHROPIC_API_KEY)
cp ../../phase-3-multi-agent/block-2-handoff-evaluation/.env .env

# Dependencies installieren
pip install -r requirements.txt
```

## Ausführung

```bash
# Erster Lauf — Baseline erstellen
python main.py --save-baseline

# Folgeläufe — Regression-Check
python main.py

# Nur Basis-Testfälle (10 statt 20, für schnellen Check)
python main.py --no-extended

# Report öffnen
open reports/eval-report-*.md
```

## Dateistruktur

```
block-2-evaluation/
  evaluation/
    test_cases.py    # 20 Testfälle (importiert Phase 3 + 10 neue)
    evaluator.py     # Eval-Logik + LLM-as-Judge
    report.py        # Markdown-Report + Baseline-Verwaltung
  baseline/
    baseline.json    # gespeicherte Baseline (nach --save-baseline)
  reports/
    eval-report-*.md # auto-generierte Reports (ein pro Lauf)
  main.py
  requirements.txt
```

## Lesson Learned

**LLM-as-Judge eignet sich nicht als CI/CD-Gate.** Der Score ist
nicht-deterministisch — derselbe Output kann heute 4/5 und morgen 3/5
bekommen. Nur regelbasierte Metriken (`correct_category`, Runbook-Keywords)
eignen sich als harte Gates. LLM-as-Judge ist eine Soft-Metric zur
Beobachtung, kein Entscheidungskriterium.

**Eval-Versioning ist das schwierigste Problem.** Eine Baseline ist nur
vergleichbar, wenn Judge-Modell, Prompt-Hash, Testset-Hash und
Agent-Commit-SHA identisch sind. Ändert sich das Judge-Modell (neues Release),
sind alte Scores nicht mehr vergleichbar. Ohne dieses Tracking ist
Regression-Testing nicht vertrauenswürdig. Tools wie LangSmith (Datasets,
Experiments) bieten hier Unterstützung — ähnlich wie MLflow für klassische
ML-Experimente.

**Testset-Erstellung ist einfacher, Evaluation ist schwieriger.** Statt
tausender gelabelter Beispiele reichen 20 geschriebene Testfälle mit
`expected_category` und `expected_runbook_keyword`. Aber nicht alle Aspekte
sind deterministisch messbar — Report-Qualität, Tonalität und Vollständigkeit
erfordern LLM-as-Judge oder menschliche Bewertung, beides mit eigenen
Zuverlässigkeitsproblemen.

## CI/CD-Hinweis

Für eine CI/CD-Pipeline:
1. Baseline im Repository einchecken (`baseline/baseline.json`)
2. Bei jedem PR: `python main.py` ausführen
3. Nur regelbasierte Metriken als harte Gates (kein LLM-Judge-Score)
4. Report als CI-Artefakt speichern
