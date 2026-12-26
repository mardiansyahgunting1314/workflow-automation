"""Extract: read a raw file as text, exactly as it was typed."""
import io
from pathlib import Path

import pandas as pd

from .rules import header

SUFFIXES = {".csv", ".xlsx"}


class FileError(ValueError):
    """A whole file cannot be read or does not have the expected columns."""


def find_files(folder):
    """Data files in the folder; hidden files and Excel's '~$' lock files are skipped."""
    return sorted(
        path for path in Path(folder).iterdir()
        if path.is_file() and path.suffix.lower() in SUFFIXES and not path.name.startswith((".", "~$"))
    )


def _read_csv(content):
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = content.decode("cp1252", errors="replace")
    first_line = text.split("\n", 1)[0]
    separator = max(",;\t", key=first_line.count)
    return pd.read_csv(io.StringIO(text), sep=separator, header=None, dtype=str, keep_default_na=False, skip_blank_lines=False)


def extract(name, content, rules):
    """Return the file's known columns as text, plus the source file and row of every record."""
    try:
        if name.lower().endswith(".csv"):
            table = _read_csv(content)
        else:
            table = pd.read_excel(io.BytesIO(content), header=None, dtype=str, keep_default_na=False)
    except Exception as error:  # the parsers raise many kinds; one bad file must not stop the run
        raise FileError(f"cannot be read ({error})") from error
    if table.empty:
        raise FileError("is empty")

    columns = [rules.names.get(header(value)) for value in table.iloc[0]]
    known = [column for column in columns if column]
    repeated = sorted({column for column in known if known.count(column) > 1})
    if repeated:
        raise FileError(f"has more than one column for: {', '.join(repeated)}")
    missing = [column for column, rule in rules.columns.items() if rule.get("required") and column not in known]
    if missing:
        raise FileError(f"has no column for: {', '.join(missing)}")

    body = table.iloc[1:].fillna("")
    data = pd.DataFrame(
        {column: body[columns.index(column)].astype(str).str.strip() if column in known else "" for column in rules.columns},
        index=body.index, dtype=object,
    )
    data.insert(0, "source_row", [index + 1 for index in body.index])
    data.insert(0, "source_file", name)
    ignored = [str(value) for value, column in zip(table.iloc[0], columns) if not column and str(value).strip()]
    filled = (data[list(rules.columns)] != "").any(axis=1)
    return data[filled].reset_index(drop=True), ignored
