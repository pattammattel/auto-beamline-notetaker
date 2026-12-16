import base64
import hashlib
import json
import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
from notetaker import build_notes, load_config, load_log, make_notes, render_html  # noqa: E402

SAMPLE = os.path.join(ROOT, "examples", "sample_session.jsonl")
PNG_1PX = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8/5+hHgAHggJ/PchI7wAAAABJRU5ErkJggg==")


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


class NotesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.params = load_config()
        cls.session, cls.events = load_log(SAMPLE)
        cls.notes = build_notes(cls.session, cls.events, cls.params)

    def items(self, kind=None):
        return [i for s in self.notes["sections"] for i in s["items"] if kind is None or i["type"] == kind]

    def test_log_is_read_only(self):
        before = sha256(SAMPLE)
        with tempfile.TemporaryDirectory() as folder:
            make_notes(SAMPLE, os.path.join(folder, "notes.html"))
        self.assertEqual(sha256(SAMPLE), before)

    def test_sections_follow_the_work_not_the_tab_switching(self):
        titles = [s["title"] for s in self.notes["sections"]]
        self.assertEqual(titles, ["Session", "Alignment › MLL", "Sample Exchange › Auto", "Data Aquisition › Filters",
                                  "Data Aquisition › FlyScans", "Alignment › MLL", "Alignment › MLL", "Session"])
        self.assertFalse(any("opened tab" in i.get("text", "") for i in self.items()))

    def test_screenshot_button_click_and_restart_menu_not_repeated(self):
        texts = [i.get("text", "") for i in self.items("action")]
        self.assertFalse(any("Display 3" in t or "All Displays" in t or "Restart" in t for t in texts))
        self.assertEqual(len(self.items("image")), 5)

    def test_position_changes_between_snapshots(self):
        positions = self.items("positions")
        self.assertIsNone(positions[0]["changes"])  # first record of the session
        osax = [c for p in positions for c in (p["changes"] or []) if c[0] == "mllosa.osax"]
        self.assertEqual([round(c[2], 1) for c in osax], [1757.7, 2600.0, 603.5, -0.0])

    def test_failures_listed_once_with_short_numbers(self):
        attention = self.notes["summary"]["attention"]
        self.assertEqual(len(attention), 1)
        self.assertEqual(attention[0]["times"], ["10:45", "10:45", "10:57"])
        self.assertIn("373.699]", attention[0]["text"])
        self.assertFalse(any("FAILED" in i["text"] for i in self.items("status")))  # the error line says it
        self.assertEqual(len(self.items("error")), 3)

    def test_units_and_scan_plan(self):
        self.assertTrue(any("µm" in i["text"] for i in self.items("status")))
        self.assertEqual(self.notes["summary"]["scan_plans"],
                         ["fly2dpd(dets_fast, dssx,-5.0, 5.0, 50,dssy,-5.0,5.0,50,0.00500)"])

    def test_html_lines_have_ids_and_screenshots_embed_or_show_placeholder(self):
        with tempfile.TemporaryDirectory() as folder:
            name = os.path.basename(self.items("image")[0]["path"])
            with open(os.path.join(folder, name), "wb") as f:
                f.write(PNG_1PX)
            page = render_html(self.notes, self.params, image_dirs=[folder])
        notes_part = page[page.index('<main id="notebook"'):page.index("</main>")]
        ids = re.findall(r'data-item="([^"]+)"', notes_part)
        self.assertEqual(len(ids), len(self.items()))
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(page.count("data:image/png;base64,"), 1)
        self.assertEqual(page.count('class="missing-image"'), 13)
        self.assertNotRegex(page, r'(src|href)="https?://')  # works offline
        self.assertIn('data-action="images"', page)

    def test_unreadable_lines_are_skipped(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "log.jsonl")
            with open(path, "w") as f:
                f.write(json.dumps({"kind": "session", "start": "2026-12-15T10:00:00"}) + "\n")
                f.write("not json\n")
                f.write(json.dumps({"time": "2026-12-15T10:00:05", "kind": "click", "message": "clicked Go",
                                    "where": "Alignment > MLL", "widget": "pb_go"}) + "\n")
            session, events = load_log(path)
        self.assertEqual(len(events), 1)
        notes = build_notes(session, events, self.params)
        self.assertEqual(notes["sections"][0]["items"][0]["text"], "Clicked “Go”")


if __name__ == "__main__":
    unittest.main()
