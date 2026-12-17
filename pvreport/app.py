"""The PV report app: a web page on this computer to choose the PVs and make the report.

    pixi run report-app          (or: python -m pvreport.app [--port 8765] [--config my.json] [--no-browser])

Tab 1 "PV settings" makes / changes the settings; "Make report" reads the data (archiver, a saved CSV file or
demo data) and tab 2 "Report" shows the report, which is also saved in the report folder of the settings.
A small web server runs only on this computer (127.0.0.1) - the page needs it because a browser page cannot
read the archiver itself. Close it with Ctrl+C in the Terminal.
"""
import argparse
import datetime
import json
import os
import threading
import traceback
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .get_data import load_config, parse_time, prepare_config
from . import build_report
from .render_report import ASSETS

JOB = {"running": False, "done": 0, "total": 0, "text": "", "error": "", "path": "", "html": "", "count": 0, "note": ""}
LOCK = threading.Lock()


def app_page(params):
    """
    Args:
        params: settings to start with (the standard settings)

    Returns:
        html text of the app page
    """
    # 1. default period: the last default_days days, up to and including today
    today = datetime.date.today()
    first = today - datetime.timedelta(days=int(params.get("default_days", 14)) - 1)

    # 2. page parts
    with open(os.path.join(ASSETS, "report.css"), encoding="utf-8") as f:
        css = f.read()
    js = ""
    for name in ("settings.js", "app.js"):
        with open(os.path.join(ASSETS, name), encoding="utf-8") as f:
            js += f.read() + "\n"
    config_json = json.dumps(params, ensure_ascii=False).replace("</", "<\\/")
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>PV report</title>'
            f'<meta name="viewport" content="width=device-width, initial-scale=1"><style>{css}</style></head>'
            f'<body class="app"><nav class="toolbar">'
            f'<button type="button" class="tab active" data-tab="settings">1. PV settings</button>'
            f'<button type="button" class="tab" data-tab="report" disabled title="click Make report first">2. Report</button>'
            f'<span class="gap"></span>'
            f'<label class="bar">From <input type="date" id="from" value="{first}"></label>'
            f'<label class="bar">To (including) <input type="date" id="to" value="{today}"></label>'
            f'<select id="source" title="where the numbers come from">'
            f'<option value="archiver">from the archiver</option>'
            f'<option value="csv">from a saved CSV file</option>'
            f'<option value="demo">demo (made-up data)</option></select>'
            f'<input type="text" id="csv" placeholder="CSV file, e.g. ~/dec.csv" hidden>'
            f'<label class="bar" title="also keep the numbers next to the report, to make it again without the archiver">'
            f'<input type="checkbox" id="savecsv"> keep numbers (CSV)</label>'
            f'<button type="button" id="make" class="make">Make report &#9654;</button></nav>'
            f'<div id="progress" hidden><div class="bar-out"><div class="bar-in"></div></div><span></span></div>'
            f'<main id="settings"><div id="settings-editor"></div></main>'
            f'<main id="report" hidden><p id="report-info"></p>'
            f'<iframe id="report-frame" title="report"></iframe></main>'
            f'<script id="report-config" type="application/json">{config_json}</script>'
            f'<script>{js}</script></body></html>')


def start_job(request):
    """
    Check the request of the page and start making the report in the background.

    Args:
        request: {"settings": {...}, "from": "2026-12-01", "to": "2026-12-14", "source": "archiver" | "csv" | "demo",
            "csv": path (for source csv), "savecsv": bool}

    Returns:
        "" when started, else a message for the page
    """
    # 1. check
    try:
        params = prepare_config(request["settings"], "PV report")
        since = parse_time(request["from"])
        until = parse_time(request["to"]) + datetime.timedelta(days=1)  # "to" day is included
    except (KeyError, TypeError, ValueError) as exc:
        return f"Cannot make the report: {exc}"
    if since >= until:
        return "The From date is after the To date."
    source = request.get("source", "archiver")
    csv_path = str(request.get("csv") or "").strip()
    if source == "csv" and not os.path.isfile(os.path.expanduser(csv_path)):
        return f"CSV file not found: {csv_path or '(empty)'} - give the full path, e.g. ~/dec.csv"
    with LOCK:
        if JOB["running"]:
            return "A report is being made already - wait until it is finished."
        JOB.update(running=True, done=0, total=0, text="starting ...", error="", path="", note="")

    # 2. make it in the background, so the page can ask for progress
    def progress(done, total, text):
        with LOCK:
            JOB.update(done=done, total=total, text=text)
            if "not reachable" in text:
                JOB["note"] = text + " The report below has no archiver data."

    def run():
        try:
            path, html = build_report(params, since, until, from_csv=csv_path if source == "csv" else None,
                                      save_csv=bool(request.get("savecsv")) and source == "archiver",
                                      demo=source == "demo", progress=progress)
            with LOCK:
                JOB.update(running=False, path=os.path.abspath(path), html=html, text="done", count=JOB["count"] + 1)
        except Exception as exc:  # report to the page instead of a silent failure
            traceback.print_exc()
            with LOCK:
                JOB.update(running=False, error=f"{type(exc).__name__}: {exc}", text="")

    threading.Thread(target=run, daemon=True).start()
    return ""


