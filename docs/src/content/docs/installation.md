---
title: Installation
description: Prerequisites, installing the chart on Nebari or standalone, NebariApp integration and gateway authentication.
sidebar:
  order: 2
---

[Quick Start](/quick-start/) is the shortest path. This page is the full
picture: what the pack needs, how to install it, and how authentication is
wired.

## Prerequisites

| Requirement | Detail |
|---|---|
| Kubernetes | 1.30 or newer (required by the upstream dask-gateway 2026.3.0 chart). |
| Nebari | A NIC cluster with the nebari-operator, for the NebariApp integration. CI runs against NIC v0.19.0. Not needed for a standalone install. |
| Namespace label | `nebari.dev/managed=true` on the target namespace, or the operator ignores the NebariApp. |
| JupyterHub | The default gateway auth validates JupyterHub tokens, so it needs a hub: the data-science-pack on Nebari. Without one, use `simple` auth. |
| Cluster-scoped permissions | The upstream chart creates ClusterRoles and expects the `DaskCluster` and Traefik CRDs it ships. Install with a role that can create them. |

### Sizing

Defaults, per replica:

| Component | Requests | Limits |
|---|---|---|
| Gateway api server | 250m CPU, 128Mi | 1 CPU, 512Mi |
| Controller | 100m CPU, 128Mi | 500m CPU, 256Mi |
| Traefik proxy | 100m CPU, 128Mi | 500m CPU, 256Mi |

Each Dask cluster a user creates adds a scheduler (1 CPU, 2G) and workers
(1 to 2 CPU, 2G to 4G each) on top. Size nodes for the clusters, not the
gateway. Change the per-cluster defaults under
`dask-gateway.gateway.backend`, or offer profiles with
`gateway.extraConfig` (see [`examples/nebari-values.yaml`](https://github.com/nebari-dev/dask-gateway-pack/blob/main/examples/nebari-values.yaml)).

## Install on Nebari

Deploy an Argo CD `Application` in the `nebari-apps` project.
[`examples/argocd-application.yaml`](https://github.com/nebari-dev/dask-gateway-pack/blob/main/examples/argocd-application.yaml)
installs the published chart from the Nebari Helm repository; change the
chart version and the hostname:

```yaml
source:
  repoURL: https://nebari-dev.github.io/helm-repository
  chart: dask-gateway-pack
  targetRevision: 0.1.0
  helm:
    releaseName: dask-gateway-pack
    valuesObject:
      nebariapp:
        enabled: true
        hostname: dask-gateway.<your-domain>
```

To track the repository instead of a release, point `repoURL` at
`https://github.com/nebari-dev/dask-gateway-pack` with `path: chart`, as in
the Quick Start.

Check the result:

```sh
kubectl get nebariapp dask-gateway-pack -n dask-gateway   # Ready
curl https://dask-gateway.<your-domain>/api/health         # 200, no login
curl -o /dev/null -w '%{http_code}\n' \
  https://dask-gateway.<your-domain>/api/v1/clusters/      # 401, credentials required
```

## Install standalone

With no Nebari operator the chart is a plain Helm install. `nebariapp.enabled`
defaults to `false`:

```sh
helm dependency build chart
helm install dask-gateway chart \
  --create-namespace --namespace dask-gateway \
  -f examples/standalone-values.yaml \
  --set dask-gateway.gateway.auth.simple.password=<password>
```

## NebariApp integration

With `nebariapp.enabled: true` the chart renders one NebariApp. The operator
turns it into:

- a route for `/api` that is **public at the gateway**, so the
  `dask_gateway` client can reach the REST api without a browser login;
- a route for `/` guarded by an Envoy `SecurityPolicy` that redirects to
  Keycloak;
- a TLS certificate and a Keycloak client for the hostname.

The NebariApp backend is the gateway api Service only. Traefik, which carries
scheduler traffic and dashboards, is never exposed through Envoy. See
[Architecture](/architecture/) for the reasoning and
[NebariApp CRD](/nebariapp-crd-reference/) for every field the pack sets.

## Authentication

Two layers, on purpose:

1. **Envoy and Keycloak** protect the browser-facing root route.
2. **dask-gateway itself** protects `/api`. That route skips OIDC at the
   gateway, so the gateway's own authenticator is what stands between the
   internet and cluster creation. A request without credentials gets `401`.

### JupyterHub tokens (default)

`dask-gateway.gateway.auth.type: jupyterhub`. A notebook's `dask_gateway`
client sends its `JUPYTERHUB_API_TOKEN`; the gateway asks the hub who that
token belongs to.

**Same namespace as the hub.** Register the gateway as a hub service and the
rest is automatic. On the JupyterHub side:

```yaml
jupyterhub:
  hub:
    services:
      dask-gateway: {}
    loadRoles:
      dask-gateway:
        services: [dask-gateway]
        scopes: ["read:users", "read:groups", "read:services"]
```

The hub chart generates the service token into the `hub` Secret, key
`hub.services.dask-gateway.apiToken`, which is what the pack reads by
default. The hub's address comes from the Service environment variables
Kubernetes injects, so **install the hub before the pack**; a gateway pod
that started first has no `HUB_SERVICE_HOST` and needs a restart.

**Different namespace.** Nothing is automatic. Set
`gateway.auth.jupyterhub.apiUrl`, share the token by hand, and open the
network path. [Deploying alongside the data-science-pack](/deploying-alongside-data-science-pack/)
walks through it.

### Simple auth

`gateway.auth.type: simple` with one shared password. Anyone holding it can
create clusters under any username, so keep it to evaluation and CI.

## Uninstall

```sh
helm uninstall dask-gateway-pack -n dask-gateway
```

Running Dask clusters are `DaskCluster` objects owned by the controller. Shut
them down first (`cluster.shutdown()` or `kubectl delete daskclusters --all -n
<namespace>`), or their scheduler and worker pods outlive the release.
