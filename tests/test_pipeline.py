import json
import shutil
from datetime import date, datetime
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

from workflow_automation import __main__ as cli
from workflow_automation.pipeline import run
from workflow_automation.rules import Rules, RulesError, load_rules
from workflow_automation.transform import clean_value

ROOT = Path(__file__).parent.parent
RULES = load_rules(ROOT / "rules.json")
HEADER = "plot_id,tree_no,species,planted_on,dbh_cm,height_m,status\n"


@pytest.fixture
def folders(tmp_path):
    (tmp_path / "in").mkdir()
    return tmp_path / "in", tmp_path / "out"


def rows(report, sheet):
    values = list(load_workbook(report)[sheet].iter_rows(values_only=True))
    return [dict(zip(values[0], row)) for row in values[1:]]


def test_samples_give_the_report_shown_in_the_readme(folders):
    source, output = folders
    for path in (ROOT / "samples").glob("*.csv"):
        shutil.copy(path, source)
    result = run(source, output, RULES)
    assert (result.clean, result.rejected, result.failed) == (5, 6, 0)
    first = rows(result.report, "Clean")[0]
    assert (first["plot_id"], first["species"], first["planted_on"], first["status"]) == ("N-01", "Falcata", datetime(2026, 1, 12), "alive")
    assert [row["reason"] for row in rows(result.report, "Rejected")] == [
        "duplicate of north-plots.csv row 3",
        "planted_on is not a valid date: 2026-02-31",
        "dbh_cm is above 300: 412",
        "plot_id is missing",
        "height_m is not a number: tall",
        "status is not one of alive, dead, missing: sleeping",
    ]
    assert [(row["file"], row["records"], row["clean"], row["rejected"]) for row in rows(result.report, "Summary")] == [
        ("north-plots.csv", 6, 3, 3), ("south-plots.csv", 5, 2, 3)]


def test_raw_files_stay_untouched_and_run_once_until_they_change(folders):
    source, output = folders
    raw = source / "a.csv"
    raw.write_text(HEADER + "A,1,Teak,2026-01-01,5,4,alive\n")
    before = raw.read_bytes()
    assert run(source, output, RULES).clean == 1
    assert raw.read_bytes() == before
    assert run(source, output, RULES).report is None
    raw.write_text(HEADER + "A,1,Teak,2026-01-01,6,4,alive\n")
    assert run(source, output, RULES, now=datetime(2030, 1, 1)).clean == 1


def test_one_broken_file_does_not_stop_the_others_and_is_tried_again(folders):
    source, output = folders
    (source / "broken.xlsx").write_bytes(b"not a workbook")
    (source / "columns.csv").write_text("a,b\n1,2\n")
    (source / "empty.csv").write_text("")
    (source / "good.csv").write_text(HEADER + "A,1,Teak,2026-01-01,5,4,alive\n")
    result = run(source, output, RULES)
    assert (result.clean, result.failed) == (1, 3)
    assert run(source, output, RULES, now=datetime(2030, 1, 1)).failed == 3
    assert "no column for: plot_id" in rows(result.report, "Summary")[1]["note"]


def test_excel_input_with_real_dates_and_numbers(folders):
    source, output = folders
    book = Workbook()
    book.active.append(["Plot", "Tree", "Species", "Date", "DBH", "Height", "Status", "Remark"])
    book.active.append(["x-1", 7, "teak", datetime(2026, 3, 4), 5.5, None, "alive", "near the river"])
    book.save(source / "field.xlsx")
    result = run(source, output, RULES)
    row = rows(result.report, "Clean")[0]
    assert (row["tree_no"], row["planted_on"], row["dbh_cm"], row["height_m"]) == (7, datetime(2026, 3, 4), 5.5, None)
    assert rows(result.report, "Summary")[0]["note"] == "Ignored columns: Remark"


def test_text_that_looks_like_a_formula_stays_text(folders):
    source, output = folders
    (source / "a.csv").write_text(HEADER + '=1+1,1,Teak,2026-01-01,=2+2,4,alive\n=1+1,1,Teak,2026-01-01,5,4,alive\n')
    book = load_workbook(run(source, output, RULES).report)
    assert book["Clean"]["A2"].value == "=1+1"
    assert not any(cell.data_type == "f" for sheet in book for line in sheet for cell in line)


def test_source_rows_match_the_file_even_with_blank_lines(folders):
    source, output = folders
    (source / "a.csv").write_text(HEADER + "\n\nA,1,Teak,2026-01-01,5,4,alive\n")
    assert rows(run(source, output, RULES).report, "Clean")[0]["source_row"] == 4


@pytest.mark.parametrize("text, expected", [("12,5", 12.5), ("12.5", 12.5), ("-3", -3), ("", None)])
def test_numbers(text, expected):
    assert clean_value(text, {"type": "number"}) == expected


@pytest.mark.parametrize("text", ["1.234,5", "nan", "inf", "1e5", "12 cm"])
def test_unclear_numbers_are_rejected_not_guessed(text):
    with pytest.raises(ValueError):
        clean_value(text, {"type": "number"})


def test_dates_follow_the_listed_formats():
    rule = {"type": "date", "formats": ["%d/%m/%Y"]}
    assert clean_value("03/02/2026", rule) == date(2026, 2, 3)
    with pytest.raises(ValueError):
        clean_value("02-03-2026", rule)


@pytest.mark.parametrize("data", [
    {}, {"columns": {"a": {"type": "colour"}}}, {"columns": {"a": {"type": "date"}}},
    {"columns": {"a": {"type": "text"}}, "key": ["b"]},
    {"columns": {"a": {"type": "text", "aliases": ["x"]}, "b": {"type": "text", "aliases": ["X "]}}},
])
def test_bad_rules_are_explained(data):
    with pytest.raises(RulesError):
        Rules(data)


def test_command_line_exit_codes(folders, monkeypatch):
    source, output = folders
    monkeypatch.chdir(source.parent)
    arguments = ["run", "--input", str(source), "--output", str(output), "--rules", str(ROOT / "rules.json")]
    assert cli.main(arguments) == 0
    (source / "broken.xlsx").write_bytes(b"x")
    assert cli.main(arguments) == 1
    assert cli.main([*arguments[:-1], "nowhere.json"]) == 2
    assert cli.main(["schedule", *arguments[1:], "--at", "25:99"]) == 2


def test_a_failed_scheduled_run_does_not_stop_the_schedule(folders):
    options = cli._options(["schedule", "--input", "nowhere", "--output", str(folders[1]), "--rules", str(ROOT / "rules.json")])
    cli._run_safely(options)


def test_history_file_is_valid_json(folders):
    source, output = folders
    (source / "a.csv").write_text(HEADER + "A,1,Teak,2026-01-01,5,4,alive\n")
    run(source, output, RULES)
    assert [entry["file"] for entry in json.loads((output / "processed.json").read_text()).values()] == ["a.csv"]
