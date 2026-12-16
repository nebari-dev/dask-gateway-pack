#!/usr/bin/env bash
# Run tests/e2e/client.py in a pod and wait for it to succeed.
#
#   run-client.sh <namespace> <pod-name>
#
# Required env: GATEWAY_ADDRESS, PROXY_ADDRESS, AUTH_TYPE, and PASSWORD or
# JUPYTERHUB_API_TOKEN to match. Optional: COMPUTE, KEEP_CLUSTER, TIMEOUT
# (seconds, default 420) and IMAGE.
#
# IMAGE defaults to the chart's default cluster image, so the client matches
# the scheduler and workers and the test covers the image the pack ships.
set -euo pipefail

namespace=$1
pod=$2
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
values="$here/../../chart/values.yaml"

if [[ -z "${IMAGE:-}" ]]; then
  IMAGE=$(yq '."dask-gateway".gateway.backend.image | .name + ":" + .tag' "$values")
fi
echo "client image: $IMAGE"

kubectl create configmap "$pod-script" -n "$namespace" \
  --from-file=client.py="$here/client.py" --dry-run=client -o yaml | kubectl apply -f -

# Credentials go through a Secret so they stay out of the pod spec.
kubectl create secret generic "$pod-env" -n "$namespace" \
  --from-literal=PASSWORD="${PASSWORD:-}" \
  --from-literal=JUPYTERHUB_API_TOKEN="${JUPYTERHUB_API_TOKEN:-}" \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl apply -n "$namespace" -f - <<EOF
apiVersion: v1
kind: Pod
metadata:
  name: $pod
spec:
  restartPolicy: Never
  containers:
    - name: client
      image: $IMAGE
      command: ["python", "/scripts/client.py"]
      env:
        - {name: GATEWAY_ADDRESS, value: "$GATEWAY_ADDRESS"}
        - {name: PROXY_ADDRESS, value: "$PROXY_ADDRESS"}
        - {name: AUTH_TYPE, value: "$AUTH_TYPE"}
        - {name: COMPUTE, value: "${COMPUTE:-false}"}
        - {name: KEEP_CLUSTER, value: "${KEEP_CLUSTER:-false}"}
      envFrom:
        - secretRef: {name: $pod-env}
      volumeMounts:
        - {name: script, mountPath: /scripts}
  volumes:
    - name: script
      configMap: {name: $pod-script}
EOF

# Poll rather than `kubectl wait` for Succeeded, so a Failed pod ends the
# wait at once instead of running out the timeout.
deadline=$((SECONDS + ${TIMEOUT:-420}))
phase=Pending
while ((SECONDS < deadline)); do
  phase=$(kubectl get pod "$pod" -n "$namespace" -o jsonpath='{.status.phase}')
  [[ "$phase" == Succeeded || "$phase" == Failed ]] && break
  sleep 5
done

kubectl logs "pod/$pod" -n "$namespace" || true
if [[ "$phase" != Succeeded ]]; then
  echo "::error::client pod $pod ended in phase $phase"
  kubectl describe pod "$pod" -n "$namespace" | tail -25 || true
  exit 1
fi
