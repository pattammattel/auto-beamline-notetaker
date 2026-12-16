"""Turn activity-log events into notes: sections of short, readable items, plus a session summary.

Rules (no AI): tab switches are not listed (only the area worked in matters); duplicate screenshot clicks
and the 'menu: Restart' click are dropped; a new section starts when the user works in another GUI area or
after a pause longer than gap_minutes. Motor snapshots list what changed since the previous snapshot.

Note item types (dicts with "type" and "time"):
    action      {"text"}                       a click or a value the user set
    status      {"text", "level"}              a GUI message; level "ok", "warn" or "info"
    code        {"label", "code"}              e.g. a scan plan
    plot        {"text", "result", "figures"}  an XRF plot / fit, with the figures it saved
    positions   {"trigger", "changes", "groups", "screenshot"}
    image       {"label", "path"}
    error       {"text", "traceback"}
    session     {"text"}
    comment     {"text"}

Example:
    session, events = load_log("hxn_gui_20261215_103056.jsonl")
    notes = build_notes(session, events, load_config())
"""
import datetime
import re


def parse_time(text):
    return datetime.datetime.fromisoformat(text) if text else None


def tidy(text, params):
    """Units as people write them (um -> µm) and long float noise shortened (373.69900000000007 -> 373.699)."""
    for old, new in params["unit_replacements"].items():
        text = text.replace(old, new)
    return re.sub(r"-?\d+\.\d{7,}", lambda m: f"{float(m.group()):.4f}".rstrip("0").rstrip("."), text)


def drop_repeated_failures(items):
    """A 'FAILED' status line followed by an error saying the same thing at the same time: keep the error only."""
    errors = {(i["time"], i["text"]) for i in items if i["type"] == "error"}
    keep = []
    for i in items:
        if i["type"] == "status" and i["level"] == "warn":
            detail = i["text"].split(": ", 1)[-1]
            if any(t == i["time"] and detail in text for t, text in errors):
                continue
        keep.append(i)
    return keep


def area_of(event):
    """Top GUI tab of an event, e.g. 'Alignment' for where='Alignment > MLL' ('' if unknown)."""
    return (event.get("where") or "").split(" > ")[0].strip()


def position_changes(old, new, threshold):
    """
    Motors / readings that changed between two snapshots.

    Args:
        old, new: {device: {motor: value or None}}
        threshold: smallest change to list

    Returns:
        list of (name, old value, new value), name like "mllosa.osax"
    """
    changes = []
    for group, motors in new.items():
        for motor, value in motors.items():
            before = (old.get(group) or {}).get(motor)
            if isinstance(value, (int, float)) and isinstance(before, (int, float)) \
                    and abs(value - before) > threshold:
                changes.append((f"{group}.{motor}", before, value))
    return changes


def event_to_item(event, params, last_positions):
    """
    One note item for one event (None for events that are not listed).

    Args:
        event: activity-log event
        params: settings
        last_positions: previous positions dict (for the 'changed' list), or None

    Returns:
        item dict or None
    """
    kind, message, time = event.get("kind"), tidy(event.get("message", ""), params), event.get("time")
    if kind == "click":
        label = message[len("clicked "):] if message.startswith("clicked ") else message
        return {"type": "action", "time": time, "text": f"Clicked “{label}”"}
    if kind == "value":
        if event.get("widget") in params["scan_plan_widgets"]:
            return {"type": "code", "time": time, "label": "Scan plan set", "code": event.get("value", "")}
        return {"type": "action", "time": time, "text": f"Set {message}"}
    if kind == "status":
        level = "warn" if ("FAILED" in message or "refused" in message) else \
            "ok" if any(w in message for w in ("reached", "confirmed")) else "info"
        return {"type": "status", "time": time, "text": message, "level": level}
    if kind == "positions":
        changes = position_changes(last_positions, event.get("positions", {}),
                                   params["change_threshold"]) if last_positions else None
        return {"type": "positions", "time": time, "trigger": tidy(event.get("trigger", ""), params),
                "changes": changes, "groups": event.get("positions", {}), "screenshot": event.get("screenshot")}
    if kind == "screenshot":
        display = event.get("display")
        label = "Screenshot of all displays" if display is None else f"Screenshot of display {display}"
        return {"type": "image", "time": time, "label": label, "path": event.get("path")}
    if kind in ("error", "uncaught"):
        return {"type": "error", "time": time, "text": message, "traceback": event.get("traceback", "")}
    if kind == "warning":
        return {"type": "status", "time": time, "text": f"Warning: {message}", "level": "warn"}
    if kind == "session":
        return {"type": "session", "time": time, "text": message}
    if kind == "comment":
        return {"type": "comment", "time": time, "text": event.get("comment", message)}
    if kind == "scan":
        return {"type": "code", "time": time, "label": "Scan started", "code": message}
    if kind == "plot":
        return {"type": "plot", "time": time, "text": message, "result": event.get("result") or {},
                "figures": event.get("figures") or []}
    if kind == "proposal":
        return {"type": "status", "time": time, "text": message, "level": "info"}
    return None


