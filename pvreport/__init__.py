"""pvreport: an HTML report (one page per group of PVs) from archived beamline PV data, printable as PDF."""
import datetime
import os

from .get_data import (load_config, slug, report_pvs, parse_time, fetch_archiver, read_csv, write_csv,
                       demo_data)
from .render_report import render_report, summarize

__all__ = ["load_config", "report_pvs", "parse_time", "fetch_archiver", "read_csv", "write_csv", "demo_data",
           "render_report", "summarize", "make_report"]


def make_report(since=None, until=None, out_path=None, config_path=None, from_csv=None, save_csv=None,
                demo=False):
    """
    PV data -> one HTML report page.

    Args:
        since, until: period, text ("2026-12-01", "2026-12-14 08:00") or datetime; default: the last
            default_days days (config) up to now
        out_path: HTML file to write (default: pv_report_<settings name>_<since>_<until>.html in the
            settings' report_folder, or here when that is empty)
        config_path: settings JSON (default: pvreport/config.json); make your own in the PV settings tab
        from_csv: read the data from this CSV file (made with save_csv) instead of the archiver
        save_csv: also save the archiver data to this CSV file (to make the report on another computer)
        demo: use made-up data (to try the page without the archiver)

    Returns:
        str path of the written report

    Example:
        make_report("2026-12-01", "2026-12-15", save_csv="pv_data_dec.csv")   # beamline computer
        make_report("2026-12-01", "2026-12-15", from_csv="pv_data_dec.csv")   # laptop
    """
    # 1. period
    params = load_config(config_path)
    until = parse_time(until) if isinstance(until, str) else until
    until = until or datetime.datetime.now().replace(second=0, microsecond=0)
    since = parse_time(since) if isinstance(since, str) else since
    since = since or until - datetime.timedelta(days=params.get("default_days", 14))
    if since > until:
        print("[PVREPORT] since is after until - swapped them")
        since, until = until, since

    # 2. data
    problems = {}
    if demo:
        data, source = demo_data(params, since, until), "demo"
    elif from_csv:
        data, source = read_csv(from_csv), f"file {from_csv}"
    else:
        data, problems = fetch_archiver(report_pvs(params), since, until, params)
        source = f"archiver {params['archiver_url']}"
        if save_csv:
            write_csv(save_csv, data)

    # 3. page
    if not out_path:
        folder = os.path.expanduser(params.get("report_folder", "").strip())
        if folder:
            os.makedirs(folder, exist_ok=True)
        out_path = os.path.join(folder, f"pv_report_{slug(params['name'])}_{since:%Y%m%d}_{until:%Y%m%d}.html")
    page = render_report(params, data, since, until, problems, source)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(page)
    print(f"[PVREPORT] report -> {out_path}")
    return out_path
