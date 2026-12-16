---
title: CI/CD and Releasing
description: What each workflow checks, how the cluster image is built and tagged, and how to cut a release.
sidebar:
  order: 8
---

## Workflows

| Workflow | Runs on | What it proves |
|---|---|---|
| `lint.yaml` | every PR and push to `main` | `helm lint`; the chart renders with the NebariApp on and off and with the external scheduler proxy; the example values render; rendered manifests pass kubeconform; `pack-metadata.yaml` matches the dashboard schema. |
| `test.yaml` | every PR and push to `main`, except docs-only changes | Three jobs, described below. |
| `test-integration.yaml` | PRs touching `chart/`, `images/`, `tests/e2e/` or the CI manifests; pushes to `main` | The pack installs and works on a full Nebari platform. |
| `build-images.yaml` | changes under `images/`, and releases | Builds, signs and pushes the cluster image. |
| `docs.yml` | changes under `docs/` | Builds the docs site and deploys it to Cloudflare Pages. |
| `release.yaml` | a published GitHub Release | Packages and publishes the chart. |

### `test.yaml`

- **chart render tests.** `uv run pytest` over `tests/chart`: `helm template`
  plus assertions. No cluster. Catches template logic errors and drift
  between the pack's helpers and the upstream subchart.
- **standalone.** kind, no operator, `simple` auth. Installs the chart,
  creates a Dask cluster through the gateway, runs a task on a worker, then
  upgrades the release in place.
- **jupyterhub token auth.** kind plus a minimal JupyterHub in the same
  namespace, pack installed with default values. Creates a hub user, mints
  that user's token, and uses it to create a cluster and run a task. This is
  the path data-science-pack users take.

Both cluster jobs check that the gateway refuses a request with no
credentials and one with invalid credentials. The scheduler, workers and
client pod all run the chart's default image, so a broken image fails here.

### `test-integration.yaml`

[`deploy-nebari-action`](https://github.com/nebari-dev/deploy-nebari-action)
deploys a local NIC platform (kind, Argo CD, Envoy Gateway, cert-manager,
Keycloak, nebari-operator). Its `add-software-pack` sub-action applies
`.github/ci/dask-gateway-pack-application.yaml` pointed at the commit under
test, and waits for the Application to be Healthy and the NebariApp Ready.
The job then checks, through Envoy:

- `/api/health` answers `200` without a login;
- `/api/v1/clusters/` answers `401` without dask-gateway credentials;
- `/` redirects to Keycloak;
- a client pod gets a scheduler and a worker through the gateway.

The NIC version is pinned in the workflow. Bump it deliberately.

## Cluster image

`build-images.yaml` builds `images/cluster` and pushes it to
`quay.io/nebari/dask-gateway-pack` and `ghcr.io/nebari-dev/dask-gateway-pack`
with an SBOM, SLSA provenance and a keyless cosign signature. Tags:

| Event | Tags |
|---|---|
| pull request | `pr-<number>`, `<short-sha>` |
| push to `main` | `<short-sha>`, `latest`, `main` |
| release `vX.Y.Z` | `X.Y.Z`, `X.Y` |

The chart does not default to this image yet. It defaults to the upstream
`ghcr.io/dask/dask-gateway` at the subchart's version, because the pack's
image drops the scheduler connection when a task is submitted as the first
worker joins. The tests therefore run against the upstream image.

## Releasing

Versions follow [EffVer](https://jacobtomlinson.dev/effver/) and tags are
`vX.Y.Z` with no other prefix.

1. Make sure `main` is green, including `test-integration.yaml`.
2. Publish a GitHub Release with tag `vX.Y.Z`. Nothing is released on a push;
   only a published Release triggers the workflows.
3. `build-images.yaml` tags the cluster image `X.Y.Z`.
4. `release.yaml` stamps `chart/Chart.yaml` to `X.Y.Z`, packages the chart, attaches it to
   the Release, and syncs it to
   [`nebari-dev/helm-repository`](https://github.com/nebari-dev/helm-repository),
   which publishes it to `quay.io/nebari/charts`.

The version in the repository's `Chart.yaml` is a placeholder; the released
chart always carries the tag's version, and pulls the image built from the
same tag.

## Maturity level

`pack-metadata.yaml` declares the pack's level for the
[software pack dashboard](https://github.com/nebari-dev/software-pack-dashboard).
Promotions follow the
[release readiness checklist](https://github.com/nebari-dev/software-pack-template/blob/main/docs/release-readiness-checklist.md):
a PR that updates `level`, `last_promoted_at` and `last_promoted_pr`, with the
reviewers that checklist names.