def is_duplicate(event, previous, params):
    """Screenshot-button clicks right after their screenshot entry, and the Restart menu click."""
    if event.get("kind") != "click":
        return False
    widget = event.get("widget") or ""
    if previous and previous.get("kind") == "screenshot" and previous.get("time") == event.get("time") \
            and any(widget.startswith(p) for p in params["screenshot_buttons"]):
        return True
    return event.get("message") in ("menu: Restart", "menu: Close Application", "menu: Exit")


def new_section(area, event):
    return {"area": area or "General", "places": {}, "start": event.get("time"), "end": event.get("time"),
            "items": []}


def section_title(section):
    """'Alignment › MLL' using the GUI place used most in the section ('Session' for start/restart only)."""
    if all(i["type"] == "session" for i in section["items"]):
        section["area"] = "Session"
        return "Session"
    places = sorted(section["places"].items(), key=lambda kv: (" > " not in kv[0], -kv[1]))  # specific first
    if places and " > " in places[0][0]:
        return " › ".join(places[0][0].split(" > ")[:2])
    return section["area"]


def section_headline(section):
    """Short summary, e.g. '3 motor moves · 1 error · 2 screenshots'."""
    items = section["items"]
    counts = [
        (sum(1 for i in items if i["type"] == "status" and "moved" in i["text"]), "motor move"),
        (sum(1 for i in items if i["type"] == "positions"), "position record"),
        (sum(1 for i in items if i["type"] == "code"), "scan plan"),
        (sum(1 for i in items if i["type"] == "plot"), "XRF plot"),
        (sum(1 for i in items if i["type"] == "image") + sum(1 for i in items if i.get("screenshot")),
         "screenshot"),
        (sum(1 for i in items if i["type"] == "error"), "error"),
    ]
    return " · ".join(f"{n} {word}{'s' if n > 1 else ''}" for n, word in counts if n)


