import unittest
from app.first_production import public_environment

class ProductionEnvironmentTests(unittest.TestCase):
    def test_public_port(self):
        self.assertTrue(public_environment("PCC_PORT=8081"))
        for value in ("PCC_PORT=0","PCC_PORT=65536","PCC_PORT=abc","PASSWORD=secret","PCC_PORT=8081\nTOKEN=secret"):
            self.assertFalse(public_environment(value))
