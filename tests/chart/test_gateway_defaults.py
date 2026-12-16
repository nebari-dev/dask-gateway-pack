"""The pack's defaults for the wrapped dask-gateway subchart."""

import json
import re
import tomllib

import yaml

from conftest import CHART_DIR, REPO_ROOT


def _gateway_properties(manifests):
    """The helm values the gateway api server reads at start-up."""
    config = manifests.get("ConfigMap", "api-dask-gateway-pack")["data"]["dask_gateway_config.py"]
    encoded = re.search(r"_PROPERTIES = json\.loads\((\".*\")\)", config).group(1)
    return json.loads(json.loads(encoded))["gateway"]


class TestAuth:
    def test_jupyterhub_token_auth_from_the_hub_secret(self, render):
        """Same-namespace default: the gateway reads the token z2jh generates
        for the hub service named dask-gateway."""
        manifests = render()
        assert _gateway_properties(manifests)["auth"]["type"] == "jupyterhub"
        container = manifests.component("Deployment", "gateway")["spec"]["template"]["spec"][
            "containers"
        ][0]
        (token,) = [var for var in container["env"] if var["name"] == "JUPYTERHUB_API_TOKEN"]
        assert token["valueFrom"]["secretKeyRef"] == {
            "name": "hub",
            "key": "hub.services.dask-gateway.apiToken",
        }

    def test_simple_auth_needs_no_hub_secret(self, render):
        manifests = render(
            {
                "dask-gateway.gateway.auth.type": "simple",
                "dask-gateway.gateway.auth.simple.password": "pw",
            }
        )
        container = manifests.component("Deployment", "gateway")["spec"]["template"]["spec"][
            "containers"
        ][0]
        assert "JUPYTERHUB_API_TOKEN" not in [var["name"] for var in container.get("env") or []]


class TestClusterImage:
    def test_default_is_the_upstream_image_at_the_subchart_version(self, render):
        chart = yaml.safe_load((CHART_DIR / "Chart.yaml").read_text())
        (subchart,) = [dep for dep in chart["dependencies"] if dep["name"] == "dask-gateway"]
        image = _gateway_properties(render())["backend"]["image"]
        assert image["name"] == "ghcr.io/dask/dask-gateway"
        assert image["tag"] == subchart["version"]

    def test_clusters_launch_in_the_release_namespace(self, render):
        assert _gateway_properties(render())["backend"].get("namespace") is None


class TestVersionAlignment:
    """Client, scheduler and worker must run the same dask-gateway as the
    gateway server, so the image manifest follows the subchart pin."""

    def test_cluster_image_matches_the_subchart(self):
        chart = yaml.safe_load((CHART_DIR / "Chart.yaml").read_text())
        (subchart,) = [dep for dep in chart["dependencies"] if dep["name"] == "dask-gateway"]
        pixi = tomllib.loads((REPO_ROOT / "images/cluster/pixi.toml").read_text())
        deps = pixi["dependencies"]
        assert deps["dask-gateway"] == subchart["version"]
        assert deps["dask"] == deps["distributed"]

    def test_lock_matches_the_chart(self):
        chart = yaml.safe_load((CHART_DIR / "Chart.yaml").read_text())
        lock = yaml.safe_load((CHART_DIR / "Chart.lock").read_text())
        assert [(d["name"], d["version"]) for d in lock["dependencies"]] == [
            (d["name"], d["version"]) for d in chart["dependencies"]
        ]
