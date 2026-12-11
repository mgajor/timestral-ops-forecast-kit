# M2 baseline — synthetic Support and RevOps

## What the backtest found

- **Support:** Timestral 5M WQL 0.100 was lower than the strongest naive baseline, Seasonal naive (0.145; model minus baseline `-0.0444`).
- **RevOps:** Timestral 209M WQL 0.050 was lower than the strongest naive baseline, Seasonal naive (0.078; model minus baseline `-0.0278`).
- **Staffing risk:** 28M ticket coverage was 83.7% for the nominal 90% band.
- **Shock week:** None of the Timestral checkpoints covered any scored Support channel totals with their 90% bands. This is one injected shock, not an estimate for future outages.

These are descriptive results, not statistically independent forecasts or evidence of live-data accuracy. A model's rank does not establish that its intervals are reliable enough for staffing.

![Track quantile loss and interval coverage by support queue](m2-backtest.png)

## Scorecard

29 weekly origins; holdout 2026-06-01 through 2026-12-27; 365 days of history. The 7-day view uses leads 1–7 of the 14-day run. Overlapping dates count once per origin, so a date can appear at different leads.

All methods share the same observed target cells. Slices below 30 matched cells are descriptive (sparse). Ordinary dates exclude the shock and origin-known event dates. Event weeks are seven-lead blocks containing an origin-known event; the two blocks are evaluated separately.

WQL normalizes each series before averaging across members. Support track scores use direct channel totals; tier coverage pools matched cells for that tier. MAE is mean absolute error of the forecast median, and widths are mean band widths in target units. Neither is pooled across targets. A dash means unavailable or not applicable. See [methodology](../methodology.md) and [full JSON](baseline.json).

### Support

| Window | Slice | Method | n | WQL ↓ | MAE ↓ | Cov. 80% | Width 80% | Cov. 90% | Width 90% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 7d | All dates | Seasonal naive | 595 | 0.148 | — | 75.1% | — | 84.7% | — |
| 7d | All dates | Moving average | 595 | 0.182 | — | 75.8% | — | 85.9% | — |
| 7d | All dates | Timestral 5M | 595 | 0.102 | — | 83.4% | — | 90.9% | — |
| 7d | All dates | Timestral 28M | 595 | 0.105 | — | 76.1% | — | 86.7% | — |
| 7d | All dates | Timestral 209M | 595 | 0.107 | — | 79.5% | — | 86.9% | — |
| 7d | Ordinary dates | Seasonal naive | 507 | 0.119 | — | 82.2% | — | 90.5% | — |
| 7d | Ordinary dates | Moving average | 507 | 0.166 | — | 79.1% | — | 89.9% | — |
| 7d | Ordinary dates | Timestral 5M | 507 | 0.071 | — | 90.7% | — | 97.6% | — |
| 7d | Ordinary dates | Timestral 28M | 507 | 0.072 | — | 83.0% | — | 93.3% | — |
| 7d | Ordinary dates | Timestral 209M | 507 | 0.076 | — | 85.0% | — | 92.7% | — |
| 7d | Shock week | Seasonal naive | 21 (sparse) | 0.411 | — | 0.0% | — | 0.0% | — |
| 7d | Shock week | Moving average | 21 (sparse) | 0.374 | — | 28.6% | — | 28.6% | — |
| 7d | Shock week | Timestral 5M | 21 (sparse) | 0.394 | — | 0.0% | — | 0.0% | — |
| 7d | Shock week | Timestral 28M | 21 (sparse) | 0.406 | — | 0.0% | — | 0.0% | — |
| 7d | Shock week | Timestral 209M | 21 (sparse) | 0.400 | — | 0.0% | — | 0.0% | — |
| 14d | All dates | Seasonal naive | 1190 | 0.145 | — | 76.2% | — | 84.3% | — |
| 14d | All dates | Moving average | 1190 | 0.183 | — | 75.4% | — | 85.1% | — |
| 14d | All dates | Timestral 5M | 1190 | 0.100 | — | 83.6% | — | 90.8% | — |
| 14d | All dates | Timestral 28M | 1190 | 0.103 | — | 77.5% | — | 86.4% | — |
| 14d | All dates | Timestral 209M | 1190 | 0.104 | — | 79.4% | — | 87.4% | — |
| 14d | Ordinary dates | Seasonal naive | 1016 | 0.119 | — | 82.8% | — | 90.2% | — |
| 14d | Ordinary dates | Moving average | 1016 | 0.167 | — | 78.6% | — | 89.1% | — |
| 14d | Ordinary dates | Timestral 5M | 1016 | 0.070 | — | 90.8% | — | 97.6% | — |
| 14d | Ordinary dates | Timestral 28M | 1016 | 0.070 | — | 84.6% | — | 93.3% | — |
| 14d | Ordinary dates | Timestral 209M | 1016 | 0.074 | — | 85.5% | — | 93.5% | — |
| 14d | Shock week | Seasonal naive | 42 | 0.390 | — | 0.0% | — | 4.8% | — |
| 14d | Shock week | Moving average | 42 | 0.375 | — | 28.6% | — | 28.6% | — |
| 14d | Shock week | Timestral 5M | 42 | 0.392 | — | 0.0% | — | 0.0% | — |
| 14d | Shock week | Timestral 28M | 42 | 0.401 | — | 0.0% | — | 0.0% | — |
| 14d | Shock week | Timestral 209M | 42 | 0.392 | — | 0.0% | — | 0.0% | — |

