# auto-beamline-notetaker

Turns an HXN GUI session log (`.jsonl`) and its screenshots into organized, readable **beamline notes**:
one HTML notebook page you open in any browser, add your own notes to, and save or print as a PDF.

No installation beyond Python 3.8+ (standard library only), and no internet needed.

The repo also makes **PV reports** from the EPICS archiver (cryocooler, mono temperatures, beam stability,
vacuum, ...): see [PV reports from the archiver](#pv-reports-from-the-archiver).

## Pixi environment

From a computer with [Pixi](https://pixi.sh/) installed:

```bash
pixi install
pixi run test
pixi run example
pixi run report-demo
```

## Make notes from a session

```bash
python -m notetaker /nsls2/data/hxn/legacy/users/hxn-control-gui_log/2026-12-15/hxn_gui_20261215_103056.jsonl
```

This writes `notes_hxn_gui_20261215_103056.html` next to the log. Options:

| option | what it does |
|---|---|
| `-o notes.html` | where to write the notebook |
| `--image-dir FOLDER` | another folder to look for screenshots by file name (repeat for more), e.g. when the screenshots were copied to a laptop |
| `--config my_config.json` | other settings (see `notetaker/config.json`) |

Try it with the example in this repo:

```bash
python -m notetaker examples/sample_session.jsonl -o notes_demo.html
open notes_demo.html
```

(The example's screenshots only exist on the beamline computers, so here they show as grey placeholders with
their original path.)

From Python:

```python
from notetaker import make_notes
make_notes("hxn_gui_20261215_103056.jsonl", image_dirs=["/data/users/current_user/screenshots"])
```

## From the HXN GUI

When the GUI starts it asks: **alignment / beamline time** or **user experiment** (proposal number, taken from
the bluesky session if known, or "I'll add it later"). From then on the GUI keeps the notes up to date by itself:

- One notebook per **proposal**, covering all GUI sessions and days of the beamtime, so it continues after the
  GUI is closed and opened again: `/data/users/current_user/notes/notes_proposal_312345.html`.
  Alignment time: `notes_alignment_<date>.html`; no proposal yet: `notes_session_<date>.html`.
- Refreshed every 2 minutes, but only when something new was logged; after 2 hours without anything new it
  stops until the next action. Also refreshed when the GUI closes or restarts.
- Log tab: **Make Beamline Notes** (make now and open in Firefox) and **Live notes (4 s)** (check every 4 s).
- The live notebook links the screenshots on the beamline disk instead of copying them in, so it stays small.

The GUI runs this repo in its own pixi environment (settings in hxn-gui `src/hxn-gui/notetaker.json`):

```bash
python -m notetaker <current log> --collect <log root> --out-dir <notes folder> --link-images
```

## What the notes contain

- **Title**: the proposal (number and title) for user experiments, or "Alignment / maintenance / beamline time" when the
  "Alignment / maintenance / beamline time" box was ticked in the GUI's User Setup tab.

- **Session summary**: proposal number and title, PI, cycle, experimenters, sample, date, time, microscope,
  account, GUI areas used, counts (motor moves, position records, screenshots, scan plans, XRF plots, errors), a red **Needs attention** box listing each
  error once with the times it happened, and the scan plans.
- **Sections**, one per stretch of work in one GUI area (e.g. "10:57–10:58 Alignment › MLL"). A new section
  starts when you work in another area or after a pause of more than 5 minutes. Tab switching is left out.
- In each section, one line per action: buttons clicked, values set, motor moves and their results (green when
  reached, orange when refused or failed), errors (red, with the full error report folded away), scan plans
  as code.
- **Motor position records**: what changed since the previous record (large changes listed, small drifts
  folded away), all positions in a fold-out table, and the screenshot taken after the move.
- **XRF plots** (Plot, Erf fit, Line center): scan, element, result (edge position and FWHM, line center) and
  the saved figure.
- **Screenshots** are embedded in the page, so the notebook file can be copied or e-mailed and still shows
  them. Click a picture to see it full size.

## Adding your own notes in the browser

- **Inside a section, after any line**: move the mouse over the line and use **+ Note**, **+ Picture** or
  **+ Code**. Example: after "10:57:45 Clicked OSA OUT (+X)" add the note "moved out slow".
- **Between sections**: move the mouse just under a section, or use the buttons at the bottom of the page.
- **Edit a generated line**: **✎ Edit** (or double-click the line). Enter to finish, Esc to undo. The line is
  marked *edited*, and the original text is kept (hover over the line to see it).
- **Pictures**: drop a file, paste (Ctrl+V / ⌘V) or choose a file. Phone photos: AirDrop or e-mail them to
  the computer first. Large photos are shrunk to 1600 pixels and stored as JPEG to keep the file small. For
  iPhone HEIC photos use Safari, or send them as JPEG ("Most Compatible").
- **Hide** a section you do not need (top-right corner of the section). Your own blocks can be moved (↑ ↓)
  or deleted (✕).

Your additions are kept in this browser automatically (on this computer). To keep them for good, or to
share them, use **Save notebook**: it downloads a new HTML file that contains everything and can be edited
again later.

The original `.jsonl` log is never changed. The notebook is a separate file.

## Seeing the newest notes

- **Update now** loads the newest notes the GUI wrote (your scroll position and open fold-outs are kept).
- **Live** checks every 4 seconds and loads the notes when they changed; it waits while you are typing.
  Tick **Live notes (4 s)** in the GUI's Log tab so the GUI writes them that often.

## Printing / PDF

- **Open all details** unfolds the position tables and error reports (closed fold-outs are not printed).
- **Enlarge all images** shows every screenshot and picture at full width. When printing, each picture then
  fills the page width but stays on one page together with its time.
- **Print / PDF** opens the print dialog ("Save as PDF" in the dialog). The buttons and editing controls are
  not printed.

## PV reports from the archiver

**New users: start with the [user guide](docs/pv_report_guide.html)** (open `docs/pv_report_guide.html` in a browser):
step-by-step, with screenshots and copy buttons for the commands.

`python -m pvreport` reads beamline PVs from the EPICS archiver (with `arvpyf`) and writes one HTML page,
like the HXN CSS reports: one page per group (storage ring beam, cryocooler, mono temperature and vacuum,
beam stability X / Y, M1 mirror temperature, FE xBPM sigma, B/C-hutch xBPM sigma, orbit feedback, flight tube), each with stacked charts on one
time axis, a table (last, lowest, highest, average, change per day) and a box for your notes.
**Print / PDF** in the page makes the PDF (one landscape page per group); **Save page** keeps your notes.

```bash
pixi run report --since 2026-12-01 --until 2026-12-15                      # beamline computer (archiver)
pixi run report --since 2026-12-01 --until 2026-12-15 --save-csv dec.csv   # ... and keep the numbers
pixi run report --since 2026-12-01 --until 2026-12-15 --from-csv dec.csv   # any computer, no archiver
pixi run report-demo                                                       # made-up data -> examples/pv_report_demo.html
```

Without `--since` / `--until` it shows the last 14 days. Move the mouse over a chart to read the values at
that time. "Change per day" is a straight-line fit since the last big jump (refill, pump-down), e.g. the LN2
level in %/day or the flight tube leak in Torr/day.

### Your own PV list (PV settings tab)

The **PV settings** tab in the report page lets you choose which PVs are in the report, without editing JSON:

- Change page titles, labels, PV names and units; tick *Change per day*, *Log scale*, *Name checked*; add
  reference lines (e.g. `0.3, 5`); add, move (↑ ↓) or delete PVs and pages.
- **Name** each set of settings, e.g. "Cryocooler only" or "Proposal 312345". **New** starts empty settings,
  **Copy** copies the current ones; pick between them in the *Settings* list. They are kept in this browser
  (on this computer).
- **Export** saves the current settings as a `.json` file (e.g. `cryocooler_only.json`); **Import…** reads one
  back (also on another computer, or one a colleague sent). **Use this report's settings** undoes your changes.
- To make a report with them, put the file in this folder and run
  `pixi run report --config cryocooler_only.json --since 2026-12-01 --until 2026-12-15`. The report is then
  called `pv_report_cryocooler_only_20261201_20261215.html`.
- **Report save folder**: where the report is written (e.g. `/nsls2/data/hxn/shared/reports` or `~/pv_reports`;
  made if missing). Empty = the folder you run the command in. With this in the `.json` file a scheduled job
  only needs `pixi run report --config cryocooler_only.json` (last 14 days, saved in that folder). `-o` still
  wins when given.

To start without the archiver, open `examples/pv_report_demo.html` (made-up data, kept in the repo) and use its
PV settings tab. `pixi run report-demo` makes it again.

The standard PVs are in `pvreport/config.json` (`groups` → `pvs`). Each PV says where its name was found
(`source`, files in `hxn-profile-collection/startup`). `"confirmed": false` means the name came from a plot
label in the CSS reports or is a guess; a PV with `"pv": "ADD-PV-NAME-HERE"` is not known yet: type the
archiver name over it (cryocooler pressures,
temperatures and flow, mono and M1 thermocouples, chamber O2). The first page of the report lists both, and
PVs that gave no data.

## Files

| file | what it is |
|---|---|
| `notetaker/read_log.py` | reads the `.jsonl` log and the settings |
| `notetaker/build_notes.py` | rules that turn events into sections and readable lines |
| `notetaker/render_html.py` | writes the HTML page (embeds screenshots, CSS and JavaScript) |
| `notetaker/assets/notebook.css`, `notebook.js` | look of the page, and the editing in the browser |
| `notetaker/config.json` | settings: pause that starts a new section, size of "small" changes, units, ... |
| `examples/sample_session.jsonl` | a real 2.5 h session (15 Dec 2026, MLL) |
| `examples/pv_report_demo.html` | PV report with made-up data (Dec 1-14, 2026), to try the page and the PV settings tab |
| `docs/context.md` | where the logs come from (HXN GUI), their format, and the design decisions |
| `pvreport/get_data.py` | PV data from the archiver, a CSV file, or demo data |
| `pvreport/render_report.py` | writes the PV report page (charts, tables, notes) |
| `pvreport/assets/report.css`, `report.js` | look of the report, value read-out, Print / PDF, Save page |
| `docs/pv_report_guide.html`, `docs/images/` | user guide for the PV report (plain language, screenshots) |
| `pvreport/assets/settings.js` | the PV settings tab: edit, name, import and export settings |
| `pvreport/config.json` | archiver address, time zone, and the PV groups |

## Tests

```bash
python -m unittest discover -s tests
```
