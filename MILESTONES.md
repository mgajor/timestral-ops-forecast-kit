# Milestones

For each milestone, record the steps to reproduce it, link the resulting artifacts, and state what the checks did and did not establish. Keep planned work in the [build spec](build-2-timestral-forecasting-spec.md); add milestone entries only for work with evidence.

## M1 — First CPU forecast

1. Install the locked Python dependencies with `uv sync --locked` and activate `.venv`.
2. Run `python -m data.generate` to regenerate the [support data](data/support_daily.csv), [RevOps data](data/revops_daily.csv), and [as-of event calendar](data/event_calendar.csv) from the seed in [`data/config.yaml`](data/config.yaml).
3. Run `python -m service.forecast --track support` to load the pinned Timestral-28M checkpoint on CPU, print the release-day staffing plan, and write the [forecast chart](reports/m1-support-release.png).
4. Run `python -m unittest discover -s tests -p 'test_m1.py' -v` to check reproducible exports, shared ticket observations, plan availability, future-data isolation, and shift-capacity boundaries. With the model cached, set `HF_HUB_OFFLINE=1` and run the forecast with `--horizon 7` and `--horizon 14` to check both supported planning horizons.

**Observed:** The seven-day example needs one extra shift each for chats and calls at p80. One ticket shift adds room for 30 contacts and leaves about 50 uncovered; three extra ticket shifts reach p80. Both horizons ran offline on Apple Silicon. These are scenario outputs, not accuracy or calibration results. No customer data or checkpoint weights are published.

## M2 — Backtest, calibration, and CPU tradeoffs

1. Recreate the M1 inputs and use the frozen [`eval/protocol.yaml`](eval/protocol.yaml): 365 days of context, a June 1 holdout start, weekly origins, and 14-day forecasts scored over both the first seven and all fourteen leads. The first forecast uses data through May 31; later origins may use outcomes that have since arrived.
2. Run `python -m eval.backtest` to compare the three pinned Timestral checkpoints and both naive baselines on the same observations. Baseline intervals come from past, resolved errors at the corresponding lead time. Timestamped calendar revisions are visible only after publication; the November shock is a scoring slice, never a covariate.
3. Read the [baseline report](reports/baseline.md), [machine-readable results](reports/baseline.json), and [paired ablation](reports/ablation-known-future.md). The ablation removes the known-event covariate rows from both history and horizon in the otherwise identical 28M runs. The checkpoint probe separates cache retrieval, cached model load, and warm inference.
4. Run `python -m unittest discover -s tests -p 'test_eval*.py' -v` to verify the calendar and residual cutoffs, shared masks, and score calculations. Set `HF_HUB_OFFLINE=1` after all checkpoints are cached; use `--output-dir` to write a comparison run without replacing the reference reports. First run needs about 1 GB of checkpoint downloads; none are committed.

**Observed:** Over 29 origins, 5M led Support on 14-day WQL (0.100 vs. seasonal naive at 0.145), and 209M led RevOps (0.050 vs. 0.078). The nominal 90% intervals from all three checkpoints missed every scored Support channel-total observation during the single injected shock week. Removing known events worsened Support event-week WQL by only 0.0007, while some slices improved. Compare the [chart](reports/m2-backtest.png) and both reports before choosing a checkpoint or relying on a staffing threshold.

### Before M3 — Staffing and incident replay

1. Run `HF_HUB_OFFLINE=1 python -m eval.staffing_study` after caching the pinned 5M checkpoint (omit offline mode for the initial download). The [frozen protocol](eval/staffing_protocol.yaml) generates two new Support histories without overwriting M2 inputs or results.
2. Read the [staffing study](reports/staffing-study.md), [structured scores](reports/staffing-study.json), and [replay CSVs](reports/staffing-data/). The CSVs expose workload and timestamped telemetry inputs, event calendars, matched staffing decisions, and noon/close review flags. Outcome labels are for scoring only.
3. Run `python -m unittest discover -s tests -p 'test_staffing_study.py' -v` for residual cutoffs, alert timing, and shift rounding. The original Support, RevOps, and calendar exports still regenerate byte-for-byte against the M2 reference hashes.

