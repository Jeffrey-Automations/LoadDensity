"""
LoadDensity Kubernetes operator (kopf).

A ``LoadTest`` resource holds an action file. For each one the operator creates a ConfigMap with the
file, a Job for the master, a Job for the workers and the Service through which they find the master.
All of them belong to the resource, so deleting it deletes them. ``status.phase`` follows the master.

Build the images, put their names into ``deployment.yaml`` and the resource, and install::

    docker build -t registry.example.com/loaddensity:1 deploy/image
    docker build -t registry.example.com/loaddensity-operator:1 deploy/k8s-operator
    kubectl apply -f deploy/k8s-operator/crd.yaml -f deploy/k8s-operator/deployment.yaml
"""

from typing import Any, Dict, Mapping, Optional

import kopf
from kubernetes import client, config

_GROUP, _VERSION, _PLURAL = "integration.automation", "v1", "loadtests"
_LABELS = {"app": "loaddensity"}
_PORT = 5557
_ACTION_FILE = "/etc/loaddensity/action.json"


@kopf.on.startup()
def connect(**_kwargs: Any) -> None:
    """Use the service account of the operator's pod, or the local configuration outside a cluster."""
    try:
        config.load_incluster_config()
    except config.ConfigException:
        config.load_kube_config()


def _labels(name: str, role: str) -> Dict[str, str]:
    return {**_LABELS, "loadtest": name, "role": role}


def _config_map(name: str, action: str) -> Dict[str, Any]:
    return {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {"name": f"{name}-action"},
        "data": {"action.json": action},
    }


def _service(name: str) -> Dict[str, Any]:
    return {
        "apiVersion": "v1",
        "kind": "Service",
        "metadata": {"name": f"{name}-master"},
        "spec": {"selector": _labels(name, "master"), "ports": [{"name": "cluster", "port": _PORT}]},
    }


def _job(name: str, role: str, spec: Mapping[str, Any]) -> Dict[str, Any]:
    """Build the Job of one role. Both run the same action file; the environment tells them apart."""
    workers = int(spec.get("workers", 1))
    pods = workers if role == "worker" else 1
    environment = {
        "HOME": "/tmp",  # nosec B108: an emptyDir of the pod
        "LOAD_DENSITY_RUNNER_MODE": role,
        "LOAD_DENSITY_MASTER_HOST": f"{name}-master",
        "LOAD_DENSITY_MASTER_PORT": str(_PORT),
        "LOAD_DENSITY_EXPECTED_WORKERS": str(workers),
    }
    container = {
        "name": role,
        "image": spec["image"],
        "args": ["loaddensity", "run", _ACTION_FILE],
        "workingDir": "/work",
        "env": [{"name": key, "value": value} for key, value in environment.items()],
        "securityContext": {
            "runAsNonRoot": True,
            "runAsUser": 10001,
            "allowPrivilegeEscalation": False,
            "readOnlyRootFilesystem": True,
            "capabilities": {"drop": ["ALL"]},
            "seccompProfile": {"type": "RuntimeDefault"},
        },
        "volumeMounts": [
            {"name": "action", "mountPath": "/etc/loaddensity", "readOnly": True},
            {"name": "work", "mountPath": "/work"},
            {"name": "tmp", "mountPath": "/tmp"},  # nosec B108
        ],
    }
    if spec.get("imagePullPolicy"):
        container["imagePullPolicy"] = spec["imagePullPolicy"]
    if spec.get("secret"):
        container["envFrom"] = [{"secretRef": {"name": spec["secret"]}}]
    return {
        "apiVersion": "batch/v1",
        "kind": "Job",
        "metadata": {"name": f"{name}-{role}", "labels": _labels(name, role)},
        "spec": {
            "parallelism": pods,
            "completions": pods,
            "backoffLimit": 0,
            "template": {
                "metadata": {"labels": _labels(name, role)},
                "spec": {
                    "restartPolicy": "Never",
                    "automountServiceAccountToken": False,
                    "enableServiceLinks": False,
                    "securityContext": {"fsGroup": 10001},
                    "containers": [container],
                    "volumes": [
                        {"name": "action", "configMap": {"name": f"{name}-action"}},
                        {"name": "work", "emptyDir": {}},
                        {"name": "tmp", "emptyDir": {}},
                    ],
                },
            },
        },
    }


def _create(create: Any, namespace: str, body: Dict[str, Any]) -> None:
    """Create ``body`` as a part of the resource being handled; it may exist from an earlier attempt."""
    kopf.adopt(body)
    try:
        create(namespace=namespace, body=body)
    except client.ApiException as error:
        if error.status != 409:
            raise


@kopf.on.create(_GROUP, _VERSION, _PLURAL)
def start_load_test(spec: Mapping[str, Any], name: str, namespace: str, patch: Any, logger: Any,
                    **_kwargs: Any) -> None:
    """Create everything that the test of a new ``LoadTest`` needs."""
    core, batch = client.CoreV1Api(), client.BatchV1Api()
    _create(core.create_namespaced_config_map, namespace, _config_map(name, spec["action"]))
    _create(core.create_namespaced_service, namespace, _service(name))
    for role in ("master", "worker"):
        _create(batch.create_namespaced_job, namespace, _job(name, role, spec))
    patch.status["phase"] = "Running"
    logger.info(f"LoadTest {namespace}/{name} started")


def _phase(status: Mapping[str, Any]) -> Optional[str]:
    """Return how the Job of a master ended, or ``None`` while it runs."""
    if status.get("succeeded"):
        return "Succeeded"
    return "Failed" if status.get("failed") else None


@kopf.on.event("batch", "v1", "jobs", labels={**_LABELS, "role": "master", "loadtest": kopf.PRESENT})
def follow_master(event: Mapping[str, Any], labels: Mapping[str, str], status: Mapping[str, Any], namespace: str,
                  **_kwargs: Any) -> None:
    """Copy the result of a test to its ``LoadTest``."""
    phase = _phase(status)
    if phase is None or event.get("type") == "DELETED":
        return
    try:
        client.CustomObjectsApi().patch_namespaced_custom_object(
            _GROUP, _VERSION, namespace, _PLURAL, labels["loadtest"], {"status": {"phase": phase}})
    except client.ApiException as error:
        if error.status != 404:  # the resource was deleted, and its Job is about to be
            raise
