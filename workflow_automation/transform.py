"""Transform: tidy every value and split the records into clean and rejected."""
import re
from datetime import datetime

import pandas as pd

NUMBER = re.compile(r"[+-]?\d+(?:[.,]\d+)?")


def clean_value(text, rule):
    """Return the tidy value (None when empty), or raise ValueError with the reason."""
    text = " ".join(text.split())
    if not text:
        if rule.get("required"):
            raise ValueError("is missing")
        return None

    if rule["type"] == "number":
        if not NUMBER.fullmatch(text):
            raise ValueError(f"is not a number: {text}")
        number = float(text.replace(",", "."))
        if rule.get("whole"):
            if number != int(number):
                raise ValueError(f"is not a whole number: {text}")
            number = int(number)
        if "min" in rule and number < rule["min"]:
            raise ValueError(f"is below {rule['min']}: {text}")
        if "max" in rule and number > rule["max"]:
            raise ValueError(f"is above {rule['max']}: {text}")
        return number

    if rule["type"] == "date":
        day = re.sub(r" 00:00:00$", "", text)  # how a real Excel date arrives as text
        for pattern in ["%Y-%m-%d", *rule["formats"]]:
            try:
                return datetime.strptime(day, pattern).date()
            except ValueError:
                continue
        raise ValueError(f"is not a valid date: {text}")

    if rule.get("case"):
        text = getattr(text, rule["case"])()
    if rule.get("allowed") and text not in rule["allowed"]:
        raise ValueError(f"is not one of {', '.join(rule['allowed'])}: {text}")
    return text


def transform(data, rules):
    """Rejected records keep their original text and say why they were rejected."""
    clean, rejected, seen = [], [], {}
    for record in data.to_dict("records"):
        tidy, reasons = {}, []
        for column, rule in rules.columns.items():
            try:
                tidy[column] = clean_value(record[column], rule)
            except ValueError as reason:
                reasons.append(f"{column} {reason}")
        where = f"{record['source_file']} row {record['source_row']}"
        if not reasons and rules.key:
            key = tuple(tidy[column] for column in rules.key)
            if key in seen:
                reasons.append(f"duplicate of {seen[key]}")
            else:
                seen[key] = where
        if reasons:
            rejected.append({"reason": "; ".join(reasons), **record})
        else:
            clean.append({**tidy, "source_file": record["source_file"], "source_row": record["source_row"]})
    source = ["source_file", "source_row"]
    return (
        pd.DataFrame(clean, columns=[*rules.columns, *source], dtype=object),
        pd.DataFrame(rejected, columns=["reason", *source, *rules.columns], dtype=object),
    )
