# PhonePe Pulse project

This project contains an offline, interactive PhonePe Pulse dashboard, analysis findings, the six supplied source CSVs, a reusable preparation script, and cleaned tables that can be loaded into Tableau or Power BI.

## Open the dashboard

Open `PhonePe_Pulse_Dashboard.html` in Chrome, Edge, or another modern browser. It is self-contained and does not need an internet connection. Use the filters at the top to select a year, quarter, metric, state, and transaction category. The state map is clickable.

## Prepared data files

- `state_quarter.csv`: state-quarter totals, registered users, YoY growth, shares, and per-user ratios.
- `category_quarter.csv`: state-quarter transaction category count, value, and average ticket.
- `district_quarter.csv`: district-quarter transaction count, value, and mapped registered users.
- `device_brand_quarter.csv`: state-quarter user counts by device brand. The source coverage ends in 2022 Q1.
- `top_transaction_quarter.csv` and `top_user_quarter.csv`: cleaned versions of the supplied top entity extracts.
- `data/raw/`: original six CSV extracts supplied with the project.
- `docs/PHONEPE DATA VISUALISATION BADM.pdf`: original project brief supplied by the user.

The transaction count and value fields are numeric. Transaction values use INR. The state and district identifiers are text labels with the original source spellings normalized to lowercase.

## Refresh from the supplied CSV extracts

Python 3.10 or later is required. The script defaults to the included `data/raw/` folder. Run:

```powershell
python .\build_phonepe_project.py
```

The script rewrites the prepared CSVs and the self-contained dashboard in this project folder. It checks that category totals reconcile to district transaction totals for every state-quarter before writing the dashboard. To use another source folder, pass its path: `python .\build_phonepe_project.py "C:\path\to\PhonePe"`.

## Tableau and Power BI

Use `state_quarter.csv`, `category_quarter.csv`, and `district_quarter.csv` as import tables. They are flat CSVs and can be connected directly in Tableau or Power BI. For a state-level map in those tools, assign the `state` text field an India state/union-territory geographic role. Keep category data separate from district data because the source does not provide district-by-category records.

## Definitions and limits

Coverage is 2018 Q1 through 2022 Q4. Registered users are the sum of district registered-user counts and do not represent active users. Growth compares the same quarter with the prior year. The project brief's Drive link was not needed because the six CSV extracts were provided locally. The map in the HTML dashboard uses approximate state tile positions, not legal boundaries.

For the findings and interpretation, see `Analysis_Findings.md`.

The original project brief is preserved in `docs/` for reference. Its instructions are treated as requirements for the deliverable, separate from the user's request to publish this project.

The source extracts are aggregated PhonePe Pulse data. The official PhonePe Pulse repository describes the data as available under the [Community Data License Agreement - Permissive - Version 2.0](https://github.com/PhonePe/pulse). This project preserves the supplied extracts and adds derived tables and visualizations.
