import unittest
from unittest.mock import patch
from installer import proxmox_bootstrap as b

class BootstrapTests(unittest.TestCase):
    def test_all_prompt_translations(self):
        for values in b.WORDS.values():
            self.assertEqual(len(values), len(b.LANGS))
            self.assertTrue(all(values))

    def test_empty_selection_fails(self):
        with self.assertRaises(RuntimeError):
            b.choose("select", [])

    def test_invalid_selection_fails(self):
        with patch("builtins.input", return_value="0"):
            with self.assertRaises(ValueError):
                b.choose("select", ["one"])

    def test_integer_validation(self):
        with patch("builtins.input", return_value="65536"):
            with self.assertRaises(ValueError):
                b.integer("port", 0, 0, 65535)

    def test_existing_ct_transport(self):
        with patch.object(b, "run") as run:
            b.ct(123, "test", "!", "-e", b.DEST)
            run.assert_called_once_with("pct", "exec", 123, "--", "test", "!", "-e", b.DEST, capture=True)
