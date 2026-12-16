# Context: where the input comes from and what the notes should be

This file collects the background from the HXN GUI work that led to this repo, so the notetaker can be
developed without the original chat.

## Goal

Turn the HXN GUI activity log (`.jsonl`) and its screenshots into **organized, human-friendly beamline
notes**, shown as an **HTML notebook** where people can also add their own text, images and code.

- Notes should read like a logbook a scientist would write: what was done, when, what changed, what went
  wrong. Use plain language (chemist / spectroscopist), not computer-science jargon.
- The page must work offline at the beamline (one self-contained HTML file, no server, no internet).
- People add notes in the browser. Saving downloads a new HTML file that keeps their additions and can be
  edited again.

## Where the input comes from (HXN GUI, repo `pattammattel/hxn-gui`)

| What | Where (beamline) | Written by |
|---|---|---|
| Activity log, one file per GUI session | `/nsls2/data/hxn/legacy/users/hxn-control-gui_log/<YYYY-MM-DD>/hxn_gui_<YYYYMMDD_HHMMSS>.jsonl` (fallback `~/hxn-control-gui_log/...`) | `src/hxn-gui/gui_activity_log.py` |
| Screenshots after motor moves (Alignment, Energy Change tabs) | `<log dir>/<YYYY-MM-DD>/motor_snapshots/<HHMMSS_mmm>_<tab>.jpg` | `src/hxn-gui/motor_snapshot.py` |
| Screenshots from the "System Screenshots" buttons | `/data/users/current_user/screenshots/<name>_<dd-mm-YYYY-HH-MM-SS>.png` (fallback `~/screenshots`) | `src/hxn-gui/screenshots.py` |
| Scan log (every RunEngine run, QServer items) | `scans_<date>.jsonl` | `src/hxn-gui/scan_autolog.py` |
| Training-mode recordings | `<log dir>/training/<date>/session_<HHMMSS>/events.jsonl` + `screenshots/` | `src/hxn-gui/training_mode.py` |

The "All displays" screenshot stacks the (three, side-by-side) beamline displays vertically, so it fits a
notes page.

## Activity log format (`.jsonl`)

Line 1 is the session header; each further line is one event. A real example is in
`examples/sample_session.jsonl` (a 2.5 h session on 2026-12-15, MLL microscope).

Header:
```json
{"kind": "session", "start": "2026-12-15T10:30:56", "end": "2026-12-15T12:59:48", "login_user": "xf03id",
 "host": "xf03idc-ws8...", "n_events": 70,
 "proposal": {"proposal_num": "312345", "title": "...", "pi": "Doe", "cycle": "2026-3",
              "experimenters": "Jane Doe, John Smith", "sample_or_title": "..."},
 "session_type": "user", "microscope": "MLL"}
```

- `proposal` comes from the GUI's User Setup fields, else the proposal loaded with "load from proposal", else
  the bsui session metadata (`RE.md`: PI, experimenters, sample, data_session `pass-312345`, cycle)
  (hxn-gui `notes_details.proposal_context`). The sample file predates this and has empty proposal fields.
- `session_type` is `"alignment"` when the User Setup tick box "Alignment / maintenance / beamline time" is on, else `"user"`.
- Notes title: the proposal (`Proposal 312345 · <title>`) for user sessions, `Alignment / maintenance / beamline time` when
  `session_type` is alignment, otherwise the default title.

Every event has `time` (ISO, seconds), `kind`, `message`; most have `where` (GUI location, outermost tab
first, e.g. `"Alignment > MLL"`). Kinds seen:

| kind | meaning | extra fields |
|---|---|---|
| `session` | GUI started / restarted / closed, training mode on/off | |
| `tab` | user opened a tab (`"opened tab Alignment"`) | |
| `click` | button or menu clicked (`"clicked OSA OUT (+X)"`, `"menu: Restart"`) | `widget` (Qt objectName) |
| `value` | user changed a field (`"text_scan_plan = fly2dpd(...)"`) | `widget`, `value` |
| `status` | status-bar message: motor moves and results (`"mllosa.osax moved to 2600.0 um (OUT, reached)"`, `"... FAILED ..."`, `"C shutter closed"`) | |
| `positions` | motor snapshot ~2 s after motion stops: all motors of the tab + energy, ion chambers, scan ID | `trigger`, `positions` `{device: {motor: value or null}}`, `table` (text), `screenshot` (path, optional) |
| `screenshot` | screenshot button used | `display` (1-3 or null = all), `path` |
| `error` | error dialog or uncaught exception | `traceback` (full error report) |
| `scan` | scan started from the GUI | `plan`, `params` |
| `comment` | user note typed in the Log tab | `comment` |
| `plot` | XRF plot / erf fit / line center from the Plotting group | `plot` (`map`, `erf_fit`, `line_center`), `scan_ids`, `element`, `monitor`, `result` (e.g. `edge`, `fwhm_nm`, `center`), `figures` (PNG paths in `<log dir>/<date>/plots/`) |
| `proposal` | "load from proposal" used | `proposal` (title, cycle, PI last name, users) |
| `notes` | notes made with the GUI button | `path` |
| `warning` / `uncaught` | Python warnings / uncaught exceptions | file, line, traceback |

