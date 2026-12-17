"""Get PV data for the report: from the EPICS archiver, from a CSV file saved earlier, or made-up demo data.

Data everywhere in pvreport is a dict {pv name: [(datetime, value), ...]} in time order, local time
(the archiver time zone, no tz info).

Example:
    params = load_config()
    data, problems = fetch_archiver(report_pvs(params), "2026-12-01", "2026-12-15", params)
    write_csv("pv_data.csv", data)          # copy this file to a laptop ...
    data = read_csv("pv_data.csv")          # ... and make the report there
"""
import csv
import datetime
import json
import math
import os
import random
import re
import zlib

DEFAULT_CONFIG = os.path.join(os.path.dirname(__file__), "config.json")
TIME_FORMAT = "%Y-%m-%d %H:%M:%S"
PLACEHOLDER = "ADD-PV-NAME-HERE"


def load_config(path=None):
    """
    Args:
        path: config JSON (default: pvreport/config.json)

    Returns:
        params dict; a pv that is still the placeholder ADD-PV-NAME-HERE (or blank) becomes "" = not set yet;
        "name" is the file name when the file has none

    Example:
        params = load_config("cryo_project.json")   # exported from the PV settings tab of a report
    """
    path = path or DEFAULT_CONFIG
    with open(path, encoding="utf-8") as f:
        params = json.load(f)
    return prepare_config(params, os.path.splitext(os.path.basename(path))[0])


def prepare_config(params, name="PV report"):
    """
    Tidy settings read from a file or sent by the app page.

    Args:
        params: settings dict (changed in place)
        name: name to use when the settings have none

    Returns:
        params; placeholder / blank PV names become "", "name" always set

    Example:
        params = prepare_config(json.loads(text), "my settings")
    """
    if not isinstance(params.get("groups"), list):
        raise ValueError('settings have no "groups" list')
    params["name"] = str(params.get("name") or name).strip() or name
    for group in params["groups"]:
        group.setdefault("title", "")
        group["pvs"] = group.get("pvs") or []
        for item in group["pvs"]:
            pv = str(item.get("pv") or "").strip()
            item["pv"] = "" if pv.upper() == PLACEHOLDER else pv
            item["label"] = str(item.get("label") or item["pv"] or "(no label)")
    return params


def slug(text):
    """
    Args:
        text: a name, e.g. "HXN weekly"

    Returns:
        text for a file name, e.g. "hxn_weekly"
    """
    return re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_") or "pv"


def report_pvs(params):
    """
    Args:
        params: settings dict

    Returns:
        list of PV names used in the report (each once, empty names left out)
    """
    names = []
    for group in params["groups"]:
        for item in group["pvs"]:
            if item.get("pv") and item["pv"] not in names:
                names.append(item["pv"])
    return names


def parse_time(text):
    """
    Args:
        text: "2026-12-14", "2026-12-14 08:00" or "2026-12-14 08:00:00"

    Returns:
        datetime

    Example:
        parse_time("2026-12-14")  # -> datetime(2026, 12, 14, 0, 0)
    """
    for fmt in (TIME_FORMAT, "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%dT%H:%M", "%Y-%m-%d"):
        try:
            return datetime.datetime.strptime(text.strip(), fmt)
        except ValueError:
            pass
    raise ValueError(f"time '{text}' not understood, use e.g. 2026-12-14 or '2026-12-14 08:00'")


def to_number(value):
    """
    Args:
        value: archiver value (number, bool, string or list for waveforms)

    Returns:
        float, or None when it is not a single number
    """
    if isinstance(value, bool):
        return float(value)
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if math.isfinite(number) else None


def archiver_http_url(url):
    """
    arvpyf wants the http address without "/retrieval" (it adds retrieval/data/getData.json itself);
    CSS Data Browser writes the same archiver as pbraw://host:port/retrieval.

    Args:
        url: e.g. "pbraw://epics-services-hxn.nsls2.bnl.local:10368/retrieval"

    Returns:
        e.g. "http://epics-services-hxn.nsls2.bnl.local:10368"
    """
    url = url.strip().rstrip("/")
    if url.startswith("pbraw://"):
        url = "http://" + url[len("pbraw://"):]
    if url.endswith("/retrieval"):
        url = url[:-len("/retrieval")]
    return url


