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

The default model URI is:

```text
models:/churn@champion
```

The `champion` alias identifies the model version used by the API.

### Rollback using the MLflow UI

1. Open the MLflow UI from the host:

   ```text
   http://localhost:5050
   ```

2. Open the registered model named `churn`.

3. Assign the `champion` alias to the previously working model version.

4. Restart the API inside the VM so it can load the model selected by the configured alias:

   ```bash
   sudo systemctl restart churn-api
   ```

5. Verify readiness from the host:

   ```bash
   curl -i http://localhost:8090/ready
   ```

### Rollback using an explicit model version

The deployment playbook also documents an explicit model-version override. For example, to deploy version 1:

```bash
cd ~/mlops-lab/s10/deploy
uv run ansible-playbook deploy.yml -e model_uri=models:/churn/1
```

After deployment, verify the API:

```bash
curl -i http://localhost:8090/ready
```

Use a model version that is known to be available and working in MLflow.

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
