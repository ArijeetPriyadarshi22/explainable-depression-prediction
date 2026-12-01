"""Roll out the synthetic staging overlay to an explicitly selected kind cluster."""
import argparse
import json
import os
import secrets
import socket
import subprocess
import sys
import time
from urllib.request import urlopen

import yaml


def verify(context):
    if not context.startswith("kind-"):
        raise ValueError("This check requires an explicitly selected kind context")
    base = ["kubectl", "--context", context]
    namespace = "xai-stage"

    def run(*args, **kwargs):
        return subprocess.run(base + list(args), text=True, capture_output=True, check=True, **kwargs).stdout

    run("apply", "-f", "deploy/k8s/local/namespace.yaml")
    password = secrets.token_urlsafe(24)
    token = secrets.token_urlsafe(24)
    dsn = f"postgresql://xai:{password}@postgres:5432/xai"
    items = {
        "xai-postgres-secrets": {"password": password},
        "xai-worker-secrets": {"database-url": dsn},
        "xai-api-secrets": {"database-url": dsn, "api-tokens": json.dumps({token: "local-fixture"})},
    }
    # Keep generated secrets on stdin and off the command line.
    for name, data in items.items():
        doc = dict(apiVersion="v1", kind="Secret", metadata={"name": name}, stringData=data)
        run("-n", namespace, "create", "-f", "-", input=json.dumps(doc))

    run("apply", "--dry-run=server", "-k", "deploy/k8s/local")
    objects = list(yaml.safe_load_all(run("kustomize", "deploy/k8s/local")))

    def apply(kinds):
        items = [obj for obj in objects if obj["kind"] in kinds]
        run("apply", "-f", "-", input=json.dumps(dict(apiVersion="v1", kind="List", items=items)))

    start = time.monotonic()
    apply({"ServiceAccount", "Role", "RoleBinding", "StatefulSet", "Service"})
    run("-n", namespace, "rollout", "status", "statefulset/postgres", "--timeout=180s")
    apply({"Job"})
    run("-n", namespace, "wait", "job/xai-migrate", "--for=condition=complete", "--timeout=180s")
    migration_seconds = time.monotonic() - start
    rollout_start = time.monotonic()
    apply({"Deployment"})
    for name in ("xai-api", "xai-worker"):
        run("-n", namespace, "rollout", "status", f"deployment/{name}", "--timeout=180s")
    rollout_seconds = time.monotonic() - rollout_start

    checks = [
        ("xai-deployer", namespace, "patch", "deployment/xai-api", True),
        ("xai-deployer", namespace, "patch", "deployment/xai-worker", True),
        ("xai-deployer", namespace, "patch", "deployment/unrelated", False),
        ("xai-deployer", namespace, "get", "secrets", False),
        ("xai-deployer", "default", "patch", "deployment/xai-api", False),
        ("xai-runtime", namespace, "get", "secrets", False),
        ("xai-runtime", namespace, "list", "pods", False),
    ]
    for sa, scope, verb, resource, allowed in checks:
        check = subprocess.run(base + [
            "-n", scope, "auth", "can-i", verb, resource,
            f"--as=system:serviceaccount:{namespace}:{sa}",
        ], text=True, capture_output=True)
        assert check.stdout.strip() == ("yes" if allowed else "no"), check.stdout

    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    url = f"http://127.0.0.1:{port}"
    forward = subprocess.Popen(base + [
        "-n", namespace, "port-forward", "service/xai-api", f"{port}:8000", "--address", "127.0.0.1",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        until = time.monotonic() + 15
        while True:
            try:
                with urlopen(f"{url}/readyz", timeout=1):
                    break
            except OSError:
                if time.monotonic() > until:
                    raise
                time.sleep(0.25)
        smoke = subprocess.check_output(
            [sys.executable, "scripts/check_staging.py", "--count", "6"],
            env={**os.environ, "XAI_SMOKE_URL": url, "XAI_SMOKE_TOKEN": token}, text=True,
        )
    finally:
        forward.terminate()
        forward.wait(timeout=5)

    deployments = json.loads(run("-n", namespace, "get", "deployment", "-o", "json"))
    readiness = {
        d["metadata"]["name"]: d["status"].get("readyReplicas", 0) for d in deployments["items"]
    }
    api = json.loads(run("version", "-o", "json"))["serverVersion"]["gitVersion"]
    pods = json.loads(run("-n", namespace, "get", "pods", "-o", "json"))["items"]
    restarts = sum(container["restartCount"] for pod in pods
                   for container in pod["status"].get("containerStatuses", []))
    assert restarts == 0
    sizes = {}
    for image in ("xai-api:local", "xai-worker:local"):
        details = subprocess.check_output(["docker", "image", "inspect", image], text=True)
        selected = json.loads(details)[0]
        sizes[image] = dict(size_bytes=selected["Size"], image_id=selected["Id"])
    return dict(mode="local Kubernetes kind, synthetic tools and provider", kubernetes=api, images=sizes,
                ready_replicas=readiness, migration_seconds=migration_seconds,
                pod_restarts=restarts, rollout_seconds=rollout_seconds, rbac=dict(checked=len(checks), expected=len(checks)),
                load=json.loads(smoke))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--context", required=True)
    print(json.dumps(verify(parser.parse_args().context), indent=2))