def fetch_archiver(pvs, since, until, params, progress=None):
    """
    Read PVs from the EPICS archiver with arvpyf (needs access to the archiver, i.e. a beamline computer).

    Args:
        pvs: list of PV names
        since, until: datetimes
        params: settings dict (archiver_url, timezone)
        progress: optional function(done, total, text), called after each PV (for the app page)

    Returns:
        (data dict, problems dict {pv: message}) - a PV that fails does not stop the others, but when the
        archiver cannot be reached at all the rest are skipped (each would wait for the network again)

    Example:
        data, problems = fetch_archiver(["SR:C03-BI{DCCT:1}I:Real-I"], since, until, params)
    """
    # 1. connect
    from arvpyf.ar import ArchiverReader  # only needed here, so CSV / demo reports work without it
    from requests.exceptions import ConnectionError as NoConnection
    url = archiver_http_url(params["archiver_url"])
    print(f"[PVREPORT] archiver {url}, {len(pvs)} PVs, {since} to {until}")
    reader = ArchiverReader({"url": url, "timezone": params["timezone"]})

    # 2. one PV at a time
    data, problems = {}, {}
    for n, pv in enumerate(pvs, start=1):
        try:
            df = reader.get(pv, since.strftime(TIME_FORMAT), until.strftime(TIME_FORMAT))
        except NoConnection as exc:
            text = f"archiver not reachable ({url}) - is this a beamline computer?"
            for rest in pvs[n - 1:]:
                problems[rest] = text
            print(f"[PVREPORT] {text} {exc}")
            if progress:
                progress(len(pvs), len(pvs), text)
            break
        except Exception as exc:  # unknown PV, archiver error, ...
            problems[pv] = f"could not read: {exc}"
            print(f"[PVREPORT] {n}/{len(pvs)} {pv}: {problems[pv]}")
            if progress:
                progress(n, len(pvs), f"{pv}: could not read")
            continue
        times = df["time"].dt.tz_localize(None).dt.to_pydatetime() if len(df) else []
        points = [(t, v) for t, v in zip(times, (to_number(x) for x in df["data"])) if v is not None]
        if len(df) and not points:
            problems[pv] = "values are not single numbers (text or waveform)"
        data[pv] = points
        print(f"[PVREPORT] {n}/{len(pvs)} {pv}: {len(points)} values")
        if progress:
            progress(n, len(pvs), f"{pv}: {len(points)} values")
    return data, problems


def write_csv(path, data):
    """
    Save data (to move it to a computer without archiver access).

    Args:
        path: CSV file, columns time, pv, value
        data: data dict

    Returns:
        path
    """
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["time", "pv", "value"])
        for pv, points in data.items():
            for t, v in points:
                writer.writerow([t.strftime(TIME_FORMAT + ".%f")[:-3], pv, repr(v)])
    print(f"[PVREPORT] data saved -> {path}")
    return path


def read_csv(path):
    """
    Args:
        path: CSV file with columns time, pv, value (from write_csv, or made by hand / a spreadsheet)

    Returns:
        data dict (rows that cannot be read are skipped)
    """
    data = {}
    with open(path, newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            value = to_number(row.get("value"))
            try:
                t = parse_time(row["time"].split(".")[0])
            except (KeyError, ValueError, AttributeError):
                continue
            if value is not None and row.get("pv"):
                data.setdefault(row["pv"], []).append((t, value))
    for points in data.values():
        points.sort(key=lambda p: p[0])
    print(f"[PVREPORT] {path}: {len(data)} PVs")
    return data


def demo_data(params, since, until):
    """
    Made-up data that looks a bit like the real signals, to try the report page without the archiver.

    Args:
        params: settings dict
        since, until: datetimes

    Returns:
        data dict (same random numbers every time for the same PV and period)
    """
    # 1. describe each PV once (unit and options decide the shape of the made-up curve)
    items = {}
    for group in params["groups"]:
        for item in group["pvs"]:
            if item.get("pv"):
                items.setdefault(item["pv"], item)

    # 2. one curve per PV
    span = (until - since).total_seconds()
    data = {}
    for pv, item in items.items():
        rng = random.Random(zlib.crc32(pv.encode()))
        n = 1500
        times = [since + datetime.timedelta(seconds=span * i / n) for i in range(n + 1)]
        days = [(t - since).total_seconds() / 86400 for t in times]
        unit, label = item.get("unit", ""), item["label"].lower()
        beam_off = [(d % 7) > 3.3 and (d % 7) < 3.8 for d in days]  # a short beam dump each week
        if "shutter" in label or "filling" in label or "running" in label:
            values = [1.0 if off or rng.random() < 0.01 else 0.0 for off in beam_off]
        elif unit == "mA":
            values = [0.0 if off else 400 + rng.gauss(0, 0.3) for off in beam_off]
        elif unit == "Torr" and item.get("rate"):
            values = [0.1 + 0.5 * (d % 9) + rng.gauss(0, 0.005) for d in days]  # leak up, pumped every 9 days
        elif unit == "Torr":
            values = [abs(3e-9 * (1 + 0.2 * math.sin(d * 2)) + rng.gauss(0, 2e-10)) for d in days]
        elif unit == "%" and item.get("rate"):
            values = [45 - 0.6 * d + rng.gauss(0, 0.05) for d in days]
        else:
            base, step, value, values = rng.uniform(1, 10), rng.uniform(0.001, 0.02), 0.0, []
            for off in beam_off:
                value += rng.gauss(0, step)
                values.append(base + value + (5 * step if off else 0))
        data[pv] = list(zip(times, values))
    print(f"[PVREPORT] demo data for {len(data)} PVs (made up, not real)")
    return data
