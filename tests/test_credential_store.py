import json
import os
import stat
import tempfile
import unittest

from app.credential_store import (
    InvalidSecretRefError,
    MissingCredentialError,
    credential_dir,
    credential_exists,
    credential_paths,
    delete_credential,
    get_public_credential_status,
    load_credential_secret,
    make_secret_ref,
    parse_secret_ref,
    set_credential,
)


class CredentialStoreTests(unittest.TestCase):
    def test_create_resolve_replace_and_delete_credential(self):
        with tempfile.TemporaryDirectory() as root:
            ref = make_secret_ref("proxmox", "api-token")
            first_secret = "DO_NOT_LEAK_FIRST_SECRET"
            second_secret = "DO_NOT_LEAK_SECOND_SECRET"

            created = set_credential(
                ref,
                {"token_secret": first_secret},
                kind="proxmox-api-token",
                validation_status="valid",
                validated_at=100,
                root=root,
            )

            self.assertTrue(created["configured"])
            self.assertEqual(
                load_credential_secret(ref, root=root)["token_secret"],
                first_secret,
            )

            replaced = set_credential(
                ref,
                {"token_secret": second_secret},
                kind="proxmox-api-token",
                validation_status="valid",
                validated_at=200,
                root=root,
            )

            self.assertEqual(replaced["validation_status"], "valid")
            self.assertEqual(
                load_credential_secret(ref, root=root)["token_secret"],
                second_secret,
            )

            public_json = json.dumps(
                get_public_credential_status(ref, root=root),
                sort_keys=True,
            )
            self.assertNotIn(first_secret, public_json)
            self.assertNotIn(second_secret, public_json)

            self.assertTrue(delete_credential(ref, root=root))
            self.assertFalse(credential_exists(ref, root=root))

    def test_missing_and_invalid_secret_ref(self):
        with tempfile.TemporaryDirectory() as root:
            ref = make_secret_ref("proxmox", "api-token")

            with self.assertRaises(MissingCredentialError):
                load_credential_secret(ref, root=root)

            with self.assertRaises(InvalidSecretRefError):
                parse_secret_ref("../../not-valid")

    def test_permissions_are_restrictive(self):
        with tempfile.TemporaryDirectory() as root:
            ref = make_secret_ref("proxmox", "api-token")
            set_credential(
                ref,
                {"token_secret": "DO_NOT_LEAK_PERMISSIONS_SECRET"},
                kind="proxmox-api-token",
                validation_status="valid",
                root=root,
            )

            paths = credential_paths(ref, root=root)
            directory_mode = stat.S_IMODE(
                os.stat(credential_dir(ref, root=root)).st_mode
            )
            metadata_mode = stat.S_IMODE(os.stat(paths["metadata"]).st_mode)
            secret_mode = stat.S_IMODE(os.stat(paths["secret"]).st_mode)

            self.assertEqual(directory_mode, 0o700)
            self.assertEqual(metadata_mode, 0o600)
            self.assertEqual(secret_mode, 0o600)

    def test_persistence_between_instances(self):
        with tempfile.TemporaryDirectory() as root:
            ref = make_secret_ref("proxmox", "api-token")
            set_credential(
                ref,
                {"token_secret": "DO_NOT_LEAK_PERSISTED_SECRET"},
                kind="proxmox-api-token",
                validation_status="valid",
                root=root,
            )

            self.assertEqual(
                load_credential_secret(ref, root=root)["token_secret"],
                "DO_NOT_LEAK_PERSISTED_SECRET",
            )


if __name__ == "__main__":
    unittest.main()
