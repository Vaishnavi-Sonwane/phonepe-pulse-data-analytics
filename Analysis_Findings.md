# PhonePe Pulse data analysis

## Executive readout

The supplied PhonePe Pulse extracts cover 36 Indian states and union territories for 20 quarters, from 2018 Q1 to 2022 Q4. Transaction activity expanded sharply across this period. In 2022, the data records 39.30 billion transactions worth ₹64.27 lakh crore, up 103.8% in count and 85.7% in value from 2021.

The latest complete period, 2022 Q4, records 12.03 billion transactions and ₹18.91 lakh crore in transaction value. Compared with 2021 Q4, count rose 81.6% and value rose 62.8%. Average ticket size was ₹1,572, lower than the year earlier as transaction count grew faster than value.

## What stands out

- **Long-term scale:** Annual transaction count rose from 1.08 billion in 2018 to 39.30 billion in 2022. Annual transaction value increased from ₹1.62 lakh crore to ₹64.27 lakh crore.
- **Payment mix differs by measure:** In 2022 Q4, peer-to-peer payments contributed 77.1% of value and 37.1% of count. Merchant payments contributed 54.6% of count and 19.4% of value. The average peer-to-peer ticket was about ₹3,269, versus about ₹560 for merchant payments.
- **State concentration:** Telangana led both count and value in 2022 Q4, with 1.82 billion transactions and ₹2.98 lakh crore in value. Maharashtra and Karnataka were next by value. The top five states together represented 52.7% of national transaction value.
- **District scale:** Hyderabad district recorded ₹1.75 lakh crore in 2022 Q4 value, followed by Bengaluru Urban at ₹1.09 lakh crore.
- **User reach:** The mapped user extract records 433.9 million registered users in 2022 Q4. Maharashtra led with 56.0 million, followed by Uttar Pradesh with 45.6 million and Karnataka with 36.1 million.

## Data checks and interpretation

State totals from the transaction category file were reconciled to district totals in the map transaction file for all 720 state-quarter combinations. No mismatches were found at the provided data precision. The dashboard therefore uses district-mapped values rolled up to states for the total transaction measures, and it uses the aggregated file for category comparisons.

The files contain aggregate PhonePe Pulse measures, not individual transactions. Transaction value is presented in Indian rupees. `Registered users` is the sum of mapped district registered-user counts; it is not a count of active users. Transactions per registered user and value per registered user are descriptive activity ratios, not user-level averages. No causal claims are made about the observed growth.

The device-brand user extract ends at 2022 Q1. It is exported separately and is not used to fill later periods. Transaction and mapped user data are present through 2022 Q4. The extracts do not support conclusions about more recent periods.

## Dashboard

Open `PhonePe_Pulse_Dashboard.html` in a browser. The file is self-contained and works offline. Use the year, quarter, metric, state, and transaction category controls to explore the results. The state map is an approximate tile map rather than a boundary map. The district table shows district totals across categories because the source does not provide district-by-category splits.

The metric menu contains ten choices: transaction count, transaction value, average ticket size, count YoY growth, value YoY growth, count share, value share, registered users, transactions per registered user, and value per registered user.

## Sources

- Six supplied CSV files in the user's PhonePe download folder: `aggregated_transaction.csv`, `aggregated_user.csv`, `map_transaction.csv`, `map_user.csv`, `top_transaction.csv`, and `top_user.csv`.
- Project requirements in the supplied `PHONEPE DATA VISUALISATION BADM.pdf`.
- PhonePe Pulse public data repository and schema documentation: https://github.com/PhonePe/pulse
