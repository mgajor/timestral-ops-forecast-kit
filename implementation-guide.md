# Implementation guide: Support and RevOps pilot

**Decision owner:** Support workforce planning approves any shift change. **Start in shadow mode:** generate dated recommendations next to the current plan; do not change schedules or write back to a business system. The kit ships with synthetic data only. A real pilot needs a private data pipeline and its own acceptance criteria.

## 1. Discovery and ownership

| Ask before connecting data | Record in the pilot plan |
|---|---|
| Who plans each queue, and when must a shift be committed? | A named Support owner and backup, planning cutoff, 7- or 14-day horizon, and how much notice is needed to add cover. |
| What counts as one contact? How are reopened, transferred, abandoned, and duplicate contacts counted? | One written definition per channel, timezone/cutoff, and the owner of reconciliations when sources disagree. |
| Are people dedicated to queues? How much of a shift is productive after breaks, meetings, training, and handoffs? | Scheduled shifts, productive minutes, handling minutes per contact, and exceptions. Pooled staffing and intraday rosters require a different capacity model. |
| What does undercoverage cost? When is idle capacity acceptable? | Approved planning percentile, business cost ratio, minimum staffing rules, and the maximum review workload the team can handle. |
| Who owns release, promo, and incident records? When did those records become visible? | A versioned calendar with publication timestamps and an incident owner who can confirm the need for review. |
| What question does RevOps need answered? | The two scenarios, reporting units for usage and revenue, decision date, and who can change the plan. |

Data owners handle feed delays, missing targets, and corrected totals. The release or incident owner confirms anomalies and scenario assumptions. The Support owner decides whether to keep current staffing, request help, or override the advice; RevOps owns interpretation of the scenario brief. The technical owner maintains pinned dependencies and checkpoints and records service changes.

## 2. Map the data at the decision cutoff

| Source | Request mapping | Acceptance check |
|---|---|---|
| Helpdesk, chat, telephony | `context`: one batch of `tickets_total`, `chats_total`, `calls_total` when requesting staffing. Supply daily UTC dates through `as_of`. | Reconcile closed daily totals against source exports for an agreed sample. Missing is `null`, not zero. Review freshness per target. |
| Product analytics and billing | RevOps targets: active users, recurring revenue in a consistent currency or an explicitly labeled proxy, and the same ticket feed. | Align by date and reporting unit; do not use a restated value before the date it was available. |
| Marketing, usage or backlog history | `past_covariates`, aligned to context dates. | Cut rows at issuance. Before daily close, the origin day's closed counts and past-only inputs must be `null`. |
| Release, marketing and maintenance plans | `known_covariates`, aligned across context and forecast days; known major dates in `signals.major_rollout_dates`. | Replay the latest plan version available at `issued_at` or the default UTC close. The caller owns as-of filtering for custom arrays; the service cannot recover a publication time from a number. |
| Incident monitoring | Optional `signals.telemetry`, with observed/published timestamps and an error rate in `[0,1]`; optionally enable `check_closed_volume`. | Check the signal's ownership, timeliness, and ordinary-day review burden. Do not reuse the synthetic threshold as a production alert without validation. |
| Workforce roster | `staffing`: productive minutes, handling time and scheduled shifts for each named Support queue. | Reconcile capacity against the roster: `scheduled shifts × productive minutes ÷ handling minutes`. Freeze assumptions for a backtest. |

Start from the [request and tool contract](service-guide.md#custom-requests-and-review-rules). The demo Timestral path needs at least **32 observed days per target** and valid covariates. The origin row is required and each target must have an observation no more than **two calendar days** old relative to `as_of`. For current decisions, the caller must also verify that `as_of` is the intended business date; a deliberately historical request is valid for replay.

## 3. UAT: sign off on the decision, not just a 200

Use the [local service runbook](service-guide.md) for startup. The [captured synthetic workflow](reports/m4-workflow-demo.json) provides normal, fallback, and stale examples. The milestone smoke command exercises real HTTP and MCP inference; rehearse the source mappings and manual actions with the pilot team before using any real data.

| Test | Expected outcome | Owner sign-off |
|---|---|---|
| Routine Support plan | `timestral`, per-queue median and bands, correct shift rounding, and a p90 capacity flag distinct from the p80 recommendation. Spot-check one day against the roster. | Support |
| Paired RevOps plans | Same origin/history, different release inputs. Separate usage, revenue, and ticket intervals and matched dates; no conditional or causal claim. A history-only result cannot answer the comparison. | RevOps |
| Old data in one otherwise fresh batch | `stale_data` in HTTP/MCP. No plan; refresh the affected queue and keep the current roster. | Data |
| Malformed shape or date gap | `invalid_request`; correct the mapping before retrying. | Technical |
| Short history, missing covariates, or checkpoint unavailable | Labeled `seasonal_naive` when a weekday reference exists; p50 only without enough resolved errors; no shift recommendation. Without a usable weekday history, `no_usable_forecast`. | Technical + Support |
| Major rollout or fresh abnormal signal | `review_required`; modeled demand remains visible, but recommended/additional shifts are unset on affected dates. An out-of-date or not-yet-published telemetry reading cannot trigger this review. | Release/incident owner + Support |
| Unexpected demand surge | No promise of advance detection. Once verified evidence arrives, route to the incident workflow; a fallback is not an incident forecast. | Incident owner |

## 4. Shadow rollout and stop conditions

1. **Before the first run:** name the data, on-call, and decision owners. Pin the environment and model revision; cache the checkpoint and confirm a real inference. Keep the service on localhost. Capture the existing planning rule and effective timestamps before outcomes arrive.
2. **At every planning cutoff:** reconcile the input date and each feed's last observation. Archive the as-of inputs, method/revision, warnings, proposed shifts, final human plan, and reason for each override in approved internal storage. Never publish real pilot records to this repository.
3. **When review is required:** the Support owner checks release scope, incident signal and timestamps, scheduled coverage, and the existing playbook. Keep the current plan unless a named owner approves a change. For unavailable/stale forecasts, contact the data or technical owner, refresh, then rerun and verify the new origin. Do not turn a history-only fallback into release staffing.
4. **On pilot review:** compare against dated manual plans or the existing rule on the same forward windows. Track upper-tail misses, staffed coverage, uncovered demand, idle capacity, override rate, and days sent to review. Break out queue, planning lead, and routine vs. event weeks. Agree thresholds and observation windows before scoring; don't tune on the test slice.
5. **Pause or revert:** if inputs cannot be reconciled, incidents outrun the review process, or the agreed cost/coverage/review thresholds fail, stop using model advice and operate from the existing plan. Restore the last approved pinned build only after replay and owner sign-off.

A production deployment is outside this kit: it would need authenticated access, authorization, private data handling and retention, input limits, monitoring and on-call ownership, and a prospective comparison before any scheduling integration. The [methodology](methodology.md) explains why synthetic backtests and alert replays are not evidence of live accuracy or human parity.
