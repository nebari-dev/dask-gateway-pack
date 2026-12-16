# dask-gateway-pack

A Nebari software pack that wraps the upstream
[dask-gateway Helm chart](https://helm.dask.org) (pinned to **2026.3.0**) and
ships a `NebariApp` CR so the nebari-operator wires routing, TLS, Keycloak
OIDC, and a landing-page card. Built for **data-science-pack**
(JupyterHub/JupyterLab) users: notebooks create multi-tenant Dask clusters
with the `dask_gateway` client and the JupyterHub API token they already have.

**Maturity: experimental.** Not yet released; see
[`pack-metadata.yaml`](pack-metadata.yaml) for the declared level.

**Full documentation: <https://packs.nebari.dev/dask-gateway-pack/>**
(source under [`docs/`](docs/))

## Who it is for

Platform teams running Nebari who want their JupyterLab users to scale work
out to Dask clusters, with each user limited to their own clusters and no
extra login.

## Architecture in one paragraph

Only the gateway **REST API** is exposed through the shared Envoy Gateway
(via the NebariApp; `/api` public + token-authenticated by dask-gateway
itself, `/` OIDC). The upstream chart's Traefik stays deployed but strictly
**in-cluster** (ClusterIP): it is the scheduler TLS/SNI-passthrough proxy
(dedicated `:8786` entrypoint) and dashboard proxy that the upstream
kube-controller is hard-wired to. JupyterLab pods reach it directly, and
dashboards render inside JupyterLab through dask-labextension's
jupyter-server-proxy handler. No forked images, no shared-Gateway mutation.
Off-cluster dask clients are an opt-in interim LoadBalancer
(`schedulerProxy.external`, scheduler TCP only, mTLS end-to-end) until
[nebari-operator#169](https://github.com/nebari-dev/nebari-operator/issues/169)
lands.

```mermaid
flowchart LR
    subgraph external [External]
        browser[Browser / external client]
    end
    subgraph cluster [Kubernetes cluster]
        envoy[Shared Envoy Gateway<br/>operator-managed]
        api[api-fullname Service :8000<br/>gateway REST api]
        traefik[traefik-fullname Service<br/>ClusterIP, in-cluster only]
        sched[Scheduler pod<br/>:8786 TLS, :8787 dashboard]
        lab[JupyterLab singleuser pod<br/>dask_gateway client + dask-labextension]
    end
    browser -- "https://hostname/api (public, token-auth)<br/>https://hostname/ (OIDC)" --> envoy
    envoy -- "HTTPRoute (NebariApp)" --> api
    lab -- "REST api :80" --> traefik
    lab -- "gateway:// TLS+SNI daskgateway-ns.name :8786" --> traefik
    lab -- "dashboard proxy (jupyter-server-proxy)" --> traefik
    traefik -- "SNI passthrough :8786<br/>path /clusters/ns.name/ :8787" --> sched
    browser -. "opt-in: tls://lb:8786 (schedulerProxy.external)" .-> traefik
```

## Prerequisites

- Kubernetes 1.30 or newer (required by the upstream chart).
- For the Nebari integration: a NIC cluster with the nebari-operator, and the
  target namespace labeled `nebari.dev/managed=true`.
- For the default authentication: a JupyterHub (the data-science-pack) that
  registers a hub service named `dask-gateway`. Without one, use
  `dask-gateway.gateway.auth.type=simple`.
- A role that can create ClusterRoles and CRDs, which the upstream chart
  ships.

## Install

On Nebari, deploy an ArgoCD `Application` (`project: nebari-apps`) pointing
at `chart/` with:

```yaml
nebariapp:
  enabled: true
  hostname: dask-gateway.<your-domain>
```

The target namespace must be labeled `nebari.dev/managed=true`. Standalone
(no Nebari): `helm install dask-gateway chart` with
`dask-gateway.gateway.auth.type=simple`. Full walkthrough:
[Quick Start](https://packs.nebari.dev/dask-gateway-pack/quick-start/).

Ready-to-edit starting points are in [`examples/`](examples/):
[`argocd-application.yaml`](examples/argocd-application.yaml),
[`nebari-values.yaml`](examples/nebari-values.yaml) and
[`standalone-values.yaml`](examples/standalone-values.yaml).

## Known limitations

- **Dashboards are not shareable by URL.** They render inside each user's
  JupyterLab through dask-labextension, or in-cluster.
- **Off-cluster clients are opt-in and interim.** `schedulerProxy.external`
  adds a scheduler-only LoadBalancer until the operator can route TLS
  passthrough
  ([nebari-operator#169](https://github.com/nebari-dev/nebari-operator/issues/169)).
- **Separate namespaces need manual wiring.** With the data-science-pack in
  another namespace, the hub address, the service token and the network path
  are all set by hand.
- **Client environments must match the cluster image.** A notebook kernel
  with a different `dask`, `distributed` or Python version than the cluster
  image (upstream `ghcr.io/dask/dask-gateway:2026.3.0` by default) fails in
  ways that look like worker crashes.
- **The pack's own cluster image is not the default.** The image built from
  `images/cluster` drops the scheduler connection when a task is submitted
  as the first worker joins, so the chart uses the upstream image for now.
- **An unknown JupyterHub token returns `500`, not `401`.** The request is
  refused, but the status code is misleading.

Details and the plan for each are in
[Roadmap & Limitations](https://packs.nebari.dev/dask-gateway-pack/roadmap/);
symptoms and fixes are in
[Troubleshooting](https://packs.nebari.dev/dask-gateway-pack/troubleshooting/).

## Documentation

- [Introduction](https://packs.nebari.dev/dask-gateway-pack/) — what the pack is and when to use it
- [Quick Start](https://packs.nebari.dev/dask-gateway-pack/quick-start/) — ArgoCD and standalone installs
- [Installation](https://packs.nebari.dev/dask-gateway-pack/installation/) — prerequisites, sizing, NebariApp integration, authentication
- [Local Development](https://packs.nebari.dev/dask-gateway-pack/local-development/) — render tests and end-to-end runs on kind
- [Troubleshooting](https://packs.nebari.dev/dask-gateway-pack/troubleshooting/) — failure modes with symptoms and fixes
- [Architecture](https://packs.nebari.dev/dask-gateway-pack/architecture/) — exposure map, auth model, no-fork rationale
- [Using from the Data Science Pack](https://packs.nebari.dev/dask-gateway-pack/consuming-from-data-science-pack/) — the notebook side: dask-labextension, dashboards, pixi version matching
- [Deploying alongside the data-science-pack](https://packs.nebari.dev/dask-gateway-pack/deploying-alongside-data-science-pack/) — cross-namespace Helm wiring, shared service token, NetworkPolicy + route-timeout stopgaps
- [Configuration](https://packs.nebari.dev/dask-gateway-pack/configuration/) — the chart values surface
- [NebariApp CRD](https://packs.nebari.dev/dask-gateway-pack/nebariapp-crd-reference/) — the CRD fields this pack uses
- [CI/CD and Releasing](https://packs.nebari.dev/dask-gateway-pack/cicd-and-releasing/) — what each workflow proves and how to cut a release
- [Roadmap & Limitations](https://packs.nebari.dev/dask-gateway-pack/roadmap/) — off-cluster access and the operator work it waits on

## Development

```sh
# The Helm chart lives under chart/ (provenance-collector-pack layout,
# required by the helm-repository sync-chart action).
helm dependency build chart        # vendors the pinned dask-gateway subchart
helm lint chart
helm template test chart --set nebariapp.enabled=true --set nebariapp.hostname=dask.example.com
uv run pytest                      # chart render tests (tests/chart)

# Rebuild the cluster-image lock after editing images/cluster/pixi.toml:
pixi lock --manifest-path images/cluster

# Docs site (Astro + Starlight):
cd docs && npm install && npm run dev
```

End-to-end runs on kind, including the JupyterHub token path, are described in
[Local Development](https://packs.nebari.dev/dask-gateway-pack/local-development/).
