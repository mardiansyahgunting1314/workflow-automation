"""Load: write the Excel report."""
import os
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


def _sheet(book, title, columns, rows):
    sheet = book.create_sheet(title)
    for number, row in enumerate([columns, *rows], start=1):
        for position, value in enumerate(row, start=1):
            if value is None:
                continue
            cell = sheet.cell(number, position)
            if isinstance(value, str):
                cell.value = ILLEGAL_CHARACTERS_RE.sub("", value)
                cell.data_type = "s"  # text from a raw file must never become a live formula
            else:
                cell.value = value
                if isinstance(value, date):
                    cell.number_format = "yyyy-mm-dd"
            if number == 1:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="1C7A48")
    for position, column in enumerate(columns, start=1):
        longest = max([len(str(column)), *(len(str(row[position - 1])) for row in rows if row[position - 1] is not None)])
        sheet.column_dimensions[get_column_letter(position)].width = min(longest + 3, 60)
    sheet.freeze_panes = "A2"
    if rows:
        sheet.auto_filter.ref = sheet.dimensions


def write_report(path, summary, clean, rejected):
    """The report appears under its final name only once it is complete."""
    book = Workbook()
    book.remove(book.active)
    _sheet(book, "Summary", ["file", "records", "clean", "rejected", "note"], summary)
    _sheet(book, "Clean", list(clean.columns), clean.values.tolist())
    _sheet(book, "Rejected", list(rejected.columns), rejected.values.tolist())
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    partial = path.with_suffix(".partial")
    try:
        book.save(partial)
        os.replace(partial, path)
    finally:
        partial.unlink(missing_ok=True)
