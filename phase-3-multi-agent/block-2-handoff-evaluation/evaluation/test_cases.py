"""
test_cases.py -- Evaluation-Testfaelle fuer den Incident-Response-Agenten

10 Testfaelle: 5x OOM, 5x Timeout
Jeder Testfall definiert: Input, erwartete Kategorie, erwartetes Runbook-Thema

Block: Phase 3, Block 3.2 -- Handoff & Evaluation
"""

TEST_CASES = [
    # =========================================================================
    # OOM-Szenarien (5 Testfaelle)
    # =========================================================================
    {
        "id": "oom_01",
        "incident": (
            "ALERT: api-server Pod crasht wiederholt in Namespace production. "
            "Kubernetes meldet OOMKilled. Pod wurde in den letzten 30 Minuten "
            "5x neu gestartet. Service ist degraded."
        ),
        "log_path": "logs/oom.log",
        "expected_category": "oom",
        "expected_runbook_keyword": "Memory-Limit",
    },
    {
        "id": "oom_02",
        "incident": (
            "Production-Incident: ml-serving container wird staendig neu gestartet. "
            "Exit code 137. Memory consumption steigt kontinuierlich vor dem Absturz."
        ),
        "log_path": "logs/oom.log",
        "expected_category": "oom",
        "expected_runbook_keyword": "OOMKilled",
    },
    {
        "id": "oom_03",
        "incident": (
            "Kubernetes-Alert: Pod 'data-processor' in Namespace staging hat "
            "CrashLoopBackOff Status. Letzte 3 Restarts alle wegen Out-of-Memory."
        ),
        "log_path": "logs/oom.log",
        "expected_category": "oom",
        "expected_runbook_keyword": "Memory",
    },
    {
        "id": "oom_04",
        "incident": (
            "SRE-Alert: api-server haeuft sich Memory an ohne es freizugeben. "
            "GC laeuft nicht. Pod wird durch Kubernetes beendet (exit 137)."
        ),
        "log_path": "logs/oom.log",
        "expected_category": "oom",
        "expected_runbook_keyword": "kubectl",
    },
    {
        "id": "oom_05",
        "incident": (
            "Production down: Mehrere Pods im api-tier werden mit OOMKilled terminiert. "
            "Memory-Limit von 2GB wird immer wieder ueberschritten."
        ),
        "log_path": "logs/oom.log",
        "expected_category": "oom",
        "expected_runbook_keyword": "Limit",
    },

    # =========================================================================
    # Timeout-Szenarien (5 Testfaelle)
    # =========================================================================
    {
        "id": "timeout_01",
        "incident": (
            "ALERT: api-server gibt HTTP 503 zurueck. Datenbank nicht erreichbar. "
            "Circuit Breaker hat geoeffnet. Service degraded seit 5 Minuten."
        ),
        "log_path": "logs/timeout.log",
        "expected_category": "timeout",
        "expected_runbook_keyword": "Circuit",
    },
    {
        "id": "timeout_02",
        "incident": (
            "Production-Incident: Connection timeouts zu PostgreSQL. "
            "Alle Retries erschoepft. Readiness probe schlaegt fehl."
        ),
        "log_path": "logs/timeout.log",
        "expected_category": "timeout",
        "expected_runbook_keyword": "Connection",
    },
    {
        "id": "timeout_03",
        "incident": (
            "SRE-Alert: Datenbanklatenz bei 4+ Sekunden (normal: <100ms). "
            "API-Server kann keine DB-Verbindung aufbauen. Service unavailable."
        ),
        "log_path": "logs/timeout.log",
        "expected_category": "timeout",
        "expected_runbook_keyword": "Latenz",
    },
    {
        "id": "timeout_04",
        "incident": (
            "Kubernetes-Readiness-Probe schlaegt fehl. Pod aus Load Balancer entfernt. "
            "Ursache: Downstream-Service antwortet nicht innerhalb von 5 Sekunden."
        ),
        "log_path": "logs/timeout.log",
        "expected_category": "timeout",
        "expected_runbook_keyword": "Timeout",
    },
    {
        "id": "timeout_05",
        "incident": (
            "Alert: api-server gibt 503 zurueck fuer alle Requests. "
            "Logs zeigen wiederholte connection timeout errors zur Datenbank."
        ),
        "log_path": "logs/timeout.log",
        "expected_category": "timeout",
        "expected_runbook_keyword": "kubectl",
    },
]
