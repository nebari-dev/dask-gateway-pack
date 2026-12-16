#!/usr/bin/env bash
# Create a JupyterHub user and print an api token for it, the same kind of
# token a singleuser pod receives as JUPYTERHUB_API_TOKEN.
#
#   mint-hub-token.sh <namespace> [user]
#
# Talks to the hub api from inside the hub pod, authenticated as the ci-admin
# service from jupyterhub-values.yaml.
set -euo pipefail

namespace=$1
user=${2:-ci-user}

kubectl exec -i -n "$namespace" deploy/hub -c hub -- python3 - "$user" <<'EOF'
import json
import sys
import urllib.error
import urllib.request

user = sys.argv[1]
api = "http://127.0.0.1:8081/hub/api"
headers = {"Authorization": "token ci-admin-token", "Content-Type": "application/json"}


def post(path, body=None):
    request = urllib.request.Request(
        api + path, data=json.dumps(body or {}).encode(), headers=headers, method="POST"
    )
    return json.load(urllib.request.urlopen(request))


try:
    post(f"/users/{user}")
except urllib.error.HTTPError as exc:
    if exc.code != 409:  # 409: the user already exists
        raise
print(post(f"/users/{user}/tokens", {"note": "dask-gateway-pack e2e"})["token"])
EOF
