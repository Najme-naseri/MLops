# Churn API — Operations Runbook

## 1. Service overview

The Churn API runs as a systemd service inside the `mlops-vm` practice VM.

| Component                  | Configuration            |
| -------------------------- | ------------------------ |
| VM container               | `mlops-vm`               |
| Linux service user         | `churn`                  |
| systemd service            | `churn-api`              |
| Application directory      | `/opt/churn-api`         |
| Python virtual environment | `/opt/churn-api/venv`    |
| API bind address           | `127.0.0.1:8000`         |
| Nginx listener             | Port `80`                |
| Host HTTP endpoint         | `http://localhost:8090`  |
| Readiness endpoint         | `/ready`                 |
| Health endpoint            | `/health`                |
| MLflow URI inside VM       | `http://mlflow:5000`     |
| MLflow UI from host        | `http://localhost:5050`  |
| Default model URI          | `models:/churn@champion` |

Traffic flows from the host through port `8090` to Nginx inside the VM. Nginx forwards requests to Uvicorn on `127.0.0.1:8000`.

The API port is not exposed directly to the host.

## 2. Deployment

Run deployment commands from the S10 project directory:

```bash
cd ~/work/churn-mlops
make deploy
```

This builds the application release and runs the Ansible deployment playbook.

To check Ansible connectivity:

```bash
cd ~/work/churn-mlops/deploy
uv run ansible all -m ping
```

To check playbook syntax:

```bash
uv run ansible-playbook deploy.yml --syntax-check
```

A successful deployment should finish with `failed=0`.

## 3. Service management

Connect to the practice VM:

```bash
cd ~/work/churn-mlops
make vm-ssh
```

Run the following commands inside the VM.

Check service status:

```bash
sudo systemctl status churn-api --no-pager
```

Check whether both services are active:

```bash
sudo systemctl is-active churn-api nginx
```

Restart the API:

```bash
sudo systemctl restart churn-api
```

Stop the API:

```bash
sudo systemctl stop churn-api
```

Start the API:

```bash
sudo systemctl start churn-api
```

Enable the API at boot:

```bash
sudo systemctl enable churn-api
```

The API service is configured with:

- `Restart=on-failure`
- `RestartSec=3`

Therefore, systemd attempts to restart the API after a failure, with a three-second delay.

A brief HTTP 502 response immediately after a restart can be normal while the application starts. Check readiness again after a few seconds.

## 4. Health checks

From the host machine:

```bash
curl -i http://localhost:8090/health
```

Check readiness:

```bash
curl -i http://localhost:8090/ready
```

A successful readiness response should contain:

```json
{
  "status": "ready",
  "model_version": "..."
}
```

Check that Nginx is serving the request:

```bash
curl -sI http://localhost:8090/health | grep -i server
```

The expected HTTP server is Nginx.

## 5. Logs and diagnostics

### systemd journal

Show recent service messages:

```bash
sudo journalctl -u churn-api --no-pager -n 50
```

Follow service messages live:

```bash
sudo journalctl -u churn-api -f
```

### Application log

The application log is:

```text
/var/log/churn-api/api.log
```

Read recent application messages:

```bash
sudo tail -n 50 /var/log/churn-api/api.log
```

Follow the application log:

```bash
sudo tail -f /var/log/churn-api/api.log
```

### Nginx logs

Nginx access log:

```text
/var/log/nginx/churn-api.access.log
```

Nginx error log:

```text
/var/log/nginx/churn-api.error.log
```

Inspect recent access entries:

```bash
sudo tail -n 50 /var/log/nginx/churn-api.access.log
```

Inspect recent Nginx errors:

```bash
sudo tail -n 50 /var/log/nginx/churn-api.error.log
```

### Configuration

The application environment file is:

```text
/etc/churn-api/churn-api.env
```

It contains the MLflow tracking URI and model URI. It is managed by Ansible; change the corresponding variables in `deploy/deploy.yml` rather than editing the generated file manually.

## 6. Automatic recovery

The systemd unit is configured to restart the API when it exits unsuccessfully.

To inspect the service process and restart count:

```bash
sudo systemctl show churn-api -p MainPID -p NRestarts
```

For a controlled recovery test inside the practice VM, the service process can be terminated:

```bash
sudo kill -9 "$(sudo systemctl show churn-api -p MainPID --value)"
```

Then inspect the service:

```bash
sudo systemctl status churn-api --no-pager
sudo systemctl show churn-api -p NRestarts
```

Systemd should attempt to restart the service automatically.

## 7. Log rotation

The API log is configured for daily rotation with seven retained copies.

The Ansible-managed configuration is:

```text
/etc/logrotate.d/churn-api
```

The policy uses:

