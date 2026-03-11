# Runbook: OOMKilled / Out of Memory

## Symptome
- Container wird mit exit code 137 beendet
- Kubernetes-Event: OOMKilled
- Logs zeigen steigende Memory-Nutzung vor dem Absturz
- Pod-Restart-Counter steigt

## Ursachen (haeufigste)
1. Memory-Limit zu niedrig konfiguriert
2. Memory-Leak im Anwendungscode
3. Unerwarteter Traffic-Spike
4. Grosse In-Memory-Datenstrukturen (Caches, Batches)

## Sofortmassnahmen (< 15 Minuten)

### Schritt 1: Limits erhoehen (temporaer)
```bash
kubectl set resources deployment api-server \
  --limits=memory=4Gi --requests=memory=2Gi
```

### Schritt 2: Aktuelle Pods pruefen
```bash
kubectl get pods -l app=api-server
kubectl describe pod <pod-name> | grep -A5 OOMKilled
```

### Schritt 3: Memory-Metriken pruefen
```bash
kubectl top pods -l app=api-server
```

## Mittelfristige Massnahmen (< 24 Stunden)
- Memory-Profiling mit py-spy oder memory_profiler
- Batch-Groessen reduzieren (aktuell 512, Empfehlung: 64-128)
- Connection-Pool-Groesse pruefen (aktuell pool_size=10)
- HPA (Horizontal Pod Autoscaler) einrichten

## Eskalation
- Nach 3 OOMKills innerhalb von 1 Stunde: SRE on-call benachrichtigen
- Memory-Leak-Verdacht: Dev-Team einbeziehen
