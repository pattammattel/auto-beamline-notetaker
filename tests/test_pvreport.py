import datetime
import json
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pvreport import demo_data, load_config, make_report, read_csv, render_report, report_pvs, summarize, write_csv  # noqa: E402
from pvreport.get_data import archiver_http_url  # noqa: E402
from pvreport.render_report import downsample  # noqa: E402

T0 = datetime.datetime(2026, 12, 1)
DAY = datetime.timedelta(days=1)


class PvReportTests(unittest.TestCase):
    def test_value_before_the_period_holds_and_mean_is_time_weighted(self):
        points = [(T0 - DAY, 10.0), (T0 + 3 * DAY, 20.0)]  # 10 for 3 days, then 20 for 1 day
        stats = summarize(points, T0, T0 + 4 * DAY)
        self.assertEqual((stats["min"], stats["max"], stats["last"]), (10.0, 20.0, 20.0))
        self.assertAlmostEqual(stats["mean"], 12.5)

    def test_change_per_day_since_the_last_refill(self):
        # LN2 level: -1 %/day, refilled to 75 % on day 5, then -0.5 %/day
        points = [(T0 + i * DAY / 4, 50 - i / 4) for i in range(20)]
        points += [(T0 + 5 * DAY + i * DAY / 4, 75 - 0.5 * i / 4) for i in range(20)]
        stats = summarize(points, T0, T0 + 10 * DAY, rate=True)
        self.assertAlmostEqual(stats["per_day"], -0.5)
        self.assertIsNone(summarize(points, T0, T0 + 10 * DAY)["per_day"])

    def test_downsample_keeps_a_short_spike(self):
        points = [(T0 + datetime.timedelta(seconds=s), 1.0) for s in range(0, 86400, 10)]
        points[4000] = (points[4000][0], 50.0)
        small = downsample(points, T0, T0 + DAY, 100)
        self.assertLess(len(small), 400)
        self.assertEqual(max(v for _, v in small), 50.0)

    def test_csv_round_trip(self):
        data = {"XF:03IDC-VA{ES:1-TCG:1}P-I": [(T0, 0.25), (T0 + DAY, 0.75)]}
        with tempfile.TemporaryDirectory() as folder:
            path = write_csv(os.path.join(folder, "pv.csv"), data)
            self.assertEqual(read_csv(path), data)

    def test_css_archiver_address_works_with_arvpyf(self):
        self.assertEqual(archiver_http_url("pbraw://epics-services-hxn.nsls2.bnl.local:10368/retrieval"),
                         "http://epics-services-hxn.nsls2.bnl.local:10368")

    def test_own_settings_file_gets_its_file_name_and_is_in_the_page(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "cryo_project.json")
            with open(path, "w", encoding="utf-8") as f:
                f.write('{"groups": [{"title": "Cryo", "pvs": [{"label": "LN2", "pv": "ADD-PV-NAME-HERE"}]}]}')
            params = load_config(path)
        self.assertEqual(params["name"], "cryo_project")
        page = render_report(params, {}, T0, T0 + DAY, source="demo")
        self.assertIn('id="report-config"', page)
        self.assertIn('data-tab="settings"', page)

    def test_report_goes_to_the_report_folder_of_the_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "cryo.json")
            out = os.path.join(folder, "reports", "cryo")
            with open(path, "w", encoding="utf-8") as f:
                json.dump({"report_folder": out, "groups": [{"title": "Cryo", "pvs": [
                    {"label": "Beam", "pv": "SR:C03-BI{DCCT:1}I:Real-I", "unit": "mA"}]}]}, f)
            written = make_report("2026-12-01", "2026-12-02", config_path=path, demo=True)
            self.assertEqual(written, os.path.join(out, "pv_report_cryo_20261201_20261202.html"))
            self.assertTrue(os.path.exists(written))

    def test_app_makes_the_report_from_the_settings_of_the_page(self):
        import threading
        import time
        import urllib.request
        from pvreport import app
        server = app.serve(0, open_browser=False)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}"
        try:
            with tempfile.TemporaryDirectory() as folder:
                settings = {"name": "App test", "report_folder": folder, "groups": [{"title": "Beam", "pvs": [
                    {"label": "Beam current", "pv": "SR:C03-BI{DCCT:1}I:Real-I", "unit": "mA"}]}]}

                def post(body):
                    req = urllib.request.Request(url + "/make", json.dumps(body).encode(),
                                                 {"Content-Type": "application/json"})
                    return json.load(urllib.request.urlopen(req))

                self.assertFalse(post({"settings": settings, "from": "2026-12-14", "to": "2026-12-01",
                                       "source": "demo"})["ok"])
                self.assertTrue(post({"settings": settings, "from": "2026-12-01", "to": "2026-12-14",
                                      "source": "demo"})["ok"])
                for _ in range(100):
                    state = json.load(urllib.request.urlopen(url + "/status"))
                    if not state["running"]:
                        break
                    time.sleep(0.1)
                self.assertEqual(state["error"], "")
                self.assertEqual(state["path"], os.path.join(folder, "pv_report_app_test_20261201_20261215.html"))
                self.assertTrue(os.path.exists(state["path"]))
                page = urllib.request.urlopen(url + "/report").read().decode()
                self.assertIn("Dec 1 - 14, 2026", page)
        finally:
            server.shutdown()
            server.server_close()

    def test_placeholder_pv_names_are_not_read(self):
        params = load_config()
        self.assertNotIn("ADD-PV-NAME-HERE", report_pvs(params))
        self.assertIn("", [i["pv"] for g in params["groups"] for i in g["pvs"]])

    def test_page_works_offline_one_page_per_group_and_unset_pvs_listed(self):
        params = load_config()
        page = render_report(params, demo_data(params, T0, T0 + 14 * DAY), T0, T0 + 14 * DAY, source="demo")
        self.assertEqual(page.count('<section class="page'), len(params["groups"]) + 1)
        self.assertNotRegex(page, r'(src|href)="https?://')
        self.assertIn("DEMO DATA", page)
        self.assertIn("PV names still missing", page)
        self.assertEqual(len(re.findall(r'class="curve"', page)),
                         sum(1 for g in params["groups"] for i in g["pvs"] if i.get("pv")))


if __name__ == "__main__":
    unittest.main()
