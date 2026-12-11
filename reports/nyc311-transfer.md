# Can Timestral transfer to NYC 311 demand?

**On this short public-data holdout, pinned Timestral 5M had the lowest quantile loss with either eight weeks or a year of history.** With eight weeks it beat weekday naive by about 34% and boosted quantile regression by about 11%. With a year, its lead over boosting narrowed to about 3%; boosting had slightly lower median-forecast MAE. This supports a longer trial, not a general model ranking.

The p80 decision tells a different story: Timestral left the fewest requests above its threshold, but in the eight-week run it covered only 70% of forecasts at nominal p80. It left more spare capacity than the booster. Which threshold is preferable depends on the cost of a shortfall versus spare capacity; neither is reported here in staffing hours or dollars.

## Seven-day comparison

Each row uses 280 matched origin/lead forecasts over 46 actual dates. WQL is weighted quantile loss (lower is better), using the six common quantiles p05, p10, p50, p80, p90 and p95; these values are not directly comparable to M2's 21-level WQL. Interval width and all error and capacity figures are in requests. Uncovered and spare counts average over **all** scored origin/lead cells, including zero gaps; the [JSON](nyc311-transfer.json) also gives average uncovered demand conditional on a miss and the central 80% metrics.

| Input history | Method | WQL ↓ | Median MAE ↓ | Central 90% coverage | Mean 90% width | At or below p80 | Uncovered at p80 | Spare at p80 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 56 days | Seasonal naive | 0.0590 | 1,154 | 75.7% | 3,587 | 75.0% | 280 | 1,141 |
| 56 days | Boosted quantiles | 0.0435 | 805 | 57.9% | 2,009 | 50.4% | 253 | 496 |
| 56 days | Timestral 5M | **0.0388** | 803 | 81.4% | 3,369 | 70.0% | **181** | 736 |
| 365 days | Seasonal naive | 0.0539 | 1,140 | 96.8% | 6,090 | 78.6% | 226 | 1,221 |
| 365 days | Boosted quantiles | 0.0400 | **797** | 82.5% | 3,320 | 58.6% | 264 | 535 |
| 365 days | Timestral 5M | **0.0387** | 799 | 95.7% | 4,676 | 74.3% | **158** | 851 |

Daily origins give useful operational coverage but reuse outcomes at different leads. A secondary check using every seventh origin from the same start gives six non-overlapping forecasts, covering 42 dates. Timestral still had the lowest WQL in both settings: **0.0373 vs. 0.0457** for boosting with eight weeks and **0.0365 vs. 0.0393** with a year. This is a sensitivity check, not an independent dataset or a significance test.

## Data and protocol

- **Target:** Citywide daily count of agency-routable service requests created in the [NYC Open Data 311 dataset](https://data.cityofnewyork.us/d/erm2-nwe9). This isn't all 311 contacts, customer-support workload, or a staffing system. Only date and count were fetched; no request IDs, addresses, or individual records. See the city's [public-data terms](https://cityofnewyork.github.io/opendatatsm/publicpolicies.html) and the exact [snapshot query, retrieval timestamp, and checksum](../data/nyc311/snapshot.json).
- **Holdout:** October 16–November 30, 2026, after the [pinned 5M release](https://huggingface.co/mistralai/Timestral-5M/tree/bdd20cfc15a3fea0e4cb5ccef37f8d3ca7aa335f). This rules out these realized holdout counts appearing in training for that checkpoint, not prior exposure to NYC 311 history. All methods exclude the latest two completed days at issuance as an assumed reporting gap. The counts come from one later snapshot: the gap does not recreate past revisions or prove what was visible at each origin.
- **Methods:** Each fold uses the same last 56 or 365 observable days and the same weekday calendar. Seasonal naive uses the latest matching weekday plus empirical errors at the effective lead. Boosting fits separate quantiles on resolved historical labels using earlier lags, a trailing mean, target weekday, and lead. Timestral 5M uses frozen weights and weekday indicators, and forecasts across the gap before its seven scored days. Earlier holdout days enter later fits only once outside the gap; we did not tune on the score slice.
- **Limits:** One citywide series, one short autumn window, no other cities, no archived vintages, no actual capacity or roster. A central 90% interval and a one-sided p80 threshold answer different questions. Better overall WQL here is not evidence the model can predict incidents or meet a p80 service target without validation.

## Reproduce

From the repo root, use the committed aggregate snapshot. The first model run may download the pinned 5M weights; after caching, the command can also run with `HF_HUB_OFFLINE=1`.

```sh
uv run --locked --group public-data python -m eval.nyc311
uv run --locked --group public-data python -m unittest discover -s tests -p test_nyc311.py -v
```

Use `--output-dir` to preserve the committed results. The full [protocol](../eval/nyc311_protocol.yaml), [structured metrics](nyc311-transfer.json), and [per-origin predictions](nyc311-predictions.csv) are included. To retrieve a newer data vintage, use `uv run --locked python -m data.nyc311 --output-dir /path/to/new-snapshot`; don't overwrite the reference snapshot when comparing revisions.
