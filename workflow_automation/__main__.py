"""Command line: python -m workflow_automation run | schedule"""
import argparse
import logging
import os
import sys
import time
from logging.handlers import RotatingFileHandler
from pathlib import Path

import schedule
from dotenv import load_dotenv

from .pipeline import run
from .rules import RulesError, load_rules

log = logging.getLogger("workflow_automation")


def _options(argv):
    parser = argparse.ArgumentParser(prog="workflow_automation", description="Turn raw data files into one clean, checked Excel report.")
    parser.add_argument("command", choices=["run", "schedule"], help="run once now, or every day at a set time")
    parser.add_argument("--input", default=os.getenv("INPUT_DIR", "data/input"), help="folder with the raw files")
    parser.add_argument("--output", default=os.getenv("OUTPUT_DIR", "data/output"), help="folder for reports and the log")
    parser.add_argument("--rules", default=os.getenv("RULES_FILE", "rules.json"), help="rules file")
    parser.add_argument("--at", default=os.getenv("RUN_AT", "07:00"), help="time of the daily run, HH:MM")
    return parser.parse_args(argv)


def _start_log(output):
    Path(output).mkdir(parents=True, exist_ok=True)
    handlers = [logging.StreamHandler(), RotatingFileHandler(Path(output) / "workflow.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")]
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", handlers=handlers)


def _run_safely(options):
    """A scheduled run that fails is logged; the next day's run still happens."""
    try:
        run(options.input, options.output, load_rules(options.rules))
    except Exception:
        log.exception("The run failed")


def main(argv=None):
    load_dotenv(Path.cwd() / ".env")
    options = _options(argv)
    _start_log(options.output)
    try:
        rules = load_rules(options.rules)
        if options.command == "run":
            return 1 if run(options.input, options.output, rules).failed else 0
        schedule.every().day.at(options.at).do(_run_safely, options)
    except (RulesError, OSError, schedule.ScheduleValueError) as error:
        log.error("%s", error)
        return 2
    log.info("Waiting for the daily run at %s. Press Ctrl+C to stop.", options.at)
    try:
        while True:
            schedule.run_pending()
            time.sleep(1)
    except KeyboardInterrupt:
        return 0


if __name__ == "__main__":
    sys.exit(main())
