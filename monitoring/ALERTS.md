# Alert Documentation

## 1. What does the alert detect?

The `ChurnApiHighErrorRate` alert detects when the Churn API is running but returning too many HTTP 5xx server errors.

It calculates the ratio of 5xx requests to all HTTP requests, excluding `/metrics` requests.

The alert fires when the error ratio exceeds 5%.

## 2. Why this threshold and duration?

The 5% threshold allows occasional errors without immediately triggering an alert, while detecting sustained service problems.

The `for: 2m` setting ensures that the condition remains true before the alert fires, reducing false alarms caused by temporary errors.

- A threshold that is too low may cause unnecessary alerts.
- A threshold that is too high may hide serious problems.

## 3. Firing test evidence

The test was performed using `make api-break`, which configured an invalid model version.

- Alert name: `ChurnApiHighErrorRate`
- Severity: `warning`
- Observed state: **Firing**
- API break time: 15:48:04
- Pending started: 15:56:38
- Firing time: 15:58:38
- Time from API break to Firing: **634 seconds**

Prometheus API output:

```json
{
  "alertname": "ChurnApiHighErrorRate",
  "severity": "warning",
  "state": "firing",
  "value": "9.696264275351256e-01"
}
```

Note: `make api-fix` was executed shortly before the alert reached Firing. Because the error-rate expression uses a five-minute sliding window, previous failed requests continued to affect the calculated error ratio even after the API was fixed. As these requests aged out of the window, the error ratio dropped below the threshold and the alert returned to Inactive. The `ChurnApiDown` alert also returned to Inactive once the API became available again.

## 4. First on-call response at midnight

The first on-call person should:

1. **Check API health:** Inspect the `/health` and `/ready` endpoints to determine whether the service is running and whether the model is loaded.

   ```bash
   curl -i http://localhost:8003/health
   curl -i http://localhost:8003/ready
   ```

2. **Check model availability:** Run `make models` to inspect registered model versions and verify that the configured model exists.

   ```bash
   make models
   ```

3. **Inspect application logs:** Look for model loading failures, missing model versions, and HTTP 5xx responses.

   ```bash
   docker logs mlops-monitoring-churn-api-mon-1 --tail 100
   ```

   Follow the Session 10 `RUNBOOK.md` for recovery procedures.
