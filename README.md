# Workflow Automation

[![Tests](https://github.com/mardiansyahgunting1314/workflow-automation/actions/workflows/tests.yml/badge.svg)](https://github.com/mardiansyahgunting1314/workflow-automation/actions/workflows/tests.yml)

A small Python pipeline that turns raw CSV and Excel files into one clean, checked Excel report, once or every day at a set time.

Data from different people rarely looks the same: other column names, other date formats, decimal commas, typing errors. Tidying it by hand takes time, and mistakes slip through. This tool does the tidying and **explains every record it rejects**, so nothing disappears silently.

> I build internal automation like this at work. This repository is a separate, public version written from scratch. It contains no company code or data, and all sample data is made up.

## How it works

```text
data/input/*.csv, *.xlsx  →  Extract  →  Transform  →  Load  →  data/output/report-….xlsx
                             read as     tidy, check,   Summary, Clean,
                             text        remove         and Rejected
                                         duplicates     sheets
```

- **Raw files are only read**, never changed, moved, or deleted.
- **Every record is traceable** to its source file and row.
- **Unclear values are rejected, not guessed.** For example, `1.234,5` is not accepted as a number.
- **One broken file does not stop the rest.** It is listed in the summary and tried again on the next run.
- **Finished files are skipped** until their content changes.

## Quick start

You need Python 3.9 or newer.

```bash
git clone https://github.com/mardiansyahgunting1314/workflow-automation.git
cd workflow-automation
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m workflow_automation run --input samples
```

The two sample files contain 11 records. 5 are clean, and 6 are rejected for these reasons:

| Source | Reason |
| --- | --- |
| north-plots.csv row 4 | duplicate of north-plots.csv row 3 |
| north-plots.csv row 6 | planted_on is not a valid date: 2026-02-31 |
| north-plots.csv row 7 | dbh_cm is above 300: 412 |
| south-plots.csv row 4 | plot_id is missing |
| south-plots.csv row 5 | height_m is not a number: tall |
| south-plots.csv row 6 | status is not one of alive, dead, missing: sleeping |

## Use your own data

1. Put your files in `data/input`. Only the first sheet of an Excel file is read, and the first row must contain the headers.
2. Describe your columns in [`rules.json`](rules.json).
3. Run `python -m workflow_automation run`.

| Rule | Meaning |
| --- | --- |
| `type` | `text`, `number`, or `date` |
| `required` | reject the record when the value is empty |
| `aliases` | other headers that mean the same column |
| `min`, `max`, `whole` | limits for numbers |
| `formats` | accepted [date formats](https://docs.python.org/3/library/datetime.html#format-codes), tried in order; `YYYY-MM-DD` always works |
| `case`, `allowed` | `upper`, `lower`, or `title`; and the list of accepted values |

`key` lists the columns that identify a record. A second record with the same key in the same run is rejected as a duplicate.

## Run it every day

```bash
python -m workflow_automation schedule --at 07:00
```

The program must stay open. To start it from cron or Windows Task Scheduler instead, use the `run` command. It exits with `0` when all went well, `1` when a file failed, and `2` when the setup is wrong.

Folders and the time can also be set in a `.env` file; see [`.env.example`](.env.example). Every run is written to `data/output/workflow.log`.

## Good to know

- Thousands separators are not supported: `1,234` is read as 1.234.
- Duplicates are found within one run, not across earlier reports.
- To process all files again, delete `data/output/processed.json`.

## Development

```bash
pip install -r requirements-dev.txt
pytest
```

Built with pandas, openpyxl, python-dotenv, and schedule.

## Author

Made by [Mardiansyah Gunting](https://github.com/mardiansyahgunting1314). See the [project on my portfolio](https://mardiansyahgunting1314.github.io/personal/#/work/workflow-automation).

Released under the [MIT License](LICENSE).
