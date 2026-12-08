import unittest
import json
from app.speedtest_results import parse_speedtest_line


class SpeedtestResultsTests(unittest.TestCase):
    def test_progress(self):
        result = parse_speedtest_line(json.dumps({"type": "download", "download": {"bandwidth": 12500000, "progress": .42}, "ping": {"latency": 12.5}}))
        self.assertEqual(result["current_mbps"], 100)
        self.assertEqual(result["progress"], 42)
        self.assertEqual(result["ping_ms"], 12.5)

    def test_final_result(self):
        result = parse_speedtest_line(json.dumps({"type": "result", "download": {"bandwidth": 62500000}, "upload": {"bandwidth": 25000000}, "ping": {"latency": 8, "jitter": 1.2}}))
        self.assertEqual(result["download_mbps"], 500)
        self.assertEqual(result["upload_mbps"], 200)
        self.assertEqual(result["ping_ms"], 8)

    def test_invalid_result(self):
        self.assertEqual(parse_speedtest_line("not json"), {})
        result = parse_speedtest_line('{"type":"result","download":{"bandwidth":-1},"upload":{"bandwidth":null}}')
        self.assertNotIn("download_mbps", result)
        self.assertNotIn("upload_mbps", result)
