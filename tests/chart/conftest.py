"""Helpers for rendering this chart with `helm template` and asserting on the result.

These are pure render tests: no cluster and no network, but the subchart must
be vendored first (`helm dependency build chart`). They call the real `helm`
binary so the assertions cover the templates as Helm evaluates them, including
the upstream dask-gateway subchart the pack wraps. That is what lets them catch
drift between the pack's helpers and the subchart's own naming and labels.
"""

import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
CHART_DIR = REPO_ROOT / "chart"
NAMESPACE = "dask"
HOSTNAME = "dask-gateway.example.com"

# A release name that contains "dask-gateway" and one that does not: the
# subchart names its objects differently in each case, and the pack mirrors
# that logic in its helpers.
RELEASE = "dask-gateway-pack"
OTHER_RELEASE = "dg"


class RenderError(AssertionError):
    """`helm template` exited non-zero."""


class Manifests:
    """The documents rendered by one `helm template` invocation."""

    def __init__(self, raw):
        self.raw = raw
        self.docs = [doc for doc in yaml.safe_load_all(raw) if doc]

    def find(self, kind, name=None):
        return [
            doc
            for doc in self.docs
            if doc.get("kind") == kind
            and (name is None or doc.get("metadata", {}).get("name") == name)
        ]

    def get(self, kind, name=None):
        """The single matching document, failing the test if it is not unique."""
        found = self.find(kind, name=name)
        assert len(found) == 1, (
            f"expected exactly 1 {kind} matching name={name!r}, got "
            f"{[d.get('metadata', {}).get('name') for d in found]}"
        )
        return found[0]

    def component(self, kind, component):
        """The subchart object of `kind` labelled with the given component."""
        found = [
            doc
            for doc in self.find(kind)
            if _component_of(doc) == component
        ]
        assert len(found) == 1, f"expected exactly 1 {kind} for component {component!r}"
        return found[0]

    @property
    def nebariapp(self):
        return self.get("NebariApp")


def _component_of(doc):
    if doc.get("kind") == "Deployment":
        return doc["spec"]["template"]["metadata"]["labels"].get(
            "app.kubernetes.io/component"
        )
    return doc.get("spec", {}).get("selector", {}).get("app.kubernetes.io/component")


def _set_args(values):
    args = []
    for key, value in values.items():
        if isinstance(value, bool):
            value = "true" if value else "false"
        args += ["--set", f"{key}={value}"]
    return args


@pytest.fixture(scope="session", autouse=True)
def _chart_dependencies():
    if shutil.which("helm") is None:
        pytest.fail("helm is not on PATH")
    if not list((CHART_DIR / "charts").glob("dask-gateway-*.tgz")):
        pytest.fail("subchart not vendored: run `helm dependency build chart` first")


@pytest.fixture
def render():
    """Render the chart and return its Manifests.

    `values` are passed as `--set key=value`. `nebari=True` enables the
    NebariApp with a hostname, which is how the pack runs on a Nebari cluster;
    the default is the standalone render.
    """

    def _render(values=None, *, nebari=False, release=RELEASE):
        merged = {}
        if nebari:
            merged.update({"nebariapp.enabled": True, "nebariapp.hostname": HOSTNAME})
        merged.update(values or {})
        result = subprocess.run(
            ["helm", "template", release, str(CHART_DIR), "--namespace", NAMESPACE]
            + _set_args(merged),
            capture_output=True,
            text=True,
        )
        if result.returncode != 0:
            raise RenderError(result.stderr)
        return Manifests(result.stdout)

    return _render
