"""auto-beamline-notetaker: organized, human-friendly notes from HXN GUI activity logs and screenshots."""
import os

from .read_log import load_config, load_log
from .build_notes import build_notes, combine_notes
from .render_html import render_html
from .collect import find_group_logs, group_of, read_header

__all__ = ["load_config", "load_log", "build_notes", "combine_notes", "render_html", "make_notes",
           "find_group_logs", "group_of", "read_header"]


def make_notes(log_paths, out_path=None, config_path=None, image_dirs=(), collect_root=None, out_dir=None,
               link_images=False, days=None):
    """
    Activity log(s) -> one HTML notebook.

    Args:
        log_paths: one log path or a list (oldest first); with collect_root, the last one is the running session
        out_path: HTML file to write
        config_path: settings JSON (default: notetaker/config.json)
        image_dirs: extra folders to look for screenshots by file name
        collect_root: top log folder: also take the other logs of the same notebook (same proposal, or same
            day for alignment / no proposal), so the notes continue across GUI restarts
        out_dir: folder for the notebook when out_path is not given; the name follows the group, e.g.
            notes_proposal_312345.html (default: next to the last log)
        link_images: link screenshots instead of embedding them (small file; images must stay where they are)
        days: with collect_root, how many days back to look (default: config "collect_days")

    Returns:
        str path of the written notebook

    Example:
        make_notes(log, collect_root="/nsls2/data/hxn/legacy/users/hxn-control-gui_log",
                   out_dir="/data/users/current_user/notes", link_images=True)
    """
    # 1. which logs
    params = load_config(config_path)
    if link_images:
        params["embed_images"] = False
    logs = [log_paths] if isinstance(log_paths, str) else list(log_paths)
    group = None
    if collect_root:
        group, logs = find_group_logs(collect_root, logs[-1], days or params["collect_days"])
    elif len(logs) > 1:
        group = group_of(read_header(logs[-1]))

    # 2. notes of each session, then one notebook
    notes = combine_notes([build_notes(*load_log(p), params) for p in logs], params, group)

    # 3. write it
    if out_path is None:
        folder = out_dir or os.path.dirname(os.path.abspath(logs[-1]))
        name = f"notes_{group['key']}.html" if group else \
            f"notes_{os.path.splitext(os.path.basename(logs[-1]))[0]}.html"
        os.makedirs(folder, exist_ok=True)
        out_path = os.path.join(folder, name)
    import datetime
    made = datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
    for path, text in ((out_path, render_html(notes, params, image_dirs, made)),
                       (out_path + ".stamp.js", f'window.notesStamp = "{made}";\n')):
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)  # a browser reloading the page never sees a half-written file
    # the stamp file tells an open page ("Live") that newer notes are there
    print(f"[NOTES] notebook -> {out_path}")
    return out_path
