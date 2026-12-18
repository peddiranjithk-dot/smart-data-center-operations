import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import analyzer  # noqa: E402


def reading(temp=24, hum=45, cpu=50, it=5.0, cool=2.0):
    return {"temperature": temp, "humidity": hum, "cpu_load": cpu,
            "it_power_kw": it, "cooling_power_kw": cool}


class AnalyzerTests(unittest.TestCase):
    def test_pue(self):
        self.assertAlmostEqual(analyzer.calc_pue(5.0, 2.0), (5 + 2 + 0.4) / 5, places=3)
        self.assertIsNone(analyzer.calc_pue(0, 1))

    def test_normal_reading_has_no_alerts(self):
        self.assertEqual(analyzer.evaluate_reading(reading()), [])

    def test_temperature_alerts(self):
        self.assertEqual(analyzer.evaluate_reading(reading(temp=28))[0][0], "warning")
        self.assertEqual(analyzer.evaluate_reading(reading(temp=33))[0][0], "critical")

    def test_forecast_rising(self):
        f = analyzer.predict_next_temperature([20, 21, 22, 23, 24], horizon=5)
        self.assertAlmostEqual(f, 29.0, places=1)
        self.assertIsNone(analyzer.predict_next_temperature([20, 21]))

    def test_recommendation(self):
        self.assertIn("Inspect", analyzer.recommend_action(reading(temp=35)))
        self.assertEqual(analyzer.recommend_action(reading()), "Operating normally.")


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self.tmp.close()
        os.environ["SDC_DB"] = self.tmp.name
        import importlib
        import database
        self.db = importlib.reload(database)
        self.db.init_db()

    def tearDown(self):
        os.unlink(self.tmp.name)

    def test_alert_dedupe_and_resolve(self):
        self.assertTrue(self.db.add_alert(1, "warning", "High temperature detected"))
        self.assertFalse(self.db.add_alert(1, "warning", "High temperature detected"))
        alert_id = self.db.list_alerts()[0]["id"]
        self.assertTrue(self.db.resolve_alert(alert_id))
        self.assertEqual(self.db.list_alerts(), [])

    def test_reading_roundtrip(self):
        self.db.save_reading(1, reading())
        self.assertEqual(len(self.db.history(1)), 1)
        self.assertEqual(self.db.latest_readings()[0]["temperature"], 24)


if __name__ == "__main__":
    unittest.main()