<details>
<summary>7d calibration and errors by support target</summary>

| Target / segment | Method | n | WQL ↓ | MAE ↓ | Cov. 80% | Width 80% | Cov. 90% | Width 90% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tickets | Seasonal naive | 199 | 0.163 | 100.6 | 70.4% | 201.7 | 79.4% | 370.4 |
| tickets | Moving average | 199 | 0.191 | 130.6 | 70.9% | 346.6 | 82.9% | 443.3 |
| tickets | Timestral 5M | 199 | 0.108 | 67.6 | 83.9% | 199.8 | 88.9% | 268.5 |
| tickets | Timestral 28M | 199 | 0.109 | 69.0 | 75.4% | 165.1 | 83.9% | 235.3 |
| tickets | Timestral 209M | 199 | 0.108 | 69.3 | 81.4% | 163.9 | 85.9% | 232.2 |
| chats | Seasonal naive | 200 | 0.134 | 39.6 | 77.0% | 99.1 | 88.5% | 158.3 |
| chats | Moving average | 200 | 0.175 | 56.2 | 76.0% | 176.7 | 86.0% | 203.1 |
| chats | Timestral 5M | 200 | 0.094 | 28.6 | 84.0% | 91.0 | 91.5% | 122.4 |
| chats | Timestral 28M | 200 | 0.098 | 29.9 | 78.5% | 80.6 | 88.5% | 112.2 |
| chats | Timestral 209M | 200 | 0.100 | 30.7 | 79.0% | 80.8 | 87.0% | 114.1 |
| calls | Seasonal naive | 196 | 0.146 | 23.2 | 78.1% | 54.3 | 86.2% | 82.5 |
| calls | Moving average | 196 | 0.180 | 31.3 | 80.6% | 90.0 | 88.8% | 106.2 |
| calls | Timestral 5M | 196 | 0.104 | 16.9 | 82.1% | 49.9 | 92.3% | 67.7 |
| calls | Timestral 28M | 196 | 0.108 | 17.3 | 74.5% | 44.6 | 87.8% | 61.7 |
| calls | Timestral 209M | 196 | 0.111 | 17.9 | 78.1% | 45.0 | 87.8% | 62.9 |
| free | Seasonal naive | 589 | 0.181 | — | 72.2% | — | 84.0% | — |
| free | Moving average | 589 | 0.196 | — | 76.6% | — | 86.8% | — |
| free | Timestral 5M | 589 | 0.127 | — | 79.6% | — | 89.0% | — |
| free | Timestral 28M | 589 | 0.130 | — | 75.4% | — | 84.7% | — |
| free | Timestral 209M | 589 | 0.130 | — | 78.3% | — | 87.4% | — |
| pro | Seasonal naive | 587 | 0.161 | — | 75.8% | — | 84.3% | — |
| pro | Moving average | 587 | 0.187 | — | 75.1% | — | 85.9% | — |
| pro | Timestral 5M | 587 | 0.113 | — | 81.6% | — | 89.1% | — |
| pro | Timestral 28M | 587 | 0.116 | — | 76.3% | — | 85.3% | — |
| pro | Timestral 209M | 587 | 0.119 | — | 78.9% | — | 87.2% | — |
| enterprise | Seasonal naive | 588 | 0.186 | — | 74.7% | — | 84.2% | — |
| enterprise | Moving average | 588 | 0.201 | — | 76.4% | — | 85.4% | — |
| enterprise | Timestral 5M | 588 | 0.130 | — | 81.5% | — | 89.3% | — |
| enterprise | Timestral 28M | 588 | 0.133 | — | 76.5% | — | 86.6% | — |
| enterprise | Timestral 209M | 588 | 0.134 | — | 77.7% | — | 88.9% | — |
| tickets_free | Seasonal naive | 198 | 0.177 | 37.9 | 68.7% | 77.3 | 79.3% | 124.1 |
| tickets_free | Moving average | 198 | 0.199 | 47.8 | 74.2% | 124.4 | 83.3% | 153.9 |
| tickets_free | Timestral 5M | 198 | 0.118 | 25.6 | 81.3% | 72.8 | 87.4% | 97.4 |
| tickets_free | Timestral 28M | 198 | 0.121 | 26.1 | 74.2% | 62.5 | 82.3% | 86.7 |
| tickets_free | Timestral 209M | 198 | 0.121 | 26.5 | 80.3% | 64.4 | 86.4% | 90.0 |
| tickets_pro | Seasonal naive | 196 | 0.159 | 48.1 | 73.5% | 104.4 | 80.6% | 183.0 |
| tickets_pro | Moving average | 196 | 0.192 | 63.2 | 72.4% | 167.9 | 82.7% | 211.8 |
| tickets_pro | Timestral 5M | 196 | 0.110 | 33.0 | 83.2% | 96.0 | 87.2% | 128.5 |
| tickets_pro | Timestral 28M | 196 | 0.110 | 33.8 | 76.5% | 82.8 | 85.2% | 114.7 |
| tickets_pro | Timestral 209M | 196 | 0.112 | 34.4 | 79.1% | 82.0 | 86.2% | 114.4 |
| tickets_enterprise | Seasonal naive | 193 | 0.182 | 20.8 | 71.0% | 47.6 | 82.4% | 71.3 |
| tickets_enterprise | Moving average | 193 | 0.203 | 24.8 | 75.6% | 70.0 | 82.9% | 86.1 |
| tickets_enterprise | Timestral 5M | 193 | 0.126 | 14.9 | 80.3% | 42.6 | 88.1% | 56.7 |
| tickets_enterprise | Timestral 28M | 193 | 0.128 | 14.9 | 74.6% | 38.6 | 84.5% | 52.3 |
| tickets_enterprise | Timestral 209M | 193 | 0.125 | 14.5 | 78.8% | 40.6 | 87.6% | 54.8 |
| chats_free | Seasonal naive | 194 | 0.159 | 16.9 | 72.2% | 44.8 | 86.1% | 62.4 |
| chats_free | Moving average | 194 | 0.183 | 20.5 | 78.9% | 63.7 | 87.6% | 75.7 |
| chats_free | Timestral 5M | 194 | 0.110 | 11.7 | 80.4% | 36.9 | 90.2% | 48.9 |
| chats_free | Timestral 28M | 194 | 0.112 | 11.9 | 77.3% | 33.9 | 86.6% | 45.7 |
| chats_free | Timestral 209M | 194 | 0.113 | 12.1 | 77.8% | 34.8 | 89.2% | 47.0 |
| chats_pro | Seasonal naive | 197 | 0.148 | 23.3 | 77.7% | 63.3 | 86.8% | 89.4 |
| chats_pro | Moving average | 197 | 0.180 | 31.1 | 74.6% | 92.4 | 88.3% | 115.5 |
| chats_pro | Timestral 5M | 197 | 0.104 | 16.8 | 84.3% | 53.6 | 90.4% | 71.6 |
| chats_pro | Timestral 28M | 197 | 0.108 | 17.6 | 80.2% | 47.2 | 87.3% | 64.7 |
| chats_pro | Timestral 209M | 197 | 0.110 | 17.9 | 81.2% | 47.9 | 88.8% | 66.4 |
| chats_enterprise | Seasonal naive | 194 | 0.200 | 8.3 | 77.3% | 21.4 | 84.5% | 29.3 |
| chats_enterprise | Moving average | 194 | 0.209 | 9.0 | 72.2% | 25.3 | 83.5% | 31.9 |
| chats_enterprise | Timestral 5M | 194 | 0.141 | 5.9 | 79.9% | 18.4 | 88.7% | 24.3 |
| chats_enterprise | Timestral 28M | 194 | 0.146 | 6.1 | 75.3% | 17.1 | 85.1% | 22.6 |
| chats_enterprise | Timestral 209M | 194 | 0.151 | 6.3 | 74.2% | 17.6 | 89.2% | 23.4 |
| calls_free | Seasonal naive | 197 | 0.207 | 6.0 | 75.6% | 16.8 | 86.8% | 22.8 |
| calls_free | Moving average | 197 | 0.205 | 6.4 | 76.6% | 17.9 | 89.3% | 23.1 |
| calls_free | Timestral 5M | 197 | 0.152 | 4.5 | 77.2% | 13.4 | 89.3% | 17.9 |
| calls_free | Timestral 28M | 197 | 0.155 | 4.6 | 74.6% | 13.2 | 85.3% | 17.4 |
| calls_free | Timestral 209M | 197 | 0.157 | 4.7 | 76.6% | 13.4 | 86.8% | 17.7 |
| calls_pro | Seasonal naive | 194 | 0.176 | 10.8 | 76.3% | 27.4 | 85.6% | 36.1 |
| calls_pro | Moving average | 194 | 0.190 | 12.5 | 78.4% | 37.1 | 86.6% | 44.8 |
| calls_pro | Timestral 5M | 194 | 0.125 | 7.9 | 77.3% | 23.1 | 89.7% | 30.8 |
| calls_pro | Timestral 28M | 194 | 0.132 | 8.2 | 72.2% | 21.3 | 83.5% | 28.7 |
| calls_pro | Timestral 209M | 194 | 0.135 | 8.6 | 76.3% | 22.4 | 86.6% | 30.5 |
| calls_enterprise | Seasonal naive | 201 | 0.176 | 12.9 | 75.6% | 35.0 | 85.6% | 44.5 |
| calls_enterprise | Moving average | 201 | 0.191 | 14.9 | 81.1% | 45.1 | 89.6% | 53.2 |
| calls_enterprise | Timestral 5M | 201 | 0.123 | 9.1 | 84.1% | 28.3 | 91.0% | 37.8 |
| calls_enterprise | Timestral 28M | 201 | 0.125 | 9.1 | 79.6% | 25.8 | 90.0% | 34.8 |
| calls_enterprise | Timestral 209M | 201 | 0.128 | 9.4 | 80.1% | 26.5 | 90.0% | 35.7 |

