"""Write the notes as one self-contained HTML notebook (CSS, JavaScript and found screenshots embedded).

Example:
    html_text = render_html(notes, params, image_dirs=["/data/users/current_user/screenshots"])
    open("notes.html", "w").write(html_text)
"""
import base64
import datetime
import html
import os

ASSETS = os.path.join(os.path.dirname(__file__), "assets")
MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif"}


def esc(text):
    return html.escape(str(text if text is not None else ""))


def find_image(path, image_dirs):
    """
    Local file for a screenshot path from the log: the path itself, else the same file name in image_dirs.

    Returns:
        str path or None
    """
    if not path:
        return None
    if os.path.isfile(path):
        return path
    for folder in image_dirs:
        candidate = os.path.join(folder, os.path.basename(path))
        if os.path.isfile(candidate):
            return candidate
    return None


def image_html(path, label, params, image_dirs):
    """<figure> with the screenshot (embedded if found) or a placeholder that shows the original path."""
    local = find_image(path, image_dirs)
    caption = f'<figcaption>{esc(label)}<br><span class="path">{esc(path)}</span></figcaption>'
    if local is None:
        return (f'<figure class="shot"><div class="missing-image">Screenshot not found on this computer'
                f'</div>{caption}</figure>')
    if params["embed_images"]:
        mime = MIME.get(os.path.splitext(local)[1].lower(), "image/png")
        with open(local, "rb") as f:
            src = f"data:{mime};base64,{base64.b64encode(f.read()).decode()}"
    else:
        src = "file://" + os.path.abspath(local)
    return f'<figure class="shot"><img src="{src}" alt="{esc(label)}" loading="lazy">{caption}</figure>'


def number(value):
    if value is None:
        return '<span class="na">not read</span>'
    if isinstance(value, float):
        return str(int(value)) if value.is_integer() else f"{value:.4f}".rstrip("0").rstrip(".")
    return esc(value)


def positions_html(item, params, image_dirs):
    """Changed motors (highlighted), all positions in a fold-out table, and the screenshot."""
    changed = {name for name, _, _ in (item["changes"] or [])}
    parts = [f'<div class="what">Motor positions recorded <span class="dim">after: {esc(item["trigger"])}</span>'
             '</div>']
    if item["changes"] is None:
        parts.append('<div class="changes dim">First record of this session.</div>')
    elif item["changes"]:
        big = [c for c in item["changes"] if abs(c[2] - c[1]) >= params["small_change"]]
        small = [c for c in item["changes"] if abs(c[2] - c[1]) < params["small_change"]]
        if big:
            rows = "".join(f"<li><b>{esc(n)}</b> {number(a)} → {number(b)}</li>" for n, a, b in big)
            parts.append(f'<ul class="changes">{rows}</ul>')
        else:
            parts.append('<div class="changes dim">No large changes.</div>')
        if small:
            rows = "".join(f"<li>{esc(n)} {number(a)} → {number(b)}</li>" for n, a, b in small)
            parts.append(f'<details><summary>{len(small)} small change{"s" if len(small) > 1 else ""} '
                         f'(less than {params["small_change"]:g})</summary><ul class="changes small">{rows}</ul>'
                         '</details>')
    else:
        parts.append('<div class="changes dim">Nothing changed since the previous record.</div>')
    rows = []
    for group, motors in item["groups"].items():
        cells = "".join(f'<span class="pos{" changed" if f"{group}.{m}" in changed else ""}">'
                        f'{esc(m)} = {number(v)}</span>' for m, v in motors.items())
        rows.append(f"<tr><th>{esc(group)}</th><td>{cells}</td></tr>")
    parts.append(f'<details><summary>All positions ({len(item["groups"])} devices)</summary>'
                 f'<table class="positions">{"".join(rows)}</table></details>')
    if item.get("screenshot"):
        parts.append(image_html(item["screenshot"], "Screenshot after the move", params, image_dirs))
    return "".join(parts)


