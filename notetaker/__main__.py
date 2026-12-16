"""Command line:
    python -m notetaker <log.jsonl> [-o notes.html] [--image-dir DIR ...] [--config FILE]
    python -m notetaker <current log> --collect <log root> --out-dir <folder> [--link-images]
"""
import argparse

from . import make_notes


def main():
    parser = argparse.ArgumentParser(prog="python -m notetaker",
                                     description="Beamline notes (HTML notebook) from HXN GUI activity logs.")
    parser.add_argument("logs", nargs="+", help="activity log(s), e.g. hxn_gui_20261215_103056.jsonl")
    parser.add_argument("-o", "--out", help="HTML file to write (default: notes_<name>.html next to the log)")
    parser.add_argument("--out-dir", help="folder for the notebook; the file is named after the proposal / day")
    parser.add_argument("--collect", metavar="LOG_ROOT",
                        help="also take the other logs of the same proposal (or day) from this top log folder")
    parser.add_argument("--days", type=int, help="with --collect: how many days back (default: config)")
    parser.add_argument("--link-images", action="store_true",
                        help="link screenshots instead of embedding them (smaller file)")
    parser.add_argument("--image-dir", action="append", default=[],
                        help="extra folder to look for screenshots by file name (can be repeated)")
    parser.add_argument("--config", help="settings JSON (default: notetaker/config.json)")
    args = parser.parse_args()
    make_notes(args.logs, args.out, args.config, args.image_dir, args.collect, args.out_dir, args.link_images,
               args.days)


if __name__ == "__main__":
    main()
