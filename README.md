<p align="center">
  <a href="https://nebari.dev">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/nebari-dev/nebari-design/main/logo-mark/horizontal/standard/Nebari-Logo-Horizontal-Lockup-White-text.png">
      <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/nebari-dev/nebari-design/main/logo-mark/horizontal/standard/Nebari-Logo-Horizontal-Lockup.png">
      <img alt="Nebari" src="https://raw.githubusercontent.com/nebari-dev/nebari-design/main/logo-mark/horizontal/standard/Nebari-Logo-Horizontal-Lockup.png" width="300">
    </picture>
  </a>
</p>

<h1 align="center">Dask Gateway Pack</h1>

<p align="center">
  <strong>On-demand, per-user Dask clusters for JupyterLab users on Nebari.</strong><br />
  A <a href="https://github.com/nebari-dev/software-pack-template">Nebari software pack</a> that wraps the upstream
  <a href="https://gateway.dask.org">dask-gateway</a> Helm chart (2026.3.0) and adds the Nebari integration:
  routing, TLS, single sign-on and a landing-page card.
</p>

<p align="center">
  <a href="https://github.com/nebari-dev/dask-gateway-pack/actions/workflows/test.yaml"><img src="https://github.com/nebari-dev/dask-gateway-pack/actions/workflows/test.yaml/badge.svg" alt="Test"></a>
  <a href="https://github.com/nebari-dev/dask-gateway-pack/actions/workflows/test-integration.yaml"><img src="https://github.com/nebari-dev/dask-gateway-pack/actions/workflows/test-integration.yaml/badge.svg" alt="Integration Test"></a>
  <a href="https://github.com/nebari-dev/dask-gateway-pack/actions/workflows/lint.yaml"><img src="https://github.com/nebari-dev/dask-gateway-pack/actions/workflows/lint.yaml/badge.svg" alt="Lint"></a>
  <a href="https://github.com/nebari-dev/dask-gateway-pack/actions/workflows/build-images.yaml"><img src="https://github.com/nebari-dev/dask-gateway-pack/actions/workflows/build-images.yaml/badge.svg" alt="Build Images"></a>
  <a href="https://github.com/nebari-dev/dask-gateway-pack/blob/main/LICENSE"><img src="https://img.shields.io/badge/License-Apache_2.0-blue.svg" alt="License"></a>
  <a href="https://github.com/nebari-dev/dask-gateway-pack/releases/latest"><img src="https://img.shields.io/github/v/release/nebari-dev/dask-gateway-pack?logo=github&label=release" alt="Latest Release"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick Start</a> &middot;
  <a href="#configuration">Configuration</a> &middot;
  <a href="#architecture">Architecture</a> &middot;
  <a href="#known-limitations">Known Limitations</a> &middot;
  <a href="#local-development">Development</a> &middot;
  <a href="examples/">Examples</a> &middot;
  <a href="https://packs.nebari.dev/dask-gateway-pack/">Documentation</a>
</p>

