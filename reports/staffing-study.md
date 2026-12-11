# Staffing thresholds and incident review — synthetic replay

Two fresh seeds; M2 is unchanged. This compares synthetic policies, not human staffing performance.

We score matched queue-days at leads 1, 3, and 7. Routine includes ordinary scheduled releases, but excludes major rollouts and surprise episodes. The operator-style rule uses the last observed matching weekday plus a fixed buffer (10% routine, 30% release, 55% major rollout). It is not measured human judgment. Calibration uses resolved non-major forecast errors for the same queue and lead, including earlier holdout observations once available. On announced major rollouts, the calibrated policy retains raw p80 pending review.

## Staffing outcomes

Capacity is based on whole shifts in dedicated queues. Miss and idle counts are contacts per scored queue-day. The example loss is `4 × uncovered + idle` in relative cost units, not dollars. Coverage is one-sided; staffed coverage can exceed threshold coverage because shifts are rounded up. See JSON for thresholds, per-queue, per-seed and per-lead breakdowns; repeated dates and fixed episode schedules are not independent.

| Regime | Lead | Policy | Queue-days | Staffed coverage | Uncovered/day | Idle/day | Relative cost/day |
|---|---:|---|---:|---:|---:|---:|---:|
| routine | 1 | Operator-style rule | 1037 | 86.7% | 4.1 | 70.2 | 86.6 |
| routine | 1 | Raw 5M p80 | 1037 | 94.9% | 2.3 | 64.3 | 73.4 |
| routine | 1 | Calibrated 5M p80 | 1037 | 95.0% | 2.3 | 64.5 | 73.8 |
| routine | 3 | Operator-style rule | 1037 | 86.7% | 4.1 | 70.2 | 86.6 |
| routine | 3 | Raw 5M p80 | 1037 | 94.9% | 1.9 | 64.4 | 72.2 |
| routine | 3 | Calibrated 5M p80 | 1037 | 95.1% | 2.0 | 65.0 | 72.9 |
| routine | 7 | Operator-style rule | 1037 | 86.7% | 4.1 | 70.7 | 87.2 |
| routine | 7 | Raw 5M p80 | 1037 | 94.7% | 1.9 | 61.8 | 69.2 |
| routine | 7 | Calibrated 5M p80 | 1037 | 95.1% | 1.8 | 63.6 | 70.7 |
| major rollout | 1 | Operator-style rule | 56 | 87.5% | 9.6 | 89.4 | 127.8 |
| major rollout | 1 | Raw 5M p80 | 56 | 53.6% | 19.8 | 17.0 | 96.3 |
| major rollout | 1 | Calibrated 5M p80 | 56 | 53.6% | 19.8 | 17.0 | 96.3 |
| major rollout | 3 | Operator-style rule | 56 | 87.5% | 9.6 | 89.4 | 127.8 |
| major rollout | 3 | Raw 5M p80 | 56 | 44.6% | 30.2 | 14.7 | 135.4 |
| major rollout | 3 | Calibrated 5M p80 | 56 | 44.6% | 30.2 | 14.7 | 135.4 |
| major rollout | 7 | Operator-style rule | 56 | 87.5% | 9.6 | 89.4 | 127.8 |
| major rollout | 7 | Raw 5M p80 | 56 | 44.6% | 28.6 | 15.2 | 129.5 |
| major rollout | 7 | Calibrated 5M p80 | 56 | 44.6% | 28.6 | 15.2 | 129.5 |
| surprise | 1 | Operator-style rule | 95 | 11.6% | 102.4 | 2.5 | 412.0 |
| surprise | 1 | Raw 5M p80 | 95 | 32.6% | 57.9 | 6.9 | 238.7 |
| surprise | 1 | Calibrated 5M p80 | 95 | 32.6% | 57.9 | 7.7 | 239.2 |
| surprise | 3 | Operator-style rule | 95 | 11.6% | 102.4 | 2.5 | 412.0 |
| surprise | 3 | Raw 5M p80 | 95 | 16.8% | 82.8 | 1.8 | 333.1 |
| surprise | 3 | Calibrated 5M p80 | 95 | 16.8% | 83.5 | 1.8 | 335.9 |
| surprise | 7 | Operator-style rule | 95 | 11.6% | 102.4 | 2.5 | 412.0 |
| surprise | 7 | Raw 5M p80 | 95 | 12.6% | 89.9 | 1.4 | 361.2 |
| surprise | 7 | Calibrated 5M p80 | 95 | 14.7% | 88.6 | 1.8 | 356.3 |

## Escalation replay

Compare the planned-rollout and closed-day volume rule with the same rule plus a noisy error-rate signal. The synthetic clock assumes midnight onset; telemetry can arrive at noon and contact totals only at daily close. A miss means no alert before the episode ended. Major rollouts are routed to review from the calendar, and excluded from routine review counts. Telemetry flags review; it does not change staffing in this test.

| Seed | Surprise start | Calendar + volume (hours) | With telemetry (hours) |
|---:|---|---:|---:|
| 67721 | 2026-06-22 | 24 | 24 |
| 67721 | 2026-08-20 | miss | 60 |
| 67721 | 2026-10-14 | 24 | 12 |
| 67721 | 2026-11-07 | 24 | 24 |
| 72139 | 2026-06-22 | 24 | 12 |
| 72139 | 2026-08-20 | 48 | 36 |
| 72139 | 2026-10-14 | 24 | 12 |
| 72139 | 2026-11-07 | 24 | 24 |

Routine days sent to review: **3/354** with calendar + volume; **5/354** with telemetry. Routine is a synthetic label, not a claim every review was useless.

The schedules repeat across seeds and the telemetry is deliberately correlated with some surprises. These results demonstrate what the policy does when information arrives, not what real telemetry predicts. The published inputs have timestamps; regime labels in the protocol are evaluation-only.