def item_html(item, params, image_dirs, item_id=""):
    """One note item as an <li>; item_id (e.g. 's7-3') lets people attach notes to this line."""
    t = f'<span class="t">{esc(item["time"][11:19])}</span>'
    kind = item["type"]
    if kind == "action":
        body = esc(item["text"])
    elif kind == "status":
        body = esc(item["text"])
        kind = f"status {item['level']}"
    elif kind == "code":
        body = (f'<div class="what">{esc(item["label"])}</div>'
                f'<pre class="code"><code>{esc(item["code"])}</code></pre>')
    elif kind == "positions":
        body = positions_html(item, params, image_dirs)
    elif kind == "plot":
        figures = "".join(image_html(path, "Saved plot", params, image_dirs) for path in item["figures"])
        body = f'<div class="what">{esc(item["text"])}</div>{figures}'
    elif kind == "image":
        body = image_html(item["path"], item["label"], params, image_dirs)
    elif kind == "error":
        body = (f'<b>Error:</b> {esc(item["text"])}<details><summary>Error report</summary>'
                f'<pre class="report">{esc(item["traceback"])}</pre></details>')
    elif kind == "comment":
        body = f'<b>Note from the Log tab:</b> {esc(item["text"])}'
    else:
        body = esc(item.get("text", ""))
    return f'<li class="item {kind}" id="{esc(item_id)}" data-item="{esc(item_id)}">{t}<div class="body">{body}</div></li>'


def summary_html(notes):
    s = notes["summary"]
    p = s["proposal"]
    facts = [("Session", "Alignment / maintenance / beamline time" if s.get("session_type") == "alignment" else ""),
             ("Staff", s.get("operator", "") if s.get("session_type") == "alignment" else ""),
             ("Proposal", p.get("proposal_num", "")), ("Proposal title", p.get("title", "")),
             ("PI", p.get("pi", "")), ("Cycle", p.get("cycle", "")), ("Experimenters", p.get("experimenters", "")),
             ("Sample", p.get("sample_or_title", "") if p.get("sample_or_title") != p.get("title") else ""),
             ("Date", s["date"]),
             ("Time", f'{s["start"]} – {s["end"]} ({s["duration"]} h)' if s.get("sessions", 1) == 1
              else f'{s["sessions"]} GUI sessions, {s["duration"]} h in total'),
             ("Microscope", s["microscope"]), ("Account", f'{s["user"]} on {s["host"]}')]
    facts.append(("GUI areas used", ", ".join(s["areas"])))
    rows = "".join(f"<tr><th>{esc(k)}</th><td>{esc(v)}</td></tr>" for k, v in facts if v)
    counts = "".join(f'<span class="pill">{n} {esc(k if n != 1 else k[:-1])}</span>'
                     for k, n in s["counts"].items() if n)
    parts = [f'<h2>Session summary</h2><table class="facts">{rows}</table><div class="pills">{counts}</div>']
    if s["attention"]:
        def when(a):  # each time links to its line in the notes
            links = [f'<a href="#{esc(w)}">{esc(t)}</a>' if w else esc(t)
                     for t, w in zip(a["times"], a.get("where", []) + [""] * len(a["times"]))]
            return ", ".join(links)
        def count(a):
            return f' <span class="dim">({len(a["times"])}×)</span>' if len(a["times"]) > 1 else ""
        items = "".join(f'<li><span class="when">{when(a)}</span> {esc(a["text"])}{count(a)}</li>'
                        for a in s["attention"])
        parts.append(f'<div class="attention"><h3>Needs attention</h3><ul>{items}</ul></div>')
    if s["scan_plans"]:
        plans = "".join(f'<pre class="code"><code>{esc(p)}</code></pre>' for p in s["scan_plans"])
        parts.append(f"<h3>Scan plans</h3>{plans}")
    return f'<section class="cell auto summary" data-cell="summary">{"".join(parts)}</section>'


