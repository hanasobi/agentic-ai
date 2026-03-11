"""
test_cases.py -- Erweitertes Testset fuer Block 4.2

Importiert die 10 Basisfaelle aus Phase 3 und ergaenzt sie um
10 schwerere Testfaelle (ungewoehliche Formulierungen, Edge Cases,
indirekte Symptombeschreibungen).

Gesamt: 20 Testfaelle (10x OOM, 10x Timeout)

Block: Phase 4, Block 4.2 -- Evaluation & Testing
"""

import importlib.util
from pathlib import Path

# Phase-3-Testfaelle direkt per Dateipfad laden (vermeidet Package-Namenskonflikt)
_PHASE3_TC = (
    Path(__file__).parent.parent.parent.parent
    / "phase-3-multi-agent/block-2-handoff-evaluation/evaluation/test_cases.py"
)
_spec = importlib.util.spec_from_file_location("phase3_test_cases", _PHASE3_TC)
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
BASE_TEST_CASES = _mod.TEST_CASES

# =============================================================================
# 10 neue Testfaelle (haerter / edge cases)
# =============================================================================

EXTENDED_TEST_CASES = [
    # =========================================================================
    # OOM -- schwerere Varianten (oom_06 bis oom_10)
    # =========================================================================
    {
        "id": "oom_06",
        "incident": (
            "Production alert: Java application 'order-service' meldet "
            "java.lang.OutOfMemoryError: Java heap space. Pod status: OOMKilled. "
            "Heap dump wurde automatisch erstellt. Letzte bekannte Action: "
            "Verarbeitung eines grossen Batch-Jobs."
        ),
        "log_path": "logs/oom.log",
        "expected_category": "oom",
        "expected_runbook_keyword": "Memory",
    },
    {
        "id": "oom_07",
        "incident": (
            "Kubernetes Node-Pressure-Alert: Knoten worker-03 hat kritischen "
            "Speicherdruck. Mehrere Pods werden wegen MemoryPressure evicted. "
            "Unter den betroffenen Pods: frontend, cache-worker, api-v2."
        ),
        "log_path": "logs/oom.log",
        "expected_category": "oom",
        "expected_runbook_keyword": "Memory",
    },
    {
        "id": "oom_08",
        "incident": (
            "Alert: Pod 'analytics-pipeline' in CrashLoopBackOff. "
            "Hauptcontainer laeuft stabil, aber istio-proxy Sidecar wird "
            "wiederholt mit exit code 137 beendet. "
            "Istio-Proxy Memory-Limit auf 64MB gesetzt."
        ),
        "log_path": "logs/oom.log",
        "expected_category": "oom",
        "expected_runbook_keyword": "Memory-Limit",
    },
    {
        "id": "oom_09",
        "incident": (
            "Monitoring-Alert: api-gateway zeigt stetigen Memory-Anstieg ueber "
            "6 Stunden. Aktuell bei 1.8GB (Limit: 2GB). Kein OOMKill bisher, "
            "aber Trend deutet auf Absturz in ~2h hin. "
            "Garbage Collection laeuft, hilft aber nicht."
        ),
        "log_path": "logs/oom.log",
        "expected_category": "oom",
        "expected_runbook_keyword": "Memory",
    },
    {
        "id": "oom_10",
        "incident": (
            "Deployment-Problem: Pod 'data-migrator' haengt in Init-Phase "
            "(0/1 Init-Container bereit). Init-Container 'db-schema-init' "
            "wurde mit exit code 137 beendet. "
            "Schema-Migration kann nicht abgeschlossen werden."
        ),
        "log_path": "logs/oom.log",
        "expected_category": "oom",
        "expected_runbook_keyword": "kubectl",
    },

    # =========================================================================
    # Timeout -- schwerere Varianten (timeout_06 bis timeout_10)
    # =========================================================================
    {
        "id": "timeout_06",
        "incident": (
            "Production-Incident: Alle API-Requests scheitern an Cache-Miss, "
            "da Redis-Verbindung nicht hergestellt werden kann. "
            "Connection timeout nach 5s. Session-Daten koennen nicht geladen "
            "werden. Redis Pod laeuft, aber Netzwerk-Policy koennte blockieren."
        ),
        "log_path": "logs/timeout.log",
        "expected_category": "timeout",
        "expected_runbook_keyword": "Connection",
    },
    {
        "id": "timeout_07",
        "incident": (
            "SRE-Alert: payment-service empfaengt massenhaft DEADLINE_EXCEEDED "
            "Fehler von fraud-detection-service (gRPC). Deadline auf 2 Sekunden "
            "konfiguriert. fraud-detection Pod ist aktiv, aber Response-Zeiten "
            "zwischen 3-8 Sekunden."
        ),
        "log_path": "logs/timeout.log",
        "expected_category": "timeout",
        "expected_runbook_keyword": "Timeout",
    },
    {
        "id": "timeout_08",
        "incident": (
            "Intermittierender Fehler: Pods koennen Service-Discovery nicht "
            "aufloesen. DNS-Anfragen an kube-dns laufen nach 5 Sekunden ins "
            "Timeout. Betrifft alle Pods auf worker-02. "
            "Andere Nodes sind nicht betroffen."
        ),
        "log_path": "logs/timeout.log",
        "expected_category": "timeout",
        "expected_runbook_keyword": "kubectl",
    },
    {
        "id": "timeout_09",
        "incident": (
            "Integration-Alert: Zahlungsanbieter-Integration antwortet nicht. "
            "HTTP-Client wartet auf Response (konfiguriertes Timeout: 10s, "
            "aktuell ueberschritten). Alle Checkout-Requests scheitern. "
            "Laut Status-Page des Anbieters: keine bekannten Probleme."
        ),
        "log_path": "logs/timeout.log",
        "expected_category": "timeout",
        "expected_runbook_keyword": "Timeout",
    },
    {
        "id": "timeout_10",
        "incident": (
            "CRITICAL: Datenbankverbindungspool erschoepft. Alle 50 Verbindungen "
            "im Pool sind belegt, neue Requests warten im Queue "
            "(aktuell 230 wartende Requests). "
            "Verbindungs-Checkout-Timeout nach 30 Sekunden. "
            "Slow Queries in DB identifiziert."
        ),
        "log_path": "logs/timeout.log",
        "expected_category": "timeout",
        "expected_runbook_keyword": "Connection",
    },
]

# Vollstaendiges Testset: 20 Faelle
ALL_TEST_CASES = BASE_TEST_CASES + EXTENDED_TEST_CASES
