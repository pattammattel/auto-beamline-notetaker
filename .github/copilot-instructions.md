# Copilot instructions: auto-beamline-notetaker

Read `docs/context.md` first: it explains where the input comes from (the HXN GUI activity log `.jsonl`
and its screenshots, repo `pattammattel/hxn-gui`), the log format, and the design decisions so far.
`README.md` describes what the tool does for users.

## What this repo does
`python -m notetaker <log.jsonl>` turns an HXN GUI session log into one self-contained HTML notebook:
session summary, sections of readable lines, motor-position changes, embedded screenshots. People edit lines
and add notes / pictures / code in the browser and save a new HTML file. The `.jsonl` log is never changed.

## Rules
- Python standard library only; the page is plain HTML + CSS + JavaScript, works offline (no CDN, no server).
- Exception, `pvreport` (PV reports from the archiver): needs `arvpyf` (Pixi), and `pixi run report-app` runs a small
  stdlib web server on 127.0.0.1 (a browser page cannot read the archiver). The report files it writes still work
  offline. Check it with `pixi run report-demo` and the app's demo data.
- Code style (X-AutoMap style): plain functions rather than classes, settings in `notetaker/config.json`
  as a params dict, numbered step comments (`# 1. ...`), `[NOTES]` prints, docstrings with
  Args / Returns / Example.
- Plain language in UI text and docs (the main user is a chemist / spectroscopist, not a software engineer).
- After changing the output, build the example and look at it before reporting:
  `python -m notetaker examples/sample_session.jsonl -o notes_demo.html` (for printing, check a PDF too).
- Tests: `python -m unittest discover -s tests`.
- When asking the user a question, keep it simple and give a short example.
