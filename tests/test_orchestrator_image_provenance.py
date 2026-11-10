"""Source revision labels are metadata, not cryptographic attestation."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]

class ImageProvenanceTests(unittest.TestCase):
    def test_revision_label(self):
        dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
        self.assertIn("ARG PCC_SOURCE_COMMIT=unknown", dockerfile)
        self.assertIn('org.opencontainers.image.revision="${PCC_SOURCE_COMMIT}"', dockerfile)

    def test_default_orchestrator_build_argument_and_isolation(self):
        compose = (ROOT / "compose.default-orchestrator.yml").read_text(encoding="utf-8")
        self.assertIn("PCC_SOURCE_COMMIT: ${PCC_SOURCE_COMMIT:-unknown}", compose)
        self.assertIn("read_only: true", compose)
        self.assertNotIn("    ports:", compose)

if __name__ == "__main__":
    unittest.main()
