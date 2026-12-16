"""What the chart exposes outside the cluster, and to whom.

The pack's security posture is that only the gateway REST api leaves the
cluster, through the NebariApp. Traefik stays ClusterIP, and the scheduler
port is exposed only when schedulerProxy.external is turned on.
"""

import pytest

from conftest import OTHER_RELEASE, RELEASE, RenderError

EXTERNAL = {"schedulerProxy.external.enabled": True}


def _external_services(manifests):
    return [
        svc
        for svc in manifests.find("Service")
        if svc["spec"].get("type", "ClusterIP") != "ClusterIP"
    ]


class TestDefaultExposure:
    @pytest.mark.parametrize("nebari", [False, True])
    def test_every_service_is_cluster_ip(self, render, nebari):
        assert _external_services(render(nebari=nebari)) == []

    def test_traefik_has_a_dedicated_scheduler_port(self, render):
        """The scheduler entrypoint must not share the web port, or it could
        not be exposed without exposing dashboards too."""
        ports = {
            port["name"]: port["port"]
            for port in render().component("Service", "traefik")["spec"]["ports"]
        }
        assert ports == {"web": 80, "tcp": 8786}


class TestExternalSchedulerProxy:
    @pytest.mark.parametrize("release", [RELEASE, OTHER_RELEASE])
    def test_selects_the_traefik_pods(self, render, release):
        """A selector that drifts from the subchart's pod labels yields a
        LoadBalancer with no endpoints, which fails silently in a cluster."""
        manifests = render(EXTERNAL, release=release)
        (svc,) = _external_services(manifests)
        traefik = manifests.component("Deployment", "traefik")
        pod_labels = traefik["spec"]["template"]["metadata"]["labels"]
        assert svc["spec"]["selector"].items() <= pod_labels.items()
        assert svc["spec"]["selector"] == traefik["spec"]["selector"]["matchLabels"]

    def test_exposes_only_the_scheduler_port(self, render):
        manifests = render(EXTERNAL)
        (svc,) = _external_services(manifests)
        assert svc["spec"]["type"] == "LoadBalancer"
        assert svc["spec"]["ports"] == [
            {"name": "tcp", "port": 8786, "targetPort": 8786, "protocol": "TCP"}
        ]
        container = manifests.component("Deployment", "traefik")["spec"]["template"]["spec"][
            "containers"
        ][0]
        assert 8786 in [port["containerPort"] for port in container["ports"]]

    def test_name_follows_the_traefik_service(self, render):
        manifests = render(EXTERNAL)
        (svc,) = _external_services(manifests)
        # The subchart's own Traefik Service, as rendered without the option.
        traefik = render().component("Service", "traefik")
        assert svc["metadata"]["name"] == traefik["metadata"]["name"] + "-external"

    def test_type_annotations_and_source_ranges(self, render):
        (svc,) = _external_services(
            render(
                {
                    **EXTERNAL,
                    "schedulerProxy.external.type": "NodePort",
                    "schedulerProxy.external.annotations.example\\.com/internal": "yes",
                    "schedulerProxy.external.loadBalancerSourceRanges[0]": "10.0.0.0/8",
                }
            )
        )
        assert svc["spec"]["type"] == "NodePort"
        assert svc["metadata"]["annotations"] == {"example.com/internal": "yes"}
        assert svc["spec"]["loadBalancerSourceRanges"] == ["10.0.0.0/8"]

    def test_refuses_a_shared_web_entrypoint(self, render):
        with pytest.raises(RenderError, match="dedicated Traefik tcp entrypoint"):
            render({**EXTERNAL, "dask-gateway.traefik.service.ports.tcp.port": "web"})
