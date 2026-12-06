import unittest
from app.overview_widgets import widget_catalog, import_widget, export_widget, validate_widget


class WidgetContractTests(unittest.TestCase):
    def test_roundtrip(self):
        for widget in widget_catalog():
            self.assertEqual(import_widget(export_widget(widget)), widget)

    def test_reject_executable_and_unknown_provider(self):
        widget = widget_catalog()[0]
        for patch in ({"script": "alert(1)"}, {"provider": "shell"},
                      {"schema_version": 2}, {"refresh_seconds": 0},
                      {"warning": 90, "critical": 80}, {"selection": "all"}):
            with self.assertRaises(ValueError):
                validate_widget({**widget, **patch})

    def test_selection_is_independent(self):
        widget = widget_catalog()[0]
        custom = validate_widget({**widget, "selection": ["Immich", "Immich"]})
        self.assertEqual(custom["selection"], ["Immich"])
        self.assertEqual(widget["selection"], [])

    def test_widget_zone_roundtrip(self):
        from app.overview_config import OverviewZone
        widget = widget_catalog()[0]
        zone = OverviewZone("instance-1", "widget", "apps", config={"widget": widget})
        self.assertEqual(OverviewZone.from_dict(zone.to_dict()), zone)
        with self.assertRaises(ValueError):
            OverviewZone("instance-2", "widget", "disks", config={"widget": widget})


    def test_runtime_apps_and_pressure(self):
        from app.overview_widgets import runtime_widget_rows
        apps, pressure = widget_catalog()[:2]
        feature = {"available": True}
        inventory = {"apps": [{"ct": 1, "name": "Demo", "components": [{"state": "running"}]}],
                     "resources": [{"vmid": 100, "status": "running", "cpu": .96}]}
        self.assertEqual(runtime_widget_rows(apps, inventory, feature)[0]["value"], "En execució")
        self.assertIn("Crític", runtime_widget_rows(pressure, inventory, feature)[0]["value"])
        self.assertEqual(runtime_widget_rows(apps, inventory, {"available": False})[0]["id"], "unknown")


    def test_disk_widgets_deduplicate_and_report_unknown(self):
        from app.overview_widgets import disk_widget_rows
        widget = widget_catalog()[2]
        storage = {"disks": [{"serial": "A", "devpath": "/dev/sda", "temperature": 30},
                             {"serial": "B", "devpath": "/dev/sdb"}],
                   "truenas_pools": [{"members": [{"serial": "A", "name": "sda", "temperature": 56}]}]}
        rows = disk_widget_rows(widget, storage)
        self.assertEqual(len(rows), 2)
        self.assertIn("Crític", rows[0]["value"])
        self.assertEqual(rows[1]["value"], "Desconegut")

    def test_pool_temperature_summary(self):
        from app.overview_widgets import disk_widget_rows
        widget = widget_catalog()[2]
        storage = {"truenas_pools": [{"name": "tank", "raid": "RAIDZ1", "health": "ONLINE", "usage": 28, "members": [{"serial": "A", "temperature": 25}, {"serial": "B", "temperature": 32}]}], "disks": [{"serial": "A", "temperature": 25}, {"serial": "C", "temperature": 34}]}
        rows = disk_widget_rows(widget, storage)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["temperature"], 32)
        self.assertEqual(rows[0]["usage_percent"], 28)
        self.assertEqual(rows[0]["member_count"], 2)
        self.assertEqual(disk_widget_rows({**widget, "selection": ["B"]}, storage)[0]["id"], "TrueNAS/pool/tank")


    def test_widget_i18n_preserves_runtime_comparisons(self):
        widgets = {w["id"]: w for w in widget_catalog()}
        self.assertIn("pcc.t('Latència {value} ms'", widgets["overview.internet"]["js"])
        self.assertIn("date.toLocaleString(pcc.locale)", widgets["overview.internet"]["js"])
        self.assertIn("pcc.t('Lectura')", widgets["overview.io"]["js"])
        self.assertIn("pcc.t('Projecte')", widgets["overview.deployments"]["js"])
        self.assertIn("pcc.t(v||'No verificat')", widgets["overview.deployments"]["js"])
        self.assertIn("Validat|Al dia", widgets["overview.deployments"]["js"])
        self.assertIn("r.value==='En execució'", widgets["apps.status"]["js"])
        self.assertIn("pcc.t(r.value)", widgets["apps.status"]["js"])

    def test_custom_widget_title_and_code_roundtrip(self):
        from app.overview_config import OverviewZone
        widget = next(w for w in widget_catalog() if w["id"] == "overview.internet")
        custom = {**widget, "title": "Projecte", "js": "document.body.textContent='Latència';"}
        zone = OverviewZone("custom-internet", "widget", "network", config={"widget": custom})
        restored = OverviewZone.from_dict(zone.to_dict())
        self.assertEqual(restored.config["widget"]["title"], custom["title"])
        self.assertEqual(restored.config["widget"]["js"], custom["js"])