</details>

<details>
<summary>14d calibration and errors by support target</summary>

| Target / segment | Method | n | WQL ↓ | MAE ↓ | Cov. 80% | Width 80% | Cov. 90% | Width 90% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| tickets | Seasonal naive | 399 | 0.157 | 96.5 | 72.2% | 201.0 | 80.5% | 359.4 |
| tickets | Moving average | 399 | 0.192 | 131.9 | 70.9% | 347.6 | 82.2% | 445.2 |
| tickets | Timestral 5M | 399 | 0.105 | 66.2 | 83.7% | 200.9 | 89.0% | 271.3 |
| tickets | Timestral 28M | 399 | 0.107 | 67.8 | 76.4% | 169.3 | 83.7% | 241.7 |
| tickets | Timestral 209M | 399 | 0.104 | 66.9 | 80.5% | 164.1 | 86.5% | 232.3 |
| chats | Seasonal naive | 399 | 0.135 | 40.2 | 77.7% | 101.9 | 86.5% | 157.9 |
| chats | Moving average | 399 | 0.176 | 56.9 | 76.2% | 176.7 | 85.0% | 203.0 |
| chats | Timestral 5M | 399 | 0.093 | 28.3 | 84.5% | 92.0 | 91.2% | 124.5 |
| chats | Timestral 28M | 399 | 0.097 | 29.6 | 79.7% | 82.6 | 88.2% | 115.3 |
| chats | Timestral 209M | 399 | 0.099 | 30.7 | 78.9% | 81.3 | 88.2% | 115.0 |
| calls | Seasonal naive | 392 | 0.142 | 22.4 | 78.8% | 55.0 | 86.0% | 81.2 |
| calls | Moving average | 392 | 0.180 | 31.2 | 79.1% | 89.6 | 88.3% | 106.9 |
| calls | Timestral 5M | 392 | 0.102 | 16.5 | 82.7% | 50.4 | 92.3% | 68.6 |
| calls | Timestral 28M | 392 | 0.106 | 17.0 | 76.3% | 45.5 | 87.2% | 63.1 |
| calls | Timestral 209M | 392 | 0.108 | 17.6 | 78.8% | 45.5 | 87.5% | 63.5 |
| free | Seasonal naive | 1179 | 0.178 | — | 74.0% | — | 84.5% | — |
| free | Moving average | 1179 | 0.196 | — | 75.8% | — | 86.0% | — |
| free | Timestral 5M | 1179 | 0.125 | — | 80.3% | — | 89.0% | — |
| free | Timestral 28M | 1179 | 0.128 | — | 76.3% | — | 85.4% | — |
| free | Timestral 209M | 1179 | 0.129 | — | 77.9% | — | 87.9% | — |
| pro | Seasonal naive | 1176 | 0.157 | — | 75.8% | — | 84.6% | — |
| pro | Moving average | 1176 | 0.188 | — | 75.3% | — | 86.1% | — |
| pro | Timestral 5M | 1176 | 0.110 | — | 82.4% | — | 89.3% | — |
| pro | Timestral 28M | 1176 | 0.113 | — | 77.3% | — | 86.2% | — |
| pro | Timestral 209M | 1176 | 0.115 | — | 79.0% | — | 88.1% | — |
| enterprise | Seasonal naive | 1177 | 0.185 | — | 76.1% | — | 84.9% | — |
| enterprise | Moving average | 1177 | 0.201 | — | 76.2% | — | 85.4% | — |
| enterprise | Timestral 5M | 1177 | 0.128 | — | 81.8% | — | 89.4% | — |
| enterprise | Timestral 28M | 1177 | 0.131 | — | 76.7% | — | 86.7% | — |
| enterprise | Timestral 209M | 1177 | 0.132 | — | 77.9% | — | 88.7% | — |
| tickets_free | Seasonal naive | 397 | 0.172 | 36.9 | 70.8% | 78.6 | 80.4% | 123.0 |
| tickets_free | Moving average | 397 | 0.200 | 47.8 | 73.8% | 125.1 | 82.9% | 153.9 |
| tickets_free | Timestral 5M | 397 | 0.116 | 25.3 | 81.9% | 73.5 | 87.7% | 98.6 |
| tickets_free | Timestral 28M | 397 | 0.118 | 25.8 | 75.1% | 64.0 | 83.6% | 88.8 |
| tickets_free | Timestral 209M | 397 | 0.115 | 25.5 | 78.3% | 65.0 | 87.2% | 90.8 |
| tickets_pro | Seasonal naive | 393 | 0.156 | 46.9 | 73.0% | 103.9 | 80.9% | 174.0 |
| tickets_pro | Moving average | 393 | 0.193 | 63.6 | 72.3% | 168.6 | 82.7% | 213.3 |
| tickets_pro | Timestral 5M | 393 | 0.106 | 32.3 | 83.2% | 96.4 | 87.3% | 129.4 |
| tickets_pro | Timestral 28M | 393 | 0.107 | 32.8 | 77.4% | 84.8 | 85.5% | 117.5 |
| tickets_pro | Timestral 209M | 393 | 0.107 | 33.5 | 79.1% | 81.7 | 86.0% | 113.9 |
| tickets_enterprise | Seasonal naive | 386 | 0.183 | 20.9 | 73.3% | 49.2 | 83.2% | 70.5 |
| tickets_enterprise | Moving average | 386 | 0.204 | 24.8 | 75.1% | 69.7 | 81.6% | 86.3 |
| tickets_enterprise | Timestral 5M | 386 | 0.124 | 14.6 | 80.6% | 43.2 | 87.6% | 57.4 |
| tickets_enterprise | Timestral 28M | 386 | 0.126 | 14.7 | 74.6% | 39.5 | 84.7% | 53.5 |
| tickets_enterprise | Timestral 209M | 386 | 0.122 | 14.3 | 78.5% | 41.2 | 86.8% | 55.7 |
| chats_free | Seasonal naive | 388 | 0.157 | 16.8 | 74.2% | 44.4 | 85.6% | 63.4 |
| chats_free | Moving average | 388 | 0.184 | 20.7 | 78.1% | 63.7 | 87.1% | 75.7 |
| chats_free | Timestral 5M | 388 | 0.108 | 11.5 | 82.0% | 37.3 | 90.5% | 49.6 |
| chats_free | Timestral 28M | 388 | 0.111 | 11.8 | 77.6% | 34.4 | 87.6% | 46.4 |
| chats_free | Timestral 209M | 388 | 0.112 | 12.1 | 78.9% | 35.2 | 89.9% | 47.7 |
| chats_pro | Seasonal naive | 394 | 0.147 | 23.4 | 76.9% | 61.3 | 85.8% | 87.4 |
| chats_pro | Moving average | 394 | 0.181 | 31.2 | 75.1% | 92.4 | 88.6% | 116.4 |
| chats_pro | Timestral 5M | 394 | 0.102 | 16.5 | 85.3% | 54.1 | 90.4% | 72.5 |
| chats_pro | Timestral 28M | 394 | 0.106 | 17.3 | 80.2% | 48.1 | 87.8% | 66.2 |
| chats_pro | Timestral 209M | 394 | 0.108 | 17.8 | 80.7% | 48.3 | 89.6% | 67.0 |
| chats_enterprise | Seasonal naive | 388 | 0.202 | 8.4 | 78.9% | 22.8 | 85.3% | 30.4 |
| chats_enterprise | Moving average | 388 | 0.209 | 8.9 | 71.9% | 25.3 | 84.5% | 32.0 |
| chats_enterprise | Timestral 5M | 388 | 0.139 | 5.8 | 79.6% | 18.5 | 89.2% | 24.4 |
| chats_enterprise | Timestral 28M | 388 | 0.144 | 6.0 | 76.0% | 17.2 | 86.3% | 22.8 |
| chats_enterprise | Timestral 209M | 388 | 0.148 | 6.2 | 74.7% | 17.7 | 89.7% | 23.6 |
| calls_free | Seasonal naive | 394 | 0.207 | 6.2 | 77.2% | 17.5 | 87.6% | 22.6 |
| calls_free | Moving average | 394 | 0.204 | 6.3 | 75.6% | 17.9 | 88.1% | 23.2 |
| calls_free | Timestral 5M | 394 | 0.152 | 4.6 | 77.2% | 13.4 | 88.8% | 18.0 |
| calls_free | Timestral 28M | 394 | 0.155 | 4.6 | 76.1% | 13.3 | 85.0% | 17.5 |
| calls_free | Timestral 209M | 394 | 0.158 | 4.7 | 76.6% | 13.5 | 86.5% | 17.9 |
| calls_pro | Seasonal naive | 389 | 0.168 | 10.4 | 77.4% | 27.3 | 87.1% | 37.6 |
| calls_pro | Moving average | 389 | 0.190 | 12.4 | 78.7% | 37.0 | 86.9% | 44.7 |
| calls_pro | Timestral 5M | 389 | 0.123 | 7.6 | 78.7% | 23.2 | 90.2% | 30.9 |
| calls_pro | Timestral 28M | 389 | 0.127 | 7.9 | 74.3% | 21.5 | 85.3% | 29.1 |
| calls_pro | Timestral 209M | 389 | 0.129 | 8.2 | 77.1% | 22.4 | 88.7% | 30.6 |
| calls_enterprise | Seasonal naive | 403 | 0.171 | 12.6 | 76.2% | 33.9 | 86.1% | 44.5 |
| calls_enterprise | Moving average | 403 | 0.191 | 14.9 | 81.4% | 45.0 | 89.8% | 53.3 |
| calls_enterprise | Timestral 5M | 403 | 0.121 | 8.9 | 85.1% | 28.6 | 91.3% | 38.3 |
| calls_enterprise | Timestral 28M | 403 | 0.123 | 9.0 | 79.4% | 26.3 | 88.8% | 35.4 |
| calls_enterprise | Timestral 209M | 403 | 0.127 | 9.3 | 80.4% | 26.9 | 89.6% | 36.2 |

