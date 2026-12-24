# Timestral Ops Forecasting Kit

**A release is scheduled for Tuesday. Which support queues might exceed capacity, and how much would one extra shift help?**

This demo runs Timestral-28M on CPU, forecasts tickets, chats, and calls together, and compares each queue's demand quantiles with its scheduled capacity. The CLI prints the release-day staffing plan and the gap before and after one extra shift. Daily demand cannot tell you how to roster individual hours.

**In the seven-day example:** One extra shift covers the Tuesday p80 gap for chats and calls. It adds capacity for 30 tickets but leaves about 50 tickets uncovered; reaching p80 in that queue takes three additional shifts.

![Synthetic support forecast with prediction intervals and release-day p80 compared with scheduled capacity and one extra shift](reports/m1-support-release.png)

The Support and RevOps kit uses synthetic data. The chart is one modeled week, not evidence of accuracy or the causal effect of a release. The service compares an explicit ship-vs-delay plan in RevOps and withholds shift recommendations on dates flagged for human review.

## What the backtest found

- **Support:** Across 29 weekly origins, Timestral 5M scored **0.100 vs. 0.145** for seasonal naive on 14-day weighted quantile loss (lower is better). It was also the fastest checkpoint on the recorded CPU probe.
- **RevOps:** 209M led on the joint-input task (**0.050 vs. 0.078** for seasonal naive), but took about 17× as long as 5M on that same Support CPU probe. The returned intervals are per series and date, not a joint probability.
- **When not to trust it:** All three checkpoints missed every scored Support channel-total observation with their nominal 90% bands during one injected shock week. A separate replay found that routine p80 recalibration did not lower the modeled staffing cost, while earlier telemetry sometimes helped route incidents to review. No automatic staffing changes or live-data accuracy claim.

[Backtest and CPU tradeoffs](reports/baseline.md) · [Known-event ablation](reports/ablation-known-future.md) · [Staffing replay](reports/staffing-study.md) · [Methodology](methodology.md)

## Run on CPU

With [uv](https://docs.astral.sh/uv/) installed, from the checkout root on Apple Silicon macOS or Linux x86-64:

```sh
git clone https://github.com/mgajor/timestral-ops-forecast-kit.git
cd timestral-ops-forecast-kit
uv sync --locked
uv run --locked python -m service.forecast --track support
```

The generated inputs are included; `uv run --locked python -m data.generate` regenerates them. The first sync downloads the locked dependencies and may install Python 3.12; the first forecast downloads the [pinned 28M checkpoint](https://huggingface.co/mistralai/Timestral-28M/tree/49b26409ac87b5935539a5d8ffe7f397b720db47) (~111 MB) to the Hugging Face cache. Weights are not included. After caching, set `HF_HUB_OFFLINE=1` to run inference without network access. The default horizon is seven days; use `--horizon 14 --chart reports/support-14d.png` to keep the longer chart separate.

The planning percentile, handling time, productive minutes, and scheduled staffing are in [`data/config.yaml`](data/config.yaml). The example uses p80, six productive hours per shift, and dedicated queues. One ticket shift at 12 minutes per contact adds 30 tickets of modeled daily capacity. p80 is a policy input, not a universal staffing recommendation.

## Use the local service or MCP tools

Start the HTTP service with `uv run --locked uvicorn service.api:app --host 127.0.0.1 --port 8000`, then open `/docs` to try the Support staffing and RevOps comparison demos. For a local agent, run `uv run --locked python -m integrations.mcp_server` over stdio. The [M3 runbook](service-guide.md) covers client setup, request shapes, checkpoint downloads, and when the service requests human review instead of recommending shift changes.

## Reproduce the backtest

After setup, run `uv run --locked python -m eval.backtest` to regenerate the reference reports. The three checkpoints need about 1 GB of cache space in total. Use `--output-dir` to keep a comparison run separate.

Run `uv run --locked python -m eval.staffing_study` to reproduce the [staffing replay](reports/staffing-study.md). Its [input CSVs and decisions](reports/staffing-data/) are separate from the M2 reference inputs.

## Public-data follow-ups: NYC and Chicago 311

The [NYC 311 transfer experiment](reports/nyc311-transfer.md) asks whether the small checkpoint still helps with real public-service demand. It compares Timestral 5M, seasonal naive, and boosted quantile regression on the same post-release holdout with eight weeks versus a year of history. The aggregate snapshot and scored predictions are included. This is separate from the synthetic Support and RevOps results, and does not measure staffing savings.

The [NYC–Chicago replication](reports/311-replication.md) extends the comparison to 4, 8, and 12 weeks and a year. The short-history advantage replicated; the p80 planning threshold did not calibrate consistently across cities. The replication report includes the Chicago source terms, required disclaimer, and reproduction commands.

The [third 311 experiment](reports/capacity311/) holds weekly capacity constant across 363 matched weeks. Rolling weekday adjustments reduced modeled shortfall by 4.64% in Chicago and 0.43% in NYC, with more weekend shortfalls in both cities. Most dates predate model release.

## Synthetic data

| File | Contents |
|---|---|
| `data/support_daily.csv` | Daily ticket, chat, and phone counts by Free, Pro, and Enterprise tier, plus directly observed channel totals and past-only marketing, sessions, and backlog features. |
| `data/revops_daily.csv` | Daily active users, synthetic MRR proxy in USD, the same ticket totals and missing dates as Support Ops, and past-only business inputs. The RevOps forecast and brief are not part of the M1 CLI. |
| `data/event_calendar.csv` | Scheduled events and revisions with effective dates and UTC `known_as_of` timestamps. The forecast reads the latest version available at its origin, not the final calendar. |

The generator models weekday and seasonal patterns, holidays, planned events, outliers, and missing observations. Blank cells are missing, not zero. The aggregate and tier feeds have independent gaps; a present total is not imputed from missing segments. A November holdout shock is recorded in the config; the unexpected extra demand is not supplied as a future input. The October demo forecasts only from history available at the stated origin.

## Handover and release notes

- [Implementation guide](implementation-guide.md): source mapping, acceptance checks, shadow rollout, and who decides when a forecast is flagged.
- [Milestones](MILESTONES.md): reproduction steps, artifacts, and verification for M1–M4.
