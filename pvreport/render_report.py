"""Write the PV report: one self-contained HTML page (no internet needed), one printed page per group.

Each group page has stacked charts that share one time axis (one strip per PV, each with its own scale),
a table (last / lowest / highest / average value, change per day) and a box for your own notes.
"Print / PDF" in the page makes the PDF.

Example:
    html = render_report(params, data, since, until, source="archiver")
"""
import bisect
import datetime
import html
import json
import math
import os

ASSETS = os.path.join(os.path.dirname(__file__), "assets")
COLORS = ["#c0392b", "#2c7bb6", "#3a9d23", "#8e44ad", "#e67e22", "#16a085", "#b8860b", "#d6336c", "#555555"]
WIDTH, LEFT, RIGHT = 1000, 236, 16  # chart size in px: label column, then the plot
DAY = 86400.0


def esc(text):
    return html.escape(str(text), quote=True)


def fmt(value):
    """
    Args:
        value: number or None

    Returns:
        short text, e.g. 401.2, 0.0312, 3.1e-09 ("" for None)
    """
    if value is None:
        return ""
    if value != 0 and (abs(value) >= 1e5 or abs(value) < 1e-3):
        return f"{value:.3g}"
    return f"{value:.4g}"


def held_points(points, t0, t1):
    """
    Archiver data only changes when the PV changes: the value before t0 still holds at t0.

    Args:
        points: [(datetime, value), ...] in time order
        t0, t1: period

    Returns:
        points inside the period, starting at t0 with the value that held then (when known)
    """
    times = [p[0] for p in points]
    i, j = bisect.bisect_left(times, t0), bisect.bisect_right(times, t1)
    inside = points[i:j]
    if i > 0 and (not inside or inside[0][0] > t0):
        inside = [(t0, points[i - 1][1])] + inside
    return inside


def summarize(points, t0, t1, rate=False):
    """
    Numbers for the table.

    Args:
        points: [(datetime, value), ...] in time order
        t0, t1: period
        rate: also give the change per day: straight-line fit since the last big jump (refill, pump-down),
            like the "-0.58 %/day" notes in the CSS reports

    Returns:
        dict n, last, min, max, mean (time-weighted: a value counts for as long as it held), per_day
        (None when not asked or not enough points), or None when there is no data

    Example:
        summarize([(t0, 1.0), (t0 + 1 day, 2.0)], t0, t0 + 2 days, rate=True)["per_day"]  # -> 1.0
    """
    pts = held_points(points, t0, t1)
    if not pts:
        return None
    values = [v for _, v in pts]
    lo, hi = min(values), max(values)

    # 1. time-weighted average
    total = weight = 0.0
    for k, (t, v) in enumerate(pts):
        end = pts[k + 1][0] if k + 1 < len(pts) else t1
        dt = max((end - t).total_seconds(), 0.0)
        total, weight = total + v * dt, weight + dt
    mean = total / weight if weight else values[-1]

    # 2. change per day since the last jump of more than 20 % of the whole range
    per_day = None
    if rate and len(pts) > 2:
        start = 0
        for k in range(1, len(pts)):
            if abs(values[k] - values[k - 1]) > 0.2 * (hi - lo):
                start = k
        seg = pts[start:]
        days = [(t - seg[0][0]).total_seconds() / DAY for t, _ in seg]
        if len(seg) > 2 and days[-1] > 0.04:  # at least ~1 hour
            dm, vm = sum(days) / len(days), sum(v for _, v in seg) / len(seg)
            sxx = sum((d - dm) ** 2 for d in days)
            per_day = sum((d - dm) * (v - vm) for d, (_, v) in zip(days, seg)) / sxx if sxx else None
    return {"n": len(pts), "last": values[-1], "min": lo, "max": hi, "mean": mean, "per_day": per_day}


