import json
import os
import re
import sys
import tempfile
import unittest

ROOT = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, ROOT)
from notetaker import find_group_logs, make_notes  # noqa: E402

PROPOSAL = {"proposal_num": "312345", "title": "Battery cathode imaging", "pi": "Doe"}


def write_log(root, start, proposal=None, session_type="user", clicks=1):
    """A small log: header + some clicks and a screenshot, in <root>/<date>/hxn_gui_<stamp>.jsonl."""
    stamp = start.replace("-", "").replace(":", "").replace("T", "_")
    folder = os.path.join(root, start[:10])
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"hxn_gui_{stamp}.jsonl")
    header = {"kind": "session", "start": start, "end": start[:11] + "23:00:00",
              "proposal": proposal or {"proposal_num": ""}, "session_type": session_type}
    events = [{"time": f"{start[:11]}{10 + k:02d}:00:00", "kind": "click", "message": f"clicked Step {k}",
               "where": "Alignment > MLL", "widget": f"pb_step_{k}"} for k in range(clicks)]
    events.append({"time": f"{start[:11]}{10 + clicks:02d}:00:00", "kind": "screenshot", "display": None,
                   "message": "Screenshot", "path": os.path.join(root, "shot.png")})
    with open(path, "w") as f:
        for record in [header] + events:
            f.write(json.dumps(record) + "\n")
    return path


class CollectTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = os.path.join(self.tmp.name, "logs")
        self.out = os.path.join(self.tmp.name, "notes")
        os.makedirs(self.root)
        open(os.path.join(self.root, "shot.png"), "wb").close()
        self.p1 = write_log(self.root, "2026-12-15T09:00:00", PROPOSAL)
        self.p2 = write_log(self.root, "2026-12-15T14:00:00", PROPOSAL, clicks=2)
        self.align = write_log(self.root, "2026-12-16T08:00:00", PROPOSAL, session_type="alignment")
        self.none = write_log(self.root, "2026-12-16T08:30:00")
        self.p3 = write_log(self.root, "2026-12-16T09:00:00", PROPOSAL)

    def html(self, path):
        with open(path, encoding="utf-8") as f:
            return f.read()

    def item_ids(self, path):
        page = self.html(path)
        return re.findall(r'data-item="([^"]+)"', page[page.index('<main id="notebook"'):page.index("</main>")])

    def test_proposal_notebook_continues_over_restarts_and_days(self):
        group, logs = find_group_logs(self.root, self.p3)
        self.assertEqual(group["key"], "proposal_312345")
        self.assertEqual(logs, [os.path.abspath(p) for p in (self.p1, self.p2, self.p3)])

        path = make_notes(self.p3, collect_root=self.root, out_dir=self.out, link_images=True)
        self.assertEqual(os.path.basename(path), "notes_proposal_312345.html")
        page = self.html(path)
        self.assertIn("<title>Proposal 312345 · Battery cathode imaging — Tuesday 15 December 2026 – "
                      "Wednesday 16 December 2026</title>", page)
        self.assertEqual(page.count('class="cell auto gui-session"'), 3)
        self.assertIn('data-id="proposal_312345"', page)
        main = page[page.index('<main id="notebook"'):page.index("</main>")]
        items = re.findall(r'data-item="([^"]+)"', main)
        self.assertEqual(len(items), len(set(items)))
        self.assertIn("20261215T140000-s2-1", items)  # stable: session start + section + line

    def test_ids_do_not_change_when_a_later_session_is_added(self):
        os.remove(self.p3)
        first = self.item_ids(make_notes(self.p2, collect_root=self.root, out_dir=self.out))
        self.p3 = write_log(self.root, "2026-12-16T09:00:00", PROPOSAL)
        later = self.item_ids(make_notes(self.p3, collect_root=self.root, out_dir=self.out))
        self.assertEqual(later[:len(first)], first)
        self.assertGreater(len(later), len(first))

    def test_alignment_and_no_proposal_get_their_own_day_notebooks(self):
        align = make_notes(self.align, collect_root=self.root, out_dir=self.out)
        self.assertEqual(os.path.basename(align), "notes_alignment_2026-12-16.html")
        self.assertIn("<title>Alignment / maintenance / beamline time — Wednesday 16 December 2026</title>", self.html(align))
        none = make_notes(self.none, collect_root=self.root, out_dir=self.out)
        self.assertEqual(os.path.basename(none), "notes_session_2026-12-16.html")

    def test_linked_images_are_not_embedded(self):
        page = self.html(make_notes(self.p3, collect_root=self.root, out_dir=self.out, link_images=True))
        self.assertIn('src="file://', page)
        self.assertNotIn("data:image/png;base64,", page[page.index('<main id="notebook"'):])


if __name__ == "__main__":
    unittest.main()
