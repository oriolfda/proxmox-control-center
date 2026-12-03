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
