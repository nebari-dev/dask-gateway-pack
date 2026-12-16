---
title: Local Development
description: Render and test the chart without a cluster, run the end-to-end tests on kind, and rebuild the cluster image.
sidebar:
  order: 3
---

You need `helm`, [`uv`](https://docs.astral.sh/uv/), `kubectl`, `yq` and,
for the cluster tests, [`kind`](https://kind.sigs.k8s.io/) with Docker.

## Chart only (no cluster)

```sh
helm dependency build chart     # vendors the pinned dask-gateway subchart
helm lint chart
uv run pytest                   # render tests in tests/chart
```

The render tests call the real `helm template` and assert on the output,
including the upstream subchart. They are the place to pin down template
logic: what the NebariApp contains, which Services leave the cluster, and
that the pack's helpers still match the names and labels the subchart uses.
Add a test there whenever you touch `chart/templates` or bump the subchart.

## End to end on kind

The scripts under `tests/e2e` are the same ones CI runs.

```sh
kind create cluster --name dask-gateway-pack
helm dependency build chart

# A minimal JupyterHub, standing in for the data-science-pack.
helm install hub jupyterhub --repo https://hub.jupyter.org/helm-chart/ \
  --version 4.5.0 -n dask --create-namespace \
  -f tests/e2e/jupyterhub-values.yaml --wait

# The pack, with default values, in the same namespace.
helm install dask-gateway-pack chart -n dask --wait

# Create a hub user, then create a cluster and run a task as that user.
export JUPYTERHUB_API_TOKEN=$(tests/e2e/mint-hub-token.sh dask)
GATEWAY_ADDRESS=http://traefik-dask-gateway-pack.dask \
PROXY_ADDRESS=tls://traefik-dask-gateway-pack.dask:8786 \
AUTH_TYPE=jupyterhub COMPUTE=true \
  tests/e2e/run-client.sh dask dg-client
```

`run-client.sh` runs `tests/e2e/client.py` in a pod built from the chart's
default cluster image, so the client matches the scheduler and workers. Set
`IMAGE` to try another image, and `KEEP_CLUSTER=true` to leave the Dask
cluster running for inspection. `tests/e2e/debug.sh <namespace>` dumps pods,
routes and logs.

For a standalone run without JupyterHub, install with
`examples/standalone-values.yaml` and use `AUTH_TYPE=simple PASSWORD=<password>`.

## The full Nebari platform

`test-integration.yaml` uses
[`deploy-nebari-action`](https://github.com/nebari-dev/deploy-nebari-action),
which runs `nic deploy` against a local kind cluster. To reproduce it by
hand, deploy NIC locally with the action's
[default config](https://github.com/nebari-dev/deploy-nebari-action/blob/main/default-config.yaml)
and apply `.github/ci/dask-gateway-pack-application.yaml` with
`targetRevision` set to your pushed commit.

## Cluster image

The chart defaults to the upstream `ghcr.io/dask/dask-gateway` image. The
pack's own scheduler and worker image is built from `images/cluster` with
pixi and is opt-in. `pixi.toml` pins the `dask`, `distributed` and `dask-gateway` versions that
client environments must match.

```sh
# After editing images/cluster/pixi.toml:
pixi lock --manifest-path images/cluster

docker build -t dask-gateway-pack:dev images/cluster
kind load docker-image dask-gateway-pack:dev --name dask-gateway-pack
helm upgrade dask-gateway-pack chart -n dask --reuse-values \
  --set dask-gateway.gateway.backend.image.name=dask-gateway-pack \
  --set dask-gateway.gateway.backend.image.tag=dev
```

Then rerun `run-client.sh` with `IMAGE=dask-gateway-pack:dev`. An image
change is not verified until a task has run on it.

## Docs site

```sh
cd docs && npm install && npm run dev
```