def downsample(points, t0, t1, n):
    """
    Keep the lowest and highest value in each of n time slots, so spikes stay visible but the page stays small.

    Args:
        points: [(datetime, value), ...] inside the period, in time order
        t0, t1: period
        n: number of slots (about the width of the plot in px)

    Returns:
        [(seconds from t0, value), ...] in time order
    """
    span = max((t1 - t0).total_seconds(), 1.0)
    slots = {}
    for t, v in points:
        s = (t - t0).total_seconds()
        k = min(int(s / span * n), n - 1)
        slot = slots.setdefault(k, [(s, v), (s, v)])
        if v < slot[0][1]:
            slot[0] = (s, v)
        if v > slot[1][1]:
            slot[1] = (s, v)
        slot.append((s, v))  # last one of the slot
    out = []
    for k in sorted(slots):
        lo, hi, last = slots[k][0], slots[k][1], slots[k][-1]
        for p in sorted({lo, hi, last}):
            out.append(p)
    return out


def time_ticks(t0, t1):
    """
    Args:
        t0, t1: period

    Returns:
        [(datetime, label), ...]: about 5-10 ticks at round times (midnight, full hours)
    """
    span = (t1 - t0).total_seconds()
    steps = [600, 1800, 3600, 7200, 3 * 3600, 6 * 3600, 12 * 3600, DAY, 2 * DAY, 7 * DAY, 14 * DAY, 30 * DAY, 91 * DAY]
    step = next((s for s in steps if span / s <= 10), steps[-1])
    if step >= DAY:
        t = datetime.datetime.combine(t0.date(), datetime.time())
    else:
        t = t0.replace(minute=0, second=0, microsecond=0)
    ticks = []
    while t <= t1:
        if t >= t0:
            midnight = t.hour == 0 and t.minute == 0
            ticks.append((t, t.strftime("%b %d") if step >= DAY or midnight else t.strftime("%H:%M")))
        t += datetime.timedelta(seconds=step)
    return ticks


