import unittest
from app.image_variants import compatible_target, require_same_variant

class ImageVariantTests(unittest.TestCase):
    def test_forgejo(self):
        self.assertEqual(compatible_target("17.0.0", "17.0.2-rootless"), "17.0.2")
        self.assertEqual(compatible_target("17.0.0-rootless", "17.0.2"), "17.0.2-rootless")
        with self.assertRaises(ValueError):
            require_same_variant("17.0.0", "17.0.2-rootless")

    def test_other_variants(self):
        self.assertEqual(compatible_target("v1.2.3-alpine", "1.2.4"), "v1.2.4-alpine")
        require_same_variant("6.4.1.10545", "6.4.4.10685")
        with self.assertRaises(ValueError):
            require_same_variant("1.2.3-alpine", "1.2.4")