</details>

### RevOps

| Window | Slice | Method | n | WQL ↓ | MAE ↓ | Cov. 80% | Width 80% | Cov. 90% | Width 90% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 7d | All dates | Seasonal naive | 597 | 0.080 | — | 76.4% | — | 86.1% | — |
| 7d | All dates | Moving average | 597 | 0.115 | — | 74.4% | — | 88.1% | — |
| 7d | All dates | Timestral 5M | 597 | 0.054 | — | 82.9% | — | 91.1% | — |
| 7d | All dates | Timestral 28M | 597 | 0.055 | — | 77.4% | — | 88.6% | — |
| 7d | All dates | Timestral 209M | 597 | 0.052 | — | 81.6% | — | 90.5% | — |
| 7d | Ordinary dates | Seasonal naive | 517 | 0.071 | — | 80.3% | — | 89.2% | — |
| 7d | Ordinary dates | Moving average | 517 | 0.109 | — | 78.1% | — | 90.5% | — |
| 7d | Ordinary dates | Timestral 5M | 517 | 0.046 | — | 85.7% | — | 93.6% | — |
| 7d | Ordinary dates | Timestral 28M | 517 | 0.045 | — | 80.3% | — | 91.3% | — |
| 7d | Ordinary dates | Timestral 209M | 517 | 0.045 | — | 83.0% | — | 92.1% | — |
| 7d | Shock week | Seasonal naive | 21 (sparse) | 0.168 | — | 57.1% | — | 61.9% | — |
| 7d | Shock week | Moving average | 21 (sparse) | 0.183 | — | 61.9% | — | 66.7% | — |
| 7d | Shock week | Timestral 5M | 21 (sparse) | 0.154 | — | 57.1% | — | 61.9% | — |
| 7d | Shock week | Timestral 28M | 21 (sparse) | 0.161 | — | 47.6% | — | 57.1% | — |
| 7d | Shock week | Timestral 209M | 21 (sparse) | 0.155 | — | 52.4% | — | 57.1% | — |
| 14d | All dates | Seasonal naive | 1195 | 0.078 | — | 76.6% | — | 86.5% | — |
| 14d | All dates | Moving average | 1195 | 0.115 | — | 74.5% | — | 88.1% | — |
| 14d | All dates | Timestral 5M | 1195 | 0.053 | — | 83.4% | — | 91.2% | — |
| 14d | All dates | Timestral 28M | 1195 | 0.054 | — | 78.4% | — | 89.2% | — |
| 14d | All dates | Timestral 209M | 1195 | 0.050 | — | 82.6% | — | 91.0% | — |
| 14d | Ordinary dates | Seasonal naive | 1036 | 0.070 | — | 79.7% | — | 88.8% | — |
| 14d | Ordinary dates | Moving average | 1036 | 0.110 | — | 78.2% | — | 90.5% | — |
| 14d | Ordinary dates | Timestral 5M | 1036 | 0.045 | — | 85.9% | — | 93.8% | — |
| 14d | Ordinary dates | Timestral 28M | 1036 | 0.044 | — | 81.2% | — | 91.7% | — |
| 14d | Ordinary dates | Timestral 209M | 1036 | 0.043 | — | 84.0% | — | 92.6% | — |
| 14d | Shock week | Seasonal naive | 42 | 0.161 | — | 59.5% | — | 66.7% | — |
| 14d | Shock week | Moving average | 42 | 0.184 | — | 61.9% | — | 69.0% | — |
| 14d | Shock week | Timestral 5M | 42 | 0.153 | — | 59.5% | — | 61.9% | — |
| 14d | Shock week | Timestral 28M | 42 | 0.156 | — | 54.8% | — | 59.5% | — |
| 14d | Shock week | Timestral 209M | 42 | 0.152 | — | 54.8% | — | 61.9% | — |

