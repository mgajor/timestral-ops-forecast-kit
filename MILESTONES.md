# Milestones

For each milestone, record the steps to reproduce it, link the resulting artifacts, and state what the checks did and did not establish. Keep planned work in the [build spec](build-2-timestral-forecasting-spec.md); add milestone entries only for work with evidence.

## M1 — First CPU forecast

1. Install the locked Python dependencies with `uv sync --locked` and activate `.venv`.
2. Run `python -m data.generate` to regenerate the [support data](data/support_daily.csv), [RevOps data](data/revops_daily.csv), and [as-of event calendar](data/event_calendar.csv) from the seed in [`data/config.yaml`](data/config.yaml).
3. Run `python -m service.forecast --track support` to load the pinned Timestral-28M checkpoint on CPU, print the release-day staffing plan, and write the [forecast chart](reports/m1-support-release.png).
4. Run `python -m unittest discover -s tests -p 'test_m1.py' -v` to check reproducible exports, shared ticket observations, plan availability, future-data isolation, and shift-capacity boundaries. With the model cached, set `HF_HUB_OFFLINE=1` and run the forecast with `--horizon 7` and `--horizon 14` to check both supported planning horizons.

**Observed:** The seven-day example needs one extra shift each for chats and calls at p80. One ticket shift adds room for 30 contacts and leaves about 50 uncovered; three extra ticket shifts reach p80. Both horizons ran offline on Apple Silicon. These are scenario outputs, not accuracy or calibration results. No customer data or checkpoint weights are published.
