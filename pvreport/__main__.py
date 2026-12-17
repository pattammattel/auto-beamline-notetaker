"""Command line: python -m pvreport [--since DATE] [--until DATE] [-o report.html] [--demo | --from-csv FILE]"""
import argparse

from . import make_report


def main():
    parser = argparse.ArgumentParser(prog="python -m pvreport",
                                     description="HTML report (printable as PDF) of archived beamline PVs.")
    parser.add_argument("--since", help="start, e.g. 2026-12-01 or '2026-12-01 08:00' (default: 14 days before --until)")
    parser.add_argument("--until", help="end, e.g. 2026-12-15 (default: now)")
    parser.add_argument("-o", "--out", help="HTML file to write (default: pv_report_<name>_<since>_<until>.html in the report_folder of the settings)")
    parser.add_argument("--config", help="settings JSON with the PV groups (default: pvreport/config.json)")
    parser.add_argument("--save-csv", help="also save the archiver data to this CSV file")
    parser.add_argument("--from-csv", help="make the report from a CSV file saved earlier (no archiver needed)")
    parser.add_argument("--demo", action="store_true", help="made-up data, to try the page without the archiver")
    args = parser.parse_args()
    make_report(args.since, args.until, args.out, args.config, args.from_csv, args.save_csv, args.demo)


if __name__ == "__main__":
    main()
