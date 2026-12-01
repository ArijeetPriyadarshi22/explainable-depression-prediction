"""Release and rollback command tests without AWS or Kubernetes operations."""
import os
import subprocess
import tempfile
import unittest
from pathlib import Path


class ReleaseScriptTests(unittest.TestCase):
    def setUp(self):
        directory = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.calls = directory / "calls"
        self.repo = "111111111111.dkr.ecr.eu-central-1.amazonaws.com/xai"
        self.previous = f"{self.repo}@sha256:{'a' * 64}"
        kubectl = directory / "kubectl"
        kubectl.write_text(
            '#!/bin/sh\nprintf "%s\\n" "$*" >> "$CALLS"\n'
            'if [ "$3" = "get" ]; then printf "%s" "$PREVIOUS"; fi\n'
        )
        python = directory / "python"
        python.write_text('#!/bin/sh\nexit "$SMOKE_EXIT"\n')
        for script in (kubectl, python):
            script.chmod(0o755)
        self.environment = {
            **os.environ, "PATH": f"{directory}:{os.environ['PATH']}", "CALLS": str(self.calls),
            "PREVIOUS": self.previous, "IMAGE_REPOSITORY": self.repo,
            "API_DIGEST": f"sha256:{'b' * 64}", "WORKER_DIGEST": f"sha256:{'c' * 64}",
            "XAI_SMOKE_URL": "https://fixture.invalid", "XAI_SMOKE_TOKEN": "fixture",
            "SMOKE_EXIT": "0",
        }

    def run_release(self, **overrides):
        return subprocess.run(["bash", "deploy/staging_release.sh"],
                              env={**self.environment, **overrides}, capture_output=True, text=True)

    def test_release_updates_both_digests(self):
        self.assertEqual(self.run_release().returncode, 0)
        commands = self.calls.read_text()
        self.assertIn(f"deployment/xai-api api={self.repo}@{self.environment['API_DIGEST']}", commands)
        self.assertIn(f"deployment/xai-worker worker={self.repo}@{self.environment['WORKER_DIGEST']}", commands)
        self.assertNotIn(self.previous, commands)

    def test_failed_smoke_restores_both_digests(self):
        self.assertNotEqual(self.run_release(SMOKE_EXIT="1").returncode, 0)
        commands = self.calls.read_text()
        self.assertIn(f"deployment/xai-api api={self.previous}", commands)
        self.assertIn(f"deployment/xai-worker worker={self.previous}", commands)

    def test_invalid_digest_stops_before_touching_cluster(self):
        self.assertNotEqual(self.run_release(API_DIGEST="latest").returncode, 0)
        self.assertFalse(self.calls.exists())
