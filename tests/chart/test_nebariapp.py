"""NebariApp render tests (chart/templates/nebariapp.yaml)."""

import pytest

from conftest import HOSTNAME, OTHER_RELEASE, RELEASE, RenderError


class TestStandalone:
    def test_no_nebariapp_by_default(self, render):
        assert render().find("NebariApp") == []


class TestEnabled:
    def test_hostname_is_required(self, render):
        with pytest.raises(RenderError, match="nebariapp.hostname is required"):
            render({"nebariapp.enabled": True})

    def test_hostname_and_namespace(self, render):
        app = render(nebari=True).nebariapp
        assert app["spec"]["hostname"] == HOSTNAME
        assert app["metadata"]["namespace"] == "dask"

    @pytest.mark.parametrize("release", [RELEASE, OTHER_RELEASE])
    def test_backend_is_the_rendered_api_service(self, render, release):
        """The backend name is computed by a helper that mirrors the subchart's
        naming. It must name a Service the subchart actually renders, on the
        port that Service exposes, for both release-name shapes."""
        manifests = render(nebari=True, release=release)
        backend = manifests.nebariapp["spec"]["service"]
        api = manifests.component("Service", "gateway")
        assert backend["name"] == api["metadata"]["name"]
        assert backend["port"] in [port["port"] for port in api["spec"]["ports"]]

    def test_backend_follows_subchart_fullname_override(self, render):
        manifests = render({"dask-gateway.fullnameOverride": "custom"}, nebari=True)
        assert manifests.nebariapp["spec"]["service"]["name"] == "api-custom"
        assert manifests.component("Service", "gateway")["metadata"]["name"] == "api-custom"

    def test_backend_service_override(self, render):
        app = render(
            {"nebariapp.service.name": "traefik-x", "nebariapp.service.port": 80},
            nebari=True,
        ).nebariapp
        assert app["spec"]["service"] == {"name": "traefik-x", "port": 80}

    def test_api_is_public_and_root_is_routed(self, render):
        """/api must bypass gateway OIDC: the dask-gateway client authenticates
        with a JupyterHub token and cannot follow a browser login."""
        routing = render(nebari=True).nebariapp["spec"]["routing"]
        assert {"pathPrefix": "/api", "pathType": "PathPrefix"} in routing["publicRoutes"]
        assert {"pathPrefix": "/", "pathType": "PathPrefix"} in routing["routes"]
        assert routing["tls"]["enabled"] is True

    def test_landing_page_card_is_off_by_default(self, render):
        assert render(nebari=True).nebariapp["spec"]["landingPage"]["enabled"] is False


class TestAuth:
    def test_defaults(self, render):
        auth = render(nebari=True).nebariapp["spec"]["auth"]
        assert auth["enabled"] is True
        assert auth["provider"] == "keycloak"
        assert auth["provisionClient"] is True
        assert auth["enforceAtGateway"] is True
        assert auth["scopes"] == ["openid", "profile", "email"]

    @pytest.mark.parametrize(
        "key",
        ["enabled", "provisionClient", "enforceAtGateway"],
    )
    def test_explicit_false_is_respected(self, render, key):
        """`| default true` renders an explicit false as true; none of the auth
        booleans may do that."""
        auth = render({f"nebariapp.auth.{key}": False}, nebari=True).nebariapp["spec"]["auth"]
        assert auth[key] is False

    def test_groups(self, render):
        auth = render({"nebariapp.auth.groups[0]": "analysts"}, nebari=True).nebariapp["spec"]["auth"]
        assert auth["groups"] == ["analysts"]