<details>
<summary>7d calibration and errors by revops target</summary>

| Target / segment | Method | n | WQL ↓ | MAE ↓ | Cov. 80% | Width 80% | Cov. 90% | Width 90% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| active_users | Seasonal naive | 198 | 0.076 | 1408.6 | 81.3% | 4467.8 | 90.4% | 7204.1 |
| active_users | Moving average | 198 | 0.151 | 3157.3 | 77.8% | 10195.5 | 92.9% | 11495.1 |
| active_users | Timestral 5M | 198 | 0.053 | 1021.6 | 89.9% | 3949.4 | 93.9% | 5270.2 |
| active_users | Timestral 28M | 198 | 0.052 | 999.1 | 83.3% | 3262.5 | 91.4% | 4510.9 |
| active_users | Timestral 209M | 198 | 0.049 | 927.1 | 85.9% | 3285.2 | 92.4% | 4544.8 |
| mrr_proxy_usd | Seasonal naive | 200 | 0.003 | 1101.4 | 77.5% | 3453.1 | 88.5% | 4333.4 |
| mrr_proxy_usd | Moving average | 200 | 0.002 | 819.1 | 74.5% | 2635.1 | 88.5% | 4119.3 |
| mrr_proxy_usd | Timestral 5M | 200 | 0.002 | 829.7 | 75.0% | 2524.1 | 89.5% | 3437.8 |
| mrr_proxy_usd | Timestral 28M | 200 | 0.002 | 830.7 | 74.0% | 2596.4 | 89.5% | 3414.3 |
| mrr_proxy_usd | Timestral 209M | 200 | 0.002 | 823.1 | 76.5% | 2634.9 | 91.0% | 3448.7 |
| tickets_total | Seasonal naive | 199 | 0.163 | 100.6 | 70.4% | 201.7 | 79.4% | 370.4 |
| tickets_total | Moving average | 199 | 0.191 | 130.6 | 70.9% | 346.6 | 82.9% | 443.3 |
| tickets_total | Timestral 5M | 199 | 0.107 | 66.6 | 83.9% | 201.2 | 89.9% | 270.7 |
| tickets_total | Timestral 28M | 199 | 0.110 | 69.7 | 74.9% | 167.3 | 84.9% | 241.8 |
| tickets_total | Timestral 209M | 199 | 0.104 | 66.4 | 82.4% | 169.3 | 87.9% | 238.8 |

