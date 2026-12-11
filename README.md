# Timestral Ops Forecasting Kit

**A release is scheduled for Tuesday. Which support queues might exceed capacity, and how much would one extra shift help?**

This demo runs Timestral-28M on CPU, forecasts tickets, chats, and calls together, and compares each queue's demand quantiles with its scheduled capacity. The CLI prints the release-day staffing plan and the gap before and after one extra shift. Daily demand cannot tell you how to roster individual hours.

**In the seven-day example:** One extra shift covers the Tuesday p80 gap for chats and calls. It adds capacity for 30 tickets but leaves about 50 tickets uncovered; reaching p80 in that queue takes three additional shifts.

![Synthetic support forecast with prediction intervals and release-day p80 compared with scheduled capacity and one extra shift](reports/m1-support-release.png)

All data is synthetic. The chart shows one modeled week, **not** evidence of accuracy, calibration, or a causal release effect. The scenario assumes the release ships as planned and excludes unplanned outages. For the evaluation across many origins, see the [backtest and CPU tradeoffs](reports/baseline.md) and [known-event ablation](reports/ablation-known-future.md).

See [Milestones](MILESTONES.md) for reproducible steps, artifacts, and verification by release.

## Run on CPU

With [uv](https://docs.astral.sh/uv/) installed, from the checkout root on Apple Silicon macOS or Linux x86-64:

```sh
uv sync --locked
source .venv/bin/activate
python -m data.generate && python -m service.forecast --track support
```

The first sync downloads the locked dependencies; the first forecast downloads the pinned [Timestral-28M checkpoint](https://huggingface.co/mistralai/Timestral-28M/tree/49b26409ac87b5935539a5d8ffe7f397b720db47) (~111 MB) to the Hugging Face cache. Weights are not included. After caching, set `HF_HUB_OFFLINE=1` to run inference without network access. The forecast defaults to seven days; pass `--horizon 14 --chart reports/support-14d.png` for the longer view without overwriting the default chart.

The planning percentile, handling time, productive minutes, and scheduled staffing are in [`data/config.yaml`](data/config.yaml). The example uses p80, six productive hours per shift, and dedicated queues. One ticket shift at 12 minutes per contact adds 30 tickets of modeled daily capacity. p80 is a policy input, not a universal staffing recommendation.

## Use the local service or MCP tools

Start the HTTP service with `uv run --locked uvicorn service.api:app --host 127.0.0.1 --port 8000`, then open `/docs` to try the Support staffing and RevOps comparison demos. For a local agent, run `uv run --locked python -m integrations.mcp_server` over stdio. The [M3 runbook](service-guide.md) covers client setup, request shapes, checkpoint downloads, and when the service requests human review instead of recommending shift changes.

## Reproduce the backtest

After the setup above, run `python -m eval.backtest` to regenerate the reference reports. On the first run, the three checkpoints need about 1 GB of cache space in total. Use `--output-dir` to keep a comparison run separate. See the [methodology](methodology.md) for what the scores measure and what they cannot establish.

The [pre-M3 staffing study](reports/staffing-study.md) tests whether calibrating p80 saves staffing capacity and whether earlier telemetry improves escalation. Its [synthetic replay data and decisions](reports/staffing-data/) are separate from the M2 reference inputs. Reproduce with `python -m eval.staffing_study`.

## Synthetic data

| File | Contents |
|---|---|
| `data/support_daily.csv` | Daily ticket, chat, and phone counts by Free, Pro, and Enterprise tier, plus directly observed channel totals and past-only marketing, sessions, and backlog features. |
| `data/revops_daily.csv` | Daily active users, synthetic MRR proxy in USD, the same ticket totals and missing dates as Support Ops, and past-only business inputs. The RevOps forecast and brief are not part of the M1 CLI. |
| `data/event_calendar.csv` | Scheduled events and revisions with effective dates and UTC `known_as_of` timestamps. The forecast reads the latest version available at its origin, not the final calendar. |

The generator models weekday and seasonal patterns, holidays, planned events, outliers, and missing observations. Blank cells are missing, not zero. The aggregate and tier feeds have independent gaps; a present total is not imputed from missing segments. A November holdout shock is recorded in the config; the unexpected extra demand is not supplied as a future input. The October demo forecasts only from history available at the stated origin.
