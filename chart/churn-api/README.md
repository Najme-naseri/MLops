# Churn API Helm Chart

This Helm chart deploys the Churn API application to a Kubernetes cluster.

It creates and manages the Kubernetes resources required by the application, including:

- A Deployment for running the API pods.
- A Service for exposing the API inside the cluster.
- An Ingress for HTTP access through Traefik.
- A ConfigMap for application configuration.

## Prerequisites

Before installing the chart, make sure you have:

- Kubernetes cluster access.
- Helm 3 installed.
- `kubectl` installed and configured.
- The `kind-mlops` Kubernetes context available when using the provided Makefile commands.
- The Churn API container image available at the configured image repository.
- The required MLflow service reachable from the Kubernetes cluster.

The Makefile uses these defaults:

| Setting | Default |
|---|---|
| Kubernetes context | `kind-mlops` |
| Release name | `churn-api` |
| Namespace | `churn` |
| Chart directory | `chart/churn-api` |
| Stage | `dev` |

## Configuration values

The following table documents all configurable values in `values.yaml`.

| Value | Default | Meaning | Example |
|---|---|---|---|
| `replicaCount` | `2` | Number of API pod replicas. | `replicaCount: 3` |
| `image.repository` | `localhost:5001/churn-api` | Container image repository. | `repository: my-registry/churn-api` |
| `image.tag` | `""` | Image tag. An empty value uses the chart's `appVersion`. | `tag: "0.7.0"` |
| `image.pullPolicy` | `IfNotPresent` | Kubernetes image pull policy. | `pullPolicy: Always` |
| `config.mlflowTrackingUri` | `http://mlflow:5000` | MLflow tracking server URL used by the API. | `mlflowTrackingUri: http://mlflow:5000` |
| `config.modelUri` | `models:/churn@champion` | MLflow model URI to load. | `modelUri: models:/churn/2` |
| `config.predictThreshold` | `"0.5"` | Prediction threshold used by the API. | `predictThreshold: "0.6"` |
| `service.port` | `80` | Kubernetes Service port. | `port: 8080` |
| `ingress.enabled` | `true` | Enables or disables Ingress creation. | `enabled: false` |
| `ingress.className` | `traefik` | Ingress controller class. | `className: traefik` |
| `ingress.host` | `churn.localhost`, `prod.churn.localhost`, `api.prod.churn.localhost` | List of hostnames routed to the API. | `host: [churn.example.com]` |
| `ingress.path` | `/` | HTTP path used by the Ingress rule. | `path: /api` |
| `resources.requests.cpu` | `100m` | Minimum CPU requested by each API container. | `cpu: 200m` |
| `resources.requests.memory` | `256Mi` | Minimum memory requested by each API container. | `memory: 512Mi` |
| `resources.limits.cpu` | `500m` | Maximum CPU allowed for each API container. | `cpu: 1` |
| `resources.limits.memory` | `512Mi` | Maximum memory allowed for each API container. | `memory: 1Gi` |
| `readinessProbe.periodSeconds` | `5` | Number of seconds between consecutive readiness checks. | `periodSeconds: 10` |

### Environment-specific configuration

The chart provides two environment-specific values files:

- `values-dev.yaml`: development configuration.
- `values-prod.yaml`: production configuration.

The development configuration uses:

| Setting | Value |
|---|---|
| Replicas | `1` |
| Model URI | `models:/churn@champion` |
| Ingress host | `churn.localhost` |
| Readiness probe interval | `3` seconds |
| CPU request | `50m` |
| Memory request | `192Mi` |

The production configuration uses:

| Setting | Value |
|---|---|
| Replicas | `3` |
| Model URI | `models:/churn/2` |
| Ingress host | `prod.churn.localhost` |
| Readiness probe interval | `10` seconds |

Values in an environment-specific file override the corresponding defaults in `values.yaml`.

## Installing the chart

The following commands use the project's Makefile. They install or upgrade the `churn-api` release in the `churn` namespace.

### Install or upgrade development

```bash
make helm-deploy STAGE=dev
```

This command uses `values-dev.yaml`.

### Install or upgrade production

```bash
make helm-deploy STAGE=prod
```

This command uses `values-prod.yaml`.

Both commands use Helm's `upgrade --install` operation, create the namespace if necessary, and wait for the deployment to become ready.

## Useful commands

### Validate the chart

```bash
make helm-lint
make helm-lint STAGE=prod
```

### Render Kubernetes manifests without deploying

```bash
make helm-template STAGE=dev
make helm-template STAGE=prod
```

### Check release status

```bash
make helm-status
```

### Inspect release history

```bash
helm --kube-context kind-mlops history churn-api -n churn
```

### Inspect configured release values

```bash
helm --kube-context kind-mlops get values churn-api -n churn
```

### Override a value during deployment

For example, to set the development readiness probe interval to 7 seconds:

```bash
make helm-deploy STAGE=dev HELM_ARGS="--set readinessProbe.periodSeconds=7"
```

### Roll back to a previous revision

First inspect the release history:

```bash
helm --kube-context kind-mlops history churn-api -n churn
```

Then select the revision to restore:

```bash
make helm-rollback REV=REVISION_NUMBER
```

Replace `REVISION_NUMBER` with the actual revision number from the history output.

## How to make a safe change

Follow this order when modifying chart values or templates.

### 1. Run Helm lint

```bash
make helm-lint
```

For production:

```bash
make helm-lint STAGE=prod
```

Lint checks the chart structure and catches common configuration and template errors before deployment.

### 2. Render the templates

```bash
make helm-template STAGE=dev
```

For production:

```bash
make helm-template STAGE=prod
```

Review the generated Kubernetes manifests to verify that the values and templates produce the expected resources.

You can also save and compare rendered output:

```bash
make helm-template STAGE=dev > /tmp/churn-dev.yaml
make helm-template STAGE=prod > /tmp/churn-prod.yaml
```

### 3. Deploy and wait for readiness

After lint and template checks pass, deploy the selected environment:

```bash
make helm-deploy STAGE=dev
```

Or:

```bash
make helm-deploy STAGE=prod
```

The Makefile runs Helm with `--wait --timeout 120s`. This makes Helm wait for the Kubernetes resources to become ready before reporting a successful deployment.

### 4. Verify the deployment

Check the release and Kubernetes resources:

```bash
make helm-status
```

For example, inspect the readiness probe interval directly from the Deployment:

```bash
kubectl --context kind-mlops -n churn get deployment churn-api \
  -o jsonpath='{.spec.template.spec.containers[?(@.name=="api")].readinessProbe.periodSeconds}{"\n"}'
```

Only consider the change complete after verifying that the deployed resources match the intended configuration.

### Safe change workflow summary

1. **Lint:** Check the chart for errors.
2. **Template:** Inspect the generated Kubernetes manifests without changing the cluster.
3. **Upgrade with `--wait`:** Apply the change and wait for Kubernetes readiness.
4. **Verify:** Inspect the actual resources in the cluster.

This workflow helps catch problems before deployment and confirms that the intended configuration has actually been applied.