</details>

<details>
<summary>14d calibration and errors by revops target</summary>

| Target / segment | Method | n | WQL ↓ | MAE ↓ | Cov. 80% | Width 80% | Cov. 90% | Width 90% |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| active_users | Seasonal naive | 396 | 0.074 | 1382.4 | 80.1% | 4459.3 | 90.7% | 7323.9 |
| active_users | Moving average | 396 | 0.152 | 3161.7 | 77.5% | 10225.4 | 93.4% | 11592.0 |
| active_users | Timestral 5M | 396 | 0.053 | 1011.4 | 90.4% | 3944.9 | 93.9% | 5301.5 |
| active_users | Timestral 28M | 396 | 0.052 | 991.9 | 83.3% | 3333.8 | 91.9% | 4621.7 |
| active_users | Timestral 209M | 396 | 0.048 | 921.2 | 86.1% | 3282.1 | 92.7% | 4570.2 |
| mrr_proxy_usd | Seasonal naive | 400 | 0.003 | 1146.2 | 77.5% | 3514.0 | 88.5% | 4641.3 |
| mrr_proxy_usd | Moving average | 400 | 0.002 | 822.6 | 75.0% | 2679.5 | 88.8% | 4538.4 |
| mrr_proxy_usd | Timestral 5M | 400 | 0.002 | 832.3 | 75.8% | 2515.9 | 90.0% | 3423.2 |
| mrr_proxy_usd | Timestral 28M | 400 | 0.002 | 838.4 | 76.2% | 2652.9 | 90.5% | 3481.3 |
| mrr_proxy_usd | Timestral 209M | 400 | 0.002 | 824.0 | 79.0% | 2700.0 | 91.8% | 3534.6 |
| tickets_total | Seasonal naive | 399 | 0.157 | 96.5 | 72.2% | 201.0 | 80.5% | 359.4 |
| tickets_total | Moving average | 399 | 0.192 | 131.9 | 70.9% | 347.6 | 82.2% | 445.2 |
| tickets_total | Timestral 5M | 399 | 0.104 | 65.4 | 84.2% | 201.3 | 89.7% | 272.4 |
| tickets_total | Timestral 28M | 399 | 0.107 | 67.9 | 75.7% | 172.9 | 85.2% | 251.1 |
| tickets_total | Timestral 209M | 399 | 0.100 | 63.6 | 82.7% | 173.0 | 88.5% | 243.8 |