def summarize(session, events, sections):
    """Session facts and the list of things that need attention (errors, failed moves)."""
    start, end = parse_time(session.get("start")), parse_time(session.get("end"))
    if not start and events:
        start, end = parse_time(events[0].get("time")), parse_time(events[-1].get("time"))
    items = [i for s in sections for i in s["items"]]
    attention = {}
    for n, section in enumerate(sections, start=1):  # same numbering as the page (render_html)
        for k, i in enumerate(section["items"], start=1):
            if i["type"] != "error" and not (i["type"] == "status" and i["level"] == "warn"):
                continue
            entry = attention.setdefault(i["text"], {"text": i["text"], "times": [], "where": []})
            entry["times"].append(i["time"][11:19])
            entry["where"].append(f"s{n}-{k}")
    return {
        "date": start.strftime("%A %d %B %Y") if start else "",
        "start": start.strftime("%H:%M") if start else "",
        "end": end.strftime("%H:%M") if end else "",
        "duration": str(end - start)[:-3] if start and end else "",
        "minutes": int((end - start).total_seconds() // 60) if start and end else 0,
        "day": start.strftime("%d %b") if start else "",
        "stamp": start.strftime("%Y%m%dT%H%M%S") if start else "",
        "user": session.get("login_user", ""), "host": session.get("host", ""),
        "microscope": session.get("microscope", ""),
        "proposal": {k: v for k, v in (session.get("proposal") or {}).items() if v},
        "session_type": session.get("session_type", ""),
        "operator": session.get("operator", ""),
        "areas": list(dict.fromkeys(s["area"] for s in sections if s["area"] not in ("General", "Session"))),
        "counts": {
            "motor moves": sum(1 for i in items if i["type"] == "status" and "moved" in i["text"]),
            "position records": sum(1 for i in items if i["type"] == "positions"),
            "screenshots": sum(1 for i in items if i["type"] == "image") +
                           sum(1 for i in items if i.get("screenshot")),
            "scan plans": sum(1 for i in items if i["type"] == "code"),
            "XRF plots": sum(1 for i in items if i["type"] == "plot"),
            "errors": sum(1 for i in items if i["type"] == "error"),
        },
        "attention": list(attention.values()),
        "scan_plans": [i["code"] for i in items if i["type"] == "code"],
    }


def combine_notes(notes_list, params, group=None):
    """
    One notebook from several GUI sessions (e.g. all sessions of a proposal).

    Args:
        notes_list: build_notes() results, oldest first
        params: settings
        group: from collect.group_of() (None for a single log)

    Returns:
        {"title", "id", "summary", "sessions": [notes, ...]}; the summary adds up the sessions
    """
    sums = [n["summary"] for n in notes_list]
    multi_day = len({s["date"] for s in sums}) > 1
    proposal = {}
    for s in sums:  # the latest non-empty value wins (the proposal may be added later in the GUI)
        proposal.update({k: v for k, v in s["proposal"].items() if v})
    attention = {}
    for s in sums:
        for a in s["attention"]:
            entry = attention.setdefault(a["text"], {"text": a["text"], "times": [], "where": []})
            entry["times"] += [f"{s['day']} {t}" if multi_day else t for t in a["times"]]
            entry["where"] += [f"{s['stamp']}-{w}" for w in a.get("where", [])]
    counts = {}
    for s in sums:
        for k, v in s["counts"].items():
            counts[k] = counts.get(k, 0) + v
    total = sum(s["minutes"] for s in sums)
    first, last = sums[0], sums[-1]
    summary = {
        "date": first["date"] if not multi_day else f"{first['date']} – {last['date']}",
        "start": first["start"], "end": last["end"], "duration": f"{total // 60}:{total % 60:02d}",
        "sessions": len(sums), "multi_day": multi_day,
        "user": last["user"], "host": last["host"],
        "microscope": ", ".join(dict.fromkeys(s["microscope"] for s in sums if s["microscope"])),
        "proposal": proposal,
        "session_type": (group or {}).get("kind") == "alignment" and "alignment" or last.get("session_type", ""),
        "operator": ", ".join(dict.fromkeys(s["operator"] for s in sums if s.get("operator"))),
        "areas": list(dict.fromkeys(a for s in sums for a in s["areas"])),
        "counts": counts, "attention": list(attention.values()),
        "scan_plans": [p for s in sums for p in s["scan_plans"]],
    }
    title = notes_title(summary, params)
    notebook_id = (group or {}).get("key") or f"session_{first['stamp']}"
    return {"title": title, "id": notebook_id, "summary": summary, "sessions": notes_list}


def notes_title(summary, params):
    """
    Title of the notes: the proposal for user experiments, 'Alignment / maintenance / beamline time' when the session was
    marked as such in the GUI, else the default title; with the date.

    Example:
        'Proposal 312345 · Battery cathode imaging — Tuesday 15 December 2026'
    """
    proposal, date = summary["proposal"], summary["date"]
    if summary.get("session_type") == "alignment":
        name = params["alignment_title"]
    elif proposal.get("proposal_num") or proposal.get("title"):
        parts = [f"Proposal {proposal['proposal_num']}" if proposal.get("proposal_num") else "",
                 proposal.get("title", "")]
        name = " · ".join(p for p in parts if p)
    else:
        name = params["title"]
    return f"{name} — {date}" if date else name


def build_notes(session, events, params):
    """
    Group events into sections and write one note item per event.

    Args:
        session: header from load_log()
        events: events from load_log()
        params: settings from load_config()

    Returns:
        {"title", "summary", "sections": [{"title", "headline", "area", "start", "end", "items"}]}
    """
    sections, current, area = [], None, ""
    last_positions, previous, last_time = None, None, None
    gap = datetime.timedelta(minutes=params["gap_minutes"])

    for event in events:
        # 1. tab switches only tell where the user is; duplicates are dropped
        if event.get("kind") == "tab":
            area = event["message"].replace("opened tab ", "") if not event.get("where") else area_of(event)
            previous = event
            continue
        if is_duplicate(event, previous, params):
            previous = event
            continue

        # 2. new section for a new GUI area (user actions) or after a pause
        time = parse_time(event.get("time"))
        event_area = area_of(event) if event.get("kind") in ("click", "value", "positions") and area_of(event) \
            else (current["area"] if current else area)
        if current is None or (last_time and time - last_time > gap) or \
                (event.get("kind") in ("click", "value") and event_area and event_area != current["area"]):
            current = new_section(event_area, event)
            sections.append(current)

        # 3. the note item
        item = event_to_item(event, params, last_positions)
        if event.get("kind") == "positions":
            last_positions = event.get("positions", {})
        if item is not None:
            current["items"].append(item)
            current["end"] = event.get("time")
            if event.get("where"):
                current["places"][event["where"]] = current["places"].get(event["where"], 0) + 1
        previous, last_time = event, time

    for s in sections:
        s["items"] = drop_repeated_failures(s["items"])
    sections = [s for s in sections if s["items"]]
    for s in sections:
        s["title"], s["headline"] = section_title(s), section_headline(s)
        del s["places"]
    summary = summarize(session, events, sections)
    title = notes_title(summary, params)
    print(f"[NOTES] {len(sections)} sections, {sum(len(s['items']) for s in sections)} items")
    return {"title": title, "summary": summary, "sections": sections}
