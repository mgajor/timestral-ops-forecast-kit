# Build #2 — Timestral Ops Forecasting Kit

**The idea in one line:** Build a release-week support planning kit, test when its recommendations are worth acting on, and reuse the same forecasting workflow for SaaS revenue and usage planning.

**Status:** The local kit, evaluation, and public handover are available. See [Milestones](MILESTONES.md) for verification and the [build-in-public series](build-in-public.md) for ready-to-post LinkedIn drafts.

**Repo:** [`timestral-ops-forecast-kit`](https://github.com/mgajor/timestral-ops-forecast-kit)
**Public from day one:** Yes. This is the shareable build spec. Keep employer names, compensation targets, and identifiable work history in a private career brief outside this repo.

---

## Why this build, why now

Timestral is [Mistral AI's time-series foundation model family](https://huggingface.co/mistralai/Timestral-28M). This project uses it to answer a concrete ops question: **A release is scheduled for Tuesday. Which support queues might exceed capacity, and how much of the gap would an extra shift cover?**

- **Zero-shot:** Use a pretrained model without fine-tuning. The work is turning messy business inputs into forecasts an operator can verify and use.
- **Probabilistic:** Timestral returns 21 quantiles per time step. Use them to distinguish the median workload from the higher demand levels an ops team may choose to cover.
- **Covariates:** Separate observations available only in the past from future plans that were known when the forecast was issued. Represent calendar events and changing plans explicitly.
- **Multivariate inputs:** Model related series together. Returned quantiles still describe individual series and time steps; they do not give a joint distribution.
- **CPU first:** Start with 28M. Measure accuracy, runtime, and memory before recommending a checkpoint for a specific workflow.
- **Separate licenses:** Timestral code is Apache 2.0; model weights have a [Modified MIT license](https://huggingface.co/mistralai/Timestral-28M/blob/main/LICENSE). Use `TimestralForecaster.from_pretrained()` as a dependency; do not fork or redistribute the weights.

## What this build demonstrates

- **Forward-deployed / solutions engineering:** Turn a customer planning question into a runnable prototype, measure whether it beats a simple alternative, and integrate it through documented interfaces.
- **Implementation / technical account management:** Define discovery, input mapping, acceptance criteria, and handover. Explain when the team should trust the output and when it should use its existing plan.
- **Support Ops / RevOps:** Translate forecast uncertainty into capacity decisions and show how usage, revenue, and workload planning relate across teams.
- **Evaluation:** Publish reproducible scorecards, surface poorly calibrated segments, and report neutral or negative findings as plainly as wins.

The through-line is **implementation, not research**. No fine-tuning or benchmark claims. A useful handover and an honest baseline result matter more than a live integration demo.

---

## The two tracks — do both, share one core

Both tracks use the same synthetic SaaS business, forecast core, eval harness, and integration layer. Support Ops is the first public demo; RevOps reuses its ticket totals and shows how another team uses the same workflow.

### Track A — Support Operations Forecasting

**Question:** How many tickets / chats / calls will we get, by channel, over the next 7 / 14 days — and how should we staff for it?

**Series (daily counts):** Tickets, live chats, and phone calls, broken down by product tier. Generate support observations by date, channel, and tier. Keep the channel and tier labels attached to forecast targets for segment-level scoring. Use directly forecasted totals for channel-level or pooled staffing decisions; do not add up segment quantiles to estimate aggregate risk.

**Covariates:**
- Known-future: US holidays, scheduled releases, promos, and planned maintenance windows. Preserve when each plan became available; an unplanned outage is not a known-future feature.
- Past-only: marketing spend, website sessions, previous week's ticket backlog.
- Channel and product tier identify target series; they are not time-varying category inputs for an already segmented series.

**Decision output:**
- Median forecast per channel per day
- 80% and 90% intervals
- Daily staffing at p50, p80, and p90: convert workload to headcount using handling time by channel, productive hours per person, and scheduled capacity. Show the capacity an extra shift adds and any remaining gap at the selected percentile. This is a daily capacity plan, not an intraday roster.
- Make the planning percentile configurable. In a simple per-unit cost model, p80 corresponds to uncovered demand costing four times as much as spare capacity. Treat this as a planning assumption, not a universal rule; round to whole shifts and report the resulting capacity.
- Flag days where p90 exceeds scheduled capacity, and distinguish that risk flag from the staffing recommendation at the selected percentile.

### Track B — SaaS RevOps Forecasting

**Question:** Where is usage / revenue / support load heading together, and where does the risk sit?

**Series (multivariate, daily):**
- Active users or sessions.
- MRR or an explicitly labeled synthetic revenue proxy.
- The same ticket totals used by Track A, with a shared missingness mask. The generator can model a lag from usage to tickets without assuming the forecaster learns it.

**Covariates:**
- Known-future: pricing changes, feature launches, sales campaigns, and renewal cohort dates, as recorded at the forecast origin.
- Past-only: marketing spend, trial starts, onboarding completions.

**Decision output:**
- One multivariate model run, with a separate forecast and marginal interval for each series. Do not infer support load conditional on usage hitting p90 or claim that all series will fall within their bands simultaneously.
- Compare explicit inputs such as **ship Tuesday** vs. **delay a week**, holding the history and other inputs fixed. Report how forecast ticket load and the staffing gap differ. Label this a model scenario, not a causal estimate or a guarantee.
- One-page brief: what to watch, what would invalidate the forecast, and what action to consider if the interval widens.

---

## Data — synthetic first, real adapter optional

**Honesty rule:** The support and RevOps tracks are entirely synthetic. Say so in the README, reports, and shared charts. There is no customer data, scraped business data, or claim that the results generalize to a real operation.

### Primary: synthetic generator — `data/generate.py`

A seeded, reproducible generator that produces realistic business time series:

- Trend + weekly seasonality (Monday spike, weekend dip) + annual seasonality
- Holiday effects (dips) and release / promo spikes (known-future covariates)
- Noise, occasional outliers, and missing observations. Keep missing values distinct from observed zeros; do not impute the actuals used for scoring.
- A predeclared holdout shock week: combine a scheduled release known at the forecast origin with an unexpected demand surge. Score this period separately without exposing the surprise as a future covariate.
- Record the effective date and the known-as-of timestamp for each scheduled event or revision, so an earlier forecast sees the plan that existed then, not the final calendar.
- `data/config.yaml` holds base volumes by channel and tier, seasonal amplitudes, event effects, missing rates, and the seed. Generate both tracks from that config and a shared calendar. Build ticket totals from the same underlying counts. If segment and aggregate feeds have different gaps, document that the aggregate is a separately observed total, not an imputed segment sum.

The generator makes the workload assumptions inspectable: weekly patterns, event timing, and gaps in what an ops team can observe.

### Optional: real public-data adapter — `data/real_adapter.py`

Not required for M1–M3. If added, it must be:

- A *public, openly licensed* time-series dataset, used only to show zero-shot generalisation — not presented as support or revenue data
- A good candidate: the Monash Time Series Forecasting Archive, or the M5 / store-sales style public forecasting datasets that Timestral's own benchmarks (GIFT-Eval, TIME, fev-bench) draw from
- Clearly labeled in the README: "real-data sanity check, not the business story"

Do **not** use: scraped support tickets, private CRM exports, or any dataset that implies a real customer. If a real source cannot be licensed cleanly, skip it — the synthetic tracks are the deliverable.

---

## What the repo contains

### 1. Data — `data/`
- `generate.py` — seeded synthetic generator for both tracks
- `config.yaml` — generator parameters, documented
- `support_daily.csv`, `revops_daily.csv` — generated outputs, committed so a clone works without re-running the generator
- README note on synthetic assumptions, workload scale, segment definitions, and missingness.

### 2. Forecaster service — `service/`
- Thin wrapper around `TimestralForecaster.from_pretrained()`. Default to `mistralai/Timestral-28M` on CPU; support 5M, 123M, and 209M as configured alternatives. Pin the checkpoint and inference package revisions used for published results.
- `POST /forecast` accepts dated context and covariates and returns the median plus available quantiles. For Timestral, return all 21 levels. Include the method used, last observation date, and machine-readable warnings so CLI, API, and MCP callers can tell whether the forecast supports the requested decision.
- Validate shape `(B, V, T)` / `(B, T)` / `(T,)` and date/covariate alignment. Accept JSON `null` for missing observations and convert to NaN for Timestral. Keep the most recent 32,768 context steps; Timestral forecasts horizons longer than 1,024 steps in blocks. The public planning examples use 7- and 14-day horizons.
- `GET /health`, `GET /model-info`: service and model readiness, model ID/revision, context limit, and Timestral quantile levels.
- Dockerfile and pinned Python dependencies. CPU is the default; document the optional CUDA device setting.

#### Failure modes and fallback policy

Document the short-context and freshness thresholds before evaluation. Apply them to each requested forecast target, not just the newest timestamp in the request. Never return a naive forecast under a Timestral label.

| Condition | Service behavior |
|---|---|
| Malformed input, misaligned dates, or stale source data | Reject with a typed error and a corrective action. Never turn stale history into a current staffing recommendation. |
| Fresh context is too short for Timestral, required future covariates are unavailable, or the checkpoint cannot load | Warn and use seasonal naive only when there is sufficient fresh history for the requested target. Explicitly label it history-only. For scenario requests, say the fallback cannot answer the scenario; do not present its output as a release-driven staffing recommendation. If the fallback is not usable, return no forecast and explain why. |
| Optional covariate is missing | Warn and omit it only if that no-covariate path was evaluated; otherwise apply the history-only fallback policy. Missing is not equivalent to a known zero. |
| Fallback has enough history for a median but not enough past forecast errors for credible intervals | Return the median only and suppress percentile-based staffing advice. Do not fabricate uncertainty bands. |
| Known unusual event or observed shock | State what the scenario includes and what it leaves out. Use the shock-week backtest to document limits; do not promise detection of future surprises or trigger naive fallback merely because a shock is possible. |

UAT must cover fresh but short history with and without an eligible fallback, missing required and optional covariates, stale observations, and the shock-week case. Check the method, warning/error, and whether a staffing recommendation is actually supported.

### 3. Eval / backtest harness — `eval/`
**Backtest.** Use a chronological development/holdout split and rolling origins with a 14-day horizon and a weekly stride. Earlier holdout observations may enter history once they would have been available; neither future outcomes nor later revisions to planned events may leak into the inputs. Freeze the protocol before scoring. Compare all models on the same origins, horizons, and observed actuals. Report the 7- and 14-day planning windows separately.

**Baselines.** Compare Timestral against seasonal naive (use the most recent observed value for the matching weekday) and a trailing moving average. Form baseline predictive quantiles from empirical forecast errors at the corresponding lead time, using only errors with actuals available before the origin. Report where Timestral wins, ties, or loses; beating either baseline is not a release criterion.

**Metrics and segments.** Report weighted quantile loss (WQL), median MAE, and empirical coverage and mean width for the central 80% and 90% intervals. Report by target and, for support, by channel and tier; show channel × tier wherever the sample is adequate. Include the number of scored observations, mark sparse slices as inconclusive, and state the minimum sample rule and how overlapping origins are counted. Keep raw-unit errors and widths per series; for cross-track summaries, average normalized per-series WQL so dollars and high-volume queues do not dominate. Flag undefined scores and unsupported intervals rather than masking them with a pooled average. Break out the shock week and ordinary weeks; undercoverage is a finding, not a failed build.

**Model-size tradeoff matrix.** Backtest 5M, 28M, and 209M on the same protocol. Publish WQL by track, checkpoint size on disk, median warm CPU inference latency, and peak process memory. Measure runtime in isolated processes on the same CPU and fixed representative inputs (same context, variates, horizon, and batch size); report hardware, thread settings, repetitions, and whether measurements include loading. Separate one-time download and cached startup from warm inference. Keep 28M as the initial default; recommend a model based on measured accuracy and cost, not parameter count alone.

**Committed reference and ablation.** Publish `reports/baseline.md` and `reports/baseline.json` with the run config, data seed, model and dependency revisions, and score breakdowns. Re-run and produce a diff after meaningful changes. Run at least one paired ablation, such as omitting known-future events, on the same origins and report its measured effect overall and on event weeks. A null or negative result is valid; it does not prove a covariate matters.

### 4. Decision layer — `decisions/`
- `staffing.py` turns supported workload quantiles into a daily headcount and capacity-gap plan for Track A. Never derive a high-percentile total by adding marginal quantiles across queues or days.
- `revops_brief.py` summarizes per-series forecasts, modeled scenario differences, and action triggers for Track B.
- Plain-English output names the chosen planning percentile, assumptions, and risk: “At your p80 planning target, add one shift Tuesday. If demand reaches p90, the revised roster would still be short by Y tickets.”
- Surface forecast date, assumptions, and any fallback limitations in the output itself. If the forecast cannot support a decision, say so rather than silently substituting a number.

### 5. MCP integration — `integrations/`
- An MCP server exposing the forecaster as tools, e.g. `forecast_support_volume`, `forecast_revops`, `explain_forecast`
- A client can ask whether a Tuesday release puts support over capacity and get a forecast tied to the scenario inputs, along with intervals, assumptions, and any service warnings. The MCP layer must preserve the same fallback and error semantics as the API.
- Document local-only use, error responses, and first-run checkpoint download. Do not imply production authentication or multi-tenant deployment.

#### Optional: mock CRM round-trip

After M3, and only if it fits within one hour, add a local HubSpot- or Zendesk-style mock. Pull synthetic ticket counts into the existing input contract, run the same forecast flow, and write back a dated planning record with its method and warnings. Use a stable record key so reruns don't create duplicates. No live credentials, customer records, or writes to a real CRM. Cut the whole adapter if it threatens the timebox; it is not a milestone or release gate.

### 6. Documentation
- `README.md` — lead with the Tuesday release decision, chart, and link to the evidence. Explain how to run on CPU from a clean clone, which steps need network access the first time, and what both tracks show.
- `methodology.md` — explain synthetic data, time-of-availability rules, matched rolling backtests, baseline intervals, scoring and calibration by segment, and the limits of synthetic and zero-shot results.
- `implementation-guide.md` — customer discovery, mapping and freshness requirements, staffing assumptions, UAT for normal and degraded paths, go-live runbook, and handover. Explain who acts on alerts and what they should do when there is no usable forecast.
- `reports/` — committed reference, model-size matrix, and at least one diff report. Commit plot PNGs so readers can see the results without running anything.

---

## Milestones

1. **M1 — Data + first decision on CPU:** Generate and commit both CSVs. Pin the 28M checkpoint and run one Support Ops forecast with the median, interval bands, scheduled capacity, and a concrete p80 staffing example with visible assumptions. Commit one chart. Done = `python -m data.generate && python -m service.forecast --track support` works; the example is not yet an accuracy claim.
2. **M2 — Eval + measured tradeoffs:** Publish the rolling backtest against both naive baselines, the 5M/28M/209M matrix, the segment and shock-week results, and a paired covariate ablation. Done = a reproducible report says where each approach is useful and where it is not, with numbers.
3. **M3 — Service + MCP + decisions:** Expose FastAPI and MCP, generate the staffing plan and RevOps brief, and exercise the documented fallback and error paths. Done = a stranger can query the MCP server for a plan and tell whether the forecast supports the decision without reading code.
4. **M4 — Docs + build in public:** Finish the README, methodology, and implementation guide. Publish evidence-led posts as artifacts are ready, rather than waiting for the last milestone. Done = a hiring manager can understand the decision, evidence, and operating limits from the README, and each post links to the artifact behind its claim.

## "Done" looks like

- A stranger can clone the repo, run it on CPU, and reproduce a scored backtest report without asking a question.
- The report compares Timestral to both naive baselines, shows interval coverage **and** width by support channel and tier, isolates shock-week performance, and quantifies the checkpoint tradeoffs.
- A paired ablation documents what changed even if it reveals no benefit. No preset model winner or required performance regression.
- API and MCP callers can distinguish a model forecast, a labeled history-only fallback, and no usable forecast. Missing or stale inputs cannot silently drive a staffing recommendation.
- The implementation guide reads like a handover. The README and shared artifacts label the data synthetic and state what the results do and do not establish.

## The LinkedIn artifact — build in public, in series

Publish each post when its supporting artifact exists:

1. **“A release is scheduled Tuesday. Do we need another support shift?”** — one chart, an example capacity decision, and the assumptions behind it. No accuracy claim before the backtest.
2. **“When was seasonal naive good enough?”** — baseline scorecard, the widest or least reliable intervals by segment, and the measured CPU tradeoff across model sizes.
3. **“What would make you staff to p80 instead of p50?”** — show how handling time, staffing capacity, and the cost of missing demand change the answer.
4. **“What changes if the release slips a week?”** — RevOps scenario comparison with separate intervals for usage, revenue, and tickets; no causal or conditional claim.
5. **“I asked an agent for a staffing plan. It refused to use stale data.”** — show MCP returning a grounded forecast and then surfacing a degraded or unavailable case.

## Non-goals

- No fine-tuning or training. Zero-shot only — that's the point.
- No claim of SOTA, no claim to have improved Timestral, no redistribution of weights.
- No real customer / client data, no scraped support data.
- No production SLA, authentication, or multi-tenant deployment. The handover notes what production would require.

## Later builds (same pattern)

This is Build #2 in the public portfolio series. MCP is part of a concrete operations workflow here, not a separate demo. A fuller CRM systems project and a standalone implementation kit remain separate builds.
