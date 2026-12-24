# Can weekday buffers reduce 311 shortfalls at the same weekly capacity?

**Chicago saw a consistent reduction. NYC saw little net benefit.** Over 363 matched Monday–Sunday weeks from January 6, 2020 through December 20, 2026, moving capacity based on recent weekday errors reduced Chicago's modeled shortfall in each year. In NYC the extra weekend shortfalls absorbed most of the early-week gains. A cluster of Monday misses alone gives a planner little information about the cost of moving capacity away from other days.

![Yearly shortfall reduction and weekday gains and losses in each city](comparison.png)

## Matched weeks

Each cell in the first four columns measures uncovered requests per day, averaged over **all** days. Lower is better. Each city and week has its own Timestral 5M budget, held constant across the row's four policies.

| City | Original p80 | Even split | Fixed adjustment | Rolling adjustment | Rolling reduction | Fewer uncovered per week (95% interval) |
|---|---:|---:|---:|---:|---:|---:|
| Chicago | 107.57 | 220.86 | 107.13 | 102.59 | 4.64% | 34.9 (24.2 to 46.0) |
| NYC | 208.62 | 221.43 | 208.20 | 207.73 | 0.43% | 6.3 (−6.5 to 18.8) |

- **Chicago** gained about 36 covered requests across Monday and Tuesday per week while losing 31 across Saturday and Sunday. Wednesday through Friday supplied most of the net improvement. Days over capacity fell from 21.17% to 20.11%. The largest daily gap fell from 5,829 to 5,746.
- **NYC** gained about 48 across Monday and Tuesday but lost 41 across the weekend. Days over capacity fell from 21.88% to 21.65%. The largest daily gap increased from 14,209 to 14,267. The interval includes zero.
- **Model sensitivity** matters. Using the same rule on the seasonal naive forecast with its own weekly p80 budget increased shortfall by 0.36% in Chicago and 0.20% in NYC. Budgets differ between models, so this comparison only assesses the effect of reallocating each model's capacity.

**Decision.** In Chicago, test the rolling rule prospectively alongside the original schedule with minimum weekend coverage. In NYC, keep the original allocation pending stronger evidence. Citywide service request counts do not establish hours worked, queue carryover, shift feasibility or labor savings.

## How far back can we go?

| City | First daily count | First scored week starts | Full weeks | Full-history rolling reduction |
|---|---|---|---:|---:|
| NYC | 2010-01-01 | 2010-06-07 | 863 | 1.90% |
| Chicago | 2018-07-01 | 2018-12-10 | 419 | 4.36% |

All three source extracts end December 20, 2026 inclusive. We joined NYC's archive to its current series on January 1, 2020. Chicago's recorded totals rose from 4,228 in July 2018 to 118,385 in March 2019. The matched period skips that transition and the rolling rule's warmup. The fixed policy retains its original calibration, including Chicago's early low volumes. Source definitions and reporting practices can change over time.

**Most weeks predate the pinned checkpoint's October 15, 2026 release.** Training overlap cannot be ruled out. This exploratory retrospective replay uses revised snapshots and a simulated reporting lag. The original [replication](../311-replication.md) retains its post-release restriction.

For the nine weeks starting October 19 through December 14, the rolling reduction was 16.97% in Chicago and 3.22% in NYC. Calibration still uses earlier weeks. The October–November observations motivated this study. Only two full weeks begin after that window, and NYC had zero baseline shortfall in those two weeks. These checks provide little independent validation.

## How the rule works

1. Every Sunday evening, use the previous 56 observed days through Friday and the weekday calendar to forecast Monday through Sunday. Reuse the [pinned model and quantiles](../../eval/nyc311_protocol.yaml). Each outcome is scored once per model.
2. Sum the seven nonnegative p80 forecasts for the weekly budget. Compare the original allocation, seven equal shares, a fixed weekday adjustment learned once from the first 13 forecast weeks, and a rolling adjustment using the latest 13 fully observed weeks. Skip the immediately preceding week because its weekend is still unreported.
3. For each weekday compute the mean of actual minus p80. Subtract the seven-day average of those means and add half the centered error to that day's p80. Half strength limits sensitivity to isolated spikes. Clip negatives and scale back to the original weekly total. The code verifies every budget. Capacity is divisible and expires daily.
4. Sum positive actual-minus-capacity gaps. Report the percentage decrease relative to total p80 shortfall. Estimate uncertainty in mean weekly savings with 2,000 paired circular bootstrap draws of four-week blocks. Intervals describe historical variation conditional on these forecasts and rules. They cannot account for model training overlap, policy selection or long-term changes.

## Reproduce

Run from the repository root with the committed checksummed daily counts. The first run downloads the pinned checkpoint.

```sh
uv run --locked --group public-data python -m eval.capacity311
uv run --locked --group public-data python -m eval.plot_capacity311
uv run --locked --group public-data python -m unittest discover -s tests -p 'test_*311.py'
```

[Settings](../../eval/capacity311_protocol.yaml) · [Daily plans](daily.csv) · [Scores by city, model, period and year of Monday](scores.json)

For a separate data vintage run `uv run --locked python -m data.history311 /tmp/history311 SOURCE` for each of `nyc_archive`, `nyc` and `chicago`. The replay reads the committed snapshots by default.

## Public data

Only local creation dates and daily counts were retrieved. [NYC archive](https://data.cityofnewyork.us/d/76ig-c548) · [Archive query](../../data/history311/nyc_archive/snapshot.json) · [NYC current query](../../data/history311/nyc/snapshot.json) · [Chicago query](../../data/history311/chicago/snapshot.json)

[City of Chicago data terms](https://www.chicago.gov/city/en/narr/foia/data_disclaimer.html):

> This site provides applications using data that has been modified for use from its original source, www.cityofchicago.org, the official website of the City of Chicago. The City of Chicago makes no claims as to the content, accuracy, timeliness, or completeness of any of the data provided at this site. The data provided at this site is subject to change at any time. It is understood that the data provided at this site is being used at one’s own risk.
