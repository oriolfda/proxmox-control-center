import unittest
from unittest.mock import patch
from app.image_retention import retain_images


class ImageRetentionTests(unittest.TestCase):
    def test_only_older_unused_tags_removed(self):
        ids = {tag: "sha256:" + digit * 64 for tag, digit in
               [("v1.0", "1"), ("v1.1", "2"), ("v1.2", "3"), ("v1.3", "4"), ("v1.4", "5")]}
        commands = []
        def remote(host, command, **kwargs):
            commands.append(command)
            if command.startswith("docker image inspect"):
                return ids[command.rsplit(":", 1)[1]]
            if command.startswith("docker image ls"):
                return "\n".join("example/app " + tag + " " + value for tag, value in ids.items())
            if command.startswith("docker ps"):
                return "stopped-container" if ids["v1.1"] in command else ""
            return ""
        with patch("app.image_retention.run", side_effect=remote):
            result = retain_images({}, [("example/app:v1.2", "example/app:v1.3")])
        self.assertEqual(result["removed"], ["example/app:v1.0"])
        self.assertEqual(result["skipped"], ["example/app:v1.1"])
        self.assertEqual(result["warnings"], [])
        self.assertEqual([c for c in commands if c.startswith("docker image rm")],
                         ["docker image rm --no-prune example/app:v1.0"])

    def test_missing_previous_prevents_cleanup(self):
        with patch("app.image_retention.run", side_effect=RuntimeError("missing")) as run:
            result = retain_images({}, [("example/app:v1.2", "example/app:v1.3")])
        self.assertEqual(result["removed"], [])
        self.assertEqual(result["warnings"], ["missing"])
        self.assertEqual(run.call_count, 1)

    def test_mutable_tags_skipped(self):
        with patch("app.image_retention.run") as run:
            result = retain_images({}, [("example/app:latest", "example/app:stable")])
        run.assert_not_called()
        self.assertEqual(result["removed"], [])