> **Status**: experimental. The first release is [v0.1.0](https://github.com/nebari-dev/dask-gateway-pack/releases/tag/v0.1.0); chart values may still change between releases.

## Features

- Multi-tenant Dask clusters: each user creates, scales and sees only their
  own.
- No extra login from the
  [data-science-pack](https://github.com/nebari-dev/nebari-data-science-pack):
  notebooks authenticate with the JupyterHub token they already have.
- Routing, TLS and a landing-page card through the `NebariApp` CRD.
- Scheduler traffic and dashboards stay inside the cluster by default, with
  an opt-in LoadBalancer for off-cluster clients.
- Runs without Nebari too, with a shared-password authenticator.

## Quick Start

### On Nebari

Deploy an ArgoCD `Application` in the `nebari-apps` project. Start from
[`examples/argocd-application.yaml`](examples/argocd-application.yaml), which
installs the released chart (`0.1.0`); the only required values are:

```yaml
nebariapp:
  enabled: true
  hostname: dask-gateway.<your-domain>
```

The target namespace must carry the label `nebari.dev/managed=true`. The
default authentication expects a JupyterHub in the same namespace that
registers a hub service named `dask-gateway`; for a hub in another namespace
see
[Deploying alongside the data-science-pack](https://packs.nebari.dev/dask-gateway-pack/deploying-alongside-data-science-pack/).

### Standalone, from the Helm repository

Requires Kubernetes 1.30 or newer and a role that can create ClusterRoles
and CRDs. The chart is published to the central Nebari Helm repository:

```bash
helm repo add nebari https://raw.githubusercontent.com/nebari-dev/helm-repository/gh-pages/
helm repo update
helm install dask-gateway nebari/dask-gateway-pack --version 0.1.0 \
  -n dask-gateway --create-namespace \
  --set dask-gateway.gateway.auth.type=simple \
  --set dask-gateway.gateway.auth.simple.password=<password>
```

It is also available as an OCI artifact on quay.io, with no `helm repo add`:

```bash
helm install dask-gateway oci://quay.io/nebari/charts/dask-gateway-pack --version 0.1.0 \
  -n dask-gateway --create-namespace \
  --set dask-gateway.gateway.auth.type=simple \
  --set dask-gateway.gateway.auth.simple.password=<password>
```

Simple authentication is a single shared password, meant for evaluation.
[`examples/standalone-values.yaml`](examples/standalone-values.yaml) holds
the same settings as a values file.

### From source

```bash
git clone https://github.com/nebari-dev/dask-gateway-pack.git
cd dask-gateway-pack
helm repo add dask https://helm.dask.org
helm dependency build chart
helm install dask-gateway chart -n dask-gateway --create-namespace \
  -f examples/standalone-values.yaml \
  --set dask-gateway.gateway.auth.simple.password=<password>
```

### Create a cluster

From a notebook in the data-science-pack, once its pods carry the
`DASK_GATEWAY__*` settings, the address and the credentials come from the
environment:

```python
from dask_gateway import Gateway

gateway = Gateway()
cluster = gateway.new_cluster()
cluster.scale(2)
client = cluster.get_client()
```

For a standalone install, port-forward the gateway and pass the address and
password explicitly; the
[Quickstart](https://packs.nebari.dev/dask-gateway-pack/quick-start/) has
the commands.

## Configuration

The values most installs touch. Everything under `dask-gateway:` passes
through to the upstream chart.

| Value | Default | Purpose |
|---|---|---|
| `nebariapp.enabled` | `false` | Create the `NebariApp` (routing, TLS, OIDC). |
| `nebariapp.hostname` | none | Public hostname. Required when the NebariApp is enabled. |
| `nebariapp.landingPage.enabled` | `false` | Show a card on the Nebari landing page. |
| `dask-gateway.gateway.auth.type` | `jupyterhub` | `jupyterhub`, or `simple` for a shared password. |
| `dask-gateway.gateway.backend.image` | `ghcr.io/dask/dask-gateway:2026.3.0` | Scheduler and worker image. |
| `dask-gateway.gateway.extraConfig` | `{}` | Python appended to the gateway config: profiles, idle timeouts, cluster options. |
| `schedulerProxy.external.enabled` | `false` | Scheduler-only LoadBalancer for off-cluster clients. |

Full reference:
[Configuration](https://packs.nebari.dev/dask-gateway-pack/configuration/).

## Architecture

Only the gateway REST API is exposed through the shared Envoy Gateway: `/api`
is public at the gateway and authenticated by dask-gateway itself, and `/`
is behind OIDC. The upstream chart's Traefik stays in-cluster as the
scheduler and dashboard proxy, which JupyterLab pods reach directly.

```mermaid
flowchart LR
    subgraph external [External]
        browser[Browser / external client]
    end
    subgraph cluster [Kubernetes cluster]
        envoy[Shared Envoy Gateway<br/>operator-managed]
        api[Gateway REST api<br/>Service :8000]
        traefik[Traefik proxy<br/>ClusterIP, in-cluster only]
        sched[Scheduler pod<br/>:8786 TLS, :8787 dashboard]
        lab[JupyterLab pod<br/>dask_gateway client + dask-labextension]
    end
    browser -- "/api public, token auth<br/>/ OIDC" --> envoy
    envoy -- "HTTPRoute (NebariApp)" --> api
    lab -- "REST api" --> traefik
    lab -- "scheduler TLS+SNI :8786" --> traefik
    lab -- "dashboards" --> traefik
    traefik --> sched
    browser -. "opt-in LoadBalancer :8786" .-> traefik
```

More in
[Architecture](https://packs.nebari.dev/dask-gateway-pack/architecture/).

## Known Limitations

- **Dashboards are not shareable by URL.** They render inside each user's
  JupyterLab through dask-labextension.
- **Off-cluster clients are opt-in and interim.** `schedulerProxy.external`
  adds a LoadBalancer until the operator can route TLS passthrough
  ([nebari-operator#169](https://github.com/nebari-dev/nebari-operator/issues/169)).
- **A JupyterHub in another namespace needs manual wiring** of the hub
  address, the service token and the network path.
- **Client environments must match the cluster image** in `dask`,
  `distributed` and Python version, or tasks fail in ways that look like
  worker crashes.
- **The pack's own cluster image is not the default.** The image built from
  `images/cluster` drops the scheduler connection when a task is submitted
  as the first worker joins, so the chart uses the upstream image for now.
- **An unknown JupyterHub token returns `500`, not `401`.**

See [Roadmap & Limitations](https://packs.nebari.dev/dask-gateway-pack/roadmap/)
and [Troubleshooting](https://packs.nebari.dev/dask-gateway-pack/troubleshooting/).

## Local Development

```bash
helm repo add dask https://helm.dask.org
helm dependency build chart        # vendors the pinned dask-gateway subchart
helm lint chart
uv run pytest                      # chart render tests, no cluster needed
```

End-to-end runs on kind, including the JupyterHub token path, and rebuilding
the cluster image are covered in
[Local Development](https://packs.nebari.dev/dask-gateway-pack/local-development/).

## CI/CD

| Workflow | Trigger | Description |
|---|---|---|
| `lint.yaml` | push/PR | Helm lint, template and schema validation, example values, pack metadata. |
| `test.yaml` | push/PR | Chart render tests, then a cluster with real compute on kind, with simple and with JupyterHub authentication. |
| `test-integration.yaml` | push/PR | Install on a full Nebari platform: routing, OIDC redirect, cluster creation. |
| `build-images.yaml` | changes under `images/`, releases | Build, sign and push the pack's cluster image. |
| `docs.yml` | changes under `docs/` | Build the docs site and deploy it. |
| `release.yaml` | published Release | Package the chart and sync it to the Nebari Helm repository. |

## Releasing

Publish a GitHub Release tagged `vX.Y.Z`. The release workflow stamps that
version into the chart, attaches the packaged chart to the Release and syncs
it to the Nebari Helm repository. Nothing is released on a push. Details in
[CI/CD and Releasing](https://packs.nebari.dev/dask-gateway-pack/cicd-and-releasing/).

## Documentation

The docs site lives in [`docs/`](docs/) (Astro + Starlight with the shared
`@nebari/starlight` theme) and deploys to
[packs.nebari.dev/dask-gateway-pack](https://packs.nebari.dev/dask-gateway-pack/).

- [Quickstart](https://packs.nebari.dev/dask-gateway-pack/quick-start/) and
  [Installation](https://packs.nebari.dev/dask-gateway-pack/installation/)
- [Using from the Data Science Pack](https://packs.nebari.dev/dask-gateway-pack/consuming-from-data-science-pack/)
  and
  [Deploying alongside it](https://packs.nebari.dev/dask-gateway-pack/deploying-alongside-data-science-pack/)
- [Configuration](https://packs.nebari.dev/dask-gateway-pack/configuration/),
  [Architecture](https://packs.nebari.dev/dask-gateway-pack/architecture/)
  and the
  [NebariApp CRD](https://packs.nebari.dev/dask-gateway-pack/nebariapp-crd-reference/)
- [Troubleshooting](https://packs.nebari.dev/dask-gateway-pack/troubleshooting/)

```bash
cd docs
npm ci
npm run dev     # dev server at http://localhost:4321
```

## License

Apache License 2.0 - see [LICENSE](LICENSE) for details.
