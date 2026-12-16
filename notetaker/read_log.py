"""Read an HXN GUI activity log (.jsonl): the first line is the session, every further line is one event.

Example:
    session, events = load_log("hxn_gui_20261215_103056.jsonl")
    print(session["start"], len(events))
"""
import json
import os

DEFAULT_CONFIG = os.path.join(os.path.dirname(__file__), "config.json")


def load_config(path=None):
    """
    Args:
        path: config JSON (default: notetaker/config.json)

    Returns:
        params dict
    """
    with open(path or DEFAULT_CONFIG, encoding="utf-8") as f:
        return json.load(f)


def load_log(path):
    """
    Read the session header and the events of one activity log.

    Args:
        path: .jsonl file written by the HXN GUI (gui_activity_log.save_activity_log)

    Returns:
        (session dict, list of event dicts in time order). Lines that are not valid JSON are skipped
        with a [NOTES] message.
    """
    session, events = {}, []
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError as exc:
                print(f"[NOTES] {os.path.basename(path)} line {n} skipped: {exc}")
                continue
            if record.get("kind") == "session" and "start" in record and not session:
                session = record  # header line (has start/end); 'GUI started' events have no 'start'
            else:
                events.append(record)
    events.sort(key=lambda r: r.get("time", ""))
    print(f"[NOTES] {path}: {len(events)} events")
    return session, events
