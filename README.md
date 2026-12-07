# Hospital readmissions data quality dashboard

A data quality review of a 25,000-record, 65-field encoded hospital readmissions dataset. The case study asks which fields are ready for analysis and which require clarification from a data owner.

**[Download the reviewed dashboard](quality_dashboard.html)** · [Quality rule results](rule_results.csv) · [Original Power BI report](Healthcare%20Governance.pbix) · [Original PDF export](Healthcare%20Governance.pdf)

Open the downloaded HTML file in a browser. The dashboard contains aggregate counts and runs offline.

## Findings

| Check | Result | Interpretation |
| --- | ---: | --- |
| Pandas-null cells | 0 of 1,625,000 cells | Literal nulls are a distinct check from encoded unknown values. |
| Payer code marked `?` | 10,005 of 25,000 records (40.0%) | Clarify how the marker was assigned before analysing payer groups. |
| Medical specialty marked `?` | 12,295 of 25,000 records (49.2%) | Treat unknown specialties as a visible category in reporting. |
| Fields with one observed value | 5 of 65 fields | Review their usefulness for the analysis and retain them in the source extract. |
| Unusually long stays by the rule | 277 of 25,000 numeric records (1.1%) | The sample-based threshold identifies records for review. |

The original Power BI report and notebook show the initial profile. The reviewed dashboard includes explicit denominators and separates metadata questions, validation failures and statistical review flags. Counts across rules can overlap and use different units.

## Reproduce the review

```sh
python -m pip install pandas
python build_quality_report.py
```

The script reads the bundled encoded CSV and generates the dashboard and rule table. It checks numeric counts and the readmission flag, profiles constant fields, and surfaces encoded data gaps that are invisible to a literal null count.
