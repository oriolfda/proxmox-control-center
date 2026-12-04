import sqlite3
import tempfile
import unittest
from pathlib import Path
from app.npm_discovery import read_local

class NpmInventoryTests(unittest.TestCase):
    def test_soft_deleted_proxy_is_not_inventory(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "database.sqlite"
            with sqlite3.connect(path) as db:
                db.execute("CREATE TABLE proxy_host (id INTEGER, domain_names TEXT, forward_scheme TEXT, forward_host TEXT, forward_port INTEGER, enabled INTEGER, certificate_id INTEGER, is_deleted INTEGER)")
                db.executemany("INSERT INTO proxy_host VALUES (?, ?, 'http', ?, 2283, ?, 0, ?)", [(1, '["fotos.example"]', 'old', 1, 1), (2, '["fotos.example"]', 'new', 1, 0), (3, '["disabled.example"]', 'other', 0, 0)])
            self.assertEqual([row["id"] for row in read_local(path)], [2, 3])
