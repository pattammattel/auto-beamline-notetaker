"""Which notebook a GUI session belongs to, and the other session logs of the same notebook.

One notebook continues across GUI restarts:
    user experiment with a proposal   -> notes_proposal_<number>.html   (all days of the beamtime)
    alignment / beamline time         -> notes_alignment_<YYYY-MM-DD>.html
    no proposal given (yet)           -> notes_session_<YYYY-MM-DD>.html
The group is read from the first line (session header) of each log, so it follows what the GUI saved:
if the proposal is added later in the GUI, that session moves to the proposal notebook.

Example:
    group = group_of(read_header(log))           # {"kind": "proposal", "key": "proposal_312345", ...}
    logs = find_group_logs("/nsls2/.../hxn-control-gui_log", log, days=30)
"""
import datetime
import glob
import json
import os


def read_header(path):
    """Session header (first line) of a log, or {} if it cannot be read."""
    try:
        with open(path, encoding="utf-8") as f:
            header = json.loads(f.readline())
        return header if header.get("kind") == "session" else {}
    except (OSError, ValueError):
        return {}


def group_of(header):
    """
    Notebook group of one session.

    Returns:
        {"kind": "proposal" / "alignment" / "session", "key": file-name part, "value": number or date}
    """
    date = (header.get("start") or "")[:10] or "unknown-date"
    number = str((header.get("proposal") or {}).get("proposal_num") or "").strip()
    if header.get("session_type") == "alignment":
        return {"kind": "alignment", "key": f"alignment_{date}", "value": date}
    if number:
        return {"kind": "proposal", "key": f"proposal_{number}", "value": number}
    return {"kind": "session", "key": f"session_{date}", "value": date}


def find_group_logs(root, current_log, days=30):
    """
    All logs of the same notebook as current_log, oldest first.

    Args:
        root: top log folder (holds <YYYY-MM-DD>/hxn_gui_*.jsonl)
        current_log: the log of the running GUI session (always included)
        days: only look at date folders this many days back from the current log

    Returns:
        (group dict, list of log paths)
    """
    group = group_of(read_header(current_log))
    start = (read_header(current_log).get("start") or "")[:10]
    try:
        oldest = (datetime.date.fromisoformat(start) - datetime.timedelta(days=days)).isoformat()
    except ValueError:
        oldest = ""
    found = {os.path.abspath(current_log)}
    for path in glob.glob(os.path.join(root, "*", "hxn_gui_*.jsonl")):
        folder = os.path.basename(os.path.dirname(path))
        if folder < oldest:
            continue
        if group_of(read_header(path))["key"] == group["key"]:
            found.add(os.path.abspath(path))
    logs = sorted(found, key=lambda p: read_header(p).get("start") or "")
    print(f"[NOTES] {group['key']}: {len(logs)} GUI session log(s)")
    return group, logs
