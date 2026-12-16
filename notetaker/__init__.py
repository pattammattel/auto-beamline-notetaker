"""auto-beamline-notetaker: organized, human-friendly notes from HXN GUI activity logs and screenshots."""
from .read_log import load_config, load_log
from .build_notes import build_notes
from .render_html import render_html

__all__ = ["load_config", "load_log", "build_notes", "render_html", "make_notes"]


def make_notes(log_path, out_path=None, config_path=None, image_dirs=()):
    """
    Activity log -> HTML notebook.

    Args:
        log_path: hxn_gui_<...>.jsonl
        out_path: HTML file to write (default: notes_<log name>.html next to the log)
        config_path: settings JSON (default: notetaker/config.json)
        image_dirs: extra folders to look for screenshots by file name

    Returns:
        str path of the written notebook

    Example:
        make_notes("hxn_gui_20261215_103056.jsonl", image_dirs=["/data/users/current_user/screenshots"])
    """
    import os
    params = load_config(config_path)
    session, events = load_log(log_path)
    notes = build_notes(session, events, params)
    if out_path is None:
        base = os.path.splitext(os.path.basename(log_path))[0]
        out_path = os.path.join(os.path.dirname(os.path.abspath(log_path)), f"notes_{base}.html")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(render_html(notes, params, image_dirs))
    print(f"[NOTES] notebook -> {out_path}")
    return out_path
