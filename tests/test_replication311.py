import importlib.util
import unittest

import numpy as np

from data.chicago311 import DIRECTORY as CHICAGO, SOURCE
from data.nyc311 import DIRECTORY as NYC, read_protocol, snapshot_url


class ChicagoSnapshotTest(unittest.TestCase):
    def test_chicago_query_only_requests_daily_aggregates(self):
        from urllib.parse import parse_qs, urlsplit

        settings = read_protocol()
        url = snapshot_url(settings['source_start'], settings['source_end_exclusive'], source=SOURCE)
        self.assertEqual(url.split('?')[0], SOURCE)
        query = parse_qs(urlsplit(url).query)
        self.assertEqual(query['$select'], ['date_trunc_ymd(created_date) AS day,count(*) AS requests'])
        self.assertEqual(query['$group'], ['day'])


@unittest.skipUnless(importlib.util.find_spec('sklearn'), 'install the public-data dependency group')
class ReplicationTest(unittest.TestCase):
    def test_all_lengths_share_folds_across_cities_and_shortest_can_fit_boosting(self):
        from eval.nyc311 import booster_examples, booster_training_rows, rolling_folds, snapshot

        config = read_protocol()
        nyc_days, _, _ = snapshot(NYC, config)
        chi_days, counts, _ = snapshot(CHICAGO, config)
        reference = rolling_folds(nyc_days, config, 365)
        for length in (28, 56, 84, 365):
            folds = rolling_folds(chi_days, config, length)
            self.assertEqual([(f.issue, f.target, f.fit.stop) for f in folds],
                             [(f.issue, f.target, f.fit.stop) for f in reference])
        fold = rolling_folds(chi_days, config, 28)[0]
        offsets = np.arange(2, 9)
        weekdays = np.array([d.weekday() for d in chi_days[fold.fit.start:fold.target.stop]])
        _, targets, _ = booster_examples(counts[fold.fit], weekdays, offsets, config)
        self.assertEqual(booster_training_rows(28, offsets, config), len(targets))
        self.assertEqual(len(targets), 63)
        self.assertGreaterEqual(len(targets), 2 * config['booster']['min_samples_leaf'])

    def test_advantage_requires_both_baselines_in_both_cities(self):
        from eval.nyc311 import METHODS
        from eval.replication311 import decision

        row = {'all': {method: {'wql': value} for method, value in zip(METHODS, (.06, .05, .04), strict=True)}}
        cities = {'NYC': {28: row, 56: row}, 'Chicago': {28: row, 56: row}}
        self.assertTrue(decision(cities, [28, 56]))
        cities['Chicago'][56] = {'all': {key: value for key, value in row['all'].items() if key != METHODS[1]}}
        self.assertFalse(decision(cities, [28, 56]))
        cities['Chicago'][56]['all'][METHODS[1]] = {'wql': .04}
        self.assertFalse(decision(cities, [28, 56]))
