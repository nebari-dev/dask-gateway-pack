"""In-cluster dask-gateway client used by the CI end-to-end tests.

Runs inside a pod built from the pack's cluster image, standing in for a
JupyterLab singleuser pod: same image as the scheduler and workers, so there
is no client/worker version skew, and the same network path (Traefik's
ClusterIP for both the REST api and the scheduler TLS/SNI proxy).

Configured through the environment:

  GATEWAY_ADDRESS   REST api address, e.g. http://traefik-<fullname>.<ns>
  PROXY_ADDRESS     scheduler proxy, e.g. tls://traefik-<fullname>.<ns>:8786
  AUTH_TYPE         "simple" (PASSWORD) or "jupyterhub" (JUPYTERHUB_API_TOKEN)
  COMPUTE           "true" to scale to one worker and run a task on it
  KEEP_CLUSTER      "true" to leave the cluster running for later inspection
"""

import base64
import os
import urllib.error
import urllib.request

from dask_gateway import BasicAuth, Gateway, JupyterHubAuth


def _flag(name):
    return os.environ.get(name, "false").lower() == "true"


def _auth():
    if os.environ["AUTH_TYPE"] == "simple":
        return BasicAuth(password=os.environ["PASSWORD"])
    return JupyterHubAuth(api_token=os.environ["JUPYTERHUB_API_TOKEN"])


def _status(authorization=None):
    """HTTP status of a cluster listing made with the given Authorization."""
    request = urllib.request.Request(os.environ["GATEWAY_ADDRESS"] + "/api/v1/clusters/")
    if authorization:
        request.add_header("Authorization", authorization)
    try:
        return urllib.request.urlopen(request, timeout=30).status
    except urllib.error.HTTPError as exc:
        return exc.code


def check_rejects_bad_credentials():
    """The api is reachable without gateway-level OIDC, so dask-gateway's own
    authenticator is the only thing guarding it. Prove it says no.

    Plain HTTP on purpose: a second dask_gateway.Gateway in this process shares
    state with the real one, and discarding it drops the scheduler connection
    mid-test.
    """
    anonymous = _status()
    assert anonymous == 401, f"request without credentials returned {anonymous}"

    scheme = "Basic" if os.environ["AUTH_TYPE"] == "simple" else "jupyterhub"
    bogus = base64.b64encode(b"nobody:not-a-valid-credential").decode()
    # An unknown JupyterHub token comes back as a 500 rather than a 401
    # (the hub answers 403 and the gateway does not map it), so only require
    # that the request is refused.
    invalid = _status(f"{scheme} {bogus}")
    assert invalid >= 400, f"request with invalid credentials returned {invalid}"
    print(f"credentials enforced: anonymous={anonymous} invalid={invalid}")


def main():
    check_rejects_bad_credentials()

    with Gateway(
        os.environ["GATEWAY_ADDRESS"],
        proxy_address=os.environ["PROXY_ADDRESS"],
        auth=_auth(),
    ) as gateway:
        # new_cluster() returns once the scheduler is running and reachable
        # through the proxy.
        cluster = gateway.new_cluster(shutdown_on_close=False)
        print("cluster:", cluster.name)
        assert cluster.name in [c.name for c in gateway.list_clusters()]
        cluster.scale(1)

        if _flag("COMPUTE"):
            with cluster.get_client() as client:
                client.wait_for_workers(1, timeout=240)
                assert client.submit(lambda x: x + 1, 1).result(timeout=120) == 2
            print("compute OK")

        if _flag("KEEP_CLUSTER"):
            cluster.close(shutdown=False)
        else:
            cluster.shutdown()
    print("OK")


if __name__ == "__main__":
    main()