- Daily rotation.
- Seven retained rotated copies.
- Compression.
- Delayed compression.
- `missingok` and `notifempty`.
- `copytruncate`.

To force a rotation during testing:

```bash
sudo logrotate -f /etc/logrotate.d/churn-api
```

Inspect the log directory:

```bash
sudo ls -lh /var/log/churn-api/
```

The most recent rotated file may be `api.log.1`. Because `delaycompress` is enabled, the most recent rotated copy is not compressed immediately.

## 8. Model rollback

The API uses the following default model URI:

```text
models:/churn@champion
```

The `champion` alias identifies the model version selected for serving by the API.

### 8.1 Find the currently serving model version

Run this command on the host:

```bash
curl -sS http://localhost:8090/ready
```

Example output:

```json
{"status":"ready","model_version":"4"}
```

Check the `model_version` field to identify the version currently serving requests.

### 8.2 Rollback to a previous model version

If the currently serving model has a problem, deploy a previously tested version.

For example, to roll back to version 3:

```bash
cd ~/work/churn-mlops
/usr/bin/time -p make rollback VERSION=3
```

Replace `3` with the version number of the known-good model.

The command runs the Ansible deployment playbook and overrides the model URI with:

```text
models:/churn/3
```

The deployment updates the API environment configuration and restarts the `churn-api` systemd service. Nginx does not need to restart for a model-only rollback.

In the tested rollback to model version 3, the deployment completed
in 13.60 seconds. Actual duration may vary depending on VM and
model-loading conditions.

### 8.3 Verify that rollback completed

Run this command on the host:

```bash
curl -i http://localhost:8090/ready
```

A successful rollback should return:

- HTTP status `200`
- JSON status `ready`
- `model_version` equal to the rollback target (for example, `3`)

If the response does not show the expected version, investigate the service logs before considering the rollback complete.

### 8.4 Troubleshooting a failed rollback

Possible causes include:

1. **Model version is missing or unavailable in MLflow.** Check that the requested version exists and that its artifacts can be accessed.
2. **SSH or Ansible deployment failed.** Check the deployment command output, SSH connectivity, and private-key permissions.
3. **The API failed to load the model or restart.** Check the service status and logs inside the VM.
4. **VM is stopped or SSH is unavailable.** If Ansible reports `Connection refused` on port `2223`, check whether the `mlops-vm` container is running on the host:

   ```bash
   docker ps -a
   ```

   If the VM is stopped, start it using the project's documented VM startup procedure, then verify SSH connectivity before retrying the rollback:

   ```bash
   make vm-ssh
   ```
Useful diagnostic commands (run inside the VM):

```bash
sudo systemctl status churn-api --no-pager
sudo journalctl -u churn-api -n 100 --no-pager
sudo tail -n 100 /var/log/churn-api/api.log
```

If the API returns HTTP 502, also inspect the Nginx error log:

```bash
sudo tail -n 100 /var/log/nginx/churn-api.error.log
```

Do not consider the rollback successful until `/ready` returns HTTP 200 and reports the intended model version.

### 8.5 Roll forward

After the issue with the newer model has been resolved and the intended model version has been validated, move the MLflow `champion` alias to that approved version.

Then run the normal deployment from the project root:

```bash
cd ~/work/churn-mlops
make deploy
```

The normal deployment uses the configured default URI:

```text
models:/churn@champion
```

Verify the result:

```bash
curl -i http://localhost:8090/ready
```

The response should return HTTP 200 and show the model version currently assigned to the `champion` alias.

The roll-forward scenario was successfully tested. After rolling
back to version 3, the normal deployment restored the model version
selected by the MLflow champion alias.

## 9. Troubleshooting checklist

If the API is unavailable:

1. Check both services:

   ```bash
   sudo systemctl status churn-api nginx --no-pager
   ```

2. Inspect API journal messages:

   ```bash
   sudo journalctl -u churn-api --no-pager -n 50
   ```

3. Inspect the application log:

   ```bash
   sudo tail -n 50 /var/log/churn-api/api.log
   ```

4. Inspect Nginx errors:

   ```bash
   sudo tail -n 50 /var/log/nginx/churn-api.error.log
   ```

5. Check readiness from the host:

   ```bash
   curl -i http://localhost:8090/ready
   ```

6. If necessary, restart the API:

   ```bash
   sudo systemctl restart churn-api
   ```

7. If the problem persists, run the Ansible deployment again from the project directory:

   ```bash
   cd ~/mlops-lab/s10
   make deploy
   ```

## 10. Ownership and escalation

This deployment is part of a training exercise. There is no dedicated production service owner or formal escalation contact assigned.

For the exercise, investigate failures using the service status, systemd journal, application log, Nginx logs, and Ansible deployment output.

Do not treat this training VM as a production environment.
