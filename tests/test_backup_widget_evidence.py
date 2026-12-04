import unittest
from datetime import datetime, timezone
from app.backups import scheduled_rows, external_scheduled_rows

class BackupWidgetEvidenceTests(unittest.TestCase):
    def test_p01_history_and_host_timezone(self):
        now=datetime(2026,12,4,7,46,tzinfo=timezone.utc)
        data={"timezones":{"pve":"Europe/Madrid"},"coverage":[{"vmid":200,"name":"P01","node":"pve","coverage":"Programat"}],"jobs":[{"id":"daily","vmid":"200","schedule":"03:15","storage":"backup"}],"tasks":[{"id":"200","node":"pve","status":"OK","endtime":int(datetime(2026,12,4,2,17,46,tzinfo=timezone.utc).timestamp())}]}
        self.assertEqual(scheduled_rows(data,now)[0]["status"],"OK")
    def test_external_midnight_local(self):
        now=datetime(2026,12,4,7,46,tzinfo=timezone.utc)
        external={"timezone":"Europe/Madrid","tasks":{"replications":[{"id":1,"enabled":True,"automatic":True,"schedule":"30 0 * * *","latest_success":int(datetime(2026,12,3,23,30,tzinfo=timezone.utc).timestamp())}]}}
        self.assertEqual(external_scheduled_rows(external,now)[0]["status"],"OK")
