"""The rules file: which columns to expect and what counts as a valid value."""
import json
from pathlib import Path

TYPES = {"text", "number", "date"}
CASES = {"upper", "lower", "title"}


class RulesError(ValueError):
    """The rules file cannot be used."""


def header(name):
    """' Planting  Date ' -> 'planting_date', so headers match however they were typed."""
    return "_".join(str(name).strip().lower().replace("_", " ").split())


class Rules:
    def __init__(self, data):
        self.columns = data.get("columns") or {}
        self.key = data.get("key") or []
        if not self.columns:
            raise RulesError("the rules need at least one column")
        self.names = {}  # every accepted header -> column
        for column, rule in self.columns.items():
            if rule.get("type") not in TYPES:
                raise RulesError(f"{column}: type must be one of {', '.join(sorted(TYPES))}")
            if rule["type"] == "date" and not rule.get("formats"):
                raise RulesError(f"{column}: a date needs a list of formats")
            if rule.get("case") and rule["case"] not in CASES:
                raise RulesError(f"{column}: case must be one of {', '.join(sorted(CASES))}")
            for name in [column, *rule.get("aliases", [])]:
                if self.names.setdefault(header(name), column) != column:
                    raise RulesError(f"the header '{name}' is used by two columns")
        unknown = [column for column in self.key if column not in self.columns]
        if unknown:
            raise RulesError(f"key uses unknown columns: {', '.join(unknown)}")


def load_rules(path):
    try:
        return Rules(json.loads(Path(path).read_text(encoding="utf-8")))
    except FileNotFoundError:
        raise RulesError(f"rules file not found: {path}") from None
    except json.JSONDecodeError as error:
        raise RulesError(f"{path} is not valid JSON: {error}") from None
