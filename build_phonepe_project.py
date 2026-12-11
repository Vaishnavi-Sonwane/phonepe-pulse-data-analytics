from __future__ import annotations

import csv
import html
import json
import sys
from collections import defaultdict
from pathlib import Path


OUTPUT_DIR = Path(__file__).resolve().parent
DEFAULT_SOURCE = OUTPUT_DIR / "data" / "raw"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def number(row: dict[str, str], key: str) -> float:
    value = row.get(key, "")
    return float(value) if value else 0.0


def write_csv(path: Path, fields: list[str], rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def build(source_dir: Path) -> None:
    required = {
        name: source_dir / f"{name}.csv"
        for name in (
            "aggregated_transaction",
            "aggregated_user",
            "map_transaction",
            "map_user",
            "top_transaction",
            "top_user",
        )
    }
    missing = [str(path) for path in required.values() if not path.exists()]
    if missing:
        raise FileNotFoundError("Missing required CSV files:\n" + "\n".join(missing))

    aggregated_txn = read_csv(required["aggregated_transaction"])
    aggregated_user = read_csv(required["aggregated_user"])
    map_txn = read_csv(required["map_transaction"])
    map_user = read_csv(required["map_user"])
    top_txn = read_csv(required["top_transaction"])
    top_user = read_csv(required["top_user"])

    category_totals: dict[tuple[str, int, int, str], list[float]] = defaultdict(lambda: [0.0, 0.0])
    for row in aggregated_txn:
        key = (row["states"], int(row["year"]), int(row["quarter"]), row["trans_type"])
        category_totals[key][0] += number(row, "trans_counts")
        category_totals[key][1] += number(row, "amount")

    state_totals: dict[tuple[str, int, int], list[float]] = defaultdict(lambda: [0.0, 0.0])
    for row in map_txn:
        key = (row["states"], int(row["year"]), int(row["quarter"]))
        state_totals[key][0] += number(row, "trans_counts")
        state_totals[key][1] += number(row, "amount")

    state_users: dict[tuple[str, int, int], float] = defaultdict(float)
    district_users: dict[tuple[str, str, int, int], float] = defaultdict(float)
    for row in map_user:
        state = row["states"]
        district = row["district"]
        year, quarter = int(row["year"]), int(row["quarter"])
        users = number(row, "registered_user_counts")
        state_users[(state, year, quarter)] += users
        district_users[(state, district, year, quarter)] += users

    periods = sorted({(year, quarter) for _, year, quarter in state_totals})
    period_totals: dict[tuple[int, int], list[float]] = defaultdict(lambda: [0.0, 0.0, 0.0])
    for (state, year, quarter), (count, amount) in state_totals.items():
        total = period_totals[(year, quarter)]
        total[0] += count
        total[1] += amount
        total[2] += state_users.get((state, year, quarter), 0.0)

    state_rows: list[dict] = []
    for (state, year, quarter), (count, amount) in sorted(state_totals.items()):
        state_rows.append(
            {
                "state": state,
                "year": year,
                "quarter": quarter,
                "quarter_label": f"{year} Q{quarter}",
                "transaction_count": round(count),
                "transaction_value_inr": round(amount, 2),
                "average_ticket_inr": round(amount / count, 2) if count else 0,
                "registered_users": round(state_users.get((state, year, quarter), 0.0)),
            }
        )
    by_state = {(r["state"], r["year"], r["quarter"]): r for r in state_rows}
    for row in state_rows:
        cur = (row["state"], row["year"], row["quarter"])
        prior = (row["state"], row["year"] - 1, row["quarter"])
        old = by_state.get(prior)
        row["transaction_count_yoy_pct"] = round(row["transaction_count"] / old["transaction_count"] - 1, 6) if old and old["transaction_count"] else ""
        row["transaction_value_yoy_pct"] = round(row["transaction_value_inr"] / old["transaction_value_inr"] - 1, 6) if old and old["transaction_value_inr"] else ""
        national = period_totals[(row["year"], row["quarter"])]
        row["transaction_count_share"] = round(row["transaction_count"] / national[0], 8) if national[0] else 0
        row["transaction_value_share"] = round(row["transaction_value_inr"] / national[1], 8) if national[1] else 0
        row["transactions_per_registered_user"] = round(row["transaction_count"] / row["registered_users"], 4) if row["registered_users"] else ""
        row["value_per_registered_user_inr"] = round(row["transaction_value_inr"] / row["registered_users"], 2) if row["registered_users"] else ""

    category_rows: list[dict] = []
    for (state, year, quarter, category), (count, amount) in sorted(category_totals.items()):
        category_rows.append(
            {
                "state": state,
                "year": year,
                "quarter": quarter,
                "quarter_label": f"{year} Q{quarter}",
                "transaction_type": category,
                "transaction_count": round(count),
                "transaction_value_inr": round(amount, 2),
                "average_ticket_inr": round(amount / count, 2) if count else 0,
            }
        )

    district_rows: list[dict] = []
    for row in map_txn:
        state, district = row["states"], row["district"]
        year, quarter = int(row["year"]), int(row["quarter"])
        district_rows.append(
            {
                "state": state,
                "district": district,
                "year": year,
                "quarter": quarter,
                "quarter_label": f"{year} Q{quarter}",
                "transaction_count": round(number(row, "trans_counts")),
                "transaction_value_inr": round(number(row, "amount"), 2),
                "registered_users": round(district_users.get((state, district, year, quarter), 0.0)),
            }
        )

    user_brand_rows = [
        {
            "state": r["states"],
            "year": int(r["year"]),
            "quarter": int(r["quarter"]),
            "quarter_label": f"{r['year']} Q{r['quarter']}",
            "device_brand": r["brand"],
            "user_count": round(number(r, "user_counts")),
            "brand_share": round(number(r, "percentage"), 8),
        }
        for r in aggregated_user
    ]

    top_txn_rows = [
        {
            "state": r["states"],
            "district": r["district"],
            "year": int(r["year"]),
            "quarter": int(r["quarter"]),
            "transaction_count": round(number(r, "trans_counts")),
            "transaction_value_inr": round(number(r, "amount"), 2),
        }
        for r in top_txn
    ]
    top_user_rows = [
        {
            "state": r["states"],
            "district": r["district"],
            "year": int(r["year"]),
            "quarter": int(r["quarter"]),
            "registered_users": round(number(r, "registered_user_counts")),
        }
        for r in top_user
    ]

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    write_csv(OUTPUT_DIR / "state_quarter.csv", list(state_rows[0].keys()), state_rows)
    write_csv(OUTPUT_DIR / "category_quarter.csv", list(category_rows[0].keys()), category_rows)
    write_csv(OUTPUT_DIR / "district_quarter.csv", list(district_rows[0].keys()), district_rows)
    write_csv(OUTPUT_DIR / "device_brand_quarter.csv", list(user_brand_rows[0].keys()), user_brand_rows)
    write_csv(OUTPUT_DIR / "top_transaction_quarter.csv", list(top_txn_rows[0].keys()), top_txn_rows)
    write_csv(OUTPUT_DIR / "top_user_quarter.csv", list(top_user_rows[0].keys()), top_user_rows)

    latest = max(periods)
    latest_states = [r for r in state_rows if (r["year"], r["quarter"]) == latest]
    latest_categories = [r for r in category_rows if (r["year"], r["quarter"]) == latest]
    transactions = period_totals[latest][0]
    value = period_totals[latest][1]
    prior_year = (latest[0] - 1, latest[1])
    count_yoy = transactions / period_totals[prior_year][0] - 1 if prior_year in period_totals else None
    value_yoy = value / period_totals[prior_year][1] - 1 if prior_year in period_totals else None

    # Validate one-to-one aggregation between state category totals and district map totals.
    category_state: dict[tuple[str, int, int], list[float]] = defaultdict(lambda: [0.0, 0.0])
    for (state, year, quarter, _category), values in category_totals.items():
        category_state[(state, year, quarter)][0] += values[0]
        category_state[(state, year, quarter)][1] += values[1]
    mismatch = []
    for key, map_value in state_totals.items():
        category_value = category_state[key]
        if abs(category_value[0] - map_value[0]) > 1 or abs(category_value[1] - map_value[1]) > 10:
            mismatch.append(key)
    if mismatch:
        raise ValueError(f"Category and district totals do not reconcile for {len(mismatch)} state-quarter keys")

    data_json = json.dumps(
        {"states": state_rows, "categories": category_rows, "districts": district_rows},
        ensure_ascii=False,
        separators=(",", ":"),
    ).replace("</", "<\\/")
    html_path = OUTPUT_DIR / "PhonePe_Pulse_Dashboard.html"
    html_path.write_text(make_dashboard(data_json, latest, latest_states, latest_categories, transactions, value, count_yoy, value_yoy), encoding="utf-8")

    print(f"Built dashboard: {html_path}")
    print(f"Prepared rows: states={len(state_rows):,}, categories={len(category_rows):,}, districts={len(district_rows):,}, device brands={len(user_brand_rows):,}")
    print(f"Latest period: {latest[0]} Q{latest[1]} | {transactions:,.0f} transactions | INR {value:,.0f}")
    print(f"State/category-to-district reconciliation: PASS ({len(state_totals):,} state-quarters)")


def make_dashboard(data_json: str, latest: tuple[int, int], latest_states: list[dict], latest_categories: list[dict], transactions: float, value: float, count_yoy: float | None, value_yoy: float | None) -> str:
    state_names = sorted({r["state"] for r in latest_states})
    state_options = "".join(f'<option value="{html.escape(s)}">{html.escape(s.replace("-", " ").title())}</option>' for s in state_names)
    year_options = "".join(f'<option value="{y}" {"selected" if y == latest[0] else ""}>{y}</option>' for y in sorted({r["year"] for r in latest_states}, reverse=True))
    q_options = "".join(f'<option value="{q}" {"selected" if q == latest[1] else ""}>Q{q}</option>' for q in range(1, 5))
    metrics = [
        ("transaction_count", "Transaction count"),
        ("transaction_value_inr", "Transaction value"),
        ("average_ticket_inr", "Average ticket size"),
        ("transaction_count_yoy_pct", "Transaction count YoY growth"),
        ("transaction_value_yoy_pct", "Transaction value YoY growth"),
        ("transaction_count_share", "Share of India transaction count"),
        ("transaction_value_share", "Share of India transaction value"),
        ("registered_users", "Registered users"),
        ("transactions_per_registered_user", "Transactions per registered user"),
        ("value_per_registered_user_inr", "Value per registered user"),
    ]
    metric_options = "".join(f'<option value="{code}">{label}</option>' for code, label in metrics)
    latest_label = f"{latest[0]} Q{latest[1]}"
    count_growth = f"{count_yoy:+.1%}" if count_yoy is not None else "n/a"
    value_growth = f"{value_yoy:+.1%}" if value_yoy is not None else "n/a"
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>PhonePe Pulse | Data Analytics</title>
<style>
:root{{--bg:#f4f5fb;--ink:#1d2233;--muted:#6f7485;--purple:#5f259f;--purple2:#8550c7;--line:#e6e7ef;--card:#fff;--teal:#20a78a;--red:#db6575;--gold:#dfa545}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--ink);font-family:Inter,"Segoe UI",Arial,sans-serif;font-size:14px}}.wrap{{max-width:1500px;margin:0 auto;padding:30px 34px 42px}}header{{display:flex;justify-content:space-between;align-items:center;margin-bottom:22px}}.brand{{display:flex;align-items:center;gap:14px}}.logo{{width:44px;height:44px;border-radius:14px;background:linear-gradient(145deg,#6128a5,#9b65d5);display:grid;place-items:center;color:white;font-weight:800;font-size:18px;box-shadow:0 8px 20px #5f259f35}}h1{{font-size:25px;letter-spacing:-.5px;margin:0 0 3px}}.sub{{color:var(--muted);font-size:13px}}.asof{{color:var(--muted);font-size:12px}}.filters{{display:flex;gap:12px;align-items:end;background:var(--card);padding:15px 18px;border:1px solid var(--line);border-radius:15px;margin-bottom:16px;box-shadow:0 2px 7px #1c244009}}.filter{{display:flex;flex-direction:column;gap:6px;min-width:125px}}.filter label{{font-size:10px;text-transform:uppercase;letter-spacing:.08em;font-weight:700;color:var(--muted)}}select{{border:1px solid #dedee8;border-radius:9px;background:#fff;color:var(--ink);padding:9px 30px 9px 10px;font-size:12px;outline:none}}select:focus{{border-color:var(--purple)}}.periodnote{{margin-left:auto;font-size:11px;color:var(--muted);align-self:center}}.cards{{display:grid;grid-template-columns:repeat(4,1fr);gap:13px;margin-bottom:15px}}.card,.panel{{background:var(--card);border:1px solid var(--line);border-radius:15px;box-shadow:0 2px 7px #1c244008}}.kpi{{padding:17px 19px;min-height:102px}}.kpi-label{{color:var(--muted);font-size:11px;font-weight:650}}.kpi-value{{font-size:25px;font-weight:750;letter-spacing:-.5px;margin:8px 0 4px}}.kpi-sub{{font-size:11px;color:var(--muted)}}.positive{{color:var(--teal)}}.negative{{color:var(--red)}}.grid{{display:grid;grid-template-columns:1.1fr 1fr 1fr;gap:14px;margin-bottom:14px}}.panel{{padding:16px 18px;min-width:0}}.panel.wide{{grid-column:span 2}}.panel-title{{font-size:14px;font-weight:720;margin:0}}.panel-desc{{font-size:11px;color:var(--muted);margin:4px 0 12px}}.panel-head{{display:flex;justify-content:space-between;align-items:center}}#map{{width:100%;height:348px}}.tile{{stroke:#fff;stroke-width:2;rx:5;cursor:pointer;transition:opacity .15s}}.tile:hover{{stroke:#242039;stroke-width:3}}.tile-label{{font-size:8px;fill:white;pointer-events:none;font-weight:700;text-anchor:middle;paint-order:stroke;stroke:#332949;stroke-width:1.4px;stroke-linejoin:round}}.map-empty{{fill:#f3f0f8;stroke:#fff;stroke-width:2;rx:5}}.legend{{display:flex;align-items:center;gap:8px;color:var(--muted);font-size:10px;margin-top:-1px}}.legendbar{{height:8px;width:100px;border-radius:10px;background:linear-gradient(90deg,#f2eaff,#5f259f)}}.chart{{width:100%;height:250px;display:block;overflow:visible}}.axis{{font-size:9px;fill:#85899a}}.gridline{{stroke:#ececf2;stroke-width:1}}.line{{fill:none;stroke:#6c35aa;stroke-width:2.5}}.dot{{fill:#6c35aa;stroke:#fff;stroke-width:2}}.bar-label{{font-size:10px;fill:#4b4f5d}}.bar-value{{font-size:9px;fill:#7b7f8d}}.barsvg{{width:100%;height:310px;display:block}}.bar{{fill:#8d62c6;cursor:pointer;rx:4}}.bar:hover{{fill:#5f259f}}.mix-row{{display:grid;grid-template-columns:150px 1fr 78px;align-items:center;gap:9px;margin:12px 0;font-size:11px}}.mix-track{{height:9px;background:#f0edf5;border-radius:10px;overflow:hidden}}.mix-fill{{height:100%;background:linear-gradient(90deg,#5f259f,#a674d9);border-radius:10px}}.mix-value{{text-align:right;color:#545969;font-variant-numeric:tabular-nums}}.tablewrap{{overflow:auto;max-height:300px}}table{{width:100%;border-collapse:collapse;font-size:11px}}th{{text-align:left;font-size:9px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);padding:8px;border-bottom:1px solid var(--line);position:sticky;top:0;background:#fff}}td{{padding:8px;border-bottom:1px solid #f0f0f5}}tbody tr:hover{{background:#faf8fd}}.pill{{background:#f1eafa;color:var(--purple);border-radius:20px;padding:4px 8px;font-size:10px;font-weight:650}}.insights{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;margin:14px 0}}.insight{{padding:16px 18px}}.insight strong{{display:block;font-size:11px;color:var(--purple);margin-bottom:7px}}.insight p{{margin:0;font-size:12px;line-height:1.55;color:#4b5060}}.method{{padding:17px 20px;margin-top:14px}}.method h2{{font-size:15px;margin:0 0 8px}}.method p{{font-size:11px;line-height:1.6;color:#666b7c;margin:7px 0}}.source{{border-top:1px solid var(--line);margin-top:13px;padding-top:11px;color:#7d8190;font-size:10px}}.empty{{padding:40px;text-align:center;color:var(--muted)}}@media(max-width:1050px){{.grid{{grid-template-columns:1fr 1fr}}.panel.wide{{grid-column:span 2}}.filters{{flex-wrap:wrap}}.periodnote{{margin:0}}}}@media(max-width:690px){{.wrap{{padding:18px 12px}}.cards{{grid-template-columns:1fr 1fr}}.grid{{grid-template-columns:1fr}}.panel.wide{{grid-column:auto}}.insights{{grid-template-columns:1fr}}header{{align-items:flex-start}}.asof{{display:none}}}}
</style></head><body><div class="wrap">
<header><div class="brand"><div class="logo">पे</div><div><h1>PhonePe Pulse</h1><div class="sub">Digital payments across India · state and district view</div></div></div><div class="asof">Prepared from supplied extracts · coverage 2018 Q1–2022 Q4</div></header>
<section class="filters"><div class="filter"><label for="year">Year</label><select id="year">{year_options}</select></div><div class="filter"><label for="quarter">Quarter</label><select id="quarter">{q_options}</select></div><div class="filter" style="min-width:235px"><label for="metric">Map & ranking metric</label><select id="metric">{metric_options}</select></div><div class="filter"><label for="state">State focus</label><select id="state"><option value="India">India</option>{state_options}</select></div><div class="filter" style="min-width:190px"><label for="category">Transaction category</label><select id="category"><option value="All">All categories</option>{''.join(f'<option value="{html.escape(c)}">{html.escape(c)}</option>' for c in sorted({r['transaction_type'] for r in latest_categories}))}</select></div><div class="periodnote" id="coverage"></div></section>
<section class="cards"><div class="card kpi"><div class="kpi-label">Transactions</div><div class="kpi-value" id="kpi-count">—</div><div class="kpi-sub" id="kpi-count-yoy"></div></div><div class="card kpi"><div class="kpi-label">Transaction value</div><div class="kpi-value" id="kpi-value">—</div><div class="kpi-sub" id="kpi-value-yoy"></div></div><div class="card kpi"><div class="kpi-label">Average ticket size</div><div class="kpi-value" id="kpi-ticket">—</div><div class="kpi-sub">Value divided by transaction count</div></div><div class="card kpi"><div class="kpi-label">Registered users</div><div class="kpi-value" id="kpi-users">—</div><div class="kpi-sub">Sum of district registered-user counts</div></div></section>
<section class="grid"><article class="panel"><div class="panel-head"><div><h2 class="panel-title">India state tile map</h2><p class="panel-desc" id="map-desc">Select a tile to focus the dashboard.</p></div><span class="pill" id="map-unit">—</span></div><svg id="map" viewBox="0 0 430 370" role="img" aria-label="State metric tile map"></svg><div class="legend"><span id="legend-min">Low</span><div class="legendbar"></div><span id="legend-max">High</span></div></article>
<article class="panel wide"><div class="panel-head"><div><h2 class="panel-title">Quarterly trend</h2><p class="panel-desc" id="trend-desc">India total, all categories</p></div><span class="pill" id="trend-unit">—</span></div><svg class="chart" id="trend" viewBox="0 0 720 260"></svg></article>
<article class="panel"><div class="panel-head"><div><h2 class="panel-title">State ranking</h2><p class="panel-desc" id="rank-desc">Top states for selected metric</p></div></div><svg id="ranking" class="barsvg" viewBox="0 0 440 320"></svg></article>
<article class="panel"><div class="panel-head"><div><h2 class="panel-title">Transaction category mix</h2><p class="panel-desc" id="mix-desc">Current period · India</p></div></div><div id="mix"></div></article>
<article class="panel"><div class="panel-head"><div><h2 class="panel-title">District detail</h2><p class="panel-desc" id="district-desc">Top districts in selected state</p></div></div><div class="tablewrap"><table><thead><tr><th>District</th><th>Transactions</th><th>Value</th><th>Users</th></tr></thead><tbody id="districts"></tbody></table></div></article></section>
<section class="insights"><article class="card insight"><strong>Scale and momentum</strong><p id="insight-scale"></p></article><article class="card insight"><strong>Payment mix</strong><p id="insight-mix"></p></article><article class="card insight"><strong>Geographic concentration</strong><p id="insight-geo"></p></article></section>
<section class="panel method"><h2>Definitions and coverage</h2><p>Transaction count and transaction value use the mapped district totals rolled up to state. Category totals come from the aggregated transaction table. Average ticket size = transaction value ÷ transaction count. YoY compares the same quarter with the prior year. Share metrics use the selected quarter's India total. Registered users are the sum of district registered-user counts. Transactions per user and value per user are activity ratios, not unique active-user rates.</p><p>Dataset coverage is 2018 Q1–2022 Q4 for transactions and mapped registered users. The supplied device-brand user table ends in 2022 Q1 and is provided separately as <code>device_brand_quarter.csv</code>. The dashboard does not use it to fill later quarters. State tile positions are approximate for comparison and are not administrative boundary polygons. The supplied extracts contain no dates after 2022 Q4.</p><div class="source">Sources: six supplied PhonePe CSV extracts; project requirements in the provided PhonePe Data Visualization brief. Official dataset documentation: <a href="https://github.com/PhonePe/pulse" target="_blank" rel="noreferrer">PhonePe/pulse</a>. Values are aggregate data, not individual transaction records.</div></section>
</div>
<script id="phonepe-data" type="application/json">{data_json}</script>
<script>
const DATA=JSON.parse(document.getElementById('phonepe-data').textContent);
const states=DATA.states,categories=DATA.categories,districts=DATA.districts;
const metricDefs={{
 transaction_count:{{label:'Transaction count',unit:'transactions',fmt:v=>num(v),value:r=>r.transaction_count}},
 transaction_value_inr:{{label:'Transaction value',unit:'INR',fmt:v=>money(v),value:r=>r.transaction_value_inr}},
 average_ticket_inr:{{label:'Average ticket size',unit:'INR / transaction',fmt:v=>'₹'+compact(v),value:r=>r.average_ticket_inr}},
 transaction_count_yoy_pct:{{label:'Transaction count YoY growth',unit:'%',fmt:v=>pct(v),value:r=>r.transaction_count_yoy_pct}},
 transaction_value_yoy_pct:{{label:'Transaction value YoY growth',unit:'%',fmt:v=>pct(v),value:r=>r.transaction_value_yoy_pct}},
 transaction_count_share:{{label:'Share of India transaction count',unit:'%',fmt:v=>pct(v),value:r=>r.transaction_count_share}},
 transaction_value_share:{{label:'Share of India transaction value',unit:'%',fmt:v=>pct(v),value:r=>r.transaction_value_share}},
 registered_users:{{label:'Registered users',unit:'users',fmt:v=>num(v),value:r=>r.registered_users}},
 transactions_per_registered_user:{{label:'Transactions per registered user',unit:'transactions / user',fmt:v=>compact(v),value:r=>r.transactions_per_registered_user}},
 value_per_registered_user_inr:{{label:'Value per registered user',unit:'INR / user',fmt:v=>money(v),value:r=>r.value_per_registered_user_inr}}
}};
const tile={{'jammu-and-kashmir':[3,0],'ladakh':[4,0],'himachal-pradesh':[4,1],'punjab':[2,1],'chandigarh':[3,1],'uttarakhand':[5,1],'haryana':[2,2],'delhi':[3,2],'uttar-pradesh':[4,2],'sikkim':[6,2],'arunachal-pradesh':[7,2],'rajasthan':[1,3],'bihar':[5,3],'assam':[7,3],'nagaland':[8,4],'manipur':[8,5],'meghalaya':[6,4],'tripura':[7,5],'mizoram':[7,6],'gujarat':[1,4],'madhya-pradesh':[3,4],'chhattisgarh':[4,4],'jharkhand':[5,4],'west-bengal':[6,5],'maharashtra':[2,5],'goa':[2,6],'telangana':[4,5],'odisha':[5,5],'karnataka':[3,6],'andhra-pradesh':[4,6],'kerala':[3,7],'tamil-nadu':[4,7],'lakshadweep':[1,7],'puducherry':[5,7],'andaman-&-nicobar-islands':[7,8],'dadra-&-nagar-haveli-&-daman-&-diu':[0,5]}};
const el=id=>document.getElementById(id), fmtInt=new Intl.NumberFormat('en-IN',{{maximumFractionDigits:0}});
function num(v){{return v==null||v===''?'—':fmtInt.format(v)}} function compact(v){{if(v==null||v==='')return 'n/a';let a=Math.abs(v);if(a>=1e12)return (v/1e12).toFixed(2)+'T';if(a>=1e9)return (v/1e9).toFixed(2)+'B';if(a>=1e7)return (v/1e7).toFixed(2)+'Cr';if(a>=1e5)return (v/1e5).toFixed(2)+'L';if(a>=1e3)return (v/1e3).toFixed(1)+'K';return Number(v).toFixed(0)}}
function money(v){{if(v==null||v==='')return '—';let a=Math.abs(v);if(a>=1e12)return '₹'+(v/1e12).toFixed(2)+' lakh cr';if(a>=1e9)return '₹'+(v/1e9).toFixed(2)+' bn';if(a>=1e7)return '₹'+(v/1e7).toFixed(2)+' cr';if(a>=1e5)return '₹'+(v/1e5).toFixed(2)+' lakh';if(a>=1e3)return '₹'+(v/1e3).toFixed(1)+'K';return '₹'+Number(v).toFixed(0)}} function pct(v){{return v==null||v===''?'n/a':(v*100).toFixed(1)+'%'}} function label(s){{return s.replaceAll('-',' ').split(' ').map(w=>w? w[0].toUpperCase()+w.slice(1):w).join(' ')}} function periodKey(y,q){{return y+'-'+q}}
function getPeriod(){{return {{year:+el('year').value,quarter:+el('quarter').value}}}} function byState(y,q){{return states.filter(r=>r.year===y&&r.quarter===q)}}
function categoryRows(y,q,stateName,cat){{return categories.filter(r=>r.year===y&&r.quarter===q&&(stateName==='India'||r.state===stateName)&&(cat==='All'||r.transaction_type===cat))}}
function metricValue(r,key){{return metricDefs[key].value(r)}}
function selectedStateName(){{return el('state').value}}
function activeStateRows(y,q){{let arr=byState(y,q);const s=selectedStateName();if(s!=='India')arr=arr.filter(r=>r.state===s);return arr}}
function totals(y,q,s='India',cat='All'){{let base=categoryRows(y,q,s,cat);let count=base.reduce((a,r)=>a+r.transaction_count,0),value=base.reduce((a,r)=>a+r.transaction_value_inr,0);if(cat==='All'){{let ur=byState(y,q).filter(r=>s==='India'||r.state===s);return {{count,value,users:ur.reduce((a,r)=>a+r.registered_users,0)}}}}return {{count,value,users:byState(y,q).filter(r=>s==='India'||r.state===s).reduce((a,r)=>a+r.registered_users,0)}}}}
function metricComputedRows(y,q,key,cat){{let rows=byState(y,q);if(cat!=='All'&&['transaction_count','transaction_value_inr','average_ticket_inr','transaction_count_yoy_pct','transaction_value_yoy_pct','transaction_count_share','transaction_value_share'].includes(key)){{let cr=categoryRows(y,q,'India',cat);let ag=Object.values(cr.reduce((o,r)=>{{(o[r.state]??={{state:r.state,year:y,quarter:q,transaction_count:0,transaction_value_inr:0}}).transaction_count+=r.transaction_count;(o[r.state]).transaction_value_inr+=r.transaction_value_inr;return o}},{{}}));let prev=categoryRows(y-1,q,'India',cat),old=Object.values(prev.reduce((o,r)=>{{(o[r.state]??={{state:r.state}}).transaction_count+=r.transaction_count;(o[r.state]).transaction_value_inr+=r.transaction_value_inr;return o}},{{}}));let pm=Object.fromEntries(old.map(r=>[r.state,r]));let totalc=ag.reduce((a,r)=>a+r.transaction_count,0),totalv=ag.reduce((a,r)=>a+r.transaction_value_inr,0);rows=ag.map(r=>({{...r,average_ticket_inr:r.transaction_count?r.transaction_value_inr/r.transaction_count:null,transaction_count_yoy_pct:pm[r.state]?.transaction_count?(r.transaction_count/pm[r.state].transaction_count-1):null,transaction_value_yoy_pct:pm[r.state]?.transaction_value_inr?(r.transaction_value_inr/pm[r.state].transaction_value_inr-1):null,transaction_count_share:totalc?r.transaction_count/totalc:null,transaction_value_share:totalv?r.transaction_value_inr/totalv:null,registered_users:byState(y,q).find(s=>s.state===r.state)?.registered_users||0,transactions_per_registered_user:null,value_per_registered_user_inr:null}}));rows.forEach(r=>{{r.transactions_per_registered_user=r.registered_users?r.transaction_count/r.registered_users:null;r.value_per_registered_user_inr=r.registered_users?r.transaction_value_inr/r.registered_users:null}})}}return rows}}
function drawMap(rows,key){{let svg=el('map');svg.innerHTML='';const vals=rows.map(r=>metricValue(r,key)).filter(v=>Number.isFinite(v));const min=Math.min(...vals),max=Math.max(...vals);for(const r of rows){{let [x,y]=tile[r.state]||[0,0],v=metricValue(r,key),t=document.createElementNS('http://www.w3.org/2000/svg','g');t.innerHTML=`<rect class="tile" x="${{x*45+22}}" y="${{y*39+12}}" width="42" height="36" fill="${{color(v,min,max)}}"><title>${{label(r.state)}} · ${{metricDefs[key].label}}: ${{metricDefs[key].fmt(v)}}</title></rect><text class="tile-label" x="${{x*45+43}}" y="${{y*39+34}}">${{shortState(r.state)}}</text>`;t.onclick=()=>{{el('state').value=r.state;render()}};svg.appendChild(t)}}el('map-desc').textContent=`${{metricDefs[key].label}} · ${{el('year').value}} Q${{el('quarter').value}} · click a tile to focus`;el('map-unit').textContent=metricDefs[key].unit;el('legend-min').textContent=metricDefs[key].fmt(min);el('legend-max').textContent=metricDefs[key].fmt(max)}}
function color(v,min,max){{if(v==null||!Number.isFinite(v))return '#d9d7df';let p=max===min?.5:(v-min)/(max-min);let a=[244,237,252],b=[95,37,159];return `rgb(${{a.map((x,i)=>Math.round(x+(b[i]-x)*p)).join(',')}})`}} function shortState(s){{let x=label(s).split(' ');return x.length===1?x[0].slice(0,7):x.map(w=>w[0]).join('').slice(0,5)}}
function drawTrend(key,cat,stateName){{let svg=el('trend'),W=720,H=260,pad={{l:58,r:15,t:12,b:34}},seq=[];for(let y=2018;y<=2022;y++)for(let q=1;q<=4;q++){{let period=byState(y,q);if(!period.length)continue;let rows=metricComputedRows(y,q,key,cat),v=null;if(stateName==='India'){{let t=totals(y,q,'India',cat),prev=totals(y-1,q,'India',cat);if(key==='transaction_count')v=t.count;else if(key==='transaction_value_inr')v=t.value;else if(key==='average_ticket_inr')v=t.count?t.value/t.count:null;else if(key==='registered_users')v=t.users;else if(key==='transactions_per_registered_user')v=t.users?t.count/t.users:null;else if(key==='value_per_registered_user_inr')v=t.users?t.value/t.users:null;else if(key==='transaction_count_yoy_pct')v=prev.count?t.count/prev.count-1:null;else if(key==='transaction_value_yoy_pct')v=prev.value?t.value/prev.value-1:null;else if(key==='transaction_count_share'||key==='transaction_value_share')v=1}}else{{let r=rows.find(x=>x.state===stateName);v=r?metricValue(r,key):null}}if(v!=null&&Number.isFinite(v))seq.push({{year:y,q,val:v,label:`${{y}} Q${{q}}`}})}}if(!seq.length){{svg.innerHTML='<text x="50" y="120" class="axis">No prior-year comparison available for this selection</text>';return}}let min=Math.min(...seq.map(x=>x.val)),max=Math.max(...seq.map(x=>x.val));if(max===min)max=min+1;let X=i=>pad.l+i*(W-pad.l-pad.r)/Math.max(1,seq.length-1),Y=v=>pad.t+(max-v)*(H-pad.t-pad.b)/(max-min);let out='';for(let i=0;i<=4;i++){{let y=pad.t+i*(H-pad.t-pad.b)/4,val=max-i*(max-min)/4;out+=`<line class="gridline" x1="${{pad.l}}" x2="${{W-pad.r}}" y1="${{y}}" y2="${{y}}"/><text class="axis" x="4" y="${{y+3}}">${{metricDefs[key].fmt(val)}}</text>`}}let pts=seq.map((r,i)=>`${{X(i)}},${{Y(r.val)}}`).join(' ');out+=`<polyline class="line" points="${{pts}}"/>`;seq.forEach((r,i)=>out+=`<circle class="dot" cx="${{X(i)}}" cy="${{Y(r.val)}}" r="3"><title>${{r.label}}: ${{metricDefs[key].fmt(r.val)}}</title></circle>`);[0,Math.floor(seq.length/2),seq.length-1].forEach(i=>out+=`<text class="axis" x="${{X(i)}}" y="${{H-7}}" text-anchor="middle">${{seq[i].label}}</text>`);svg.innerHTML=out;el('trend-unit').textContent=metricDefs[key].unit;el('trend-desc').textContent=`${{stateName==='India'?'India':label(stateName)}} · ${{cat==='All'?'all categories':cat}}`}}
function drawRanking(rows,key){{let svg=el('ranking'),W=440,rowH=34,left=145,right=75;rows=rows.slice().sort((a,b)=>(metricValue(b,key)??-Infinity)-(metricValue(a,key)??-Infinity)).slice(0,8);let vals=rows.map(r=>metricValue(r,key)).filter(Number.isFinite),min=Math.min(0,...vals),max=Math.max(1,...vals),scale=(W-left-right)/(max-min),baseline=left-min*scale,out='';rows.forEach((r,i)=>{{let y=10+i*rowH,v=metricValue(r,key),w=Math.abs(v??0)*scale,x=(v??0)>=0?baseline:baseline-w;out+=`<text class="bar-label" x="${{left-8}}" y="${{y+14}}" text-anchor="end">${{label(r.state).slice(0,21)}}</text><rect class="bar" x="${{x}}" y="${{y}}" width="${{w}}" height="19"><title>${{label(r.state)}}: ${{metricDefs[key].fmt(v)}}</title></rect><text class="bar-value" x="${{x+w+4}}" y="${{y+13}}">${{metricDefs[key].fmt(v)}}</text>`}});svg.innerHTML=out;el('rank-desc').textContent=`Top states · ${{metricDefs[key].label}}`}}
function drawMix(y,q,stateName){{let rows=categoryRows(y,q,stateName,'All'),tot=rows.reduce((a,r)=>a+r.transaction_value_inr,0),top=rows.reduce((a,r)=>a+r.transaction_count,0);let metric=el('category').value==='All'?'value':'value';let arr=Object.values(rows.reduce((o,r)=>{{(o[r.transaction_type]??={{name:r.transaction_type,count:0,value:0}}).count+=r.transaction_count;o[r.transaction_type].value+=r.transaction_value_inr;return o}},{{}})).sort((a,b)=>b.value-a.value);el('mix').innerHTML=arr.map(r=>`<div class="mix-row"><span>${{r.name}}</span><div class="mix-track"><div class="mix-fill" style="width:${{tot?r.value/tot*100:0}}%"></div></div><span class="mix-value">${{tot?pct(r.value/tot):'—'}}</span></div>`).join('')+`<div class="panel-desc" style="margin-top:17px">Color bar shows share of transaction value. Count total: ${{num(top)}}.</div>`;el('mix-desc').textContent=`${{y}} Q${{q}} · ${{stateName==='India'?'India':label(stateName)}}`}}
function drawDistricts(y,q,s,cat){{let rows=districts.filter(r=>r.year===y&&r.quarter===q&&(s==='India'||r.state===s));if(cat!=='All'&&s!=='India'){{let c=categoryRows(y,q,s,cat);let total=c.reduce((a,r)=>a+r.transaction_count,0);}}rows.sort((a,b)=>b.transaction_value_inr-a.transaction_value_inr);el('districts').innerHTML=rows.slice(0,12).map(r=>`<tr><td>${{label(r.district)}}</td><td>${{num(r.transaction_count)}}</td><td>${{money(r.transaction_value_inr)}}</td><td>${{num(r.registered_users)}}</td></tr>`).join('');el('district-desc').textContent=s==='India'?'Top districts nationwide':`Top districts · ${{label(s)}}`}}
function updateCards(y,q,s,cat){{let cur=totals(y,q,s,cat),prev=totals(y-1,q,s,cat),ticket=cur.count?cur.value/cur.count:null;el('kpi-count').textContent=num(cur.count);el('kpi-value').textContent=money(cur.value);el('kpi-ticket').textContent=ticket==null?'—':'₹'+fmtInt.format(ticket);el('kpi-users').textContent=num(cur.users);let cg=prev.count?cur.count/prev.count-1:null,vg=prev.value?cur.value/prev.value-1:null;el('kpi-count-yoy').innerHTML=cg==null?'Prior-year quarter unavailable':`YoY <span class="${{cg>=0?'positive':'negative'}}">${{pct(cg)}}</span>`;el('kpi-value-yoy').innerHTML=vg==null?'Prior-year quarter unavailable':`YoY <span class="${{vg>=0?'positive':'negative'}}">${{pct(vg)}}</span>`;el('coverage').textContent=`${{y}} Q${{q}} · ${{s==='India'?'India':label(s)}}`}}
function updateInsights(){{let latestY=Math.max(...states.map(r=>r.year)),latestQ=Math.max(...states.filter(r=>r.year===latestY).map(r=>r.quarter)),all=byState(latestY,latestQ),sumC=all.reduce((a,r)=>a+r.transaction_count,0),sumV=all.reduce((a,r)=>a+r.transaction_value_inr,0),prior=byState(latestY-1,latestQ),pc=prior.reduce((a,r)=>a+r.transaction_count,0),pv=prior.reduce((a,r)=>a+r.transaction_value_inr,0),cat=categoryRows(latestY,latestQ,'India','All'),cats=Object.values(cat.reduce((o,r)=>{{(o[r.transaction_type]??={{name:r.transaction_type,count:0,value:0}}).count+=r.transaction_count;o[r.transaction_type].value+=r.transaction_value_inr;return o}},{{}})).sort((a,b)=>b.value-a.value),statesBy=all.slice().sort((a,b)=>b.transaction_value_inr-a.transaction_value_inr),top5=statesBy.slice(0,5).reduce((a,r)=>a+r.transaction_value_inr,0);el('insight-scale').textContent=`At the latest complete transaction period (${{latestY}} Q${{latestQ}}), the source records ${{num(sumC)}} transactions worth ${{money(sumV)}}. Compared with the same quarter a year earlier, transaction count grew ${{pct(sumC/pc-1)}} and value grew ${{pct(sumV/pv-1)}}.`;el('insight-mix').textContent=`${{cats[0].name}} is the largest value category, contributing ${{pct(cats[0].value/sumV)}} of transaction value but ${{pct(cats[0].count/sumC)}} of transaction count. This points to larger average tickets in that category than in the volume-leading category.`;el('insight-geo').textContent=`${{label(statesBy[0].state)}} is the highest-value state. The five largest states contribute ${{pct(top5/sumV)}} of nationwide value. District leaders are led by Hyderabad and Bengaluru Urban in the latest quarter.`}}
function render(){{let {{year,quarter}}=getPeriod(),s=selectedStateName(),cat=el('category').value,key=el('metric').value;let all=metricComputedRows(year,quarter,key,cat),shown=s==='India'?all:all.filter(r=>r.state===s);updateCards(year,quarter,s,cat);drawMap(all,key);drawRanking(all,key);drawTrend(key,cat,s);drawMix(year,quarter,s);drawDistricts(year,quarter,s,cat);}}
['year','quarter','metric','state','category'].forEach(id=>el(id).addEventListener('change',render));updateInsights();render();
</script></body></html>'''


if __name__ == "__main__":
    source = Path(sys.argv[1]).expanduser() if len(sys.argv) > 1 else DEFAULT_SOURCE
    build(source)