def section_html(n, section, params, image_dirs, prefix=""):
    """One section; prefix (the GUI session start, e.g. '20261215T103056-') keeps ids stable when the notebook
    is rebuilt with later sessions added."""
    items = "".join(item_html(i, params, image_dirs, f"{prefix}s{n}-{k}")
                    for k, i in enumerate(section["items"], start=1))
    span = section["start"][11:16] + ("" if section["end"][11:16] == section["start"][11:16]
                                      else f'–{section["end"][11:16]}')
    headline = f'<div class="headline">{esc(section["headline"])}</div>' if section["headline"] else ""
    return (f'<section class="cell auto" data-cell="{prefix}s{n}"><h2><span class="span">{esc(span)}</span> '
            f'{esc(section["title"])}</h2>{headline}<ul class="items">{items}</ul></section>')


def session_header_html(notes, prefix):
    """Divider for one GUI session in a notebook of several sessions."""
    s = notes["summary"]
    facts = " · ".join(x for x in (f'{s["duration"]} h', s["microscope"], f'{s["user"]} on {s["host"]}') if x.strip())
    return (f'<section class="cell auto gui-session" data-cell="{prefix}session"><h2>GUI session '
            f'<span class="span">{esc(s["day"])} {esc(s["start"])}–{esc(s["end"])}</span></h2>'
            f'<div class="headline">{esc(facts)}</div></section>')


def render_html(notes, params, image_dirs=(), made=None):
    """
    The full notebook page.

    Args:
        notes: from combine_notes() (several sessions) or build_notes() (one log)
        params: settings (embed_images, image_dirs)
        image_dirs: extra folders to look for screenshots by file name
        made: time stamp of this version (default now); "Live" reloads when the stamp file shows a newer one

    Returns:
        str HTML
    """
    image_dirs = list(image_dirs) + list(params.get("image_dirs", []))
    with open(os.path.join(ASSETS, "notebook.css"), encoding="utf-8") as f:
        css = f.read()
    with open(os.path.join(ASSETS, "notebook.js"), encoding="utf-8") as f:
        js = f.read()
    if "sessions" not in notes:  # one log from build_notes()
        from .build_notes import combine_notes
        notes = combine_notes([notes], params)
    cells = [summary_html(notes)]
    for session in notes["sessions"]:
        prefix = f'{session["summary"]["stamp"]}-'
        if len(notes["sessions"]) > 1:
            cells.append(session_header_html(session, prefix))
        cells += [section_html(n, s, params, image_dirs, prefix) for n, s in enumerate(session["sections"], start=1)]
    notebook_id = notes["id"]
    made = made or datetime.datetime.now().strftime("%Y%m%dT%H%M%S")
    found = sum(c.count('<figure class="shot"><img ') for c in cells)
    missing = sum(c.count('class="missing-image"') for c in cells)
    print(f"[NOTES] screenshots: {found} embedded, {missing} not found on this computer")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(notes["title"])}</title>
<style>
{css}
</style>
</head>
<body>
<header class="toolbar">
  <h1 contenteditable="true" spellcheck="false">{esc(notes["title"])}</h1>
  <div class="buttons">
    <span class="made" title="When these notes were made from the activity log">notes made {made[9:11]}:{made[11:13]}:{made[13:15]}</span>
    <button data-action="reload" title="Load the newest notes written by the GUI">Update now</button>
    <button data-action="live" title="Check every 4 seconds and load the notes when they changed (the GUI's 'Live notes' tick box makes it write them within seconds)">Live: off</button>
    <button data-action="expand">Open all details</button>
    <button data-action="collapse">Close all details</button>
    <button data-action="images" title="Show all screenshots and pictures at full page width (also when printing / making a PDF)">Enlarge all images</button>
    <button data-action="print">Print / PDF</button>
    <button data-action="save" class="primary">Save notebook</button>
  </div>
</header>
<div id="banner" class="ui" hidden></div>
<main id="notebook" data-id="{esc(notebook_id)}" data-made="{esc(made)}">
{chr(10).join(cells)}
</main>
<div class="add-end ui">Add at the end:
  <button data-add="text">+ Note</button><button data-add="image">+ Image</button><button data-add="code">+ Code</button>
</div>
<script>
{js}
</script>
</body>
</html>
"""