Notes on the data:
- Values are in the motor's own units (mostly µm; slits, detector stages in mm; energy in keV). The log
  writes `um`; show `µm`.
- `null` in `positions` = PV did not answer (shown as "not read").
- A `screenshot` event is followed by the `click` on the screenshot button in the same second (duplicate).
- `"menu: Restart"` is followed by `"GUI restarted"`.
- Tab switching is frequent and mostly noise; the area the user worked in is what matters.
- Position groups follow the bluesky profile names (`dcm`, `m1_hcm`, `m2_hfm`, `vms`, `ugap`, `ssa2`, `s5`,
  `mllosa`, `mllbs`, `vmll`, `hmll`, `smlld`, `zposa`, `zpbs`, `zps`, `fdet1`, `diff`, filters, `beam`).
  Note: S5 H/V are swapped at EPICS level; the log uses the profile names.

## Design decisions so far

- Python standard library only (runs with any Python 3.8+ at the beamline); the notebook is plain
  HTML + CSS + JavaScript embedded in one file.
- Rule-based note writing (no LLM yet): group events into sections by GUI area and time gaps, turn each
  event into a short sentence, list what changed between motor snapshots, highlight errors.
- Screenshots: embedded in the HTML (base64) when the file is found, so the notes are portable; otherwise
  a placeholder with the original path. Extra folders to search by file name: `image_dirs` / `--image-dir`.
- Settings in `notetaker/config.json`.
- The `.jsonl` log is read-only; all edits live in the HTML notebook. Edited generated lines keep their
  original text (`data-original`, shown on hover).
- Every generated line has an id (`data-item="s<section>-<line>"`), so people can add notes, pictures and
  code right after a line, and edit the line itself. Sections have `data-cell="s<n>"`; blocks people add
  get a unique `data-cell`.
- Edits are kept in the browser's localStorage (only the additions, edits and hidden sections, not the
  embedded screenshots) and restored on reload; "Save notebook" downloads the page with them built in.
  Additions already in a saved file are not restored twice.
- Phone photos are shrunk to 1600 px and stored as JPEG in the page.
- Printing: "Enlarge all images" (body class `big-images`) makes pictures full width; in print each one is
  at most 21 cm tall and kept on one page with its time.

## How the GUI starts the notetaker

hxn-gui (`notes_launcher.py`, settings in `notetaker.json`) runs this repo as a separate program in its own
pixi environment, so the environments never mix and the GUI never waits:

    pixi run --manifest-path <repo>/pixi.toml python -m notetaker <current log> --collect <log root>
        --out-dir <notes folder> --days 30 --link-images --image-dir ...

- Log tab button "Make Beamline Notes": saves the log, runs this in a background thread, opens the notes in
  Firefox. The same runs every 2 minutes in the background when something new was logged.
- GUI close / restart: started detached, so it finishes after the GUI has gone.
- Repo at the beamline: `/nsls2/data2/hxn/legacy/users/data_collection/auto-beamline-notetaker`.
- Notes go to `/data/users/current_user/notes/notes_<group>.html` (fallback `~/beamline_notes`); the GUI reads
  the path from the line `[NOTES] notebook -> <path>`.
- Without pixi, the GUI's Python runs it from the repo folder (standard library only).
Keep the command line (`python -m notetaker <log> -o <out> --image-dir <dir>`) stable: the GUI depends on it.

## Notebooks across GUI sessions (collect.py)

- At GUI start the user chooses alignment / beamline time or user experiment (+ proposal number, or later);
  hxn-gui `session_start.py`. This sets `session_type` and the proposal in every log header.
- One notebook per group, read from each log header: `proposal_<number>` (all sessions and days, looking back
  `collect_days`), `alignment_<date>`, `session_<date>` (no proposal). If the proposal is added later, that
  session moves to the proposal notebook at the next refresh.
- Ids are stable when sessions are added: `<session start>-s<n>` / `<session start>-s<n>-<k>`
  (e.g. `20261215T140000-s2-1`), so additions people made stay at their line. Notebook id = group key.
- Each refresh writes `<notebook>.html` and `<notebook>.html.stamp.js` (`window.notesStamp = "<made>"`). The
  page's **Live** mode loads the stamp with a `<script>` tag every 4 s (fetch does not work for pages opened
  from disk) and reloads once per new stamp, keeping scroll, open fold-outs, image size and Live; it does not
  reload while someone is typing.
- The GUI refreshes every `refresh_minutes` (2) or `live_seconds` (4, Log tab tick box), only when the log
  has new entries, and stops after `idle_hours` (2) without new entries until the next action.

## Ideas for later

- Read the scan log (`scans_<date>.jsonl`) too, and show scan IDs with their plans and results.
- Notes for a whole day / beamtime (several GUI sessions in one notebook).
- Optional AI summary of each section in plain language (on top of the rule-based notes).
- Export the notes to the NSLS-II e-logbook.

## Preferences of the main user (Ajith Pattammattel, HXN)

- Code style like X-AutoMap: plain functions rather than classes, settings in a JSON params dict,
  numbered step comments (`# 1. ...`), `[TAG]` prints, docstrings with Args / Returns / Example.
- Plain chemist / spectroscopist language in docs and UI text.
- Every generated output gets a visual check (look at the rendered page) before reporting results.
- When asking questions: keep them simple and give a short example scenario.
