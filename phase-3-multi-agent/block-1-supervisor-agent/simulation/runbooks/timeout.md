# Runbook: Connection Timeout / Service Unavailable

## Symptome
- HTTP 503 oder 504 Fehler
- Logs: "connection timed out", "upstream unavailable"
- Erhoehte Latenz in Metriken
- Circuit Breaker oeffnet sich

## Ursachen (haeufigste)
1. Downstream-Service nicht erreichbar
2. Datenbank-Verbindungspool erschoepft
3. Netzwerk-Problem (DNS, Routing)
4. Ressourcen-Engpass (CPU throttling)

## Sofortmassnahmen (< 15 Minuten)

### Schritt 1: Service-Status pruefen
```bash
kubectl get pods --all-namespaces | grep -v Running
kubectl get services
```

### Schritt 2: Connectivity testen
```bash
kubectl exec -it <pod> -- curl -v http://downstream-service:8080/health
kubectl exec -it <pod> -- nslookup downstream-service
```

### Schritt 3: Logs der betroffenen Services
```bash
kubectl logs -l app=api-server --since=10m | grep -i timeout
kubectl logs -l app=database --since=10m | grep -i error
```

## Mittelfristige Massnahmen
- Timeout-Werte reviewen und anpassen
- Retry-Logik mit exponential backoff implementieren
- Connection-Pool-Groesse erhoehen
- Circuit Breaker konfigurieren

## Eskalation
- Netzwerk-Problem: Platform-Team
- Datenbank-Problem: DBA on-call
