"""Command line: python -m notetaker <log.jsonl> [-o notes.html] [--image-dir DIR ...] [--config FILE]"""
import argparse

from . import make_notes


def main():
    parser = argparse.ArgumentParser(prog="python -m notetaker",
                                     description="Beamline notes (HTML notebook) from an HXN GUI activity log.")
    parser.add_argument("log", help="activity log, e.g. hxn_gui_20261215_103056.jsonl")
    parser.add_argument("-o", "--out", help="HTML file to write (default: notes_<log name>.html next to the log)")
    parser.add_argument("--image-dir", action="append", default=[],
                        help="extra folder to look for screenshots by file name (can be repeated)")
    parser.add_argument("--config", help="settings JSON (default: notetaker/config.json)")
    args = parser.parse_args()
    make_notes(args.log, args.out, args.config, args.image_dir)


if __name__ == "__main__":
    main()