class Handler(BaseHTTPRequestHandler):
    """Answers the app page: / (the page), /make (start), /status (progress), /report (the newest report)."""

    params = None

    def send(self, code, body, kind="text/html; charset=utf-8"):
        data = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/":
            self.send(200, app_page(self.params))
        elif path == "/status":
            with LOCK:
                state = {k: JOB[k] for k in ("running", "done", "total", "text", "error", "path", "count", "note")}
            self.send(200, json.dumps(state), "application/json")
        elif path == "/report":
            with LOCK:
                html = JOB["html"]
            self.send(200 if html else 404, html or "<p>No report yet - click Make report.</p>")
        else:
            self.send(404, "<p>not found</p>")

    def do_POST(self):
        if self.path != "/make":
            self.send(404, "<p>not found</p>")
            return
        try:
            request = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        except ValueError:
            request = {}
        message = start_job(request)
        self.send(200, json.dumps({"ok": not message, "error": message}), "application/json")

    def log_message(self, fmt, *args):  # keep the Terminal quiet; the report steps print [PVREPORT] lines
        pass


def serve(port=8765, config_path=None, open_browser=True):
    """
    Start the app and (by default) open it in the browser.

    Args:
        port: first port to try; ports used by another program are skipped (then the next 9, then any free one)
        config_path: settings the page starts with (default: pvreport/config.json)
        open_browser: open the page in the browser

    Returns:
        the server (runs until Ctrl+C)

    Example:
        serve(8765)   # then open http://127.0.0.1:8765
    """
    # 1. a port nobody else uses (port 0 = let the computer choose a free one)
    Handler.params = load_config(config_path)
    server = None
    for p in ([port] + list(range(port + 1, port + 10)) if port else []) + [0]:
        if p and port_in_use(p):
            print(f"[PVREPORT] port {p} is used by another program - trying another")
            continue
        try:
            server = AppServer(("127.0.0.1", p), Handler)
            break
        except OSError:
            continue
    if server is None:
        raise OSError("no free port found")

    # 2. tell the user where the page is
    url = f"http://127.0.0.1:{server.server_port}/"
    line = "=" * 72
    print(f"{line}\n[PVREPORT] PV report app is running. Open this address in a web browser on THIS computer:\n"
          f"\n    {url}\n\n[PVREPORT] Reports are saved in {Handler.params.get('report_folder') or os.getcwd()}."
          f"\n[PVREPORT] Stop the app with Ctrl+C.\n{line}")
    if open_browser:
        threading.Timer(0.5, open_page, (url, server.server_port)).start()
    return server


class AppServer(ThreadingHTTPServer):
    """Web server that never shares its port with another program (the default would allow it on some systems)."""

    allow_reuse_address = False
    allow_reuse_port = False


def port_in_use(port):
    """
    Args:
        port: port number on this computer

    Returns:
        True when another program already answers on 127.0.0.1:port (or on localhost IPv6)
    """
    import socket
    for family, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        try:
            with socket.socket(family, socket.SOCK_STREAM) as s:
                s.settimeout(0.3)
                if s.connect_ex((host, port)) == 0:
                    return True
        except OSError:
            pass
    return False


def open_page(url, port):
    """
    Open the app in the browser; when that is not possible (server without screen, ssh), say what to do.

    Args:
        url: address of the app
        port: its port (for the ssh tunnel example)
    """
    no_screen = os.name == "posix" and not (os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY")) \
        and not os.path.exists("/System")  # macOS has no DISPLAY but does have a screen
    opened = False
    if not no_screen:
        try:
            opened = webbrowser.open(url)
        except Exception:
            opened = False
    if not opened:
        host = os.uname().nodename if hasattr(os, "uname") else "this-computer"
        user = os.environ.get("USER", "you")
        print(f"[PVREPORT] Could not open a browser here. Either:\n"
              f"  - open a browser on this computer (e.g. in NoMachine / the desktop) and go to {url}\n"
              f"  - or, on your own computer, run:  ssh -N -L {port}:127.0.0.1:{port} {user}@{host}\n"
              f"    then open {url} in your own browser (keep that ssh running)")


def main():
    parser = argparse.ArgumentParser(prog="python -m pvreport.app",
                                     description="PV report app: choose the PVs and make the report in the browser.")
    parser.add_argument("--port", type=int, default=8765, help="port on this computer (default 8765)")
    parser.add_argument("--config", help="settings to start with (default: pvreport/config.json)")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    args = parser.parse_args()
    server = serve(args.port, args.config, not args.no_browser)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n[PVREPORT] app stopped")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