**Observed:** Routine p80 recalibration did not lower the example staffing cost at any tested lead. Adding timely telemetry produced earlier first reviews on four synthetic incident replays and caught one missed by calendar and volume alone; it raised routine review days from 3 to 5 of 354. Carry this distinction into M3: an alert changes who reviews the forecast, not how many shifts the system automatically adds. This is not a comparison with actual human plans.

## M3 — Local HTTP and MCP decision workflows

1. Install the locked dependencies with `uv sync --locked`. Start the [local HTTP service or stdio MCP server](service-guide.md). Check `/health` and `/model-info` to distinguish a cold model from a ready or unavailable one.
2. Run the Support demo for dated median and 80%/90% bands, a p80-based daily capacity plan, and separate p90 risk flags. Run the RevOps demo to compare shipping on Tuesday with postponing a week, holding other inputs fixed. The scenarios are modeled, not causal.
3. Exercise the guarded paths with `HF_HUB_OFFLINE=1 TIMESTRAL_SMOKE=1 OMP_NUM_THREADS=4 uv run --locked python -m unittest discover -s tests -p 'test_m3*.py' -v` after caching 5M. The smoke checks cover real inference on HTTP and MCP, common errors across the transports, stale input, checkpoint failure, short history, missing covariates, and signal timing. Use the [runbook](service-guide.md) for Docker and custom input details.

**Operating rule:** Routine advice uses raw quantiles. Announced major rollouts and fresh abnormal signals request human review; affected dates retain modeled demand but suppress recommended shifts. A fallback can describe history only. None of these workflows automatically changes staffing or contacts a CRM.

**Verified:** All 26 tests passed with offline 5M smoke enabled, including real stdio tools and HTTP demos. The live default 28M service returned Support intervals and a 14-day RevOps comparison; the Support demo also ran through the browser's Swagger UI. A real 5M request returned 1,025 leads across Timestral decode blocks. The Dockerfile is supplied, but the image was not built locally because the Docker daemon was unavailable.

## M4 — Public handover and build-in-public series

1. Follow the [README quickstart](README.md#run-on-cpu) from a clean clone to reproduce the Tuesday staffing decision. The README links the M2 backtest and the later staffing replay so neither is confused with the single-week demo.
2. Use the [implementation guide](implementation-guide.md) for discovery, data ownership and mapping, UAT, shadow rollout, and operator sign-off. Use the [service runbook](service-guide.md) for the HTTP and MCP commands.
3. Review the [captured workflow](reports/m4-workflow-demo.json): default CPU staffing, the paired RevOps comparison, a successful MCP call, a history-only fallback, and a typed stale-data rejection.

**Verified:** The CPU quickstart ran from a clean GitHub clone with a fresh locked environment and cached 28M weights. Live HTTP and MCP returned matching Support plans; the documented fallback and stale requests reproduced the captured outcomes. The Docker daemon was unavailable, so the container build remains unverified.

## Follow-up — NYC 311 transfer experiment

1. Use the separate [aggregate snapshot](data/nyc311/daily.csv) and [provenance](data/nyc311/snapshot.json). The original synthetic datasets and M2 reference reports are unchanged.
2. Run `uv run --locked --group public-data python -m eval.nyc311` to compare the pinned 5M checkpoint, weekday naive, and boosted quantiles. See the [transfer report](reports/nyc311-transfer.md) for the matched holdout, publication-gap assumption, threshold tradeoffs, and verification commands.

**Observed:** On this one post-release holdout, 5M led on quantile loss with 56 and 365 days of history, but its eight-week p80 threshold covered only 70% of forecasts. The scores measure public demand, not human parity or staffing savings.

## Follow-up — Chicago 311 cold-start replication

1. Use the frozen [Chicago aggregate snapshot and query](data/chicago311/snapshot.json) alongside the unchanged NYC snapshot.
2. Run `uv run --locked --group public-data python -m eval.replication311` for the matched 4-, 8-, 12-, and 52-week comparisons. The [report](reports/311-replication.md) records the test criterion, all score slices, source terms, and limits.

**Observed:** The short-history WQL edge replicated across both cities, but boosting led in Chicago with a year of history. At eight weeks, Timestral p80 covered 70.0% in NYC versus 89.6% in Chicago; treat the forecast as a first pass, not the threshold as a universal operating rule.