def value_ticks(lo, hi, log=False):
    """
    Args:
        lo, hi: range of the scale (log10 values when log)
        log: log scale

    Returns:
        [(position on the scale, label), ...]: 3-4 round numbers
    """
    if log:
        first, last = math.ceil(lo), math.floor(hi)
        every = max(1, (last - first) // 3 + 1)
        return [(e, f"1e{e}") for e in range(first, last + 1, every)] or [(lo, fmt(10 ** lo)), (hi, fmt(10 ** hi))]
    raw = (hi - lo) / 3
    mag = 10 ** math.floor(math.log10(raw)) if raw > 0 else 1
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    v = math.ceil(lo / step) * step
    ticks = []
    while v <= hi + step * 1e-9:
        ticks.append((v, fmt(round(v / step) * step)))
        v += step
    return ticks


def chart_svg(rows, t0, t1, params, chart_id, budget=470):
    """
    Stacked strip charts that share the time axis.

    Args:
        rows: [(pv item dict, points or None, message), ...]; message is shown when there are no points
        t0, t1: period
        params: settings dict (plot_points)
        chart_id: id for the hover read-out
        budget: height for all strips together (px), smaller when the table under the chart is long

    Returns:
        (svg text, hover data dict for the page script)
    """
    # 1. sizes
    n = len(rows)
    strip = max(40, min(96, budget // max(n, 1)))
    top, bottom = 6, 26
    height = top + n * strip + bottom
    x0, x1 = LEFT, WIDTH - RIGHT
    span = max((t1 - t0).total_seconds(), 1.0)

    def xpos(seconds):
        return x0 + (x1 - x0) * seconds / span

    parts = [f'<svg class="chart" id="{chart_id}" viewBox="0 0 {WIDTH} {height}" '
             f'preserveAspectRatio="xMidYMid meet" role="img">']
    hover = {"x0": x0, "x1": x1, "span": span, "t0": t0.strftime("%Y-%m-%dT%H:%M:%S"), "strips": []}

    # 2. time grid
    ticks = time_ticks(t0, t1)
    for t, label in ticks:
        x = xpos((t - t0).total_seconds())
        parts.append(f'<line class="grid" x1="{x:.1f}" y1="{top}" x2="{x:.1f}" y2="{top + n * strip}"/>')
        parts.append(f'<text class="tick" x="{x:.1f}" y="{height - 10}" text-anchor="middle">{esc(label)}</text>')

    # 3. one strip per PV
    for k, (item, points, message) in enumerate(rows):
        color = COLORS[k % len(COLORS)]
        ya, yb = top + k * strip + 5, top + (k + 1) * strip - 5  # plot area of the strip (top, bottom)
        unit = f" [{item['unit']}]" if item.get("unit") else ""
        parts.append(f'<rect class="frame" x="{x0}" y="{ya}" width="{x1 - x0}" height="{yb - ya}"/>')
        parts.append(f'<text class="label" x="4" y="{(ya + yb) / 2 - 2:.1f}" fill="{color}">{esc(item["label"])}</text>')
        parts.append(f'<text class="unit" x="4" y="{(ya + yb) / 2 + 11:.1f}">{esc(unit.strip())}</text>')
        log = bool(item.get("log"))
        pts = [(s, math.log10(v)) for s, v in (points or []) if v > 0] if log else (points or [])
        if not pts:
            parts.append(f'<text class="empty" x="{(x0 + x1) / 2}" y="{(ya + yb) / 2 + 4:.1f}" '
                         f'text-anchor="middle">{esc(message or "no data in this period")}</text>')
            hover["strips"].append(None)
            continue

        # 3a. scale with a little room above and below
        vals = [v for _, v in pts] + [math.log10(x) if log else x for x in item.get("lines", []) if x > 0 or not log]
        lo, hi = min(vals), max(vals)
        if hi - lo < 1e-12:
            pad = abs(lo) * 0.01 or 0.5
            lo, hi = lo - pad, hi + pad
        pad = (hi - lo) * 0.06
        lo, hi = lo - pad, hi + pad

        def ypos(v, lo=lo, hi=hi, ya=ya, yb=yb):
            return yb - (yb - ya) * (v - lo) / (hi - lo)

        for v, label in value_ticks(lo, hi, log):
            y = ypos(v)
            parts.append(f'<line class="ygrid" x1="{x0}" y1="{y:.1f}" x2="{x1}" y2="{y:.1f}"/>')
            parts.append(f'<text class="tick" x="{x0 - 4}" y="{y + 3:.1f}" text-anchor="end">{esc(label)}</text>')
        for line in item.get("lines", []):
            if log and line <= 0:
                continue
            y = ypos(math.log10(line) if log else line)
            parts.append(f'<line class="ref" x1="{x0}" y1="{y:.1f}" x2="{x1}" y2="{y:.1f}" stroke="{color}"/>')
            parts.append(f'<text class="reflabel" x="{x1 - 3}" y="{y - 3:.1f}" text-anchor="end">{esc(fmt(line))}</text>')

        # 3b. the curve as steps (the archiver keeps a value until it changes), held until the end
        d = [f"M{xpos(pts[0][0]):.1f},{ypos(pts[0][1]):.1f}"]
        for s, v in pts[1:]:
            d.append(f"H{xpos(s):.1f}V{ypos(v):.1f}")
        d.append(f"H{x1:.1f}")
        parts.append(f'<path class="curve" d="{"".join(d)}" stroke="{color}"/>')
        hover["strips"].append({"label": item["label"], "unit": item.get("unit", ""), "log": log,
                                "s": [round(s) for s, _ in pts], "v": [float(f"{v:.6g}") for _, v in pts],
                                "color": color})

    parts.append(f'<line class="cursor" x1="0" y1="{top}" x2="0" y2="{top + n * strip}" visibility="hidden"/>')
    parts.append("</svg>")
    return "".join(parts), hover


def period_text(t0, t1):
    """
    Args:
        t0, t1: period

    Returns:
        e.g. "Dec 1 - 14, 2026" or "Dec 14, 2026 08:00 - 18:00"
    """
    end = t1 - datetime.timedelta(seconds=1) if t1.time() == datetime.time() else t1
    if t0.date() == end.date():
        return f"{t0:%b} {t0.day}, {t0.year} {t0:%H:%M} - {t1:%H:%M}"
    if (t0.year, t0.month) == (end.year, end.month):
        return f"{t0:%b} {t0.day} - {end.day}, {t0.year}"
    if t0.year == end.year:
        return f"{t0:%b} {t0.day} - {end:%b} {end.day}, {t0.year}"
    return f"{t0:%b} {t0.day}, {t0.year} - {end:%b} {end.day}, {end.year}"


def group_page(n, group, data, problems, t0, t1, params, period):
    """
    Args:
        n: page number (1 = first group)
        group: {"title", "pvs": [...]}
        data: data dict
        problems: {pv: message}
        t0, t1: period
        params: settings dict
        period: text for the corner of the page

    Returns:
        (html text, hover data)
    """
    # 1. chart rows (PVs with a name) and table rows (all)
    rows, table = [], []
    for item in group["pvs"]:
        pv = item.get("pv", "")
        if not pv:
            table.append((item, None, "PV name not set yet", "#d0d4da"))
            continue
        pts = held_points(data.get(pv, []), t0, t1)
        stats = summarize(data.get(pv, []), t0, t1, item.get("rate", False))
        rows.append((item, downsample(pts, t0, t1, params.get("plot_points", 1200)),
                     problems.get(pv) or ("not in the data file" if pv not in data else "")))
        status = problems.get(pv) or ("" if stats else "no data")
        if not item.get("confirmed", False):
            status = (status + "; " if status else "") + "name not confirmed"
        table.append((item, stats, status, COLORS[(len(rows) - 1) % len(COLORS)]))  # same colour as its chart
    if rows:
        svg, hover = chart_svg(rows, t0, t1, params, f"chart{n}", max(200, 470 - 18 * len(table)))
    else:
        svg, hover = '<p class="nochart">No PV names set for this page yet - add them in config.json.</p>', None

    # 2. table
    lines = ['<table class="stats"><thead><tr><th>Signal</th><th>PV</th><th>Last</th><th>Lowest</th>'
             '<th>Highest</th><th>Average</th><th>Change per day</th><th>Note</th></tr></thead><tbody>']
    for item, stats, status, color in table:
        unit = item.get("unit", "")
        cells = ["", "", "", "", ""] if not stats else [
            fmt(stats["last"]), fmt(stats["min"]), fmt(stats["max"]), fmt(stats["mean"]),
            f"{stats['per_day']:+.3g} {unit}/day".strip() if stats["per_day"] is not None else ""]
        lines.append(f'<tr><td><span class="dot" style="background:{color}"></span>'
                     f'{esc(item["label"])}{" [" + esc(unit) + "]" if unit else ""}</td>'
                     f'<td class="pv">{esc(item.get("pv", ""))}</td>'
                     + "".join(f'<td class="num">{esc(c)}</td>' for c in cells)
                     + f'<td class="note">{esc(status)}</td></tr>')
    lines.append("</tbody></table>")

    page = (f'<section class="page" id="page{n}"><header><h2>{esc(group["title"])}</h2>'
            f'<span class="period">{esc(period)}</span></header>'
            f'<div class="chartbox">{svg}<div class="readout" hidden></div></div>'
            + "".join(lines)
            + '<div class="notes" contenteditable="true" data-placeholder="Your notes for this page, e.g. '
              '&quot;auto-refill at 25 % expected Jan 3&quot;"></div></section>')
    return page, hover


def render_report(params, data, since, until, problems=None, source="archiver", made=None, file_name=""):
    """
    Args:
        params: settings dict
        data: data dict {pv: [(datetime, value), ...]}
        since, until: period (datetimes)
        problems: {pv: message} from fetch_archiver
        source: "archiver", "file <name>" or "demo"
        made: time the report was made (text)
        file_name: name of the report file (Save page uses it for the copy with notes)

    Returns:
        html text
    """
    problems = problems or {}
    period = period_text(since, until)
    made = made or datetime.datetime.now().strftime("%Y-%m-%d %H:%M")

    # 1. pages
    pages, hovers = [], {}
    for n, group in enumerate(params["groups"], start=1):
        page, hover = group_page(n, group, data, problems, since, until, params, period)
        pages.append(page)
        hovers[f"chart{n}"] = hover

    # 2. first page: what is in the report, and what needs checking
    items = [i for g in params["groups"] for i in g["pvs"]]
    unset = sorted({i["label"] for i in items if not i.get("pv")})
    unconfirmed = sorted({i["pv"] for i in items if i.get("pv") and not i.get("confirmed", False)})
    empty = sorted({i["pv"] for i in items if i.get("pv") and not held_points(data.get(i["pv"], []), since, until)})
    demo = source == "demo"
    contents = "".join(f'<li><a href="#page{n}">{esc(g["title"])}</a></li>'
                       for n, g in enumerate(params["groups"], start=1))
    checks = []
    if empty:
        checks.append(f"<li><b>No data</b> in this period: {', '.join(esc(p) for p in empty)}</li>")
    if unconfirmed:
        checks.append("<li><b>Names not confirmed</b> (from a plot label or a guess, not found in the "
                      f"beamline profile): {', '.join(esc(p) for p in unconfirmed)}</li>")
    if unset:
        checks.append("<li><b>PV names still missing</b> (left out; fill them in on the PV settings tab): "
                      f"{', '.join(esc(u) for u in unset)}</li>")
    cover = (f'<section class="page cover"><header><h1>{esc(params.get("title", "PV report"))}</h1>'
             f'<span class="period">{esc(period)}</span></header>'
             + ('<p class="demo">DEMO DATA - made-up numbers to try the page, not real beamline data.</p>' if demo else "")
             + f'<p class="meta">{since:%Y-%m-%d %H:%M} to {until:%Y-%m-%d %H:%M} ({esc(params.get("timezone", ""))})'
               f' &middot; data from {esc(source)} &middot; made {esc(made)}</p>'
             + f'<p class="meta">PV settings: <b>{esc(params.get("name", ""))}</b></p>'
             + f'<h3>Pages</h3><ol class="contents">{contents}</ol>'
             + (f'<h3>To check</h3><ul class="checks">{"".join(checks)}</ul>' if checks else "")
             + '<p class="hint">Move the mouse over a chart to read the values at that time. Click in the '
               'notes box under a chart to write. <b>Save page</b> keeps your notes in a new file; '
               '<b>Print / PDF</b> makes a PDF (choose "Save as PDF"). The <b>PV settings</b> tab changes which PVs '
               'are in the report.</p></section>')

    # 3. the page
    with open(os.path.join(ASSETS, "report.css"), encoding="utf-8") as f:
        css = f.read()
    js = ""
    for name in ("report.js", "settings.js"):
        with open(os.path.join(ASSETS, name), encoding="utf-8") as f:
            js += f.read() + "\n"
    title = f'{params.get("title", "PV report")} {period}'
    hover_json = json.dumps(hovers).replace("</", "<\\/")
    config_json = json.dumps(params, ensure_ascii=False).replace("</", "<\\/")
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{esc(title)}</title>'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><style>{css}</style></head>'
            f'<body{" class=demo-data" if demo else ""} data-file="{esc(file_name)}"><nav class="toolbar">'
            f'<button type="button" class="tab active" data-tab="report">Report</button>'
            f'<button type="button" class="tab" data-tab="settings">PV settings</button>'
            f'<span class="gap"></span>'
            f'<button type="button" data-action="print">Print / PDF</button>'
            f'<button type="button" data-action="save">Save page</button>'
            f'<span class="saved" hidden>notes changed - use Save page to keep them</span></nav>'
            f'<main id="report">{cover}{"".join(pages)}</main>'
            f'<main id="settings" hidden><div id="settings-editor"></div></main>'
            f'<script id="hover-data" type="application/json">{hover_json}</script>'
            f'<script id="report-config" type="application/json">{config_json}</script>'
            f'<script>{js}</script></body></html>')