</details>

## CPU checkpoint tradeoffs

Apple M1 · macOS-27.2.1-arm64-arm-64bit · PyTorch 2.15.0 · 4 intra-op and 1 inter-op threads. First Support origin 2026-05-31, shapes context `[1, 12, 365]`, past `[1, 3, 365]`, known `[1, 4, 379]`; horizon 14. Separate process per checkpoint, 2 warmups and 5 timed calls. Peak RSS includes cached model load and the probe; warm latency excludes both loading and checkpoint retrieval.

| Checkpoint | Support 14d WQL | RevOps 14d WQL | Weights MB | Peak RSS MiB | Local load ms | Warm median ms | Retrieval s | Already cached |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Timestral 5M | 0.100 | 0.053 | 20.8 | 233.5 | 118.8 | 39.4 | 0.001 | yes |
| Timestral 28M | 0.103 | 0.054 | 111.3 | 419.9 | 333.1 | 123.7 | 0.001 | yes |
| Timestral 209M | 0.104 | 0.050 | 837.3 | 1558.3 | 2732.3 | 658.1 | 0.001 | yes |

Retrieval is from the current cache state, not an estimate of cold download latency. Keep the strongest naive baseline as a reference and 28M as the demo default. For a CPU-first trial, start with 5M if it scores comparably on the target; move up only if a larger checkpoint earns its latency and memory cost on representative data. Keep manual review for unusual weeks.

See the [paired known-event ablation](ablation-known-future.md).
