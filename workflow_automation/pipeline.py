"""One run: every new file goes through extract, transform and load."""
import hashlib
import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Optional

import pandas as pd

from .extract import FileError, extract, find_files
from .load import write_report
from .transform import transform

log = logging.getLogger(__name__)
HISTORY = "processed.json"


@dataclass
class Result:
    report: Optional[Path] = None
    clean: int = 0
    rejected: int = 0
    failed: int = 0


def _read_history(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def _write_history(path, history):
    partial = path.with_suffix(".partial")
    partial.write_text(json.dumps(history, indent=2), encoding="utf-8")
    os.replace(partial, path)


def run(input_dir, output_dir, rules, now=None):
    """Raw files are only read. A file is remembered by its content, so a changed file runs again."""
    input_dir, output_dir = Path(input_dir), Path(output_dir)
    if not input_dir.is_dir():
        raise FileNotFoundError(f"input folder not found: {input_dir}")
    now = now or datetime.now()
    history = _read_history(output_dir / HISTORY)
    result, tables, summary, done = Result(), [], [], {}

    for path in find_files(input_dir):
        try:
            content = path.read_bytes()
            digest = hashlib.sha256(content).hexdigest()
            if digest in history or digest in done:
                log.info("%s: already processed, skipped", path.name)
                continue
            table, ignored = extract(path.name, content, rules)
        except (FileError, OSError) as error:
            log.error("%s %s", path.name, error)
            summary.append([path.name, 0, 0, 0, f"Not processed: {error}"])
            result.failed += 1
            continue
        if ignored:
            log.warning("%s: ignored columns: %s", path.name, ", ".join(ignored))
        tables.append(table)
        done[digest] = path.name
        summary.append([path.name, len(table), 0, 0, f"Ignored columns: {', '.join(ignored)}" if ignored else None])

    if not summary:
        log.info("No new files in %s", input_dir)
        return result

    raw = pd.concat(tables, ignore_index=True) if tables else pd.DataFrame(columns=["source_file", "source_row", *rules.columns])
    clean, rejected = transform(raw, rules)
    for row in summary:
        row[2] = int((clean["source_file"] == row[0]).sum())
        row[3] = int((rejected["source_file"] == row[0]).sum())
    result.clean, result.rejected = len(clean), len(rejected)
    result.report = output_dir / f"report-{now:%Y-%m-%d-%H%M%S}.xlsx"
    write_report(result.report, summary, clean, rejected)
    if done:
        stamp = now.isoformat(timespec="seconds")
        _write_history(output_dir / HISTORY, {**history, **{digest: {"file": name, "at": stamp} for digest, name in done.items()}})
    log.info("%s: %d clean, %d rejected, %d files failed", result.report, result.clean, result.rejected, result.failed)
    return result
