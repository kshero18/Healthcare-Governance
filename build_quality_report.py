"""Profile the encoded readmissions data and generate an aggregate dashboard."""

import argparse
from html import escape
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent
COUNT_FIELDS = [
    "time_in_hospital", "num_lab_procedures", "num_procedures", "num_medications",
    "number_outpatient", "number_emergency", "number_inpatient", "number_diagnoses",
]
MARKERS = {
    "payer_code_?": "Payer code marked ?",
    "medical_specialty_?": "Medical specialty marked ?",
    "max_glu_serum_None": "Glucose serum result marked None",
    "A1Cresult_None": "A1C result marked None",
}


def profile(data):
    if data.empty:
        raise ValueError("The source dataset has no rows.")
    required = set(COUNT_FIELDS) | set(MARKERS) | {"readmitted"}
    missing = required - set(data.columns)
    if missing:
        raise ValueError(f"Missing required fields: {', '.join(sorted(missing))}.")

    n_rows, n_columns = data.shape
    counts = data[COUNT_FIELDS].apply(pd.to_numeric, errors="coerce")
    invalid_counts = counts.lt(0) | (counts.isna() & data[COUNT_FIELDS].notna())
    invalid_counts |= counts.mod(1).ne(0) & counts.notna()
    labels = pd.to_numeric(data["readmitted"], errors="coerce")
    days = counts["time_in_hospital"]
    deviation = days.std()
    outliers = days.sub(days.mean()).abs().gt(3 * deviation)
    constant = data.columns[data.nunique(dropna=True) == 1].tolist()
    rules = [
        ("Pandas-null cells", int(data.isna().sum().sum()), n_rows * n_columns, "cells", "Completeness"),
        ("Rows with invalid count values", int(invalid_counts.any(axis=1).sum()), n_rows, "rows", "Validity"),
        ("Rows with missing or non-binary readmission flag", int((~labels.isin([0, 1])).sum()), n_rows, "rows", "Validity"),
        ("Duplicate encoded rows after the first occurrence", int(data.duplicated().sum()), n_rows, "rows", "Uniqueness"),
        ("Fields with one non-null value", len(constant), n_columns, "columns", "Profiling"),
        ("Hospital stays beyond 3 sample standard deviations", int(outliers.sum()), int(days.count()), "rows", "Review flag"),
    ]
    markers = []
    for column, label in MARKERS.items():
        states = data[column].astype("string").str.strip().str.lower()
        if not states.dropna().isin(["true", "false"]).all():
            raise ValueError(f"{column}: expected encoded boolean values.")
        markers.append((label, int(states.eq("true").sum()), n_rows, "rows", "Encoded marker"))
    return rules, markers, constant


def write_dashboard(data, rules, markers, constant, path):
    cards = "\n".join(
        f"<article><span>{label}</span><strong>{value:,}</strong></article>"
        for label, value in [
            ("Records", len(data)), ("Fields", len(data.columns)),
            ("Pandas-null cells", rules[0][1]), ("Fields with one value", len(constant)),
        ]
    )
    bars = "\n".join(
        f'<div class="bar"><div><strong>{escape(label)}</strong><span>{count:,} of {base:,} · {count/base:.1%}</span></div>'
        f'<meter aria-label="{escape(label)}" value="{count}" max="{base}">{count} of {base}</meter></div>'
        for label, count, base, _, _ in markers
    )
    table = "\n".join(
        f"<tr><th scope='row'>{escape(label)}</th><td>{count:,}</td><td>{base:,} {unit}</td><td>{kind}</td></tr>"
        for label, count, base, unit, kind in rules
    )
    field_names = ", ".join(f"<code>{escape(field)}</code>" for field in constant)
    html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hospital readmissions data quality</title>
<style>
:root {{font-family: system-ui, sans-serif; color: #182d42; background: #edf2f5}}
* {{box-sizing: border-box}}
body {{margin: 0; line-height: 1.5}}
main {{max-width: 76rem; margin: auto; padding: clamp(1rem, 4vw, 3.5rem)}}
h1 {{font-size: clamp(1.8rem, 4vw, 3.1rem); line-height: 1.1; letter-spacing: -.035em; margin: .3em 0}}
h2 {{font-size: 1.2rem; margin: 0 0 1rem}}
p {{max-width: 74ch; color: #43576a; margin: 0 0 1rem}}
.cards {{display: grid; grid-template-columns: repeat(auto-fit, minmax(11rem, 1fr)); gap: 1rem; margin: 1.75rem 0}}
article, section {{background: white; border: 1px solid #d4dfe6; border-radius: .8rem; padding: 1.2rem}}
article strong {{display: block; font-size: 2rem}}
.grid {{display: grid; grid-template-columns: repeat(auto-fit, minmax(min(25rem, 100%), 1fr)); gap: 1rem}}
.bar {{margin: 1rem 0}}
.bar div {{display: flex; justify-content: space-between; gap: .8rem; flex-wrap: wrap}}
meter {{height: 1.1rem; width: 100%; accent-color: #17685c}}
meter::-webkit-meter-optimum-value {{background: #17685c}}
meter::-moz-meter-bar {{background: #17685c}}
table {{border-collapse: collapse; width: 100%; font-size: .88rem}}
th, td {{border-bottom: 1px solid #dce5ed; padding: .6rem .35rem; text-align: left; vertical-align: top}}
thead {{color: #43576a}}
details {{margin-top: 1.1rem; overflow-wrap: anywhere}}
footer {{margin-top: 1.25rem}}
</style>
</head>
<body><main>
<header><h1>Hospital readmissions data quality</h1><p>Assess the encoded dataset before using it for analysis.</p></header>
<div class="cards">{cards}</div>
<div class="grid">
<section><h2>Encoded unknown and None values</h2>
<p>These values are stored in indicator columns. Each bar uses all records as its denominator. A record may appear in more than one bar.</p>{bars}</section>
<section><h2>Rule results</h2>
<table><thead><tr><th scope="col">Check</th><th scope="col">Flagged</th><th scope="col">Checked</th><th scope="col">Type</th></tr></thead><tbody>{table}</tbody></table>
<details><summary>Fields with one observed value</summary><p>{field_names or "None found."}</p></details></section>
</div>
<footer><p>The stay-duration check flags statistical extremes for review. Source field definitions and clinical context are needed to resolve their meaning.</p></footer>
</main></body></html>"""
    path.write_text(html + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", nargs="?", type=Path, default=ROOT / "train.csv")
    parser.add_argument("--output-dir", type=Path, default=ROOT)
    args = parser.parse_args()
    data = pd.read_csv(args.dataset)
    rules, markers, constant = profile(data)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rules + markers, columns=["check", "flagged", "checked", "unit", "kind"]).to_csv(
        args.output_dir / "rule_results.csv", index=False
    )
    write_dashboard(data, rules, markers, constant, args.output_dir / "quality_dashboard.html")


if __name__ == "__main__":
    main()
