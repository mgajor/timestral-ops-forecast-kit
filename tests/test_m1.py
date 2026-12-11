import csv
import tempfile
import unittest
from dataclasses import replace
from datetime import date, datetime
from pathlib import Path

import numpy as np

from data.calendar import DAY, SUPPORT_EVENTS, read_calendar, snapshot, write_calendar
from data.generate import generate
from data.schema import CHANNELS, TIERS, read_config
from decisions.staffing import plan_queue
from service.forecast import prepare_support


def _rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as file:
        return list(csv.DictReader(file))


class SyntheticInputsTest(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.config = read_config()
        self.dataset = self.root / "original"
        generate(self.config, self.dataset)

    def test_stable_exports_and_shared_ticket_observations(self) -> None:
        second = self.root / "second"
        generate(self.config, second)
        for name in ("support_daily.csv", "revops_daily.csv", "event_calendar.csv"):
            self.assertEqual((self.dataset / name).read_bytes(), (second / name).read_bytes())

        support = _rows(self.dataset / "support_daily.csv")
        revops = _rows(self.dataset / "revops_daily.csv")
        self.assertTrue(any(not row["tickets_total"] for row in support))
        self.assertTrue(any(row["tickets_total"] and not row["tickets_free"] for row in support))
        for left, right in zip(support, revops, strict=True):
            self.assertEqual((left["date"], left["tickets_total"]), (right["date"], right["tickets_total"]))
            for channel in CHANNELS:
                total = left[f"{channel}_total"]
                segments = [left[f"{channel}_{tier}"] for tier in TIERS]
                if total and all(segments):
                    self.assertEqual(float(total), sum(map(float, segments)))

    def test_post_origin_changes_cannot_change_forecast_inputs(self) -> None:
        demo = self.config["demo"]
        expected = prepare_support(demo, 14, self.dataset)
        self.assertEqual(expected.forecast_dates[0], demo["as_of"] + DAY)
        self.assertTrue(np.isnan(expected.context).any())
        support_path = self.dataset / "support_daily.csv"
        rows = _rows(support_path)
        for row in rows:
            if row["date"] > demo["as_of"].isoformat():
                row.update(tickets_total="99999", marketing_spend_usd="99999")
        with support_path.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
        path = self.dataset / "event_calendar.csv"
        events = read_calendar(path)
        release = next(event for event in events if event.event_id == demo["release_id"])
        events.append(replace(release, effective_date=release.effective_date + 7 * DAY,
                              known_as_of=release.known_as_of + 14 * DAY))
        write_calendar(path, events)
        actual = prepare_support(demo, 14, self.dataset)
        self.assertEqual(actual.release_date, release.effective_date)
        for name in ("context", "past_covariates", "known_covariates"):
            np.testing.assert_array_equal(getattr(actual, name), getattr(expected, name))
        self.assertEqual(actual.known_covariates[0, SUPPORT_EVENTS.index("release"), len(actual.history_dates)], 1)

    def test_plan_revision_is_visible_only_after_publication(self) -> None:
        events = read_calendar(self.dataset / "event_calendar.csv")
        before = snapshot(events, datetime.fromisoformat("2026-09-18T11:59:59+00:00"))
        after = snapshot(events, datetime.fromisoformat("2026-09-18T12:00:00+00:00"))
        self.assertEqual(before["revised-launch"].effective_date, date(2026, 9, 22))
        self.assertEqual(after["revised-launch"].effective_date, date(2026, 9, 29))


class StaffingTest(unittest.TestCase):
    def test_one_extra_shift_can_close_or_leave_a_gap(self) -> None:
        for demand, required, remaining in ((570, 19, 0), (600, 20, 0), (601, 21, 1)):
            with self.subTest(demand=demand):
                plan = plan_queue(demand, 12, 360, 19)
                self.assertEqual((plan.required_staff, plan.shortfall_after_one_shift), (required, remaining))


if __name__ == "__main__":
    unittest.main()
