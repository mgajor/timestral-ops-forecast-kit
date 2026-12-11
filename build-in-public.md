# Build in public: five posts

Ready-to-post LinkedIn copy. Run them in order or share one on its own. Each draft links to its evidence. This GitHub page is public; it does not mean the drafts have been posted to LinkedIn.

## 1. A release is scheduled Tuesday. Do we need another support shift?

I wanted to see whether a forecast could help answer a question a Support lead actually has: should I find extra coverage for Tuesday's release?

In one synthetic week, the p80 plan says one extra shift covers the chat and phone gaps. One extra ticket shift handles 30 contacts but still leaves about 50 uncovered. Getting to the chosen planning target takes three extra ticket shifts in that queue.

What made the output useful wasn't a point forecast. It was putting the forecast next to scheduled capacity, productive hours, and handling time. Change those assumptions and you may make a different call.

This is daily capacity, not an hourly roster, and one simulated release week is not evidence of accuracy.

Chart and CPU demo: https://github.com/mgajor/timestral-ops-forecast-kit#timestral-ops-forecasting-kit

*Attach: [Tuesday release chart](reports/m1-support-release.png).*

## 2. The benchmark looked good. Then the shock week arrived.

I compared Timestral with two simple baselines across 29 weekly forecast origins on synthetic Support and RevOps data. In Support, the 5M checkpoint beat seasonal naive on 14-day weighted quantile loss: 0.100 vs. 0.145, lower is better. It also ran in about 39 ms median warm inference on the recorded CPU probe. The 209M checkpoint took about 658 ms on that same workload and did not improve the Support score.

The more useful finding: the 5M model's nominal 90% Support bands covered 90.8% overall. In the single injected demand shock, none of the tested Timestral checkpoints covered any scored Support channel-total observation with their 90% bands.

An overall coverage number can look fine while hiding the week an operator cares most about. I'm keeping the naive benchmark and the shock slice visible, not treating either result as live-data performance.

Backtest: https://github.com/mgajor/timestral-ops-forecast-kit/blob/main/reports/baseline.md#what-the-backtest-found

*Attach: [backtest chart](reports/m2-backtest.png).*

## 3. A better coverage number can make a staffing policy worse.

p80 is a staffing choice, not a universal target. If an uncovered contact costs four times as much as spare capacity in a simple per-contact loss model, p80 is a sensible starting point. Shift rounding, queue constraints, and what happens during an incident all matter after that.

In a fresh synthetic replay, recalibrating the 5M p80 threshold lifted routine seven-day staffed coverage from 94.7% to 95.1%. It also raised average idle capacity from 61.8 to 63.6 contacts per queue-day. Under the cost ratio I set before the replay, the recalibrated policy cost more, not less.

So I left recalibration off by default. That isn't a claim about real human plans. It is a reminder to score the decision a person must make, not just the coverage metric.

Decision replay and data: https://github.com/mgajor/timestral-ops-forecast-kit/blob/main/reports/staffing-study.md#staffing-outcomes

## 4. What changed when I moved the release a week? Very little, in this model.

I held the history and other inputs fixed, then ran two synthetic RevOps forecasts: ship October 27 or delay to November 3. The model returned separate intervals for usage, an MRR proxy, and tickets.

The largest modeled difference in median tickets anywhere in the window was about 1.3 contacts. The first Tuesday still showed a roughly 148–149 ticket gap against scheduled capacity at p90 in both scenarios. Based on this output alone, I wouldn't use a one-week delay as a staffing fix.

That doesn't mean release dates don't matter. It means this checkpoint and these inputs produced a small difference. It's a sensitivity check, not a causal estimate or the probability that all three series move together.

Captured scenario comparison: https://github.com/mgajor/timestral-ops-forecast-kit/blob/main/reports/m4-workflow-demo.json#L100-L135

## 5. I asked the forecasting tool for help. It refused stale data.

A successful API call isn't the same thing as a recommendation worth acting on.

I ran the same forecasting workflow through FastAPI and a real MCP stdio session. The normal synthetic case returned a dated staffing plan. A short but usable history returned a labeled seasonal-naive median, no intervals, and no support for the release scenario. When the last observations were stale, the MCP tool returned `stale_data` and no forecast at all.

I made escalation a separate action: a major rollout or a fresh abnormal signal asks a person to review the plan. It does not automatically add shifts. That's the behavior I'd want to see before I'd even start a shadow pilot.

Captured stdio calls: https://github.com/mgajor/timestral-ops-forecast-kit/blob/main/reports/m4-workflow-demo.json#L136-L244

Local tool setup: https://github.com/mgajor/timestral-ops-forecast-kit/blob/main/service-guide.md#configure-a-local-mcp-client
