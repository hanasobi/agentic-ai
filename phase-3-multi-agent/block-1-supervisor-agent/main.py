"""
main.py -- Entry point for the Supervisor system

Starts the incident response workflow with a simulated incident.

Usage:
    python main.py

Block: Phase 3, Block 3.1 -- Supervisor Agent
"""

import logging
from dotenv import load_dotenv

from agents.supervisor import create_supervisor_graph

load_dotenv()

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def main():
    graph = create_supervisor_graph()

    # Simulated incident payload (equivalent to a PagerDuty/OpsGenie webhook)
    incident = {
        "incident": (
            "ALERT: api-server Pod crasht wiederholt in Namespace production. "
            "Kubernetes meldet OOMKilled. Pod wurde in den letzten 30 Minuten "
            "5x neu gestartet. Service ist degraded."
        ),
        "log_path": "logs/app.log",
        "log_analysis": "",
        "error_category": "",
        "runbook": "",
        "report": "",
        "next": "",
        "feedback": "",
    }

    logger.info("Starte Incident-Response fuer: %s", incident["incident"][:80])

    result = graph.invoke(incident)

    print("\n" + "=" * 70)
    print("INCIDENT REPORT")
    print("=" * 70)

    if result.get("feedback"):
        print(f"FEHLER: {result['feedback']}")
    else:
        print(result.get("report", "Kein Report erstellt."))

    print("=" * 70)


if __name__ == "__main__":
    main()
