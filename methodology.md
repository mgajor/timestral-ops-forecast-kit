# Forecast methodology

## Synthetic business and information available at forecast time

The two tracks use one seeded synthetic SaaS business. Support has three directly observed channel totals and nine channel × tier series. RevOps has active users, a synthetic monthly recurring revenue proxy, and the exact same ticket total and missingness mask used in Support. The generator adds seasonality, planned event effects, outliers, and missing observations. A separately observed channel total can remain available when one of its tier feeds is missing. Blank targets are not scored or treated as zero.

The event calendar records both effective dates and UTC publication timestamps. For each forecast, use the latest revision available by the end of its origin date. An event's final date is not retroactively visible. Past-only covariates end at the origin. The November shock adds an unexpected demand surge on top of a scheduled release; the model sees the release if it was known at the origin, not the surge. Once shock observations have arrived, they can enter later origins' history just like any other observation.

## Holdout and comparisons

The frozen [protocol](eval/protocol.yaml) defines the holdout start, context, horizons, calibration minimums, and checkpoint revisions. Models run zero-shot, with no fitting on the holdout. The 7-day view scores leads 1–7 of each 14-day run so the two score windows share the same forecasts. Because 14-day windows roll weekly, a target date can be scored from two distinct origins; it is not counted twice within an origin. The resulting forecast errors are not independent.

- **Seasonal naive:** For each target and forecast weekday, carry forward the most recent observed value for that weekday within context.
- **Moving average:** Use the mean of the available observations in the trailing 28 days for each target.
- **Baseline quantiles:** Forecast historically from daily pseudo-origins. At each evaluation origin, select up to 365 days of resolved errors for each target and lead, take empirical error quantiles, then add them to the point forecast and clamp at zero. The calibrated median can differ from the unadjusted point forecast. No actual after the forecast origin may enter this calibration.
- **Ablation:** Drop known-event rows from both context and horizon for the 28M checkpoint, leaving the target and past-only inputs unchanged. Compare to the full 28M run on paired predictions. This tests the value of providing those rows under this protocol, not the causal effect of a release, promo, or holiday.

## Reading the scores

Weighted quantile loss (WQL) is twice the sum of pinball losses across all 21 quantiles, divided by the number of quantile levels and the sum of absolute observed demand for the target. Lower is better. Track-level WQL averages the normalized per-target scores, so the MRR proxy does not swamp tickets. The Support headline uses only direct channel totals; tier results are reported separately to avoid counting the same workload again. Coverage counts actuals between the interval endpoints, inclusive. Interval width gives coverage context: a model can cover more by returning much wider intervals. MAE and width stay in the target's original units, not pooled across unlike series.

Methods are compared on matched observed forecast cells. Sparse slices are descriptive, and a single shock week does not establish reliability under shocks in general. Central 80% or 90% interval coverage is also not the same as the one-sided probability of staying under a staffing threshold. These synthetic results establish neither live-data accuracy nor readiness to automate staffing decisions.

## CPU probe

Each checkpoint gets its own process, the same first Support holdout window, fixed PyTorch threads, warmups, and repeated timed calls. Checkpoint retrieval and cached load are timed separately from warm inference. Peak process RSS includes model loading and the probe, not the full rolling evaluation. Treat workstation latency as a comparison under the recorded setup, not a deployment SLA.

## Staffing decisions and incident review

The [separate staffing replay](reports/staffing-study.md) generates fresh synthetic histories and compares the operator-style weekday rule, raw 5M p80, and a per-queue/lead correction learned only from resolved errors. It measures staffed coverage, idle and uncovered contacts after rounding to whole shifts, and a sample cost ratio of four uncovered to one idle. The correction is not enabled in the service. This loss is not a dollar estimate and does not capture every cost of a staffing decision.

The escalation replay compares calendar and closed-day volume with the same rule plus timestamped synthetic error rates. The signal is deliberately correlated with some synthetic incidents; earlier routing is conditional on information arriving. It does not establish live alert accuracy or improve the forecast mechanically. M3 uses alerts to request human review, not to change shifts. In the RevOps demo, changing the known release date tests model sensitivity while holding history fixed; the result is not a causal estimate or a joint distribution over usage, revenue, and tickets.
