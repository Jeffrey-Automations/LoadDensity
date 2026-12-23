"""What the operator creates for a ``LoadTest``. The cluster job of deploy-check.yml runs it for real."""

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

_OPERATOR = Path(__file__).resolve().parents[1] / "deploy" / "k8s-operator" / "operator.py"


class _ApiError(Exception):
    def __init__(self, status):
        super().__init__(status)
        self.status = status


@pytest.fixture
def cluster(monkeypatch):
    """Load the operator with stand-ins for kopf and the Kubernetes client that record what is created."""
    created, patched = [], []

    def record(namespace, body):
        created.append((namespace, body))

    def register(*_selector, **_options):
        return lambda function: function

    kopf = SimpleNamespace(on=SimpleNamespace(startup=register, create=register, event=register), PRESENT=object(),
                           adopt=lambda body: body["metadata"].update(ownerReferences=["the LoadTest"]))
    client = SimpleNamespace(
        ApiException=_ApiError,
        CoreV1Api=lambda: SimpleNamespace(create_namespaced_config_map=record, create_namespaced_service=record),
        BatchV1Api=lambda: SimpleNamespace(create_namespaced_job=record),
        CustomObjectsApi=lambda: SimpleNamespace(patch_namespaced_custom_object=lambda *call: patched.append(call)))
    monkeypatch.setitem(sys.modules, "kopf", kopf)
    monkeypatch.setitem(sys.modules, "kubernetes", SimpleNamespace(client=client, config=SimpleNamespace()))
    spec = importlib.util.spec_from_file_location("load_density_operator", _OPERATOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return SimpleNamespace(operator=module, created=created, patched=patched, client=client)


def _start(cluster, **spec):
    patch, logger = SimpleNamespace(status={}), SimpleNamespace(info=lambda _message: None)
    cluster.operator.start_load_test(spec={"image": "image:1", "action": "[]", **spec}, name="smoke",
                                     namespace="tests", patch=patch, logger=logger)
    return patch


def test_a_load_test_gets_a_master_and_workers_that_find_each_other(cluster):
    patch = _start(cluster, workers=3, secret="passwords")
    bodies = {(body["kind"], body["metadata"]["name"]): body for _namespace, body in cluster.created}
    assert set(bodies) == {("ConfigMap", "smoke-action"), ("Service", "smoke-master"),
                           ("Job", "smoke-master"), ("Job", "smoke-worker")}
    assert all(body["metadata"]["ownerReferences"] for body in bodies.values())
    roles = {}
    for role, pods in (("master", 1), ("worker", 3)):
        job = bodies["Job", f"smoke-{role}"]["spec"]
        (container,) = job["template"]["spec"]["containers"]
        roles[role] = {item["name"]: item["value"] for item in container["env"]}
        assert (job["parallelism"], job["completions"]) == (pods, pods)
        assert container["envFrom"] == [{"secretRef": {"name": "passwords"}}]
    assert roles["master"]["LOAD_DENSITY_EXPECTED_WORKERS"] == "3"
    assert roles["worker"]["LOAD_DENSITY_RUNNER_MODE"] == "worker"
    assert roles["worker"]["LOAD_DENSITY_MASTER_HOST"] == bodies["Service", "smoke-master"]["metadata"]["name"]
    assert bodies["Service", "smoke-master"]["spec"]["selector"] == \
        bodies["Job", "smoke-master"]["spec"]["template"]["metadata"]["labels"]
    assert patch.status == {"phase": "Running"}


def test_what_an_earlier_attempt_created_is_kept(cluster):
    def exists(namespace, body):
        raise _ApiError(409)

    cluster.client.BatchV1Api = lambda: SimpleNamespace(create_namespaced_job=exists)
    assert _start(cluster).status == {"phase": "Running"}


@pytest.mark.parametrize("status, phase", [({"succeeded": 1}, "Succeeded"), ({"failed": 1}, "Failed"),
                                           ({"active": 1}, None)])
def test_the_result_of_the_master_becomes_the_phase(cluster, status, phase):
    cluster.operator.follow_master(event={"type": "MODIFIED"}, labels={"loadtest": "smoke"}, status=status,
                                   namespace="tests")
    assert [json.dumps(call[-1]) for call in cluster.patched] == \
        ([] if phase is None else [json.dumps({"status": {"phase": phase}})])
