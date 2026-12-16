---
title: Troubleshooting
description: Failure modes seen in real deployments and in CI, with the symptom, the cause and the fix.
sidebar:
  order: 6
---

Start with the state of the pieces:

```sh
kubectl get nebariapp,pods,daskclusters -n <namespace>
kubectl logs -n <namespace> -l app.kubernetes.io/component=gateway --tail=100
kubectl logs -n <namespace> -l app.kubernetes.io/component=controller --tail=100
```

The repository's `tests/e2e/debug.sh <namespace>` collects all of it in one go.

## Installation

### NebariApp stays at `NamespaceNotOptedIn`

The operator only reconciles NebariApps in namespaces labeled
`nebari.dev/managed=true`.

```sh
kubectl label namespace <namespace> nebari.dev/managed=true
```

With Argo CD, set it declaratively through
`syncPolicy.managedNamespaceMetadata.labels`.

### Gateway pod stuck in `CreateContainerConfigError`

```
Error: secret "hub" not found
```

The default auth reads the JupyterHub service token from the `hub` Secret in
the release namespace. Either there is no JupyterHub in that namespace, or
the hub does not register a service named `dask-gateway`.

- Same namespace as the hub: add `hub.services.dask-gateway: {}` to the hub's
  values. The hub chart then writes
  `hub.services.dask-gateway.apiToken` into the Secret.
- Different namespace: set `gateway.auth.jupyterhub.apiToken` and `apiUrl`
  explicitly. See
  [Deploying alongside the data-science-pack](/deploying-alongside-data-science-pack/).
- No JupyterHub at all: use `gateway.auth.type: simple`.

### Gateway pod crashes with `Failed to infer JupyterHub API url from environment`

The gateway finds the hub through the `HUB_SERVICE_HOST` and
`HUB_SERVICE_PORT` variables Kubernetes injects when a pod starts. The pod
started before the hub's Service existed, or the hub is in another namespace.

- Same namespace: restart the gateway once the hub is up
  (`kubectl rollout restart deploy -l app.kubernetes.io/component=gateway`).
- Otherwise set `gateway.auth.jupyterhub.apiUrl`.

### Scheduler or worker pods in `ImagePullBackOff`

The cluster image is `dask-gateway.gateway.backend.image`. Check that the tag
exists in the registry the chart points at, and that the cluster can pull
from it. A private mirror needs `gateway.backend.imagePullSecrets`.

## Using the gateway

### `401` from the REST api

The request carried no credentials. `/api` is public at the Envoy gateway but
not at dask-gateway: every call needs a JupyterHub token (or the shared
password with `simple` auth). In a notebook, make sure the client is using
`auth="jupyterhub"` and that `JUPYTERHUB_API_TOKEN` is set.

### `500 Permission failure verifying user's JupyterHub API token`

The token was sent but the hub did not recognise it: it is expired, revoked,
or belongs to a different hub. The request is refused, as it should be; the
`500` is upstream's status for this case rather than a server fault. Restart
the user's server to get a fresh token.

### A browser on `https://<hostname>/` gets a 404 after logging in

Expected with the default backend. The NebariApp points at the gateway api
Service, which only serves `/api`. To put dashboards under the same hostname,
back the NebariApp with Traefik instead, as described in
[Deploying alongside the data-science-pack](/deploying-alongside-data-science-pack/).

### The client hangs or fails connecting to the scheduler

- The proxy address must be `tls://`, not `tcp://` or `gateway://` over the
  web port. Scheduler traffic is TLS routed by SNI on Traefik's dedicated
  `:8786` entrypoint.
- From a notebook, check the path to Traefik is open. On a cluster that
  enforces NetworkPolicies, JupyterHub's singleuser policy blocks egress to
  other namespaces by default.
- Traefik takes a moment to pick up the route for a new cluster. The client
  retries; a connection that never succeeds points at the network path, not
  the route.

### `KilledWorker`, or tasks that fail to deserialize

The client environment does not match the cluster image. `dask`,
`distributed`, `dask-gateway` and the Python minor version must be the same
on both sides. The default cluster image is the upstream
`ghcr.io/dask/dask-gateway` at the subchart version (Python 3.13); see
[Using from the Data Science Pack](/consuming-from-data-science-pack/).

### Workers stay `Pending`

Scheduling, not the pack. `kubectl describe pod` on the worker shows the
reason, usually insufficient CPU or memory for the worker's requests
(`gateway.backend.worker`).

### Clusters are left behind after uninstalling

`DaskCluster` objects are owned by the controller. Removing the release first
orphans their pods. Delete the clusters, wait for the pods to go, then
uninstall.
