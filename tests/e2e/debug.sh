#!/usr/bin/env bash
# Dump what is needed to diagnose a failed end-to-end run.
#
#   debug.sh <namespace>
#
# Never fails: it runs in `if: failure()` steps.
namespace=$1

section() { echo; echo "=== $* ==="; }

section "Pods"
kubectl get pods -n "$namespace" -o wide || true

section "DaskClusters"
kubectl get daskclusters -A -o wide || true

section "Traefik routes"
kubectl get ingressroute,ingressroutetcp -n "$namespace" || true

for component in gateway controller traefik; do
  section "$component logs"
  kubectl logs -n "$namespace" --tail=200 \
    -l "app.kubernetes.io/name=dask-gateway,app.kubernetes.io/component=$component" || true
done

for pod in $(kubectl get pods -n "$namespace" -o name | grep -E 'dask-(scheduler|worker)'); do
  section "$pod logs"
  kubectl logs -n "$namespace" "$pod" --tail=100 || true
done

section "Events"
kubectl get events -n "$namespace" --sort-by=.lastTimestamp | tail -60 || true
exit 0
