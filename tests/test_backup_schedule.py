import unittest
from datetime import datetime, timezone
from app.backups import previous_schedule, previous_cron, external_scheduled_rows
class ScheduleTests(unittest.TestCase):
    def test_monthly(self):
        now=datetime(2026,12,4,8,tzinfo=timezone.utc)
        self.assertEqual(previous_schedule("*-*-15 03:15",now),int(datetime(2026,11,15,3,15,tzinfo=timezone.utc).timestamp()))
        self.assertEqual(previous_cron("15 3 1 * *",now),int(datetime(2026,12,1,3,15,tzinfo=timezone.utc).timestamp()))
    def test_external_unknown(self):
        now=datetime(2026,12,4,8,tzinfo=timezone.utc)
        rows=external_scheduled_rows({"tasks":{"snapshots":[{"id":1,"enabled":True,"automatic":True,"schedule":"0 3 * * *"}]}},now)
        self.assertEqual(rows[0]["status"],"Desconegut")
